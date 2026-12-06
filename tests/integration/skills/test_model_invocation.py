import re

import pytest
from support import ROOT

EXPLICIT_ONLY = {"update-statusline"}
FLAG = re.compile(r"^disable-model-invocation:", re.MULTILINE)


def frontmatter(path):
    text = path.read_text(encoding="utf-8")
    return text.split("\n---", 1)[0]


SKILLS = sorted(path.parent.name for path in (ROOT / "skills").glob("*/SKILL.md"))


class TestModelInvocation:
    @pytest.mark.parametrize("name", [n for n in SKILLS if n not in EXPLICIT_ONLY])
    def test_skill_can_be_called_by_a_thread(self, name):
        # Arrange
        head = frontmatter(ROOT / "skills" / name / "SKILL.md")
        # Act
        flagged = FLAG.search(head)
        # Assert
        assert flagged is None, f"{name} must not set disable-model-invocation (project threads cannot run it)"

    @pytest.mark.parametrize("name", sorted(EXPLICIT_ONLY))
    def test_user_scope_skill_stays_explicit_only(self, name):
        # Arrange
        head = frontmatter(ROOT / "skills" / name / "SKILL.md")
        # Act
        flagged = re.search(r"^disable-model-invocation: true$", head, re.MULTILINE)
        # Assert
        assert flagged is not None, f"{name} edits user-level config and stays explicit-only"

    def test_every_explicit_only_skill_exists(self):
        # Arrange
        listed = EXPLICIT_ONLY
        # Act
        missing = sorted(listed - set(SKILLS))
        # Assert
        assert missing == [], f"explicit-only skills not found: {missing}"
