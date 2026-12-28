import json

import pytest
from support import load_script

mod = load_script("skills/review-gitlab-merge-request/scripts/glab_get.py")

SHA_A = "a" * 40
SHA_B = "b" * 40
OK = [
    "user",
    "projects/g%2Fp/repository/files/a%2Fb.js/raw?ref=abc123",
    "projects/g%2Fp/merge_requests/5/approvals",
    f"projects/g%2Fp/repository/compare?from={SHA_A}&to={SHA_B}",
    "projects/g%2Fp/merge_requests/5/discussions?per_page=100&page=2",
    f"projects/g%2Fp/repository/tree?path=.claude/rules&ref={SHA_A}&per_page=100&page=1",
]
BAD = [
    "projects/7/repository/tree",
    "projects/7/repository/tree?path=../x&ref=main",
    "projects/7/repository/tree?path=a b&ref=main",
    "users",
    "projects/7/merge_requests/5/discussions",
    "projects/7/merge_requests/5/discussions?per_page=100&page=2&x=1",
    "projects/7/merge_requests/5/discussions?page=2",
    "projects/7/merge_requests/5/discussions?per_page=100",
    "projects/7/merge_requests/5/discussions/abc?per_page=100",
    "projects/7/merge_requests/5/approvals/extra",
    "projects/7/merge_requests/5/approval_state",
    "projects/7/repository/compare?from=main&to=feature",
    f"projects/7/repository/compare?from={SHA_A}&to={SHA_B}&straight=true",
    f"projects/7/repository/compare?from={SHA_A}",
    "-X",
]
HOST = "gitlab.example.com"
EP = "projects/7/merge_requests/5/discussions?per_page=100"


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


class TestIsPagedAllowed:
    @pytest.mark.parametrize(
        "endpoint",
        [
            "projects/g%2Fp/merge_requests/5/discussions?per_page=100",
            "projects/7/merge_requests/12/discussions?per_page=100",
        ],
    )
    def test_accepts_the_discussions_list_with_per_page_100_and_no_page(self, endpoint):
        # Arrange / Act
        result = mod.is_paged_allowed(HOST, endpoint)
        # Assert
        assert result is True

    @pytest.mark.parametrize(
        "endpoint",
        [
            "projects/7/merge_requests/5/discussions?per_page=100&page=2",
            "projects/7/merge_requests/5/discussions?per_page=50",
            "projects/7/merge_requests/5/approvals",
            "projects/7/merge_requests/5/discussions?per_page=100&x=1",
        ],
    )
    def test_rejects_other_shapes(self, endpoint):
        # Arrange / Act
        result = mod.is_paged_allowed(HOST, endpoint)
        # Assert
        assert result is False

    def test_rejects_an_option_like_host(self):
        # Arrange / Act
        result = mod.is_paged_allowed("--x", EP)
        # Assert
        assert result is False


def pages_harness(pages):
    out = {"calls": [], "writes": [], "errors": []}

    def run(args):
        out["calls"].append(args[3])
        index = len(out["calls"]) - 1
        if index >= len(pages):
            return mod.Result(1, "", "404 Not Found")
        return mod.Result(0, json.dumps(pages[index]), "")

    return out, mod.Deps(run, out["writes"].append, out["errors"].append)


def full(n):
    return [{"id": f"{n}-{i}"} for i in range(100)]


class TestMainPages:
    def test_joins_pages_until_a_short_page_and_prints_one_array(self):
        # Arrange
        out, deps = pages_harness([full(1), full(2), [{"id": "last"}]])
        # Act
        code = mod.main([HOST, "--pages", EP], deps)
        # Assert
        assert (code, out["calls"], len(json.loads(out["writes"][0]))) == (
            0,
            [f"{EP}&page=1", f"{EP}&page=2", f"{EP}&page=3"],
            201,
        )

    def test_stops_after_one_short_page(self):
        # Arrange
        out, deps = pages_harness([[{"id": "a"}]])
        # Act
        code = mod.main([HOST, "--pages", EP], deps)
        # Assert
        assert (code, out["calls"]) == (0, [f"{EP}&page=1"])

    def test_exits_1_with_a_truncated_error_and_no_output_when_every_page_up_to_the_cap_is_full(self):
        # Arrange
        out, deps = pages_harness([full(i) for i in range(25)])
        # Act
        code = mod.main([HOST, "--pages", EP], deps)
        # Assert
        assert (code, len(out["calls"]), out["writes"], out["errors"]) == (
            1,
            20,
            [],
            ["truncated: more than 2000 discussions"],
        )

    def test_exits_1_with_the_first_stderr_line_when_a_page_fails_and_prints_nothing(self):
        # Arrange
        out, deps = pages_harness([full(1)])
        # Act
        code = mod.main([HOST, "--pages", EP], deps)
        # Assert
        assert (code, out["errors"], out["writes"]) == (1, ["404 Not Found"], [])

    @pytest.mark.parametrize("endpoint", ["projects/7/merge_requests/5/approvals", f"{EP}&page=2"])
    def test_exits_2_without_running_glab_for_a_disallowed_endpoint(self, endpoint):
        # Arrange
        out, deps = pages_harness([[]])
        # Act
        code = mod.main([HOST, "--pages", endpoint], deps)
        # Assert
        assert (code, out["calls"]) == (2, [])

    def test_raises_when_a_page_is_not_a_json_array(self):
        # Arrange
        out, deps = pages_harness([{"message": "x"}])
        # Act / Assert
        with pytest.raises(ValueError, match="page 1 is not a JSON array"):
            mod.main([HOST, "--pages", EP], deps)
        assert out["writes"] == []
