import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[5] / "skills" / "push-tags" / "scripts" / "tag_diff.py"
GIT_CONFIG = ["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]


def run(*args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args], capture_output=True, text=True, encoding="utf-8", timeout=15, check=False
    )


def git(cwd, *args):
    res = subprocess.run(
        ["git", *GIT_CONFIG, "-c", "tag.gpgsign=false", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=15,
        check=False,
    )
    assert res.returncode == 0, res.stderr
    return res.stdout.strip()


@pytest.fixture(scope="module")
def repos(tmp_path_factory):
    base = tmp_path_factory.mktemp("tag-diff")
    repo = base / "repo"
    bare = base / "remote.git"
    git(base, "init", "-q", "--bare", str(bare))
    git(base, "init", "-q", str(repo))
    git(repo, "remote", "add", "origin", str(bare))
    (repo / "a.txt").write_text("a", encoding="utf-8")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "one")
    git(repo, "tag", "light")
    git(repo, "tag", "-a", "annotated", "-m", "annotated")
    git(repo, "tag", "clash")
    git(repo, "push", "-q", "origin", "HEAD:refs/heads/main")
    (repo / "a.txt").write_text("b", encoding="utf-8")
    git(repo, "commit", "-q", "-am", "two")
    # The remote gets `clash` on the second commit; locally it stays on the first.
    git(repo, "push", "-q", "origin", "HEAD:refs/heads/main")
    git(bare, "tag", "clash", git(repo, "rev-parse", "HEAD"))
    return base, repo


class TestTagDiffCli:
    def test_reports_unpushed_tags_and_the_mismatch(self, repos):
        # Arrange
        _base, repo = repos
        # Act
        res = run(str(repo), "origin")
        # Assert
        assert res.returncode == 0
        out = json.loads(res.stdout)
        assert [t["tag"] for t in out["unpushed"]] == ["annotated", "light"]
        assert [t["tag"] for t in out["mismatches"]] == ["clash"]
        assert out["remoteTags"] == ["clash"]
        assert out["unpushed"][0]["commit"] == git(repo, "rev-parse", "annotated^{commit}")

    def test_shows_pushed_tags_on_the_remote_after_an_explicit_push(self, repos):
        # Arrange
        _base, repo = repos
        git(repo, "push", "-q", "origin", "refs/tags/light", "refs/tags/annotated")
        # Act
        res = run(str(repo), "origin")
        # Assert
        out = json.loads(res.stdout)
        assert out["unpushed"] == []
        assert out["remoteTags"] == ["annotated", "clash", "light"]
        assert len(out["mismatches"]) == 1

    def test_exits_1_with_remote_error_for_an_unreachable_remote(self, repos):
        # Arrange
        base, repo = repos
        # Act
        res = run(str(repo), str(base / "missing.git"))
        # Assert
        assert res.returncode == 1
        assert json.loads(res.stdout)["code"] == "remote-error"

    def test_exits_2_with_usage_on_missing_arguments(self, repos):
        # Arrange
        _base, repo = repos
        # Act
        res = run(str(repo))
        # Assert
        assert res.returncode == 2
        assert "usage" in res.stderr
