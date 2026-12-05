import pytest
from support import load_script

mod = load_script("skills/review-github-pull-request/scripts/gh_get.py")

SHA_A = "a" * 40
SHA_B = "b" * 40
OK = [
    "user",
    "repos/acme/app/issues/42/comments",
    f"repos/acme/app/contents/src/a.mjs?ref={SHA_A}",
    f"repos/acme/app/contents/.github/workflows/ci.yml?ref={SHA_A}",
    f"repos/acme/app/compare/{SHA_A}...{SHA_B}",
]
BAD = [
    "users",
    "-X",
    "repos/acme/app/issues/42/comments/extra",
    "repos/acme/app/issues/42/comments?per_page=100",
    "repos/acme/app/pulls/42",
    "repos/-acme/app/issues/42/comments",
    "repos/ac%2Fme/app/issues/42/comments",
    "repos/acme/app/contents/src/a.mjs",
    "repos/acme/app/contents/src/a.mjs?ref=main",
    f"repos/acme/app/contents/../x?ref={SHA_A}",
    f"repos/acme/app/contents/src/%2e%2e/x?ref={SHA_A}",
    f"repos/acme/app/contents/src/%2E%2E/x?ref={SHA_A}",
    f"repos/acme/app/contents/src//a.mjs?ref={SHA_A}",
    f"repos/acme/app/contents/./a.mjs?ref={SHA_A}",
    "repos/acme/app/compare/main...feature",
    f"repos/acme/app/compare/{SHA_A}....{SHA_B}",
    f"repos/acme/app/compare/{SHA_A}..{SHA_B}",
]


def harness(res=None):
    res = res or mod.Result(0, "{}", "")
    out = {"calls": [], "writes": [], "errors": []}

    def run(args):
        out["calls"].append(list(args))
        return res

    return out, mod.Deps(run, out["writes"].append, out["errors"].append)


class TestIsAllowed:
    @pytest.mark.parametrize(
        "endpoint", [*OK, "repos/jane_acme/app/issues/1/comments", "repos/acme/.github/issues/1/comments"]
    )
    def test_accepts_the_read_only_endpoints_the_skill_uses(self, endpoint):
        # Arrange / Act
        result = mod.is_allowed(endpoint)
        # Assert
        assert result is True

    @pytest.mark.parametrize("endpoint", [*BAD, "repos/_acme/app/issues/1/comments"])
    def test_rejects_endpoints_outside_the_allowed_shapes_traversal_encoded_dots_and_a_bad_owner(self, endpoint):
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
        out, deps = harness(mod.Result(0, '{"login":"me"}', ""))
        # Act
        code = mod.main([OK[0]], deps)
        # Assert
        assert (code, out["calls"], out["writes"]) == (0, [["api", "user"]], ['{"login":"me"}'])

    @pytest.mark.parametrize(
        ("endpoint", "flags"),
        [
            (OK[1], ["--paginate"]),
            (OK[2], ["-H", "Accept: application/vnd.github.raw"]),
            (OK[4], ["-H", "Accept: application/vnd.github.diff"]),
        ],
    )
    def test_adds_paginate_for_issue_comments_and_the_raw_and_diff_accept_headers(self, endpoint, flags):
        # Arrange
        out, deps = harness(mod.Result(0, "", ""))
        # Act
        code = mod.main([endpoint], deps)
        # Assert
        assert (code, out["calls"]) == (0, [["api", endpoint, *flags]])

    def test_exits_1_with_the_first_stderr_line_when_gh_fails(self):
        # Arrange
        out, deps = harness(mod.Result(1, "", "\ngh: Not Found (HTTP 404)\nmore"))
        # Act
        code = mod.main([f"repos/acme/app/contents/src/a.mjs?ref={SHA_A}"], deps)
        # Assert
        assert (code, out["errors"], out["writes"]) == (1, ["gh: Not Found (HTTP 404)"], [])

    @pytest.mark.parametrize(
        "argv",
        [
            ["users"],
            ["-X"],
            [f"repos/acme/app/contents/../x?ref={SHA_A}"],
            [f"repos/acme/app/contents/src/%2E%2E/x?ref={SHA_A}"],
        ],
    )
    def test_exits_2_without_running_gh_for_a_disallowed_endpoint(self, argv):
        # Arrange
        out, deps = harness()
        # Act
        code = mod.main(argv, deps)
        # Assert
        assert (code, out["calls"]) == (2, [])

    @pytest.mark.parametrize("argv", [[OK[0], "-X", "DELETE"], [OK[0], OK[1]], []])
    def test_exits_2_without_running_gh_for_extra_or_missing_arguments(self, argv):
        # Arrange
        out, deps = harness()
        # Act
        code = mod.main(argv, deps)
        # Assert
        assert (code, out["calls"]) == (2, [])


class TestMainGraphql:
    def test_runs_gh_api_graphql_with_the_fixed_query_and_typed_variables(self):
        # Arrange
        out, deps = harness()
        # Act
        code = mod.main(["graphql", "review-threads", "acme", "app.js", "42"], deps)
        # Assert
        query = f"query={mod.QUERIES['review-threads']}"
        assert (code, out["calls"], out["writes"]) == (
            0,
            [["api", "graphql", "-f", query, "-f", "o=acme", "-f", "r=app.js", "-F", "n=42"]],
            ["{}"],
        )

    @pytest.mark.parametrize(
        "argv",
        [
            ["graphql", "review-threads", "my-org", ".github", "1234567890"],
            ["graphql", "review-threads", "jane_acme", "app", "7"],
        ],
    )
    def test_accepts_a_ten_digit_number_an_owner_with_hyphens_and_an_underscore(self, argv):
        # Arrange
        out, deps = harness()
        # Act
        code = mod.main(argv, deps)
        # Assert
        assert (code, len(out["calls"])) == (0, 1)

    @pytest.mark.parametrize("name", ["constructor", "__proto__", "toString", "mutation", "resolve-thread"])
    def test_rejects_prototype_names_mutation_and_unknown_query_names_without_running_gh(self, name):
        # Arrange
        out, deps = harness()
        # Act
        code = mod.main(["graphql", name, "acme", "app", "1"], deps)
        # Assert
        assert (code, out["calls"]) == (2, [])

    @pytest.mark.parametrize(
        "argv",
        [
            ["graphql", "review-threads", "-acme", "app", "1"],
            ["graphql", "review-threads", "ac me", "app", "1"],
            ["graphql", "review-threads", "acme", "a b", "1"],
            ["graphql", "review-threads", "acme", "..", "1"],
            ["graphql", "review-threads", "acme", ".", "1"],
            ["graphql", "review-threads", "acme", "app", "0"],
            ["graphql", "review-threads", "acme", "app", "1e3"],
            ["graphql", "review-threads", "acme", "app", "12345678901"],
            ["graphql", "review-threads", "acme", "app", "@file"],
            ["graphql", "review-threads", "acme", "app", "1", "Y3Vyc29y"],
            ["graphql", "review-threads", "acme", "app"],
            ["graphql"],
        ],
    )
    def test_rejects_a_bad_owner_repo_or_number_and_extra_or_missing_arguments_without_running_gh(self, argv):
        # Arrange
        out, deps = harness()
        # Act
        code = mod.main(argv, deps)
        # Assert
        assert (code, out["calls"]) == (2, [])

    def test_exits_1_with_the_first_stderr_line_when_gh_fails(self):
        # Arrange
        out, deps = harness(mod.Result(1, "", "gh: boom\n"))
        # Act
        code = mod.main(["graphql", "review-threads", "acme", "app", "1"], deps)
        # Assert
        assert (code, out["errors"], out["writes"]) == (1, ["gh: boom"], [])

    def test_every_query_is_a_read_query_in_a_read_only_mapping(self):
        # Arrange
        queries = list(mod.QUERIES.values())
        # Act
        with pytest.raises(TypeError):
            mod.QUERIES["x"] = "mutation{}"
        # Assert
        assert queries
        assert all(q.startswith("query(") for q in queries)
