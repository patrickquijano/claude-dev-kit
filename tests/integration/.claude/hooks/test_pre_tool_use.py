import json
import os
import subprocess
import sys

import pytest
from support import ROOT

SCRIPT = ROOT / ".claude" / "hooks" / "pre_tool_use.py"


def run(command=None, stdin=None):
    data = stdin if stdin is not None else json.dumps({"tool_name": "Bash", "tool_input": {"command": command}})
    return subprocess.run(
        [sys.executable, str(SCRIPT)],
        input=data,
        capture_output=True,
        text=True,
        timeout=60,
        env={**os.environ, "CLAUDE_PROJECT_DIR": str(ROOT)},
        check=False,
    )


class TestPreToolUse:
    def test_a_73_char_header_exits_2_with_one_stderr_line(self):
        # Arrange
        command = f'git commit -m "feat: {"a" * 67}"'
        # Act
        result = run(command)
        # Assert
        assert result.returncode == 2
        assert result.stderr.startswith("cdk pre-tool-use: git commit blocked: commit header is 73 chars, max 72 ")
        assert result.stderr.count("\n") == 1

    def test_a_60_char_header_exits_0_with_no_output(self):
        # Arrange
        command = f'git commit -m "feat: {"a" * 54}"'
        # Act
        result = run(command)
        # Assert
        assert (result.returncode, result.stderr) == (0, "")

    def test_a_heredoc_message_with_a_long_header_exits_2(self):
        # Arrange
        command = f"git commit -m \"$(cat <<'EOF'\nfeat: {'a' * 70}\nEOF\n)\""
        # Act
        result = run(command)
        # Assert
        assert result.returncode == 2

    @pytest.mark.parametrize(
        ("command", "text"),
        [
            ('git commit --no-verify -m "fix: a"', "forbidden"),
            ('git commit -nm "fix: a"', "-n (--no-verify) is forbidden"),
        ],
    )
    def test_a_hook_bypass_exits_2(self, command, text):
        # Arrange / Act
        result = run(command)
        # Assert
        assert result.returncode == 2
        assert text in result.stderr

    def test_a_message_that_quotes_no_verify_exits_0(self):
        # Arrange / Act
        result = run('git commit -m "docs: never use --no-verify here"')
        # Assert
        assert (result.returncode, result.stderr) == (0, "")

    @pytest.mark.parametrize(
        "command",
        [
            'git -c k=v commit -n -m "fix: a"',
            'git -C "a b" commit --no-verify -m "fix: a"',
            'git --git-dir /x commit --no-gpg-sign -m "fix: a"',
        ],
    )
    def test_a_bypass_behind_git_global_options_exits_2(self, command):
        # Arrange / Act
        result = run(command)
        # Assert
        assert result.returncode == 2

    @pytest.mark.parametrize("command", ["git grep -n x skills/commit-changes", "git log --grep commit -n 5"])
    def test_a_command_that_only_names_commit_exits_0(self, command):
        # Arrange / Act
        result = run(command)
        # Assert
        assert (result.returncode, result.stderr) == (0, "")

    def test_invalid_json_exits_2_with_one_stderr_line(self):
        # Arrange / Act
        result = run(stdin="not json")
        # Assert
        assert result.returncode == 2
        assert result.stderr.startswith("cdk pre-tool-use (commit gate): ")
        assert result.stderr.count("\n") == 1
