import pytest
from hook_io import Result
from support import load_script
from tools import Deps

mod = load_script("hooks/scripts/lib/format_lint.py")

YAMLFMT = "yamlfmt"


def make(files=None, tools=(YAMLFMT, "yamllint"), results=None, win=False):
    """Deps over an in-memory file map; `results` maps a command to a Result or a callable that edits the files."""
    files = {"/proj/a.yml": "a: 1\n"} if files is None else files
    calls = []
    results = results or {}

    def run(cmd, argv, cwd, *_rest):
        calls.append((cmd, argv, cwd))
        outcome = results.get(cmd, Result(0))
        return outcome(files) if callable(outcome) else outcome

    def read_bytes(path):
        if path not in files:
            raise FileNotFoundError(path)
        return files[path].encode()

    def realpath(path):
        if path != "/proj" and path not in files:
            raise FileNotFoundError(path)
        return path

    d = Deps(
        is_file=lambda p: p in files,
        which=lambda cmd, _p: "/bin/" + cmd if cmd in tools else None,
        run=run,
        win=win,
        env={"CLAUDE_PROJECT_DIR": "/proj"},
        read_bytes=read_bytes,
        write_bytes=lambda p, data: files.__setitem__(p, data.decode()),
        rename=lambda a, b: files.__setitem__(b, files.pop(a)),
        realpath=realpath,
        cwd=lambda: "/elsewhere",
        pid=1,
    )
    return d, calls, files


def event(path="/proj/a.yml"):
    return {"tool_input": {"file_path": path}}


def reformat(files):
    files["/proj/a.yml"] = "a:  1\n"
    return Result(0)


class TestFormatLint:
    def test_reports_the_step_that_changed_the_file(self):
        # Arrange
        d, _calls, _files = make(results={YAMLFMT: reformat})
        # Act
        result = mod.format_lint(event(), d)
        # Assert
        assert result == {"systemMessage": "✅ Format: a.yml"}

    def test_stays_silent_when_every_step_passes_without_changing_the_file(self):
        # Arrange
        d, _calls, _files = make()
        # Act
        result = mod.format_lint(event(), d)
        # Assert
        assert result is None

    def test_runs_the_tool_with_the_relative_target_in_the_project(self):
        # Arrange
        d, calls, _files = make()
        # Act
        mod.format_lint(event(), d)
        # Assert
        assert calls[0] == (YAMLFMT, ["a.yml"], "/proj")

    def test_returns_the_tool_output_as_additional_context_when_a_step_fails(self):
        # Arrange
        d, _calls, _files = make(results={"yamllint": Result(1, b"a.yml: bad\n")})
        # Act
        result = mod.format_lint(event(), d)
        # Assert
        assert result["systemMessage"] == "❌ Lint: a.yml"
        assert "fix these issues:\n$ yamllint a.yml\na.yml: bad" in result["hookSpecificOutput"]["additionalContext"]

    def test_skips_the_linter_when_the_formatter_fails(self):
        # Arrange
        d, calls, _files = make(results={YAMLFMT: Result(1, b"boom")})
        # Act
        mod.format_lint(event(), d)
        # Assert
        assert [c[0] for c in calls] == [YAMLFMT]

    def test_writes_stdout_back_to_the_file_for_stdout_formatters(self):
        # Arrange
        files = {"/proj/a.xml": "<a><b/></a>"}
        d, _calls, files = make(files, tools=("xmlstarlet",), results={"xmlstarlet": Result(0, b"<a>\n  <b/>\n</a>\n")})
        # Act
        result = mod.format_lint(event("/proj/a.xml"), d)
        # Assert
        assert (files["/proj/a.xml"], result) == ("<a>\n  <b/>\n</a>\n", {"systemMessage": "✅ Format: a.xml"})

    @pytest.mark.parametrize("path", ["/proj/missing.yml", "/other/a.yml"])
    def test_returns_none_for_a_missing_file_or_one_outside_the_project(self, path):
        # Arrange
        d, _calls, _files = make({"/proj/a.yml": "x", "/other/a.yml": "x"})
        d.is_file = lambda p: p == "/other/a.yml"
        # Act
        result = mod.format_lint(event(path), d)
        # Assert
        assert result is None

    @pytest.mark.parametrize("data", [{}, {"tool_input": {}}, {"tool_input": {"file_path": 5}}, {"tool_input": "x"}])
    def test_returns_none_when_file_path_is_not_a_string(self, data):
        # Arrange
        d, _calls, _files = make()
        # Act
        result = mod.format_lint(data, d)
        # Assert
        assert result is None

    @pytest.mark.parametrize("rel", ["node_modules/p/a.yml", ".git/a.yml"])
    def test_returns_none_inside_node_modules_or_git(self, rel):
        # Arrange
        d, _calls, _files = make({f"/proj/{rel}": "x"})
        # Act
        result = mod.format_lint(event(f"/proj/{rel}"), d)
        # Assert
        assert result is None

    def test_returns_none_for_an_extension_with_no_tools(self):
        # Arrange
        d, _calls, _files = make({"/proj/a.zzz": "x"})
        # Act
        result = mod.format_lint(event("/proj/a.zzz"), d)
        # Assert
        assert result is None

    def test_returns_none_when_no_tool_is_available(self):
        # Arrange
        d, calls, _files = make(tools=())
        # Act
        result = mod.format_lint(event(), d)
        # Assert
        assert (result, calls) == (None, [])

    def test_skips_a_dockerfile_with_a_heredoc(self):
        # Arrange
        text = "FROM x\nRUN <<EOF\nls\nEOF\n"
        d, calls, _files = make({"/proj/Dockerfile": text}, tools=("hadolint",))
        # Act
        result = mod.format_lint(event("/proj/Dockerfile"), d)
        # Assert
        assert (result, calls) == (None, [])

    def test_lints_a_plain_dockerfile(self):
        # Arrange
        d, calls, _files = make({"/proj/Dockerfile": "FROM x\n"}, tools=("hadolint",))
        # Act
        mod.format_lint(event("/proj/Dockerfile"), d)
        # Assert
        assert [c[0] for c in calls] == ["hadolint"]

    @pytest.mark.parametrize("name", ["a%b.yml", 'a"b.yml'])
    def test_returns_none_for_a_cmd_metacharacter_path_on_windows(self, name):
        # Arrange
        d, calls, _files = make({f"/proj/{name}": "x"}, win=True)
        # Act
        result = mod.format_lint(event(f"/proj/{name}"), d)
        # Assert
        assert (result, calls) == (None, [])

    def test_lets_a_path_resolution_error_bubble(self):
        # Arrange
        d, _calls, _files = make()

        def denied(_path):
            raise PermissionError("no")

        d.realpath = denied
        # Act / Assert
        with pytest.raises(PermissionError):
            mod.format_lint(event(), d)
