import json

import pytest
from support import load_script

mod = load_script(".claude/hooks/post_tool_use.py")
Entry = mod.Entry
Result = mod.Result


def tree(files):
    """readdir/read_text stubs over a {path: text} map."""

    def readdir(directory):
        prefix = directory.rstrip("/") + "/"
        names = {p[len(prefix) :].split("/")[0]: "/" in p[len(prefix) :] for p in files if p.startswith(prefix)}
        if not names:
            raise FileNotFoundError(directory)
        return [Entry(n, is_dir) for n, is_dir in names.items()]

    return readdir, files.__getitem__


class TestPinName:
    @pytest.mark.parametrize(
        ("parts", "name"),
        [
            (["skills", "commit-changes", "SKILL.md"], "commit-changes"),
            (["agents", "plan-implementer.md"], "plan-implementer"),
        ],
    )
    def test_names_the_skill_or_agent(self, parts, name):
        # Arrange / Act
        result = mod.pin_name(parts)
        # Assert
        assert result == name

    @pytest.mark.parametrize(
        "parts", [["skills", "x"], ["agents", "x.txt"], ["agents", "d", "x.md"], ["hooks", "a.py"]]
    )
    def test_is_none_for_other_paths(self, parts):
        # Arrange / Act
        result = mod.pin_name(parts)
        # Assert
        assert result is None


class TestPlan:
    def test_validates_a_plugin_path_and_names_the_pin(self):
        # Arrange / Act
        result = mod.plan("/p/skills/a/SKILL.md", "/p", lambda x: x)
        # Assert
        assert result == mod.Plan("skills/a/SKILL.md", True, "a")

    def test_resolves_a_relative_path_against_the_project(self):
        # Arrange / Act
        result = mod.plan("hooks/hooks.json", "/p", lambda x: x)
        # Assert
        assert result == mod.Plan("hooks/hooks.json", True, None)

    def test_does_not_validate_a_path_outside_the_plugin_folders(self):
        # Arrange / Act
        result = mod.plan("/p/tests/x.py", "/p", lambda x: x)
        # Assert
        assert result.validate is False

    @pytest.mark.parametrize("file", ["/elsewhere/a.md", "/p", "", None, 5])
    def test_is_none_outside_the_project_or_without_a_path(self, file):
        # Arrange / Act
        result = mod.plan(file, "/p", lambda x: x)
        # Assert
        assert result is None

    def test_follows_a_symlink_out_of_the_project(self):
        # Arrange / Act
        result = mod.plan("/p/skills/link.md", "/p", lambda _x: "/outside/real.md")
        # Assert
        assert result is None

    def test_keeps_the_path_of_a_missing_file(self):
        # Arrange
        def missing(_x):
            raise FileNotFoundError

        # Act
        result = mod.plan("/p/skills/a/new.md", "/p", missing)
        # Assert
        assert result.rel == "skills/a/new.md"

    def test_lets_another_realpath_error_bubble(self):
        # Arrange
        def denied(_x):
            raise PermissionError

        # Act / Assert
        with pytest.raises(PermissionError):
            mod.plan("/p/a", "/p", denied)


class TestFindPinTests:
    def test_lists_tests_that_mention_the_skill(self):
        # Arrange
        readdir, read_text = tree(
            {"/p/tests/a/test_x.py": "see skills/foo here", "/p/tests/b.test.mjs": "skills/foo/SKILL.md"}
        )
        d = mod.Deps(readdir=readdir, read_text=read_text)
        # Act
        result = mod.find_pin_tests("/p", "foo", d)
        # Assert
        assert result == ["tests/a/test_x.py", "tests/b.test.mjs"]

    def test_matches_an_agent_name_too(self):
        # Arrange
        readdir, read_text = tree({"/p/tests/test_a.py": "agents/foo.md"})
        # Act
        result = mod.find_pin_tests("/p", "foo", mod.Deps(readdir=readdir, read_text=read_text))
        # Assert
        assert result == ["tests/test_a.py"]

    def test_ignores_a_longer_name_that_shares_the_prefix(self):
        # Arrange
        readdir, read_text = tree({"/p/tests/test_a.py": "skills/foo-bar skills/foo_x"})
        # Act
        result = mod.find_pin_tests("/p", "foo", mod.Deps(readdir=readdir, read_text=read_text))
        # Assert
        assert result == []

    def test_ignores_files_that_are_not_tests(self):
        # Arrange
        readdir, read_text = tree({"/p/tests/helper.py": "skills/foo", "/p/tests/notes.md": "skills/foo"})
        # Act
        result = mod.find_pin_tests("/p", "foo", mod.Deps(readdir=readdir, read_text=read_text))
        # Assert
        assert result == []

    def test_caps_the_list(self):
        # Arrange
        readdir, read_text = tree({f"/p/tests/test_{n}.py": "skills/foo" for n in range(12)})
        # Act
        result = mod.find_pin_tests("/p", "foo", mod.Deps(readdir=readdir, read_text=read_text))
        # Assert
        assert len(result) == mod.MAX_PIN_TESTS

    def test_is_empty_without_a_tests_directory(self):
        # Arrange
        readdir, read_text = tree({})
        # Act
        result = mod.find_pin_tests("/p", "foo", mod.Deps(readdir=readdir, read_text=read_text))
        # Assert
        assert result == []


def validating(result):
    return mod.Deps(spawn=lambda _cwd, _env: result, env={})


class TestValidate:
    def test_is_none_when_validation_passes(self):
        # Arrange / Act
        result = mod.validate("/p", validating(Result(0)))
        # Assert
        assert result is None

    def test_reports_the_output_tail_when_it_fails(self):
        # Arrange
        failed = Result(1, b"problem one\n", b"warn\n")
        # Act
        report = mod.validate("/p", validating(failed))
        # Assert
        assert report.startswith("claude plugin validate --strict . failed (exit 1):\nproblem one\n\nwarn\n")
        assert report.endswith("validation re-runs after the next plugin file edit.")

    def test_reports_a_timeout(self):
        # Arrange
        timed_out = Result(None, error=TimeoutError("timed out"))
        # Act
        report = mod.validate("/p", validating(timed_out))
        # Assert
        assert report == "claude plugin validate --strict . timed out after 100 s"

    def test_reports_a_cli_that_could_not_run(self):
        # Arrange
        missing = Result(None, error=FileNotFoundError("claude"))
        # Act
        report = mod.validate("/p", validating(missing))
        # Assert
        assert report == "claude CLI could not run: claude"

    def test_keeps_only_the_last_8000_characters_of_output(self):
        # Arrange
        failed = Result(2, b"x" * 9000)
        # Act
        report = mod.validate("/p", validating(failed))
        # Assert
        assert len(report) < 8300


def run_main(event, validation=None, files=None):
    validation = validation or Result(0)
    out, err = [], []
    readdir, read_text = tree(files or {})
    d = mod.Deps(
        spawn=lambda _c, _e: validation,
        env={"CLAUDE_PROJECT_DIR": "/p"},
        realpath=lambda x: x,
        readdir=readdir,
        read_text=read_text,
        read_json_stdin=lambda: event,
        stdout=out.append,
        stderr=err.append,
    )
    return mod.main(d), out, err


class TestMain:
    def test_exits_2_with_the_report_when_validation_fails(self):
        # Arrange
        event = {"tool_input": {"file_path": "/p/skills/a/SKILL.md"}}
        # Act
        code, out, err = run_main(event, Result(1, b"bad"))
        # Assert
        assert (code, out) == (2, [])
        assert "failed (exit 1)" in err[0]

    def test_exits_0_silently_for_a_valid_plugin_file_with_no_pinning_tests(self):
        # Arrange
        event = {"tool_input": {"file_path": "/p/hooks/hooks.json"}}
        # Act
        code, out, err = run_main(event)
        # Assert
        assert (code, out, err) == (0, [], [])

    def test_prints_advice_listing_the_tests_that_mention_an_edited_skill(self):
        # Arrange
        event = {"tool_input": {"file_path": "/p/skills/a/SKILL.md"}}
        # Act
        code, out, _err = run_main(event, files={"/p/tests/test_a.py": "skills/a"})
        # Assert
        context = json.loads(out[0])["hookSpecificOutput"]["additionalContext"]
        assert code == 0
        assert "tests/test_a.py" in context

    @pytest.mark.parametrize("event", [{}, {"tool_input": {}}, {"tool_input": {"file_path": "/elsewhere/a"}}])
    def test_does_nothing_without_a_file_in_the_project(self, event):
        # Arrange / Act
        code, out, err = run_main(event, Result(1, b"would fail"))
        # Assert
        assert (code, out, err) == (0, [], [])

    def test_does_not_validate_a_file_outside_the_plugin_folders(self):
        # Arrange
        event = {"tool_input": {"file_path": "/p/tests/x.py"}}
        # Act
        code, _out, err = run_main(event, Result(1, b"would fail"))
        # Assert
        assert (code, err) == (0, [])
