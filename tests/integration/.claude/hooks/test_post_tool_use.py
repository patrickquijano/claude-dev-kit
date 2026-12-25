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
        assert result.stderr.startswith("cdk post-tool-use: ")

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


def make_tool(directory, name, body):
    directory.mkdir(parents=True, exist_ok=True)
    tool = directory / name
    tool.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
    tool.chmod(0o755)


def git_project(tmp_path):
    """A git repo ignoring `ignored.txt`, and a PATH that holds only git and `bin/`."""
    project = tmp_path / "project"
    project.mkdir()
    subprocess.run(["git", "init", "-q", str(project)], check=True, timeout=30)
    (project / ".gitignore").write_text("ignored.txt\n", encoding="utf-8")
    stub = tmp_path / "bin"
    stub.mkdir()
    (stub / "git").symlink_to(shutil.which("git"))
    return project, stub


def edit(project, stub, name):
    return subprocess.run(
        [sys.executable, str(SCRIPT)],
        input=json.dumps({"tool_input": {"file_path": str(project / name)}}),
        capture_output=True,
        text=True,
        timeout=120,
        env={**os.environ, "CLAUDE_PROJECT_DIR": str(project), "PATH": str(stub)},
        check=False,
    )


# The last argument is the file; `echo` is a shell builtin, so the stub needs nothing else on PATH.
REWRITE = 'for last; do :; done\necho formatted > "$last"'


class TestFormatAndLint:
    def test_formats_a_file_and_says_so(self, tmp_path):
        # Arrange
        project, stub = git_project(tmp_path)
        make_tool(stub, "prettier", REWRITE)
        (project / "a.txt").write_text("raw\n", encoding="utf-8")
        # Act
        result = edit(project, stub, "a.txt")
        # Assert
        assert (result.returncode, result.stderr) == (0, "")
        assert (project / "a.txt").read_text(encoding="utf-8") == "formatted\n"
        assert "reformatted" in json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]

    def test_prefers_the_project_node_modules_tool(self, tmp_path):
        # Arrange
        project, stub = git_project(tmp_path)
        make_tool(stub, "prettier", "exit 1")
        make_tool(project / "node_modules" / ".bin", "prettier", "exit 0")
        (project / "a.txt").write_text("raw\n", encoding="utf-8")
        # Act
        result = edit(project, stub, "a.txt")
        # Assert
        assert (result.returncode, result.stderr) == (0, "")

    def test_takes_other_tools_from_path_not_node_modules(self, tmp_path):
        # Arrange
        project, stub = git_project(tmp_path)
        make_tool(stub, "ruff", "exit 0")
        for name in ("git", "ruff"):
            make_tool(project / "node_modules" / ".bin", name, "exit 1")
        (project / "a.py").write_text("x = 1\n", encoding="utf-8")
        # Act
        result = edit(project, stub, "a.py")
        # Assert
        assert (result.returncode, result.stderr) == (0, "")

    def test_leaves_a_gitignored_file_alone(self, tmp_path):
        # Arrange
        project, stub = git_project(tmp_path)
        make_tool(stub, "prettier", REWRITE)
        (project / "ignored.txt").write_text("raw\n", encoding="utf-8")
        # Act
        result = edit(project, stub, "ignored.txt")
        # Assert
        assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
        assert (project / "ignored.txt").read_text(encoding="utf-8") == "raw\n"

    @pytest.mark.parametrize(
        ("body", "message"), [("echo 'lint problem'\nexit 1", "lint problem"), (None, "prettier could not run")]
    )
    def test_a_failing_or_missing_tool_exits_2(self, tmp_path, body, message):
        # Arrange
        project, stub = git_project(tmp_path)
        if body:
            make_tool(stub, "prettier", body)
        (project / "a.txt").write_text("raw\n", encoding="utf-8")
        # Act
        result = edit(project, stub, "a.txt")
        # Assert
        assert result.returncode == 2
        assert message in result.stderr

    def test_fails_closed_outside_a_git_repository(self, tmp_path):
        # Arrange
        _project, stub = git_project(tmp_path)
        plain = tmp_path / "plain"
        plain.mkdir()
        (plain / "a.txt").write_text("raw\n", encoding="utf-8")
        # Act
        result = edit(plain, stub, "a.txt")
        # Assert
        assert result.returncode == 2
        assert "git check-ignore failed: fatal: not a git repository" in result.stderr

    @pytest.mark.parametrize("name", ["../outside.txt", "link.txt"])
    def test_never_touches_a_file_outside_the_project(self, tmp_path, name):
        # Arrange
        project, stub = git_project(tmp_path)
        make_tool(stub, "prettier", REWRITE)
        outside = tmp_path / "outside.txt"
        outside.write_text("raw\n", encoding="utf-8")
        (project / "link.txt").symlink_to(outside)
        # Act
        result = edit(project, stub, name)
        # Assert
        assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
        assert outside.read_text(encoding="utf-8") == "raw\n"
