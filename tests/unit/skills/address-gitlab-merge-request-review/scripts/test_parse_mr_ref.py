import json

import pytest
from support import load_script

mod = load_script("skills/address-gitlab-merge-request-review/scripts/parse_mr_ref.py")

REMOTE = "git@gitlab.example.com:team/app.git"


class TestParseRemote:
    @pytest.mark.parametrize(
        ("remote", "expected"),
        [
            ("git@gitlab.example.com:a/b/c.git", {"ok": True, "host": "gitlab.example.com", "project": "a/b/c"}),
            ("ssh://git@gl.io:2222/g/s/p.git", {"ok": True, "host": "gl.io", "project": "g/s/p"}),
            ("https://token@gl.io:8443/g/p/", {"ok": True, "host": "gl.io", "project": "g/p"}),
        ],
    )
    def test_parses_scp_like_ssh_and_https_remotes_and_keeps_nested_groups(self, remote, expected):
        # Arrange / Act
        result = mod.parse_remote(remote)
        # Assert
        assert result == expected

    @pytest.mark.parametrize(
        "remote", ["git@github.com:o/r.git", "https://github.com/o/r", "nonsense", "ftp://gl.io/a/b", None]
    )
    def test_rejects_a_github_remote_and_an_unparsable_one(self, remote):
        # Arrange / Act
        result = mod.parse_remote(remote)
        # Assert
        assert result["ok"] is False


class TestParseMrRef:
    def test_parses_a_url_with_nested_groups_a_self_hosted_host_and_a_trailing_path(self):
        # Arrange
        ref = "https://gl.example.com:8443/a/b/c/-/merge_requests/12/diffs"
        # Act
        result = mod.parse_mr_ref(ref)
        # Assert
        assert result == {"ok": True, "host": "gl.example.com", "project": "a/b/c", "iid": 12}

    @pytest.mark.parametrize(
        ("ref", "expected"),
        [
            ("!7", {"ok": True, "host": "gitlab.example.com", "project": "team/app", "iid": 7}),
            ("9", {"ok": True, "host": "gitlab.example.com", "project": "team/app", "iid": 9}),
            ("other/proj!3", {"ok": True, "host": "gitlab.example.com", "project": "other/proj", "iid": 3}),
        ],
    )
    def test_parses_bang_iid_a_bare_iid_and_project_bang_iid_against_the_remote(self, ref, expected):
        # Arrange / Act
        result = mod.parse_mr_ref(ref, REMOTE)
        # Assert
        assert result == expected

    @pytest.mark.parametrize(("ref", "remote"), [("!7", None), ("7", "git@github.com:o/r.git")])
    def test_needs_a_gitlab_remote_for_a_short_reference(self, ref, remote):
        # Arrange / Act
        result = mod.parse_mr_ref(ref, remote)
        # Assert
        assert result["ok"] is False

    @pytest.mark.parametrize(
        "ref",
        [
            "",
            "abc",
            "https://github.com/o/r/-/merge_requests/1",
            "https://gl.com/a/../-/merge_requests/1",
            "0",
            "https://gl.com/a/-/merge_requests/x",
        ],
    )
    def test_rejects_empty_unknown_github_traversal_and_zero_iid_references(self, ref):
        # Arrange / Act
        result = mod.parse_mr_ref(ref, REMOTE)
        # Assert
        assert result["ok"] is False


def run(argv):
    out, errs = [], []
    code = mod.main(argv, mod.Deps(out.append, errs.append))
    return code, out, errs


class TestMain:
    def test_prints_the_parsed_json_and_exits_0(self):
        # Arrange / Act
        code, out, _errs = run(["!4", "--remote", REMOTE])
        # Assert
        assert (code, json.loads(out[0])) == (0, {"host": "gitlab.example.com", "project": "team/app", "iid": 4})

    def test_prints_the_error_and_exits_1_on_a_bad_ref(self):
        # Arrange / Act
        code, out, _errs = run(["nope"])
        # Assert
        assert (code, bool(json.loads(out[0])["error"])) == (1, True)

    @pytest.mark.parametrize("argv", [[], ["--remote", REMOTE], ["--bogus"]])
    def test_exits_2_with_usage_without_a_reference(self, argv):
        # Arrange / Act
        code, out, errs = run(argv)
        # Assert
        assert (code, out, "usage" in errs[0]) == (2, [], True)
