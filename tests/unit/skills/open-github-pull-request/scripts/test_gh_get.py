import pytest
from support import load_script

mod = load_script("skills/open-github-pull-request/scripts/gh_get.py")

OK = "repos/acme/app/contents/.github/pull_request_template.md?ref=main"


def harness(res):
    out = {"calls": [], "writes": [], "errors": []}

    def run(args):
        out["calls"].append(list(args))
        return res

    return out, mod.Deps(run, out["writes"].append, out["errors"].append)


class TestIsAllowed:
    @pytest.mark.parametrize(
        "endpoint",
        [
            OK,
            "repos/acme/app/contents/.github/PULL_REQUEST_TEMPLATE?ref=release/1.x",
            "repos/acme_corp/app/contents/docs/a+b@c.md?ref=feat/x-1.2+3",
        ],
    )
    def test_accepts_a_contents_path_with_a_ref(self, endpoint):
        # Arrange / Act
        result = mod.is_allowed(endpoint)
        # Assert
        assert result is True

    @pytest.mark.parametrize(
        "endpoint",
        [
            "user",
            "repos/acme/app/contents/a.md",
            "repos/acme/app/contents/a.md?ref=",
            "repos/acme/app/contents/a.md?ref=main&x=1",
            "repos/acme/app/contents/?ref=main",
            "repos/acme/app/releases/12345",
        ],
    )
    def test_rejects_other_endpoints_a_missing_ref_and_extra_query_parameters(self, endpoint):
        # Arrange / Act
        result = mod.is_allowed(endpoint)
        # Assert
        assert result is False

    @pytest.mark.parametrize(
        "endpoint",
        [
            "repos/acme/app/contents/../x?ref=main",
            "repos/acme/app/contents/a/%2e%2e/x?ref=main",
            "repos/acme/app/contents/a/%2E/x?ref=main",
            "repos/acme/app/contents/./a.md?ref=main",
            "repos/acme/app/contents/a.md?ref=a..b",
            "repos/-acme/app/contents/a.md?ref=main",
            "repos/ac%2Fme/app/contents/a.md?ref=main",
        ],
    )
    def test_rejects_traversal_encoded_dots_and_a_bad_owner(self, endpoint):
        # Arrange / Act
        result = mod.is_allowed(endpoint)
        # Assert
        assert result is False

    def test_rejects_a_non_string_endpoint(self):
        # Arrange / Act
        result = mod.is_allowed(None)
        # Assert
        assert result is False


class TestMain:
    def test_runs_gh_api_with_the_endpoint_alone_and_prints_the_body(self):
        # Arrange
        out, deps = harness(mod.Result(0, '{"type":"file"}', ""))
        # Act
        code = mod.main([OK], deps)
        # Assert
        assert (code, out["calls"], out["writes"]) == (0, [["api", OK]], ['{"type":"file"}'])

    def test_runs_gh_api_for_a_directory_template_path_with_a_release_ref(self):
        # Arrange
        endpoint = "repos/acme/app/contents/.github/PULL_REQUEST_TEMPLATE?ref=release/1.x"
        out, deps = harness(mod.Result(0, "[]", ""))
        # Act
        code = mod.main([endpoint], deps)
        # Assert
        assert (code, out["calls"]) == (0, [["api", endpoint]])

    def test_exits_1_with_the_first_stderr_line_when_gh_fails(self):
        # Arrange
        out, deps = harness(mod.Result(1, "", "\ngh: Not Found (HTTP 404)\nmore"))
        # Act
        code = mod.main([OK], deps)
        # Assert
        assert (code, out["errors"], out["writes"]) == (1, ["gh: Not Found (HTTP 404)"], [])

    @pytest.mark.parametrize("argv", [["user"], ["-X"], ["repos/acme/app/contents/../x?ref=main"]])
    def test_exits_2_without_running_gh_for_a_disallowed_endpoint(self, argv):
        # Arrange
        out, deps = harness(mod.Result(0, "", ""))
        # Act
        code = mod.main(argv, deps)
        # Assert
        assert (code, out["calls"]) == (2, [])

    @pytest.mark.parametrize("argv", [[OK, "-X", "DELETE"], [OK, "--jq", ".sha"], []])
    def test_exits_2_without_running_gh_for_extra_or_missing_arguments(self, argv):
        # Arrange
        out, deps = harness(mod.Result(0, "", ""))
        # Act
        code = mod.main(argv, deps)
        # Assert
        assert (code, out["calls"]) == (2, [])
