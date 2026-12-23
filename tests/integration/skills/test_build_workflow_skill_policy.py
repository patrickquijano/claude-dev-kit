import re

from support import ROOT


def output_block():
    text = (ROOT / "skills" / "build-workflow-skill" / "SKILL.md").read_text(encoding="utf-8")
    return re.search(r"^## Output\n\n```text\n(.*?)^```", text, re.MULTILINE | re.DOTALL)[1]


class TestBuildWorkflowSkillPolicy:
    def test_keeps_several_open_items_on_the_open_line(self):
        # Arrange
        block = output_block()

        # Act
        lines = block.splitlines()

        # Assert
        assert "Open: <item: reason>, … | none" in lines
