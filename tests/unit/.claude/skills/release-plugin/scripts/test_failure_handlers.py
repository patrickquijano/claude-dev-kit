import json

import pytest
from support import load_script

mod = load_script(".claude/skills/release-plugin/scripts/failure_handlers.py")
state_mod = load_script(".claude/skills/release-plugin/scripts/release_state.py")


class TestClassify:
    @pytest.mark.parametrize(
        "output",
        ["fetch failed: ETIMEDOUT", "Could not resolve host: github.com", "HTTP 503", "API rate limit exceeded"],
    )
    def test_detects_a_network_failure(self, output):
        # Arrange / Act
        result = mod.classify({"command": "gh pr view", "output": output})
        # Assert
        assert result == "network"

    def test_detects_codeql_from_the_failing_line_only(self):
        # Arrange
        output = "Lint\tpass\nCodeQL\tfail\n"
        # Act
        result = mod.classify({"command": "gh pr checks", "output": output})
        # Assert
        assert result == "codeql"

    def test_ignores_a_passing_codeql_row(self):
        # Arrange
        output = "CodeQL\tpass\nLint\tfail\n"
        # Act
        result = mod.classify({"command": "gh pr checks", "output": output})
        # Assert
        assert result == "lint"

    @pytest.mark.parametrize("command", ["pnpm run lint", "pnpm run format", "npm run lint", "ruff check ."])
    def test_detects_lint_from_the_command(self, command):
        # Arrange / Act
        result = mod.classify({"command": command, "output": "boom"})
        # Assert
        assert result == "lint"

    @pytest.mark.parametrize("command", ["pnpm test", "npm test", "pytest -q", "node --test x"])
    def test_detects_a_test_failure_from_the_command(self, command):
        # Arrange / Act
        result = mod.classify({"command": command, "output": "boom"})
        # Assert
        assert result == "test"

    def test_detects_a_test_failure_from_the_output(self):
        # Arrange / Act
        result = mod.classify({"command": "make", "output": "not ok 1 - thing"})
        # Assert
        assert result == "test"

    @pytest.mark.parametrize("failure", [None, {}, {"command": "make", "output": "weird"}])
    def test_is_unknown_when_nothing_matches(self, failure):
        # Arrange / Act
        result = mod.classify(failure)
        # Assert
        assert result == "unknown"


class TestFirstLine:
    def test_returns_the_first_non_empty_line_trimmed(self):
        # Arrange / Act
        result = mod.first_line("\n  hello  \nworld")
        # Assert
        assert result == "hello"

    def test_caps_the_line_at_200_characters(self):
        # Arrange / Act
        result = mod.first_line("x" * 300)
        # Assert
        assert len(result) == 200

    @pytest.mark.parametrize("output", ["", "\n \n"])
    def test_says_no_output_when_blank(self, output):
        # Arrange / Act
        result = mod.first_line(output)
        # Assert
        assert result == "no output"


class TestDelayFor:
    @pytest.mark.parametrize(("attempts", "ms"), [(0, 2000), (1, 4000), (2, 8000)])
    def test_doubles_for_network(self, attempts, ms):
        # Arrange / Act
        result = mod.delay_for("network", attempts)
        # Assert
        assert result == ms

    @pytest.mark.parametrize("cls", ["test", "lint", "codeql", "unknown"])
    def test_is_zero_for_other_classes(self, cls):
        # Arrange / Act
        result = mod.delay_for(cls, 1)
        # Assert
        assert result == 0


class TestHandlers:
    @pytest.mark.parametrize(
        ("cls", "commands", "rerun"),
        [("test", [], "pnpm test"), ("lint", ["pnpm run format"], "pnpm run lint")],
    )
    def test_names_the_repo_pnpm_scripts(self, cls, commands, rerun):
        # Arrange / Act
        handler = mod.HANDLERS[cls]
        # Assert
        assert (handler["commands"], handler["rerun"]) == (commands, rerun)


class TestDecide:
    def test_retries_a_known_class_with_its_handler(self):
        # Arrange / Act
        result = mod.decide({"command": "npm test", "output": "not ok 1"}, 0)
        # Assert
        assert (result["class"], result["action"], result["handler"]) == ("test", "retry", mod.HANDLERS["test"])

    def test_backs_off_a_network_retry(self):
        # Arrange / Act
        result = mod.decide({"command": "gh", "output": "ETIMEDOUT"}, 1)
        # Assert
        assert (result["action"], result["delayMs"]) == ("retry", 4000)

    def test_escalates_after_the_retry_cap(self):
        # Arrange / Act
        result = mod.decide({"command": "npm test", "output": "not ok 1 - boom"}, 2)
        # Assert
        assert result["action"] == "escalate"
        assert result["diagnosis"] == "test failure after 2 handler attempt(s): not ok 1 - boom"

    def test_escalates_an_unknown_failure_at_once(self):
        # Arrange / Act
        result = mod.decide({"command": "x", "output": "mystery"}, 0)
        # Assert
        assert (result["action"], result["handler"], result["delayMs"]) == ("escalate", None, 0)

    @pytest.mark.parametrize("attempts", [-1, 1.5, "1", True])
    def test_rejects_a_bad_attempt_count(self, attempts):
        # Arrange / Act / Assert
        with pytest.raises(ValueError, match="non-negative integer"):
            mod.decide({"command": "x", "output": ""}, attempts)


class TestRecordAttempt:
    def test_adds_one_attempt_for_the_class(self):
        # Arrange / Act
        result = mod.record_attempt({"test": 1}, "test")
        # Assert
        assert result == {"test": 2}

    def test_starts_a_new_class_at_one_without_changing_the_input(self):
        # Arrange
        failures = {"lint": 1}
        # Act
        result = mod.record_attempt(failures, "test")
        # Assert
        assert (result, failures) == ({"lint": 1, "test": 1}, {"lint": 1})


def run(argv, stdin="not ok 1 - boom", state=None):
    out, saved = [], []
    deps = mod.Deps(
        read_stdin=lambda: stdin,
        stdout=out.append,
        load=lambda _root: {"state": state, "source": "state" if state else "none"},
        save=lambda root, new: saved.append((root, new)),
    )
    code = mod.main(argv, deps)
    return code, json.loads(out[0]) if out else None, saved


class TestMain:
    def test_decides_from_an_integer_attempt_count_and_records_nothing(self):
        # Arrange / Act
        code, decision, saved = run(["0", "npm", "test"])
        # Assert
        assert (code, decision["action"], saved) == (0, "retry", [])

    def test_escalates_when_the_given_attempts_reach_the_cap(self):
        # Arrange / Act
        _code, decision, _saved = run(["2", "npm", "test"])
        # Assert
        assert decision["action"] == "escalate"

    def test_records_a_retry_in_the_state_for_an_absolute_root(self):
        # Arrange / Act
        _code, decision, saved = run(["/repo", "npm", "test"])
        # Assert
        assert decision["action"] == "retry"
        assert saved[0][0] == "/repo"
        assert saved[0][1]["failures"] == {"test": 1}

    def test_reads_the_attempts_of_the_class_from_the_state(self):
        # Arrange
        state = {**state_mod.empty_state(), "failures": {"test": 2}}
        # Act
        _code, decision, saved = run(["/repo", "npm", "test"], state=state)
        # Assert
        assert (decision["action"], saved) == ("escalate", [])

    @pytest.mark.parametrize("argv", [[], ["0"]])
    def test_exits_2_without_a_command(self, argv):
        # Arrange / Act
        code, decision, _saved = run(argv)
        # Assert
        assert (code, decision) == (2, None)

    @pytest.mark.parametrize("first", ["abc", "1.5", "-1"])
    def test_rejects_a_bad_attempt_count(self, first):
        # Arrange / Act / Assert
        with pytest.raises(ValueError, match="non-negative integer"):
            run([first, "npm", "test"])
