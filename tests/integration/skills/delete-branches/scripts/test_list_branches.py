import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[5] / "skills/delete-branches/scripts/list_branches.py"


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, timeout=15, check=False)


def git(cwd, *args):
    res = subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert res.returncode == 0, res.stderr
    return res.stdout.strip()


@pytest.fixture(scope="module")
def repos(tmp_path_factory):
    base = tmp_path_factory.mktemp("list-branches")
    bare = base / "remote.git"
    repo = base / "repo"
    git(base, "init", "-q", "--bare", str(bare))
    git(base, "init", "-q", "-b", "main", str(repo))
    git(repo, "remote", "add", "origin", str(bare))
    (repo / "a.txt").write_text("a", encoding="utf-8")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "one")
    git(repo, "branch", "feat/a")
    git(repo, "branch", "release/1")
    git(repo, "push", "-q", "origin", "main", "feat/a", "release/1")
    git(repo, "branch", "-q", "--set-upstream-to=origin/feat/a", "feat/a")
    git(repo, "branch", "local-only")
    # The remote branch behind `gone-soon` goes away; the next fetch --prune leaves the local upstream marked gone.
    git(repo, "branch", "gone-soon")
    git(repo, "push", "-q", "-u", "origin", "gone-soon")
    git(repo, "push", "-q", "origin", "--delete", "gone-soon")
    git(repo, "fetch", "-q", "--prune")
    return base, repo


class TestListBranchesCli:
    def test_lists_local_candidates_with_tracking_descriptions_and_excludes_protected_names(self, repos):
        # Arrange
        _base, repo = repos
        # Act
        res = run(str(repo), "local", "origin", "--protected", "main", "--protected", "release/*")
        # Assert
        out = json.loads(res.stdout)
        by_name = {c["name"]: c["description"] for c in out["candidates"]}
        assert (res.returncode, list(by_name), out["excluded"]) == (
            0,
            ["feat/a", "gone-soon", "local-only"],
            ["main", "release/1"],
        )
        assert by_name["gone-soon"].startswith("upstream gone")
        assert by_name["local-only"].startswith("no upstream")
        assert by_name["feat/a"].startswith("in sync with origin/feat/a")

    def test_lists_remote_tracking_candidates_without_head(self, repos):
        # Arrange
        _base, repo = repos
        # Act
        res = run(str(repo), "remote", "origin", "--protected", "main")
        # Assert
        out = json.loads(res.stdout)
        assert (res.returncode, [c["name"] for c in out["candidates"]], len(out["pages"][0][0]["options"])) == (
            0,
            ["feat/a", "release/1"],
            2,
        )

    def test_exits_1_with_git_error_outside_a_repository(self, repos):
        # Arrange
        base, _repo = repos
        # Act
        res = run(str(base), "local")
        # Assert
        assert (res.returncode, json.loads(res.stdout)["code"]) == (1, "git-error")

    def test_exits_2_with_usage_when_remote_mode_has_no_remote(self, repos):
        # Arrange
        _base, repo = repos
        # Act
        res = run(str(repo), "remote")
        # Assert
        assert (res.returncode, "usage" in res.stderr) == (2, True)
