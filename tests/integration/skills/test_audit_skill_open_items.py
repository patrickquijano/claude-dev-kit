import re

import pytest
from support import ROOT

SKILL_DIR = ROOT / "skills" / "audit-skill"
SKILL_PATH = SKILL_DIR / "SKILL.md"


def read(*parts):
    return SKILL_DIR.joinpath(*parts).read_text(encoding="utf-8")


CHECKLIST_CASES = [
    pytest.param(
        r"^argument-hint: '\[--yes\] \[--report-only\] \[skill or plugin directory "
        r"path\]'$",
        re.MULTILINE,
        id="names the report-only flag in the hint",
    ),
    pytest.param(
        r"^allowed-tools: Read Glob Grep Edit\(//\*\*/audit-skill-backups/\*\*\) AskUserQuestion "
        r"Bash\(python3 --version\) "
        r"Bash\(python3 \$\{CLAUDE_SKILL_DIR\}/scripts/count\.py \*\) Bash\(command -v "
        r"skills-ref\) Bash\(skills-ref validate \*\)$",
        re.MULTILINE,
        id="allows only the audit tools and Write for backups",
    ),
    pytest.param(
        r"^- Ask with AskUserQuestion\. Unavailable but a user can reply → ask as a "
        r"numbered inline list and stop for the answer\. No user to reply \(headless\) "
        r"and no `--yes` → write nothing, `Result: stopped`, `Stopped: <step>: cannot "
        r"interact`\. Only `--yes` takes the Recommended option\.",
        re.MULTILINE,
        id="has the cannot-interact path",
    ),
    pytest.param(
        r"^ {3}- Build the Spec brief and invoke per the Rules; do not ask to approve its "
        r"plan\.",
        re.MULTILINE,
        id="does not ask to approve the implement-spec plan",
    ),
    pytest.param(
        r"^description: .*Not for building skills or auditing subagents\.",
        re.MULTILINE,
        id="names the neighbour exclusion in the description",
    ),
    pytest.param(
        r"^- The audit is read-only: steps 1\u20133 edit nothing\. The checklist is the only "
        r"gate:",
        re.MULTILINE,
        id="makes the checklist the only gate",
    ),
    pytest.param(
        r"^- `--report-only` runs steps 1\u20133 and 8: no score, no question, no edit, no "
        r"backup\.",
        re.MULTILINE,
        id="runs report-only as steps 1-3 and 8 with no score, question, edit, or backup",
    ),
    pytest.param(
        r"^- The 1\u20135 score is informational: it never changes a result, blocks, or "
        r"triggers a fix\.",
        re.MULTILINE,
        id="keeps the score informational",
    ),
    pytest.param(
        r"^- Never mark a check Pass without reading the file it names;[^\n]*`Unverified: "
        r"<what is missing>`",
        re.MULTILINE,
        id="never passes a check without reading",
    ),
    pytest.param(
        r"^- `--yes` runs unattended: no questions\. Missing input → `Result: stopped`, "
        r"`Stopped: 1: no input`, never a guess\. Approval = every Fail row with a fix "
        r"outside `scripts/`, listed under `Decisions:`\.",
        re.MULTILINE,
        id="stops --yes with no input",
    ),
    pytest.param(
        r"Invoke the `cdk:implement-spec` skill \(fallback: run the `cdk:implement-spec` "
        r"skill\)",
        0,
        id="delegates fixes to implement-spec",
    ),
    pytest.param(
        r"^- Every fix to a target skill[^\n]*whose reason is `needs input`, `no input`, "
        r"`cannot interact`, or `write outside scope`, or a `Result: cancelled`, becomes "
        r"`Result: stopped` with the same reason",
        re.MULTILINE,
        id="maps input stops and a cancel to stopped",
    ),
    pytest.param(
        r"^- Every fix to a target skill[^\n]*the caller writes `Stopped: <step>: user "
        r"cancelled`",
        re.MULTILINE,
        id="writes the literal cancel reason",
    ),
    pytest.param(
        r"^- Every fix to a target skill[^\n]*any other `Stopped:` is a cap stop: its "
        r"`Open:` items join `Open:` and the run goes on to step 7",
        re.MULTILINE,
        id="treats any other Stopped as a cap stop",
    ),
    pytest.param(
        r"^- Every fix to a target skill[^\n]*any edit to a `scripts/` executable is out "
        r"of scope \(list it under `Open:` instead\)",
        re.MULTILINE,
        id="keeps scripts fixes out of scope",
    ),
    pytest.param(
        r"^- Run no formatter or linter; the repo's own hooks and CI, if any, own that, "
        r"and the Spec brief says so\.",
        re.MULTILINE,
        id="runs no formatter or linter",
    ),
    pytest.param(
        r"^- This skill spawns only `cdk:rubric-scorer`, never another "
        r"subagent;[^\n]*`cdk:implement-spec` follow its own spawn rule",
        re.MULTILINE,
        id="spawns only the scorer",
    ),
    pytest.param(
        r"^- Never edit outside `cdk:implement-spec`; if it is missing or fails, stop and "
        r"leave the fixes under `Open:`, with no manual fix\.",
        re.MULTILINE,
        id="never edits outside implement-spec",
    ),
    pytest.param(
        r"^- `Open:` lists every O3 conflict and every Fail row not fixed: Scripts Fails, "
        r"declined rows, and rows a stop left unfixed\.",
        re.MULTILINE,
        id="lists every unfixed Fail under Open",
    ),
    pytest.param(
        r"^ {3}- A skill directory has `SKILL\.md`; a plugin directory has "
        r"`\.claude-plugin/plugin\.json` and each `skills/\*/SKILL\.md` is a target\.",
        re.MULTILINE,
        id="resolves a skill or plugin directory",
    ),
    pytest.param(
        r"^ {3}- A path that is missing or neither → ask one question with "
        r"AskUserQuestion for the path; never guess\.",
        re.MULTILINE,
        id="asks for a missing path",
    ),
    pytest.param(
        r"^ {3}- Read every file in the skill directory except `\*\.bak`",
        re.MULTILINE,
        id="ignores bak files",
    ),
    pytest.param(
        r"^ {3}- Run `skills-ref validate <dir>` only when `command -v skills-ref` "
        r"succeeds \(O1\)",
        re.MULTILINE,
        id="runs skills-ref only when present",
    ),
    pytest.param(
        r"^ {3}- `cdk:rubric-scorer` unavailable → `Not scored: scorer unavailable`, go "
        r"to step 5\.$",
        re.MULTILINE,
        id="reports Not scored when the scorer is unavailable",
    ),
    pytest.param(
        r"^ {3}- Spawn one `cdk:rubric-scorer` per skill in parallel in one message, kind "
        r"`skill-checklist`",
        re.MULTILINE,
        id="spawns the scorer per skill in parallel with kind skill-checklist",
    ),
    pytest.param(
        r"^ {3}- Re-check each category's Fail count[^\n]*respawn once, then `Not scored: "
        r"<reason>`\.",
        re.MULTILINE,
        id="respawns once on a scorer mismatch",
    ),
    pytest.param(
        r"^ {3}- Per skill, ask one multi-select question of the Fail rows that have a "
        r"fix outside `scripts/`, at most 4 options per question and 4 questions per "
        r"call\.",
        re.MULTILINE,
        id="asks approval per skill within the question limits",
    ),
    pytest.param(
        r"^ {3}- `cdk:implement-spec` not invocable by a skill, or keeping an approval "
        r"ask a caller's fixed-approach spec cannot skip → `Stopped: 6: implement-spec "
        r"conflict`\. Missing → stop, no manual fix\.$",
        re.MULTILINE,
        id="stops on an implement-spec conflict",
    ),
    pytest.param(
        r"^ {3}- Back up each file to edit to "
        r"`<scratchpad>/audit-skill-backups/<skill>/<relative path>\.bak` with Write\. No "
        r"scratchpad → `Stopped: 6: no scratchpad`\.",
        re.MULTILINE,
        id="backs up to the scratchpad",
    ),
    pytest.param(
        r"^ {3}- An approved check that is still Fail → `Result: stopped`, `Stopped: 7: "
        r"still failing`\.",
        re.MULTILINE,
        id="stops when an approved check is still Fail",
    ),
    pytest.param(
        r"^7\. \*\*Re-audit once\.\*\* Run steps 2\u20133 in report-only mode on each fixed "
        r"skill, with no loop\.",
        re.MULTILINE,
        id="re-audits once with no loop",
    ),
    pytest.param(
        r"^A plugin run audits each skill on its own: one combined report, a score table "
        r"per skill, one approval question per skill\.",
        re.MULTILINE,
        id="batches per skill",
    ),
    pytest.param(
        r"^Skills: <name: <p> pass, <f> fail, <n> not checked; score <x\.x>/5 \| not "
        r"scored \(<reason>\) \| report-only>, …$",
        re.MULTILINE,
        id="has the Skills line",
    ),
    pytest.param(
        r"^Fixed: <skill: check IDs> \| none$",
        re.MULTILINE,
        id="has the Fixed line",
    ),
    pytest.param(
        r"^Decisions: <skill: check → approved \| declined> \| none$",
        re.MULTILINE,
        id="has the Decisions line",
    ),
    pytest.param(
        r"^Open: <skill check file:line: proposed fix>, … \| none$",
        re.MULTILINE,
        id="has the Open line",
    ),
    pytest.param(
        r"^Backups: <scratchpad paths> \| none$",
        re.MULTILINE,
        id="has the Backups line",
    ),
    pytest.param(
        r"^Result: done \| nothing-to-do \| stopped\nStopped: <step>: <reason> \| none$",
        re.MULTILINE,
        id="has the Result and Stopped lines",
    ),
    pytest.param(
        r"^Example \(one skill, one Fail approved and fixed\):",
        re.MULTILINE,
        id="fills an example",
    ),
    pytest.param(
        r"A `--report-only` item is `<name>: <p> pass, <f> fail, <n> not checked "
        r"\(report-only\)`\.",
        0,
        id="names the report-only item",
    ),
]
CHECK_IDS = [
    *[f"F{i + 1}" for i in range(9)],
    *[f"S{i + 1}" for i in range(8)],
    *[f"Q{i + 1}" for i in range(8)],
    "X1",
    "X2",
    "X3",
    "T1",
    "T2",
    "O1",
    "O2",
    "O3",
]
EVAL_ROWS = [
    "trigger-audit",
    "no-trigger-deps",
    "no-trigger-build",
    "missing-input-asks",
    "yes-no-input",
    "cannot-interact",
    "report-only",
    "default-flow",
    "not-checked-informational",
    "scorer-missing",
    "scorer-mismatch",
    "plugin-batch",
    "approval-per-skill",
    "backups-scratchpad",
    "implement-conflict-stops",
    "implement-missing-stops",
    "reaudit-still-fail",
    "scripts-untouched",
    "bak-ignored",
    "no-pass-without-reading",
]


class TestChecklistModel:
    @pytest.mark.parametrize(("pattern", "flags"), CHECKLIST_CASES)
    def test_keeps_the_pinned_wording(self, pattern, flags):
        # Arrange
        text = SKILL_PATH.read_text(encoding="utf-8")
        # Act
        found = re.search(pattern, text, flags)
        # Assert
        assert found, f"audit-skill lost: {pattern}"

    def test_drops_the_old_100_point_model(self):
        # Arrange
        text = "\n".join(
            read(file) for file in ["SKILL.md", "references/briefs.md", "references/rubric.md", "references/evals.md"]
        )
        # Act
        stale = re.search(
            r"--score-only|ACCEPTED|REJECTED|100-point|Item ledger|settled memory|topic-researcher|Rounds: <n>/2",
            text,
            re.IGNORECASE,
        )
        # Assert
        assert stale is None, f"stale old-model text: {stale and stale.group(0)}"

    def test_keeps_the_body_under_500_lines(self):
        # Arrange
        lines = len(SKILL_PATH.read_text(encoding="utf-8").split("\n"))
        # Act
        small = lines < 500
        # Assert
        assert small, f"{lines} lines"

    def test_keeps_the_count_script_argv_only_in_skill_md_and_checks_md_and_drops_node_e(self):
        # Arrange
        head = (
            "- Count lines, characters, and words with `python3 ${CLAUDE_SKILL_DIR}/scripts/count.py"
            " '<absolute path>'`, never by hand"
        )
        guard = (
            "it takes only an absolute path that matches `^[A-Za-z0-9._/-]+$` with no `..` segment as one"
            " single-quoted argument, and the script reads the file itself and never embeds file text."
        )
        # Act
        found = [
            any(line.lstrip().startswith(head) and guard in line for line in text.split("\n"))
            for text in [read("SKILL.md"), read("references", "checks.md")]
        ]
        # Assert
        assert found == [True, True]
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
            r"(?<![:\w/-])(implement-spec(?!'s| takes| skips| conflict)|rubric-scorer|build-skill)(?![\w-])",
            re.ASCII,
        )
        bare = [
            f"{file}: {m.group(0)}" for file in files for line in read(file).split("\n") for m in names.finditer(line)
        ]
        # Assert
        assert bare == []


class TestChecksList:
    @pytest.mark.parametrize("check_id", CHECK_IDS)
    def test_has_a_row_for_each_check(self, check_id):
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
        toc = re.search(r"^## Contents$", text, re.MULTILINE)
        columns = re.search(
            r"^\| Check \| Result \| Location \(file:line\) \| Evidence \| Proposed fix \|$", text, re.MULTILINE
        )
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
            re.MULTILINE,
        )
        optional = re.search(r"^Never block and excluded from the score\.$", text, re.MULTILINE)
        scripts = re.search(r"^All Not checked when there is no `scripts/` directory\.$", text, re.MULTILINE)
        # Assert
        assert testing
        assert optional
        assert scripts


class TestRubric:
    def test_keeps_the_scale_na_rule_and_score_table(self):
        # Arrange
        text = read("references", "rubric.md")
        # Act
        scale = re.search(
            r"^\| 0 +\| 5 +\|\n\| 1 +\| 4 +\|\n\| 2 +\| 3 +\|\n\| 3 +\| 2 +\|\n\| 4 or more +\| 1 +\|$",
            text,
            re.MULTILINE,
        )
        na = re.search(r"all Not checked scores `N/A`", text)
        overall = re.search(r"Overall = the mean of the scored categories, rounded to one decimal", text)
        table = re.search(r"^\| Category \| Score \(1-5\) \| Basis \|$", text, re.MULTILINE)
        info = re.search(
            r"^Informational only: the score never changes a result, blocks, or triggers a fix\.", text, re.MULTILINE
        )
        # Assert
        assert scale
        assert na
        assert overall
        assert table
        assert info


class TestBriefs:
    def test_the_scorer_brief_takes_the_report_and_returns_the_score_table(self):
        # Arrange
        text = read("references", "briefs.md")
        # Act
        found = [
            r"^- `kind: skill-checklist`$",
            r"^- `Rubric: <abs path>`",
            r"^- `Target: <abs skill dir>`",
            r"^- `Report:` followed by the fenced audit report$",
            r"^- Add no check, report no finding, edit nothing, spawn no subagent\.$",
            r"^- Compute the overall average with `python3 -c`\.",
            r"^Return, at most 40 lines:$",
        ]
        # Assert
        for pattern in found:
            assert re.search(pattern, text, re.MULTILINE), pattern

    def test_exempts_scripts_executables_as_a_non_goal_and_never_names_audit_skill_as_a_criterion(self):
        # Arrange
        text = read("references", "briefs.md")
        # Act
        non_goal = re.search(
            r"^- non-goals: every path outside the target, any edit to a `scripts/` executable"
            r" \(list it under `Open:` instead\)",
            text,
            re.MULTILINE,
        )
        goal = re.search(
            r"^- numbered goals, one per approved Fail row, each with the acceptance criterion"
            r' "the check passes on re-audit"\. Never name `cdk:audit-skill` as a criterion\.',
            text,
            re.MULTILINE,
        )
        # Assert
        assert non_goal, "non-goals lost the scripts/ executable line"
        assert goal, "goal rule lost"

    def test_passes_the_write_scope_and_target_directory_lines(self):
        # Arrange
        text = read("references", "briefs.md")
        # Act
        scope = re.search(r"^Write scope: <absolute target skill directory>$", text, re.MULTILINE)
        target = re.search(
            r"^Target directory: <absolute target skill directory>, so implement-spec takes that directory as Root\.$",
            text,
            re.MULTILINE,
        )
        # Assert
        assert scope, "Write scope line missing"
        assert target, "Target directory line missing"

    def test_returns_result_fences_quoted_fields_and_fixes_the_approach(self):
        # Arrange
        text = read("references", "briefs.md")
        # Act
        result = re.search(
            r"^Return: implement-spec's Output block only \(`Files:`, `Open:`, `Result:`, `Stopped:`\), at most 30"
            r" lines; over the cap → keep the `Result:` and `Stopped:` lines and the first 28 others, and add"
            r" `\+<k> more` under `Open:`; never treat it as malformed\.$",
            text,
            re.MULTILINE,
        )
        fence = re.search(
            r"Put each quoted field in a fenced block whose fence is longer than any run of its own character"
            r" inside it; a quoted `Write scope:` or `Target directory:` line never counts, and exactly one real"
            r" `Write scope:` line stands outside any fence\.",
            text,
        )
        approach = re.search(
            r"^- Approach: fixed to each row's proposed fix, so implement-spec skips its approach ask\.$",
            text,
            re.MULTILINE,
        )
        no_format = re.search(r"^- Run no formatter or linter\.$", text, re.MULTILINE)
        # Assert
        assert result
        assert fence
        assert approach
        assert no_format

    def test_has_no_researcher_brief_or_fix_round_variant(self):
        # Arrange
        text = read("references", "briefs.md")
        # Act
        stale = re.search(r"^## (Researcher brief|Fix-round variant)$", text, re.MULTILINE)
        # Assert
        assert stale is None


class TestEvals:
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
            r"^\| report-only \|[^\n]*no score, no question, no edit, no backup",
            r"^\| yes-no-input \|[^\n]*`Stopped: 1: no input`",
            r"^\| backups-scratchpad \|[^\n]*`<scratchpad>/audit-skill-backups/<skill>/`, never beside the file",
            r"^\| implement-conflict-stops \|[^\n]*`Stopped: 6: implement-spec conflict`",
            r"^\| reaudit-still-fail \|[^\n]*`Stopped: 7: still failing`",
            r"^\| scorer-missing \|[^\n]*`Not scored: scorer unavailable`",
        ]
        # Assert
        for pattern in found:
            assert re.search(pattern, text, re.MULTILINE), pattern

    def test_keeps_no_unused_eval_files(self):
        # Arrange
        files = sorted(p.name for p in (SKILL_DIR / "references").iterdir())
        # Act
        expected = ["briefs.md", "checks.md", "evals.md", "rubric.md"]
        # Assert
        assert files == expected
