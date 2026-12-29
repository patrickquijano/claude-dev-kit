import re

import pytest
from support import ROOT

SKILL_PATH = ROOT / "skills" / "audit-subagent" / "SKILL.md"
DIR = SKILL_PATH.parent

M = re.MULTILINE

CASES = {
    "names the report-only flag in the hint": re.compile(
        r"^argument-hint: '\[--yes\] \[--report-only\] \[subagent file or plugin directory path\]'$", M
    ),
    "allows only the audit tools": re.compile(
        r"^allowed-tools: Read Glob Grep AskUserQuestion Bash\(python3 --version\)"
        r" Bash\(python3 \$\{CLAUDE_SKILL_DIR\}\/scripts\/count\.py \*\) Bash\(claude plugin validate \*\)$",
        M,
    ),
    "has the cannot-interact path": re.compile(
        r"^- Ask with AskUserQuestion\. Unavailable but a user can reply → ask as a numbered inline list"
        r" and stop for the answer\. No user to reply \(headless\) and no `--yes` → write nothing,"
        r" `Result: stopped`, `Stopped: <step>: cannot interact`\. Only `--yes` takes the Recommended option\.",
        M,
    ),
    "names the neighbour exclusions in the description": re.compile(
        r"^description: .*Not for building a subagent or auditing skills\.$", M
    ),
    "makes the checklist the only gate": re.compile(
        r"^- The audit is read-only: steps 1\u20133 edit nothing\. The checklist is the only gate:", M
    ),
    "runs report-only as steps 1-3 and 8 with no score, question, edit, or backup": re.compile(
        r"^- `--report-only` runs steps 1\u20133 and 8: no score, no question, no edit, no backup\."
        r" `cdk:build-subagent` and the verification step 7 use it\.",
        M,
    ),
    "keeps the score informational": re.compile(
        r"^- The 1\u20135 score is informational: it never changes a result, blocks, or triggers a fix\.", M
    ),
    "never passes a check without reading": re.compile(
        r"^- Never mark a check Pass without reading the file it names;[^\n]*`Unverified: <what is missing>`", M
    ),
    "stops --yes with no input": re.compile(
        r"^- `--yes` runs unattended: no questions\. Missing input → `Result: stopped`,"
        r" `Stopped: 1: no input`, never a guess\. Approval = every Fail row, listed under `Decisions:`\.",
        M,
    ),
    "delegates fixes to implement-spec": re.compile(
        r"Invoke the `cdk:implement-spec` skill \(fallback: run the `cdk:implement-spec` skill\)"
    ),
    "maps input stops and a cancel to stopped": re.compile(
        r"^- Every fix to a target subagent[^\n]*whose reason is `needs input`, `no input`, `cannot interact`,"
        r" or `write outside scope`, or a `Result: cancelled`, becomes `Result: stopped` with the same reason",
        M,
    ),
    "writes the literal cancel reason": re.compile(
        r"^- Every fix to a target subagent[^\n]*a cancel keeps implement-spec's reason,"
        r" so the caller writes `Stopped: <step>: user cancelled`",
        M,
    ),
    "treats any other Stopped as a cap stop": re.compile(
        r"^- Every fix to a target subagent[^\n]*any other `Stopped:` is a cap stop:"
        r" its `Open:` items join `Open:` and the run goes on to step 7",
        M,
    ),
    "limits the write scope to the target subagent file and backups": re.compile(
        r"^- Every fix to a target subagent[^\n]*edits nothing itself except `<file>\.bak` backups\."
        r" Its write scope is each target subagent file",
        M,
    ),
    "depends on implement-spec for fixing only": re.compile(
        r"^- `cdk:implement-spec` is a hard dependency for fixing only; the audit, report, and score never need it\.",
        M,
    ),
    "runs no formatter or linter": re.compile(
        r"^- Run no formatter or linter; the repo's own hooks and CI, if any, own that, and the Spec brief says so\.",
        M,
    ),
    "spawns only the scorer": re.compile(
        r"^- This skill spawns only `cdk:rubric-scorer`, never another subagent;"
        r"[^\n]*`cdk:implement-spec` follow its own spawn rule",
        M,
    ),
    "never edits outside implement-spec": re.compile(
        r"^- Never edit outside `cdk:implement-spec`; if it is missing or fails,"
        r" stop and leave the fixes under `Open:`, with no manual fix\.",
        M,
    ),
    "lists every unfixed Fail under Open": re.compile(
        r"^- `Open:` lists every Fail row not fixed: declined rows and rows a stop left unfixed\.", M
    ),
    "resolves a subagent file or plugin directory": re.compile(
        r"^ {3}- A subagent file is one `\.md` file; a plugin directory has `\.claude-plugin\/plugin\.json`"
        r" and each `agents\/\*\*\/\*\.md` is a target, skipping `\*\.bak`\.",
        M,
    ),
    "asks for a missing path": re.compile(
        r"^ {3}- A path that is missing or neither → ask one question with AskUserQuestion for the path; never guess\.",
        M,
    ),
    "ignores bak files": re.compile(
        r"^ {3}- Read the subagent file and every file its body names[^\n]*never read `\*\.bak`\.", M
    ),
    "counts with the count script": re.compile(
        r"^ {3}- Count lines, characters, and words with"
        r" `python3 \$\{CLAUDE_SKILL_DIR\}\/scripts\/count\.py '<absolute path>'`, never by hand;",
        M,
    ),
    "runs plugin validate when the target is under a plugin directory": re.compile(
        r"^ {3}- Run `claude plugin validate <plugin dir>` for O1 when the target is under a plugin directory"
        r" \(the nearest ancestor with `\.claude-plugin\/plugin\.json`\); if it cannot run or there is none,"
        r" O1 is Not checked\.",
        M,
    ),
    "reads the scorer definition once and reports not scored": re.compile(
        r"^ {3}- `cdk:rubric-scorer` unavailable → `Not scored: scorer unavailable`, go to step 5\.$", M
    ),
    "spawns the scorer per subagent in parallel with kind subagent-checklist": re.compile(
        r"^ {3}- Spawn one `cdk:rubric-scorer` per subagent in parallel in one message, kind `subagent-checklist`", M
    ),
    "respawns once on a scorer mismatch": re.compile(
        r"^ {3}- Re-check each category's Fail count[^\n]*respawn once, then `Not scored: <reason>`\.", M
    ),
    "asks approval per subagent within the question limits": re.compile(
        r"^ {3}- Per subagent, ask one multi-select question of the Fail rows,"
        r" at most 4 options per question and 4 questions per call\.",
        M,
    ),
    "stops on an implement-spec conflict": re.compile(
        r"^ {3}- `cdk:implement-spec` not invocable by a skill, or keeping an approval ask"
        r" a caller's fixed-approach spec cannot skip → `Stopped: 6: implement-spec conflict`\."
        r" Missing → stop, no manual fix\.$",
        M,
    ),
    "backs up beside the file, never as markdown": re.compile(
        r"^ {3}- Write a backup of each file to edit to `<file>\.bak` beside it with Write, never `\.md`", M
    ),
    "does not ask to approve the plan": re.compile(
        r"^ {3}- Build the Spec brief and invoke per the Rules; do not ask to approve its plan\.", M
    ),
    "stops when an approved check is still Fail": re.compile(
        r"^ {3}- An approved check that is still Fail → `Result: stopped`, `Stopped: 7: still failing`\.", M
    ),
    "re-audits once with no loop": re.compile(
        r"^7\. \*\*Re-audit once\.\*\* Run steps 2\u20133 in report-only mode on each fixed subagent, with no loop\.", M
    ),
    "batches per subagent": re.compile(
        r"^A plugin run audits each subagent on its own:"
        r" one combined report, a score table per subagent, one approval question per subagent\.",
        M,
    ),
    "has the Subagents line": re.compile(
        r"^Subagents: <name: <p> pass, <f> fail, <n> not checked;"
        r" score <x\.x>\/5 \| not scored \(<reason>\) \| report-only>, …$",
        M,
    ),
    "has the Fixed line": re.compile(r"^Fixed: <subagent: check IDs> \| none$", M),
    "has the Decisions line": re.compile(r"^Decisions: <subagent: check → approved \| declined> \| none$", M),
    "has the Open line": re.compile(r"^Open: <subagent check file:line: proposed fix>, … \| none$", M),
    "has the Backups line": re.compile(r"^Backups: <file>\.bak paths \| none$", M),
    "has the Result and Stopped lines": re.compile(
        r"^Result: done \| nothing-to-do \| stopped\nStopped: <step>: <reason> \| none$", M
    ),
    "covers the stop reasons in the footer": re.compile(
        r"^`stopped` covers an input stop, a `cdk:implement-spec` stop or cancel,"
        r" and an approved check still Fail at the re-audit\.",
        M,
    ),
    "fills an example": re.compile(r"^Example \(one subagent, one Fail approved and fixed\):", M),
    "names the report-only item": re.compile(
        r"A `--report-only` item is `<name>: <p> pass, <f> fail, <n> not checked \(report-only\)`\."
    ),
}

CHECK_IDS = (
    [f"F{i + 1}" for i in range(10)]
    + [f"S{i + 1}" for i in range(5)]
    + [f"P{i + 1}" for i in range(8)]
    + [f"T{i + 1}" for i in range(7)]
    + ["E1", "E2", "O1", "O2"]
)

EVAL_ROWS = [
    "trigger-audit",
    "no-trigger-skill",
    "no-trigger-build",
    "missing-input-asks",
    "yes-no-input",
    "cannot-interact",
    "report-only",
    "default-flow",
    "not-checked-informational",
    "pair-correct",
    "pair-suboptimal-asks",
    "pair-half-set",
    "pair-report-only",
    "plugin-scope-fields",
    "version-gated-unverified",
    "scorer-missing",
    "scorer-mismatch",
    "plugin-batch",
    "approval-per-subagent",
    "backups-beside-file",
    "implement-conflict-stops",
    "implement-missing-stops",
    "reaudit-still-fail",
    "bak-ignored",
    "md-backup-fails",
    "no-pass-without-reading",
    "missing-self-check",
    "disallowed-specifier",
    "autocompact-shorthand",
    "house-rule-label",
]


def read(*parts: str) -> str:
    return DIR.joinpath(*parts).read_text(encoding="utf-8")


def skill_text() -> str:
    return SKILL_PATH.read_text(encoding="utf-8")


class TestAuditSubagentFollowsTheChecklistModel:
    @pytest.mark.parametrize("pattern", list(CASES.values()), ids=list(CASES))
    def test_keeps_pinned_line(self, pattern):
        # Arrange
        text = skill_text()
        # Act
        found = pattern.search(text)
        # Assert
        assert found, f"audit-subagent lost: {pattern.pattern}"

    def test_drops_the_old_100_point_model(self):
        # Arrange
        text = "\n".join(
            read(file) for file in ["SKILL.md", "references/briefs.md", "references/rubric.md", "references/evals.md"]
        )
        # Act
        stale = re.search(
            r"--score-only|subagent-audit|ACCEPTED|REJECTED|100-point|Item ledger|settled memory"
            r"|topic-researcher|Rounds: <n>\/2",
            text,
            re.IGNORECASE,
        )
        # Assert
        assert stale is None, f"stale old-model text: {stale and stale.group(0)}"

    def test_keeps_no_web_scripts_git_scratchpad_or_memory_leftovers_in_the_skill(self):
        # Arrange
        text = skill_text()
        # Act
        stale = re.search(
            r"WebSearch|WebFetch|scripts\/(?!count\.py)|git -C|scratchpad|Fix memory", text, re.IGNORECASE
        )
        # Assert
        assert stale is None, f"stale text: {stale and stale.group(0)}"

    def test_keeps_the_body_under_500_lines(self):
        # Arrange
        lines = len(skill_text().split("\n"))
        # Act
        small = lines < 500
        # Assert
        assert small, f"{lines} lines"

    def test_keeps_the_description_within_400_characters(self):
        # Arrange
        match = re.search(r"^description: (.*)$", skill_text(), M)
        description = match.group(1) if match else ""
        # Act
        length = len(description)
        # Assert
        assert 0 < length <= 400, f"{length} characters"

    def test_spawns_only_cdk_rubric_scorer(self):
        # Arrange
        text = skill_text()
        # Act
        spawns = [line for line in text.split("\n") if re.search(r"\bSpawn\b", line)]
        # Assert
        assert len(spawns) == 1
        assert re.search(r"cdk:rubric-scorer", spawns[0])

    def test_keeps_the_count_script_argv_only_at_both_counting_sites(self):
        # Arrange
        head = (
            "- Count lines, characters, and words with"
            " `python3 ${CLAUDE_SKILL_DIR}/scripts/count.py '<absolute path>'`, never by hand;"
        )
        guard = (
            "it takes only an absolute path that matches `^[A-Za-z0-9._/-]+$` with no `..` segment"
            " as one single-quoted argument, and the script reads the file itself and never embeds file text."
        )
        # Act
        missing = [
            file
            for file in ["SKILL.md", "references/checks.md"]
            if not any(line.lstrip().startswith(head) and guard in line for line in read(file).split("\n"))
        ]
        # Assert
        assert missing == []
        assert not re.search(r"Bash\(node -e|with `node -e`", read("SKILL.md"))

    def test_qualifies_every_plugin_skill_and_agent_it_names(self):
        # Arrange
        files = [
            "SKILL.md",
            "references/briefs.md",
            "references/rubric.md",
            "references/checks.md",
            "references/evals.md",
        ]
        # Act
        names = re.compile(
            r"(?<![:\w/-])(implement-spec(?!'s| takes| skips| conflict)|rubric-scorer|build-subagent|audit-skill)"
            r"(?![\w-])",
            re.ASCII,
        )
        bare = [
            f"{file}: {match.group(0)}"
            for file in files
            for line in read(file).split("\n")
            for match in names.finditer(line)
        ]
        # Assert
        assert bare == []


class TestAuditSubagentChecksMdListsEveryRequiredCheck:
    @pytest.mark.parametrize("check_id", CHECK_IDS)
    def test_has_a_row_for(self, check_id):
        # Arrange
        text = read("references", "checks.md")
        # Act
        found = any(line.startswith(f"| {check_id} ") for line in text.split("\n"))
        # Assert
        assert found, f"{check_id} row missing"

    def test_keeps_the_contents_list_and_the_report_columns(self):
        # Arrange
        text = read("references", "checks.md")
        # Act
        toc = re.search(r"^## Contents$", text, M)
        columns = re.search(r"^\| Check \| Result \| Location \(file:line\) \| Evidence \| Proposed fix \|$", text, M)
        # Assert
        assert toc, "contents missing"
        assert columns, "report columns missing"

    def test_marks_testing_always_not_checked_and_optional_as_never_blocking(self):
        # Arrange
        text = read("references", "checks.md")
        # Act
        testing = re.search(
            r"^Informational: always Not checked, with the reason `needs a model run; this audit runs no prompts`\.$",
            text,
            M,
        )
        optional = re.search(r"^Never block and excluded from the score\.$", text, M)
        # Assert
        assert testing
        assert optional

    def test_fails_a_plugin_agent_that_sets_an_ignored_field(self):
        # Arrange
        text = read("references", "checks.md")
        # Act
        row = next((line for line in text.split("\n") if line.startswith("| T4 ")), "")
        # Assert
        assert re.search(
            r"A plugin agent sets none of `hooks`, `mcpServers`, `permissionMode`, `initialPrompt`"
            r" \(a plugin ignores them\)",
            row,
        )

    def test_marks_a_version_gated_field_unverified_when_the_version_is_unknown(self):
        # Arrange
        text = read("references", "checks.md")
        # Act
        found = re.search(
            r"^- A field gated to a Claude Code version is Unverified when that version is unknown:"
            r" the session or the user gives it, never a guess\.$",
            text,
            M,
        )
        # Assert
        assert found

    def test_lists_the_always_removed_tools_and_the_disallowedtools_specifier_rule_in_t2(self):
        # Arrange
        row = next((line for line in read("references", "checks.md").split("\n") if line.startswith("| T2 ")), None)
        # Act
        words = ["propose_skills", "plan-mode entry and exit tools", "Bash(git push *)", "fails to launch"]
        # Assert
        for word in words:
            assert row is not None
            assert word in row, f"T2 lost {word}"

    def test_labels_house_rules_apart_from_docs_facts(self):
        # Arrange
        text = read("references", "checks.md")
        # Act
        found = re.search(
            r"^- F2 \(name charset\), S2 \(filename equals `name`\), F4 \(≤400 chars\)[^\n]*house rules", text, M
        )
        # Assert
        assert found

    def test_pins_the_restored_and_added_check_wording(self):
        # Arrange
        rows = {
            line.split(" ")[1]: line
            for line in read("references", "checks.md").split("\n")
            if re.search(r"^\| [FSPTO]\d+ ", line)
        }
        # Act
        pins = {
            "F8": ["Fail when either is omitted"],
            "F10": ["autoCompactWindow", "permissionMode", "`200k` reads as 200"],
            "S3": ["overrides a plugin agent"],
            "P5": ["blocked, out of scope, or the input is ambiguous"],
            "P7": ["Self-check before returning"],
            "P8": ["Subagent fit"],
            "T1": ["`memory` adds Read, Write, and Edit"],
            "T2": ["background tool list"],
            "T3": ["`Agent(type)` in `tools` is ignored"],
            "T4": ["takes effect only when the agent runs as the main session"],
            "O1": ["v2.1.233"],
        }
        # Assert
        for check_id, words in pins.items():
            for word in words:
                assert word in rows.get(check_id, ""), f"{check_id} lost {word}"

    def test_reports_one_row_per_check(self):
        # Arrange
        text = read("references", "checks.md")
        # Act
        found = re.search(r"one row per check", text) and not re.search(r"may be omitted", text)
        # Assert
        assert found

    def test_keeps_the_report_fence_as_text(self):
        # Arrange
        text = read("references", "checks.md")
        # Act
        found = re.search(
            r"^## Report format\n[\s\S]*\n```text\n<subagent>: <p> pass, <f> fail, <n> not checked\n", text, M
        )
        # Assert
        assert found


class TestAuditSubagentRubricScores1To5AndStaysInformational:
    def test_keeps_the_scale_na_rule_and_score_table(self):
        # Arrange
        text = read("references", "rubric.md")
        # Act
        scale = re.search(
            r"^\| 0 +\| 5 +\|\n\| 1 +\| 4 +\|\n\| 2 +\| 3 +\|\n\| 3 +\| 2 +\|\n\| 4 or more +\| 1 +\|$", text, M
        )
        na = re.search(r"all Not checked scores `N\/A`", text)
        overall = re.search(r"Overall = the mean of the scored categories, rounded to one decimal", text)
        table = re.search(r"^\| Category \| Score \(1-5\) \| Basis \|$", text, M)
        info = re.search(r"^Informational only: the score never changes a result, blocks, or triggers a fix\.", text, M)
        # Assert
        assert scale
        assert na
        assert overall
        assert table
        assert info

    def test_maps_the_five_categories_to_check_ids_and_excludes_o1_and_o2(self):
        # Arrange
        text = read("references", "rubric.md")
        # Act
        found = [
            re.compile(r"^\| Frontmatter +\| F1\u2013F10 +\|$", M),
            re.compile(r"^\| Structure and location +\| S1\u2013S5 +\|$", M),
            re.compile(r"^\| Prompt quality +\| P1\u2013P8 +\|$", M),
            re.compile(r"^\| Tools and permissions +\| T1\u2013T7 +\|$", M),
            re.compile(r"^\| Testing +\| E1\u2013E2 +\|$", M),
            re.compile(r"^`O1` and `O2` are excluded from every category\.$", M),
        ]
        # Assert
        for pattern in found:
            assert pattern.search(text), f"{pattern.pattern} not found"


class TestAuditSubagentBriefsKeepTheScorerAndSpecContracts:
    def test_the_scorer_brief_takes_the_report_and_returns_the_score_table(self):
        # Arrange
        text = read("references", "briefs.md")
        # Act
        found = [
            re.compile(r"^- `kind: subagent-checklist`$", M),
            re.compile(r"^- `Rubric: <abs path>`", M),
            re.compile(r"^- `Target: <abs subagent file>`", M),
            re.compile(r"^- `Report:` followed by the fenced audit report$", M),
            re.compile(r"^- Add no check, report no finding, edit nothing, spawn no subagent\.$", M),
            re.compile(r"^- Compute the overall average with `python3 -c`\.", M),
            re.compile(r"^Return, at most 40 lines:$", M),
        ]
        # Assert
        for pattern in found:
            assert pattern.search(text), f"{pattern.pattern} not found"

    def test_sets_the_goal_rule_and_never_names_audit_subagent_as_a_criterion(self):
        # Arrange
        text = read("references", "briefs.md")
        # Act
        non_goal = re.search(
            r"^- non-goals: every path outside the target, any row not approved,"
            r" and any change to the target's job, name, or scope\.$",
            text,
            M,
        )
        goal = re.search(
            r"^- numbered goals, one per approved Fail row,"
            r' each with the acceptance criterion "the check passes on re-audit"\.'
            r" Never name `cdk:audit-subagent` as a criterion\.",
            text,
            M,
        )
        # Assert
        assert non_goal, "non-goals line lost"
        assert goal, "goal rule lost"

    def test_passes_the_write_scope_and_target_directory_lines(self):
        # Arrange
        text = read("references", "briefs.md")
        # Act
        scope = re.search(r"^Write scope: <absolute target subagent file>$", text, M)
        target = re.search(
            r"^Target directory: <absolute parent directory of the target file>,"
            r" so implement-spec takes that directory as Root\.$",
            text,
            M,
        )
        # Assert
        assert scope, "Write scope line missing"
        assert target, "Target directory line missing"

    def test_returns_result_fences_quoted_fields_and_fixes_the_approach(self):
        # Arrange
        text = read("references", "briefs.md")
        # Act
        result = re.search(
            r"^Return: implement-spec's Output block only \(`Files:`, `Open:`, `Result:`, `Stopped:`\),"
            r" at most 30 lines; over the cap → keep the `Result:` and `Stopped:` lines and the first 28 others,"
            r" and add `\+<k> more` under `Open:`; never treat it as malformed\.$",
            text,
            M,
        )
        fence = re.search(
            r"Put each quoted field in a fenced block whose fence is longer than any run of its own character"
            r" inside it; a quoted `Write scope:` or `Target directory:` line never counts,"
            r" and exactly one real `Write scope:` line stands outside any fence\.",
            text,
        )
        approach = re.search(
            r"^- Approach: fixed to each row's proposed fix, so implement-spec skips its approach ask\.$", text, M
        )
        no_format = re.search(r"^- Run no formatter or linter\.$", text, M)
        # Assert
        assert result
        assert fence
        assert approach
        assert no_format

    def test_has_no_researcher_brief_or_fix_round_variant(self):
        # Arrange
        text = read("references", "briefs.md")
        # Act
        stale = re.search(r"^## (Researcher brief|Fix-round variant)$", text, M) is not None
        # Assert
        assert stale is False


class TestAuditSubagentEvalsCoverRoutingAndBehavior:
    @pytest.mark.parametrize("row_id", EVAL_ROWS)
    def test_has_the_row(self, row_id):
        # Arrange
        text = read("references", "evals.md")
        # Act
        found = any(line.startswith(f"| {row_id} ") for line in text.split("\n"))
        # Assert
        assert found, f"{row_id} row missing"

    def test_pins_the_report_only_backup_and_conflict_rows(self):
        # Arrange
        text = read("references", "evals.md")
        # Act
        found = [
            re.compile(r"^\| report-only \|[^\n]*no score, no question, no edit, no backup", M),
            re.compile(r"^\| yes-no-input \|[^\n]*`Stopped: 1: no input`", M),
            re.compile(r"^\| backups-beside-file \|[^\n]*`<file>\.bak` beside the subagent file, never `\.md`", M),
            re.compile(r"^\| implement-conflict-stops \|[^\n]*`Stopped: 6: implement-spec conflict`", M),
            re.compile(r"^\| reaudit-still-fail \|[^\n]*`Stopped: 7: still failing`", M),
            re.compile(r"^\| scorer-missing \|[^\n]*`Not scored: scorer unavailable`", M),
            re.compile(r"^\| default-flow \|[^\n]*kind `subagent-checklist`", M),
        ]
        # Assert
        for pattern in found:
            assert pattern.search(text), f"{pattern.pattern} not found"

    def test_keeps_no_unused_reference_files(self):
        # Arrange
        files = sorted(file.name for file in (DIR / "references").iterdir() if not file.name.endswith(".bak"))
        # Act
        expected = ["briefs.md", "checks.md", "evals.md", "model-effort.md", "rubric.md"]
        # Assert
        assert files == expected
