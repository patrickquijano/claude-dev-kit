import json

import pytest
from support import load_script

mod = load_script("skills/address-github-pull-request-review/scripts/parse_pr_ref.py")

REMOTE = "git@github.com:team/app.git"


class TestParseRemote:
    @pytest.mark.parametrize(
        ("remote", "expected"),
        [
            ("git@github.com:a/b.git", {"ok": True, "owner": "a", "repo": "b"}),
            ("ssh://git@github.com/g/p.git", {"ok": True, "owner": "g", "repo": "p"}),
            ("https://github.com/o/r/", {"ok": True, "owner": "o", "repo": "r"}),
        ],
    )
    def test_parses_scp_like_ssh_and_https_github_remotes(self, remote, expected):
        # Arrange / Act
        result = mod.parse_remote(remote)
        # Assert
        assert result == expected

    @pytest.mark.parametrize("remote", ["git@gitlab.com:o/r.git", "https://gitlab.com/o/r", "nonsense", None])
    def test_rejects_a_gitlab_remote_and_an_unparsable_one(self, remote):
        # Arrange / Act
        result = mod.parse_remote(remote)
        # Assert
        assert result["ok"] is False


class TestParsePrRef:
    def test_parses_a_pr_url_with_a_trailing_slash(self):
        # Arrange / Act
        result = mod.parse_pr_ref("https://github.com/o/r/pull/12/")
        # Assert
        assert result == {"ok": True, "owner": "o", "repo": "r", "number": 12}

    @pytest.mark.parametrize(
        ("ref", "expected"),
        [
            ("x/y#3", {"ok": True, "owner": "x", "repo": "y", "number": 3}),
            ("9", {"ok": True, "owner": "team", "repo": "app", "number": 9}),
        ],
    )
    def test_parses_owner_repo_n_and_a_bare_number_against_the_remote(self, ref, expected):
        # Arrange / Act
        result = mod.parse_pr_ref(ref, REMOTE)
        # Assert
        assert result == expected

    @pytest.mark.parametrize("ref", ["https://github.com/dana_acme/app/pull/5", "dana_acme/app#5"])
    def test_accepts_an_underscore_in_the_owner(self, ref):
        # Arrange / Act
        result = mod.parse_pr_ref(ref)
        # Assert
        assert result == {"ok": True, "owner": "dana_acme", "repo": "app", "number": 5}

    @pytest.mark.parametrize("ref", ["_dana/app#5", "https://github.com/_dana/app/pull/5", f"{'a' * 40}/app#5"])
    def test_rejects_a_leading_underscore_and_an_over_long_owner(self, ref):
        # Arrange / Act
        result = mod.parse_pr_ref(ref)
        # Assert
        assert result["ok"] is False

    @pytest.mark.parametrize("remote", [None, "git@gitlab.com:o/r.git"])
    def test_needs_a_github_remote_for_a_bare_number(self, remote):
        # Arrange / Act
        result = mod.parse_pr_ref("7", remote)
        # Assert
        assert result["ok"] is False

    @pytest.mark.parametrize(
        "ref",
        ["", "abc", "https://gitlab.com/o/r/pull/1", "https://github.com/o/../pull/1", "0", "o-/r#1", "o/r#1x"],
    )
    def test_rejects_empty_unknown_gitlab_traversal_and_zero_number_references(self, ref):
        # Arrange / Act
        result = mod.parse_pr_ref(ref, REMOTE)
        # Assert
        assert result["ok"] is False


def run(argv):
    out, errs = [], []
    code = mod.main(argv, mod.Deps(out.append, errs.append))
    return code, out, errs


class TestMain:
    def test_prints_the_parsed_json_and_exits_0(self):
        # Arrange / Act
        code, out, _errs = run(["4", "--remote", REMOTE])
        # Assert
        assert (code, json.loads(out[0])) == (0, {"owner": "team", "repo": "app", "number": 4})

    def test_prints_the_parsed_json_for_a_url_ref_without_remote(self):
        # Arrange / Act
        code, out, _errs = run(["https://github.com/o/r/pull/3"])
        # Assert
        assert (code, json.loads(out[0])) == (0, {"owner": "o", "repo": "r", "number": 3})

    def test_prints_the_error_and_exits_1_on_a_bad_ref(self):
        # Arrange / Act
        code, out, _errs = run(["nope"])
        # Assert
        assert (code, bool(json.loads(out[0])["error"])) == (1, True)

    @pytest.mark.parametrize("argv", [[], ["--remote", REMOTE], ["--bogus"]])
    def test_prints_usage_and_exits_2_without_a_reference(self, argv):
        # Arrange / Act
        code, out, errs = run(argv)
        # Assert
        assert (code, out, "usage" in errs[0]) == (2, [], True)

    def test_prints_compact_json(self):
        # Arrange / Act
        _code, out, _errs = run(["https://github.com/o/r/pull/3"])
        # Assert
        assert out[0] == '{"owner":"o","repo":"r","number":3}'
