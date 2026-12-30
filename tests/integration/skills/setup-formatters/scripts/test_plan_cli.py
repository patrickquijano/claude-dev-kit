import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[5]
SKILLS = ["setup-formatters", "setup-linters"]


def script(skill):
    return ROOT / "skills" / skill / "scripts" / "plan.py"


def run(skill, stdin, cwd):
    return subprocess.run(
        [sys.executable, str(script(skill))], input=stdin, capture_output=True, timeout=60, check=False, cwd=cwd
    )


def documented_example(skill):
    flow = (ROOT / "skills" / skill / "references" / "flow.md").read_text(encoding="utf-8")
    return flow.split("```json\n", 1)[1].split("\n```", 1)[0]


@pytest.mark.parametrize("skill", SKILLS)
class TestPlanCli:
    def test_prints_the_documented_example_and_writes_no_file(self, skill, tmp_path):
        # Arrange
        example = documented_example(skill)
        tool = json.loads(example)["tools"][0]
        # Act
        result = run(skill, example.encode(), tmp_path)
        # Assert
        lines = result.stdout.decode().splitlines()
        assert (result.returncode, result.stderr, lines[0]) == (0, b"", "Plan:")
        assert lines[-1] == f"Config sources: {tool['tool']}: {tool['source']} (read)"
        assert any(line.startswith(f"- {tool['tool']} ({', '.join(tool['types'])}): ") for line in lines)
        assert any(line.startswith("- Turned off: ") for line in lines) == (skill == "setup-linters")
        assert list(tmp_path.iterdir()) == []

    def test_exits_2_with_nothing_on_stdout_for_an_incomplete_input(self, skill, tmp_path):
        # Arrange
        data = {"install": [], "create": [], "tools": []}
        # Act
        result = run(skill, json.dumps(data).encode(), tmp_path)
        # Assert
        assert (result.returncode, result.stdout) == (2, b"")
        assert result.stderr.decode().splitlines() == ["plan: tools: must not be empty"]

    @pytest.mark.parametrize("stdin", [b"", b"not json", b'"\xff"'], ids=["empty", "text", "not utf-8"])
    def test_exits_2_with_one_line_for_invalid_json(self, skill, stdin, tmp_path):
        # Arrange / Act
        result = run(skill, stdin, tmp_path)
        # Assert
        assert (result.returncode, result.stdout) == (2, b"")
        assert len(result.stderr.decode().splitlines()) == 1


def test_both_copies_are_byte_identical():
    # Arrange
    linters = script("setup-linters").read_bytes()
    # Act
    formatters = script("setup-formatters").read_bytes()
    # Assert
    assert linters == formatters
