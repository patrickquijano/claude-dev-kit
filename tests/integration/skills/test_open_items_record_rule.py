import re

import pytest
from support import ROOT, eval_case

SKILLS_DIR = ROOT / "skills"
PREFIX = "- Open items file:"
BULLET = (
    "- Open items file: when `Open:` is not `none`, first invoke the `cdk:record-open-items` skill "
    "(fallback: run the record-open-items skill) with those items (else lost at exit), "
    "then print the full Output block last. "
    "Its write is not this skill's own, so no write limit here blocks it. "
    "Skip it when another skill called this one (the outermost skill records), on `--dry-run`, and on a "
    "`cannot interact` stop."
)
RECORDER = "record-open-items"
NAMES = sorted(entry.name for entry in SKILLS_DIR.iterdir() if entry.is_dir())
CARRIERS = [f"skills/{name}/SKILL.md" for name in NAMES if name != RECORDER]
CARRIERS.append(".claude/skills/release-plugin/SKILL.md")


def read(*parts):
    return ROOT.joinpath(*parts).read_text(encoding="utf-8")


def build_skill(*parts):
    return read("skills", "build-skill", *parts)


def rules_of(text):
    match = re.search(r"^## Rules\n([\s\S]*?)(?=^## )", text, re.MULTILINE)
    return match.group(1) if match else ""


def bullet_lines(text):
    return [line for line in text.splitlines() if line.startswith(PREFIX)]


class TestOpenItemsRecordRule:
    @pytest.mark.parametrize("path", CARRIERS)
    def test_carries_the_exact_bullet_once_inside_rules(self, path):
        # Arrange
        text = read(path)
        # Act
        found = [bullet_lines(rules_of(text)), bullet_lines(text)]
        # Assert
        assert found == [[BULLET], [BULLET]]

    def test_the_recording_skill_does_not_carry_it(self):
        # Arrange
        text = read("skills", RECORDER, "SKILL.md")
        # Act
        found = bullet_lines(text)
        # Assert
        assert found == []

    def test_no_skill_reference_repeats_the_bullet(self):
        # Arrange
        references = sorted(SKILLS_DIR.glob("*/references/**/*.md"))
        # Act
        found = [
            path.relative_to(ROOT).as_posix() for path in references if bullet_lines(path.read_text(encoding="utf-8"))
        ]
        # Assert
        assert references
        assert found == []


# (skill, how its one line starts, the clause that line must hold)
EXCEPTIONS = [
    ("build-hook", "11. ", "Print only the block below, after the open-items record in Rules."),
    ("build-subagent", "12. ", "Print only the block below, after the open-items record in Rules."),
    ("update-gitignore", "6. ", "Print only the block below, after the open-items record in Rules."),
    ("build-format-lint-hooks", "8. ", "Output block last (the open-items record in Rules runs before it)."),
    ("build-skill", "10. ", "The open-items record in Rules runs before it."),
    ("build-workflow-skill", "8. ", "(the open-items record in Rules runs before it)"),
    ("commit-push-changes", "4. ", "The open-items record in Rules runs before it."),
    ("draft-prompt", "5. ", "the open-items record in Rules runs before it."),
    ("draft-prompt", "- Draft only.", "(the open-items record in Rules aside)."),
    ("report-github-project", "- Read-only", "posts nothing (the open-items record in Rules aside)."),
    ("update-readme", "- Score-only", "Score-only never writes (the open-items record in Rules aside)."),
    ("update-rules", "- Write only", "Score-only never writes (the open-items record in Rules aside)."),
    ("manage-github-project", "- No step spawns", "(the open-items record in Rules aside)."),
    *(
        (
            name,
            "- This skill itself never",
            "(and, by the open-items record in Rules, the saved checklist outside the repo).",
        )
        for name in ("review-github-pull-request", "review-gitlab-merge-request")
    ),
    ("setup-spec-kit", "- Steps 1-2 stops", "and end (the open-items record in Rules runs before it)."),
    ("setup-devcontainer", "- Any stop from", "and end (the open-items record in Rules runs before it)."),
    ("setup-graphify", "- Pre-flight or CLI", "and end (the open-items record in Rules runs before it)."),
    ("setup-formatters", "- Pre-flight stop", "and end (the open-items record in Rules runs before it)."),
    ("setup-linters", "- Pre-flight stop", "and end. The open-items record in Rules runs before it."),
]
RECORDER_WORDING = [
    ("- Never write a secret value", "or repeat it in the reply; replace it with `[redacted]`"),
    ("- No user to answer", "write nothing, `Result: stopped`, `Stopped: <step>: cannot interact`."),
    ("2. **Collect.**", "the last `Open:` list printed in this conversation that is not this skill's own report."),
    ("2. **Collect.**", "Items written in the user's request count as pasted input; a request phrase alone"),
    ("2. **Collect.**", "or a note that only reports ignored instruction-like text."),
    ("   A missing `impact`", "A copied `where` stays a list, and a saved `unknown` is `[]`."),
    ("- Touch nothing outside", "the scratch folder, and the legacy `.claude/open/` that `migrate` empties;"),
    ("- The items folder is", "`claude purge` deletes this folder together with the project's transcripts."),
    ("   - Run `tracked`.", "Any match → do not run `migrate`, and list only the matching paths under `Open:`"),
    ("   - Run `tracked`.", "Any other failure → do not run `migrate`, and list its first stderr line under `Open:`."),
    ("   - No match → run", "a non-empty `moved` is reported in step 5."),
    ("   - No match → run", "List each path in a non-empty `left` under `Open:` as not moved, because it names"),
    ("   - No match → run", "as not moved, because it names another project or could not be moved."),
    ("   - No match → run", "`ok: false` → list its message under `Open:` and go on,"),
    ("   - No match → run", "(exit 1 with a stderr line and no JSON) → list its first stderr line under `Open:`"),
    ("   - Then run `list`;", "→ the same stop with its first stderr line as the message."),
    ("2. **Collect.**", "a note about a tracked or unmoved legacy checklist,"),
    ("4. **Save.**", "Any other failure of `add` (exit 1 with a stderr line and no JSON) → the same stop"),
    ("5. **Report.**", "`Next:` also names the new paths in plain words, on every ending."),
    ("4. **Save.**", "Always run `scratch-dir` first and wait for its output."),
    ("4. **Save.**", "Write the JSON list with the Write tool, never through a shell command,"),
    ("4. **Save.**", "to `items.json` in that new folder, and wait for the Write to succeed. Then run `add`"),
    ("4. **Save.**", "never send the Write and `add` in one step"),
    ("4. **Save.**", "A failed Write → `Result: stopped`, `Stopped: 4: items file not written`."),
    ("4. **Save.**", "Then run `add`, even when every item matches a saved one;"),
    ("5. **Report.**", "the notes are this skill's own `Open:` line, so they are never recorded."),
    ("5. **Report.**", "`Next:` tells the user in plain words to allow writes to that folder and save again."),
    (
        "5. **Report.**",
        "Unless another skill called this one, print the full Output block, filled from the `add` result:",
    ),
    ("5. **Report.**", "a line with no `add` result to fill it is `none`. Every stop of such a run prints it too."),
    (
        "5. **Report.**",
        (
            "Called by another skill → print only the `File:` line instead of the block, then print the calling "
            "skill's full Output block as the last text, because that run is not finished until its report is printed."
        ),
    ),
    (
        "5. **Report.**",
        (
            "This skill's `Open:`, `Next:`, and `Stopped:` lines go right below that `File:` line when they are not "
            "`none`, so a failed save is never hidden."
        ),
    ),
    ("5. **Report.**", "Print nothing after that block, not even a closing remark; a note for the user goes above it."),
    ("5. **Report.**", "A failed or stopped save never prevents the calling skill's block."),
]


# Every way a line has said that the record runs, or prints, after the Output.
RECORD_AFTER_OUTPUT = re.compile(
    r"[Pp]rint the (?:full )?Output(?: block)?, then "
    r"(?:(?:invoke|run) (?:the )?`?(?:cdk:)?record-open-items|save the open)"
    r"|[Aa]fter the Output,? (?:invoke|run) (?:the )?`?(?:cdk:)?record-open-items"
    r"|\brecord (?:in Rules )?(?:runs after|follows) (?:it|the Output)\b"
    r"|nothing else but the open-items record"
    r"|print the whole block again"
    r"|(?:open-items record|`(?:cdk:)?record-open-items`)[^.|]*"
    r"\b(?:after|below) (?:it|its report|(?:the|this|that) (?:Output|block|report))\b"
    r"|(?:below|after) (?:its|the `(?:cdk:)?record-open-items`) report"
)


CARRY_UP = "Its `Open:` items join this skill's `Open:`."
# (file under skills/, how many called-skill sites in it carry the sentence)
CARRY_UP_SITES = [
    ("address-open-items/SKILL.md", 2),
    ("address-github-pull-request-review/references/flow.md", 1),
    ("address-gitlab-merge-request-review/references/flow.md", 1),
    ("review-code-changes/SKILL.md", 2),
    ("commit-changes/SKILL.md", 1),
    ("update-license/SKILL.md", 1),
    ("update-contributing/SKILL.md", 1),
    ("update-code-of-conduct/SKILL.md", 1),
]


def lines_starting(skill, start):
    return [line for line in read("skills", skill, "SKILL.md").splitlines() if line.startswith(start)]


class TestExceptionsNameTheRecord:
    @pytest.mark.parametrize(("skill", "start", "clause"), EXCEPTIONS)
    def test_the_line_that_forbids_it_names_the_record_as_its_exception(self, skill, start, clause):
        # Arrange
        lines = lines_starting(skill, start)
        # Act
        found = [line for line in lines if clause in line]
        # Assert
        assert len(found) == 1


class TestRecordRunsBeforeTheOutput:
    @pytest.mark.parametrize(
        "line",
        [
            "when `Open:` is not `none`, print the Output, then invoke the `cdk:record-open-items` skill",
            "Print the block below, nothing else but the open-items record in Rules.",
            "Print the Output block last. Only the open-items record in Rules runs after it.",
            "print the Output and end (only the open-items record in Rules runs after it).",
            "when `cdk:record-open-items` returns, print the whole block again below its report, because",
            "ends with this skill's whole Output block, below the `record-open-items` report;",
            "The `cdk:record-open-items` skill runs after the Output.",
            "The record runs after the Output.",
            "print the Output, then run record-open-items",
            "Print the Output block, then save the open items.",
            "After the Output, invoke `cdk:record-open-items`.",
            "The open-items record in Rules follows it.",
        ],
    )
    def test_the_pattern_catches_the_reversed_order(self, line):
        # Arrange / Act
        found = RECORD_AFTER_OUTPUT.search(line)
        # Assert
        assert found is not None

    @pytest.mark.parametrize(
        "line",
        [
            BULLET,
            "Print only the block below, after the open-items record in Rules.",
            "Print the Output block last. The open-items record in Rules runs before it.",
            "print it once, after `cdk:record-open-items` returns, because text before a tool call may not",
            "posts nothing (the open-items record in Rules aside).",
        ],
    )
    def test_the_pattern_accepts_the_record_first(self, line):
        # Arrange / Act
        found = RECORD_AFTER_OUTPUT.search(line)
        # Assert
        assert found is None

    def test_no_skill_file_says_the_record_runs_after_the_output(self):
        # Arrange
        files = sorted([*SKILLS_DIR.rglob("*.md"), *(ROOT / ".claude" / "skills" / "release-plugin").rglob("*.md")])
        # Act
        found = [
            f"{path.relative_to(ROOT).as_posix()}:{number}"
            for path in files
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
            if RECORD_AFTER_OUTPUT.search(line)
        ]
        # Assert
        assert len(files) > len(CARRIERS)
        assert found == []

    def test_release_plugin_clears_its_state_before_it_prints(self):
        # Arrange
        text = read(".claude", "skills", "release-plugin", "SKILL.md")
        # Act
        step = next(line for line in text.splitlines() if line.startswith("17. **Report.**"))
        # Assert
        assert (
            "first run `release_state.py <root> clear`, before the open-items record in Rules, "
            "then print the Output as the last text."
        ) in step

    @pytest.mark.parametrize("start", ["- Step ledger, so a skipped step shows up:", "- State file:"])
    def test_release_plugin_adds_nothing_after_its_last_step(self, start):
        # Arrange
        text = read(".claude", "skills", "release-plugin", "SKILL.md")
        # Act
        line = next(line for line in text.splitlines() if line.startswith(start))
        # Assert
        assert line.startswith(f"{start} after each of steps 1-16 ")


class TestRecorderWording:
    @pytest.mark.parametrize(("start", "clause"), RECORDER_WORDING)
    def test_the_recording_skill_states_the_behavior_on_its_own_line(self, start, clause):
        # Arrange
        lines = lines_starting(RECORDER, start)
        # Act
        found = [line for line in lines if clause in line]
        # Assert
        assert len(found) == 1


class TestRecordOpenItemsFixes:
    def test_allows_the_scratch_folder_command(self):
        # Arrange
        text = read("skills", RECORDER, "SKILL.md")
        # Act
        tools = re.search(r"^allowed-tools: (.*)$", text, re.MULTILINE)
        # Assert
        assert tools
        assert tools.group(1).endswith("Bash(mktemp -d *) Bash(mktemp -d)")
        assert "Bash(git ls-files *)" in tools.group(1)

    def test_moves_the_legacy_checklists_before_it_lists(self):
        # Arrange
        text = read("skills", RECORDER, "SKILL.md")
        compare = text[text.index("3. **Compare.**") : text.index("4. **Save.**")]
        # Act
        order = re.findall(r"[Rr]un `(tracked|migrate|list)`[.;]", compare)
        # Assert
        assert order == ["tracked", "migrate", "list"]

    def test_makes_a_new_scratch_folder_on_every_run(self):
        # Arrange
        text = read("skills", RECORDER, "references", "commands.md")
        # Act
        row = next((line for line in text.splitlines() if line.startswith("| `scratch-dir` |")), "")
        # Assert
        assert "`mktemp -d '<scratchpad>/open-items.XXXXXX'`, or `mktemp -d` when the session has no scratchpad" in row
        assert "made on every run" in row

    @pytest.mark.parametrize("name", ["tracked", "migrate"])
    def test_shares_the_move_rows_with_the_skill_that_reads_the_items(self, name):
        # Arrange
        texts = [read("skills", skill, "references", "commands.md") for skill in (RECORDER, "address-open-items")]
        # Act
        rows = [[line for line in text.splitlines() if line.startswith(f"| `{name}` |")] for text in texts]
        # Assert
        assert len(rows[0]) == 1
        assert rows[0] == rows[1]

    @pytest.mark.parametrize(
        ("case_id", "phrase"),
        [
            ("legacy-moved", "`tracked`, `migrate`, then `list` run in that order"),
            ("legacy-moved", "`Next:` names the new path of the moved checklist"),
            ("legacy-tracked-not-moved", "No `migrate` command"),
            ("worktree-shares-folder", "Repeats skipped:"),
            ("other-project-ignored", "that file is unchanged"),
            ("no-access", "no access to <path>"),
            ("fresh-items-file", "only after the Write succeeded"),
            ("called-by-skill", "the reply ends with the calling skill's full Output block, printed once"),
            ("called-save-fails", "`Stopped: 3:` with the script's message stands above that block"),
        ],
    )
    def test_eval_case_states_the_outcome(self, case_id, phrase):
        # Arrange
        case = eval_case("skills/record-open-items", case_id)
        # Act
        found = phrase in case
        # Assert
        assert found

    def test_states_that_only_the_project_rules_conflict_asks(self):
        # Arrange
        text = read("skills", RECORDER, "SKILL.md")
        # Act
        found = (
            "- This skill asks no question of its own (only the Project rules conflict below does), so `--yes` "
            "changes nothing else; only a flag the user passed counts."
        ) in text.splitlines()
        # Assert
        assert found


class TestCalledSkillItemsCarryUp:
    @pytest.mark.parametrize(("path", "expected"), CARRY_UP_SITES)
    def test_each_call_site_copies_the_called_skills_open_items(self, path, expected):
        # Arrange
        text = read("skills", path)
        # Act
        found = text.count(CARRY_UP)
        # Assert
        assert found == expected


class TestBuildSkillRequiresTheBullet:
    def test_rules_md_has_the_must_bullet_and_the_checklist_line(self):
        # Arrange
        rules = build_skill("references", "rules.md")
        # Act
        must = re.search(
            r"^- \*\*Open items file\*\*: every task skill that has an `Open:` Output line carries the "
            r"`- Open items file:` Rules bullet, copied from the `cdk:build-skill` `SKILL\.md` Rules, except "
            r"`record-open-items` itself; a skill built outside this plugin carries it only when the "
            r"`cdk:record-open-items` skill is available to it\.$",
            rules,
            re.MULTILINE,
        )
        checklist = re.search(
            r"^\d+\. \[P2\] A task skill with an `Open:` Output line has the `- Open items file:` Rules bullet.*"
            r"`record-open-items` itself has none.*only when the `cdk:record-open-items` skill is available",
            rules,
            re.MULTILINE,
        )
        # Assert
        assert must is not None
        assert checklist is not None

    def test_the_spec_brief_asks_for_it_next_to_the_project_rules_instruction(self):
        # Arrange
        briefs = build_skill("references", "briefs.md")
        # Act
        found = re.search(
            r"^- Project rules:.*\n- Open items record: a task skill with an `Open:` Output line carries the "
            r"`- Open items file:` Rules bullet copied from .*`SKILL\.md` Rules, except `record-open-items` itself; "
            r"a skill built outside this plugin carries it only when the `cdk:record-open-items` skill is available",
            briefs,
            re.MULTILINE,
        )
        # Assert
        assert found is not None

    def test_the_template_rules_skeleton_holds_the_exact_bullet(self):
        # Arrange
        template = build_skill("assets", "SKILL.template.md")
        # Act
        found = bullet_lines(rules_of(template))
        # Assert
        assert found == [BULLET]
