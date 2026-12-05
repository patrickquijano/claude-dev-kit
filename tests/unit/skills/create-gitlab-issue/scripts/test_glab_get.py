import pytest
from support import load_script

mod = load_script("skills/create-gitlab-issue/scripts/glab_get.py")

OK = [
    "projects/g%2Fp/repository/tree?path=.gitlab/issue_templates&ref=release/1",
    "projects/7/repository/files/a%2Fb/raw?ref=main",
    "user",
]
BAD = [
    "projects/7/merge_requests/5/diffs",
    "users",
    "user/emails",
    "projects/7/repository/branches/main",
    "projects/7/repository/files/a%2Fb/raw?ref=main&x=1",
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

    def test_rejects_an_option_like_endpoint(self):
        # Arrange / Act
        result = mod.is_allowed(HOST, "-X")
        # Assert
        assert result is False

    def test_rejects_a_traversal_endpoint(self):
        # Arrange / Act
        result = mod.is_allowed(HOST, "projects/7/../x")
        # Assert
        assert result is False


def harness(status=0, stdout="{}", stderr=""):
    out = {"calls": [], "writes": [], "errors": []}

    def run(args):
        out["calls"].append(list(args))
        return mod.Result(status, stdout, stderr)

    return out, mod.Deps(run, out["writes"].append, out["errors"].append)


class TestMain:
    def test_runs_glab_api_with_an_argument_list_and_prints_the_body(self):
        # Arrange
        out, deps = harness(0, '{"ok":1}', "")
        # Act
        code = mod.main([HOST, OK[0]], deps)
        # Assert
        assert code == 0
        assert out["calls"] == [["api", "--hostname", HOST, OK[0]]]
        assert out["writes"] == ['{"ok":1}']

    def test_prints_an_empty_body_and_exits_0_when_glab_succeeds_with_no_output(self):
        # Arrange
        out, deps = harness(0, "", "")
        # Act
        code = mod.main(["gitlab.example.com:8443", OK[1]], deps)
        # Assert
        assert code == 0
        assert out["calls"] == [["api", "--hostname", "gitlab.example.com:8443", OK[1]]]
        assert out["writes"] == [""]

    def test_exits_1_with_the_first_stderr_line_when_glab_fails(self):
        # Arrange
        out, deps = harness(1, "", "\n403 Forbidden\nmore")
        # Act
        code = mod.main([HOST, OK[0]], deps)
        # Assert
        assert code == 1
        assert out["errors"] == ["403 Forbidden"]

    def test_exits_1_with_the_exit_status_when_glab_fails_with_empty_stderr(self):
        # Arrange
        out, deps = harness(1, "", "")
        # Act
        code = mod.main([HOST, OK[0]], deps)
        # Assert
        assert code == 1
        assert out["errors"] == ["glab exited 1"]

    @pytest.mark.parametrize(
        "argv",
        [[HOST, BAD[0]], [HOST, OK[0], "--method", "DELETE"], [], [HOST, "-X"]],
    )
    def test_exits_2_without_running_glab_for_a_disallowed_endpoint_or_extra_arguments(self, argv):
        # Arrange
        out, deps = harness()
        # Act
        code = mod.main(argv, deps)
        # Assert
        assert code == 2
        assert out["calls"] == []
        assert out["errors"] == [mod.USAGE]
