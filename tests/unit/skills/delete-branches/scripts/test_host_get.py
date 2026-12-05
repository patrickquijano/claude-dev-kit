import pytest
from support import load_script

mod = load_script("skills/delete-branches/scripts/host_get.py")


class TestIsAllowed:
    @pytest.mark.parametrize(
        ("kind", "endpoint"),
        [
            ("github", "repos/acme/api/branches?protected=true"),
            ("github", "repos/acme/api/rules/branches/feat%2Fx"),
            ("gitlab", "projects/acme%2Fapi/protected_branches"),
            ("github", "repos/acme/api/rules/branches/release+1"),
        ],
    )
    def test_accepts_a_read_only_shape(self, kind, endpoint):
        # Arrange / Act
        result = mod.is_allowed(kind, endpoint)
        # Assert
        assert result is True

    @pytest.mark.parametrize(
        ("kind", "endpoint"),
        [
            ("github", "repos/acme/api/branches/main/protection"),
            ("gitlab", "projects/7/protected_branches/main"),
        ],
    )
    def test_rejects_a_branch_protection_endpoint(self, kind, endpoint):
        # Arrange / Act
        result = mod.is_allowed(kind, endpoint)
        # Assert
        assert result is False

    @pytest.mark.parametrize(
        ("kind", "endpoint"),
        [
            ("gitea", "repos/acme/api/branches?protected=true"),
            ("gitlab", "projects/../user/protected_branches"),
            ("__proto__", "x"),
        ],
    )
    def test_rejects_an_unknown_host_kind_and_a_path_traversal(self, kind, endpoint):
        # Arrange / Act
        result = mod.is_allowed(kind, endpoint)
        # Assert
        assert result is False

    @pytest.mark.parametrize(
        ("kind", "endpoint"),
        [
            ("github", "repos/./api/branches?protected=true"),
            ("github", "repos/acme/./rules/branches/main"),
            ("gitlab", "projects/./protected_branches"),
        ],
    )
    def test_rejects_a_dot_segment_in_the_path(self, kind, endpoint):
        # Arrange / Act
        result = mod.is_allowed(kind, endpoint)
        # Assert
        assert result is False

    @pytest.mark.parametrize(
        ("kind", "endpoint"),
        [
            ("gitlab", "projects/%2e%2e/protected_branches"),
            ("github", "repos/acme/api/rules/branches/%2e%2e"),
            ("github", "repos/acme/api/rules/branches/%2E%2E"),
        ],
    )
    def test_rejects_an_encoded_path_traversal_in_either_case(self, kind, endpoint):
        # Arrange / Act
        result = mod.is_allowed(kind, endpoint)
        # Assert
        assert result is False


def run(argv, res=None):
    res = res or mod.Result(0, "[]", "")
    calls, written, errors = [], [], []

    def fake_run(cli, args):
        calls.append((cli, list(args)))
        return res

    code = mod.main(argv, mod.Deps(fake_run, written.append, errors.append))
    return code, calls, written, errors


class TestMain:
    def test_runs_gh_api_with_paginate_for_the_branches_listing_and_prints_the_body(self):
        # Arrange
        argv = ["github", "repos/a/b/branches?protected=true"]
        # Act
        code, calls, written, _errors = run(argv)
        # Assert
        assert (code, calls, written) == (
            0,
            [("gh", ["api", "repos/a/b/branches?protected=true", "--paginate"])],
            ["[]"],
        )

    def test_runs_glab_api_with_paginate_for_the_protected_branches(self):
        # Arrange
        argv = ["gitlab", "projects/7/protected_branches"]
        # Act
        code, calls, _written, _errors = run(argv)
        # Assert
        assert (code, calls) == (0, [("glab", ["api", "projects/7/protected_branches", "--paginate"])])

    def test_runs_gh_api_with_no_extra_flag_for_the_rules_lookup(self):
        # Arrange
        argv = ["github", "repos/a/b/rules/branches/feat%2Fx"]
        # Act
        code, calls, _written, _errors = run(argv)
        # Assert
        assert (code, calls) == (0, [("gh", ["api", "repos/a/b/rules/branches/feat%2Fx"])])

    @pytest.mark.parametrize("argv", [["github", "repos/a/b/branches/main/protection"], ["github"], []])
    def test_exits_2_without_running_anything_on_a_disallowed_endpoint_or_wrong_arity(self, argv):
        # Arrange / Act
        code, calls, _written, errors = run(argv)
        # Assert
        assert (code, calls, len(errors), "usage" in errors[0]) == (2, [], 1, True)

    def test_exits_1_with_the_first_stderr_line_when_the_cli_fails(self):
        # Arrange
        failed = mod.Result(1, "", "\n404 Not Found\nmore\n")
        # Act
        code, _calls, written, errors = run(["gitlab", "projects/7/protected_branches"], failed)
        # Assert
        assert (code, errors, written) == (1, ["404 Not Found"], [])

    def test_names_the_exit_status_when_the_cli_fails_silently(self):
        # Arrange
        failed = mod.Result(3, "", "")
        # Act
        code, _calls, _written, errors = run(["gitlab", "projects/7/protected_branches"], failed)
        # Assert
        assert (code, errors) == (1, ["gitlab CLI exited 3"])
