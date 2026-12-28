import re

import pytest
from support import ROOT

SKILLS_DIR = ROOT / "skills"
PREFIX = "- Open items file:"
BULLET = (
    "- Open items file: when `Open:` is not `none`, print the Output, then invoke the `cdk:record-open-items` skill "
    "(fallback: run the record-open-items skill) with those items, because the list is lost when the session ends. "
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
    ("build-hook", "11. ", "nothing else but the open-items record in Rules."),
    ("build-subagent", "12. ", "nothing else but the open-items record in Rules."),
    ("update-gitignore", "6. ", "nothing else but the open-items record in Rules."),
    ("build-format-lint-hooks", "8. ", "Output block last (only the open-items record in Rules runs after it)."),
    ("build-skill", "10. ", "Only the open-items record in Rules runs after it."),
    ("build-workflow-skill", "8. ", "(only the open-items record in Rules runs after it)"),
    ("commit-push-changes", "4. ", "Only the open-items record in Rules runs after it."),
    ("draft-prompt", "5. ", "only the open-items record in Rules runs after it."),
    ("draft-prompt", "- Draft only.", "(the open-items record in Rules aside)."),
    ("report-github-project", "- Read-only", "posts nothing (the open-items record in Rules aside)."),
    ("update-readme", "- Score-only", "Score-only never writes (the open-items record in Rules aside)."),
    ("update-rules", "- Write only", "Score-only never writes (the open-items record in Rules aside)."),
    ("manage-github-project", "- No step spawns", "(the open-items record in Rules aside)."),
    *(
        (name, "- This skill itself never", "(and, by the open-items record in Rules, files under `.claude/open/`).")
        for name in ("review-github-pull-request", "review-gitlab-merge-request")
    ),
    ("setup-spec-kit", "- Steps 1-2 stops", "and end (only the open-items record in Rules runs after it)."),
    ("setup-devcontainer", "- Any stop from", "and end (only the open-items record in Rules runs after it)."),
    ("setup-graphify", "- Pre-flight or CLI", "and end (only the open-items record in Rules runs after it)."),
    ("setup-formatters", "- Pre-flight stop", "and end (only the open-items record in Rules runs after it)."),
    ("setup-linters", "- Pre-flight stop", "and end. Only the open-items record in Rules runs after it."),
]
RECORDER_WORDING = [
    ("- Never write a secret value", "or repeat it in the reply; replace it with `[redacted]`"),
    ("- No user to answer", "write nothing, `Result: stopped`, `Stopped: <step>: cannot interact`."),
    ("2. **Collect.**", "the last `Open:` list printed in this conversation that is not this skill's own report."),
    ("2. **Collect.**", "Items written in the user's request count as pasted input; a request phrase alone"),
    ("2. **Collect.**", "or a note that only reports ignored instruction-like text."),
    ("   A missing `impact`", "A copied `where` stays a list, and a saved `unknown` is `[]`."),
    ("4. **Save.**", "Write the JSON list with the Write tool, never through a shell command,"),
    ("4. **Save.**", "Then run `add`, even when every item matches a saved one;"),
    ("5. **Report.**", "a line with no `add` result to fill it is `none`. Every stop prints it too."),
]


CARRY_UP = "Its `Open:` items join this skill's `Open:`."
# (file under skills/, how many called-skill sites in it carry the sentence)
CARRY_UP_SITES = [
    ("address-open-items/SKILL.md", 2),
    ("address-github-pull-request-review/references/flow.md", 1),
    ("address-gitlab-merge-request-review/references/flow.md", 1),
    ("review-code-changes/SKILL.md", 2),
    ("review-github-pull-request/SKILL.md", 2),
    ("review-gitlab-merge-request/SKILL.md", 2),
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
        assert tools.group(1).endswith("Bash(mktemp -d)")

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
