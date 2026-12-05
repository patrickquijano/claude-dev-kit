import pytest
from support import load_script

mod = load_script("skills/address-gitlab-merge-request-review/scripts/glab_get.py")

PROJECT = "projects/g%2Fp"
OK = [
    "projects/g%2Fp/merge_requests/5/discussions?per_page=100&page=2",
    "projects/g%2Fp/merge_requests/5/diffs?per_page=100&page=1",
    "projects/7/jobs/9/trace",
    "projects/g%2Fp/members/all/42",
    "user",
    PROJECT,
    "projects/7",
]
BAD = [
    "projects",
    "projects/g%2Fp/",
    "projects/g%2Fp?statistics=true",
    "projects/g/p",
    "projects/g%2Fp/merge_requests/5/notes",
    "projects/g%2Fp/merge_requests/5/diffs",
    "projects/g%2Fp/merge_requests/5/diffs?per_page=100&page=1&unidiff=true",
    "projects/7/merge_requests/5/reviewers/../../../user",
    "projects/g%2Fp/members/all/x",
    "projects/g%2Fp/members",
    "projects/%2e%2e/merge_requests/5/discussions?per_page=100",
    "projects/%2E%2E/jobs/9/trace",
    "users/1",
    "-X",
]
HOST = "gitlab.example.com"


class TestIsAllowed:
    @pytest.mark.parametrize("endpoint", OK)
    def test_accepts_the_read_only_endpoints_the_skill_uses(self, endpoint):
        # Arrange / Act
        result = mod.is_allowed(HOST, endpoint)
        # Assert
        assert result is True

    def test_accepts_a_host_with_a_port(self):
        # Arrange / Act
        result = mod.is_allowed("gitlab.example.com:8443", OK[0])
        # Assert
        assert result is True

    @pytest.mark.parametrize("endpoint", BAD)
    def test_rejects_endpoints_outside_the_allowed_shapes(self, endpoint):
        # Arrange / Act
        result = mod.is_allowed(HOST, endpoint)
        # Assert
        assert result is False

    @pytest.mark.parametrize("host", ["--method", "-h", "a b", ""])
    def test_rejects_an_option_like_or_malformed_host(self, host):
        # Arrange / Act
        result = mod.is_allowed(host, OK[0])
        # Assert
        assert result is False


def harness(res):
    out = {"calls": [], "writes": [], "errors": []}

    def run(args):
        out["calls"].append(list(args))
        return res

    return out, mod.Deps(run, out["writes"].append, out["errors"].append)


class TestMain:
    def test_runs_glab_api_with_an_argument_array_and_prints_the_body(self):
        # Arrange
        out, deps = harness(mod.Result(0, '{"ok":1}', ""))
        # Act
        code = mod.main([HOST, OK[0]], deps)
        # Assert
        assert (code, out["calls"], out["writes"]) == (0, [["api", "--hostname", HOST, OK[0]]], ['{"ok":1}'])

    @pytest.mark.parametrize(
        ("body", "expected"),
        [
            ('[{"new_path":"a.mjs","diff":"x"},{"new_path":"b/c.md","diff":"y"}]', '["a.mjs","b/c.md"]'),
            ('[{"new_path":"a.mjs"}]', '["a.mjs"]'),
            ("[]", "[]"),
        ],
    )
    def test_prints_only_the_new_path_array_for_the_diffs_endpoint(self, body, expected):
        # Arrange
        out, deps = harness(mod.Result(0, body, ""))
        # Act
        code = mod.main([HOST, OK[1]], deps)
        # Assert
        assert (code, out["writes"]) == (0, [expected])

    @pytest.mark.parametrize(
        "body", ['{"message":"x"}', '[{"old_path":"a"}]', '[{"new_path":"a"', "[null]", '[{"new_path":1}]']
    )
    def test_exits_1_with_one_error_for_a_diffs_body_that_is_not_an_array_of_entries(self, body):
        # Arrange
        out, deps = harness(mod.Result(0, body, ""))
        # Act
        code = mod.main([HOST, OK[1]], deps)
        # Assert
        assert (code, len(out["errors"]), out["writes"]) == (1, 1, [])

    def test_prints_only_the_default_branch_for_the_project_endpoint(self):
        # Arrange
        body = '{"id":7,"default_branch":"main","description":"secret text"}'
        out, deps = harness(mod.Result(0, body, ""))
        # Act
        code = mod.main([HOST, PROJECT], deps)
        # Assert
        assert (code, out["writes"]) == (0, ['{"default_branch":"main"}'])

    @pytest.mark.parametrize("body", ['{"id":7}', '{"default_branch":"ma', '{"default_branch":""}', "[]"])
    def test_exits_1_with_one_error_for_a_project_body_without_a_default_branch(self, body):
        # Arrange
        out, deps = harness(mod.Result(0, body, ""))
        # Act
        code = mod.main([HOST, PROJECT], deps)
        # Assert
        assert (code, len(out["errors"]), out["writes"]) == (1, 1, [])

    def test_exits_1_with_the_first_stderr_line_when_glab_fails(self):
        # Arrange
        out, deps = harness(mod.Result(1, "", "\n403 Forbidden\nmore"))
        # Act
        code = mod.main([HOST, OK[0]], deps)
        # Assert
        assert (code, out["errors"]) == (1, ["403 Forbidden"])

    @pytest.mark.parametrize("argv", [[HOST, BAD[0]], [HOST, OK[0], "--method", "DELETE"], []])
    def test_exits_2_without_running_glab_for_a_disallowed_endpoint_or_extra_arguments(self, argv):
        # Arrange
        out, deps = harness(mod.Result(0, "", ""))
        # Act
        code = mod.main(argv, deps)
        # Assert
        assert (code, out["calls"], len(out["errors"])) == (2, [], 1)
