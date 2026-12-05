import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[5] / "skills" / "update-statusline" / "assets" / "statusline.py"
ESC = chr(27)


@pytest.fixture
def home(tmp_path):
    path = tmp_path / "home"
    path.mkdir()
    return path


@pytest.fixture
def run(home):
    def _run(payload, env=None):
        child_env = {**os.environ, "NO_COLOR": "1", "HOME": str(home)}
        for name in (
            "CLAUDE_CODE_AUTO_COMPACT_WINDOW",
            "DISABLE_AUTO_COMPACT",
            "GIT_DIR",
            "GIT_WORK_TREE",
            "GIT_INDEX_FILE",
        ):
            child_env.pop(name, None)
        child_env.update(env or {})
        return subprocess.run(
            [sys.executable, str(SCRIPT)],
            input=payload,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=30,
            env=child_env,
            check=False,
        )

    return _run


class TestStatuslineCli:
    def test_prints_the_directory_and_model_from_the_stdin_payload(self, run, tmp_path):
        # Arrange
        payload = json.dumps({"cwd": str(tmp_path), "model": {"display_name": "Model"}})
        # Act
        result = run(payload)
        # Assert
        assert result.returncode == 0
        assert result.stdout == f"{tmp_path.name} │ Model"

    @pytest.mark.parametrize("text", ["", "{not json", "null"])
    def test_prints_nothing_for_empty_stdin_invalid_json_or_a_null_payload(self, run, text):
        # Arrange / Act
        result = run(text)
        # Assert
        assert result.returncode == 0
        assert result.stdout == ""

    def test_prints_color_escapes_when_no_color_is_unset(self, run, tmp_path):
        # Arrange
        payload = json.dumps({"cwd": str(tmp_path)})
        # Act
        result = run(payload, {"NO_COLOR": ""})
        # Assert
        assert ESC in result.stdout

    def test_prints_context_window_and_auto_compact_with_percentages_from_the_env_window(self, run, tmp_path):
        # Arrange
        payload = json.dumps({"context_window": {"total_input_tokens": 120_000, "context_window_size": 1_000_000}})
        # Act
        result = run(payload, {"HOME": str(tmp_path), "CLAUDE_CODE_AUTO_COMPACT_WINDOW": "200k"})
        # Assert
        assert result.returncode == 0
        assert result.stdout == "120k / 1M (12%) / 200k (60%)"

    def test_reads_the_auto_compact_window_from_settings_json_under_home(self, run, tmp_path):
        # Arrange
        (tmp_path / ".claude").mkdir()
        (tmp_path / ".claude" / "settings.json").write_text(json.dumps({"autoCompactWindow": "400k"}), encoding="utf-8")
        payload = json.dumps({"context_window": {"total_input_tokens": 100_000, "context_window_size": 1_000_000}})
        # Act
        result = run(payload, {"HOME": str(tmp_path), "CLAUDE_CODE_AUTO_COMPACT_WINDOW": ""})
        # Assert
        assert result.returncode == 0
        assert result.stdout == "100k / 1M (10%) / 400k (25%)"

    def test_prints_the_configured_auto_compact_window_even_without_context_data(self, run):
        # Arrange / Act
        result = run(json.dumps({}), {"CLAUDE_CODE_AUTO_COMPACT_WINDOW": "300k"})
        # Assert
        assert result.returncode == 0
        assert result.stdout == "0 / 300k (0%)"

    def test_prints_no_directory_for_an_empty_current_dir(self, run, tmp_path):
        # Arrange
        payload = json.dumps({"cwd": str(tmp_path), "workspace": {"current_dir": ""}})
        # Act
        result = run(payload)
        # Assert
        assert result.returncode == 0
        assert result.stdout == ""
