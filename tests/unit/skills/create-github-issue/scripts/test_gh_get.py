import pytest
from support import load_script

mod = load_script("skills/create-github-issue/scripts/gh_get.py")

OK = [
    "user",
    "repos/acme/app/contents/.github/ISSUE_TEMPLATE",
    "repos/acme/app/contents/.github/ISSUE_TEMPLATE/bug_report.md",
    "repos/acme/.github/contents/.github/ISSUE_TEMPLATE/config.yml",
]
BAD = [
    "users",
    "-X",
    "repos/acme/app/issues/1/comments",
    "repos/acme/app/contents",
    "repos/acme/app/contents/a.md?ref=main",
    "repos/acme/app/contents/../x",
    "repos/acme/app/contents/a/%2e%2e/x",
    "repos/acme/app/contents/a/%2E%2E/x",
    "repos/acme/app/contents//a.md",
    "repos/acme/app/contents/./a.md",
    "repos/-acme/app/contents/a.md",
    "repos/ac me/app/contents/a.md",
    "repos/ac%2Fme/app/contents/a.md",
]


class TestIsAllowed:
    @pytest.mark.parametrize("endpoint", OK)
    def test_accepts_the_read_only_endpoints_the_skill_uses(self, endpoint):
        # Arrange / Act
        result = mod.is_allowed(endpoint)
        # Assert
        assert result is True

    def test_accepts_an_owner_with_an_underscore_after_the_first_character(self):
        # Arrange / Act
        result = mod.is_allowed("repos/acme_corp/app/contents/a.md")
        # Assert
        assert result is True

    @pytest.mark.parametrize("endpoint", BAD)
    def test_rejects_endpoints_outside_the_shapes_traversal_encoded_dots_and_a_bad_owner(self, endpoint):
        # Arrange / Act
        result = mod.is_allowed(endpoint)
        # Assert
        assert result is False

    def test_rejects_an_owner_that_starts_with_an_underscore(self):
        # Arrange / Act
        result = mod.is_allowed("repos/_o/app/contents/a.md")
        # Assert
        assert result is False

    def test_rejects_a_non_string_endpoint(self):
        # Arrange / Act
        result = mod.is_allowed(None)
        # Assert
        assert result is False


def harness(status=0, stdout="{}", stderr=""):
    out = {"calls": [], "writes": [], "errors": []}

    def run(args):
        out["calls"].append(list(args))
        return mod.Result(status, stdout, stderr)

    return out, mod.Deps(run, out["writes"].append, out["errors"].append)


class TestMain:
    def test_runs_gh_api_with_the_endpoint_alone_so_contents_stays_json(self):
        # Arrange
        out, deps = harness(0, "[]", "")
        # Act
        codes = [mod.main([OK[0]], deps), mod.main([OK[1]], deps)]
        # Assert
        assert codes == [0, 0]
        assert out["calls"] == [["api", OK[0]], ["api", OK[1]]]
        assert out["writes"] == ["[]", "[]"]

    def test_exits_1_with_the_first_stderr_line_when_gh_fails(self):
        # Arrange
        out, deps = harness(1, "", "\ngh: Not Found (HTTP 404)\nmore")
        # Act
        code = mod.main(["repos/acme/app/contents/.github/ISSUE_TEMPLATE/bug_report.md"], deps)
        # Assert
        assert code == 1
        assert out["errors"] == ["gh: Not Found (HTTP 404)"]
        assert out["writes"] == []

    def test_exits_1_with_a_fallback_message_when_gh_fails_with_no_stderr(self):
        # Arrange
        out, deps = harness(4, "", "")
        # Act
        code = mod.main(["user"], deps)
        # Assert
        assert code == 1
        assert out["errors"] == ["gh exited 4"]

    @pytest.mark.parametrize(
        "argv",
        [["users"], ["-X"], ["repos/acme/app/contents/../x"], ["repos/acme/app/contents/a/%2E%2E/x"]],
    )
    def test_exits_2_without_running_gh_for_a_disallowed_endpoint(self, argv):
        # Arrange
        out, deps = harness()
        # Act
        code = mod.main(argv, deps)
        # Assert
        assert code == 2
        assert out["calls"] == []
        assert out["errors"] == [mod.USAGE]

    @pytest.mark.parametrize("argv", [[OK[0], "-X", "DELETE"], [OK[0], OK[1]], []])
    def test_exits_2_without_running_gh_for_extra_or_missing_arguments(self, argv):
        # Arrange
        out, deps = harness()
        # Act
        code = mod.main(argv, deps)
        # Assert
        assert code == 2
        assert out["calls"] == []
