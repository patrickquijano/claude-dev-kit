import re

import pytest
from support import ROOT

SKILLS = [
    "audit-code",
    "build-hook",
    "build-github-action",
    "build-github-workflow",
    "build-gitlab-ci",
    "build-dockerfile",
    "build-docker-compose",
    "build-docker-swarm-compose",
    "setup-devcontainer",
    "upgrade-dependencies",
]


def read(skill, file):
    return (ROOT / "skills" / skill / file).read_text(encoding="utf-8")


def list_files(directory):
    return sorted(p for p in directory.rglob("*") if p.is_file() and "__pycache__" not in p.parts)


def top_level_scope_lines(text):
    """Counts lines starting with `Write scope:` that sit outside any fenced block."""
    fence = None
    count = 0
    for line in text.split("\n"):
        match = re.match(r"^\s*(`{3,}|~{3,})", line)
        if match:
            if fence is None:
                fence = match.group(1)
            elif match.group(1)[0] == fence[0] and len(match.group(1)) >= len(fence):
                fence = None
        elif fence is None and line.startswith("Write scope:"):
            count += 1
    return count


class TestSkillsRouteTheirWritesThroughImplementSpec:
    @pytest.mark.parametrize("skill", SKILLS)
    def test_names_implement_spec_and_its_briefs_file(self, skill):
        # Arrange
        text = read(skill, "SKILL.md")
        # Act
        names = "cdk:implement-spec" in text
        briefs = "references/briefs.md" in text
        # Assert
        assert names, "cdk:implement-spec missing"
        assert briefs, "references/briefs.md missing"

    @pytest.mark.parametrize("skill", SKILLS)
    def test_briefs_md_has_both_sections_and_one_top_level_write_scope(self, skill):
        # Arrange
        text = read(skill, "references/briefs.md")
        # Act
        scopes = top_level_scope_lines(text)
        # Assert
        assert re.search(r"^## Spec brief$", text, re.MULTILINE)
        assert re.search(r"^## Fix-round variant$", text, re.MULTILINE)
        assert scopes == 1

    @pytest.mark.parametrize("skill", SKILLS)
    def test_names_neither_the_planner_nor_the_implementer_agent(self, skill):
        # Arrange
        files = list_files(ROOT / "skills" / skill)
        # Act
        hits = [
            file
            for file in files
            if re.search(r"cdk:implementation-planner|cdk:plan-implementer", file.read_text(encoding="utf-8"))
        ]
        # Assert
        assert hits == []


class TestSkillSpecificDelegationWording:
    @pytest.mark.parametrize("skill", ["build-dockerfile", "build-docker-compose", "build-docker-swarm-compose"])
    def test_drops_the_own_writes_line(self, skill):
        # Arrange
        text = read(skill, "SKILL.md")
        # Act
        found = "Writes and AskUserQuestion happen here only" in text
        # Assert
        assert found is False

    def test_setup_devcontainer_drops_the_own_writes_line_and_names_the_env_exception(self):
        # Arrange
        text = read("setup-devcontainer", "SKILL.md")
        # Act
        old = "Only this skill asks the user (AskUserQuestion) and writes files" in text
        # Assert
        assert old is False
        assert re.search(
            r"^- Every write in steps [^\n]*except `\.env`\.[^\n]*missing-`\.env` write", text, re.MULTILINE
        )

    def test_build_docker_compose_contains_no_dclint_fix(self):
        # Arrange
        files = list_files(ROOT / "skills" / "build-docker-compose")
        # Act
        hits = [file for file in files if "dclint-fix" in file.read_text(encoding="utf-8")]
        # Assert
        assert hits == []

    def test_upgrade_dependencies_keeps_its_dirty_tree_stop(self):
        # Arrange
        text = read("upgrade-dependencies", "SKILL.md")
        # Act
        found = re.search(r"`dirty-tree` not empty → stop", text) is not None
        # Assert
        assert found, "dirty-tree stop missing"

    def test_update_statusline_does_not_name_implement_spec(self):
        # Arrange
        path = ROOT / "skills" / "update-statusline" / "SKILL.md"
        # Act
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        # Assert
        assert len(text) > 0, "SKILL.md missing"
        assert ("cdk:implement-spec" in text) is False
