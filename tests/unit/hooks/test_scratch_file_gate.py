import json

import pytest
from support import load_script

mod = load_script("hooks/scratch_file_gate.py")

CWD = "/work/repo"
NEW = "/tmp/cdk.aB3dE9/body.md"
OLD = "/work/repo/body.md"
THREAD = "mutation($b:String!){addPullRequestReviewThreadReply(input:{body:$b}){comment{url}}}"

# One command per shape that posts a file, with `{}` for the file.
SHAPES = (
    "gh issue create --title t --body-file {}",
    "gh issue new --body-file={}",
    "gh issue edit 1 -F {}",
    "gh issue comment 1 -F={}",
    "gh pr create -F{}",
    "gh pr create -dF {}",
    "gh pr review 1 --comment --body-file {}",
    "gh pr merge 1 --squash --body-file {}",
    "gh -R o/r pr comment 1 --body-file {}",
    "gh pr -R o/r comment 1 --body-file {}",
    "glab issue create -t 't' --description-file {} -y",
    "glab issue update 1 --description-file={}",
    "glab mr create --description-file {} --yes",
    "glab mr update 1 -R https://h/g/p --description-file {}",
    "gh api repos/o/r/pulls/1/reviews -X POST --input {}",
    "gh api repos/o/r/pulls/1/reviews --input={}",
    "gh api repos/o/r/issues -F title=@{} -f a=b",
    "gh api -XPATCH repos/o/r/issues/1 -Fbody=@{}",
    "gh api repos/o/r/issues --field body=@{}",
    f"gh api graphql -f query='{THREAD}' -f t=x -F b=@{{}}",
    "glab api --hostname h -X POST projects/1/merge_requests/1/notes --field body=@{}",
    "glab api projects/1/merge_requests/1/discussions -X POST --input {}",
    "gh pr comment 1 -F - < {}",
    "gh pr comment 1 -F - <{}",
    "cat {} | gh pr comment 1 --body-file -",
    "cat {} | sed s/a/b/ | gh issue comment 1 -F -",
    "(cat {}) | gh pr comment 1 -F -",
    "cat {} | (gh pr comment 1 -F -)",
    "gh api repos/o/r/issues -F body=@- < {}",
    "gh api repos/o/r/pulls --input - < {}",
    'gh pr comment 1 -F - <<< "$(cat {})"',
    "gh pr comment 1 --body-file <(cat {})",
    'gh pr comment 1 --body "$(cat {})"',
    'gh pr comment 1 -b "$(< {})"',
    'gh pr create --title "`cat {}`" --body x',
    'gh issue create --body="intro $(cat {})"',
    'glab mr note 1 -m "$(cat {})"',
    'glab issue update 1 -d "$(cat {} | head -5)"',
    'gh api repos/o/r/issues -f body="$(cat {})"',
)


def run(command, cwd=CWD, tool="Bash"):
    errors = []
    event = json.dumps({"tool_name": tool, "cwd": cwd, "tool_input": {"command": command}})
    code = mod.main(mod.Deps(read_stdin=lambda: event, stderr=errors.append))
    return code, "".join(errors)


class TestViolation:
    @pytest.mark.parametrize("shape", SHAPES)
    def test_a_file_outside_a_new_folder_is_blocked(self, shape):
        # Arrange
        command = shape.replace("{}", OLD)
        # Act
        message = mod.violation(command, CWD)
        # Assert
        assert message.startswith("cdk scratch-file-gate: body.md is not in a new mktemp folder")

    @pytest.mark.parametrize("shape", SHAPES)
    def test_a_file_in_a_new_folder_is_allowed(self, shape):
        # Arrange
        command = shape.replace("{}", NEW)
        # Act
        message = mod.violation(command, CWD)
        # Assert
        assert message is None

    @pytest.mark.parametrize(
        "command",
        [
            "true && gh pr comment 1 -F old.md",
            "false || gh pr comment 1 -F old.md",
            "true; gh pr comment 1 -F old.md",
            "sleep 1 & gh pr comment 1 -F old.md",
            "echo a\ngh pr comment 1 -F old.md",
            "gh pr comment 1 \\\n  --body-file old.md",
            "(gh pr comment 1 -F old.md)",
            "{ gh pr comment 1 -F old.md; }",
            "url=$(gh pr create --body-file old.md)",
            'echo "$(gh pr create --body-file old.md)"',
            "if true; then gh pr comment 1 -F old.md; fi",
            "for n in 1; do gh pr comment $n -F old.md; done",
            "! gh pr comment 1 -F old.md",
            "GH_TOKEN=x gh pr comment 1 -F old.md",
            "env A=1 gh pr comment 1 -F old.md",
            "timeout 30 gh pr comment 1 -F old.md",
            "timeout -s KILL 30 gh pr comment 1 -F old.md",
            "command gh pr comment 1 -F old.md",
            "nohup nice -n 5 time gh pr comment 1 -F old.md",
            "/opt/homebrew/bin/gh pr comment 1 -F old.md",
            "bash -c 'gh pr comment 1 -F old.md'",
            'sh -c "gh pr comment 1 -F old.md"',
            "zsh -lc 'gh pr comment 1 -F old.md'",
            "cat <<EOF\ntext\nEOF\ngh pr comment 1 -F old.md",
            "cat <<-'EOF'\n\t)\"\n\tEOF\ngh pr comment 1 -F old.md",
            'echo "$(cat <<EOF\n)\nEOF\n)"; gh pr comment 1 -F old.md',
            "((n = 1<<2))\ngh pr comment 1 -F old.md",
            "gh pr comment 1 -F old.md 2>&1 >/dev/null",
            "gh pr comment 1 -F old.md &>out.txt",
        ],
    )
    def test_a_compound_command_is_blocked(self, command):
        # Act
        message = mod.violation(command, CWD)
        # Assert
        assert "old.md" in message

    @pytest.mark.parametrize(
        "command",
        [
            "echo gh issue create --body-file old.md",
            "git commit -m 'gh pr comment -F old.md'",
            "# gh pr comment 1 -F old.md",
            "cat <<'EOF'\ngh pr comment 1 -F old.md\nEOF",
            "command -v gh pr comment -F old.md",
            "gh issue view 1 --json body",
            "glab issue view 1 -R https://h/g/p -F json",
            "glab mr list --source-branch b -F json",
            "gh pr comment 1 --body hello",
            "gh pr comment 1 --body 'see -F old.md'",
            "gh pr create --title '-F flag support' --body x",
            "gh pr comment 1 -F - <<'EOF'\nhello\nEOF",
            "cat <<'EOF' | gh pr comment 1 -F -\nhello\nEOF",
            "gh pr create --body \"$(cat <<'EOF'\nit's (done)\nEOF\n)\"",
            "printf hello | gh pr comment 1 -F -",
            "gh release create v1 --notes-file old.md",
            "glab release create v1 --notes-file old.md",
            "gh api repos/o/r/releases -X POST -F body=@old.md",
            "gh api -X PATCH repos/{owner}/{repo}/releases/5 --input old.json",
            "gh api repos/o/r/issues",
            "gh api -X GET search/issues -f q=x",
            "gh api -X GET repos/o/r/pulls -F body=@old.md",
            "gh api repos/o/r/issues -f body=@old.md",
            "gh api graphql -F query=@projects.graphql -F id=1",
            "gh api graphql -f query='mutation{updateProjectV2(input:{})}' -F b=@old.md",
            "gh api graphql -f query='mutation{resolveReviewThread(input:{threadId:$t})}' -f t=x",
        ],
    )
    def test_a_read_or_a_post_without_a_checked_file_is_allowed(self, command):
        # Act
        message = mod.violation(command, CWD)
        # Assert
        assert message is None

    @pytest.mark.parametrize(
        ("command", "cwd"),
        [
            ("gh pr comment 1 -F body.md", "/tmp/cdk.aB3dE9"),
            ("cd /tmp/cdk.aB3dE9 && gh pr comment 1 -F body.md", CWD),
            ('cd "$TMPDIR/tmp.aB3dE9fG1h"; gh pr comment 1 -F body.md', CWD),
            ('gh pr comment 1 -F "/tmp/cdk.aB3dE9/my body.md"', CWD),
            ("gh pr comment 1 -F '/private/tmp/a b/cdk.aB3dE9/sub/body.md'", CWD),
            ('gh pr comment 1 -F "$TMPDIR/cdk.aB3dE9/body.md"', CWD),
            ("cd /tmp/cdk.aB3dE9 && bash -c 'gh pr comment 1 -F body.md'", CWD),
        ],
    )
    def test_a_path_that_resolves_into_a_new_folder_is_allowed(self, command, cwd):
        # Act
        message = mod.violation(command, cwd)
        # Assert
        assert message is None

    @pytest.mark.parametrize(
        ("command", "cwd"),
        [
            ("gh pr comment 1 -F /tmp/cdk.aB3dE9/../body.md", CWD),
            ("gh pr comment 1 -F /tmp/cdk.aB3dE/body.md", CWD),
            ("gh pr comment 1 -F /tmp/tmp.aB3dE9/body.md", CWD),
            ("(cd /tmp/cdk.aB3dE9); gh pr comment 1 -F body.md", CWD),
            ("cd /tmp/cdk.aB3dE9; cd ..; gh pr comment 1 -F body.md", CWD),
            ('cd "$D" && gh pr comment 1 -F body.md', "/tmp/cdk.aB3dE9"),
            ("gh pr comment 1 -F body.md", ""),
        ],
    )
    def test_a_path_that_resolves_outside_a_new_folder_is_blocked(self, command, cwd):
        # Act
        message = mod.violation(command, cwd)
        # Assert
        assert "body.md is not in a new mktemp folder" in message

    @pytest.mark.parametrize("path", ['"$D/body.md"', "~/body.md", '"$(mktemp -d)/body.md"'])
    def test_an_unresolved_path_asks_for_the_literal_path(self, path):
        # Act
        message = mod.violation(f"gh pr comment 1 -F {path}", "/tmp/cdk.aB3dE9")
        # Assert
        assert ("literal path" in message) is (path != "~/body.md")

    def test_control_characters_are_stripped_from_the_name(self):
        # Act
        message = mod.violation("gh pr comment 1 -F $'a\nb\x1b\u2028.md'", CWD)
        # Assert
        assert message.startswith("cdk scratch-file-gate: ab.md is not")
        assert "\n" not in message


class TestInNewFolder:
    @pytest.mark.parametrize("path", [NEW, "/var/T/tmp.aB3dE9fG1h/a/body.md", "$TMPDIR/cdk.aB3dE9/body.md"])
    def test_a_new_folder_parent_is_accepted(self, path):
        # Act
        result = mod.in_new_folder(path, CWD)
        # Assert
        assert result is True

    @pytest.mark.parametrize("path", [OLD, "/tmp/cdk.aB3dE9", "$D/body.md", "/tmp/open-items.aB3dE9/body.md"])
    def test_any_other_path_is_refused(self, path):
        # Act
        result = mod.in_new_folder(path, "/tmp/cdk.aB3dE9" if path.startswith("$") else CWD)
        # Assert
        assert result is False


class TestMayPostAFile:
    @pytest.mark.parametrize("command", ["gh pr comment -F x", "glab api p --input x", "gh api p --field a=@x"])
    def test_a_host_command_with_a_file_flag_matches(self, command):
        # Act
        result = mod.may_post_a_file(command)
        # Assert
        assert result is True

    @pytest.mark.parametrize("command", ["gh pr view 1", "cat -F x", "ghost --input x"])
    def test_any_other_command_does_not_match(self, command):
        # Act
        result = mod.may_post_a_file(command)
        # Assert
        assert result is False


class TestMain:
    @pytest.mark.parametrize("command", ["gh pr comment 1 -F old.md", "cat old.md | gh pr comment 1 -F -"])
    def test_a_blocked_command_exits_2_with_one_line(self, command):
        # Act
        code, errors = run(command)
        # Assert
        assert code == 2
        assert errors.startswith("cdk scratch-file-gate: old.md ")
        assert errors.count("\n") == 1
        assert "scratch-dir (mktemp -d)" in errors

    @pytest.mark.parametrize(("command", "tool"), [(f"gh pr comment 1 -F {NEW}", "Bash"), ("gh pr -F old.md", "Read")])
    def test_an_allowed_event_exits_0_with_no_output(self, command, tool):
        # Act
        result = run(command, tool=tool)
        # Assert
        assert result == (0, "")

    @pytest.mark.parametrize("text", ["", "not json", "[]", "{}", '{"tool_input":{"command":1}}', "[" * 100_000])
    def test_unreadable_input_exits_0(self, text):
        # Arrange
        errors = []
        # Act
        code = mod.main(mod.Deps(read_stdin=lambda: text, stderr=errors.append))
        # Assert
        assert (code, errors) == (0, [])


class TestEntry:
    @pytest.mark.parametrize(
        ("command", "code"),
        [("gh pr comment 1 -F x", 2), ("glab api p --input x", 2), ("ls -F", 0), ("gh pr view 1", 0)],
    )
    def test_an_unexpected_error_blocks_only_a_possible_file_post(self, monkeypatch, command, code):
        # Arrange
        errors = []
        event = json.dumps({"tool_input": {"command": command}})
        monkeypatch.setattr(mod, "violation", lambda *_: 1 / 0)
        # Act
        result = mod.entry(mod.Deps(read_stdin=lambda: event, stderr=errors.append))
        # Assert
        assert result == code
        assert len(errors) == (code == 2)

    def test_too_deep_nesting_blocks_a_file_post(self):
        # Arrange
        errors = []
        event = json.dumps({"tool_input": {"command": "gh pr comment -F x " + "$(" * 2000}})
        # Act
        result = mod.entry(mod.Deps(read_stdin=lambda: event, stderr=errors.append))
        # Assert
        assert result == 2
        assert errors[0].startswith("cdk scratch-file-gate: the command could not be checked")

    def test_a_failed_read_exits_0(self):
        # Arrange
        def read_stdin():
            raise OSError("closed")

        # Act
        result = mod.entry(mod.Deps(read_stdin=read_stdin, stderr=lambda _: None))
        # Assert
        assert result == 0

    def test_a_failed_stderr_write_still_blocks(self):
        # Arrange
        def stderr(_):
            raise OSError("closed")

        event = json.dumps({"tool_input": {"command": "gh pr comment 1 -F old.md"}})
        # Act
        result = mod.entry(mod.Deps(read_stdin=lambda: event, stderr=stderr))
        # Assert
        assert result == 2


@pytest.mark.parametrize(
    "command",
    [
        f"gh pr comment 1 -F - < <(cat {OLD})",
        f"{{ echo h; cat {OLD}; }} | gh pr comment 1 -F -",
        f"for f in a; do cat {OLD}; done | gh pr comment 1 -F -",
        f"if true; then cat {OLD}; fi | gh pr comment 1 -F -",
        f"(gh pr comment 1 -F -) < {OLD}",
        f"{{ gh pr comment 1 -F -; }} < {OLD}",
        f"while read x; do gh pr comment 1 -F -; done < {OLD}",
        f"gh pr comment 1 -F - <<EOF\nintro $(cat {OLD})\nEOF",
        f"gh pr comment 1 -F - <<EOF\n`cat {OLD}`\nEOF",
        f'eval "gh pr comment 1 -F {OLD}"',
        f"echo 1 | xargs -I{{}} gh pr comment {{}} -F {OLD}",
        f"gtimeout 30 gh pr comment 1 -F {OLD}",
        f'gh issue close 1 -c "$(cat {OLD})"',
        f'gh pr reopen 1 --comment "$(cat {OLD})"',
        f'glab mr merge 1 -d -m "$(cat {OLD})"',
        'gh pr comment 1 -F "C:\\Users\\a\\body.md"',
    ],
)
def test_an_indirect_read_of_an_old_file_is_blocked(command):
    # Act
    message = mod.violation(command, CWD)

    # Assert
    assert message is not None
    assert message.startswith("cdk scratch-file-gate:")


@pytest.mark.parametrize(
    "command",
    [
        "gh pr comment 1 -F - < <(echo hi)",
        f"gh pr comment 1 -F - < <(cat {NEW})",
        f"{{ echo h; cat {NEW}; }} | gh pr comment 1 -F -",
        f"cat {OLD}; {{ echo h; }} | gh pr comment 1 -F -",
        f"(gh pr comment 1 -F -) < {NEW}",
        f"gh pr comment 1 -F - <<'EOF'\n$(cat {OLD})\nEOF",
        f"gh pr comment 1 -F - <<EOF\nthe price is \\$(cat {OLD})\nEOF",
        "gh issue close 1 -c done",
        "gh pr review 1 -c --body ok",
        "glab mr merge 1 -d --yes",
        'gh pr comment 1 -F "C:\\Temp\\tmp.aB3dE9fG1h\\body.md"',
    ],
)
def test_an_indirect_read_that_posts_no_old_file_is_allowed(command):
    # Act
    message = mod.violation(command, CWD)

    # Assert
    assert message is None
