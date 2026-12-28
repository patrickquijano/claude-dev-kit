import json

import pytest
from support import load_script

mod = load_script("skills/switch-branch/scripts/branch_name.py")


class TestNameError:
    @pytest.mark.parametrize("name", ["feat/add-login", "fix/x", "chore/bump-deps-2", "feat/" + "a" * 67])
    def test_accepts_a_typed_hyphenated_name_up_to_72_chars(self, name):
        # Arrange / Act
        result = mod.name_error(name)
        # Assert
        assert result is None

    @pytest.mark.parametrize(
        "name",
        ["wip/thing", "feat/Add-Login", "add-login", "feat/" + "a" * 68, "feat/a-", "feat/a--b"],
    )
    def test_rejects_a_bad_name(self, name):
        # Arrange / Act
        result = mod.name_error(name)
        # Assert
        assert result is not None


class TestFreeName:
    def test_returns_the_name_when_it_is_free(self):
        # Arrange / Act
        result = mod.free_name("feat/a", lambda _n: False)
        # Assert
        assert result == "feat/a"

    def test_appends_the_first_free_suffix(self):
        # Arrange
        used = {"feat/a", "feat/a-2"}
        # Act
        result = mod.free_name("feat/a", used.__contains__)
        # Assert
        assert result == "feat/a-3"

    def test_truncates_the_base_so_the_suffix_fits_in_72_chars(self):
        # Arrange
        name = "feat/" + "a" * 67
        # Act
        result = mod.free_name(name, lambda n: n == name)
        # Assert
        assert (len(result), result.endswith("-2")) == (72, True)

    def test_returns_none_when_every_suffix_is_taken(self):
        # Arrange / Act
        result = mod.free_name("feat/a", lambda _n: True)
        # Assert
        assert result is None


def run(argv, local=lambda _n: False, remote=lambda _n: False):
    out = []
    code = mod.main(argv, mod.Deps(local, remote, out.append))
    return code, json.loads(out[0])


class TestMain:
    def test_prints_a_free_name_unchanged(self):
        # Arrange
        argv = ["--name", "feat/a"]
        # Act
        code, out = run(argv)
        # Assert
        assert (code, out["name"], out["renamed"]) == (0, "feat/a", False)

    def test_suffixes_a_name_taken_on_the_remote(self):
        # Arrange
        argv = ["--name", "feat/a"]
        # Act
        _code, out = run(argv, remote=lambda n: n == "feat/a")
        # Assert
        assert (out["name"], out["renamed"]) == ("feat/a-2", True)

    def test_skips_the_remote_check_with_no_remote(self):
        # Arrange
        argv = ["--name", "feat/a", "--no-remote"]
        # Act
        _code, out = run(argv, remote=lambda _n: True)
        # Assert
        assert out["name"] == "feat/a"

    def test_exits_1_for_an_invalid_name(self):
        # Arrange
        argv = ["--name", "Feat/A"]
        # Act
        code, out = run(argv)
        # Assert
        assert (code, out["code"]) == (1, "invalid-name")

    def test_exits_1_when_no_free_suffix_is_left(self):
        # Arrange
        argv = ["--name", "feat/a"]
        # Act
        code, out = run(argv, local=lambda _n: True)
        # Assert
        assert (code, out["code"]) == (1, "suffix-cap")

    def test_reports_a_failed_remote_check_instead_of_a_free_name(self):
        # Arrange
        def remote(_name):
            raise mod.RemoteCheckError("fatal: could not read from remote repository")

        # Act
        code, out = run(["--name", "feat/a"], remote=remote)
        # Assert
        assert (code, out["ok"], out["code"]) == (1, False, "remote-check-failed")
        assert "could not read from remote repository" in out["message"]
