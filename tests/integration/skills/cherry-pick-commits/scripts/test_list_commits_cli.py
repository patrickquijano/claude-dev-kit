import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[5] / "skills/cherry-pick-commits/scripts/list_commits.py"


# The developer's global and system git settings must not change the result.
ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def run(*args):
    command = [sys.executable, str(SCRIPT), *args]
    return subprocess.run(command, env=ENV, capture_output=True, text=True, timeout=15, check=False)


def git(cwd, *args, date=None):
    res = subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
        cwd=cwd,
        env={**ENV, **({"GIT_COMMITTER_DATE": date} if date else {})},
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert res.returncode == 0, res.stderr
    return res.stdout.strip()


def commit(repo, name, date=None):
    (repo / f"{name}.txt").write_text(name, encoding="utf-8")
    git(repo, "add", f"{name}.txt")
    git(repo, "commit", "-q", "-m", name, date=date)
    return git(repo, "rev-parse", "HEAD")


@pytest.fixture(scope="module")
def repo(tmp_path_factory):
    """`src` has one, two, a merge of `side`, and three; `main` has its own commit and a ported copy of two."""
    path = tmp_path_factory.mktemp("list-commits")
    git(path, "init", "-q", "-b", "main")
    commit(path, "base")
    git(path, "switch", "-q", "-c", "src")
    commit(path, "one")
    two = commit(path, "two")
    git(path, "switch", "-q", "-c", "side")
    commit(path, "side")
    git(path, "switch", "-q", "src")
    git(path, "merge", "-q", "--no-ff", "-m", "merge side", "side")
    commit(path, "three")
    git(path, "switch", "-q", "main")
    commit(path, "own")
    git(path, "cherry-pick", two)
    git(path, "branch", "even")
    return path


class TestListCommitsCli:
    def test_lists_missing_commits_oldest_first_without_ported_patches_and_merges(self, repo):
        # Arrange
        args = [str(repo), "refs/heads/main", "refs/heads/src"]
        # Act
        res = run(*args)
        # Assert
        out = json.loads(res.stdout)
        assert res.returncode == 0
        assert [c["subject"] for c in out["commits"]] == ["one", "side", "three"]
        assert out["merges"] == 1
        assert len(out["pages"][0][0]["options"]) == 3

    def test_lists_nothing_when_the_target_has_every_commit(self, repo):
        # Arrange
        args = [str(repo), "refs/heads/main", "refs/heads/even"]
        # Act
        res = run(*args)
        # Assert
        assert json.loads(res.stdout) == {"ok": True, "commits": [], "merges": 0, "pages": []}

    def test_lists_49_commits_without_pages(self, tmp_path):
        # Arrange
        git(tmp_path, "init", "-q", "-b", "main")
        commit(tmp_path, "base")
        git(tmp_path, "switch", "-q", "-c", "src")
        for number in range(49):
            commit(tmp_path, f"c{number}")
        # Act
        res = run(str(tmp_path), "refs/heads/main", "refs/heads/src")
        # Assert
        out = json.loads(res.stdout)
        assert (res.returncode, len(out["commits"]), out["pages"]) == (0, 49, [])

    def test_reports_an_unknown_ref(self, repo):
        # Arrange
        args = [str(repo), "refs/heads/main", "refs/heads/missing"]
        # Act
        res = run(*args)
        # Assert
        assert res.returncode == 1
        assert json.loads(res.stdout)["code"] == "git-error"

    def test_rejects_a_short_branch_name(self, repo):
        # Arrange
        args = [str(repo), "main", "refs/heads/src"]
        # Act
        res = run(*args)
        # Assert
        assert (res.returncode, res.stdout) == (2, "")
        assert res.stderr.startswith("usage:")

    def test_lists_a_parent_before_its_child_when_the_dates_are_skewed(self, tmp_path):
        # Arrange
        git(tmp_path, "init", "-q", "-b", "main")
        commit(tmp_path, "base", date="2026-01-01T00:00:00Z")
        git(tmp_path, "switch", "-q", "-c", "src")
        commit(tmp_path, "parent", date="2026-03-01T00:00:00Z")
        git(tmp_path, "switch", "-q", "-c", "side")
        commit(tmp_path, "side", date="2026-03-15T00:00:00Z")
        git(tmp_path, "switch", "-q", "src")
        commit(tmp_path, "child", date="2026-02-01T00:00:00Z")
        git(tmp_path, "merge", "-q", "--no-ff", "-m", "merge side", "side", date="2026-04-01T00:00:00Z")
        # Act
        res = run(str(tmp_path), "refs/heads/main", "refs/heads/src")
        # Assert
        subjects = [c["subject"] for c in json.loads(res.stdout)["commits"]]
        assert sorted(subjects) == ["child", "parent", "side"]
        assert subjects.index("parent") < subjects.index("child")
