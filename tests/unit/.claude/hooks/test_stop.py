import json

import pytest
from support import load_script

mod = load_script(".claude/hooks/stop.py")
Result = mod.Result


def deps(results=None, event=None, calls=None, out=None, err=None):
    results = results or {}

    def run(_cwd, script, _env):
        if calls is not None:
            calls.append(script)
        return results.get(script, Result(0))

    return mod.Deps(
        run=run,
        env={"CLAUDE_PROJECT_DIR": "/p"},
        realpath=lambda x: x,
        read_json_stdin=lambda: event or {},
        stdout=(out if out is not None else []).append,
        stderr=(err if err is not None else []).append,
    )


class TestFailure:
    @pytest.mark.parametrize("script", ["format", "lint"])
    def test_is_none_when_the_script_passes(self, script):
        # Arrange / Act
        result = mod.failure(script, Result(0, b"noise"), 100)
        # Assert
        assert result is None

    def test_keeps_the_tail_of_both_streams(self):
        # Arrange
        failed = Result(1, b"a" * 50 + b"out", b"err")
        # Act
        result = mod.failure("lint", failed, 7)
        # Assert
        assert result == "pnpm --reporter=silent run lint failed (exit 1):\nout\nerr"

    @pytest.mark.parametrize(
        ("error", "message"),
        [
            (TimeoutError("t"), "pnpm --reporter=silent run lint timed out after 120 s"),
            (FileNotFoundError("pnpm"), "pnpm --reporter=silent run lint could not run: pnpm"),
        ],
    )
    def test_reports_a_script_that_did_not_finish(self, error, message):
        # Arrange / Act
        result = mod.failure("lint", Result(None, error=error), 100)
        # Assert
        assert result == message


class TestDefaults:
    def test_resolves_paths_with_the_shared_strict_realpath(self):
        # Arrange / Act
        result = mod.Deps().realpath
        # Assert
        assert result is mod.strict_realpath


class TestCheck:
    @pytest.mark.parametrize("results", [{}, {"format": Result(0, b"changed")}])
    def test_is_none_when_both_scripts_pass(self, results):
        # Arrange
        calls = []
        # Act
        result = mod.check("/p", deps(results, calls=calls))
        # Assert
        assert result is None
        assert calls == ["format", "lint"]

    def test_still_lints_after_a_format_failure(self):
        # Arrange
        calls = []
        # Act
        result = mod.check("/p", deps({"format": Result(1, b"bad")}, calls=calls))
        # Assert
        assert calls == ["format", "lint"]
        assert "format failed" in result

    def test_combines_both_failures_within_the_cap(self):
        # Arrange
        long = Result(1, b"x" * 20000)
        # Act
        result = mod.check("/p", deps({"format": long, "lint": long}))
        # Assert
        assert "format failed" in result
        assert "lint failed" in result
        assert len(result) <= mod.MAX


class TestMain:
    @pytest.mark.parametrize("event", [{}, {"stop_hook_active": True}])
    def test_is_silent_when_both_scripts_pass(self, event):
        # Arrange
        out, err = [], []
        # Act
        code = mod.main(deps(event=event, out=out, err=err))
        # Assert
        assert (code, out, err) == (0, [], [])

    def test_runs_nothing_in_plan_mode(self):
        # Arrange
        calls = []
        d = deps({"lint": Result(1)}, {"permission_mode": "plan"}, calls)
        # Act
        code = mod.main(d)
        # Assert
        assert (code, calls) == (0, [])

    @pytest.mark.parametrize("event", [{}, {"stop_hook_active": False}, {"stop_hook_active": "true"}])
    def test_blocks_the_first_failing_stop(self, event):
        # Arrange
        out, err = [], []
        # Act
        code = mod.main(deps({"lint": Result(1, b"bad")}, event, out=out, err=err))
        # Assert
        assert (code, out) == (2, [])
        assert "bad" in err[0]
        assert "Fix the cause; never disable a rule or add an ignore." in err[0]

    def test_warns_instead_of_blocking_a_second_time(self):
        # Arrange
        out, err = [], []
        d = deps({"lint": Result(1, b"x" * 20000)}, {"stop_hook_active": True}, out=out, err=err)
        # Act
        code = mod.main(d)
        # Assert
        assert (code, err) == (0, [])
        message = json.loads(out[0])["systemMessage"]
        assert message.startswith("Format and lint still fail; run `pnpm run lint`.")
        assert len(message) <= mod.MAX


class TestEntry:
    @pytest.mark.parametrize(("returned", "code"), [(0, 0), (2, 2)])
    def test_passes_the_exit_code_through(self, returned, code, monkeypatch):
        # Arrange
        monkeypatch.setattr(mod, "main", lambda: returned)
        # Act
        result = mod.entry()
        # Assert
        assert result == code

    @pytest.mark.parametrize("error", [ValueError("boom"), OSError("boom")])
    def test_does_not_block_on_an_unexpected_error(self, error, monkeypatch, capfd):
        # Arrange
        def fail():
            raise error

        monkeypatch.setattr(mod, "main", fail)
        # Act
        result = mod.entry()
        # Assert
        assert result == 1
        assert capfd.readouterr().err == "cdk stop (format-lint): boom\n"
