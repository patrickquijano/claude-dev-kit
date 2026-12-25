"""Policy tests for the repo's own documents: the security policy and the README host CLI claims."""

import re

import pytest
from support import ROOT

README = (ROOT / "README.md").read_text(encoding="utf-8")
COMPATIBILITY = README.split("\n## Compatibility\n", 1)[1].split("\n## ", 1)[0]


def skills_running(cli):
    """Names the skills whose command table or script runs `cli`."""
    command = re.compile(rf"`{cli} (?:api|auth|ci|issue|label|mr|pr|project|release|repo|run|search|workflow)\b")
    # A script only runs a CLI if it can start a process; naming the program in a list is not running it.
    starts_processes = re.compile(r"(?m)^(?:import|from) subprocess\b")
    found = []
    for skill in sorted(path for path in (ROOT / "skills").iterdir() if (path / "SKILL.md").is_file()):
        tables = skill.glob("references/commands.md")
        scripts = skill.glob("scripts/*.py")
        sources = [path.read_text(encoding="utf-8") for path in scripts]
        if any(command.search(path.read_text(encoding="utf-8")) for path in tables) or any(
            f'"{cli}"' in source and starts_processes.search(source) for source in sources
        ):
            found.append(skill.name)
    return found


def bullets_naming(cli):
    return "\n".join(line for line in COMPATIBILITY.split("\n") if line.startswith("- ") and f"`{cli}`" in line)


class TestReadmeNamesEverySkillThatRunsAHostCli:
    @pytest.mark.parametrize("cli", ["glab", "gh"])
    def test_finds_skills_to_check(self, cli):
        # Arrange / Act
        skills = skills_running(cli)
        # Assert
        assert skills, f"no skill found running {cli}, so the README check would be skipped"

    @pytest.mark.parametrize("skill", skills_running("glab"))
    def test_glab(self, skill):
        # Arrange
        bullets = bullets_naming("glab")
        group = "merge-request" in skill and "GitLab merge request skills" in bullets
        # Act
        named = f"/cdk:{skill}`" in bullets
        # Assert
        assert named or group, f"README Compatibility does not say {skill} uses glab"

    @pytest.mark.parametrize("skill", skills_running("gh"))
    def test_gh(self, skill):
        # Arrange
        bullets = bullets_naming("gh")
        group = "pull-request" in skill and "pull request skills" in bullets
        # Act
        named = f"/cdk:{skill}`" in bullets
        # Assert
        assert named or group, f"README Compatibility does not say {skill} uses gh"


class TestSecurityPolicy:
    def test_sends_reports_to_private_vulnerability_reporting(self):
        # Arrange
        path = ROOT / "SECURITY.md"
        # Act
        text = path.read_text(encoding="utf-8")
        # Assert
        assert "https://github.com/patrickquijano/claude-dev-kit/security/advisories/new" in text

    def test_supports_the_latest_release_only(self):
        # Arrange
        path = ROOT / "SECURITY.md"
        # Act
        text = path.read_text(encoding="utf-8")
        # Assert
        assert re.search(r"(?m)^Only the latest release gets security fixes\.$", text)

    def test_is_linked_from_the_readme(self):
        # Arrange / Act
        link = re.search(r"\]\(SECURITY\.md\)", README)
        # Assert
        assert link, "README.md does not link SECURITY.md"


class TestDevelopmentCommands:
    def test_installs_the_python_tools_before_the_first_script_that_runs_them(self):
        # Arrange
        block = README.split("\n## Development\n", 1)[1].split("```", 2)[1]
        commands = [line.split("#")[0].strip() for line in block.split("\n")]
        # Act
        install = commands.index("pip install -r requirements-dev.txt")
        first_use = min(commands.index("pnpm run format"), commands.index("pnpm run lint"), commands.index("pnpm test"))
        # Assert
        assert install < first_use
