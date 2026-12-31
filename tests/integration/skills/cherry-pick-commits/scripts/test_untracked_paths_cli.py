import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[5] / "skills/cherry-pick-commits/scripts/untracked_paths.py"
# The developer's global ignore file and settings must not change the result.
ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def run(*args):
    command = [sys.executable, str(SCRIPT), *args]
    return subprocess.run(command, env=ENV, capture_output=True, text=True, timeout=15, check=False)


def git(cwd, *args):
    res = subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
        cwd=cwd,
        env=ENV,
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert res.returncode == 0, res.stderr
    return res.stdout.strip()


def write(repo, name):
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(name, encoding="utf-8")


def repo_with_commit(repo, *names):
    """A repo whose `main` lacks `names`, and the sha of the `src` commit that adds them."""
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "core.excludesFile", os.devnull)
    write(repo, "base.txt")
    git(repo, "add", "base.txt")
    git(repo, "commit", "-q", "-m", "base")
    git(repo, "switch", "-q", "-c", "src")
    for name in names:
        write(repo, name)
        git(repo, "--literal-pathspecs", "add", "-f", "--", name)
    git(repo, "commit", "-q", "-m", "add")
    sha = git(repo, "rev-parse", "HEAD")
    git(repo, "switch", "-q", "main")
    return sha


def ignore(repo, *patterns):
    exclude = repo / ".git" / "info" / "exclude"
    exclude.parent.mkdir(parents=True, exist_ok=True)
    exclude.write_text("".join(f"{pattern}\n" for pattern in patterns), encoding="utf-8")


def paths(res):
    assert res.returncode == 0, res.stdout + res.stderr
    return json.loads(res.stdout)["paths"]


class TestUntrackedPathsCli:
    # A `:` is not a legal file name character on Windows.
    @pytest.mark.parametrize(
        "name",
        [
            "app/[id]/page.txt",
            "caf\u00e9.txt",
            pytest.param(":note.txt", marks=pytest.mark.skipif(os.name == "nt", reason="`:` in a file name")),
        ],
    )
    def test_reports_an_ignored_file_with_an_unusual_name(self, tmp_path, name):
        # Arrange
        sha = repo_with_commit(tmp_path, name)
        ignore(tmp_path, "*.txt")
        write(tmp_path, name)
        # Act
        res = run(str(tmp_path), sha)
        # Assert
        assert paths(res) == [name]

    def test_reports_the_ignored_files_of_every_commit(self, tmp_path):
        # Arrange
        first = repo_with_commit(tmp_path, "one.txt")
        git(tmp_path, "switch", "-q", "src")
        write(tmp_path, "two.txt")
        git(tmp_path, "add", "two.txt")
        git(tmp_path, "commit", "-q", "-m", "two")
        second = git(tmp_path, "rev-parse", "HEAD")
        git(tmp_path, "switch", "-q", "main")
        ignore(tmp_path, "*.txt")
        write(tmp_path, "one.txt")
        write(tmp_path, "two.txt")
        # Act
        res = run(str(tmp_path), first, second)
        # Assert: git prints the commits by date, and both can share one second.
        assert sorted(paths(res)) == ["one.txt", "two.txt"]

    def test_reads_brackets_literally(self, tmp_path):
        # Arrange
        sha = repo_with_commit(tmp_path, "app/[id]/page.txt")
        ignore(tmp_path, "*.txt")
        write(tmp_path, "app/i/page.txt")
        # Act
        res = run(str(tmp_path), sha)
        # Assert
        assert paths(res) == []

    def test_reports_an_ignored_file_where_a_directory_goes(self, tmp_path):
        # Arrange
        sha = repo_with_commit(tmp_path, "x/y")
        ignore(tmp_path, "x")
        write(tmp_path, "x")
        # Act
        res = run(str(tmp_path), sha)
        # Assert
        assert paths(res) == ["x"]

    def test_reports_the_files_of_an_ignored_directory_where_a_file_goes(self, tmp_path):
        # Arrange
        sha = repo_with_commit(tmp_path, "x")
        ignore(tmp_path, "x/")
        write(tmp_path, "x/inner")
        # Act
        res = run(str(tmp_path), sha)
        # Assert
        assert paths(res) == ["x/inner"]

    def test_reports_the_ignored_files_inside_a_directory_where_a_file_goes(self, tmp_path):
        # Arrange
        sha = repo_with_commit(tmp_path, "x")
        ignore(tmp_path, "x/*")
        write(tmp_path, "x/keep")
        # Act
        res = run(str(tmp_path), sha)
        # Assert
        assert paths(res) == ["x/keep"]

    def test_finds_a_directory_whose_name_differs_only_in_case(self, tmp_path):
        # Arrange
        sha = repo_with_commit(tmp_path, "X")
        ignore(tmp_path, "x/*")
        write(tmp_path, "x/keep")
        if not (tmp_path / "X").exists():
            pytest.skip("the file system is case-sensitive")
        # Act
        res = run(str(tmp_path), sha)
        # Assert
        assert paths(res) == ["x/keep"]

    def test_leaves_out_an_ignored_file_in_a_directory_the_commit_writes_into(self, tmp_path):
        # Arrange
        sha = repo_with_commit(tmp_path, "x/new")
        ignore(tmp_path, "x/old")
        write(tmp_path, "x/old")
        # Act
        res = run(str(tmp_path), sha)
        # Assert
        assert paths(res) == []

    def test_leaves_out_a_tracked_file_the_commit_modifies(self, tmp_path):
        # Arrange
        repo_with_commit(tmp_path, "new.txt")
        git(tmp_path, "switch", "-q", "-C", "src")
        (tmp_path / "base.txt").write_text("changed", encoding="utf-8")
        git(tmp_path, "commit", "-q", "-a", "-m", "change base")
        sha = git(tmp_path, "rev-parse", "HEAD")
        git(tmp_path, "switch", "-q", "main")
        ignore(tmp_path, "*.txt")
        # Act
        res = run(str(tmp_path), sha)
        # Assert
        assert paths(res) == []

    def test_reports_an_ignored_symlink_to_a_directory(self, tmp_path):
        # Arrange
        sha = repo_with_commit(tmp_path, "x/y")
        ignore(tmp_path, "x", "real/")
        write(tmp_path, "real/y")
        try:
            (tmp_path / "x").symlink_to("real", target_is_directory=True)
        except OSError:
            pytest.skip("symlinks are not available")
        # Act
        res = run(str(tmp_path), sha)
        # Assert
        assert paths(res) == ["x"]

    @pytest.mark.parametrize(
        ("local_files", "expected"),
        [(["v/lib/f"], ["v/lib/"]), ([], [])],
        ids=["existing-file", "new-file"],
    )
    def test_reports_an_ignored_nested_repository_holding_a_picked_file(self, tmp_path, local_files, expected):
        # Arrange
        sha = repo_with_commit(tmp_path, "v/lib/f")
        ignore(tmp_path, "v/")
        nested = tmp_path / "v" / "lib"
        nested.mkdir(parents=True)
        git(nested, "init", "-q")
        for name in local_files:
            write(tmp_path, name)
        # Act
        res = run(str(tmp_path), sha)
        # Assert
        assert paths(res) == expected

    def test_leaves_out_a_tracked_submodule(self, tmp_path):
        # Arrange
        sha = repo_with_commit(tmp_path, "v/lib/f")
        write(tmp_path, "v/lib/f")
        git(tmp_path / "v" / "lib", "init", "-q")
        base = git(tmp_path, "rev-parse", "HEAD")
        git(tmp_path, "update-index", "--add", "--cacheinfo", f"160000,{base},v/lib")
        # Act
        res = run(str(tmp_path), sha)
        # Assert
        assert paths(res) == []

    def test_reports_nothing_without_a_local_file(self, tmp_path):
        # Arrange
        sha = repo_with_commit(tmp_path, "new.txt")
        ignore(tmp_path, "*.txt")
        # Act
        res = run(str(tmp_path), sha)
        # Assert
        assert paths(res) == []

    def test_reports_an_untracked_file_that_is_not_ignored(self, tmp_path):
        # Arrange
        sha = repo_with_commit(tmp_path, "new.txt")
        write(tmp_path, "new.txt")
        # Act
        res = run(str(tmp_path), sha)
        # Assert
        assert paths(res) == ["new.txt"]

    def test_reports_a_file_that_an_earlier_pick_would_start_to_ignore(self, tmp_path):
        # Arrange
        repo_with_commit(tmp_path, "new.txt")
        git(tmp_path, "switch", "-q", "src")
        (tmp_path / ".gitignore").write_text("*.log\n", encoding="utf-8")
        git(tmp_path, "add", ".gitignore")
        git(tmp_path, "commit", "-q", "-m", "ignore logs")
        first = git(tmp_path, "rev-parse", "HEAD")
        write(tmp_path, "a.log")
        git(tmp_path, "add", "-f", "a.log")
        git(tmp_path, "commit", "-q", "-m", "add log")
        second = git(tmp_path, "rev-parse", "HEAD")
        git(tmp_path, "switch", "-q", "main")
        write(tmp_path, "a.log")
        # Act
        res = run(str(tmp_path), first, second)
        # Assert
        assert paths(res) == ["a.log"]

    @pytest.mark.skipif(os.name == "nt", reason="a carriage return in a file name")
    def test_keeps_a_carriage_return_in_a_name(self, tmp_path):
        # Arrange
        sha = repo_with_commit(tmp_path, "Icon\r")
        write(tmp_path, "Icon\r")
        # Act
        res = run(str(tmp_path), sha)
        # Assert
        assert paths(res) == ["Icon\r"]

    def test_leaves_out_a_tracked_file(self, tmp_path):
        # Arrange
        sha = repo_with_commit(tmp_path, "new.txt")
        ignore(tmp_path, "*.txt")
        write(tmp_path, "new.txt")
        git(tmp_path, "add", "-f", "new.txt")
        # Act
        res = run(str(tmp_path), sha)
        # Assert
        assert paths(res) == []

    def test_leaves_out_a_path_the_commit_only_deletes(self, tmp_path):
        # Arrange
        repo_with_commit(tmp_path, "new.txt")
        write(tmp_path, "gone.txt")
        git(tmp_path, "add", "gone.txt")
        git(tmp_path, "commit", "-q", "-m", "add gone")
        git(tmp_path, "switch", "-q", "-C", "src")
        git(tmp_path, "rm", "-q", "gone.txt")
        git(tmp_path, "commit", "-q", "-m", "delete on src")
        sha = git(tmp_path, "rev-parse", "HEAD")
        git(tmp_path, "switch", "-q", "main")
        git(tmp_path, "rm", "-q", "gone.txt")
        git(tmp_path, "commit", "-q", "-m", "remove on main")
        ignore(tmp_path, "gone.txt")
        write(tmp_path, "gone.txt")
        # Act
        res = run(str(tmp_path), sha)
        # Assert
        assert paths(res) == []

    def test_reports_an_unknown_sha(self, tmp_path):
        # Arrange
        repo_with_commit(tmp_path, "new.txt")
        # Act
        res = run(str(tmp_path), "0" * 40)
        # Assert
        assert res.returncode == 1
        assert json.loads(res.stdout)["code"] == "git-error"

    def test_rejects_a_short_sha(self, tmp_path):
        # Arrange
        args = [str(tmp_path), "abc1234"]
        # Act
        res = run(*args)
        # Assert
        assert (res.returncode, res.stdout) == (2, "")
        assert res.stderr.startswith("usage:")
