import json

import pytest
from support import load_script

mod = load_script("skills/draft-prompt/scripts/word_count.py")


def run(argv, stdin="x", read_file=None):
    logs, errors = [], []
    kwargs = {"read_file": read_file} if read_file else {}
    code = mod.main(argv, mod.Deps(read_stdin=lambda: stdin, log=logs.append, error=errors.append, **kwargs))
    return code, logs, errors


class TestCountWords:
    def test_counts_words_across_lines(self):
        # Arrange / Act
        result = mod.count_words("Add retry\nto `fetchUser` now")
        # Assert
        assert result == 5

    @pytest.mark.parametrize("text", ["```text\nOne two\n```", "~~~\nOne two\n~~~"])
    def test_skips_fence_marker_lines(self, text):
        # Arrange / Act
        result = mod.count_words(text)
        # Assert
        assert result == 2

    @pytest.mark.parametrize("text", ["", " \n\t ", None])
    def test_returns_0_for_empty_whitespace_only_and_none_input(self, text):
        # Arrange / Act
        result = mod.count_words(text)
        # Assert
        assert result == 0


class TestIsSafePath:
    def test_accepts_an_absolute_path_of_safe_characters(self):
        # Arrange / Act
        result = mod.is_safe_path("/s/draft-1.txt")
        # Assert
        assert result is True

    @pytest.mark.parametrize("path", ["draft.txt", "/s/../etc/passwd", "/s/a b.txt", "/s/$(id).txt"])
    def test_rejects_relative_dotdot_spaced_and_metacharacter_paths(self, path):
        # Arrange / Act
        result = mod.is_safe_path(path)
        # Assert
        assert result is False


class TestMain:
    def test_exits_0_at_the_default_limit(self):
        # Arrange / Act
        code, logs, _ = run([], "a " * 250)
        # Assert
        assert (code, json.loads(logs[0])) == (0, {"ok": True, "words": 250, "limit": 250})

    def test_honors_a_custom_limit(self):
        # Arrange / Act
        code, logs, _ = run(["--limit", "3"], "one two three")
        # Assert
        assert (code, json.loads(logs[0])) == (0, {"ok": True, "words": 3, "limit": 3})

    def test_exits_1_over_a_custom_limit(self):
        # Arrange / Act
        code, logs, _ = run(["--limit", "2"], "one two three")
        # Assert
        assert (code, json.loads(logs[0])["ok"]) == (1, False)

    def test_exits_1_over_the_default_limit(self):
        # Arrange / Act
        code, logs, _ = run([], "a " * 251)
        # Assert
        assert (code, json.loads(logs[0])["ok"]) == (1, False)

    @pytest.mark.parametrize("argv", [["--limit", "abc"], ["--limit"], ["--limit", "0"], ["--limit", "-3"]])
    def test_exits_2_on_a_bad_limit(self, argv):
        # Arrange / Act
        code, logs, errors = run(argv)
        # Assert
        assert (code, logs, len(errors)) == (2, [], 1)

    def test_counts_the_file_named_by_file_and_ignores_stdin(self):
        # Arrange
        paths = []

        def read_file(path):
            paths.append(path)
            return "one two"

        # Act
        code, logs, _ = run(["--file", "/s/draft.txt"], "ignored words here", read_file)
        # Assert
        assert (code, paths, json.loads(logs[0])) == (0, ["/s/draft.txt"], {"ok": True, "words": 2, "limit": 250})

    @pytest.mark.parametrize("argv", [["--file"], ["--file", "--limit", "3"], ["--file", ""]])
    def test_exits_2_on_file_without_a_path_or_with_a_flag_as_the_path(self, argv):
        # Arrange / Act
        code, _, _ = run(argv)
        # Assert
        assert code == 2

    @pytest.mark.parametrize("path", ["draft.txt", "/s/../etc/passwd", "/s/a b.txt", "/s/$(id).txt"])
    def test_exits_2_on_an_unsafe_file_path_without_reading_it(self, path):
        # Arrange
        reads = []
        # Act
        code, logs, errors = run(["--file", path], read_file=lambda p: reads.append(p) or "")
        # Assert
        assert (code, logs, len(errors), reads) == (2, [], 1, [])

    @pytest.mark.parametrize(
        ("error", "name"),
        [(FileNotFoundError, "ENOENT"), (PermissionError, "EACCES"), (IsADirectoryError, "EISDIR")],
    )
    def test_exits_2_with_one_error_line_when_the_file_cannot_be_read(self, error, name):
        # Arrange
        def read_file(_path):
            raise error("x")

        # Act
        code, logs, errors = run(["--file", "/s/none.txt"], read_file=read_file)
        # Assert
        assert (code, logs, len(errors)) == (2, [], 1)
        assert f"cannot read input: {name}" in errors[0]

    def test_reraises_a_read_error_that_is_not_an_expected_condition(self):
        # Arrange
        def read_file(_path):
            raise OSError("boom")

        # Act / Assert
        with pytest.raises(OSError, match="boom"):
            run(["--file", "/s/a.txt"], read_file=read_file)
