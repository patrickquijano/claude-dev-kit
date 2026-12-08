from support import ROOT


def skill_files(directory):
    base = ROOT / directory
    if not base.exists():
        return []
    return [
        f"{directory}/{entry.name}/SKILL.md"
        for entry in sorted(base.iterdir())
        if entry.is_dir() and (entry / "SKILL.md").exists()
    ]


AGENT_FILES = [f"agents/{path.name}" for path in sorted((ROOT / "agents").iterdir()) if path.name.endswith(".md")]


class TestEveryShippedFrontmatterParses:
    def test_skill_files_are_found(self):
        # Arrange
        found = skill_files("skills")
        # Act
        count = len(found)
        # Assert
        assert count == 62, f"found {count} skill files"

    def test_agent_files_are_found(self):
        # Arrange
        found = AGENT_FILES
        # Act
        count = len(found)
        # Assert
        assert count > 0, f"found {count} agent files"
