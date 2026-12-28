import dataclasses
import json

import pytest
from support import load_script

mod = load_script("skills/review-code-changes/scripts/diff_manifest.py")

PATCH = "\n".join(
    [
        "diff --git a/a.js b/a.js",
        "index 1..2 100644",
        "--- a/a.js",
        "+++ b/a.js",
        "@@ -1,2 +1,3 @@",
        " x",
        "+y",
        " z",
        "@@ -10 +11,0 @@",
        "-gone",
        "",
    ]
)
DELETION = "diff --git a/d.js b/d.js\ndeleted file mode 100644\n--- a/d.js\n+++ /dev/null\n@@ -1 +0,0 @@\n-x\n"
FILE = mod.FileStat(True, 10)
SCOPE_TABLE = {"rev-parse": "abc\n", "symbolic-ref": "origin/main\n", "branch": "main\n", "diff": PATCH, "ls-files": ""}


def res(status=0, stdout=""):
    return mod.GitResult(status, stdout, "")


def git_stub(table):
    """Spawn stub: the first git argument found in `table` selects a stdout string or a GitResult."""

    def spawn(args, _cwd="/r"):
        if "--verify" in args and any(a.startswith("refs/remotes/") for a in args):
            return res(1)
        key = next((a for a in args if a in table), None)
        hit = table.get(key, "")
        return res(0, hit) if isinstance(hit, str) else hit

    return spawn


def as_git(table):
    spawn = git_stub(table)
    return lambda args, ok=(0,): spawn(args)


def spy(inner):
    calls = []

    def spawn(args, cwd="/r"):
        calls.append(list(args))
        return inner(args, cwd)

    return calls, spawn


def scope_git(untracked=""):
    git = git_stub({**SCOPE_TABLE, "ls-files": untracked})
    return spy(lambda args, cwd: res(1) if "--no-index" in args else git(args, cwd))


def no_index_targets(calls):
    return [a[-1] for a in calls if "--no-index" in a]


def make_deps(files=None, **over):
    """Stubbed Deps over an in-memory file map; returns (deps, written files)."""
    files = files or {}
    written = {}

    def read_text(path):
        if path in files:
            return files[path]
        raise FileNotFoundError(path)

    def write_text(path, text):
        written[path] = text

    deps = mod.Deps(
        spawn=lambda args, cwd: res(),
        copy_file=lambda src, dest: None,
        lstat=lambda path: FILE,
        mkdir=lambda path: None,
        read_dir=lambda path: [],
        read_bytes=lambda path: read_text(path).encode(),
        read_text=read_text,
        realpath=lambda path: path,
        rm=lambda path: None,
        write_text=write_text,
        make_scratch=lambda: "/scratch",
        log=lambda text: None,
        error=lambda text: None,
    )
    return dataclasses.replace(deps, **over), written


def missing(_path):
    raise FileNotFoundError(_path)


def escapes_root(path):
    return "/r" if path == "/r" else "/elsewhere/a.js"


class TestIsSafePath:
    @pytest.mark.parametrize("path", ["src/a-b.test.mjs", "a/b/.c.json"])
    def test_accepts_a_relative_path(self, path):
        # Arrange / Act
        ok = mod.is_safe_path(path)
        # Assert
        assert ok is True

    @pytest.mark.parametrize("path", ["../x", "/x", "-x", "a b", "a;b", "a/../b", "a/..", "", None])
    def test_rejects_traversal_odd_characters_empty_and_non_strings(self, path):
        # Arrange / Act
        ok = mod.is_safe_path(path)
        # Assert
        assert ok is False


class TestParseDiff:
    def test_reads_hunks_with_new_side_start_and_length(self):
        # Arrange
        text = PATCH
        # Act
        [file] = mod.parse_diff(text)
        # Assert
        assert file["hunks"] == [
            {"id": "a.js:1", "newStart": 1, "newLines": 3},
            {"id": "a.js:11", "newStart": 11, "newLines": 0},
        ]

    def test_marks_a_binary_file_as_skipped_and_keeps_a_deleted_file_as_deleted(self):
        # Arrange
        text = "diff --git a/b.png b/b.png\nBinary files a/b.png and b/b.png differ\n" + DELETION
        # Act
        files = mod.parse_diff(text)
        # Assert
        assert [[f["path"], f["skip"], f.get("deleted")] for f in files] == [
            ["b.png", "binary", None],
            ["d.js", None, True],
        ]

    @pytest.mark.parametrize(
        ("text", "skip"),
        [
            ("diff --git a/a b.js b/a b.js\ndeleted file mode 100644\n--- a/a b.js\t\n+++ /dev/null\n", "unsafe path"),
            (DELETION + "-" + "x" * mod.MAX_FILE_BYTES + "\n", "oversized"),
        ],
    )
    def test_skips_a_deletion_that_is_unsafe_or_too_large(self, text, skip):
        # Arrange / Act
        [file] = mod.parse_diff(text)
        # Assert
        assert file["skip"] == skip

    def test_skips_a_rename_from_an_unsafe_old_path(self):
        # Arrange
        text = "diff --git a/a b.js b/n.js\nsimilarity index 100%\nrename from a b.js\nrename to n.js\n"
        # Act
        [file] = mod.parse_diff(text)
        # Assert
        assert file["skip"] == "unsafe path"

    def test_marks_an_unsafe_path_as_skipped(self):
        # Arrange
        text = "diff --git a/a b.js b/a b.js\n--- a/a b.js\n+++ b/a b.js\n@@ -1 +1 @@\n-x\n+y\n"
        # Act
        [file] = mod.parse_diff(text)
        # Assert
        assert file["skip"] == "unsafe path"

    def test_ignores_text_with_no_diff_sections(self):
        # Arrange
        text = "nothing here"
        # Act
        files = mod.parse_diff(text)
        # Assert
        assert files == []

    def test_reads_the_new_path_of_a_rename(self):
        # Arrange
        text = "diff --git a/o.js b/n.js\nsimilarity index 100%\nrename from o.js\nrename to n.js\n"
        # Act
        [file] = mod.parse_diff(text)
        # Assert
        assert [file["path"], file["oldPath"]] == ["n.js", "o.js"]


class TestMakeBatches:
    def test_splits_at_60_files(self):
        # Arrange
        files = [{"path": f"f{i}", "lines": 1} for i in range(61)]
        # Act
        batches = mod.make_batches(files)
        # Assert
        assert [len(b) for b in batches] == [60, 1]

    def test_keeps_exactly_60_files_in_one_batch(self):
        # Arrange
        files = [{"path": f"f{i}", "lines": 1} for i in range(60)]
        # Act
        batches = mod.make_batches(files)
        # Assert
        assert len(batches) == 1

    def test_keeps_exactly_3000_lines_in_one_batch(self):
        # Arrange
        files = [{"path": "a", "lines": 1500}, {"path": "b", "lines": 1500}]
        # Act
        batches = mod.make_batches(files)
        # Assert
        assert batches == [["a", "b"]]

    def test_gives_a_file_over_3000_lines_its_own_batch(self):
        # Arrange
        files = [{"path": "a", "lines": 10}, {"path": "b", "lines": 4000}, {"path": "c", "lines": 10}]
        # Act
        batches = mod.make_batches(files)
        # Assert
        assert batches == [["a"], ["b"], ["c"]]

    def test_starts_a_new_batch_at_3001_lines(self):
        # Arrange
        files = [{"path": "a", "lines": 1500}, {"path": "b", "lines": 1501}]
        # Act
        batches = mod.make_batches(files)
        # Assert
        assert batches == [["a"], ["b"]]

    def test_returns_no_batch_for_no_files(self):
        # Arrange
        files = []
        # Act
        batches = mod.make_batches(files)
        # Assert
        assert batches == []


def table_git(table, status=lambda args: 0):
    return lambda args, ok=(0,): res(status(args), table.get(args[0], ""))


def on_main(remote, merge_base):
    """Git stub for the default branch `main`; `remote` is the `--verify` status and `merge_base` the reply."""
    calls = []

    def git(args, ok=(0,)):
        calls.append(list(args))
        if "--verify" in args:
            return res(remote)
        if args[0] == "merge-base":
            return merge_base
        return res(0, {"rev-parse": "abc\n", "symbolic-ref": "origin/main\n", "branch": "main\n"}[args[0]])

    return calls, git


class TestResolveBase:
    def test_uses_head_on_the_default_branch_when_origin_has_no_such_ref(self):
        # Arrange
        table = {"rev-parse": "abc\n", "symbolic-ref": "origin/main\n", "branch": "main\n"}
        git = table_git(table, lambda args: 1 if "--verify" in args else 0)
        # Act
        result = mod.resolve_base(git)
        # Assert
        assert result["base"] == "abc"

    def test_uses_the_merge_base_with_origin_on_the_default_branch(self):
        # Arrange
        _calls, git = on_main(0, res(0, "def\n"))
        # Act
        result = mod.resolve_base(git)
        # Assert
        assert result["base"] == "def"

    def test_asks_for_the_merge_base_with_the_remote_ref_of_the_default_branch(self):
        # Arrange
        calls, git = on_main(0, res(0, "def\n"))
        # Act
        mod.resolve_base(git)
        # Assert
        assert next(a for a in calls if a[0] == "merge-base") == ["merge-base", "HEAD", "refs/remotes/origin/main"]

    def test_uses_head_on_the_default_branch_when_the_remote_ref_is_missing(self):
        # Arrange
        _calls, git = on_main(1, res(0, "def\n"))
        # Act
        result = mod.resolve_base(git)
        # Assert
        assert result["base"] == "abc"

    def test_throws_when_the_default_branch_has_no_merge_base_with_origin(self):
        # Arrange
        _calls, git = on_main(0, res(1))
        # Act / Assert
        with pytest.raises(RuntimeError, match="no merge base between HEAD and refs/remotes/origin/main"):
            mod.resolve_base(git)

    def test_uses_the_merge_base_on_a_feature_branch(self):
        # Arrange
        table = {"rev-parse": "abc\n", "symbolic-ref": "origin/main\n", "branch": "feat/x\n", "merge-base": "def\n"}
        git = table_git(table)
        # Act
        result = mod.resolve_base(git)
        # Assert
        assert result["base"] == "def"

    def test_falls_back_to_master_when_origin_head_and_main_are_absent(self):
        # Arrange
        def git(args, ok=(0,)):
            if args[0] == "symbolic-ref":
                return res(128)
            if "refs/heads/main" in args or "refs/remotes/origin/master" in args:
                return res(1)
            return res(0, {"rev-parse": "abc\n", "branch": "master\n"}[args[0]])

        # Act
        result = mod.resolve_base(git)
        # Assert
        assert [result["base"], result["defaultBranch"]] == ["abc", "master"]

    def test_uses_head_with_no_default_branch_when_none_exists(self):
        # Arrange
        def git(args, ok=(0,)):
            if args[0] == "symbolic-ref":
                return res(128)
            if "--verify" in args:
                return res(1)
            return res(0, {"rev-parse": "abc\n", "branch": "feat/x\n"}[args[0]])

        # Act
        result = mod.resolve_base(git)
        # Assert
        assert [result["base"], result["defaultBranch"]] == ["abc", None]

    def test_throws_when_no_merge_base_exists(self):
        # Arrange
        table = {"rev-parse": "abc\n", "symbolic-ref": "origin/main\n", "branch": "feat/x\n"}
        git = table_git(table, lambda args: 1 if args[0] == "merge-base" else 0)
        # Act / Assert
        with pytest.raises(RuntimeError, match="no merge base"):
            mod.resolve_base(git)

    def test_throws_when_no_merge_base_exists_with_the_master_fallback(self):
        # Arrange
        def git(args, ok=(0,)):
            if args[0] == "symbolic-ref":
                return res(128)
            if args[0] == "rev-parse" and "refs/heads/main" in args:
                return res(1)
            if args[0] == "merge-base":
                return res(1)
            return res(0, {"rev-parse": "abc\n", "branch": "feat/x\n"}[args[0]])

        # Act / Assert
        with pytest.raises(RuntimeError, match="no merge base between HEAD and master"):
            mod.resolve_base(git)


class TestAssertScratch:
    @pytest.mark.parametrize("scratch", ["/tmp/s", "/r/.scratch"])
    def test_accepts_a_sibling_or_inner_directory(self, scratch):
        # Arrange / Act
        result = mod.assert_scratch("/r", scratch)
        # Assert
        assert result is None

    @pytest.mark.parametrize(("root", "scratch"), [("/r", "/r"), ("/r", "/"), ("/home/u/repo", "/home/u")])
    def test_rejects_the_root_the_filesystem_root_and_an_ancestor(self, root, scratch):
        # Arrange / Act / Assert
        with pytest.raises(ValueError, match="unsafe --scratch"):
            mod.assert_scratch(root, scratch)


SHA = "a" * 40


def merge_base_reply(stdout):
    """Git stub whose calls naming `origin/main` print `stdout`, and all others print nothing."""
    return lambda args, ok=(0,): res(0, stdout if "origin/main" in args else "")


class TestResolveSince:
    def test_uses_a_full_sha_that_exists_and_is_an_ancestor_of_head(self):
        # Arrange
        git = as_git({})
        # Act
        out = mod.resolve_since(git, SHA)
        # Assert
        assert out == {"since": SHA, "sinceStatus": "used"}

    def test_reports_none_when_no_commit_is_passed(self):
        # Arrange
        git = as_git({})
        # Act
        out = mod.resolve_since(git, None)
        # Assert
        assert out == {"since": None, "sinceStatus": "none"}

    def test_ignores_a_value_that_is_not_a_full_sha(self):
        # Arrange
        git = as_git({})
        # Act
        out = mod.resolve_since(git, "--output=x")
        # Assert
        assert out == {"since": None, "sinceStatus": "ignored: not a full sha"}

    def test_ignores_an_unknown_commit(self):
        # Arrange
        git = as_git({"cat-file": res(128)})
        # Act
        out = mod.resolve_since(git, SHA)
        # Assert
        assert out == {"since": None, "sinceStatus": "ignored: unknown commit"}

    def test_ignores_a_commit_that_is_not_an_ancestor_of_head(self):
        # Arrange
        git = as_git({"merge-base": res(1)})
        # Act
        out = mod.resolve_since(git, SHA)
        # Assert
        assert out == {"since": None, "sinceStatus": "ignored: not an ancestor of HEAD"}

    def test_ignores_a_commit_whose_merge_base_with_the_default_branch_differs_from_head(self):
        # Arrange
        git = merge_base_reply("old\n")
        resolved = {"head": "h", "base": "new", "defaultBranch": "origin/main"}
        # Act
        out = mod.resolve_since(git, SHA, resolved)
        # Assert
        assert out == {"since": None, "sinceStatus": "ignored: default branch merged since"}

    def test_uses_a_commit_that_shares_the_merge_base_with_head(self):
        # Arrange
        git = merge_base_reply("same\n")
        resolved = {"head": "h", "base": "same", "defaultBranch": "origin/main"}
        # Act
        out = mod.resolve_since(git, SHA, resolved)
        # Assert
        assert out == {"since": SHA, "sinceStatus": "used"}


def lstat_for(path, result):
    """`lstat` stub: `result` (a FileStat, or an exception raised) for `path`, a regular file for all others."""

    def lstat(p):
        if p != path:
            return FILE
        if isinstance(result, Exception):
            raise result
        return result

    return lstat


class TestScope:
    def test_diffs_against_a_usable_since_commit_and_reports_delta_mode(self):
        # Arrange
        since = "b" * 40
        _calls, spawn = scope_git()
        deps, _ = make_deps(spawn=spawn)
        # Act
        out = mod.scope(["--root", "/r", "--since", since], deps)
        # Assert
        assert [out["base"], out["mode"], out["sinceStatus"]] == [since, "delta", "used"]

    def test_falls_back_to_the_merge_base_when_since_is_not_an_ancestor(self):
        # Arrange
        deps, _ = make_deps(spawn=git_stub({**SCOPE_TABLE, "merge-base": res(1)}))
        # Act
        out = mod.scope(["--root", "/r", "--since", "b" * 40], deps)
        # Assert
        assert [out["base"], out["mode"], out["sinceStatus"]] == ["abc", "full", "ignored: not an ancestor of HEAD"]

    def test_returns_the_manifest_with_hunks_and_one_batch(self):
        # Arrange
        deps, _ = make_deps(spawn=git_stub(SCOPE_TABLE))
        # Act
        out = mod.scope(["--root", "/r"], deps)
        # Assert
        assert [out["files"][0]["path"], out["batches"], out["base"]] == ["a.js", [["a.js"]], "abc"]

    def test_writes_the_manifest_and_the_patch_into_the_scratch_directory(self):
        # Arrange
        deps, written = make_deps(spawn=git_stub(SCOPE_TABLE))
        # Act
        mod.scope(["--root", "/r", "--scratch", "/s"], deps)
        # Assert
        assert sorted(written) == ["/s/batch-1.txt", "/s/diff.patch", "/s/manifest.json"]

    def test_normalizes_the_root_once(self):
        # Arrange
        deps, _ = make_deps(spawn=git_stub(SCOPE_TABLE))
        # Act
        out = mod.scope(["--root", "/r/sub/.."], deps)
        # Assert
        assert [out["root"], out["scratch"]] == ["/r", "/scratch"]

    def test_is_deterministic_for_the_same_input(self):
        # Arrange
        def run():
            deps, _ = make_deps(spawn=git_stub(SCOPE_TABLE))
            return mod.scope(["--root", "/r", "--scratch", "/s"], deps)

        first = run()
        # Act
        second = run()
        # Assert
        assert json.dumps(second) == json.dumps(first)

    def test_passes_fixed_prefixes_so_a_mnemonic_prefix_config_cannot_change_the_paths(self):
        # Arrange
        calls, spawn = scope_git()
        deps, _ = make_deps(spawn=spawn)
        # Act
        mod.scope(["--root", "/r"], deps)
        # Assert
        diff = next(a for a in calls if "diff" in a)
        assert ["--src-prefix=a/" in diff, "--dst-prefix=b/" in diff] == [True, True]

    def test_skips_an_untracked_name_that_is_unsafe_as_a_path_and_never_diffs_it(self):
        # Arrange
        calls, spawn = scope_git("a b.txt\0ok.txt\0")
        deps, _ = make_deps(spawn=spawn)
        # Act
        out = mod.scope(["--root", "/r"], deps)
        # Assert
        assert [out["skipped"], no_index_targets(calls)] == [
            [{"path": '"a b.txt"', "reason": "unsafe path"}],
            ["ok.txt"],
        ]

    def test_skips_secret_shaped_untracked_names_and_keeps_look_alikes(self):
        # Arrange
        names = [
            ".ENV",
            ".env",
            ".git-credentials",
            ".netrc",
            ".npmrc",
            ".pgpass",
            ".pypirc",
            "Credentials.json",
            "ID_RSA",
            "a.PEM",
            "a.jks",
            "b.keystore",
            "c.p12",
            "c.pfx",
            "cert.pem",
            "config/.env.local",
            "credentials.json",
            "id_ecdsa",
            "id_ed25519",
            "id_rsa",
            "k.key",
            "prod.tfvars",
            "secrets.yml",
        ]
        kept = [".netrc.md", "environment.md", "id_card.js", "keyboard.js", "secretsauce.md"]
        calls, spawn = scope_git("\0".join([*names, *kept]))
        deps, _ = make_deps(spawn=spawn)
        # Act
        out = mod.scope(["--root", "/r"], deps)
        # Assert
        assert [out["skipped"], no_index_targets(calls)] == [[{"path": p, "reason": "sensitive"} for p in names], kept]

    def test_drops_a_tracked_secret_shaped_change_from_the_patch_and_never_copies_it(self):
        # Arrange
        env_patch = "diff --git a/.env b/.env\n--- a/.env\n+++ b/.env\n@@ -1 +1 @@\n-A=1\n+A=2\n"
        copied = []
        deps, written = make_deps(
            copy_file=lambda src, dest: copied.append(src), spawn=git_stub({**SCOPE_TABLE, "diff": PATCH + env_patch})
        )
        # Act
        out = mod.scope(["--root", "/r", "--scratch", "/s"], deps)
        # Assert
        assert [out["skipped"], [f["path"] for f in out["files"]], "A=2" in written["/s/diff.patch"], copied] == [
            [{"path": ".env", "reason": "sensitive"}],
            ["a.js"],
            False,
            ["/r/a.js"],
        ]

    def test_drops_a_tracked_secret_renamed_to_a_plain_name(self):
        # Arrange
        renamed = (
            "diff --git a/.env b/notes.txt\nsimilarity index 80%\nrename from .env\nrename to notes.txt\n"
            "--- a/.env\n+++ b/notes.txt\n@@ -1 +1 @@\n-A=1\n+A=2\n"
        )
        deps, written = make_deps(spawn=git_stub({**SCOPE_TABLE, "diff": PATCH + renamed}))
        # Act
        out = mod.scope(["--root", "/r", "--scratch", "/s"], deps)
        # Assert
        assert [[f["path"] for f in out["files"]], "A=1" in written["/s/diff.patch"]] == [["a.js"], False]

    def test_drops_a_plain_file_renamed_to_a_secret_name(self):
        # Arrange
        renamed = (
            "diff --git a/notes.txt b/.env\nsimilarity index 80%\nrename from notes.txt\nrename to .env\n"
            "--- a/notes.txt\n+++ b/.env\n@@ -1 +1 @@\n-A=1\n+A=2\n"
        )
        deps, written = make_deps(spawn=git_stub({**SCOPE_TABLE, "diff": PATCH + renamed}))
        # Act
        out = mod.scope(["--root", "/r", "--scratch", "/s"], deps)
        # Assert
        assert [[f["path"] for f in out["files"]], out["skipped"], "A=2" in written["/s/diff.patch"]] == [
            ["a.js"],
            [{"path": ".env", "reason": "sensitive"}],
            False,
        ]

    def test_excludes_a_section_whose_header_is_c_quoted_and_never_keeps_it_in_the_patch(self):
        # Arrange
        header = 'diff --git "a/q\\"x" "b/q\\"x"'
        quoted = f'{header}\n--- "a/q\\"x"\n+++ "b/q\\"x"\n@@ -1 +1 @@\n-A=1\n+A=2\n'
        deps, written = make_deps(spawn=git_stub({**SCOPE_TABLE, "diff": PATCH + quoted}))
        # Act
        out = mod.scope(["--root", "/r", "--scratch", "/s"], deps)
        # Assert
        assert [[f["path"] for f in out["files"]], out["skipped"], "A=2" in written["/s/diff.patch"]] == [
            ["a.js"],
            [{"path": header[len("diff --git ") :], "reason": "unsafe path"}],
            False,
        ]

    def test_keeps_a_section_with_an_unquoted_header(self):
        # Arrange
        deps, _ = make_deps(spawn=git_stub(SCOPE_TABLE))
        # Act
        out = mod.scope(["--root", "/r", "--scratch", "/s"], deps)
        # Assert
        assert out["skipped"] == []

    def test_excludes_an_untracked_embedded_repository_as_a_directory_and_never_diffs_it(self):
        # Arrange
        calls, spawn = scope_git("emb/\0ok.txt\0")
        deps, _ = make_deps(spawn=spawn)
        # Act
        out = mod.scope(["--root", "/r"], deps)
        # Assert
        assert [out["skipped"], no_index_targets(calls)] == [[{"path": "emb/", "reason": "directory"}], ["ok.txt"]]

    def test_skips_an_oversized_file(self):
        # Arrange
        deps, _ = make_deps(lstat=lambda path: mod.FileStat(True, 1_000_001), spawn=git_stub(SCOPE_TABLE))
        # Act
        out = mod.scope(["--root", "/r"], deps)
        # Assert
        assert [out["files"], out["skipped"]] == [[], [{"path": "a.js", "reason": "oversized"}]]

    def test_skips_an_untracked_file_that_is_not_a_regular_file(self):
        # Arrange
        calls, spawn = scope_git("big.txt\0")
        deps, _ = make_deps(lstat=lstat_for("/r/big.txt", mod.FileStat(False, 0)), spawn=spawn)
        # Act
        out = mod.scope(["--root", "/r"], deps)
        # Assert
        assert [out["skipped"], no_index_targets(calls)] == [[{"path": "big.txt", "reason": "not a regular file"}], []]

    def test_skips_an_oversized_untracked_file(self):
        # Arrange
        calls, spawn = scope_git("big.txt\0")
        deps, _ = make_deps(lstat=lstat_for("/r/big.txt", mod.FileStat(True, 1_000_001)), spawn=spawn)
        # Act
        out = mod.scope(["--root", "/r"], deps)
        # Assert
        assert [out["skipped"], no_index_targets(calls)] == [[{"path": "big.txt", "reason": "oversized"}], []]

    def test_diffs_an_untracked_file_that_vanished_before_the_stat(self):
        # Arrange
        calls, spawn = scope_git("big.txt\0")
        deps, _ = make_deps(lstat=lstat_for("/r/big.txt", FileNotFoundError("gone")), spawn=spawn)
        # Act
        out = mod.scope(["--root", "/r"], deps)
        # Assert
        assert [out["skipped"], no_index_targets(calls)] == [[], ["big.txt"]]

    def test_rethrows_an_unexpected_stat_error_on_an_untracked_file(self):
        # Arrange
        _calls, spawn = scope_git("big.txt\0")
        deps, _ = make_deps(lstat=lstat_for("/r/big.txt", PermissionError("denied")), spawn=spawn)
        # Act / Assert
        with pytest.raises(PermissionError, match="denied"):
            mod.scope(["--root", "/r"], deps)

    def test_keeps_a_file_at_the_size_limit(self):
        # Arrange
        deps, _ = make_deps(lstat=lambda path: mod.FileStat(True, 1_000_000), spawn=git_stub(SCOPE_TABLE))
        # Act
        out = mod.scope(["--root", "/r"], deps)
        # Assert
        assert [f["path"] for f in out["files"]] == ["a.js"]

    def test_removes_the_batch_files_a_previous_manifest_lists(self):
        # Arrange
        removed = []
        manifest = json.dumps({"batches": [["a"], ["b"]]})
        deps, _ = make_deps({"/s/manifest.json": manifest}, rm=removed.append, spawn=git_stub(SCOPE_TABLE))
        # Act
        mod.scope(["--root", "/r", "--scratch", "/s"], deps)
        # Assert
        assert [p for p in removed if "batch-" in p] == ["/s/batch-1.txt", "/s/batch-2.txt"]

    def test_throws_on_a_corrupt_previous_manifest(self):
        # Arrange
        deps, _ = make_deps({"/s/manifest.json": "{"}, spawn=git_stub(SCOPE_TABLE))
        # Act / Assert
        with pytest.raises(json.JSONDecodeError):
            mod.scope(["--root", "/r", "--scratch", "/s"], deps)

    def test_rejects_a_scratch_path_equal_to_the_root_before_removing_anything(self):
        # Arrange
        removed = []
        deps, _ = make_deps(rm=removed.append, spawn=git_stub(SCOPE_TABLE))
        # Act
        with pytest.raises(ValueError, match="unsafe --scratch"):
            mod.scope(["--root", "/r", "--scratch", "/r"], deps)
        # Assert
        assert removed == []

    def test_keeps_a_tracked_look_alike_name_in_the_patch(self):
        # Arrange
        key_patch = PATCH.replace("a.js", "keyboard.js")
        deps, _ = make_deps(spawn=git_stub({**SCOPE_TABLE, "diff": key_patch}))
        # Act
        out = mod.scope(["--root", "/r", "--scratch", "/s"], deps)
        # Assert
        assert [[f["path"] for f in out["files"]], out["skipped"]] == [["keyboard.js"], []]

    def test_normalizes_a_dotted_scratch_path(self):
        # Arrange
        deps, _ = make_deps(spawn=git_stub(SCOPE_TABLE))
        # Act
        out = mod.scope(["--root", "/r", "--scratch", "/s/sub/.."], deps)
        # Assert
        assert out["scratch"] == "/s"

    def test_removes_delta_files_a_previous_run_left_and_tolerates_a_manifest_without_batches(self):
        # Arrange
        removed = []
        deps, _ = make_deps(
            {"/s/manifest.json": "{}"},
            read_dir=lambda path: ["delta-1.json", "delta-2-batch-1.txt", "keep.txt"],
            rm=removed.append,
            spawn=git_stub(SCOPE_TABLE),
        )
        # Act
        mod.scope(["--root", "/r", "--scratch", "/s"], deps)
        # Assert
        assert [p for p in removed if "delta-" in p] == ["/s/delta-1.json", "/s/delta-2-batch-1.txt"]

    def test_skips_a_file_whose_real_path_leaves_the_root(self):
        # Arrange
        deps, _ = make_deps(realpath=escapes_root, spawn=git_stub(SCOPE_TABLE))
        # Act
        out = mod.scope(["--root", "/r"], deps)
        # Assert
        assert out["skipped"] == [{"path": "a.js", "reason": "outside root"}]

    def test_skips_a_file_whose_parent_is_no_longer_a_directory_as_deleted(self):
        # Arrange
        lstat = lstat_for("/r/a.js", NotADirectoryError("parent is a file"))
        deps, _ = make_deps(lstat=lstat, spawn=git_stub(SCOPE_TABLE))
        # Act
        out = mod.scope(["--root", "/r"], deps)
        # Assert
        assert [out["files"], out["skipped"]] == [[], [{"path": "a.js", "reason": "deleted"}]]

    def test_rethrows_an_unexpected_stat_error_on_a_tracked_file(self):
        # Arrange
        deps, _ = make_deps(lstat=lstat_for("/r/a.js", PermissionError("denied")), spawn=git_stub(SCOPE_TABLE))
        # Act / Assert
        with pytest.raises(PermissionError, match="denied"):
            mod.scope(["--root", "/r"], deps)

    def test_requires_root(self):
        # Arrange
        deps, _ = make_deps(spawn=git_stub(SCOPE_TABLE))
        # Act / Assert
        with pytest.raises(ValueError, match="usage: scope"):
            mod.scope([], deps)

    def test_throws_when_git_exits_with_an_unexpected_status(self):
        # Arrange
        deps, _ = make_deps(spawn=lambda args, cwd: mod.GitResult(2, "", "boom"))
        # Act / Assert
        with pytest.raises(RuntimeError, match="exited 2"):
            mod.scope(["--root", "/r"], deps)


SNAPSHOT_ARGS = ["--root", "/r", "--scratch", "/s", "--paths", "/p.txt"]


class TestScopeDeletionsAndRenames:
    def test_reviews_a_deleted_file_with_no_head_copy(self):
        # Arrange
        copied = []
        deps, _ = make_deps(
            copy_file=lambda src, dest: copied.append(src), spawn=git_stub({**SCOPE_TABLE, "diff": DELETION})
        )
        # Act
        out = mod.scope(["--root", "/r", "--scratch", "/s"], deps)
        # Assert
        assert [out["files"], out["batches"], out["skipped"], copied] == [
            [{"path": "d.js", "hunks": [{"id": "d.js:0", "newStart": 0, "newLines": 0}], "deleted": True}],
            [["d.js"]],
            [],
            [],
        ]

    def test_records_a_deleted_path_that_is_still_on_disk(self):
        # Arrange
        deps, written = make_deps(spawn=git_stub({**SCOPE_TABLE, "diff": DELETION}))
        # Act
        mod.scope(["--root", "/r", "--scratch", "/s"], deps)
        # Assert
        assert json.loads(written["/s/manifest.json"])["presentDeletions"] == ["d.js"]

    @pytest.mark.parametrize("error", [FileNotFoundError("gone"), NotADirectoryError("parent is a file")])
    def test_does_not_record_a_deleted_path_that_is_gone_from_disk(self, error):
        # Arrange
        deps, _ = make_deps(lstat=lstat_for("/r/d.js", error), spawn=git_stub({**SCOPE_TABLE, "diff": DELETION}))
        # Act
        out = mod.scope(["--root", "/r", "--scratch", "/s"], deps)
        # Assert
        assert out["presentDeletions"] == []

    def test_records_the_old_path_of_a_rename(self):
        # Arrange
        renamed = "diff --git a/o.js b/n.js\nsimilarity index 100%\nrename from o.js\nrename to n.js\n"
        deps, _ = make_deps(spawn=git_stub({**SCOPE_TABLE, "diff": renamed}))
        # Act
        out = mod.scope(["--root", "/r", "--scratch", "/s"], deps)
        # Assert
        assert out["files"] == [{"path": "n.js", "hunks": [], "oldPath": "o.js"}]

    def test_lists_a_path_removed_from_git_but_still_present_once_as_not_deleted(self):
        # Arrange
        added = "diff --git a/d.js b/d.js\nnew file mode 100644\n--- /dev/null\n+++ b/d.js\n@@ -0,0 +1 @@\n+x\n"
        deps, _ = make_deps(spawn=git_stub({**SCOPE_TABLE, "diff": DELETION + added}))
        # Act
        out = mod.scope(["--root", "/r", "--scratch", "/s"], deps)
        # Assert
        assert [[f["path"], f.get("deleted")] for f in out["files"]] == [["d.js", None]]


class TestSnapshot:
    def test_lists_the_copied_paths_and_skips_unsafe_ones(self):
        # Arrange
        deps, _ = make_deps({"/p.txt": "a.js\n../x\n"})
        # Act
        out = mod.snapshot(SNAPSHOT_ARGS, deps)
        # Assert
        assert [out["snapshot"], out["skipped"][0]["reason"]] == [["a.js"], "unsafe path"]

    def test_lists_several_paths_in_byte_order(self):
        # Arrange
        deps, _ = make_deps({"/p.txt": "b/c.js\na.js\n"})
        # Act
        out = mod.snapshot(SNAPSHOT_ARGS, deps)
        # Assert
        assert [out["snapshot"], out["skipped"]] == [["a.js", "b/c.js"], []]

    def test_skips_a_path_that_is_not_a_regular_file(self):
        # Arrange
        deps, _ = make_deps({"/p.txt": "a.js\n"}, lstat=lambda path: mod.FileStat(False, 0))
        # Act
        out = mod.snapshot(SNAPSHOT_ARGS, deps)
        # Assert
        assert out["skipped"] == [{"path": "a.js", "reason": "not a regular file"}]

    def test_records_a_missing_path_as_deleted(self):
        # Arrange
        deps, _ = make_deps({"/p.txt": "a.js\n"}, lstat=missing)
        # Act
        out = mod.snapshot(SNAPSHOT_ARGS, deps)
        # Assert
        assert [out["snapshot"], out["skipped"]] == [[], [{"path": "a.js", "reason": "deleted"}]]

    def test_writes_snap_json_with_the_copied_and_the_absent_paths(self):
        # Arrange
        deps, written = make_deps({"/p.txt": "a.js\nb.js\n"}, lstat=lstat_for("/r/b.js", FileNotFoundError("gone")))
        # Act
        mod.snapshot(SNAPSHOT_ARGS, deps)
        # Assert
        assert json.loads(written["/s/snap.json"]) == {"snapshot": ["a.js"], "absent": ["b.js"]}

    def test_leaves_unsafe_and_secret_shaped_paths_out_of_the_absent_list(self):
        # Arrange
        deps, written = make_deps({"/p.txt": "../x\n.env\na.js\n"})
        # Act
        mod.snapshot(SNAPSHOT_ARGS, deps)
        # Assert
        assert json.loads(written["/s/snap.json"]) == {"snapshot": ["a.js"], "absent": []}

    def test_rejects_a_scratch_path_equal_to_the_root(self):
        # Arrange
        deps, _ = make_deps({"/p.txt": "a.js\n"})
        # Act / Assert
        with pytest.raises(ValueError, match="unsafe --scratch"):
            mod.snapshot(["--root", "/r", "--scratch", "/r", "--paths", "/p.txt"], deps)

    def test_skips_a_path_whose_real_path_leaves_the_root(self):
        # Arrange
        deps, _ = make_deps({"/p.txt": "a.js\n"}, realpath=escapes_root)
        # Act
        out = mod.snapshot(SNAPSHOT_ARGS, deps)
        # Assert
        assert out["skipped"] == [{"path": "a.js", "reason": "outside root"}]

    def test_skips_a_secret_shaped_path_and_never_copies_it(self):
        # Arrange
        copied = []
        deps, _ = make_deps({"/p.txt": ".env\na.js\n"}, copy_file=lambda src, dest: copied.append(src))
        # Act
        out = mod.snapshot(SNAPSHOT_ARGS, deps)
        # Assert
        assert [out["snapshot"], out["skipped"], copied] == [
            ["a.js"],
            [{"path": ".env", "reason": "sensitive"}],
            ["/r/a.js"],
        ]

    def test_normalizes_a_dotted_scratch_path(self):
        # Arrange
        dests = []
        deps, _ = make_deps({"/p.txt": "a.js\n"}, copy_file=lambda src, dest: dests.append(dest))
        # Act
        mod.snapshot(["--root", "/r", "--scratch", "/s/sub/..", "--paths", "/p.txt"], deps)
        # Assert
        assert dests == ["/s/snap/a.js"]

    def test_requires_every_option(self):
        # Arrange
        deps, _ = make_deps()
        # Act / Assert
        with pytest.raises(ValueError, match="usage: snapshot"):
            mod.snapshot(["--root", "/r"], deps)


DELTA_ARGS = ["--root", "/r", "--scratch", "/s", "--paths", "/p.txt", "--round", "2"]


def no_snapshot(path):
    if path.startswith("/s/snap"):
        raise FileNotFoundError(path)
    return FILE


class TestDelta:
    def test_writes_the_delta_hunks_for_the_round(self):
        # Arrange
        deps, _ = make_deps({"/p.txt": "a.js\n"}, spawn=git_stub({"diff": PATCH}))
        # Act
        out = mod.delta(DELTA_ARGS, deps)
        # Assert
        assert [out["round"], len(out["files"][0]["hunks"]), out["batches"]] == [2, 2, [["a.js"]]]

    def test_reports_an_empty_diff_as_no_files(self):
        # Arrange
        deps, _ = make_deps({"/p.txt": "a.js\n"}, spawn=git_stub({"diff": ""}))
        # Act
        out = mod.delta(DELTA_ARGS, deps)
        # Assert
        assert [out["files"], out["batches"], out["skipped"]] == [[], [], []]

    def test_diffs_against_dev_null_when_the_snapshot_recorded_the_path_as_absent(self):
        # Arrange
        calls, spawn = spy(lambda args, cwd: git_stub({"diff": PATCH})(args))
        snap = json.dumps({"snapshot": [], "absent": ["a.js"]})
        deps, _ = make_deps({"/p.txt": "a.js\n", "/s/snap.json": snap}, lstat=no_snapshot, spawn=spawn)
        # Act
        mod.delta(DELTA_ARGS, deps)
        # Assert
        diff = next(a for a in calls if "--no-index" in a)
        assert diff[diff.index("--no-index") + 1 :] == ["/dev/null", "a.js"]

    def test_excludes_a_path_with_no_snapshot_copy_that_was_not_recorded_as_absent(self):
        # Arrange
        calls, spawn = spy(lambda args, cwd: git_stub({"diff": PATCH})(args))
        snap = json.dumps({"snapshot": [], "absent": ["other.js"]})
        deps, _ = make_deps({"/p.txt": "a.js\n", "/s/snap.json": snap}, lstat=no_snapshot, spawn=spawn)
        # Act
        out = mod.delta(DELTA_ARGS, deps)
        # Assert
        assert [out["skipped"], len(calls)] == [[{"path": "a.js", "reason": "not snapshotted"}], 0]

    def test_excludes_a_path_that_exists_but_is_not_a_regular_file(self):
        # Arrange
        calls, spawn = spy(lambda args, cwd: git_stub({"diff": PATCH})(args))
        deps, _ = make_deps({"/p.txt": "a.js\n"}, lstat=lstat_for("/r/a.js", mod.FileStat(False, 0)), spawn=spawn)
        # Act
        out = mod.delta(DELTA_ARGS, deps)
        # Assert
        assert [out["skipped"], no_index_targets(calls)] == [[{"path": "a.js", "reason": "not a regular file"}], []]

    def test_excludes_a_path_with_no_snapshot_copy_when_snap_json_is_missing(self):
        # Arrange
        deps, _ = make_deps({"/p.txt": "a.js\n"}, lstat=no_snapshot, spawn=git_stub({"diff": PATCH}))
        # Act
        out = mod.delta(DELTA_ARGS, deps)
        # Assert
        assert out["skipped"] == [{"path": "a.js", "reason": "not snapshotted"}]

    def test_rejects_a_scratch_path_that_contains_the_root(self):
        # Arrange
        deps, _ = make_deps({"/p.txt": "a.js\n"}, spawn=git_stub({"diff": PATCH}))
        # Act / Assert
        with pytest.raises(ValueError, match="unsafe --scratch"):
            mod.delta(["--root", "/s/r", "--scratch", "/s", "--paths", "/p.txt", "--round", "2"], deps)

    def test_records_a_file_removed_from_the_working_tree_as_deleted(self):
        # Arrange
        calls, spawn = spy(lambda args, cwd: git_stub({"diff": PATCH})(args))
        deps, _ = make_deps({"/p.txt": "a.js\n"}, lstat=lstat_for("/r/a.js", FileNotFoundError("gone")), spawn=spawn)
        # Act
        out = mod.delta(DELTA_ARGS, deps)
        # Assert
        diff = next(a for a in calls if "--no-index" in a)
        assert [diff[-2:], out["files"], out["skipped"]] == [
            ["/s/snap/a.js", "/dev/null"],
            [],
            [{"path": "a.js", "reason": "deleted"}],
        ]

    def test_records_a_path_missing_on_both_sides_as_absent_without_running_git(self):
        # Arrange
        calls, spawn = spy(lambda args, cwd: git_stub({"diff": PATCH})(args))
        deps, _ = make_deps({"/p.txt": "a.js\n"}, lstat=missing, spawn=spawn)
        # Act
        out = mod.delta(DELTA_ARGS, deps)
        # Assert
        assert [out["skipped"], len(calls)] == [[{"path": "a.js", "reason": "absent"}], 0]

    def test_lists_an_unsafe_planned_path_as_skipped_and_diffs_the_rest(self):
        # Arrange
        deps, _ = make_deps({"/p.txt": "../x\na.js\n"}, spawn=git_stub({"diff": PATCH}))
        # Act
        out = mod.delta(DELTA_ARGS, deps)
        # Assert
        assert [out["skipped"], [f["path"] for f in out["files"]]] == [
            [{"path": "../x", "reason": "unsafe path"}],
            ["a.js"],
        ]

    def test_skips_a_secret_shaped_planned_path_without_running_git_for_it(self):
        # Arrange
        calls, spawn = spy(lambda args, cwd: git_stub({"diff": PATCH})(args))
        deps, _ = make_deps({"/p.txt": ".env\na.js\n"}, spawn=spawn)
        # Act
        out = mod.delta(DELTA_ARGS, deps)
        # Assert
        assert [out["skipped"], no_index_targets(calls)] == [[{"path": ".env", "reason": "sensitive"}], ["a.js"]]

    def test_skips_a_planned_path_whose_real_path_leaves_the_root_without_running_git(self):
        # Arrange
        calls, spawn = spy(lambda args, cwd: git_stub({"diff": PATCH})(args))
        deps, _ = make_deps({"/p.txt": "a.js\n"}, realpath=escapes_root, spawn=spawn)
        # Act
        out = mod.delta(DELTA_ARGS, deps)
        # Assert
        assert [out["skipped"], len(calls)] == [[{"path": "a.js", "reason": "outside root"}], 0]

    def test_normalizes_a_dotted_scratch_path(self):
        # Arrange
        deps, written = make_deps({"/p.txt": "a.js\n"}, spawn=git_stub({"diff": PATCH}))
        # Act
        mod.delta(["--root", "/r", "--scratch", "/s/sub/..", "--paths", "/p.txt", "--round", "2"], deps)
        # Assert
        assert sorted(written) == ["/s/delta-2-batch-1.txt", "/s/delta-2.json", "/s/delta-2.patch"]

    def test_removes_the_batch_files_an_earlier_run_of_the_round_wrote(self):
        # Arrange
        removed = []
        deps, _ = make_deps(
            {"/p.txt": "a.js\n"},
            read_dir=lambda path: ["delta-2-batch-1.txt", "delta-2-batch-2.txt", "delta-3-batch-1.txt"],
            rm=removed.append,
            spawn=git_stub({"diff": PATCH}),
        )
        # Act
        mod.delta(DELTA_ARGS, deps)
        # Assert
        assert removed == ["/s/delta-2-batch-1.txt", "/s/delta-2-batch-2.txt"]

    def test_rejects_a_non_numeric_round(self):
        # Arrange
        deps, _ = make_deps({"/p.txt": "a.js\n"}, spawn=git_stub({}))
        # Act / Assert
        with pytest.raises(ValueError, match="usage: delta"):
            mod.delta(["--root", "/r", "--scratch", "/s", "--paths", "/p.txt", "--round", "x"], deps)

    def test_requires_paths(self):
        # Arrange
        deps, _ = make_deps(spawn=git_stub({}))
        # Act / Assert
        with pytest.raises(ValueError, match="usage: delta"):
            mod.delta(["--root", "/r", "--scratch", "/s", "--round", "2"], deps)


VERIFY_MANIFEST = json.dumps({"head": "abc", "files": [{"path": "a.js"}]})
VERIFY_ARGS = ["--root", "/r", "--scratch", "/s", "--paths", "/p.txt"]
VERIFY_GIT = git_stub({"rev-parse": "abc\n"})


class TestVerify:
    def test_passes_when_head_and_the_file_are_unchanged(self):
        # Arrange
        files = {"/s/manifest.json": VERIFY_MANIFEST, "/p.txt": "a.js\n", "/r/a.js": "same", "/s/head/a.js": "same"}
        deps, _ = make_deps(files, spawn=VERIFY_GIT)
        # Act
        out = mod.verify(VERIFY_ARGS, deps)
        # Assert
        assert out["ok"] is True

    def test_passes_for_an_empty_path_list(self):
        # Arrange
        deps, _ = make_deps({"/s/manifest.json": VERIFY_MANIFEST, "/p.txt": ""}, spawn=VERIFY_GIT)
        # Act
        out = mod.verify(VERIFY_ARGS, deps)
        # Assert
        assert [out["ok"], out["drifted"]] == [True, []]

    def test_ignores_a_path_that_was_not_in_the_reviewed_diff(self):
        # Arrange
        deps, _ = make_deps({"/s/manifest.json": VERIFY_MANIFEST, "/p.txt": "new.js\n"}, spawn=VERIFY_GIT)
        # Act
        out = mod.verify(VERIFY_ARGS, deps)
        # Assert
        assert [out["ok"], out["drifted"]] == [True, []]

    def test_flags_a_reviewed_path_whose_head_copy_is_missing_instead_of_crashing(self):
        # Arrange
        files = {"/s/manifest.json": VERIFY_MANIFEST, "/p.txt": "a.js\n", "/r/a.js": "same"}
        deps, _ = make_deps(files, spawn=VERIFY_GIT)
        # Act
        out = mod.verify(VERIFY_ARGS, deps)
        # Assert
        assert out["drifted"] == [{"path": "a.js", "reason": "review copy missing"}]

    def test_flags_a_path_outside_the_round_1_manifest_whose_head_copy_changed(self):
        # Arrange
        files = {"/s/manifest.json": VERIFY_MANIFEST, "/p.txt": "new.js\n", "/r/new.js": "new", "/s/head/new.js": "old"}
        deps, _ = make_deps(files, spawn=VERIFY_GIT)
        # Act
        out = mod.verify(VERIFY_ARGS, deps)
        # Assert
        assert out["drifted"] == [{"path": "new.js", "reason": "changed since review"}]

    def test_passes_a_path_outside_the_round_1_manifest_whose_head_copy_matches(self):
        # Arrange
        files = {
            "/s/manifest.json": VERIFY_MANIFEST,
            "/p.txt": "new.js\n",
            "/r/new.js": "same",
            "/s/head/new.js": "same",
        }
        deps, _ = make_deps(files, spawn=VERIFY_GIT)
        # Act
        out = mod.verify(VERIFY_ARGS, deps)
        # Assert
        assert [out["ok"], out["drifted"]] == [True, []]

    def test_rejects_a_scratch_path_equal_to_the_filesystem_root(self):
        # Arrange
        deps, _ = make_deps({"/manifest.json": VERIFY_MANIFEST, "/p.txt": ""}, spawn=VERIFY_GIT)
        # Act / Assert
        with pytest.raises(ValueError, match="unsafe --scratch"):
            mod.verify(["--root", "/r", "--scratch", "/", "--paths", "/p.txt"], deps)

    def test_flags_a_file_that_changed_since_review(self):
        # Arrange
        files = {"/s/manifest.json": VERIFY_MANIFEST, "/p.txt": "a.js\n", "/r/a.js": "new", "/s/head/a.js": "old"}
        deps, _ = make_deps(files, spawn=VERIFY_GIT)
        # Act
        out = mod.verify(VERIFY_ARGS, deps)
        # Assert
        assert out["drifted"] == [{"path": "a.js", "reason": "changed since review"}]

    def test_flags_a_reviewed_file_that_was_deleted(self):
        # Arrange
        deps, _ = make_deps({"/s/manifest.json": VERIFY_MANIFEST, "/p.txt": "a.js\n"}, spawn=VERIFY_GIT)
        # Act
        out = mod.verify(VERIFY_ARGS, deps)
        # Assert
        assert [out["ok"], out["drifted"]] == [False, [{"path": "a.js", "reason": "deleted"}]]

    def test_flags_an_unsafe_path(self):
        # Arrange
        deps, _ = make_deps({"/s/manifest.json": VERIFY_MANIFEST, "/p.txt": "../x\n"}, spawn=VERIFY_GIT)
        # Act
        out = mod.verify(VERIFY_ARGS, deps)
        # Assert
        assert out["drifted"] == [{"path": "../x", "reason": "unsafe path"}]

    def test_flags_a_file_whose_real_path_leaves_the_root(self):
        # Arrange
        files = {"/s/manifest.json": VERIFY_MANIFEST, "/p.txt": "a.js\n", "/r/a.js": "same", "/s/head/a.js": "same"}
        deps, _ = make_deps(files, realpath=escapes_root, spawn=VERIFY_GIT)
        # Act
        out = mod.verify(VERIFY_ARGS, deps)
        # Assert
        assert out["drifted"] == [{"path": "a.js", "reason": "outside root"}]

    def test_normalizes_a_dotted_scratch_path(self):
        # Arrange
        deps, _ = make_deps({"/s/manifest.json": VERIFY_MANIFEST, "/p.txt": ""}, spawn=VERIFY_GIT)
        # Act
        out = mod.verify(["--root", "/r", "--scratch", "/s/sub/..", "--paths", "/p.txt"], deps)
        # Assert
        assert out["ok"] is True

    def test_flags_a_moved_head(self):
        # Arrange
        deps, _ = make_deps({"/s/manifest.json": VERIFY_MANIFEST, "/p.txt": ""}, spawn=git_stub({"rev-parse": "zzz\n"}))
        # Act
        out = mod.verify(VERIFY_ARGS, deps)
        # Assert
        assert [out["ok"], out["headMoved"]] == [False, True]

    @pytest.mark.parametrize("error", [FileNotFoundError("gone"), NotADirectoryError("parent is a file")])
    def test_passes_a_reviewed_deletion_that_is_still_deleted(self, error):
        # Arrange
        manifest = json.dumps({"head": "abc", "files": [{"path": "d.js", "deleted": True}]})
        files = {"/s/manifest.json": manifest, "/p.txt": "d.js\n"}
        deps, _ = make_deps(files, lstat=lstat_for("/r/d.js", error), spawn=VERIFY_GIT)
        # Act
        out = mod.verify(VERIFY_ARGS, deps)
        # Assert
        assert [out["ok"], out["drifted"]] == [True, []]

    def test_flags_a_reviewed_deletion_that_was_recreated(self):
        # Arrange
        manifest = json.dumps({"head": "abc", "files": [{"path": "d.js", "deleted": True}]})
        deps, _ = make_deps({"/s/manifest.json": manifest, "/p.txt": "d.js\n"}, spawn=VERIFY_GIT)
        # Act
        out = mod.verify(VERIFY_ARGS, deps)
        # Assert
        assert out["drifted"] == [{"path": "d.js", "reason": "recreated since review"}]

    def test_passes_a_reviewed_deletion_that_was_already_on_disk_at_scope(self):
        # Arrange
        manifest = json.dumps(
            {"head": "abc", "files": [{"path": "d.js", "deleted": True}], "presentDeletions": ["d.js"]}
        )
        deps, _ = make_deps({"/s/manifest.json": manifest, "/p.txt": "d.js\n"}, spawn=VERIFY_GIT)
        # Act
        out = mod.verify(VERIFY_ARGS, deps)
        # Assert
        assert [out["ok"], out["drifted"]] == [True, []]

    @pytest.mark.parametrize("present", [[], ["other.js"]])
    def test_flags_a_deletion_that_appeared_after_scope(self, present):
        # Arrange
        manifest = json.dumps(
            {"head": "abc", "files": [{"path": "d.js", "deleted": True}], "presentDeletions": present}
        )
        deps, _ = make_deps({"/s/manifest.json": manifest, "/p.txt": "d.js\n"}, spawn=VERIFY_GIT)
        # Act
        out = mod.verify(VERIFY_ARGS, deps)
        # Assert
        assert out["drifted"] == [{"path": "d.js", "reason": "recreated since review"}]

    @pytest.mark.parametrize("error", [IsADirectoryError("is a directory"), NotADirectoryError("parent is a file")])
    def test_treats_an_unreadable_head_copy_of_a_reviewed_path_as_missing(self, error):
        # Arrange
        files = {"/s/manifest.json": VERIFY_MANIFEST, "/p.txt": "a.js\n", "/r/a.js": "same"}

        def read_bytes(path):
            if path == "/s/head/a.js":
                raise error
            return files[path].encode()

        deps, _ = make_deps(files, read_bytes=read_bytes, spawn=VERIFY_GIT)
        # Act
        out = mod.verify(VERIFY_ARGS, deps)
        # Assert
        assert out["drifted"] == [{"path": "a.js", "reason": "review copy missing"}]

    @pytest.mark.parametrize("error", [IsADirectoryError("is a directory"), NotADirectoryError("parent is a file")])
    def test_ignores_an_unreviewed_path_whose_head_copy_is_unreadable(self, error):
        # Arrange
        def read_bytes(_path):
            raise error

        files = {"/s/manifest.json": VERIFY_MANIFEST, "/p.txt": "new.js\n"}
        deps, _ = make_deps(files, read_bytes=read_bytes, spawn=VERIFY_GIT)
        # Act
        out = mod.verify(VERIFY_ARGS, deps)
        # Assert
        assert [out["ok"], out["drifted"]] == [True, []]

    def test_rethrows_an_unexpected_read_error_on_a_head_copy(self):
        # Arrange
        def read_bytes(_path):
            raise PermissionError("denied")

        files = {"/s/manifest.json": VERIFY_MANIFEST, "/p.txt": "a.js\n"}
        deps, _ = make_deps(files, read_bytes=read_bytes, spawn=VERIFY_GIT)
        # Act / Assert
        with pytest.raises(PermissionError, match="denied"):
            mod.verify(VERIFY_ARGS, deps)

    def test_requires_every_option(self):
        # Arrange
        deps, _ = make_deps()
        # Act / Assert
        with pytest.raises(ValueError, match="usage: verify"):
            mod.verify(["--root", "/r"], deps)


class TestMain:
    def test_prints_the_command_result_as_json_and_exits_0(self):
        # Arrange
        logs = []
        files = {"/s/manifest.json": json.dumps({"head": "abc", "files": []}), "/p.txt": ""}
        deps, _ = make_deps(files, spawn=git_stub({"rev-parse": "abc\n"}), log=logs.append)
        # Act
        code = mod.main(["verify", "--root", "/r", "--scratch", "/s", "--paths", "/p.txt"], deps)
        # Assert
        assert [code, json.loads(logs[0])["ok"]] == [0, True]

    def test_runs_scope_and_prints_its_manifest(self):
        # Arrange
        logs = []
        deps, _ = make_deps(spawn=git_stub(SCOPE_TABLE), log=logs.append)
        # Act
        code = mod.main(["scope", "--root", "/r"], deps)
        # Assert
        assert [code, json.loads(logs[0])["files"][0]["path"]] == [0, "a.js"]

    @pytest.mark.parametrize("argv", [["nope"], []])
    def test_prints_usage_and_exits_2_for_an_unknown_or_missing_command(self, argv):
        # Arrange
        errors = []
        deps, _ = make_deps(error=errors.append)
        # Act
        code = mod.main(argv, deps)
        # Assert
        assert [code, len(errors)] == [2, 1]

    def test_lets_a_command_error_propagate(self):
        # Arrange
        deps, _ = make_deps(spawn=git_stub(SCOPE_TABLE))
        # Act / Assert
        with pytest.raises(ValueError, match="usage: scope"):
            mod.main(["scope"], deps)
