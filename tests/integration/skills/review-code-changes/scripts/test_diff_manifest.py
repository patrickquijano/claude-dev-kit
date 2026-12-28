import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from support import ROOT

SCRIPT = str(ROOT / "skills" / "review-code-changes" / "scripts" / "diff_manifest.py")
ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def git(cwd, *args):
    return subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, timeout=30, check=True, env=ENV
    ).stdout


def run_raw(*args):
    result = subprocess.run(
        [sys.executable, SCRIPT, *args], capture_output=True, text=True, timeout=30, check=True, env=ENV
    )
    return result.stdout


def run(*args):
    return json.loads(run_raw(*args))


def init_repo(path):
    path.mkdir()
    git(path, "init", "-q", "-b", "main")
    git(path, "config", "user.email", "t@example.com")
    git(path, "config", "user.name", "t")
    git(path, "config", "commit.gpgsign", "false")
    return path


def make_repo(tmp_path, name="repo", config=()):
    root = init_repo(tmp_path / name)
    for key, value in config:
        git(root, "config", key, value)
    (root / "tracked.txt").write_text("one\ntwo\nthree\n")
    (root / "staged.txt").write_text("a\n")
    git(root, "add", ".")
    git(root, "commit", "-q", "-m", "init")
    (root / "tracked.txt").write_text("one\nTWO\nthree\n")
    (root / "staged.txt").write_text("a\nb\n")
    git(root, "add", "staged.txt")
    (root / "sub").mkdir()
    (root / "sub" / "new.txt").write_text("fresh\n")
    return root


def make_clean_repo(tmp_path, name="clean"):
    """A repo with one committed file and no pending changes."""
    root = init_repo(tmp_path / name)
    (root / "a.txt").write_text("x\n")
    git(root, "add", ".")
    git(root, "commit", "-q", "-m", "init")
    return root


def scratch_dir(root, tag):
    """A scratch directory next to the repo, inside the test's tmp_path."""
    return str(root.parent / f"scratch-{tag}")


def scope_with_plan(root, scratch):
    """Run `scope`, then write `tracked.txt` as the only planned path."""
    run("scope", "--root", str(root), "--scratch", scratch)
    paths = Path(scratch) / "paths.txt"
    paths.write_text("tracked.txt\n")
    return str(paths)


@pytest.fixture
def cleanup():
    dirs = []
    yield dirs
    for d in dirs:
        shutil.rmtree(d, ignore_errors=True)


class TestScope:
    def test_lists_tracked_staged_and_untracked_files_with_hunks(self, tmp_path):
        # Arrange
        root = make_repo(tmp_path)
        # Act
        out = run("scope", "--root", str(root), "--scratch", scratch_dir(root, "s1"))
        # Assert
        assert [[f["path"], len(f["hunks"])] for f in out["files"]] == [
            ["staged.txt", 1],
            ["sub/new.txt", 1],
            ["tracked.txt", 1],
        ]

    def test_gives_byte_identical_json_on_two_runs(self, tmp_path):
        # Arrange
        root = make_repo(tmp_path)
        args = ["scope", "--root", str(root), "--scratch", scratch_dir(root, "s2")]
        first = run_raw(*args)
        # Act
        second = run_raw(*args)
        # Assert
        assert second == first

    def test_uses_head_as_the_base_on_the_default_branch(self, tmp_path):
        # Arrange
        root = make_repo(tmp_path)
        # Act
        out = run("scope", "--root", str(root), "--scratch", scratch_dir(root, "s3"))
        # Assert
        assert out["base"] == out["head"]

    def test_diffs_against_a_previous_review_commit_that_is_an_ancestor_of_head(self, tmp_path):
        # Arrange
        repo = make_clean_repo(tmp_path)
        since = git(repo, "rev-parse", "HEAD").strip()
        (repo / "b.txt").write_text("y\n")
        git(repo, "add", "b.txt")
        git(repo, "commit", "-q", "-m", "second")
        # Act
        out = run("scope", "--root", str(repo), "--scratch", scratch_dir(repo, "since"), "--since", since)
        # Assert
        assert [out["mode"], out["sinceStatus"], out["base"], [f["path"] for f in out["files"]]] == [
            "delta",
            "used",
            since,
            ["b.txt"],
        ]

    def test_falls_back_to_the_full_scope_for_an_existing_commit_that_is_not_an_ancestor_of_head(self, tmp_path):
        # Arrange
        repo = make_clean_repo(tmp_path)
        git(repo, "checkout", "-q", "-b", "side")
        (repo / "side.txt").write_text("s\n")
        git(repo, "add", "side.txt")
        git(repo, "commit", "-q", "-m", "side")
        since = git(repo, "rev-parse", "HEAD").strip()
        git(repo, "checkout", "-q", "main")
        (repo / "b.txt").write_text("y\n")
        git(repo, "add", "b.txt")
        git(repo, "commit", "-q", "-m", "second")
        # Act
        out = run("scope", "--root", str(repo), "--scratch", scratch_dir(repo, "side"), "--since", since)
        # Assert
        assert [out["mode"], out["sinceStatus"]] == ["full", "ignored: not an ancestor of HEAD"]

    def test_falls_back_to_the_full_scope_for_a_commit_that_does_not_exist(self, tmp_path):
        # Arrange
        root = make_repo(tmp_path)
        # Act
        out = run("scope", "--root", str(root), "--scratch", scratch_dir(root, "nosince"), "--since", "c" * 40)
        # Assert
        assert [out["mode"], out["sinceStatus"]] == ["full", "ignored: unknown commit"]

    def test_skips_an_untracked_env_file_and_never_copies_it_into_scratch(self, tmp_path):
        # Arrange
        repo = make_repo(tmp_path)
        (repo / ".env").write_text("SECRET=1\n")
        scratch = scratch_dir(repo, "s4")
        # Act
        out = run("scope", "--root", str(repo), "--scratch", scratch)
        # Assert
        assert [
            [s for s in out["skipped"] if s["path"] == ".env"],
            (Path(scratch) / "head" / ".env").exists(),
        ] == [[{"path": ".env", "reason": "sensitive"}], False]

    def test_reports_a_clean_tree_as_no_files(self, tmp_path, cleanup):
        # Arrange
        clean = make_clean_repo(tmp_path)
        # Act
        out = run("scope", "--root", str(clean))
        # Assert
        cleanup.append(out["scratch"])
        assert out["files"] == []

    def test_creates_the_default_scratch_under_the_cdk_rcc_scratch_prefix(self, tmp_path, cleanup):
        # Arrange
        clean = make_clean_repo(tmp_path)
        # Act
        out = run("scope", "--root", str(clean))
        # Assert
        cleanup.append(out["scratch"])
        assert Path(out["scratch"]).name.startswith("cdk-rcc-scratch-")

    def test_exits_1_with_a_usage_line_without_root(self):
        # Arrange / Act
        result = subprocess.run([sys.executable, SCRIPT, "scope"], capture_output=True, text=True, timeout=30, env=ENV)
        # Assert
        assert [result.returncode, result.stderr.startswith("diff-manifest: usage: scope")] == [1, True]

    def test_exits_2_for_an_unknown_command(self):
        # Arrange / Act
        result = subprocess.run([sys.executable, SCRIPT, "nope"], capture_output=True, text=True, timeout=30, env=ENV)
        # Assert
        assert [result.returncode, result.stdout] == [2, ""]


class TestSnapshotAndDelta:
    def test_reports_the_path_and_hunks_of_an_edit_made_after_the_snapshot(self, tmp_path):
        # Arrange
        root = make_repo(tmp_path)
        scratch = scratch_dir(root, "d1")
        paths = scope_with_plan(root, scratch)
        run("snapshot", "--root", str(root), "--scratch", scratch, "--paths", paths)
        (root / "tracked.txt").write_text("one\nTWO\nthree\nfour\n")
        # Act
        out = run("delta", "--root", str(root), "--scratch", scratch, "--paths", paths, "--round", "1")
        # Assert
        assert [[f["path"], f["hunks"]] for f in out["files"]] == [
            ["tracked.txt", [{"id": "tracked.txt:1", "newStart": 1, "newLines": 4}]]
        ]

    def test_skips_a_path_under_a_symlinked_directory_that_points_outside_the_repo(self, tmp_path):
        # Arrange
        repo = make_repo(tmp_path)
        outside = tmp_path / "outside"
        outside.mkdir()
        (outside / "x.txt").write_text("secret\n")
        (repo / "link").symlink_to(outside)
        scratch = scratch_dir(repo, "d3")
        run("scope", "--root", str(repo), "--scratch", scratch)
        paths = Path(scratch) / "paths.txt"
        paths.write_text("link/x.txt\n")
        # Act
        out = run("delta", "--root", str(repo), "--scratch", scratch, "--paths", str(paths), "--round", "1")
        # Assert
        assert [out["skipped"], (Path(scratch) / "head" / "link" / "x.txt").exists()] == [
            [{"path": "link/x.txt", "reason": "outside root"}],
            False,
        ]

    def test_diffs_a_file_created_after_the_snapshot_recorded_it_as_absent(self, tmp_path):
        # Arrange
        repo = make_repo(tmp_path)
        scratch = scratch_dir(repo, "d4")
        run("scope", "--root", str(repo), "--scratch", scratch)
        paths = Path(scratch) / "paths.txt"
        paths.write_text("late.txt\n")
        run("snapshot", "--root", str(repo), "--scratch", scratch, "--paths", str(paths))
        (repo / "late.txt").write_text("new\n")
        # Act
        out = run("delta", "--root", str(repo), "--scratch", scratch, "--paths", str(paths), "--round", "1")
        # Assert
        assert [f["path"] for f in out["files"]] == ["late.txt"]

    def test_excludes_an_existing_file_that_was_never_snapshotted(self, tmp_path):
        # Arrange
        root = make_repo(tmp_path)
        scratch = scratch_dir(root, "d5")
        paths = scope_with_plan(root, scratch)
        # Act
        out = run("delta", "--root", str(root), "--scratch", scratch, "--paths", paths, "--round", "1")
        # Assert
        assert [out["files"], out["skipped"]] == [[], [{"path": "tracked.txt", "reason": "not snapshotted"}]]

    def test_reports_no_files_when_nothing_changed_since_the_snapshot(self, tmp_path):
        # Arrange
        root = make_repo(tmp_path)
        scratch = scratch_dir(root, "d2")
        paths = scope_with_plan(root, scratch)
        run("snapshot", "--root", str(root), "--scratch", scratch, "--paths", paths)
        # Act
        out = run("delta", "--root", str(root), "--scratch", scratch, "--paths", paths, "--round", "1")
        # Assert
        assert [out["files"], out["batches"]] == [[], []]


class TestVerify:
    def test_is_ok_right_after_scope(self, tmp_path):
        # Arrange
        root = make_repo(tmp_path)
        scratch = scratch_dir(root, "v1")
        paths = scope_with_plan(root, scratch)
        # Act
        out = run("verify", "--root", str(root), "--scratch", scratch, "--paths", paths)
        # Assert
        assert [out["ok"], out["drifted"]] == [True, []]

    def test_reports_drift_after_the_file_is_edited(self, tmp_path):
        # Arrange
        root = make_repo(tmp_path)
        scratch = scratch_dir(root, "v2")
        paths = scope_with_plan(root, scratch)
        (root / "tracked.txt").write_text("edited\n")
        # Act
        out = run("verify", "--root", str(root), "--scratch", scratch, "--paths", paths)
        # Assert
        assert [out["ok"], out["drifted"]] == [False, [{"path": "tracked.txt", "reason": "changed since review"}]]


class TestMnemonicPrefix:
    def test_keeps_the_manifest_paths_correct(self, tmp_path):
        # Arrange
        root = make_repo(tmp_path, config=[("diff.mnemonicPrefix", "true")])
        # Act
        out = run("scope", "--root", str(root), "--scratch", scratch_dir(root, "m1"))
        # Assert
        assert [f["path"] for f in out["files"]] == ["staged.txt", "sub/new.txt", "tracked.txt"]


class TestDeletionsRenamesAndSensitiveOnlyChanges:
    def test_reviews_a_deletion_only_change_and_verifies_it_stays_deleted(self, tmp_path):
        # Arrange
        repo = make_clean_repo(tmp_path)
        (repo / "a.txt").unlink()
        scratch = scratch_dir(repo, "del")
        scoped = run("scope", "--root", str(repo), "--scratch", scratch)
        paths = Path(scratch) / "paths.txt"
        paths.write_text("a.txt\n")
        # Act
        out = run("verify", "--root", str(repo), "--scratch", scratch, "--paths", str(paths))
        # Assert
        assert [[[f["path"], f["deleted"]] for f in scoped["files"]], scoped["skipped"], out["ok"]] == [
            [["a.txt", True]],
            [],
            True,
        ]
        assert "-x" in (Path(scratch) / "diff.patch").read_text()
        assert not (Path(scratch) / "head" / "a.txt").exists()

    def test_verifies_a_deletion_whose_ignored_file_stayed_on_disk(self, tmp_path):
        # Arrange
        repo = make_clean_repo(tmp_path)
        git(repo, "rm", "-q", "--cached", "a.txt")
        (repo / ".git" / "info").mkdir(exist_ok=True)
        (repo / ".git" / "info" / "exclude").write_text("a.txt\n")
        scratch = scratch_dir(repo, "cached")
        scoped = run("scope", "--root", str(repo), "--scratch", scratch)
        paths = Path(scratch) / "paths.txt"
        paths.write_text("a.txt\n")
        # Act
        out = run("verify", "--root", str(repo), "--scratch", scratch, "--paths", str(paths))
        # Assert
        assert [scoped["presentDeletions"], out["ok"], out["drifted"]] == [["a.txt"], True, []]

    def test_reports_drift_when_a_deleted_file_appears_after_scope(self, tmp_path):
        # Arrange
        repo = make_clean_repo(tmp_path)
        (repo / "a.txt").unlink()
        scratch = scratch_dir(repo, "back")
        run("scope", "--root", str(repo), "--scratch", scratch)
        paths = Path(scratch) / "paths.txt"
        paths.write_text("a.txt\n")
        (repo / "a.txt").write_text("x\n")
        # Act
        out = run("verify", "--root", str(repo), "--scratch", scratch, "--paths", str(paths))
        # Assert
        assert out["drifted"] == [{"path": "a.txt", "reason": "recreated since review"}]

    def test_records_both_sides_of_a_rename(self, tmp_path):
        # Arrange
        repo = make_clean_repo(tmp_path)
        git(repo, "mv", "a.txt", "b.txt")
        # Act
        out = run("scope", "--root", str(repo), "--scratch", scratch_dir(repo, "mv"))
        # Assert
        assert [[f["path"], f["oldPath"]] for f in out["files"]] == [["b.txt", "a.txt"]]

    def test_leaves_a_sensitive_only_change_with_nothing_to_review(self, tmp_path):
        # Arrange
        repo = make_clean_repo(tmp_path)
        (repo / ".env").write_text("A=1\n")
        scratch = scratch_dir(repo, "env")
        # Act
        out = run("scope", "--root", str(repo), "--scratch", scratch)
        # Assert
        assert [out["files"], out["skipped"]] == [[], [{"path": ".env", "reason": "sensitive"}]]
        assert "A=1" not in (Path(scratch) / "diff.patch").read_text()
