import json

import pytest
from support import load_script

mod = load_script(".claude/hooks/pre_tool_use.py")


def deps(event, files=None, env=None):
    errors = []
    files = (
        {"/proj/.commitlintrc.json": json.dumps({"rules": {"header-max-length": [2, "always", 72]}})}
        if files is None
        else files
    )

    def read_text(path):
        if path not in files:
            raise FileNotFoundError(path)
        return files[path]

    d = mod.Deps(
        env=env or {"CLAUDE_PROJECT_DIR": "/proj"},
        realpath=lambda p: p,
        read_text=read_text,
        read_json_stdin=lambda: event,
        stderr=errors.append,
    )
    return d, errors


def bash(command, **extra):
    return {"tool_name": "Bash", "tool_input": {"command": command}, **extra}


class TestHeaderLimit:
    def test_reads_the_limit_from_commitlintrc(self):
        # Arrange
        text = json.dumps({"rules": {"header-max-length": [2, "always", 50]}})
        # Act
        result = mod.header_limit("/p", lambda _path: text)
        # Assert
        assert result == 50

    def test_is_none_when_the_file_is_missing(self):
        # Arrange
        def missing(_path):
            raise FileNotFoundError

        # Act
        result = mod.header_limit("/p", missing)
        # Assert
        assert result is None

    @pytest.mark.parametrize(
        "text",
        [
            "{}",
            '{"rules":{}}',
            '{"rules":{"header-max-length":[2,"always"]}}',
            '{"rules":{"header-max-length":[2,"always",0]}}',
            '{"rules":{"header-max-length":[2,"always","72"]}}',
            '{"rules":"x"}',
        ],
    )
    def test_is_none_when_the_rule_is_absent_or_not_a_positive_integer(self, text):
        # Arrange / Act
        result = mod.header_limit("/p", lambda _path: text)
        # Assert
        assert result is None

    def test_lets_a_parse_error_bubble(self):
        # Arrange / Act / Assert
        with pytest.raises(json.JSONDecodeError):
            mod.header_limit("/p", lambda _path: "{not json")


class TestCommitHeader:
    def test_reads_a_double_quoted_message(self):
        # Arrange / Act
        result = mod.commit_header('git commit -m "feat: a"')
        # Assert
        assert result == "feat: a"

    def test_reads_a_single_quoted_message(self):
        # Arrange / Act
        result = mod.commit_header("git commit -m 'fix: b'")
        # Assert
        assert result == "fix: b"

    def test_reads_the_first_line_of_a_heredoc_message(self):
        # Arrange
        command = "git commit -m \"$(cat <<'EOF'\nfeat: heredoc\n\nbody\nEOF\n)\""
        # Act
        result = mod.commit_header(command)
        # Assert
        assert result == "feat: heredoc"

    def test_reads_the_message_flag_with_equals(self):
        # Arrange / Act
        result = mod.commit_header('git commit --message="docs: c"')
        # Assert
        assert result == "docs: c"

    @pytest.mark.parametrize("command", ["git commit", 'git commit -m "unterminated', "git commit --amend"])
    def test_is_none_without_a_parseable_message(self, command):
        # Arrange / Act
        result = mod.commit_header(command)
        # Assert
        assert result is None


class TestViolations:
    def test_flags_a_header_over_the_limit(self):
        # Arrange
        command = f'git commit -m "feat: {"a" * 67}"'
        # Act
        result = mod.violations(command, 72)
        # Assert
        assert result == ["commit header is 73 chars, max 72"]

    def test_allows_a_header_within_the_limit(self):
        # Arrange / Act
        result = mod.violations('git commit -m "feat: ok"', 72)
        # Assert
        assert result == []

    @pytest.mark.parametrize(
        ("command", "name"),
        [
            ("git commit --no-verify -m x", "--no-verify"),
            ("git commit --no-gpg-sign -m x", "--no-gpg-sign"),
            ("HUSKY=0 git commit -m x", "HUSKY=0"),
            ("git -c core.hooksPath=/dev/null commit -m x", "core.hooksPath"),
            ("git -c commit.gpgsign=false commit -m x", "commit.gpgsign=false"),
            ("git commit -n -m x", "-n (--no-verify)"),
            ("git commit -an -m x", "-n (--no-verify)"),
        ],
    )
    def test_flags_a_bypass(self, command, name):
        # Arrange / Act
        result = mod.violations(command, 72)
        # Assert
        assert result == [f"{name} is forbidden"]

    @pytest.mark.parametrize(
        "command",
        [
            "git -c k=v commit -n -m x",
            'git -C "a b" commit --no-verify',
            "git --git-dir /x commit --no-gpg-sign",
            "git --git-dir=/x --work-tree /y commit -n",
            'git -C "$(git rev-parse --show-toplevel)" commit -n',
            "git -C $(git rev-parse --show-toplevel) commit -n",
            "git -C `pwd` commit -n",
            "git -C my\\ repo commit -n",
            'git "commit" -n',
            "git $GIT_OPTS commit -n",
            'git "-c" "k=v" commit -n',
            "git.exe commit -n",
            "/usr/bin/git --no-pager commit -n",
            "git status && git -C . commit -n",
            "git log --grep commit && git commit -n",
            "git \\\n  commit -n -m x",
        ],
    )
    def test_flags_a_bypass_behind_git_global_options(self, command):
        # Arrange / Act
        result = mod.violations(command, 72)
        # Assert
        assert any("forbidden" in reason for reason in result)

    @pytest.mark.parametrize(
        "command",
        [
            "git grep -n x skills/commit-changes",
            "git log --grep commit -n 5",
            "git -C skills/commit-changes grep -n x",
            "git log -n 5 -- skills/commit-changes",
            "git -c k=v grep -n commit",
        ],
    )
    def test_allows_a_command_whose_subcommand_is_not_commit(self, command):
        # Arrange / Act
        result = mod.violations(command, 72)
        # Assert
        assert result == []

    def test_ignores_a_bypass_flag_named_inside_the_message(self):
        # Arrange / Act
        result = mod.violations('git commit -m "docs: never use --no-verify or -n"', 72)
        # Assert
        assert result == []

    @pytest.mark.parametrize("command", ["git status", "ls --no-verify", None, 5, "echo commit"])
    def test_allows_anything_but_a_git_commit(self, command):
        # Arrange / Act
        result = mod.violations(command, 72)
        # Assert
        assert result == []

    @pytest.mark.parametrize(
        ("command", "name"),
        [
            ("git -c commit.gpgsign=false rebase main", "commit.gpgsign=false"),
            ("git -c commit.gpgsign=0 merge main", "commit.gpgsign=false"),
            ("git -c commit.gpgsign=no cherry-pick abc", "commit.gpgsign=false"),
            ("git -c commit.gpgsign=off revert abc", "commit.gpgsign=false"),
            ("git -c commit.gpgsign= rebase main", "commit.gpgsign=false"),
            ('git -c "commit.gpgsign=false" rebase main', "commit.gpgsign=false"),
            ('git -c commit.gpgsign="false" rebase main', "commit.gpgsign=false"),
            ("git -c core.hooksPath=/dev/null rebase main", "core.hooksPath"),
            ("git -c 'core.hooksPath=/a b' merge main", "core.hooksPath"),
            ('git -C . -c core.hooksPath="/a b" revert abc', "core.hooksPath"),
            ('git -c commit.gpgsign="false" commit -m x', "commit.gpgsign=false"),
        ],
    )
    def test_flags_a_config_bypass_on_any_subcommand(self, command, name):
        # Arrange / Act
        result = mod.violations(command, 72)
        # Assert
        assert result == [f"{name} is forbidden"]

    @pytest.mark.parametrize(
        "command",
        [
            "git config --get core.hooksPath",
            "git config core.hooksPath x",
            "git log --grep core.hooksPath",
            "git rebase main",
            "git -c commit.gpgsign=true rebase main",
            "git rebase -n main",
            "git merge --no-verify main",
            "git merge --no-gpg-sign main",
            "HUSKY=0 git rebase main",
        ],
    )
    def test_allows_a_non_commit_without_a_config_bypass(self, command):
        # Arrange / Act
        result = mod.violations(command, 72)
        # Assert
        assert result == []

    @pytest.mark.parametrize(
        "command",
        [
            "git -C $(dirname $(pwd)) commit -n",
            'git -C "$(dirname "/a b/x")" commit -n',
        ],
    )
    def test_flags_a_bypass_behind_a_nested_or_quoted_substitution(self, command):
        # Arrange / Act
        result = mod.violations(command, 72)
        # Assert
        assert result == ["-n (--no-verify) is forbidden"]

    @pytest.mark.parametrize(
        "command",
        [
            "git commit \\\n-n -m x",
            "git commit -m x \\\n  -n",
            "git commit \\\r\n-n -m x",
        ],
    )
    def test_flags_a_short_bypass_on_a_continued_line(self, command):
        # Arrange / Act
        result = mod.violations(command, 72)
        # Assert
        assert result == ["-n (--no-verify) is forbidden"]

    def test_allows_a_short_n_flag_on_the_next_command_line(self):
        # Arrange / Act
        result = mod.violations("git commit -m x\nls -n", 72)
        # Assert
        assert result == []

    def test_skips_the_header_check_without_a_limit(self):
        # Arrange / Act
        result = mod.violations(f'git commit -m "{"a" * 200}"', None)
        # Assert
        assert result == []


class TestMain:
    def test_exits_2_with_one_stderr_line_for_a_long_header(self):
        # Arrange
        d, errors = deps(bash(f'git commit -m "feat: {"a" * 67}"'))
        # Act
        code = mod.main(d)
        # Assert
        assert code == 2
        assert errors == [
            "cdk pre-tool-use: git commit blocked: commit header is 73 chars, max 72 (.claude/rules/git.md)\n"
        ]

    def test_exits_2_for_a_bypass_flag(self):
        # Arrange
        d, _errors = deps(bash("git commit --no-verify -m x"))
        # Act
        code = mod.main(d)
        # Assert
        assert code == 2

    def test_exits_0_for_a_valid_commit(self):
        # Arrange
        d, errors = deps(bash('git commit -m "feat: ok"'))
        # Act
        code = mod.main(d)
        # Assert
        assert (code, errors) == (0, [])

    @pytest.mark.parametrize(
        "event",
        [
            {"tool_name": "Write", "tool_input": {"command": "git commit --no-verify"}},
            {"tool_name": None},
            bash("ls"),
            {},
            {"tool_input": "x"},
        ],
    )
    def test_exits_0_for_anything_but_a_bash_commit(self, event):
        # Arrange
        d, errors = deps(event)
        # Act
        code = mod.main(d)
        # Assert
        assert (code, errors) == (0, [])

    def test_exits_2_for_a_config_bypass_on_a_non_commit(self):
        # Arrange
        d, errors = deps(bash("git -c commit.gpgsign=false rebase main"))
        # Act
        code = mod.main(d)
        # Assert
        assert code == 2
        assert errors == [
            "cdk pre-tool-use: git commit blocked: commit.gpgsign=false is forbidden (.claude/rules/git.md)\n"
        ]

    def test_exits_0_for_a_non_commit_git_command(self):
        # Arrange
        d, errors = deps(bash("git rebase main"))
        # Act
        code = mod.main(d)
        # Assert
        assert (code, errors) == (0, [])

    def test_checks_an_event_without_a_tool_name(self):
        # Arrange
        d, _errors = deps({"tool_input": {"command": "git commit --no-verify -m x"}})
        # Act
        code = mod.main(d)
        # Assert
        assert code == 2

    def test_allows_a_long_header_without_a_commitlint_file(self):
        # Arrange
        d, _errors = deps(bash(f'git commit -m "{"a" * 200}"'), files={})
        # Act
        code = mod.main(d)
        # Assert
        assert code == 0

    def test_lets_a_project_dir_error_bubble(self):
        # Arrange
        d, _errors = deps(bash("git commit -m x"))

        def missing(_path):
            raise FileNotFoundError("gone")

        d.realpath = missing
        # Act / Assert
        with pytest.raises(FileNotFoundError):
            mod.main(d)
