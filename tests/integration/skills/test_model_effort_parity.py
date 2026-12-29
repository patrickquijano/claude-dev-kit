import re

import pytest
from support import ROOT

# The two copies of model-effort.md stay byte-identical: change both together.
PINNED = ["audit-subagent", "build-subagent"]
PAIR = re.compile(r"^\| (\d+) \| (haiku|sonnet|opus) / (low|medium|high|xhigh) \|", re.MULTILINE)
LADDER = [
    ("haiku", "low"),
    ("haiku", "medium"),
    ("haiku", "high"),
    ("sonnet", "low"),
    ("sonnet", "medium"),
    ("sonnet", "high"),
    ("sonnet", "xhigh"),
    ("opus", "low"),
    ("opus", "medium"),
    ("opus", "high"),
    ("opus", "xhigh"),
]


def copy(skill):
    return ROOT / "skills" / skill / "references" / "model-effort.md"


def holders():
    return sorted(entry.name for entry in (ROOT / "skills").iterdir() if copy(entry.name).exists())


class TestModelEffortCopies:
    def test_are_held_by_exactly_the_pinned_skills(self):
        # Act
        found = holders()
        # Assert
        assert found == PINNED

    def test_are_byte_identical_in_every_holder(self):
        # Arrange
        reference = copy(PINNED[0]).read_bytes()
        # Act
        differing = [skill for skill in PINNED if copy(skill).read_bytes() != reference]
        # Assert
        assert len(reference) > 0, "reference copy is empty"
        assert differing == []

    def test_list_the_pairs_from_lowest_to_highest_so_a_step_is_the_next_row(self):
        # Arrange
        text = copy(PINNED[0]).read_text(encoding="utf-8")
        # Act
        pairs = PAIR.findall(text)
        # Assert
        assert pairs == [(str(number), *pair) for number, pair in enumerate(LADDER, start=1)]

    @pytest.mark.parametrize("skill", PINNED)
    def test_are_linked_from_the_skill(self, skill):
        # Arrange
        body = (ROOT / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
        # Act
        files = body.split("\n## Files\n")[1].split("\n## Output\n")[0]
        # Assert
        assert "${CLAUDE_SKILL_DIR}/references/model-effort.md" in files
