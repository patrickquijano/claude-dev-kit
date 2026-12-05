import json
import os
import shutil
import subprocess
import sys

import pytest
from support import ROOT

SCRIPT = ROOT / ".claude" / "hooks" / "post_tool_use.py"


def run(data, project=ROOT, stdin=None):
    return subprocess.run(
        [sys.executable, str(SCRIPT)],
        input=stdin if stdin is not None else json.dumps(data),
        capture_output=True,
        text=True,
        timeout=120,
        env={**os.environ, "CLAUDE_PROJECT_DIR": str(project)},
        check=False,
    )


class TestPostToolUse:
    def test_invalid_json_exits_2_with_one_stderr_line(self):
        # Arrange / Act
        result = run(None, stdin="not json")
        # Assert
        assert result.returncode == 2
        assert result.stderr.startswith("cdk post-tool-use (validate): ")

    def test_a_file_outside_the_project_exits_0_silently(self, tmp_path):
        # Arrange
        data = {"tool_input": {"file_path": str(tmp_path / "a.md")}}
        # Act
        result = run(data)
        # Assert
        assert (result.returncode, result.stdout, result.stderr) == (0, "", "")

    def test_an_edited_skill_lists_the_tests_that_mention_it(self, tmp_path):
        # Arrange
        tests = tmp_path / "tests"
        tests.mkdir()
        (tests / "test_a.py").write_text("skills/foo", encoding="utf-8")
        data = {"tool_input": {"file_path": str(tmp_path / "skills" / "foo" / "SKILL.md")}}
        stub = tmp_path / "bin"
        stub.mkdir()
        claude = stub / "claude"
        claude.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        claude.chmod(0o755)
        env_path = f"{stub}{os.pathsep}{os.environ['PATH']}"
        # Act
        result = subprocess.run(
            [sys.executable, str(SCRIPT)],
            input=json.dumps(data),
            capture_output=True,
            text=True,
            timeout=120,
            env={**os.environ, "CLAUDE_PROJECT_DIR": str(tmp_path), "PATH": env_path},
            check=False,
        )
        # Assert
        assert result.returncode == 0
        assert "tests/test_a.py" in json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]

    @pytest.mark.skipif(shutil.which("claude") is None, reason="claude CLI is not installed")
    def test_a_valid_plugin_manifest_exits_0(self):
        # Arrange
        data = {"tool_input": {"file_path": str(ROOT / ".claude-plugin" / "plugin.json")}}
        # Act
        result = run(data)
        # Assert
        assert (result.returncode, result.stderr) == (0, "")

    def test_a_failing_validation_exits_2_with_the_report(self, tmp_path):
        # Arrange
        stub = tmp_path / "bin"
        stub.mkdir()
        claude = stub / "claude"
        claude.write_text("#!/bin/sh\necho 'bad manifest'\nexit 1\n", encoding="utf-8")
        claude.chmod(0o755)
        data = {"tool_input": {"file_path": str(tmp_path / "hooks" / "hooks.json")}}
        # Act
        result = subprocess.run(
            [sys.executable, str(SCRIPT)],
            input=json.dumps(data),
            capture_output=True,
            text=True,
            timeout=120,
            env={**os.environ, "CLAUDE_PROJECT_DIR": str(tmp_path), "PATH": f"{stub}{os.pathsep}{os.environ['PATH']}"},
            check=False,
        )
        # Assert
        assert result.returncode == 2
        assert "failed (exit 1)" in result.stderr
        assert "bad manifest" in result.stderr
