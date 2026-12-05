import pytest
from support import load_script

mod = load_script("skills/open-gitlab-merge-request/scripts/glab_get.py")

OK = [
    "projects/7/merge_requests/5/diffs",
    "projects/g%2Fp/repository/tree?path=.gitlab/merge_request_templates&ref=release/1",
]
BAD = ["projects/7/repository/branches/main", "projects/7/repository/files/a%2Fb/raw?ref=main&x=1"]
HOST = "gitlab.example.com"


def harness(res):
    out = {"calls": [], "writes": [], "errors": []}

    def run(args):
        out["calls"].append(list(args))
        return res

    return out, mod.Deps(run, out["writes"].append, out["errors"].append)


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

    @pytest.mark.parametrize("endpoint", [*BAD, "-X", "projects/7/merge_requests/5/diffs/../x"])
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


class TestMain:
    def test_runs_glab_api_with_an_argument_array_and_prints_the_body(self):
        # Arrange
        out, deps = harness(mod.Result(0, '{"ok":1}', ""))
        # Act
        code = mod.main([HOST, OK[0]], deps)
        # Assert
        assert (code, out["calls"], out["writes"]) == (0, [["api", "--hostname", HOST, OK[0]]], ['{"ok":1}'])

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
        assert (code, out["calls"]) == (2, [])
