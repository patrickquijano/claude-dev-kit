from pathlib import Path

from support import load_script

mod = load_script("skills/build-subagent/scripts/check_agent.py")
ROOT = Path(__file__).resolve().parents[3]


def skill_files(directory):
    base = ROOT / directory
    if not base.exists():
        return []
    return [
        f"{directory}/{entry.name}/SKILL.md"
        for entry in sorted(base.iterdir())
        if entry.is_dir() and (entry / "SKILL.md").exists()
    ]


AGENT_FILES = [f"agents/{p.name}" for p in sorted((ROOT / "agents").iterdir()) if p.name.endswith(".md")]
FILES = [*skill_files("skills"), *skill_files(".claude/skills"), *AGENT_FILES]


def failures(parse):
    failed = []
    for file in FILES:
        try:
            parse((ROOT / file).read_text(encoding="utf-8"))
        except Exception as err:  # collect every parse failure to report them together
            failed.append(f"{file}: {err}")
    return failed


class TestCheckAgentFrontmatterParse:
    def test_check_agent_parse_frontmatter_accepts_every_skill_and_agent_file(self):
        # Arrange
        parse = mod.parse_frontmatter
        # Act
        failed = failures(parse)
        # Assert
        assert failed == [], "\n".join(failed)
