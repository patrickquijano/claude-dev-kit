import json

import pytest
from support import load_script

mod = load_script("skills/update-editorconfig/scripts/stale_sections.py")

CONFIG = """root = true

[*]
indent_size = 4

# Shell
[{*.sh,*.bash}]
indent_style = tab

[*.php]
indent_size = 4

[src/**.py]
indent_size = 4
"""
FILES = ["a.sh", "scripts/b.bash", "src/x/y.py", "README.md"]


class TestGlobToRegexp:
    def test_matches_a_single_star_glob_at_any_depth(self):
        # Arrange
        glob = "*.sh"
        # Act
        pattern = mod.glob_to_regexp(glob)
        # Assert
        assert [bool(pattern.match("a.sh")), bool(pattern.match("dir/a.sh"))] == [True, True]

    def test_expands_a_brace_list(self):
        # Arrange
        glob = "{*.sh,Makefile}"
        # Act
        pattern = mod.glob_to_regexp(glob)
        # Assert
        assert [bool(pattern.match("Makefile")), bool(pattern.match("x/run.sh"))] == [True, True]

    def test_anchors_a_glob_with_a_slash_to_the_config_directory(self):
        # Arrange
        glob = "src/**.py"
        # Act
        pattern = mod.glob_to_regexp(glob)
        # Assert
        assert [bool(pattern.match("src/a/b.py")), bool(pattern.match("lib/src/a.py"))] == [True, False]

    def test_does_not_let_a_single_star_cross_a_slash(self):
        # Arrange
        glob = "docs/*.md"
        # Act
        pattern = mod.glob_to_regexp(glob)
        # Assert
        assert pattern.match("docs/a/b.md") is None

    def test_returns_none_for_a_numeric_range(self):
        # Arrange
        glob = "file{1..3}.txt"
        # Act
        pattern = mod.glob_to_regexp(glob)
        # Assert
        assert pattern is None

    def test_supports_a_character_class_and_its_negation(self):
        # Arrange
        glob = "[ab].txt"
        negated = "[!ab].txt"
        # Act
        results = [mod.glob_to_regexp(glob).match("a.txt"), mod.glob_to_regexp(negated).match("a.txt")]
        # Assert
        assert [r is not None for r in results] == [True, False]


class TestParseSections:
    def test_lists_headers_with_their_lines_and_skips_the_preamble(self):
        # Arrange
        text = CONFIG
        # Act
        sections = mod.parse_sections(text)
        # Assert
        assert [[s["glob"] for s in sections], sections[0]["line"]] == [["*", "{*.sh,*.bash}", "*.php", "src/**.py"], 3]

    def test_handles_crlf_text(self):
        # Arrange
        text = "[*]\r\nindent_size = 2\r\n[*.md]\r\n"
        # Act
        sections = mod.parse_sections(text)
        # Assert
        assert len(sections) == 2

    def test_ignores_a_commented_header(self):
        # Arrange
        text = "# [*.php]\n; [*.py]\n[*.go]\n"
        # Act
        sections = mod.parse_sections(text)
        # Assert
        assert [s["glob"] for s in sections] == ["*.go"]

    def test_returns_nothing_for_a_preamble_only_file(self):
        # Arrange
        text = "root = true\n"
        # Act
        sections = mod.parse_sections(text)
        # Assert
        assert sections == []


class TestStaleSections:
    def test_flags_a_section_no_file_matches(self):
        # Arrange
        files = FILES
        # Act
        result = mod.stale_sections(CONFIG, files)
        # Assert
        assert [s["glob"] for s in result if s["stale"]] == ["*.php"]

    def test_keeps_a_matching_brace_section_and_counts_matches(self):
        # Arrange
        files = FILES
        # Act
        shell = next(s for s in mod.stale_sections(CONFIG, files) if s["glob"] == "{*.sh,*.bash}")
        # Assert
        assert [shell["matches"], shell["stale"]] == [2, False]

    def test_never_flags_the_catch_all(self):
        # Arrange
        files = []
        # Act
        base = mod.stale_sections("[*]\nindent_size = 4\n", files)[0]
        # Assert
        assert base["stale"] is False

    def test_never_flags_an_unsupported_glob(self):
        # Arrange
        text = "[file{1..3}.txt]\n"
        # Act
        [section] = mod.stale_sections(text, ["a.md"])
        # Assert
        assert [section["stale"], section["matches"]] == [False, None]

    def test_strips_a_leading_dot_slash_from_file_names(self):
        # Arrange
        files = ["./a.php"]
        # Act
        result = mod.stale_sections("[*.php]\n", files)
        # Assert
        assert result[0]["stale"] is False


def stub(**over):
    logs, errors = [], []
    fields = {
        "read_text": lambda path: CONFIG,
        "run": lambda file, args: "\0".join(FILES) + "\0",
        "log": logs.append,
        "error": errors.append,
    }
    return logs, errors, mod.Deps(**{**fields, **over})


def raise_missing(_path):
    raise FileNotFoundError(_path)


def raise_denied(_path):
    raise PermissionError("denied")


class TestMain:
    def test_prints_the_stale_globs_and_exits_0(self):
        # Arrange
        logs, _errors, deps = stub()
        # Act
        code = mod.main(["--root", "/repo"], deps)
        # Assert
        assert [code, json.loads(logs[0])["stale"]] == [0, ["*.php"]]

    def test_lists_files_from_git_in_the_given_root(self):
        # Arrange
        calls = []

        def run(file, args):
            calls.append([file, *args])
            return ""

        _logs, _errors, deps = stub(run=run)
        # Act
        mod.main(["--root", "/repo"], deps)
        # Assert
        assert calls[0] == ["git", "-C", "/repo", "ls-files", "-z", "--cached", "--others", "--exclude-standard"]

    @pytest.mark.parametrize(
        ("listing", "matches"),
        [
            ("café.md\0", 1),
            ("my notes.md\0", 1),
            ("two\nlines.md\0", 1),
            ("a.md\0b c.md\0", 2),
            ("a.md\nb.txt\0", 0),
            ("", 0),
        ],
    )
    def test_splits_the_listing_on_nul_only(self, listing, matches):
        # Arrange
        logs, _errors, deps = stub(read_text=lambda path: "[*.md]\n", run=lambda file, args: listing)
        # Act
        mod.main(["--root", "/repo"], deps)
        # Assert
        [section] = json.loads(logs[0])["sections"]
        assert [section["matches"], section["stale"]] == [matches, matches == 0]

    @pytest.mark.parametrize("argv", [["--root", "relative"], [], ["--root"]])
    def test_exits_2_without_an_absolute_root(self, argv):
        # Arrange
        _logs, errors, deps = stub()
        # Act
        code = mod.main(argv, deps)
        # Assert
        assert [code, errors[0].startswith("usage")] == [2, True]

    def test_reports_a_missing_editorconfig(self):
        # Arrange
        logs, _errors, deps = stub(read_text=raise_missing)
        # Act
        code = mod.main(["--root", "/repo"], deps)
        # Assert
        assert [code, json.loads(logs[0])["errors"][0]["code"]] == [1, "no-editorconfig"]

    def test_rethrows_an_unexpected_read_error(self):
        # Arrange
        _logs, _errors, deps = stub(read_text=raise_denied)
        # Act / Assert
        with pytest.raises(PermissionError, match="denied"):
            mod.main(["--root", "/repo"], deps)
