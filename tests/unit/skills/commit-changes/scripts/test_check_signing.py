import json
import os

import pytest
from support import load_script

mod = load_script("skills/commit-changes/scripts/check_signing.py")

PUB = "ssh-ed25519 AAAAC3Nza"
HOME = "/stub-home"


def files(mapping):
    return mod.Deps(cloud=lambda: False, home=HOME, read_file=lambda f: mapping.get(f))


def codes(result):
    return [e["code"] for e in result["errors"]]


class TestSigningPublicKey:
    def test_returns_an_inline_key_without_the_comment(self):
        # Arrange
        key = f"key::{PUB} me@host"
        # Act
        result = mod.signing_public_key(key, files({}))
        # Assert
        assert result == PUB

    def test_reads_the_first_two_fields_of_the_pub_file_for_a_key_path(self):
        # Arrange
        deps = files({os.path.join(HOME, ".ssh/id.pub"): f"{PUB} me@host\n"})
        # Act
        result = mod.signing_public_key("~/.ssh/id", deps)
        # Assert
        assert result == PUB

    def test_returns_none_when_the_pub_file_is_missing(self):
        # Arrange
        deps = files({})
        # Act
        result = mod.signing_public_key("/keys/id", deps)
        # Assert
        assert result is None

    def test_does_not_treat_a_plain_path_as_an_inline_key(self):
        # Arrange
        deps = files({"/keys/ssh-key.pub": "other"})
        # Act
        result = mod.signing_public_key("/keys/ssh-key", deps)
        # Assert
        assert result == "other"


class TestCheckSigningInCloud:
    def test_turns_a_missing_key_into_a_warning(self):
        # Arrange
        deps = mod.Deps(cloud=lambda: True, home=HOME, read_file=lambda _f: None)
        # Act
        result = mod.check_signing(deps, key="", fmt="")
        # Assert
        assert (result["ok"], result["cloud"], result["errors"]) == (True, True, [])
        assert [w["code"] for w in result["warnings"]] == ["no-signing-key"]

    def test_turns_a_missing_signers_file_into_a_warning(self):
        # Arrange
        deps = mod.Deps(cloud=lambda: True, home=HOME, read_file=lambda _f: None)
        # Act
        result = mod.check_signing(deps, key=PUB, fmt="ssh", signers_file="/keys/allowed")
        # Assert
        assert (result["ok"], [w["code"] for w in result["warnings"]]) == (True, ["signers-file-missing"])

    def test_adds_no_cloud_keys_when_nothing_failed(self):
        # Arrange
        deps = mod.Deps(cloud=lambda: True, home=HOME, read_file=lambda _f: None)
        # Act
        result = mod.check_signing(deps, key="ABCDEF", fmt="")
        # Assert
        assert result == {"ok": True, "errors": []}

    def test_still_fails_a_missing_key_outside_cloud(self):
        # Arrange
        deps = mod.Deps(cloud=lambda: False, home=HOME, read_file=lambda _f: None)
        # Act
        result = mod.check_signing(deps, key="", fmt="")
        # Assert
        assert (result["ok"], codes(result)) == (False, ["no-signing-key"])

    def test_still_fails_gpgsign_off_outside_cloud(self):
        # Arrange
        deps = mod.Deps(cloud=lambda: False, home=HOME, read_file=lambda _f: None)
        # Act
        result = mod.check_signing(deps, key="ABCDEF", fmt="", husky=True, gpgsign="false")
        # Assert
        assert (result["ok"], codes(result)) == (False, ["gpgsign-off"])


class TestCheckSigning:
    def test_passes_a_gpg_key_with_no_husky(self):
        # Arrange / Act
        result = mod.check_signing(files({}), key="ABCDEF", fmt="")
        # Assert
        assert result["ok"] is True

    def test_passes_an_ssh_key_found_in_the_signers_file_with_gpgsign_on_under_husky(self):
        # Arrange
        deps = files({"/s": f"me {PUB}\n"})
        # Act
        result = mod.check_signing(deps, key=PUB, fmt="ssh", signers_file="/s", gpgsign="true", husky=True)
        # Assert
        assert result["ok"] is True

    def test_fails_without_a_signing_key(self):
        # Arrange / Act
        result = mod.check_signing(files({}), key="")
        # Assert
        assert codes(result) == ["no-signing-key"]

    def test_fails_an_ssh_key_missing_from_the_signers_file(self):
        # Arrange
        deps = files({"/s": "me ssh-ed25519 OTHER"})
        # Act
        result = mod.check_signing(deps, key=PUB, fmt="ssh", signers_file="/s")
        # Assert
        assert codes(result) == ["key-not-in-signers"]

    def test_fails_an_ssh_key_with_no_signers_file_configured_or_on_disk(self):
        # Arrange
        deps = files({})
        # Act
        results = [
            mod.check_signing(deps, key=PUB, fmt="ssh"),
            mod.check_signing(deps, key=PUB, fmt="ssh", signers_file="/gone"),
        ]
        # Assert
        assert [codes(r) for r in results] == [["no-signers-file"], ["signers-file-missing"]]

    def test_fails_when_husky_exists_and_gpgsign_is_off(self):
        # Arrange / Act
        result = mod.check_signing(files({}), key="ABCDEF", gpgsign="false", husky=True)
        # Assert
        assert codes(result) == ["gpgsign-off"]


def run(config, **extra):
    out = []
    deps = mod.Deps(
        cloud=lambda: False,
        git=lambda _root, key: config.get(key, ""),
        read_file=lambda _f: None,
        exists=lambda _p: False,
        home=HOME,
        log=out.append,
    )
    for name, value in extra.items():
        setattr(deps, name, value)
    code = mod.main(["--root", "/repo"], deps)
    return code, json.loads(out[0])


class TestMain:
    def test_exits_0_and_prints_ok_for_a_configured_key(self):
        # Arrange
        config = {"user.signingkey": "ABCDEF"}
        # Act
        code, out = run(config)
        # Assert
        assert (code, out["ok"]) == (0, True)

    def test_checks_husky_under_the_given_root(self):
        # Arrange
        config = {"user.signingkey": "ABCDEF"}
        seen = []

        def exists(path):
            seen.append(path)
            return True

        # Act
        code, _out = run(config, exists=exists)
        # Assert
        assert (code, seen) == (1, [os.path.join(os.path.abspath("/repo"), ".husky")])

    def test_exits_1_and_lists_the_error_when_no_key_is_set(self):
        # Arrange
        config = {}
        # Act
        code, out = run(config)
        # Assert
        assert (code, out["errors"][0]["code"]) == (1, "no-signing-key")

    def test_exits_1_when_husky_exists_and_gpgsign_is_unset(self):
        # Arrange
        config = {"user.signingkey": "ABCDEF"}
        # Act
        code, out = run(config, exists=lambda _p: True)
        # Assert
        assert (code, out["errors"][0]["code"]) == (1, "gpgsign-off")

    def test_prints_compact_json(self):
        # Arrange
        out = []
        deps = mod.Deps(cloud=lambda: False, git=lambda _r, _k: "K", exists=lambda _p: False, home=HOME, log=out.append)
        # Act
        mod.main(["--root", "/repo"], deps)
        # Assert
        assert out == ['{"ok":true,"errors":[]}']

    @pytest.mark.parametrize("argv", [[], ["--root", "/other"]])
    def test_runs_git_against_the_root(self, argv):
        # Arrange
        roots = []
        deps = mod.Deps(
            cloud=lambda: False,
            git=lambda root, _k: roots.append(root) or "K",
            exists=lambda _p: False,
            log=lambda _t: None,
        )
        # Act
        mod.main(argv, deps)
        # Assert
        assert set(roots) == {os.path.abspath(argv[1] if argv else ".")}
