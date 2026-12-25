import json
import os
import subprocess
import sys

import pytest
from support import ROOT

SCRIPT = ROOT / ".claude" / "hooks" / "stop.py"


def stub_pnpm(tmp_path, lint_status=0):
    """A fake `pnpm` that logs its arguments and fails `lint` with `lint_status`."""
    stub = tmp_path / "bin"
    stub.mkdir()
    pnpm = stub / "pnpm"
    pnpm.write_text(
        f'#!/bin/sh\necho "$*" >> "{tmp_path}/calls"\n'
        f'[ "$3" = lint ] && {{ echo "lint problem"; exit {lint_status}; }}\nexit 0\n',
        encoding="utf-8",
    )
    pnpm.chmod(0o755)
    return stub


def run(tmp_path, stub, stdin):
    return subprocess.run(
        [sys.executable, str(SCRIPT)],
        input=stdin,
        capture_output=True,
        text=True,
        timeout=60,
        env={**os.environ, "CLAUDE_PROJECT_DIR": str(tmp_path), "PATH": f"{stub}{os.pathsep}{os.environ['PATH']}"},
        check=False,
    )


class TestStop:
    def test_runs_format_then_lint_and_stays_silent_when_clean(self, tmp_path):
        # Arrange
        stub = stub_pnpm(tmp_path)
        # Act
        result = run(tmp_path, stub, "{}")
        # Assert
        assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
        calls = (tmp_path / "calls").read_text(encoding="utf-8")
        assert calls == "--reporter=silent run format\n--reporter=silent run lint\n"

    def test_a_lint_failure_exits_2_with_the_report(self, tmp_path):
        # Arrange
        stub = stub_pnpm(tmp_path, lint_status=1)
        # Act
        result = run(tmp_path, stub, "{}")
        # Assert
        assert result.returncode == 2
        assert "lint problem" in result.stderr

    def test_a_second_failing_stop_warns_the_user(self, tmp_path):
        # Arrange
        stub = stub_pnpm(tmp_path, lint_status=1)
        # Act
        result = run(tmp_path, stub, json.dumps({"stop_hook_active": True}))
        # Assert
        assert result.returncode == 0
        assert "lint problem" in json.loads(result.stdout)["systemMessage"]

    @pytest.mark.parametrize("stdin", ["not json", "[]"])
    def test_bad_input_exits_1_without_blocking(self, tmp_path, stdin):
        # Arrange
        stub = stub_pnpm(tmp_path)
        # Act
        result = run(tmp_path, stub, stdin)
        # Assert
        assert result.returncode == 1
        assert result.stderr.startswith("cdk stop (format-lint): ")
