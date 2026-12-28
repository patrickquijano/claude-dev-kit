import pytest
from support import load_script

mod = load_script("skills/address-github-pull-request-review/scripts/gh_get.py")

BAD = [
    "users",
    "-X",
    "user/emails",
    "user?per_page=1",
    "repos/acme/app/issues/42/comments",
    "repos/acme/../user",
    "%2e%2e/user",
    "%2E%2E/user",
    "graphql",
]


def harness(res=None):
    res = res or mod.Result(0, "{}", "")
    out = {"calls": [], "writes": [], "errors": []}

    def run(args):
        out["calls"].append(list(args))
        return res

    return out, mod.Deps(run, out["writes"].append, out["errors"].append)


class TestIsAllowed:
    def test_accepts_the_user_endpoint(self):
        # Arrange / Act
        result = mod.is_allowed("user")
        # Assert
        assert result is True

    @pytest.mark.parametrize("endpoint", ["User", " user", "user "])
    def test_rejects_a_differently_cased_or_padded_user_endpoint(self, endpoint):
        # Arrange / Act
        result = mod.is_allowed(endpoint)
        # Assert
        assert result is False

    @pytest.mark.parametrize("endpoint", BAD)
    def test_rejects_other_endpoints_graphql_traversal_and_encoded_dots_including_uppercase(self, endpoint):
        # Arrange / Act
        result = mod.is_allowed(endpoint)
        # Assert
        assert result is False


class TestMain:
    def test_runs_gh_api_with_the_endpoint_alone_and_prints_the_body(self):
        # Arrange
        out, deps = harness(mod.Result(0, '{"login":"me"}', ""))
        # Act
        code = mod.main(["user"], deps)
        # Assert
        assert (code, out["calls"], out["writes"]) == (0, [["api", "user"]], ['{"login":"me"}'])

    def test_exits_1_with_the_first_stderr_line_when_gh_fails(self):
        # Arrange
        out, deps = harness(mod.Result(1, "", "\ngh: HTTP 401\nmore"))
        # Act
        code = mod.main(["user"], deps)
        # Assert
        assert (code, out["errors"], out["writes"]) == (1, ["gh: HTTP 401"], [])

    @pytest.mark.parametrize("argv", [["users"], ["-X"], ["graphql"]])
    def test_exits_2_without_running_gh_for_a_disallowed_endpoint(self, argv):
        # Arrange
        out, deps = harness()
        # Act
        code = mod.main(argv, deps)
        # Assert
        assert (code, out["calls"]) == (2, [])

    @pytest.mark.parametrize("argv", [["user", "-X", "DELETE"], ["user", "user"], []])
    def test_exits_2_without_running_gh_for_extra_or_missing_arguments(self, argv):
        # Arrange
        out, deps = harness()
        # Act
        code = mod.main(argv, deps)
        # Assert
        assert (code, out["calls"], len(out["errors"])) == (2, [], 1)


class TestGraphqlMode:
    def test_runs_the_exact_argv_for_review_threads_without_a_cursor(self):
        # Arrange
        out, deps = harness()
        # Act
        code = mod.main(["graphql", "review-threads", "acme", "my.app", "42"], deps)
        # Assert
        assert (code, out["calls"]) == (
            0,
            [
                [
                    "api",
                    "graphql",
                    "-f",
                    f"query={mod.QUERIES['review-threads']}",
                    "-f",
                    "o=acme",
                    "-f",
                    "r=my.app",
                    "-F",
                    "n=42",
                ]
            ],
        )

    def test_accepts_an_owner_with_an_underscore_after_the_first_character(self):
        # Arrange
        out, deps = harness()
        # Act
        code = mod.main(["graphql", "pr-files", "acme_corp", "app", "7"], deps)
        # Assert
        assert (code, "o=acme_corp" in out["calls"][0]) == (0, True)

    def test_rejects_an_owner_that_starts_with_an_underscore_with_no_run(self):
        # Arrange
        out, deps = harness()
        # Act
        code = mod.main(["graphql", "pr-files", "_o", "app", "7"], deps)
        # Assert
        assert (code, out["calls"]) == (2, [])

    def test_adds_the_cursor_as_f_c_for_pr_files(self):
        # Arrange
        out, deps = harness()
        # Act
        code = mod.main(["graphql", "pr-files", "acme", "app", "7", "Y3Vyc29yOnYyOpHOAB=="], deps)
        # Assert
        assert (code, out["calls"][0][-2:], out["calls"][0][3]) == (
            0,
            ["-f", "c=Y3Vyc29yOnYyOpHOAB=="],
            f"query={mod.QUERIES['pr-files']}",
        )

    def test_exits_1_with_the_first_stderr_line_when_gh_fails(self):
        # Arrange
        out, deps = harness(mod.Result(1, "", "gh: HTTP 502\nmore"))
        # Act
        code = mod.main(["graphql", "pr-files", "acme", "app", "7"], deps)
        # Assert
        assert (code, out["errors"], out["writes"]) == (1, ["gh: HTTP 502"], [])

    @pytest.mark.parametrize("name", ["constructor", "__proto__", "toString", "mutation", "thread-reply", ""])
    def test_rejects_prototype_names_mutation_and_unknown_query_names_with_no_run(self, name):
        # Arrange
        out, deps = harness()
        # Act
        code = mod.main(["graphql", name, "acme", "app", "1"], deps)
        # Assert
        assert (code, out["calls"]) == (2, [])

    @pytest.mark.parametrize(
        "bad",
        [
            ["pr-files", "-bad", "app", "1"],
            ["pr-files", "a b", "app", "1"],
            ["pr-files", "acme", "a b", "1"],
            ["pr-files", "acme", "..", "1"],
            ["pr-files", "acme", "app", "0"],
            ["pr-files", "acme", "app", "1e3"],
            ["pr-files", "acme", "app", "12345678901"],
            ["pr-files", "acme", "app", "@file"],
            ["pr-files", "acme", "app", "1", "bad cursor!"],
            ["pr-files", "acme", "app", "1", "a" * 201],
            ["pr-files", "acme", "app", "1", "abc", "extra"],
            ["pr-files", "acme", "app"],
            ["pr-files"],
        ],
    )
    def test_rejects_a_bad_owner_repo_number_cursor_file_argument_and_extra_args_with_no_run(self, bad):
        # Arrange
        out, deps = harness()
        # Act
        code = mod.main(["graphql", *bad], deps)
        # Assert
        assert (code, out["calls"]) == (2, [])

    def test_every_query_is_a_read_only_query_in_a_read_only_mapping(self):
        # Arrange
        texts = list(mod.QUERIES.values())
        # Act
        with pytest.raises(TypeError):
            mod.QUERIES["x"] = "mutation{}"
        # Assert
        assert texts
        assert all(q.startswith("query(") for q in texts)


class TestGraphqlArgs:
    def test_returns_none_for_a_missing_name(self):
        # Arrange / Act
        result = mod.graphql_args([])
        # Assert
        assert result is None

    def test_builds_the_argv_without_a_cursor(self):
        # Arrange / Act
        argv = mod.graphql_args(["pr-files", "acme", "app", "7"])
        # Assert
        assert argv == [
            "api",
            "graphql",
            "-f",
            f"query={mod.QUERIES['pr-files']}",
            "-f",
            "o=acme",
            "-f",
            "r=app",
            "-F",
            "n=7",
        ]

    def test_appends_the_cursor_as_f_c(self):
        # Arrange / Act
        argv = mod.graphql_args(["review-threads", "acme", "app", "7", "Y3Vyc29y"])
        # Assert
        assert (argv[-2:], argv[3]) == (["-f", "c=Y3Vyc29y"], f"query={mod.QUERIES['review-threads']}")

    @pytest.mark.parametrize(
        "args",
        [
            ["pr-files", "-bad", "app", "7"],
            ["mutation", "acme", "app", "7"],
            ["pr-files", "acme", "app", "7", "abc", "extra"],
        ],
    )
    def test_rejects_a_bad_owner_an_unknown_query_name_and_extra_args(self, args):
        # Arrange / Act
        argv = mod.graphql_args(args)
        # Assert
        assert argv is None


class TestReviewThreadsQuery:
    def test_asks_for_the_newest_comment_of_each_thread(self):
        # Arrange / Act
        query = mod.QUERIES["review-threads"]
        # Assert
        assert "lastComment: comments(last:1){nodes{databaseId author{login} authorAssociation body" in query

    def test_reports_when_a_thread_holds_more_than_the_first_twenty_comments(self):
        # Arrange / Act
        query = mod.QUERIES["review-threads"]
        # Assert
        assert "comments(first:20){pageInfo{hasNextPage} nodes{" in query
