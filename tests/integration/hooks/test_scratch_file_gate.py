import json
import re
import subprocess
import sys

import pytest
from support import ROOT

SCRIPT = ROOT / "hooks" / "scratch_file_gate.py"
SKILLS = (
    "address-github-pull-request-review",
    "address-gitlab-merge-request-review",
    "create-github-issue",
    "create-gitlab-issue",
    "merge-github-pull-request",
    "merge-gitlab-merge-request",
    "open-github-pull-request",
    "open-gitlab-merge-request",
    "review-github-pull-request",
    "review-gitlab-merge-request",
)
FILE_PLACEHOLDER = re.compile(r"<(?:file|title file)>")


def write_commands():
    """Every `gh` or `glab` command with a file placeholder in the table rows of the posting skills."""
    found = []
    for skill in SKILLS:
        text = (ROOT / "skills" / skill / "references" / "commands.md").read_text(encoding="utf-8")
        rows = [line.replace("\\|", "|") for line in text.splitlines() if line.startswith("|")]
        for command in re.findall(r"`((?:gh|glab) [^`]*)`", "\n".join(rows)):
            if FILE_PLACEHOLDER.search(command):
                found.append(pytest.param(command, id=f"{skill}-{len(found)}"))
    return found


COMMANDS = write_commands()


def fill(command, folder):
    """Drop optional `[...]` arguments, then replace each placeholder."""
    command = re.sub(r" \[(?:[^\[\]]|\[\])*\](?:\.\.\.)?", "", command)
    command = FILE_PLACEHOLDER.sub(f"{folder}/body.md", command)
    return re.sub(r"<[A-Za-z][^<>]*>", "x", command)


def run(command=None, stdin=None):
    event = {"tool_name": "Bash", "cwd": str(ROOT), "tool_input": {"command": command}}
    return subprocess.run(
        [sys.executable, str(SCRIPT)],
        input=stdin if stdin is not None else json.dumps(event),
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


class TestScratchFileGate:
    def test_the_command_tables_hold_the_write_rows(self):
        # Act
        commands = [param.values[0] for param in COMMANDS]
        # Assert
        assert len(commands) >= 25
        assert any("addPullRequestReviewThreadReply" in command for command in commands)
        assert any("addPullRequestReviewThread(" in command for command in commands)

    @pytest.mark.parametrize("command", COMMANDS)
    def test_a_write_row_with_an_old_file_exits_2(self, command):
        # Arrange
        filled = fill(command, "/tmp/earlier-run")
        # Act
        result = run(filled)
        # Assert
        assert result.returncode == 2
        assert result.stderr.startswith("cdk scratch-file-gate: body.md ")
        assert result.stderr.count("\n") == 1

    @pytest.mark.parametrize("command", COMMANDS)
    def test_a_write_row_with_a_new_file_exits_0(self, command):
        # Arrange
        filled = fill(command, "/tmp/cdk.aB3dE9")
        # Act
        result = run(filled)
        # Assert
        assert (result.returncode, result.stderr) == (0, "")

    @pytest.mark.parametrize("stdin", ["", "not json"])
    def test_unreadable_input_exits_0(self, stdin):
        # Act
        result = run(stdin=stdin)
        # Assert
        assert (result.returncode, result.stderr) == (0, "")
