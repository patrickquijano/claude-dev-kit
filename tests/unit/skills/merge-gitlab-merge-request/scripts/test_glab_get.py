import json

import pytest
from support import load_script

mod = load_script("skills/merge-gitlab-merge-request/scripts/glab_get.py")

SHA = "9f3c2ab41d7e08a5c6b1f2e3d4a5b6c7d8e9f012"
OK = [
    "projects/g%2Fp",
    "projects/7/repository/branches/feat%2Fx",
    "projects/7/merge_requests/5/approvals",
    "projects/7/merge_requests/5/approval_state",
    "projects/7/merge_requests/5/versions",
    f"projects/7/repository/files/CODEOWNERS/raw?ref={SHA}",
    f"projects/7/repository/files/docs%2Freview-owners.md/raw?ref={SHA}",
    f"projects/7/repository/files/.claude%2Frules%2Fgit.md/raw?ref={SHA}",
]
PAGED = ["projects/7/merge_requests/5/discussions?per_page=100", "projects/g%2Fp/merge_requests/5/diffs?per_page=100"]
BAD = [
    "projects/7/merge_requests/5/merge",
    "projects/7/repository/commits/main",
    "projects/7/merge_requests/5/approve",
    "projects/7/repository/files/CODEOWNERS/raw?ref=main",
    f"projects/7/repository/files/.env/raw?ref={SHA}",
    PAGED[0],
]
HOST = "gitlab.example.com"


class TestIsAllowed:
    @pytest.mark.parametrize("endpoint", OK)
    def test_accepts_the_read_only_endpoints_the_skill_uses(self, endpoint):
        # Arrange / Act
        result = mod.is_allowed(HOST, endpoint)
        # Assert
        assert result is True

    @pytest.mark.parametrize("endpoint", PAGED)
    def test_accepts_the_list_endpoints_only_when_paged(self, endpoint):
        # Arrange / Act
        results = [mod.is_allowed(HOST, endpoint, paged=True), mod.is_allowed(HOST, endpoint)]
        # Assert
        assert results == [True, False]

    @pytest.mark.parametrize(
        "endpoint", [OK[0], f"{PAGED[0]}&page=2", "projects/7/merge_requests/5/notes?per_page=100"]
    )
    def test_rejects_any_other_endpoint_when_paged(self, endpoint):
        # Arrange / Act
        result = mod.is_allowed(HOST, endpoint, paged=True)
        # Assert
        assert result is False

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

    def test_exits_1_with_the_first_stderr_line_when_glab_fails(self):
        # Arrange
        out, deps = harness(1, "", "\n403 Forbidden\nmore")
        # Act
        code = mod.main([HOST, OK[0]], deps)
        # Assert
        assert code == 1
        assert out["errors"] == ["403 Forbidden"]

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


class TestPages:
    def run_pages(self, bodies):
        calls, writes, errors = [], [], []

        def run(args):
            calls.append(args[-1])
            return mod.Result(0, bodies[min(len(calls), len(bodies)) - 1], "")

        code = mod.main([HOST, "--pages", PAGED[0]], mod.Deps(run, writes.append, errors.append))
        return code, calls, writes, errors

    def test_joins_pages_until_one_is_not_full(self):
        # Arrange
        bodies = [json.dumps([1] * 100), "[2]"]
        # Act
        code, calls, writes, _ = self.run_pages(bodies)
        # Assert
        assert code == 0
        assert calls == [f"{PAGED[0]}&page=1", f"{PAGED[0]}&page=2"]
        assert json.loads(writes[0]) == [1] * 100 + [2]

    def test_prints_an_empty_list_for_no_entries(self):
        # Arrange / Act
        code, calls, writes, _ = self.run_pages(["[]"])
        # Assert
        assert (code, len(calls), writes) == (0, 1, ["[]"])

    def test_exits_1_with_no_output_when_the_list_is_still_full_at_the_cap(self):
        # Arrange / Act
        code, calls, writes, errors = self.run_pages([json.dumps([1] * 100)])
        # Assert
        assert (code, len(calls), writes) == (1, mod.MAX_PAGES, [])
        assert errors[0].startswith("truncated:")

    def test_exits_1_with_no_output_when_a_page_fails(self):
        # Arrange
        out, deps = harness(1, "", "403 Forbidden")
        # Act
        code = mod.main([HOST, "--pages", PAGED[0]], deps)
        # Assert
        assert (code, out["writes"], out["errors"]) == (1, [], ["403 Forbidden"])

    def test_raises_on_a_page_that_is_not_an_array(self):
        # Arrange / Act / Assert
        with pytest.raises(ValueError, match="not a JSON array"):
            self.run_pages(["{}"])
