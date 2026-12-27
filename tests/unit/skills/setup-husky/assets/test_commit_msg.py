import os

import pytest
from support import load_script

mod = load_script("skills/setup-husky/assets/commit_msg.py")

PKG = "/pkg"
PUB = "ssh-ed25519 AAAAkey"
GOOD_SIGNING = {
    "commit.gpgsign": "true",
    "user.signingkey": PUB,
    "gpg.format": "ssh",
    "gpg.ssh.allowedSignersFile": "/allowed",
}


def make_deps(config=None, files=None, lint=None, root=""):
    """Build stub deps: `config` maps a git config key to its value, `files` a path to its content."""
    config = config or {}
    files = files or {}
    lint = lint or mod.Run(0)
    logged, errors, spawned = [], [], []

    def run(argv, cwd, timeout):
        spawned.append({"argv": list(argv), "cwd": cwd, "timeout": timeout})
        if argv[0] == "git" and argv[1] == "config":
            return mod.Run(0, f"{config[argv[3]]}\n") if argv[3] in config else mod.Run(1)
        if argv[0] == "git" and argv[1] == "rev-parse":
            return mod.Run(0, f"{root}\n")
        return lint

    def read_file(path):
        if path not in files:
            raise FileNotFoundError(f"ENOENT {path}")
        return files[path]

    deps = mod.Deps(
        run=run,
        read_file=read_file,
        exists=lambda path: path in files,
        which=lambda cmd: None,
        home=lambda: "/home/u",
        package_dir=PKG,
        log=logged.append,
        error=errors.append,
    )
    return deps, logged, errors, spawned


class TestGitConfig:
    def test_returns_the_trimmed_value_when_the_key_is_set(self):
        # Arrange
        deps, *_ = make_deps(config={"user.name": "Ada"})
        # Act
        result = mod.git_config("user.name", deps)
        # Assert
        assert result == "Ada"

    def test_queries_git_with_an_argument_list(self):
        # Arrange
        deps, _logged, _errors, spawned = make_deps(config={"a": "b"})
        # Act
        mod.git_config("a", deps)
        # Assert
        assert spawned[0]["argv"] == ["git", "config", "--get", "a"]

    def test_returns_an_empty_string_when_the_key_is_unset(self):
        # Arrange
        deps, *_ = make_deps()
        # Act
        result = mod.git_config("missing", deps)
        # Assert
        assert result == ""

    def test_returns_an_empty_string_when_git_exits_non_zero_with_output(self):
        # Arrange
        deps, *_ = make_deps()
        deps.run = lambda _argv, _cwd, _timeout: mod.Run(128, "fatal")
        # Act
        result = mod.git_config("x", deps)
        # Assert
        assert result == ""


class TestCommentChar:
    @pytest.mark.parametrize("char", [";", "%"])
    def test_returns_a_single_character_core_comment_char(self, char):
        # Arrange
        deps, *_ = make_deps(config={"core.commentChar": char})
        # Act
        result = mod.comment_char(deps)
        # Assert
        assert result == char

    def test_defaults_to_hash_when_unset(self):
        # Arrange
        deps, *_ = make_deps()
        # Act
        result = mod.comment_char(deps)
        # Assert
        assert result == "#"

    def test_defaults_to_hash_for_a_multi_character_value_such_as_auto(self):
        # Arrange
        deps, *_ = make_deps(config={"core.commentChar": "auto"})
        # Act
        result = mod.comment_char(deps)
        # Assert
        assert result == "#"


class TestReadSubject:
    def test_returns_the_first_non_comment_line_trimmed(self):
        # Arrange
        deps, *_ = make_deps(files={"/m": "# note\n\n  feat: add x  \nbody\n"})
        # Act
        result = mod.read_subject("/m", deps)
        # Assert
        assert result == "feat: add x"

    def test_handles_crlf_line_endings(self):
        # Arrange
        deps, *_ = make_deps(files={"/m": "fix: y\r\nbody\r\n"})
        # Act
        result = mod.read_subject("/m", deps)
        # Assert
        assert result == "fix: y"

    def test_skips_lines_that_start_with_the_configured_comment_char(self):
        # Arrange
        deps, *_ = make_deps(config={"core.commentChar": ";"}, files={"/m": "; c\n# feat: keep\n"})
        # Act
        result = mod.read_subject("/m", deps)
        # Assert
        assert result == "# feat: keep"

    def test_returns_an_empty_string_when_every_line_is_a_comment_or_blank(self):
        # Arrange
        deps, *_ = make_deps(files={"/m": "# a\n\n# b\n"})
        # Act
        result = mod.read_subject("/m", deps)
        # Assert
        assert result == ""

    def test_raises_when_the_file_cannot_be_read(self):
        # Arrange
        deps, *_ = make_deps()
        # Act / Assert
        with pytest.raises(FileNotFoundError, match="ENOENT"):
            mod.read_subject("/missing", deps)


class TestPackageManager:
    def test_returns_the_flag_when_given(self):
        # Arrange
        deps, *_ = make_deps()
        # Act
        result = mod.package_manager("yarn", deps)
        # Assert
        assert result == "yarn"

    def test_returns_the_package_manager_field_name(self):
        # Arrange
        deps, *_ = make_deps(files={f"{PKG}/package.json": '{"packageManager":"pnpm@9.0.0"}'})
        # Act
        result = mod.package_manager(None, deps)
        # Assert
        assert result == "pnpm"

    def test_falls_back_to_lockfiles_when_package_json_is_invalid_json(self):
        # Arrange
        deps, *_ = make_deps(files={f"{PKG}/package.json": "{", f"{PKG}/yarn.lock": ""})
        # Act
        result = mod.package_manager(None, deps)
        # Assert
        assert result == "yarn"

    def test_rethrows_an_unexpected_read_error(self):
        # Arrange
        deps, *_ = make_deps()

        def boom(_path):
            raise OSError("boom")

        deps.read_file = boom
        # Act / Assert
        with pytest.raises(OSError, match="boom"):
            mod.package_manager(None, deps)

    def test_falls_back_to_a_lockfile_in_the_package_dir(self):
        # Arrange
        deps, *_ = make_deps(files={f"{PKG}/yarn.lock": ""})
        # Act
        result = mod.package_manager(None, deps)
        # Assert
        assert result == "yarn"

    def test_falls_back_to_a_lockfile_in_the_git_root(self):
        # Arrange
        deps, *_ = make_deps(root="/root", files={"/root/bun.lock": ""})
        # Act
        result = mod.package_manager(None, deps)
        # Assert
        assert result == "bun"

    def test_defaults_to_npm_when_nothing_matches(self):
        # Arrange
        deps, *_ = make_deps()
        # Act
        result = mod.package_manager(None, deps)
        # Assert
        assert result == "npm"

    def test_ignores_an_unknown_package_manager_name(self):
        # Arrange
        deps, *_ = make_deps(files={f"{PKG}/package.json": '{"packageManager":"toString@1"}'})
        # Act
        result = mod.package_manager(None, deps)
        # Assert
        assert result == "npm"


class TestRunCommitlint:
    def test_runs_npx_commitlint_with_edit_and_the_package_dir_as_cwd(self):
        # Arrange
        deps, _logged, _errors, spawned = make_deps()
        # Act
        mod.run_commitlint("/m", "npm", deps)
        # Assert
        assert spawned[0]["argv"] == ["npx", "--no", "--", "commitlint", "--edit", "/m"]
        assert spawned[0]["cwd"] == PKG

    def test_uses_the_manager_command_from_the_flag(self):
        # Arrange
        deps, _logged, _errors, spawned = make_deps()
        # Act
        mod.run_commitlint("/m", "pnpm", deps)
        # Assert
        assert spawned[0]["argv"][0] == "pnpm"

    def test_passes_the_resolved_command_path_without_a_shell(self):
        # Arrange
        deps, _logged, _errors, spawned = make_deps()
        deps.which = lambda cmd: f"C:\\bin\\{cmd}.cmd"
        # Act
        mod.run_commitlint("C:\\m", "npm", deps)
        # Assert
        assert spawned[0]["argv"] == ["C:\\bin\\npx.cmd", "--no", "--", "commitlint", "--edit", "C:\\m"]

    def test_falls_back_to_the_bare_command_when_it_is_not_on_path(self):
        # Arrange
        deps, _logged, _errors, spawned = make_deps()
        # Act
        mod.run_commitlint("/m", "bun", deps)
        # Assert
        assert spawned[0]["argv"][:2] == ["bun", "commitlint"]


class TestHeaderLengthError:
    @pytest.mark.parametrize("subject", ["x" * 72, "feat: add x"])
    def test_returns_empty_for_a_header_within_72_characters(self, subject):
        # Arrange / Act
        result = mod.header_length_error(subject)
        # Assert
        assert result == ""

    def test_returns_an_error_for_73_characters(self):
        # Arrange / Act
        result = mod.header_length_error("x" * 73)
        # Assert
        assert result == "header is 73 characters; max is 72"

    def test_returns_an_error_for_a_very_long_header(self):
        # Arrange / Act
        result = mod.header_length_error("y" * 200)
        # Assert
        assert "200 characters" in result

    def test_counts_utf16_units_like_commitlint(self):
        # Arrange
        subject = "x" * 71 + "\U0001f600"
        # Act
        result = mod.header_length_error(subject)
        # Assert
        assert result == "header is 73 characters; max is 72"


class TestImperativeError:
    @pytest.mark.parametrize("subject", ["feat: add thing", "feat: bring back x", "added thing"])
    def test_returns_empty_for_an_imperative_exception_or_a_subject_without_a_type(self, subject):
        # Arrange / Act
        result = mod.imperative_error(subject)
        # Assert
        assert result == ""

    @pytest.mark.parametrize("subject", ["feat: added thing", "fix(core): fixing bug"])
    def test_returns_an_error_for_a_past_tense_or_progressive_first_word(self, subject):
        # Arrange / Act
        result = mod.imperative_error(subject)
        # Assert
        assert "imperative" in result

    def test_returns_empty_when_the_description_is_blank(self):
        # Arrange / Act
        result = mod.imperative_error("feat: ")
        # Assert
        assert result == ""


class TestCheckMessage:
    def test_returns_no_errors_when_commitlint_passes_and_the_subject_is_imperative(self):
        # Arrange
        deps, *_ = make_deps()
        # Act
        result = mod.check_message("/m", "feat: add x", "npm", deps)
        # Assert
        assert result == []

    def test_returns_the_imperative_error_alone_when_commitlint_passes(self):
        # Arrange
        deps, *_ = make_deps()
        # Act
        result = mod.check_message("/m", "feat: added x", "npm", deps)
        # Assert
        assert len(result) == 1
        assert "imperative" in result[0]

    def test_returns_the_commitlint_output_when_it_fails(self):
        # Arrange
        deps, *_ = make_deps(lint=mod.Run(1, "out ", "err"))
        # Act
        result = mod.check_message("/m", "feat: add x", "npm", deps)
        # Assert
        assert result == ["out err"]

    def test_falls_back_to_the_spawn_error_then_a_default_text_when_commitlint_prints_nothing(self):
        # Arrange
        with_error = make_deps(lint=mod.Run(None, error="boom"))[0]
        bare = make_deps(lint=mod.Run(1))[0]
        # Act
        a = mod.check_message("/m", "feat: add x", "npm", with_error)
        b = mod.check_message("/m", "feat: add x", "npm", bare)
        # Assert
        assert [a[0], b[0]] == ["boom", "commitlint failed"]


class TestExpandHome:
    @pytest.mark.parametrize(("path", "expected"), [("~/.ssh/key", "/home/u/.ssh/key"), ("~", "/home/u")])
    def test_expands_a_leading_tilde(self, path, expected):
        # Arrange
        deps, *_ = make_deps()
        # Act
        result = mod.expand_home(path, deps)
        # Assert
        assert result == expected

    @pytest.mark.parametrize("path", ["/etc/key", "/a/~b"])
    def test_leaves_other_paths_unchanged(self, path):
        # Arrange
        deps, *_ = make_deps()
        # Act
        result = mod.expand_home(path, deps)
        # Assert
        assert result == path


class TestPublicKey:
    def test_returns_type_and_base64_from_a_literal_key(self):
        # Arrange
        deps, *_ = make_deps()
        # Act
        result = mod.public_key("key::ssh-ed25519 AAAA comment", deps)
        # Assert
        assert result == "ssh-ed25519 AAAA"

    def test_reads_the_sibling_pub_of_a_private_key_path(self):
        # Arrange
        deps, *_ = make_deps(files={"/k": "private", "/k.pub": "ssh-rsa BBBB me\n"})
        # Act
        result = mod.public_key("/k", deps)
        # Assert
        assert result == "ssh-rsa BBBB"

    def test_reads_the_path_itself_when_no_pub_exists(self):
        # Arrange
        deps, *_ = make_deps(files={"/k": "ssh-rsa CCCC me"})
        # Act
        result = mod.public_key("/k", deps)
        # Assert
        assert result == "ssh-rsa CCCC"

    def test_raises_when_the_key_file_is_missing(self):
        # Arrange
        deps, *_ = make_deps()
        # Act / Assert
        with pytest.raises(FileNotFoundError, match="ENOENT"):
            mod.public_key("/none", deps)


class TestSigningError:
    def test_returns_empty_for_a_complete_ssh_setup(self):
        # Arrange
        deps, *_ = make_deps(config=GOOD_SIGNING, files={"/allowed": f"me {PUB} x\n"})
        # Act
        result = mod.signing_error(deps)
        # Assert
        assert result == ""

    def test_returns_empty_for_a_non_ssh_format_with_a_key_set(self):
        # Arrange
        deps, *_ = make_deps(config={"commit.gpgsign": "true", "user.signingkey": "ABC"})
        # Act
        result = mod.signing_error(deps)
        # Assert
        assert result == ""

    def test_reports_commit_gpgsign_not_true(self):
        # Arrange
        deps, *_ = make_deps(config={**GOOD_SIGNING, "commit.gpgsign": "false"})
        # Act
        result = mod.signing_error(deps)
        # Assert
        assert result == "commit.gpgsign is not true"

    def test_reports_a_missing_signing_key(self):
        # Arrange
        deps, *_ = make_deps(config={"commit.gpgsign": "true"})
        # Act
        result = mod.signing_error(deps)
        # Assert
        assert result == "user.signingkey is not set"

    def test_reports_a_missing_allowed_signers_setting_and_file(self):
        # Arrange
        no_setting = make_deps(config={**GOOD_SIGNING, "gpg.ssh.allowedSignersFile": ""})[0]
        no_file = make_deps(config=GOOD_SIGNING)[0]
        # Act
        a = mod.signing_error(no_setting)
        b = mod.signing_error(no_file)
        # Assert
        assert [a, b] == ["gpg.ssh.allowedSignersFile is not set", "allowed signers file not found: /allowed"]

    def test_reports_an_unreadable_key_and_a_key_absent_from_the_signers_file(self):
        # Arrange
        unreadable = make_deps(config={**GOOD_SIGNING, "user.signingkey": "/nokey"}, files={"/allowed": "x"})[0]
        absent = make_deps(config=GOOD_SIGNING, files={"/allowed": "other key"})[0]
        # Act
        a = mod.signing_error(unreadable)
        b = mod.signing_error(absent)
        # Assert
        assert a.startswith("cannot read signing key: ")
        assert b == "signing key is not in the allowed signers file"


class TestReport:
    def test_prints_a_passing_status_line(self):
        # Arrange
        deps, logged, *_ = make_deps()
        # Act
        mod.report(True, "Label", "subj", [], deps)
        # Assert
        assert logged == ['✅ Label: "subj"']

    def test_prints_no_detail_lines_when_there_are_none(self):
        # Arrange
        deps, logged, *_ = make_deps()
        # Act
        mod.report(True, "L", "s", [], deps)
        # Assert
        assert len(logged) == 1

    def test_prints_a_failing_status_line_followed_by_indented_details(self):
        # Arrange
        deps, logged, *_ = make_deps()
        # Act
        mod.report(False, "Label", "subj", ["a\nb"], deps)
        # Assert
        assert logged == ['❌ Label: "subj"', "   a\n   b"]

    def test_prints_every_detail_on_its_own_line(self):
        # Arrange
        deps, logged, *_ = make_deps()
        # Act
        mod.report(False, "L", "s", ["one", "two"], deps)
        # Assert
        assert logged[1:] == ["   one", "   two"]


class TestParseArgs:
    def test_returns_the_resolved_file_and_no_flags_for_a_bare_path(self):
        # Arrange / Act
        result = mod.parse_args(["msg.txt"])
        # Assert
        assert result.file == os.path.abspath("msg.txt")
        assert (result.skip_message, result.skip_signing, result.pm) == (False, False, None)

    def test_collects_the_skip_flags_and_the_pm_value(self):
        # Arrange / Act
        result = mod.parse_args(["--skip-message", "--skip-signing", "--pm=pnpm", "m"])
        # Assert
        assert (result.skip_message, result.skip_signing, result.pm) == (True, True, "pnpm")

    @pytest.mark.parametrize(
        "argv",
        [["--skip-signing"], ["--nope", "m"], ["--pm=pip", "m"], ["--help", "m"], ["--skip", "m"], []],
    )
    def test_returns_none_for_invalid_arguments(self, argv):
        # Arrange / Act
        result = mod.parse_args(argv)
        # Assert
        assert result is None


class TestMain:
    MSG = os.path.abspath("m")

    def test_returns_0_and_prints_three_passing_lines_for_a_valid_message_and_signing_setup(self):
        # Arrange
        deps, logged, *_ = make_deps(config=GOOD_SIGNING, files={self.MSG: "feat: add x\n", "/allowed": PUB})
        # Act
        code = mod.main(["m"], deps)
        # Assert
        assert code == 0
        assert len(logged) == 3
        assert all(line.startswith("✅") for line in logged)

    def test_skips_the_message_and_signing_checks_when_both_flags_are_given(self):
        # Arrange
        deps, logged, *_ = make_deps(files={self.MSG: "feat: add x\n"})
        # Act
        code = mod.main(["--skip-message", "--skip-signing", "m"], deps)
        # Assert
        assert (code, logged) == (0, [])

    def test_returns_1_when_the_subject_is_not_imperative(self):
        # Arrange
        deps, *_ = make_deps(files={self.MSG: "feat: added x\n"})
        # Act
        code = mod.main(["--skip-signing", "m"], deps)
        # Assert
        assert code == 1

    def test_returns_1_when_signing_is_not_configured(self):
        # Arrange
        deps, logged, *_ = make_deps(files={self.MSG: "feat: add x\n"})
        # Act
        code = mod.main(["m"], deps)
        # Assert
        assert code == 1
        assert "commit.gpgsign is not true" in logged[-1]

    def test_returns_1_and_prints_usage_for_invalid_arguments(self):
        # Arrange
        deps, _logged, errors, _spawned = make_deps()
        # Act
        code = mod.main([], deps)
        # Assert
        assert code == 1
        assert errors[0].startswith("usage: ")

    @pytest.mark.parametrize("length", [80, 60])
    def test_leaves_the_length_to_commitlint_when_it_rejected_header_max_length(self, length):
        # Arrange
        output = "⧗   input\n✖   header must not be longer than 50 characters [header-max-length]\n"
        deps, logged, *_ = make_deps(files={self.MSG: f"feat: add {'x' * length}\n"}, lint=mod.Run(1, output))
        # Act
        code = mod.main(["--skip-signing", "m"], deps)
        # Assert
        assert code == 1
        assert not any("Header Length" in line for line in logged)

    @pytest.mark.parametrize(
        "output",
        [
            "✖   type must not be empty [type-empty]",
            "⧗   --- input ---\nfix the [header-max-length] rule\n✖   type must not be empty [type-empty]",
        ],
    )
    def test_reports_the_length_itself_when_commitlint_rejected_something_else(self, output):
        # Arrange
        deps, logged, *_ = make_deps(files={self.MSG: f"feat: add {'x' * 80}\n"}, lint=mod.Run(1, output))
        # Act
        mod.main(["--skip-signing", "m"], deps)
        # Assert
        assert any(line.startswith("❌ Header Length") for line in logged)

    @pytest.mark.parametrize(("limit", "printed"), [(72, False), (73, True), (100, True)])
    def test_reports_the_length_itself_only_when_the_commitlint_limit_is_above_72(self, limit, printed):
        # Arrange
        output = f"✖   header must not be longer than {limit} characters, current length is 110 [header-max-length]\n"
        deps, logged, *_ = make_deps(files={self.MSG: f"feat: add {'x' * 100}\n"}, lint=mod.Run(1, output))
        # Act
        code = mod.main(["--skip-signing", "m"], deps)
        # Assert
        assert code == 1
        assert any(line.startswith("❌ Header Length") for line in logged) is printed

    def test_returns_1_when_the_header_is_over_72_characters(self):
        # Arrange
        deps, *_ = make_deps(files={self.MSG: f"feat: add {'x' * 70}\n"})
        # Act
        code = mod.main(["--skip-signing", "m"], deps)
        # Assert
        assert code == 1
