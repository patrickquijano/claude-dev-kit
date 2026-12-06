"""`hooks/run-python.sh`: launches a script with Python 3.12+, or fails with one stderr line."""

import os
import shutil
import subprocess
import sys

import pytest
from support import ROOT

LAUNCHER = ROOT / "hooks" / "run-python.sh"
SH = shutil.which("sh")
pytestmark = pytest.mark.skipif(SH is None, reason="POSIX sh is not available")


def launch(args, path, stdin=""):
    return subprocess.run(
        [SH, str(LAUNCHER), *args],
        input=stdin,
        capture_output=True,
        text=True,
        timeout=60,
        env={"PATH": path},
        check=False,
    )


class TestRunPython:
    def test_runs_the_script_with_the_first_python_on_path(self, tmp_path):
        # Arrange
        script = tmp_path / "s.py"
        script.write_text("import sys; print('ok', sys.argv[1])", encoding="utf-8")
        # Act
        result = launch([str(script), "arg"], os.path.dirname(sys.executable) + os.pathsep + "/usr/bin:/bin")
        # Assert
        assert (result.returncode, result.stdout) == (0, "ok arg\n")

    def test_passes_stdin_and_the_exit_code_through(self, tmp_path):
        # Arrange
        script = tmp_path / "s.py"
        script.write_text("import sys; sys.stdin.read(); sys.exit(3)", encoding="utf-8")
        # Act
        result = launch([str(script)], os.path.dirname(sys.executable) + os.pathsep + "/usr/bin:/bin", "x")
        # Assert
        assert result.returncode == 3

    def test_exits_1_with_one_line_when_no_python_is_found(self, tmp_path):
        # Arrange
        empty = tmp_path / "empty"
        empty.mkdir()
        # Act
        result = launch(["x.py"], str(empty))
        # Assert
        assert (result.returncode, result.stdout) == (1, "")
        assert result.stderr == "cdk: Python 3.12+ is required for the plugin hooks and was not found\n"

    def test_skips_a_python_below_3_9(self, tmp_path):
        # Arrange
        old = tmp_path / "bin"
        old.mkdir()
        fake = old / "python3"
        fake.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        fake.chmod(0o755)
        # Act
        result = launch(["x.py"], str(old))
        # Assert
        assert result.returncode == 1
        assert "Python 3.12+ is required" in result.stderr
