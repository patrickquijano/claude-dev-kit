import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
TRIAGE = "skills/triage-github-project-items"
REFINE = "skills/refine-github-project-backlog"
MANAGE = "skills/manage-github-project-items"


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def section(text, heading):
    return text.split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]


def frontmatter(path):
    return read(path).split("---\n", 2)[1]


class TestProjectRules:
    @pytest.mark.parametrize(
        "sentence",
        [
            "A running `cdk` skill's own step covers its commit, push, merge, issue, and release actions with no ask, ",
            "Outside a running skill's own step, commit only when the user explicitly asks.",
        ],
    )
    def test_boundaries_let_a_skill_step_commit(self, sentence):
        # Arrange
        text = read(".claude/CLAUDE.md")
        # Act
        boundaries = section(text, "Boundaries")
        # Assert
        assert sentence in boundaries

    def test_the_one_maintenance_bullet_lets_a_skill_fix_memory_step_save(self):
        # Arrange
        text = read(".claude/CLAUDE.md")
        # Act
        bullets = [line for line in section(text, "Maintenance").splitlines() if line.startswith("- ")]
        # Assert
        assert len(bullets) == 1
        assert "only when it recurs or blocks the workflow;" in bullets[0]
        assert bullets[0].endswith("A running `cdk` skill's own fix-memory step saves its memory as that step says.")


class TestEvalFrontmatter:
    @pytest.mark.parametrize(
        ("path", "line"),
        [
            ("evals/update-editorconfig-reports-open/graders/no-reentry.md", "focus: trace"),
            ("evals/audit-code-asks-scope/prompt.md", "tags: [headless]"),
        ],
    )
    def test_declares_the_key(self, path, line):
        # Arrange
        target = path
        # Act
        keys = frontmatter(target).splitlines()
        # Assert
        assert line in keys


class TestSchemaConfirmedNotes:
    @pytest.mark.parametrize(
        ("path", "sentence"),
        [
            (
                f"{TRIAGE}/references/command-cookbook.md",
                (
                    "input `issueId` and `issueField{fieldId, singleSelectOptionId}` confirmed by schema introspection "
                    "on 2026-12-29, never run live"
                ),
            ),
            (
                f"{TRIAGE}/references/command-cookbook.md",
                (
                    "introspection on 2026-12-29 confirmed the input field names and that a draft can carry assignees. "
                    "No live draft write has been run, so keep the read-back;"
                ),
            ),
            (
                f"{TRIAGE}/references/command-cookbook.md",
                (
                    "not the item id (confirmed by schema). Whether `item-edit --title/--body` takes that same id is "
                    "Unverified:"
                ),
            ),
            (
                f"{TRIAGE}/SKILL.md",
                (
                    "draft assignees by the draft mutation (confirmed by schema, never run live: labeled so in the "
                    "preview and the report)"
                ),
            ),
            (
                f"{TRIAGE}/references/triage-rules.md",
                "that mutation is confirmed by schema only: no live draft write has been run.",
            ),
            (
                f"{TRIAGE}/references/evals.md",
                "the mutation call is labeled confirmed by schema, never run live; a read-back follows",
            ),
            (
                f"{REFINE}/references/command-cookbook.md",
                (
                    "draft assignees are set only through that mutation (`assigneeIds`, confirmed by schema "
                    "introspection on 2026-12-29; no live draft write has been run)."
                ),
            ),
            (
                f"{MANAGE}/SKILL.md",
                "assignees on a draft only through the draft mutation (confirmed by schema, never run live);",
            ),
            (
                f"{MANAGE}/references/command-cookbook.md",
                (
                    "Whether `item-edit --title/--body` takes that same id is Unverified: confirm on one draft "
                    "before writing."
                ),
            ),
            (
                f"{MANAGE}/references/command-cookbook.md",
                "node selections passed schema validation on 2026-12-29",
            ),
            (
                f"{MANAGE}/references/command-cookbook.md",
                ("(`assigneeIds`, confirmed by schema introspection on 2026-12-29; no live draft write has been run)."),
            ),
            (
                f"{MANAGE}/references/field-classification.md",
                "only through `updateProjectV2DraftIssue` (confirmed by schema, never run live).",
            ),
        ],
    )
    def test_states_what_the_schema_confirmed(self, path, sentence):
        # Arrange
        text = read(path)
        # Act
        found = sentence in text
        # Assert
        assert found, f"{path} lacks: {sentence}"

    def test_keeps_the_issue_field_write_by_item_edit_unverified(self):
        # Arrange
        text = read(f"{TRIAGE}/references/command-cookbook.md")
        # Act
        note = re.search(r"^- Priority as an owner issue field: [^\n]*$", text, re.MULTILINE)
        # Assert
        assert note
        assert "whether `item-edit` can write an issue field is Unverified." in note.group(0)
        assert "confirmed by schema introspection on 2026-12-29, never run live" in note.group(0)
