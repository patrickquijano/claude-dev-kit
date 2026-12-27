import json

import pytest
from support import load_script

mod = load_script("skills/commit-changes/scripts/classify_changes.py")


def entry(path, xy=" M"):
    return mod.Entry(xy[0], xy[1], path)


def stat(path, added=1, deleted=0):
    return mod.Stat(added, deleted, False, path)


class TestParseStatus:
    def test_reads_modified_and_untracked_records(self):
        # Arrange
        text = " M a.js\0?? b/c.js\0"
        # Act
        result = mod.parse_status(text)
        # Assert
        assert result == [entry("a.js"), entry("b/c.js", "??")]

    def test_skips_the_origin_path_that_follows_a_rename(self):
        # Arrange
        text = "R  new.js\0old.js\0 M x.js\0"
        # Act
        result = mod.parse_status(text)
        # Assert
        assert [e.path for e in result] == ["new.js", "x.js"]

    def test_returns_nothing_for_empty_output(self):
        # Arrange
        text = ""
        # Act
        result = mod.parse_status(text)
        # Assert
        assert result == []

    def test_does_not_skip_the_next_record_after_a_plain_add(self):
        # Arrange
        text = "A  a.js\0 M b.js\0"
        # Act
        result = mod.parse_status(text)
        # Assert
        assert len(result) == 2


class TestParseNumstat:
    def test_reads_counts_and_paths(self):
        # Arrange
        text = "3\t1\ta.js\n0\t5\tdir/b.js\n"
        # Act
        result = mod.parse_numstat(text)
        # Assert
        assert result == [stat("a.js", 3, 1), stat("dir/b.js", 0, 5)]

    def test_marks_a_binary_file(self):
        # Arrange
        text = "-\t-\timg.png\n"
        # Act
        result = mod.parse_numstat(text)
        # Assert
        assert result == [mod.Stat(0, 0, True, "img.png")]

    def test_returns_nothing_for_empty_output(self):
        # Arrange
        text = "\n"
        # Act
        result = mod.parse_numstat(text)
        # Assert
        assert result == []

    def test_does_not_mark_a_file_with_one_dash_as_binary(self):
        # Arrange
        text = "-\t2\tweird.js\n"
        # Act
        [result] = mod.parse_numstat(text)
        # Assert
        assert result.binary is False


class TestIsSecret:
    def test_flags_secret_file_names(self):
        # Arrange
        names = [".env", "cfg/.env.local", "keys/server.pem", "id_ed25519"]
        # Act
        result = [mod.is_secret(n) for n in names]
        # Assert
        assert result == [True, True, True, True]

    def test_does_not_flag_env_example_by_name(self):
        # Arrange
        names = [".env.example", "cfg/.env.example"]
        # Act
        result = [mod.is_secret(n) for n in names]
        # Assert
        assert result == [False, False]

    def test_flags_env_example_variants_by_name(self):
        # Arrange
        name = ".env.example.bak"
        # Act
        result = mod.is_secret(name)
        # Assert
        assert result is True

    def test_flags_env_example_with_secret_content(self):
        # Arrange
        text = "KEY=AKIAABCDEFG"
        # Act
        result = mod.is_secret(".env.example", text)
        # Assert
        assert result is True

    @pytest.mark.parametrize("text", ['x = "AKIAABCDEFG"', "-----BEGIN PRIVATE KEY-----", "token ghp_abc"])
    def test_flags_secret_content(self, text):
        # Arrange / Act
        result = mod.is_secret("a.js", text)
        # Assert
        assert result is True

    def test_passes_a_normal_file(self):
        # Arrange
        name = "src/index.js"
        # Act
        result = mod.is_secret(name, "const a = 1;")
        # Assert
        assert result is False

    def test_does_not_flag_a_name_that_only_contains_env(self):
        # Arrange
        name = "src/environment.js"
        # Act
        result = mod.is_secret(name)
        # Assert
        assert result is False


class TestAddedLines:
    DIFF = "diff --git a/x b/x\n--- a/x\n+++ b/x\n@@ -1,2 +1,2 @@\n context\n-removed\n+added\n"

    def test_keeps_only_the_lines_a_diff_adds(self):
        # Arrange
        diff = self.DIFF
        # Act
        out = mod.added_lines(diff)
        # Assert
        assert out == "added"

    def test_keeps_an_added_line_that_starts_with_two_plus_signs(self):
        # Arrange
        diff = "diff --git a/x b/x\n+++ b/x\n@@ -0,0 +1 @@\n+++ghp_abc\n"
        # Act
        out = mod.added_lines(diff)
        # Assert
        assert out == "++ghp_abc"

    def test_drops_the_new_file_header(self):
        # Arrange
        diff = "diff --git a/AIza b/AIza\n--- /dev/null\n+++ b/AIza\n@@ -0,0 +0,0 @@\n"
        # Act
        out = mod.added_lines(diff)
        # Assert
        assert out == ""

    def test_drops_removed_context_and_hunk_header_lines(self):
        # Arrange
        diff = "diff --git a/x b/x\n@@ -1 +0,0 @@ AKIA\n-ghp_abc\n xoxb-1\n"
        # Act
        out = mod.added_lines(diff)
        # Assert
        assert out == ""


class TestClassify:
    def test_small_for_few_light_files_in_one_directory(self):
        # Arrange
        entries = [entry("src/a.js"), entry("src/b.js")]
        stats = [stat("src/a.js"), stat("src/b.js")]
        # Act
        result = mod.classify(entries, stats)
        # Assert
        assert (result["path"], result["reasons"]) == ("small", [])

    def test_small_for_root_files_only(self):
        # Arrange
        entries = [entry("a.md"), entry("b.md")]
        # Act
        result = mod.classify(entries, [stat("a.md")])
        # Assert
        assert result["path"] == "small"

    def test_analyzed_for_more_than_5_files_or_150_lines(self):
        # Arrange
        many = [entry(f"s/{i}.js") for i in range(6)]
        big_stats = [stat("s/a.js", 100, 51)]
        # Act
        results = [mod.classify(many, []), mod.classify([entry("s/a.js")], big_stats)]
        # Assert
        assert [r["reasons"] for r in results] == [["more-than-5-files"], ["more-than-150-lines"]]

    def test_stays_small_at_exactly_5_files_and_150_lines(self):
        # Arrange
        entries = [entry(f"s/{i}.js") for i in range(5)]
        # Act
        result = mod.classify(entries, [stat("s/0.js", 100, 50)])
        # Assert
        assert result["path"] == "small"

    def test_analyzed_for_binary_delete_lockfile_two_directories_hints_and_secrets(self):
        # Arrange
        binary = ([entry("a.png")], [mod.Stat(0, 0, True, "a.png")])
        deleted = ([entry("a.js", " D")], [])
        lock = ([entry("package-lock.json")], [])
        dirs = ([entry("a/x.js"), entry("b/y.js")], [])
        # Act
        reasons = [
            *(mod.classify(*case)["reasons"][0] for case in (binary, deleted, lock, dirs)),
            mod.classify([], [], hints=True)["reasons"][0],
            mod.classify([], [], secrets=[".env"])["reasons"][0],
        ]
        # Assert
        assert reasons == [
            "binary",
            "delete-or-rename",
            "lockfile-ci-migration-or-infra-path",
            "several-top-level-dirs",
            "grouping-hints",
            "secret-pattern",
        ]


def run(argv, git, read_file=lambda _p: "ok"):
    out = []
    calls = []

    def recording_git(args):
        calls.append(list(args))
        return git(args)

    code = mod.main(argv, mod.Deps(recording_git, read_file, out.append))
    return code, calls, json.loads(out[0])


def clean(args):
    if args[0] == "status":
        return " M src/a.js\0"
    return "2\t1\tsrc/a.js\n" if args[1:3] == ["HEAD", "--numstat"] else ""


class TestMain:
    def test_prints_small_for_a_light_tracked_change(self):
        # Arrange
        argv = []
        # Act
        code, _calls, out = run(argv, clean)
        # Assert
        assert (code, out["path"], out["files"], out["lines"]) == (0, "small", 1, 3)

    def test_scopes_git_to_paths(self):
        # Arrange
        argv = ["--paths", "src/a.js"]
        # Act
        _code, calls, _out = run(argv, clean)
        # Assert
        assert calls[0][-2:] == ["--", "src/a.js"]

    def test_goes_analyzed_when_a_git_read_fails(self):
        # Arrange
        def failing(_args):
            raise RuntimeError("git status failed")

        # Act
        code, _calls, out = run([], failing)
        # Assert
        assert (code, out["path"], out["reasons"]) == (0, "analyzed", ["read-failed"])

    def test_goes_analyzed_when_an_untracked_file_holds_a_secret(self):
        # Arrange
        def git(args):
            return "?? notes.txt\0" if args[0] == "status" else ""

        # Act
        _code, _calls, out = run([], git, lambda _p: "key = ghp_abc")
        # Assert
        assert (out["path"], out["secrets"]) == ("analyzed", ["notes.txt"])

    def test_stays_small_for_an_untracked_env_example_with_clean_content(self):
        # Arrange
        def git(args):
            return "?? .env.example\0" if args[0] == "status" else ""

        # Act
        _code, _calls, out = run([], git, lambda _p: "KEY=")
        # Assert
        assert (out["path"], out["secrets"]) == ("small", [])

    def test_goes_analyzed_when_an_untracked_env_example_holds_a_secret(self):
        # Arrange
        def git(args):
            return "?? .env.example\0" if args[0] == "status" else ""

        # Act
        _code, _calls, out = run([], git, lambda _p: "KEY=ghp_abc")
        # Assert
        assert (out["path"], out["secrets"]) == ("analyzed", [".env.example"])

    def test_scans_a_tracked_env_example_on_the_analyzed_path(self):
        # Arrange
        def git(args):
            if args[0] == "status":
                return " M cfg/.env.example\0"
            return "+KEY=AKIAABCDEFG" if args[0] == "diff" and args[-1] == "cfg/.env.example" else ""

        # Act
        _code, _calls, out = run(["--hints"], git)
        # Assert
        assert (out["path"], out["secrets"]) == ("analyzed", ["cfg/.env.example"])

    def test_leaves_a_clean_tracked_env_example_unflagged_on_the_analyzed_path(self):
        # Arrange
        def git(args):
            return " M .env.example\0" if args[0] == "status" else ""

        # Act
        _code, _calls, out = run(["--hints"], git)
        # Assert
        assert out["secrets"] == []

    @pytest.mark.parametrize("line", ["-key = AKIAABCDEFG", " key = AKIAABCDEFG"], ids=["removed", "context"])
    def test_ignores_a_secret_the_tracked_diff_does_not_add(self, line):
        # Arrange
        def git(args):
            if args[0] == "status":
                return " M src/a.js\0"
            if "--numstat" in args:
                return "1\t1\tsrc/a.js\n"
            return f"diff --git a/src/a.js b/src/a.js\n@@ -1 +1 @@\n{line}\n"

        # Act
        _code, _calls, out = run([], git)
        # Assert
        assert (out["path"], out["secrets"]) == ("small", [])

    def test_flags_a_secret_the_tracked_diff_adds(self):
        # Arrange
        def git(args):
            if args[0] == "status":
                return " M src/a.js\0"
            return "" if "--numstat" in args else "diff --git a/src/a.js b/src/a.js\n@@ -1 +1 @@\n+AKIAABCDEFG\n"

        # Act
        _code, _calls, out = run([], git)
        # Assert
        assert out["secrets"] == ["<tracked diff>"]

    def test_reads_content_diffs_in_a_fixed_plain_format(self):
        # Arrange
        def git(args):
            return " M .env.example\0" if args[0] == "status" else ""

        # Act
        _code, calls, _out = run([], git)
        # Assert
        content = [c for c in calls if c[0] == "diff" and "--numstat" not in c]
        assert len(content) == 2
        assert all({"--no-color", "--no-ext-diff", "--no-textconv"} <= set(c) for c in content)
