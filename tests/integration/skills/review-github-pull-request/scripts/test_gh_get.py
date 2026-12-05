import os
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[5] / "skills/review-github-pull-request/scripts/gh_get.py"

CAPTURE_ARGV = 'printf \'%s\\n\' "$@" > "${0%/*}/../argv.txt"\necho \'{"data":{}}\''


def setup(tmp_path, gh_body):
    (tmp_path / "bin").mkdir()
    gh = tmp_path / "bin" / "gh"
    gh.write_text(f"#!/bin/sh\n{gh_body}\n", encoding="utf-8")
    gh.chmod(0o755)
    return tmp_path


def run(tmp_path, args):
    env = {"PATH": f"{tmp_path / 'bin'}{os.pathsep}/usr/bin{os.pathsep}/bin"}
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args], capture_output=True, text=True, timeout=30, check=False, env=env
    )


class TestGhGetGraphql:
    def test_passes_the_fixed_query_and_variables_to_gh_and_prints_its_output(self, tmp_path):
        # Arrange
        setup(tmp_path, CAPTURE_ARGV)
        # Act
        res = run(tmp_path, ["graphql", "review-threads", "acme", "app", "42"])
        # Assert
        argv = (tmp_path / "argv.txt").read_text(encoding="utf-8").split("\n")
        assert (res.returncode, res.stdout.strip()) == (0, '{"data":{}}')
        assert argv[:3] == ["api", "graphql", "-f"]
        assert argv[3].startswith("query=query($o:String!")
        assert argv[4:10] == ["-f", "o=acme", "-f", "r=app", "-F", "n=42"]

    def test_exits_2_without_running_gh_for_a_bad_owner(self, tmp_path):
        # Arrange
        setup(tmp_path, 'touch "${0%/*}/../ran"')
        # Act
        res = run(tmp_path, ["graphql", "review-threads", "-acme", "app", "42"])
        # Assert
        assert (res.returncode, (tmp_path / "ran").exists()) == (2, False)

    def test_exits_1_when_gh_fails(self, tmp_path):
        # Arrange
        setup(tmp_path, "echo 'gh: boom' >&2\nexit 1")
        # Act
        res = run(tmp_path, ["graphql", "review-threads", "acme", "app", "42"])
        # Assert
        assert (res.returncode, "gh: boom" in res.stderr) == (1, True)
