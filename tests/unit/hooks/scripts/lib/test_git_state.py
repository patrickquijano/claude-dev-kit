import pytest
from support import load_script

mod = load_script("hooks/scripts/lib/git_state.py")


class TestSha:
    def test_returns_16_hex_characters(self):
        # Arrange / Act
        result = mod.sha("abc")
        # Assert
        assert len(result) == 16
        assert int(result, 16) >= 0

    def test_is_stable_for_the_same_input(self):
        # Arrange / Act
        first, second = mod.sha("x"), mod.sha("x")
        # Assert
        assert first == second

    def test_differs_for_different_inputs(self):
        # Arrange / Act
        result = mod.sha("a") != mod.sha("b")
        # Assert
        assert result is True

    def test_coerces_a_non_string_input(self):
        # Arrange / Act
        result = mod.sha(5)
        # Assert
        assert result == mod.sha("5")


class TestGit:
    def test_runs_git_with_cwd_arguments_and_the_default_timeout(self):
        # Arrange
        calls = []

        def run(*args):
            calls.append(args)
            return "result"

        # Act
        result = mod.git("/repo", ["status"], run=run)
        # Assert
        assert (result, calls) == ("result", [("git", ["status"], "/repo", 15)])

    def test_honors_an_explicit_timeout(self):
        # Arrange
        calls = []

        def run(*args):
            calls.append(args)

        # Act
        mod.git("/repo", ["log"], 60, run=run)
        # Assert
        assert calls[0][3] == 60

    @pytest.mark.parametrize("status", [0, 128])
    def test_returns_the_runner_result_unchanged(self, status):
        # Arrange
        sentinel = object()
        # Act
        result = mod.git("/r", [], run=lambda *_a: (status, sentinel))
        # Assert
        assert result == (status, sentinel)


class TestStatePath:
    def test_lives_in_the_temp_dir_and_names_the_hook(self):
        # Arrange / Act
        result = mod.state_path("format-lint", "/p", tmpdir=lambda: "/tmp-x")
        # Assert
        assert result.startswith("/tmp-x/cdk-format-lint-")
        assert result.endswith(".json")

    def test_is_stable_for_the_same_project_and_session(self):
        # Arrange / Act
        first = mod.state_path("n", "/p", "s", lambda: "/t")
        second = mod.state_path("n", "/p", "s", lambda: "/t")
        # Assert
        assert first == second

    def test_differs_per_session(self):
        # Arrange / Act
        result = mod.state_path("n", "/p", "a", lambda: "/t") != mod.state_path("n", "/p", "b", lambda: "/t")
        # Assert
        assert result is True

    def test_differs_per_project(self):
        # Arrange / Act
        result = mod.state_path("n", "/p", tmpdir=lambda: "/t") != mod.state_path("n", "/q", tmpdir=lambda: "/t")
        # Assert
        assert result is True
