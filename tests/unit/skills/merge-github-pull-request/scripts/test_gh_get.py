import pytest
from support import load_script

mod = load_script("skills/merge-github-pull-request/scripts/gh_get.py")

PARENTS = ".parents | length"
SHA = "9f3c2ab41d7e08a5c6b1f2e3d4a5b6c7d8e9f012"
BRANCH = "repos/acme/app/branches/main"
FILES = "repos/acme/app/pulls/12/files?per_page=100"
OWNERS = f"repos/acme/app/contents/.github/CODEOWNERS?ref={SHA}"


class TestIsAllowed:
    @pytest.mark.parametrize(
        ("endpoint", "jq"),
        [
            ("user", ".login"),
            ("repos/acme/app/rules/branches/main", None),
            (f"repos/acme/app/commits/{SHA}", PARENTS),
            ("repos/acme/app/commits/9f3c2ab", PARENTS),
            ("repos/acme/app/branches/main", None),
            (FILES, mod.CHANGED_PATHS_JQ),
            (OWNERS, None),
            (f"repos/acme/app/contents/docs/review-owners.md?ref={SHA}", None),
            (f"repos/acme/app/contents/.claude/rules/git.md?ref={SHA}", None),
        ],
    )
    def test_accepts_each_endpoint_with_its_one_filter(self, endpoint, jq):
        # Arrange / Act
        result = mod.is_allowed(endpoint, jq)
        # Assert
        assert result is True

    @pytest.mark.parametrize(
        "endpoint",
        ["repos/acme/app/branches/feat/x-1.2+3", "repos/acme_corp/app.js/rules/branches/release/1.x"],
    )
    def test_accepts_a_ref_with_slashes_dots_and_a_plus_and_an_owner_with_an_underscore(self, endpoint):
        # Arrange / Act
        result = mod.is_allowed(endpoint, None)
        # Assert
        assert result is True

    @pytest.mark.parametrize(
        ("endpoint", "jq"),
        [
            ("user", None),
            ("user", ".email"),
            ("repos/acme/app/rules/branches/main", "."),
            ("repos/acme/app/branches/main", ".name"),
            (f"repos/acme/app/commits/{SHA}", None),
            (f"repos/acme/app/commits/{SHA}", ".parents"),
            (FILES, None),
            (OWNERS, "."),
        ],
    )
    def test_rejects_a_mismatched_missing_or_extra_filter(self, endpoint, jq):
        # Arrange / Act
        result = mod.is_allowed(endpoint, jq)
        # Assert
        assert result is False

    @pytest.mark.parametrize(
        "endpoint",
        [
            "user/emails",
            "repos/acme/app/rules/branches/",
            "repos/acme/app/rules/branches//x",
            "repos/acme/app/branches/../x",
            "repos/acme/app/branches/a/%2e%2e/x",
            "repos/acme/app/branches/a/%2E/x",
            "repos/acme/app/branches/a/./x",
            "repos/acme/app/branches/-x",
            "repos/acme/app/branches/a?x=1",
            "repos/acme/app/merges",
            f"repos/acme/app/commits/{SHA}0",
            "repos/acme/app/commits/abc123",
            "repos/acme/app/commits/main",
            "repos/-acme/app/branches/main",
            "repos/ac me/app/branches/main",
            "repos/ac%2Fme/app/branches/main",
            "repos/acme/app/pulls/12/files",
            "repos/acme/app/pulls/0/files?per_page=100",
            f"repos/acme/app/contents/.env?ref={SHA}",
            f"repos/acme/app/contents/.claude/settings.json?ref={SHA}",
            "repos/acme/app/contents/CODEOWNERS?ref=main",
        ],
    )
    def test_rejects_endpoints_outside_the_shapes_traversal_encoded_dots_and_a_bad_owner_or_sha(self, endpoint):
        # Arrange / Act
        result = [mod.is_allowed(endpoint, jq) for jq in (None, PARENTS, ".login")]
        # Assert
        assert result == [False, False, False]

    def test_rejects_a_non_string_endpoint(self):
        # Arrange / Act
        result = mod.is_allowed(None, None)
        # Assert
        assert result is False


class TestFlagsOf:
    @pytest.mark.parametrize(
        ("endpoint", "jq", "expected"),
        [(BRANCH, None, ()), (FILES, mod.CHANGED_PATHS_JQ, ("--paginate",)), (OWNERS, None, mod.RAW)],
    )
    def test_returns_the_fixed_flags_of_the_shape(self, endpoint, jq, expected):
        # Arrange / Act
        result = mod.flags_of(endpoint, jq)
        # Assert
        assert result == expected

    @pytest.mark.parametrize(("endpoint", "jq"), [(FILES, "."), ("user/emails", None)])
    def test_returns_none_outside_the_shapes(self, endpoint, jq):
        # Arrange / Act
        result = mod.flags_of(endpoint, jq)
        # Assert
        assert result is None


class TestThreadsArgs:
    @pytest.mark.parametrize("repo", ["app", "app.js"])
    def test_builds_the_fixed_read_only_query(self, repo):
        # Arrange / Act
        result = mod.threads_args(["review-threads", "acme", repo, "12"])
        # Assert
        assert result[:4] == ["api", "graphql", "-f", f"query={mod.THREADS_QUERY}"]
        assert result[4:] == ["-f", "o=acme", "-f", f"r={repo}", "-F", "n=12"]
        assert "mutation" not in mod.THREADS_QUERY

    @pytest.mark.parametrize(
        "args",
        [
            [],
            ["review-threads", "acme", "app"],
            ["other", "acme", "app", "12"],
            ["review-threads", "-acme", "app", "12"],
            ["review-threads", "acme", "..", "12"],
            ["review-threads", "acme", "app", "0"],
            ["review-threads", "acme", "app", "@x"],
        ],
    )
    def test_rejects_an_unknown_query_or_a_bad_value(self, args):
        # Arrange / Act
        result = mod.threads_args(args)
        # Assert
        assert result is None


def harness(status=0, stdout="{}", stderr=""):
    out = {"calls": [], "writes": [], "errors": []}

    def run(args):
        out["calls"].append(list(args))
        return mod.Result(status, stdout, stderr)

    return out, mod.Deps(run, out["writes"].append, out["errors"].append)


class TestMain:
    def test_runs_gh_api_with_the_endpoint_alone_or_with_the_one_jq_filter_and_prints_the_body(self):
        # Arrange
        out, deps = harness(0, "ok", "")
        commit = f"repos/acme/app/commits/{SHA}"
        # Act
        codes = [
            mod.main([BRANCH], deps),
            mod.main(["user", "--jq", ".login"], deps),
            mod.main([commit, "--jq", PARENTS], deps),
        ]
        # Assert
        assert codes == [0, 0, 0]
        assert out["calls"] == [["api", BRANCH], ["api", "user", "--jq", ".login"], ["api", commit, "--jq", PARENTS]]
        assert out["writes"] == ["ok", "ok", "ok"]

    def test_exits_1_with_the_first_stderr_line_when_gh_fails_so_a_404_stays_visible(self):
        # Arrange
        out, deps = harness(1, "", "\ngh: Not Found (HTTP 404)\nmore")
        # Act
        code = mod.main(["repos/acme/app/branches/gone"], deps)
        # Assert
        assert code == 1
        assert out["errors"] == ["gh: Not Found (HTTP 404)"]
        assert out["writes"] == []

    def test_exits_1_with_a_fallback_message_when_gh_fails_with_no_stderr(self):
        # Arrange
        out, deps = harness(4, "", "")
        # Act
        code = mod.main(["user", "--jq", ".login"], deps)
        # Assert
        assert code == 1
        assert out["errors"] == ["gh exited 4"]
        assert out["writes"] == []

    @pytest.mark.parametrize(
        "argv",
        [["user"], [BRANCH, "--jq", ".name"], ["repos/acme/app/branches/../x"], ["-X"]],
    )
    def test_exits_2_without_running_gh_for_a_disallowed_endpoint_or_filter_pair(self, argv):
        # Arrange
        out, deps = harness()
        # Act
        code = mod.main(argv, deps)
        # Assert
        assert code == 2
        assert out["calls"] == []
        assert out["errors"] == [mod.USAGE]

    @pytest.mark.parametrize(
        "argv",
        [
            [BRANCH, "-X", "DELETE"],
            [BRANCH, "-f", "a=b"],
            [BRANCH, "--method", "PUT"],
            [BRANCH, "--input", "x"],
            ["user", "--jq", ".login", "-X", "PUT"],
            ["user", "--jq"],
            [],
        ],
    )
    def test_exits_2_without_running_gh_for_extra_missing_or_flag_arguments(self, argv):
        # Arrange
        out, deps = harness()
        # Act
        code = mod.main(argv, deps)
        # Assert
        assert code == 2
        assert out["calls"] == []

    def test_adds_the_fixed_flags_and_runs_the_threads_query(self):
        # Arrange
        out, deps = harness(0, "ok", "")
        threads = ["review-threads", "acme", "app", "12"]
        # Act
        codes = [
            mod.main([FILES, "--jq", mod.CHANGED_PATHS_JQ], deps),
            mod.main([OWNERS], deps),
            mod.main(["graphql", *threads], deps),
        ]
        # Assert
        assert codes == [0, 0, 0]
        assert out["calls"] == [
            ["api", FILES, "--paginate", "--jq", mod.CHANGED_PATHS_JQ],
            ["api", OWNERS, *mod.RAW],
            mod.threads_args(threads),
        ]

    def test_exits_2_without_running_gh_for_a_bad_graphql_call(self):
        # Arrange
        out, deps = harness()
        # Act
        code = mod.main(["graphql", "query{viewer{login}}"], deps)
        # Assert
        assert code == 2
        assert out["calls"] == []
        assert out["errors"] == [mod.USAGE]
