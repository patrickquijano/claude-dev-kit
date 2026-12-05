import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[5]
SCRIPT = ROOT / "skills/build-subagent/scripts/check_agent.py"
AGENTS = sorted(p.name for p in (ROOT / "agents").iterdir() if p.name.endswith(".md"))
BODY = "Read-only reviewer.\n\n## Task\n\n1. Read the inputs.\n\n## Return\n\n```text\nScore: 1\n```\n"
GOOD = f"---\nname: {{name}}\ndescription: Reviews on request.\ntools: Read\ncolor: cyan\n---\n\n{BODY}"
BAD = "---\nname: bad\ncolour: red\npermissionMode: plan\n---\n\n# Heading\n"


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, timeout=30, check=False)


@pytest.fixture
def agents(tmp_path):
    (tmp_path / "good.md").write_text(GOOD.format(name="good"), encoding="utf-8")
    (tmp_path / "bad.md").write_text(BAD, encoding="utf-8")
    return tmp_path


class TestCheckAgentCli:
    def test_exits_0_with_ok_true_for_a_valid_agent(self, agents):
        # Arrange
        file = agents / "good.md"
        # Act
        result = run(str(file), "--scope", "plugin")
        # Assert
        assert (result.returncode, json.loads(result.stdout)["ok"]) == (0, True)

    def test_exits_1_listing_the_findings_of_a_broken_agent(self, agents):
        # Arrange
        file = agents / "bad.md"
        # Act
        result = run(str(file), "--scope", "plugin")
        # Assert
        report = json.loads(result.stdout)
        assert result.returncode == 1
        assert [w["id"] for w in report["warnings"]][:1] == ["unknown-field-near"]
        assert [e["id"] for e in report["errors"]] == [
            "description-missing",
            "scope-ignored",
            "color-missing",
            "role-missing",
            "task-missing",
            "return-missing",
        ]

    def test_exits_2_with_usage_when_no_file_is_given(self):
        # Arrange
        args = []
        # Act
        result = run(*args)
        # Assert
        assert result.returncode == 2
        assert "usage" in result.stderr

    def test_exits_2_when_the_file_does_not_exist(self, agents):
        # Arrange
        file = agents / "missing.md"
        # Act
        result = run(str(file))
        # Assert
        assert result.returncode == 2
        assert "not found" in result.stderr

    def test_exits_2_for_an_unknown_scope(self, agents):
        # Arrange
        file = agents / "good.md"
        # Act
        result = run(str(file), "--scope", "bogus")
        # Assert
        assert result.returncode == 2
        assert "usage" in result.stderr


class TestRepoAgents:
    @pytest.mark.parametrize("name", AGENTS)
    def test_passes_check_agent(self, name):
        # Arrange
        file = ROOT / "agents" / name
        # Act
        result = run(str(file), "--scope", "plugin")
        # Assert
        assert (result.returncode, json.loads(result.stdout)["ok"]) == (0, True)

    def test_only_the_plain_request_agents_use_use_proactively(self):
        # Arrange
        expected = ["change-verifier", "codebase-explorer", "implementation-planner", "topic-researcher"]
        # Act
        proactive = []
        for name in AGENTS:
            text = (ROOT / "agents" / name).read_text(encoding="utf-8")
            match = re.search(r"^description:\s*(.*)$", text, re.MULTILINE)
            if match and re.sub(r"^[\"']", "", match.group(1)).startswith("Use proactively"):
                proactive.append(name.removesuffix(".md"))
        # Assert
        assert sorted(proactive) == expected
