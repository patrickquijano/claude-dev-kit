import re

import pytest
from support import ROOT

SKILLS_DIR = ROOT / "skills"
ANCHOR = "the project's win, because the repo owner's rules are the source of truth"
BULLET = re.compile(
    r"^- Project rules: if the project you are running in \(the working directory's repo, not this plugin\) has "
    r"instructions \(`CLAUDE\.md`, `AGENTS\.md`, `\.claude/rules/`\)",
    re.MULTILINE,
)
NAMES = sorted(entry.name for entry in SKILLS_DIR.iterdir() if entry.is_dir())


def read(*parts):
    return SKILLS_DIR.joinpath(*parts).read_text(encoding="utf-8")


def first_match(pattern, text, flags=0, group=0):
    match = re.search(pattern, text, flags)
    return match.group(group) if match else ""


class TestProjectRulesClause:
    @pytest.mark.parametrize("name", NAMES)
    def test_carries_the_project_rules_bullet_once_inside_rules(self, name):
        # Arrange
        text = read(name, "SKILL.md")
        rules = first_match(r"^## Rules\n([\s\S]*?)(?=^## )", text, re.MULTILINE, 1)
        # Act
        found = [BULLET.search(rules) is not None, rules.count(ANCHOR), text.count(ANCHOR)]
        # Assert
        assert found == [True, 1, 1]

    def test_no_skill_reference_repeats_the_clause(self):
        # Arrange
        # Act
        found = []
        for name in NAMES:
            for path in (SKILLS_DIR / name).rglob("*"):
                file = path.relative_to(SKILLS_DIR / name).as_posix()
                if file.endswith(".md") and file != "SKILL.md" and ANCHOR in read(name, file):
                    found.append(f"{name}/{file}")
        # Assert
        assert found == []

    def test_the_clause_names_no_path_of_this_plugin_repo(self):
        # Arrange
        clause = first_match(r"^- Project rules:.*$", read("build-skill", "SKILL.md"), re.MULTILINE)
        # Act
        found = re.search(r"skills/|agents/|hooks/|\.claude-plugin", clause) is not None
        # Assert
        assert found is False

    def test_build_skill_rules_and_the_spec_brief_require_the_clause(self):
        # Arrange
        rules = read("build-skill", "references", "rules.md")
        briefs = read("build-skill", "references", "briefs.md")
        # Act
        found = [
            re.search(r"\*\*Project rules\*\*: a skill's Rules section carries one bullet", rules) is not None,
            re.search(r"\[P1\]", rules) is not None,
            re.search(r"Project rules:", briefs) is not None,
        ]
        # Assert
        assert found == [True, True, True]

    def test_build_skill_step_6_reads_the_project_instructions_before_writing(self):
        # Arrange
        text = read("build-skill", "SKILL.md")
        # Act
        found = re.search(r"the build reads the working directory's project instructions first", text) is not None
        # Assert
        assert found is True

    def test_project_instructions_rank_above_skill_defaults_in_claude_md_matching_the_skill_bullet(self):
        # Arrange
        claude_md = (ROOT / ".claude" / "CLAUDE.md").read_text(encoding="utf-8")
        order = first_match(r"^- Order:.*$", claude_md, re.MULTILINE)
        clause = first_match(r"^- Project rules:.*$", read("build-skill", "SKILL.md"), re.MULTILINE)
        # Act
        found = [
            "safety stops > project rules (path-scoped rule > this file > unconditional rules" in order,
            order.endswith("> running `cdk` skill's defaults."),
            ANCHOR in clause,
            "A project rule never lowers this skill's safety stops." in clause,
        ]
        # Assert
        assert found == [True, True, True, True]
