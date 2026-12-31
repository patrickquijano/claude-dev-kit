"""Policy: cherry-pick-commits writes only after its stops, forces signing, and leaves pushes and switches to others."""

from __future__ import annotations

import os
import re
import subprocess

import pytest
from support import ROOT, eval_case

SKILL = ROOT / "skills" / "cherry-pick-commits"
BODY = (SKILL / "SKILL.md").read_text(encoding="utf-8")
COMMANDS = (SKILL / "references" / "commands.md").read_text(encoding="utf-8")
ROWS = dict(re.findall(r"^\| `([a-z-]+)` (.*)$", COMMANDS, re.MULTILINE))
ALLOWED_TOOLS = re.search(r"^allowed-tools: (.*)$", BODY, re.MULTILINE).group(1)
SENSITIVE = COMMANDS.partition("\n## Sensitive names\n")[2].split("\n## ", 1)[0]
SECRET_NAMES = [
    ".env*",
    "*.env",
    "id_*",
    "*credentials*",
    "*secret*",
    "*.pem*",
    "*.key*",
    "*.p8",
    "*.p12",
    "*.pfx",
    "*.jks",
    "*.keystore",
    "*.tfstate*",
    "*.tfvars*",
    "*kubeconfig*",
    ".docker/config.json",
    ".netrc",
    ".npmrc",
    ".pgpass",
    ".pypirc",
    ".git-credentials",
]
PICK_OPTIONS = "-c merge.directoryRenames=false -c core.commentChar='^'"
NO_OUTPUT_OPTION = {"status", "rev-parse", "show-ref", "for-each-ref"}


def step(number):
    found = re.search(rf"^{number}\. \*\*[\s\S]*?(?=^{number + 1}\. \*\*|^## )", BODY, re.MULTILINE)
    return found.group(0) if found else ""


@pytest.mark.parametrize(
    ("number", "stop"),
    [
        (1, "uncommitted changes"),
        (1, "in progress"),
        (2, "unsafe branch name"),
        (2, "source and target are the same branch"),
        (2, "is not on origin"),
        (5, "local <target> differs from origin/<target>"),
        (5, "not on the temporary branch"),
        (6, "untracked local file in the way"),
        (9, "unknown git host"),
    ],
)
def test_each_step_states_its_stop(number, stop):
    # Act
    text = step(number)
    # Assert
    assert stop in text


@pytest.mark.parametrize(
    ("number", "rule"),
    [
        (1, "run every later row from there"),
        (2, "`default-branch` (with `origin/` cut off)"),
        (5, "Add the `Open:` items of both calls to this skill's, whatever their result."),
        (5, "Before 5.1, print the picked commits and `Branch: <starting branch> → <target>"),
        (6, "A picked commit keeps its original message even where the project's commit-message rules differ"),
        (7, "(such as a rename: `AU`, `UA`, `DD`) is not read or merged here"),
        (7, "offer only `Skip this commit` and `Abort`"),
    ],
)
def test_each_step_states_its_rule(number, rule):
    # Act
    text = step(number)
    # Assert
    assert rule in text


def test_an_early_end_still_reports():
    # Act
    intro = BODY.split("\n## Workflow\n", 1)[1].split("\n1. **", 1)[0]
    # Assert
    assert "A `stopped` or `nothing-to-do` result at any step skips to step 10." in intro


def test_the_unattended_flag_picks_no_commit():
    # Act
    text = step(4)
    # Assert
    assert "`--yes` → pick nothing: `Result: nothing-to-do`" in text


def test_the_commits_are_chosen_before_the_branch_is_made():
    # Act
    order = [BODY.index("**Select.**"), BODY.index("**Temporary branch.**"), BODY.index("**Cherry-pick.**")]
    # Assert
    assert order == sorted(order)


def test_every_pick_is_signed():
    # Act
    pick, resume = ROWS["cherry-pick"], ROWS["continue"]
    # Assert
    assert f"`git {PICK_OPTIONS} cherry-pick -S --no-rerere-autoupdate <full sha>...`" in pick
    assert "-c commit.gpgsign=true cherry-pick --continue`" in resume


def test_a_cloud_session_stops_before_anything_else_runs():
    # Act
    first = BODY.split("\n## Rules\n\n", 1)[1].split("\n", 1)[0]
    # Assert
    assert first.startswith("- Cloud session: first run `printenv CLAUDE_CODE_REMOTE`.")
    assert "`Stopped: 1: cloud session: " in first
    assert "nothing else runs" in first
    assert "cloud" not in step(1)


@pytest.mark.parametrize(
    ("number", "rule"),
    [
        (1, "`gpg-format` prints `ssh` and `allowed-signers` fails → `signatures cannot be verified`"),
        (1, "tell the user to set `gpg.ssh.allowedSignersFile` (never set it here)"),
        (4, "`pages` is `[]` with `commits` listed (more than 48, past 3 question calls) → ask once instead"),
        (4, "one question whose typed Other answer holds numbers or short shas from the printed list"),
        (4, "its options are how to type that answer and `Pick nothing`"),
        (4, "A typed Other answer, in either case,"),
        (1, "when it prints `HEAD`, record `detached at <short sha>` (`head-short`) instead"),
        (6, "Run `untracked-in-the-way` with the picked full shas. Non-empty `paths` → `Stopped: 6: untracked local"),
        (6, "because git overwrites an ignored file without asking, and an earlier pick can make a file ignored"),
        (7, "a pattern in `## Sensitive names` of `references/commands.md`"),
        (7, "a binary file (`binary-change` prints a line starting `-<tab>-`)"),
        (6, "Exit 1 or 2 → `Stopped: 6: <its message>`, with the empty temporary branch under `Open:`"),
        (6, "Run `picked-messages` with the picked full shas, then list a picked commit whose message breaks"),
        (7, "a base name or any path segment that matches, ignoring case,"),
        (7, "mode `120000` (symlink) or `160000` (submodule) on any side"),
        (8, "no cherry-pick in progress"),
        (8, "every `%G?` in `signatures` is `G` or `U`"),
        (8, "before any PR"),
    ],
)
def test_each_step_states_its_guard(number, rule):
    # Act
    text = step(number)
    # Assert
    assert rule in text


@pytest.mark.parametrize("pattern", SECRET_NAMES)
def test_a_secret_name_is_never_read_in_a_conflict(pattern):
    # Act
    text = SENSITIVE
    # Assert
    assert f"`{pattern}`" in text


@pytest.mark.parametrize(
    "rule",
    [
        "Never read a conflicted file with one of these names",
        "Patterns match the base name and any path segment, ignoring case",
        "a multi-segment entry matches by trailing path suffix",
        "A name with a trailing `.bak` or `.old` is also checked as its base name",
        "The list is best effort",
    ],
)
def test_the_sensitive_names_state_how_they_match(rule):
    # Act
    text = SENSITIVE
    # Assert
    assert rule in text


def test_a_conflicted_file_is_checked_before_it_is_read():
    # Act
    text = step(7)
    check = text.find("Before any Read or `picked-change` of a conflicted file, check its name, mode")
    binary = text.find("and content (`binary-change`)")
    read = text.find("Otherwise read each conflicted file and its `picked-change`")
    # Assert
    assert 0 <= check < binary < read


@pytest.mark.parametrize(
    ("row", "command"),
    [
        ("untracked-in-the-way", "`python3 ${CLAUDE_SKILL_DIR}/scripts/untracked_paths.py '<root>' <full sha>...`"),
        ("cherry-pick", f"`git {PICK_OPTIONS} cherry-pick -S --no-rerere-autoupdate <full sha>...`"),
        ("continue", f"`git {PICK_OPTIONS} -c core.editor=true -c commit.gpgsign=true cherry-pick --continue`"),
        ("skip", f"`git {PICK_OPTIONS} cherry-pick --skip`"),
        ("binary-change", "`git show --numstat --format= CHERRY_PICK_HEAD -- ':(literal)<file>'`"),
        ("head-short", "`git rev-parse --short HEAD`"),
        ("stage-file", "`git add -- ':(literal)<file>'`"),
        ("remove-file", "`git rm -- ':(literal)<file>'`"),
        ("picked-change", "`git show CHERRY_PICK_HEAD -- ':(literal)<file>'`"),
        ("conflict-modes", "`git ls-files -u -- ':(literal)<file>'`"),
        ("conflicted-files", "`git diff -z --name-only --diff-filter=U`"),
        ("picked-messages", "`git log --no-walk --format='%h%n%B' --end-of-options <full sha>...`"),
        ("gpg-format", "`git config --get gpg.format`"),
        ("allowed-signers", "`git config --get gpg.ssh.allowedSignersFile`"),
    ],
)
def test_each_row_runs_its_command(row, command):
    # Act
    text = ROWS.get(row, "")
    # Assert
    assert text.startswith(f"| {command} |")


@pytest.mark.parametrize("phrase", ["NUL-separated", "exactly as printed"])
def test_the_conflicted_names_are_read_unquoted(phrase):
    # Act
    text = ROWS["conflicted-files"]
    # Assert
    assert phrase in text


def unbounded_bash_grants(allowed):
    specifiers = re.findall(r"\bBash\b(?:\(([^)]*)\))?", allowed)
    return [specifier for specifier in specifiers if specifier.strip() in ("", "*")]


def test_every_bash_grant_names_a_command():
    # Act
    found = unbounded_bash_grants(ALLOWED_TOOLS)
    # Assert
    assert found == []


@pytest.mark.parametrize("grant", ["Bash", "Bash(*)", "Bash()"])
def test_an_unbounded_bash_grant_is_caught(grant):
    # Act
    found = unbounded_bash_grants(f"Read {grant} Bash(git log *)")
    # Assert
    assert len(found) == 1


@pytest.mark.parametrize(
    "grant",
    [
        "Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/untracked_paths.py *)",
        "Bash(git ls-files -u -- *)",
        "Bash(git config --get gpg.format)",
        "Bash(git config --get gpg.ssh.allowedSignersFile)",
    ],
)
def test_each_new_read_is_pre_approved(grant):
    # Act
    allowed = ALLOWED_TOOLS
    # Assert
    assert grant in allowed


def test_no_command_needs_a_shell_escape_that_the_bash_tool_refuses():
    # Act
    found = re.search(r"\$'", COMMANDS)
    # Assert
    assert found is None


def test_no_command_pushes_or_bypasses_a_guard():
    # Act
    found = re.search(r"git push|--no-verify|--no-gpg-sign|reset --hard|gpgsign=false", COMMANDS)
    # Assert
    assert found is None


@pytest.mark.parametrize("command", ["cherry-pick", "add", "rm", "fetch", "push"])
def test_no_write_is_pre_approved(command):
    # Act
    allowed = ALLOWED_TOOLS
    # Assert
    assert f"Bash(git {command}" not in allowed


def test_only_the_read_only_git_commands_are_pre_approved():
    # Arrange
    read_only = {
        "Bash(git status *)",
        "Bash(git rev-parse *)",
        "Bash(git remote get-url origin)",
        "Bash(git symbolic-ref --short refs/remotes/origin/HEAD)",
        "Bash(git config --get gpg.format)",
        "Bash(git config --get gpg.ssh.allowedSignersFile)",
        "Bash(git for-each-ref *)",
        "Bash(git show-ref *)",
        "Bash(git rev-list --count --end-of-options *)",
        "Bash(git log -1 --format='%h %s' CHERRY_PICK_HEAD)",
        "Bash(git log --no-walk --format='%h%n%B' --end-of-options *)",
        "Bash(git log --format='%h %G? %s' --end-of-options *)",
        "Bash(git ls-files -u -- *)",
        "Bash(git diff -z --name-only --diff-filter=U)",
        "Bash(git diff --cached --quiet)",
        "Bash(git show CHERRY_PICK_HEAD -- *)",
        "Bash(git show --numstat --format= CHERRY_PICK_HEAD -- *)",
    }
    # Act
    granted = set(re.findall(r"Bash\(git\b[^)]*\)", ALLOWED_TOOLS))
    # Assert
    assert granted == read_only


def open_git_grants(allowed):
    """Wildcard git grants that could take `--output=<file>`."""
    return [
        grant
        for grant in re.findall(r"Bash\(git [^)]*\*\)", allowed)
        if not grant.endswith((" -- *)", " --end-of-options *)"))
        and grant.removeprefix("Bash(git ").split()[0] not in NO_OUTPUT_OPTION
    ]


def test_no_git_grant_can_take_an_output_file():
    # Act
    found = open_git_grants(ALLOWED_TOOLS)
    # Assert
    assert found == []


@pytest.mark.parametrize("grant", ["Bash(git log *)", "Bash(git rev-list *)", "Bash(git diff --stat *)"])
def test_an_open_git_grant_is_caught(grant):
    # Act
    found = open_git_grants(f"Read {grant} Bash(git status *)")
    # Assert
    assert found == [grant]


@pytest.mark.parametrize(
    "row",
    [
        "picked-head",
        "picked-messages",
        "signatures",
        "unpushed-source",
        "new-commits",
        "conflicted-files",
        "staged-empty",
        "picked-change",
        "binary-change",
        "conflict-modes",
    ],
)
def test_each_read_row_is_matched_by_a_grant(row):
    # Arrange
    command = re.match(r"\| `([^`]+)` \|", ROWS[row]).group(1)
    grants = re.findall(r"Bash\((git [^)]*)\)", ALLOWED_TOOLS)
    # Act
    matched = [grant for grant in grants if re.fullmatch(re.escape(grant).replace(r"\*", ".*"), command)]
    # Assert
    assert matched


@pytest.mark.parametrize("row", ["cherry-pick", "continue", "skip"])
@pytest.mark.parametrize("option", ["-c merge.directoryRenames=false", "-c core.commentChar='^'"])
def test_each_applying_row_sets_the_pick_options(row, option):
    # Act
    text = ROWS[row]
    # Assert
    assert option in text


def pick_config(row):
    """The row's two pick options as git arguments, without the shell quotes."""
    found = re.findall(r"-c ((?:merge\.directoryRenames|core\.commentChar)=\S+)", ROWS[row])
    assert len(found) == 2
    return [part for value in found for part in ("-c", value.replace("'", ""))]


def git(repo, *args, check=True):
    env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    env |= {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
    identity = ["-c", "user.name=Test", "-c", "user.email=test@example.com"]
    return subprocess.run(
        ["git", *identity, *args],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
        check=check,
    )


def commit_files(repo, files, *messages):
    for name, content in files.items():
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(content, encoding="utf-8")
    git(repo, "add", "--", *files)
    git(repo, "commit", "-q", *[part for message in messages for part in ("-m", message)])


def test_a_pick_leaves_an_ignored_file_in_a_renamed_directory(tmp_path):
    # Arrange
    git(tmp_path, "init", "-q", "-b", "main")
    commit_files(tmp_path, {"old/a": "a\n", "old/z": "z\n"}, "base")
    git(tmp_path, "switch", "-q", "-c", "src")
    commit_files(tmp_path, {"old/n": "picked\n"}, "add n")
    picked = git(tmp_path, "rev-parse", "HEAD").stdout.strip()
    git(tmp_path, "switch", "-q", "main")
    git(tmp_path, "mv", "old", "new")
    git(tmp_path, "commit", "-q", "-m", "rename")
    exclude = tmp_path / ".git" / "info" / "exclude"
    exclude.parent.mkdir(exist_ok=True)
    exclude.write_text("new/n\n", encoding="utf-8")
    (tmp_path / "new" / "n").write_text("local\n", encoding="utf-8")
    # Act
    result = git(tmp_path, *pick_config("cherry-pick"), "cherry-pick", picked, check=False)
    # Assert
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "new" / "n").read_text(encoding="utf-8") == "local\n"


def test_a_continued_pick_keeps_a_message_line_that_starts_with_a_hash(tmp_path):
    # Arrange
    git(tmp_path, "init", "-q", "-b", "main")
    commit_files(tmp_path, {"f": "base\n"}, "base")
    git(tmp_path, "switch", "-q", "-c", "src")
    commit_files(tmp_path, {"f": "src\n"}, "change f", "#123 fixed")
    picked = git(tmp_path, "rev-parse", "HEAD").stdout.strip()
    original = git(tmp_path, "log", "-1", "--format=%B").stdout
    git(tmp_path, "switch", "-q", "main")
    commit_files(tmp_path, {"f": "main\n"}, "change f on main")
    stopped = git(tmp_path, *pick_config("cherry-pick"), "cherry-pick", picked, check=False)
    assert stopped.returncode != 0
    (tmp_path / "f").write_text("merged\n", encoding="utf-8")
    git(tmp_path, "add", "--", "f")
    # Act
    git(tmp_path, *pick_config("continue"), "-c", "core.editor=true", "cherry-pick", "--continue")
    # Assert
    assert git(tmp_path, "log", "-1", "--format=%B").stdout == original


def test_the_guards_run_before_the_cherry_pick():
    # Arrange
    text = step(6)
    # Act
    order = [
        text.find("Run `untracked-in-the-way`"),
        text.find("Run `picked-messages`"),
        text.find("Run one `cherry-pick` with every picked full sha"),
    ]
    # Assert
    assert -1 not in order
    assert order == sorted(order)


@pytest.mark.parametrize("skill", ["open-github-pull-request", "open-gitlab-merge-request"])
def test_the_pr_step_hands_the_target_to_the_owning_skill(skill):
    # Act
    text = step(9)
    # Assert
    assert f"invoke the `cdk:{skill}` skill" in text
    assert "Always pass `--base <target>`" in text
    assert "--yes" not in text


@pytest.mark.parametrize(
    "rule",
    [
        r"^- Subagent hand-off: .*`cdk:switch-branch`.*step 5",
        r"^- Subagent hand-off: .*in the foreground",
        r"^- Subagent hand-off: .*Agent tool unavailable → invoke the skill in this session",
        r"^- Subagent hand-off: .*A return that holds a `Result:` line is the report, whatever text surrounds it",
        r"^- Subagent hand-off: .*`head-sha` equals `target-sha` after the first call .*, go on to 5\.3",
        r"^- Subagent hand-off: .*said in the prompt, never put in the input",
        r"^- Subagent hand-off: .*starts with `chore/cherry-pick-`, .*do not repeat the call",
        r"^- Subagent hand-off: .*`Stopped: 5: cdk:switch-branch missing or failed`",
    ],
)
def test_the_switches_run_in_a_subagent_so_their_reports_cannot_end_the_run(rule):
    # Act
    found = re.search(rule, BODY, re.MULTILINE)
    # Assert
    assert found is not None


@pytest.mark.parametrize("number", [5, 9])
def test_a_called_skills_report_never_ends_the_run(number):
    # Act
    text = step(number)
    # Assert
    assert "return value" in text
    assert "in the same turn" in text


def test_the_evals_start_with_the_no_skill_baseline():
    # Act
    text = (SKILL / "references" / "evals.md").read_text(encoding="utf-8")
    ids = re.findall(r"^\| ([a-z0-9-]*[a-z0-9]) \|", text, re.MULTILINE)
    # Assert
    assert next(name for name in ids if name != "id") == "baseline-no-skill"


@pytest.mark.parametrize(
    "case",
    [
        "pick-two-of-three",
        "answer-order",
        "already-ported",
        "nothing-picked",
        "dirty-tree",
        "local-target-ahead",
        "conflict-resolved",
        "conflict-skipped",
        "conflict-abort",
        "ignored-file-in-the-way",
        "yes-picks-nothing",
        "non-default-target",
        "gitlab-origin",
        "unknown-host",
        "unsafe-branch-name",
        "cannot-interact",
        "nested-report-continues",
        "report-form-ignored",
        "cloud-session",
        "ssh-signers-unset",
        "more-than-48-commits",
        "untracked-in-the-way",
        "untracked-parent-in-the-way",
        "untracked-glob-name",
        "gitignore-in-an-earlier-pick",
        "directory-renamed-on-target",
        "hash-line-in-message",
        "conflict-binary",
        "detached-start",
        "message-breaks-rule",
        "conflict-secret-name",
        "conflict-symlink",
    ],
)
def test_the_evals_cover_each_route(case):
    # Act
    row = eval_case("skills/cherry-pick-commits", case)
    # Assert
    assert row.count("|") >= 5
