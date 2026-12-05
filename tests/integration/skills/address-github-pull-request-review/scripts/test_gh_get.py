import os
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[5] / "skills/address-github-pull-request-review/scripts/gh_get.py"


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
    def test_exits_0_prints_the_body_and_passes_the_fixed_argv_to_gh(self, tmp_path):
        # Arrange
        setup(tmp_path, 'printf \'%s\\n\' "$@" > "$(dirname "$0")/../argv.txt"\necho \'{"data":{}}\'')
        # Act
        res = run(tmp_path, ["graphql", "review-threads", "acme", "app", "5", "abc123=="])
        # Assert
        argv = (tmp_path / "argv.txt").read_text(encoding="utf-8").split("\n")
        assert (res.returncode, res.stdout.strip()) == (0, '{"data":{}}')
        assert argv[:3] == ["api", "graphql", "-f"]
        assert argv[3].startswith("query=query(")
        assert argv[4:12] == ["-f", "o=acme", "-f", "r=app", "-F", "n=5", "-f", "c=abc123=="]

    def test_exits_2_and_never_runs_gh_for_a_bad_owner(self, tmp_path):
        # Arrange
        setup(tmp_path, 'touch "$(dirname "$0")/../ran"')
        # Act
        res = run(tmp_path, ["graphql", "pr-files", "-bad", "app", "5"])
        # Assert
        assert (res.returncode, (tmp_path / "ran").exists()) == (2, False)

    def test_exits_1_with_the_gh_error_line_when_gh_fails(self, tmp_path):
        # Arrange
        setup(tmp_path, "echo 'gh: HTTP 401' >&2\nexit 1")
        # Act
        res = run(tmp_path, ["graphql", "pr-files", "acme", "app", "5"])
        # Assert
        assert (res.returncode, "gh: HTTP 401" in res.stderr) == (1, True)
