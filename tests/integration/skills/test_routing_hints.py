"""Skills a model tends to skip on a short request say in `when_to_use` to load them first."""

import re

import pytest
from support import ROOT

HINTED = {
    "build-docker-compose": "write or review a Compose file",
    "build-dockerfile": "write or review a Dockerfile",
    "build-skill": "make or change a skill",
    "update-rules": "add or change a rule",
}


class TestRoutingHints:
    @pytest.mark.parametrize(("skill", "request_text"), sorted(HINTED.items()))
    def test_says_to_load_the_skill_first(self, skill, request_text):
        # Arrange
        text = (ROOT / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
        # Act
        hint = re.search(r"(?m)^when_to_use: '(.*)'$", text)
        # Assert
        assert hint
        assert request_text in hint[1]
        assert "rather than" in hint[1]

    @pytest.mark.parametrize(
        ("skill", "scope_text"),
        [
            ("build-skill", "Not for turning a repeated workflow into a skill (build-workflow-skill)"),
            ("update-rules", "CLAUDE.md or .claude/rules"),
        ],
    )
    def test_hint_states_the_skill_scope(self, skill, scope_text):
        # Arrange
        text = (ROOT / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
        # Act
        hint = re.search(r"(?m)^when_to_use: '(.*)'$", text)
        # Assert
        assert hint
        assert scope_text in hint[1]

    @pytest.mark.parametrize("skill", sorted(HINTED))
    def test_keeps_the_listing_text_within_400_characters(self, skill):
        # Arrange
        text = (ROOT / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
        # Act
        values = re.findall(r"(?m)^(?:description|when_to_use): (.*)$", text)
        # Assert
        assert sum(len(value.strip("'")) for value in values) <= 400

    @pytest.mark.parametrize("skill", sorted(HINTED))
    def test_compatibility_names_the_extra_key(self, skill):
        # Arrange
        text = (ROOT / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
        # Act
        line = re.search(r"(?m)^compatibility: .*$", text)[0]
        # Assert
        assert "when_to_use" in line
