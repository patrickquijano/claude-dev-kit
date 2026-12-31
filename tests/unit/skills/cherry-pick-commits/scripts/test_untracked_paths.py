import json
import os

import pytest
from support import load_script

mod = load_script("skills/cherry-pick-commits/scripts/untracked_paths.py")

SHA = "a" * 40
LONG_SHA = "b" * 64
LIST = ["-C", "/r", "ls-files", "-z", "--others", "--"]
MANY = [f"f{number}" for number in range(201)]


def specs(*paths):
    return [f":(literal,icase){path}" for path in paths]


def local(path):
    return os.path.join("/r", path)


class Stub:
    def __init__(self, *results, files=(), dirs=()):
        self.results = list(results)
        self.files = {local(path) for path in files}
        self.dirs = {local(path) for path in dirs}
        self.calls, self.seen, self.out, self.err = [], [], [], []

    def run(self, args):
        self.calls.append(list(args))
        return self.results.pop(0)

    def lexists(self, path):
        self.seen.append(path)
        return path in self.files or path in self.dirs

    def deps(self):
        return mod.Deps(
            run=self.run,
            lexists=self.lexists,
            is_real_dir=lambda path: path in self.dirs,
            log=self.out.append,
            error=self.err.append,
        )


def names(*paths):
    return mod.Result(0, "".join(f"{path}\x00" for path in paths), "")


class TestDecode:
    def test_round_trips_bytes_that_are_not_utf_8(self):
        # Arrange
        data = b"x\xff"
        # Act
        text = mod._decode(data)
        # Assert
        assert text.encode("utf-8", "surrogateescape") == data


class TestSplitPaths:
    def test_keeps_the_first_occurrence_in_order(self):
        # Arrange
        text = "b\x00a\x00b\x00"
        # Act
        found = mod.split_paths(text)
        # Assert
        assert found == ["b", "a"]

    def test_keeps_line_breaks_inside_a_name(self):
        # Arrange
        text = "a\nb\x00"
        # Act
        found = mod.split_paths(text)
        # Assert
        assert found == ["a\nb"]

    @pytest.mark.parametrize("text", ["", "\x00\x00"])
    def test_returns_nothing_for_empty_output(self, text):
        # Arrange / Act
        found = mod.split_paths(text)
        # Assert
        assert found == []


class TestBlockingPath:
    def test_returns_an_existing_leaf(self):
        # Arrange
        stub = Stub(files=["x/y"], dirs=["x"])
        # Act
        result = mod.blocking_path("/r", "x/y", stub.deps())
        # Assert
        assert result == "x/y"

    def test_returns_a_directory_where_the_file_goes(self):
        # Arrange
        stub = Stub(dirs=["x"])
        # Act
        result = mod.blocking_path("/r", "x", stub.deps())
        # Assert
        assert result == "x"

    def test_stops_at_the_first_parent_that_is_not_a_real_directory(self):
        # Arrange
        stub = Stub(files=["a/b", "a/b/c"], dirs=["a"])
        # Act
        result = mod.blocking_path("/r", "a/b/c", stub.deps())
        # Assert
        assert result == "a/b"
        assert stub.seen == [local("a"), local("a/.git"), local("a/b")]

    @pytest.mark.parametrize(
        ("files", "dirs", "expected"),
        [
            (["v/lib/.git", "v/lib/f"], ["v", "v/lib"], "v/lib"),
            (["v/.git", "v/lib/.git", "v/lib/f"], ["v", "v/lib"], "v"),
            (["v/.git", "v/lib"], ["v"], "v"),
        ],
        ids=["nested-repository", "outermost-of-two", "file-parent-inside"],
    )
    def test_returns_the_nested_repository_holding_an_existing_entry(self, files, dirs, expected):
        # Arrange
        stub = Stub(files=files, dirs=dirs)
        # Act
        result = mod.blocking_path("/r", "v/lib/f", stub.deps())
        # Assert
        assert result == expected

    def test_returns_nothing_for_a_new_file_in_a_nested_repository(self):
        # Arrange
        stub = Stub(files=["v/lib/.git"], dirs=["v", "v/lib"])
        # Act
        result = mod.blocking_path("/r", "v/lib/f", stub.deps())
        # Assert
        assert result is None

    @pytest.mark.parametrize("dirs", [[], ["x"]])
    def test_returns_nothing_without_a_local_entry(self, dirs):
        # Arrange
        stub = Stub(dirs=dirs)
        # Act
        result = mod.blocking_path("/r", "x/y", stub.deps())
        # Assert
        assert result is None


class TestErrorLine:
    @pytest.mark.parametrize(
        ("stderr", "expected"),
        [
            ("\n fatal: bad object\nmore", "fatal: bad object"),
            ("fatal: no newline", "fatal: no newline"),
            ("", "git exited 128"),
            ("\n  \n\n", "git exited 128"),
        ],
    )
    def test_uses_the_first_line_or_the_exit_code(self, stderr, expected):
        # Arrange
        res = mod.Result(128, "", stderr)
        # Act
        result = mod.error_line(res)
        # Assert
        assert result == expected


class TestMain:
    def test_asks_git_about_each_candidate_once_in_one_run(self):
        # Arrange
        stub = Stub(names("x/y", "x/z", ":n", "gone"), names("x", ":n"), files=["x", ":n"])
        # Act
        code = mod.main(["/r", SHA], stub.deps())
        # Assert
        assert code == 0
        assert stub.calls[1:] == [[*LIST, *specs("x", ":n")]]
        assert json.loads(stub.out[0]) == {"ok": True, "paths": ["x", ":n"]}

    def test_reads_the_paths_of_every_commit_in_one_run(self):
        # Arrange
        stub = Stub(names())
        # Act
        mod.main(["/r", SHA, LONG_SHA], stub.deps())
        # Assert
        options = ["log", "-z", "--no-show-signature", "--no-walk", "--name-only", "--diff-filter=d", "--format="]
        assert stub.calls == [["-C", "/r", *options, SHA, LONG_SHA, "--"]]

    def test_skips_the_second_run_without_a_candidate(self):
        # Arrange
        stub = Stub(names("gone"))
        # Act
        code = mod.main(["/r", SHA], stub.deps())
        # Assert
        assert (code, len(stub.calls), json.loads(stub.out[0])) == (0, 1, {"ok": True, "paths": []})

    @pytest.mark.parametrize("local_entry", [{"files": ["x"]}, {"dirs": ["x"]}])
    def test_reports_nothing_for_an_empty_listing(self, local_entry):
        # Arrange
        stub = Stub(names("x"), names(), **local_entry)
        # Act
        code = mod.main(["/r", SHA], stub.deps())
        # Assert
        assert (code, len(stub.calls), json.loads(stub.out[0])) == (0, 2, {"ok": True, "paths": []})

    def test_lists_the_files_inside_directories(self):
        # Arrange
        stub = Stub(names("x", "z"), names("x/a", "z/b"), dirs=["x", "z"])
        # Act
        code = mod.main(["/r", SHA], stub.deps())
        # Assert
        assert code == 0
        assert stub.calls[1:] == [[*LIST, *specs("x", "z")]]
        assert json.loads(stub.out[0]) == {"ok": True, "paths": ["x/a", "z/b"]}

    def test_asks_about_200_candidates_in_one_chunk(self):
        # Arrange
        stub = Stub(names(*MANY[:200]), names("f0"), files=MANY)
        # Act
        mod.main(["/r", SHA], stub.deps())
        # Assert
        assert stub.calls[1:] == [[*LIST, *specs(*MANY[:200])]]

    def test_merges_two_chunks_and_reports_a_duplicate_once(self):
        # Arrange
        stub = Stub(names(*MANY), names("f0/a", "f1"), names("f1", "f200"), files=MANY)
        # Act
        code = mod.main(["/r", SHA], stub.deps())
        # Assert
        assert code == 0
        assert stub.calls[1:] == [[*LIST, *specs(*MANY[:200])], [*LIST, *specs("f200")]]
        assert json.loads(stub.out[0]) == {"ok": True, "paths": ["f0/a", "f1", "f200"]}

    def test_prints_a_name_that_is_not_utf_8_as_ascii(self):
        # Arrange
        stub = Stub(names("x\udcff"), names("x\udcff"), files=["x\udcff"])
        # Act
        mod.main(["/r", SHA], stub.deps())
        # Assert
        assert stub.out[0].isascii()
        assert json.loads(stub.out[0])["paths"] == ["x\udcff"]

    @pytest.mark.parametrize(
        "before",
        [[], [names("x")], [names(*MANY), names("f0")]],
        ids=["log", "first-chunk", "second-chunk"],
    )
    def test_reports_a_git_error_of_any_run(self, before):
        # Arrange
        stub = Stub(*before, mod.Result(128, "", "fatal: bad object\n"), files=["x", *MANY])
        # Act
        code = mod.main(["/r", SHA], stub.deps())
        # Assert
        assert code == 1
        assert json.loads(stub.out[0]) == {"ok": False, "code": "git-error", "message": "fatal: bad object"}

    @pytest.mark.parametrize(
        "argv",
        [
            [],
            ["/r"],
            ["", SHA],
            ["/r", "abc123"],
            ["/r", "A" * 40],
            ["/r", "a" * 41],
            ["/r", SHA + "\n"],
            ["/r", SHA, "HEAD"],
            ["/r", "--all"],
        ],
    )
    def test_rejects_bad_arguments_without_running_git(self, argv):
        # Arrange
        stub = Stub()
        # Act
        code = mod.main(argv, stub.deps())
        # Assert
        assert (code, stub.calls, stub.err) == (2, [], [mod.USAGE])


class TestEntry:
    def test_passes_the_arguments_after_the_program_name(self, monkeypatch):
        # Arrange
        seen = []
        monkeypatch.setattr(mod.sys, "argv", ["untracked_paths.py", "/r", SHA])
        monkeypatch.setattr(mod, "main", lambda argv: seen.append(argv) or 0)
        # Act
        code = mod.entry()
        # Assert
        assert (code, seen) == (0, [["/r", SHA]])

    def test_returns_the_usage_code_unchanged(self, monkeypatch, capsys):
        # Arrange
        monkeypatch.setattr(mod, "main", lambda argv: 2)
        # Act
        code = mod.entry()
        # Assert
        assert (code, capsys.readouterr().err) == (2, "")

    @pytest.mark.parametrize(
        ("error", "line"),
        [
            (OSError("first\nsecond"), "first"),
            (ValueError(), "ValueError"),
            (RuntimeError("x" * 400), "x" * 300),
        ],
    )
    def test_prints_one_line_for_an_unexpected_error(self, monkeypatch, capsys, error, line):
        # Arrange
        def fail(argv):
            raise error

        monkeypatch.setattr(mod, "main", fail)
        # Act
        code = mod.entry()
        # Assert
        assert (code, capsys.readouterr().err) == (1, f"untracked-paths: {line}\n")
