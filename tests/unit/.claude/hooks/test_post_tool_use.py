import json
import os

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


class TestRunToolLookup:
    def searched(self, name, monkeypatch):
        paths = []
        monkeypatch.setattr(mod.shutil, "which", lambda _name, path=None: paths.append(path))
        monkeypatch.setattr(mod, "spawn", lambda *_args: Result(0))
        mod._run(name, [], "/p", 1, {"PATH": "/usr/bin"})
        return paths[0].split(os.pathsep)

    @pytest.mark.parametrize("name", ["prettier", "markdownlint-cli2"])
    def test_searches_node_modules_first_for_a_node_tool(self, name, monkeypatch):
        # Arrange / Act
        result = self.searched(name, monkeypatch)
        # Assert
        assert result == [os.path.join("/p", "node_modules", ".bin"), "/usr/bin"]

    @pytest.mark.parametrize("name", ["git", "ruff", "yamlfmt", "yamllint", "claude"])
    def test_searches_only_path_for_every_other_tool(self, name, monkeypatch):
        # Arrange / Act
        result = self.searched(name, monkeypatch)
        # Assert
        assert result == ["/usr/bin"]


class TestDefaults:
    def test_resolves_paths_with_the_shared_strict_realpath(self):
        # Arrange / Act
        result = mod.Deps().realpath
        # Assert
        assert result is mod.strict_realpath


class TestEntry:
    @pytest.mark.parametrize("error", [ValueError("boom"), OSError("boom")])
    def test_fails_closed_under_the_hook_label(self, error, monkeypatch, capfd):
        # Arrange
        def fail():
            raise error

        monkeypatch.setattr(mod, "main", fail)
        # Act
        result = mod.entry()
        # Assert
        assert result == 2
        assert capfd.readouterr().err == "cdk post-tool-use: boom\n"


def runner(results, calls=None):
    """`Deps.run` stub: results by tool name (git defaults to "not ignored"), recording each call."""

    def run(name, args, _cwd, timeout, _env):
        if calls is not None:
            calls.append((name, args, timeout))
        return results.get(name, Result(1 if name == "git" else 0))

    return run


class TestCheckable:
    @pytest.mark.parametrize("rel", ["a.py", "docs/b.md"])
    def test_accepts_an_existing_file_that_git_does_not_ignore(self, rel):
        # Arrange
        d = mod.Deps(run=runner({}), exists=lambda _p: True, env={})
        # Act
        result = mod.checkable(rel, "/p", d)
        # Assert
        assert result is True

    @pytest.mark.parametrize(
        ("rel", "exists", "status"),
        [("a.py", True, 0), ("a.py", False, 1), (".git/config", True, 1), ("sub/.git/config", True, 1)],
    )
    def test_rejects_an_ignored_missing_or_git_internal_file(self, rel, exists, status):
        # Arrange
        d = mod.Deps(run=runner({"git": Result(status)}), exists=lambda _p: exists, env={})
        # Act
        result = mod.checkable(rel, "/p", d)
        # Assert
        assert result is False

    @pytest.mark.parametrize("failed", [Result(128, stderr=b"not a repo"), Result(None, error=OSError("no git"))])
    def test_raises_when_git_cannot_answer(self, failed):
        # Arrange
        d = mod.Deps(run=runner({"git": failed}), exists=lambda _p: True, env={})
        # Act / Assert
        with pytest.raises(RuntimeError, match="git check-ignore failed"):
            mod.checkable("a.py", "/p", d)


class TestSteps:
    @pytest.mark.parametrize(
        ("rel", "tools"),
        [
            ("a.py", ["ruff", "ruff"]),
            ("a.md", ["prettier", "markdownlint-cli2"]),
            ("a.yaml", ["prettier", "yamlfmt", "yamllint"]),
            ("a.YML", ["prettier", "yamlfmt", "yamllint"]),
            ("a.json", ["prettier"]),
        ],
    )
    def test_picks_the_tools_for_the_file_type(self, rel, tools):
        # Arrange / Act
        result = mod.steps(rel)
        # Assert
        assert [name for name, _args in result] == tools

    def test_passes_a_dash_name_as_a_path_not_an_option(self):
        # Arrange / Act
        result = mod.steps("-rf.py")
        # Assert
        assert all(args[-1] == os.path.join(".", "-rf.py") for _name, args in result)

    def test_makes_markdownlint_take_the_path_literally(self):
        # Arrange / Act
        result = mod.steps("docs/[a].md")
        # Assert
        assert result[-1][1] == ["--no-globs", "--fix", ":docs/[a].md"]


class TestFormatAndLint:
    @pytest.mark.parametrize("rel", ["a.py", "a.yaml"])
    def test_reports_nothing_when_every_step_passes(self, rel):
        # Arrange
        calls = []
        d = mod.Deps(run=runner({}, calls), env={})
        # Act
        result = mod.format_and_lint(rel, "/p", d)
        # Assert
        assert result == []
        assert {timeout for _n, _a, timeout in calls} == {mod.STEP_TIMEOUT}

    def test_runs_every_step_and_reports_each_failure(self):
        # Arrange
        d = mod.Deps(run=runner({"ruff": Result(1, b"boom")}), env={})
        # Act
        result = mod.format_and_lint("a.py", "/p", d)
        # Assert
        assert len(result) == 2
        assert result[1].endswith("failed (exit 1):\nboom")

    @pytest.mark.parametrize(
        ("failed", "message"),
        [
            (Result(None, error=TimeoutError("t")), "timed out after 20 s"),
            (Result(None, error=FileNotFoundError("prettier")), "prettier could not run: prettier"),
        ],
    )
    def test_names_a_tool_that_timed_out_or_could_not_run(self, failed, message):
        # Arrange
        d = mod.Deps(run=runner({"prettier": failed}), env={})
        # Act
        result = mod.format_and_lint("a.json", "/p", d)
        # Assert
        assert message in result[0]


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


def run_main(event, validation=None, files=None, results=None, contents=None, exists=False):
    validation = validation or Result(0)
    out, err = [], []
    readdir, read_text = tree(files or {})
    reads = iter(contents or (b"", b""))
    d = mod.Deps(
        spawn=lambda _c, _e: validation,
        run=runner(results or {}),
        exists=lambda _p: exists,
        read_bytes=lambda _p: next(reads),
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

    def test_reports_lint_and_validation_failures_together(self):
        # Arrange
        event = {"tool_input": {"file_path": "/p/skills/a/SKILL.md"}}
        # Act
        code, out, err = run_main(
            event, Result(1, b"bad manifest"), results={"prettier": Result(1, b"x" * 9000 + b"TAIL-MARK")}, exists=True
        )
        # Assert
        assert (code, out, len(err)) == (2, [], 1)
        assert "prettier --write" in err[0]
        assert "TAIL-MARK" in err[0]
        assert "bad manifest" in err[0]
        assert err[0].count("Fix the cause; never disable a rule or add an ignore.") == 1
        assert len(err[0]) <= mod.MAX

    def test_says_when_the_file_was_reformatted(self):
        # Arrange
        event = {"tool_input": {"file_path": "/p/a.json"}}
        # Act
        code, out, err = run_main(event, contents=(b"a", b"b"), exists=True)
        # Assert
        assert (code, err) == (0, [])
        assert "a.json was reformatted" in json.loads(out[0])["hookSpecificOutput"]["additionalContext"]

    def test_stays_silent_when_the_file_did_not_change(self):
        # Arrange
        event = {"tool_input": {"file_path": "/p/a.json"}}
        # Act
        code, out, err = run_main(event, contents=(b"a", b"a"), exists=True)
        # Assert
        assert (code, out, err) == (0, [], [])

    def test_merges_the_reformat_note_with_the_pin_advice(self):
        # Arrange
        event = {"tool_input": {"file_path": "/p/skills/a/SKILL.md"}}
        files = {"/p/tests/test_a.py": "skills/a"}
        # Act
        _code, out, _err = run_main(event, files=files, contents=(b"a", b"b"), exists=True)
        # Assert
        context = json.loads(out[0])["hookSpecificOutput"]["additionalContext"]
        assert len(out) == 1
        assert "reformatted" in context
        assert "tests/test_a.py" in context

    def test_puts_the_reformat_note_in_the_failure_report(self):
        # Arrange
        event = {"tool_input": {"file_path": "/p/a.py"}}
        # Act
        code, out, err = run_main(event, results={"ruff": Result(1)}, contents=(b"a", b"b"), exists=True)
        # Assert
        assert (code, out) == (2, [])
        assert "a.py was reformatted" in err[0]
