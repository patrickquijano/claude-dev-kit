"""The four plugin hook entry scripts, run for real: stdin JSON in, stdout JSON and exit code out."""

import json
import os
import shutil
import subprocess
import sys

import pytest
from support import ROOT

SCRIPTS = ROOT / "hooks" / "scripts"
FAIL_PROOF = "Status: done\nChanged: a\nProof:\n- tests: exit 1\n- lint: exit 0\n"


def run(script, stdin, env=None, cwd=None):
    environment = {**os.environ, "CLAUDE_PROJECT_DIR": ""}
    environment.update(env or {})
    return subprocess.run(
        [sys.executable, str(SCRIPTS / script)],
        input=stdin,
        capture_output=True,
        text=True,
        timeout=60,
        env=environment,
        cwd=cwd,
        check=False,
    )


class TestSessionStart:
    def test_prints_one_json_object_with_the_date_line(self, tmp_path):
        # Arrange
        env = {"CLAUDE_PROJECT_DIR": str(tmp_path)}
        # Act
        result = run("session_start.py", '{"source":"startup"}', env)
        # Assert
        context = json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]
        assert (result.returncode, result.stderr) == (0, "")
        assert context.startswith("Today is ")
        assert "Project instructions" not in context

    @pytest.mark.parametrize("marker", ["CLAUDE.md", ".claude/rules/x.md"])
    def test_adds_the_instructions_notice_for_a_project_with_instructions(self, tmp_path, marker):
        # Arrange
        (tmp_path / marker).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / marker).write_text("x", encoding="utf-8")
        # Act
        result = run("session_start.py", "{}", {"CLAUDE_PROJECT_DIR": str(tmp_path)})
        # Assert
        assert "Project instructions found; cdk skills defer to them." in result.stdout

    def test_invalid_stdin_prints_one_stderr_line_and_exits_1(self):
        # Arrange / Act
        result = run("session_start.py", "garbage")
        # Assert
        assert (result.returncode, result.stdout) == (1, "")
        assert result.stderr.startswith("cdk session-start: ")
        assert result.stderr.count("\n") == 1

    def test_a_symlinked_entry_path_still_runs_the_hook(self, tmp_path):
        # Arrange
        link = tmp_path / "link.py"
        try:
            link.symlink_to(SCRIPTS / "session_start.py")
        except OSError:
            pytest.skip("symlinks are not available")
        # Act
        result = subprocess.run(
            [sys.executable, str(link)], input="{}", capture_output=True, text=True, timeout=60, check=False
        )
        # Assert
        assert result.returncode == 0
        assert "Today is" in result.stdout


class TestPostToolUse:
    def test_invalid_json_prints_one_stderr_line_and_exits_1(self):
        # Arrange / Act
        result = run("post_tool_use.py", "not json")
        # Assert
        assert (result.returncode, result.stdout) == (1, "")
        assert result.stderr.startswith("cdk post-tool-use: ")

    @pytest.mark.parametrize("data", [{"tool_input": {"file_path": "/nonexistent/dir/a.md"}}, {"tool_input": {}}])
    def test_prints_nothing_for_a_missing_file_or_no_path(self, data):
        # Arrange / Act
        result = run("post_tool_use.py", json.dumps(data))
        # Assert
        assert (result.returncode, result.stdout) == (0, "")

    @pytest.mark.skipif(
        shutil.which("xmlstarlet") is None and shutil.which("xmllint") is None,
        reason="neither xmlstarlet nor xmllint is installed",
    )
    def test_reports_a_formatter_failure_as_additional_context(self, tmp_path):
        # Arrange
        bad = tmp_path / "bad.xml"
        bad.write_text("<a><b>", encoding="utf-8")
        data = {"tool_input": {"file_path": str(bad)}, "cwd": str(tmp_path)}
        # Act
        result = run("post_tool_use.py", json.dumps(data))
        # Assert
        out = json.loads(result.stdout)
        assert (result.returncode, out["systemMessage"]) == (0, "❌ Format: bad.xml")
        expected = "xmlstarlet fo bad.xml" if shutil.which("xmlstarlet") else "xmllint --format bad.xml"
        assert expected in out["hookSpecificOutput"]["additionalContext"]


class TestStop:
    def test_invalid_json_prints_a_system_message_on_stdout_and_exits_0(self):
        # Arrange / Act
        result = run("stop.py", "garbage")
        # Assert
        assert result.returncode == 0
        assert json.loads(result.stdout)["systemMessage"].startswith("cdk stop: ")
        assert result.stderr == ""

    def test_empty_stdin_exits_0_rather_than_erroring_the_turn(self):
        # Arrange / Act
        result = run("stop.py", "")
        # Assert
        assert (result.returncode, result.stderr) == (0, "")

    def test_prints_nothing_outside_a_git_repository(self, tmp_path):
        # Arrange / Act
        result = run("stop.py", json.dumps({"cwd": str(tmp_path)}), {"GIT_CEILING_DIRECTORIES": str(tmp_path.parent)})
        # Assert
        assert (result.returncode, result.stdout) == (0, "")


class TestSubagentStop:
    def test_a_failing_proof_prints_a_block_decision_and_exits_0(self):
        # Arrange
        stdin = json.dumps({"last_assistant_message": FAIL_PROOF})
        # Act
        result = run("subagent_stop.py", stdin)
        # Assert
        decision = json.loads(result.stdout)
        assert (result.returncode, decision["decision"]) == (0, "block")

    def test_a_passing_proof_prints_nothing(self):
        # Arrange
        stdin = json.dumps({"last_assistant_message": "Status: done\nProof:\n- tests: exit 0\n- lint: exit 0\n"})
        # Act
        result = run("subagent_stop.py", stdin)
        # Assert
        assert (result.returncode, result.stdout) == (0, "")

    def test_stop_hook_active_lets_a_failing_report_through(self):
        # Arrange
        stdin = json.dumps({"last_assistant_message": FAIL_PROOF, "stop_hook_active": True})
        # Act
        result = run("subagent_stop.py", stdin)
        # Assert
        assert result.stdout == ""

    def test_invalid_json_prints_one_stderr_line_and_exits_1(self):
        # Arrange / Act
        result = run("subagent_stop.py", "nope")
        # Assert
        assert result.returncode == 1
        assert result.stderr.startswith("cdk subagent-stop: ")
