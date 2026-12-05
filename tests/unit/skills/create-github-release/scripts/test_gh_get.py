import pytest
from support import load_script

mod = load_script("skills/create-github-release/scripts/gh_get.py")

OK = [
    "repos/acme/app/compare/v1.2.3...main",
    "repos/acme/app/contents/CHANGELOG.md?ref=main",
    "repos/acme/app/contents/.github/workflows?ref=release/1.x",
    "repos/acme/app/immutable-releases",
    "repos/acme/app/releases/tags/v1.2.3",
    "repos/acme/app/releases/12345",
    "repos/acme/app/releases?per_page=30",
]
BAD = [
    "user",
    "-X",
    "repos/acme/app/releases",
    "repos/acme/app/releases/latest",
    "repos/acme/app/releases/tags/-v1",
    "repos/acme/app/releases/12345/assets",
    "repos/acme/app/releases?per_page=30&page=2",
    "repos/acme/app/contents/CHANGELOG.md",
    "repos/acme/app/contents/../x?ref=main",
    "repos/acme/app/contents/a/%2e%2e/x?ref=main",
    "repos/acme/app/contents/a/%2E%2E/x?ref=main",
    "repos/acme/app/contents/a.md?ref=a..b",
    "repos/acme/app/contents/./a.md?ref=main",
    "repos/acme/app/compare/v1....main",
    "repos/acme/app/compare/v1..main",
    "repos/acme/app/compare/main",
    "repos/-acme/app/immutable-releases",
    "repos/ac me/app/immutable-releases",
    "repos/ac%2Fme/app/immutable-releases",
]


class TestIsAllowed:
    @pytest.mark.parametrize("endpoint", OK)
    def test_accepts_the_read_only_endpoints_the_skill_uses(self, endpoint):
        # Arrange / Act
        result = mod.is_allowed(endpoint)
        # Assert
        assert result is True

    @pytest.mark.parametrize(
        "endpoint",
        ["repos/acme/app/releases/tags/rel/1.0.0-rc.1", "repos/acme/app/compare/v1.0.0...feat/x-1"],
    )
    def test_accepts_a_tag_and_a_ref_that_hold_dots_and_slashes(self, endpoint):
        # Arrange / Act
        result = mod.is_allowed(endpoint)
        # Assert
        assert result is True

    @pytest.mark.parametrize(
        "endpoint",
        [
            "repos/acme/app/releases/tags/v1.0.0+build.5",
            "repos/acme/app/compare/v1.0.0+1...main",
            "repos/acme/app/contents/a+b.md?ref=main",
            "repos/acme_corp/app/immutable-releases",
        ],
    )
    def test_accepts_a_tag_or_ref_with_a_plus_and_an_owner_with_an_underscore(self, endpoint):
        # Arrange / Act
        result = mod.is_allowed(endpoint)
        # Assert
        assert result is True

    @pytest.mark.parametrize(
        "endpoint",
        ["repos/acme/app/contents/a.md?ref=v1+2", "repos/acme/app/contents/a.md?ref=main+x"],
    )
    def test_rejects_a_plus_in_the_contents_ref_value(self, endpoint):
        # Arrange / Act
        result = mod.is_allowed(endpoint)
        # Assert
        assert result is False

    @pytest.mark.parametrize("endpoint", ["repos/_acme/app/immutable-releases", "repos/_/app/releases/12345"])
    def test_rejects_an_owner_that_starts_with_an_underscore(self, endpoint):
        # Arrange / Act
        result = mod.is_allowed(endpoint)
        # Assert
        assert result is False

    @pytest.mark.parametrize("endpoint", BAD)
    def test_rejects_endpoints_outside_the_shapes_traversal_encoded_dots_and_a_bad_owner(self, endpoint):
        # Arrange / Act
        result = mod.is_allowed(endpoint)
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
    def test_runs_gh_api_with_the_endpoint_alone_and_prints_the_body(self):
        # Arrange
        out, deps = harness(0, '{"enabled":true}', "")
        # Act
        codes = [mod.main([OK[3]], deps), mod.main([OK[0]], deps)]
        # Assert
        assert codes == [0, 0]
        assert out["calls"] == [["api", OK[3]], ["api", OK[0]]]
        assert out["writes"] == ['{"enabled":true}', '{"enabled":true}']

    def test_exits_1_with_the_first_stderr_line_when_gh_fails(self):
        # Arrange
        out, deps = harness(1, "", "\ngh: Not Found (HTTP 404)\nmore")
        # Act
        code = mod.main(["repos/acme/app/contents/CHANGELOG.md?ref=main"], deps)
        # Assert
        assert code == 1
        assert out["errors"] == ["gh: Not Found (HTTP 404)"]
        assert out["writes"] == []

    def test_exits_1_with_a_fallback_message_when_gh_fails_with_no_stderr(self):
        # Arrange
        out, deps = harness(4, "", "")
        # Act
        code = mod.main([OK[3]], deps)
        # Assert
        assert code == 1
        assert out["errors"] == ["gh exited 4"]

    @pytest.mark.parametrize(
        "argv",
        [
            ["user"],
            ["-X"],
            ["repos/acme/app/contents/../x?ref=main"],
            ["repos/acme/app/contents/a/%2E%2E/x?ref=main"],
        ],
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

    @pytest.mark.parametrize("argv", [[OK[3], "-X", "DELETE"], [OK[3], OK[4]], []])
    def test_exits_2_without_running_gh_for_extra_or_missing_arguments(self, argv):
        # Arrange
        out, deps = harness()
        # Act
        code = mod.main(argv, deps)
        # Assert
        assert code == 2
        assert out["calls"] == []
