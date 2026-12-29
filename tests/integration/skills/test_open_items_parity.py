from support import ROOT

PINNED = ["address-open-items", "record-open-items"]


def copy(skill):
    return ROOT / "skills" / skill / "scripts" / "open_items.py"


def holders():
    return sorted(entry.name for entry in (ROOT / "skills").iterdir() if copy(entry.name).exists())


class TestOpenItemsScriptCopies:
    def test_are_held_by_exactly_the_pinned_skills(self):
        # Arrange
        expected = sorted(PINNED)
        # Act
        found = holders()
        # Assert
        assert found == expected

    def test_are_byte_identical_in_every_holder(self):
        # Arrange
        reference = copy(PINNED[0]).read_bytes()
        # Act
        differing = [skill for skill in PINNED if copy(skill).read_bytes() != reference]
        # Assert
        assert len(reference) > 0, "reference copy is empty"
        assert differing == []
