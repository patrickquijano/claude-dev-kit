import pytest
from support import load_script

mod = load_script("skills/open-gitlab-merge-request/scripts/glab_get.py")

OK = [
    "projects/7/merge_requests/5/diffs?per_page=100&page=2",
    "projects/g%2Fp/repository/tree?path=.gitlab/merge_request_templates&ref=release/1",
    "user",
]
BAD = [
    "projects/7/repository/branches/main",
    "projects/7/repository/files/a%2Fb/raw?ref=main&x=1",
    "projects/7/merge_requests/5/diffs",
    "projects/7/merge_requests/5/diffs?per_page=100",
    "users",
    "user/keys",
    "user?private_token=x",
]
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

    @pytest.mark.parametrize("endpoint", [*BAD, "-X", "projects/7/merge_requests/5/diffs?per_page=100&page=1/../x"])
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
        code = mod.main([HOST, OK[1]], deps)
        # Assert
        assert (code, out["calls"], out["writes"]) == (0, [["api", "--hostname", HOST, OK[1]]], ['{"ok":1}'])

    def test_prints_only_the_new_paths_of_a_diffs_page(self):
        # Arrange
        body = '[{"new_path":"a.py","diff":"@@ big"},{"new_path":"b.py","diff":"@@ big"}]'
        out, deps = harness(mod.Result(0, body, ""))
        # Act
        code = mod.main([HOST, OK[0]], deps)
        # Assert
        assert (code, out["writes"]) == (0, ['["a.py","b.py"]'])

    def test_exits_1_when_a_diffs_page_is_not_an_array_of_entries(self):
        # Arrange
        out, deps = harness(mod.Result(0, '{"message":"404"}', ""))
        # Act
        code = mod.main([HOST, OK[0]], deps)
        # Assert
        assert (code, out["writes"]) == (1, [])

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

    def test_prints_only_the_username_of_the_current_user(self):
        # Arrange
        out, deps = harness(mod.Result(0, '{"username":"jane.doe","email":"jane@example.com"}', ""))
        # Act
        code = mod.main([HOST, "user"], deps)
        # Assert
        assert (code, out["calls"], out["writes"]) == (0, [["api", "--hostname", HOST, "user"]], ["jane.doe"])

    @pytest.mark.parametrize("body", ["not json", "[]", "{}", '{"username":1}', '{"username":"a\';id;\'"}'])
    def test_exits_1_and_prints_no_body_when_the_user_has_no_safe_username(self, body):
        # Arrange
        out, deps = harness(mod.Result(0, body, ""))
        # Act
        code = mod.main([HOST, "user"], deps)
        # Assert
        assert (code, out["writes"], out["errors"]) == (1, [], ["/user response has no usable username"])


class TestUsername:
    @pytest.mark.parametrize(
        ("body", "expected"), [('{"username":"jane.doe"}', "jane.doe"), ('{"username":"a_b-1"}', "a_b-1")]
    )
    def test_returns_the_username(self, body, expected):
        # Arrange / Act
        result = mod.username(body)
        # Assert
        assert result == expected

    @pytest.mark.parametrize("body", ["not json", "[]", '{"username":null}', '{"username":"-x"}', '{"username":"a b"}'])
    def test_returns_none_for_a_body_without_a_safe_username(self, body):
        # Arrange / Act
        result = mod.username(body)
        # Assert
        assert result is None


class TestNewPaths:
    @pytest.mark.parametrize(("body", "expected"), [('[{"new_path":"a"}]', ["a"]), ("[]", [])])
    def test_returns_the_new_path_of_each_entry(self, body, expected):
        # Arrange / Act
        result = mod.new_paths(body)
        # Assert
        assert result == expected

    @pytest.mark.parametrize("body", ["not json", "{}", '[{"old_path":"a"}]', "[1]"])
    def test_returns_none_for_a_body_that_is_not_a_complete_list_of_entries(self, body):
        # Arrange / Act
        result = mod.new_paths(body)
        # Assert
        assert result is None
