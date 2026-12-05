import json
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[5] / "skills" / "build-hook" / "assets" / "hook_template.py"


def run(input_text, script=SCRIPT):
    return subprocess.run(
        [sys.executable, str(script)],
        input=input_text,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
        check=False,
    )


class TestHookTemplateCli:
    def test_runs_through_a_symlink_to_the_script(self, tmp_path):
        # Arrange
        link = tmp_path / "link.py"
        link.symlink_to(SCRIPT)
        # Act
        result = run('{"hook_event_name":"Stop"}', link)
        # Assert
        assert result.returncode == 0
        assert json.loads(result.stdout) == {"systemMessage": "Stop: 0 steps ok"}

    def test_exits_0_with_one_json_line_for_a_valid_event(self):
        # Arrange
        text = '{"hook_event_name":"PreToolUse","tool_name":"Bash","tool_input":{"command":"ls"}}'
        # Act
        result = run(text)
        # Assert
        assert result.returncode == 0
        assert json.loads(result.stdout) == {"systemMessage": "PreToolUse: 0 steps ok"}

    def test_exits_1_with_one_stderr_line_on_invalid_json(self):
        # Arrange / Act
        result = run("garbage")
        # Assert
        assert result.returncode == 1
        assert len(result.stderr.strip().split("\n")) == 1
        assert result.stdout == ""

    def test_exits_1_when_hook_event_name_is_missing(self):
        # Arrange / Act
        result = run("{}")
        # Assert
        assert result.returncode == 1
        assert "hook_event_name" in result.stderr
