import re

import pytest
from support import ROOT

STOP_SKILLS = [
    "cherry-pick-commits",
    "create-git-tag",
    "create-github-release",
    "manage-github-project",
    "manage-github-project-items",
    "push-tags",
    "refine-github-project-backlog",
    "report-github-project",
    "setup-git",
    "triage-github-project-items",
    "update-statusline",
]
REST_SKILLS = [
    "address-github-pull-request-review",
    "create-github-issue",
    "merge-github-pull-request",
    "open-github-pull-request",
    "review-github-pull-request",
    "update-changelog",
]
NOTE_SKILLS = ["switch-branch"]
ALL_CLOUD_SKILLS = sorted(STOP_SKILLS + REST_SKILLS + NOTE_SKILLS)
GRANT = "Bash(printenv CLAUDE_CODE_REMOTE)"
BANNED = re.compile(r"gh (pr|issue|repo|project|auth) |graphql", re.IGNORECASE)


def skill_text(name):
    return (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")


def commands_text(name):
    return (ROOT / "skills" / name / "references" / "commands.md").read_text(encoding="utf-8")


class TestCloudSessionRules:
    def test_exactly_the_planned_skills_carry_a_cloud_rule(self):
        # Arrange
        found = sorted(
            path.parent.name
            for path in (ROOT / "skills").glob("*/SKILL.md")
            if re.search(r"^- Cloud session:", path.read_text(encoding="utf-8"), re.MULTILINE)
        )
        # Act
        expected = ALL_CLOUD_SKILLS
        # Assert
        assert found == expected

    @pytest.mark.parametrize("name", ALL_CLOUD_SKILLS)
    def test_the_environment_check_is_pre_approved(self, name):
        # Arrange
        text = skill_text(name)
        # Act
        granted = GRANT in re.search(r"^allowed-tools: (.*)$", text, re.MULTILINE).group(1)
        # Assert
        assert granted, f"{name} must pre-approve {GRANT}"

    @pytest.mark.parametrize("name", STOP_SKILLS)
    def test_a_stop_skill_stops_with_a_named_reason(self, name):
        # Arrange
        text = skill_text(name)
        # Act
        stops = re.search(r"`true` → `Result: stopped`, `Stopped: 1: cloud session: [^`]+`", text)
        # Assert
        assert stops is not None

    @pytest.mark.parametrize("name", REST_SKILLS)
    def test_a_rest_skill_lists_cloud_rows_with_no_graphql_or_porcelain(self, name):
        # Arrange
        commands = commands_text(name)
        section = commands.split("## Cloud rows", 1)[1] if "## Cloud rows" in commands else ""
        rows = [line for line in section.splitlines() if line.startswith("| `")]
        # Act
        commands_column = [row.split("|")[2] for row in rows]
        banned = [cell for cell in commands_column if BANNED.search(cell)]
        # Assert
        assert rows != []
        assert banned == []

    @pytest.mark.parametrize("name", ["push-commits", "push-tags", "create-git-tag", "switch-branch"])
    def test_a_cloud_probe_row_exists_where_the_skill_branches_on_it(self, name):
        # Arrange
        commands = commands_text(name)
        # Act
        row = re.search(r"^\| `cloud` \| `printenv CLAUDE_CODE_REMOTE` \|", commands, re.MULTILINE)
        # Assert
        assert row is not None
