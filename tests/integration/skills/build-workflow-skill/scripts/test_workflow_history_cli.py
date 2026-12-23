import json
import os
import re
import subprocess
import sys

import pytest
from support import ROOT

SCRIPT = ROOT / "skills" / "build-workflow-skill" / "scripts" / "workflow_history.py"


@pytest.fixture
def project(tmp_path):
    """A working directory whose config directory and home are both `tmp_path`."""
    base = tmp_path.resolve()
    work = base / "work"
    work.mkdir()
    folder = base / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(work))
    return base, work, folder


def run(project, *args):
    base, work, _folder = project
    env = {
        "PATH": os.environ.get("PATH", ""),
        "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""),
        "CLAUDE_CONFIG_DIR": str(base),
        "HOME": str(base),
        "USERPROFILE": str(base),
    }
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args], cwd=work, env=env, capture_output=True, text=True, timeout=60, check=False
    )


def records(home, stamp):
    """One made-up session: a typed prompt, a test run, an edit, and a reply."""

    def tool(name, payload):
        block = {"type": "tool_use", "name": name, "input": payload}
        return {"type": "assistant", "timestamp": stamp, "message": {"content": [block]}}

    prompt = f"fix {home}/app.py with token=abc123xyz"
    reply = {"type": "text", "text": "done, mail dev@example.com"}
    return [
        {"type": "user", "timestamp": stamp, "message": {"content": prompt}},
        tool("Bash", {"command": "pytest -q --password hunter2value"}),
        tool("Edit", {"file_path": f"{home}/app.py"}),
        {"type": "assistant", "timestamp": stamp, "message": {"content": [reply]}},
    ]


def write(path, home, stamp="2026-01-01T00:00:00Z"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in records(home, stamp)), encoding="utf-8")


@pytest.fixture
def history(project):
    base, _work, folder = project
    for day in (1, 2, 3):
        write(folder / f"s{day}.jsonl", base, f"2026-01-0{day}T00:00:00Z")
    return project


class TestWorkflowHistoryCli:
    def test_scan_lists_the_repeated_sequence(self, history):
        # Arrange / Act
        result = run(history, "scan")
        # Assert
        assert result.returncode == 0, result.stderr
        out = json.loads(result.stdout)
        assert out["sessions_scanned"] == 3
        assert out["candidates"] == [{"steps": ["$pytest", "Edit"], "sessions": 3, "session_ids": ["s3", "s2", "s1"]}]

    def test_scan_prints_no_message_text(self, history):
        # Arrange / Act
        result = run(history, "scan")
        # Assert
        assert result.returncode == 0, result.stderr
        assert "$pytest" in result.stdout
        assert not re.search(r"app\.py|hunter2value|abc123xyz|example\.com", result.stdout)

    def test_show_redacts_secrets_and_the_home_directory(self, history):
        # Arrange
        home = str(history[0])
        # Act
        result = run(history, "show", "--steps", "$pytest,Edit", "--max", "1")
        # Assert
        assert result.returncode == 0, result.stderr
        shown = json.loads(result.stdout)["sessions"][0]
        text = " ".join([shown["trigger"], *(step["input"] for step in shown["steps"]), shown["output"]])
        assert shown["session"] == "s3"
        assert not [secret for secret in ("abc123xyz", "hunter2value", "dev@example.com", home) if secret in text]
        assert "<redacted>" in text
        assert "~" in text

    @pytest.mark.parametrize("args", [("scan",), ("show", "--steps", "Edit")])
    def test_exits_1_with_one_line_without_a_transcript_folder(self, project, args):
        # Arrange / Act
        result = run(project, *args)
        # Assert
        assert (result.returncode, result.stdout) == (1, "")
        assert result.stderr.splitlines() == ["workflow-history: no transcript folder for this directory"]

    def test_ignores_a_linked_transcript_that_leaves_the_folder(self, project):
        # Arrange
        base, _work, folder = project
        write(folder / "inside.jsonl", base)
        write(base / "elsewhere" / "outside.jsonl", base)
        (folder / "outside.jsonl").symlink_to(base / "elsewhere" / "outside.jsonl")
        # Act
        result = run(project, "scan", "--min-sessions", "1")
        # Assert
        assert result.returncode == 0, result.stderr
        out = json.loads(result.stdout)
        assert out["sessions_scanned"] == 1
        assert out["candidates"][0]["session_ids"] == ["inside"]


def test_scan_counts_a_resumed_copy_once(project):
    # Arrange
    _base, _work, folder = project
    folder.mkdir(parents=True)
    calls = [("t1", "Bash", {"command": "pytest"}), ("t2", "Edit", {})]
    blocks = [{"type": "tool_use", "id": i, "name": n, "input": p} for i, n, p in calls]
    lines = "".join(json.dumps({"type": "assistant", "message": {"content": [block]}}) + "\n" for block in blocks)
    for sid in ("original", "resumed"):
        (folder / f"{sid}.jsonl").write_text(lines, encoding="utf-8")
    # Act
    result = run(project, "scan", "--min-sessions", "1")
    # Assert
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["candidates"][0]["sessions"] == 1
