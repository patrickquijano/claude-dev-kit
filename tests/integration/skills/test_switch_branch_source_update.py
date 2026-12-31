"""Policy: switch-branch fetches and fast-forwards the source branch, and never rewrites or merges it."""

from __future__ import annotations

import os
import re
import subprocess

import pytest
from support import ROOT, eval_case

SKILL = ROOT / "skills" / "switch-branch"
ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
CASES = [
    "source-behind-updates",
    "source-diverged-asks",
    "source-diverged-yes-stops",
    "source-diverged-caller-continues",
    "source-refused-caller-continues",
    "source-overlap-keeps-changes",
    "fetch-failed-stops",
    "existing-branch-switches",
    "existing-branch-origin-only",
    "existing-branch-diverged",
    "existing-branch-unsafe-name",
    "existing-branch-from-detached",
]


def skill():
    return (SKILL / "SKILL.md").read_text(encoding="utf-8")


def command(name):
    text = (SKILL / "references" / "commands.md").read_text(encoding="utf-8")
    found = re.search(rf"^\| `{name}` \| `([^`]+)` \|", text, re.MULTILINE)
    return found.group(1) if found else ""


def step(number):
    found = re.search(rf"^{number}\. \*\*[\s\S]*?(?=^\d+\. \*\*|^## )", skill(), re.MULTILINE)
    return found.group(0) if found else ""


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("fetch", "git fetch --prune origin"),
        ("behind-ahead", "git rev-list --left-right --count 'HEAD...refs/remotes/origin/<branch>'"),
        ("fast-forward", "git merge --ff-only --no-autostash --no-overwrite-ignore 'refs/remotes/origin/<branch>'"),
        ("switch-existing", "git switch --no-overwrite-ignore '<branch>'"),
        ("switch-track", "git switch --no-overwrite-ignore --track 'origin/<branch>'"),
    ],
)
def test_each_update_and_switch_command_is_exact(name, expected):
    # Act
    found = command(name)

    # Assert
    assert found == expected


@pytest.mark.parametrize("grant", ["git fetch", "git merge", "git switch", "git pull"])
def test_no_write_is_pre_approved(grant):
    # Act
    tools = re.search(r"^allowed-tools: (.*)$", skill(), re.MULTILINE).group(1)

    # Assert
    assert grant not in tools


def test_the_fetch_runs_before_the_base_and_the_commit_count():
    # Act
    text = step(2)

    # Assert
    assert -1 < text.find("`fetch`") < text.find("Base =") < text.find("`unique-commits`")


def test_the_fast_forward_runs_before_unstage_and_switch():
    # Act
    text = step(6)

    # Assert
    assert -1 < text.find("`fast-forward`") < text.find("`unstage`") < text.find("Run `switch`")


@pytest.mark.parametrize(
    "rule",
    [
        "`Stop (Recommended)` | `Continue without updating`",
        "`Stopped: 5: source branch diverged from origin`",
        "a caller's `Switch only` → continue",
    ],
)
def test_a_diverged_source_asks_stops_or_continues(rule):
    # Act
    text = step(5)

    # Assert
    assert rule in text


@pytest.mark.parametrize(
    "rule",
    [
        "`Stop` or `--yes` → `Result: stopped`, `Stopped: 6: source branch not updated: <exact error line>`",
        "a caller's `Switch only` → continue and list `source not updated: <exact error line>` under `Open:`",
        "never push on this route",
    ],
)
def test_a_refused_update_stops_or_continues_and_the_existing_route_never_pushes(rule):
    # Act
    text = step(6)

    # Assert
    assert rule in text


def test_a_failed_fetch_stops_the_run():
    # Act
    text = step(2)

    # Assert
    assert "failure → `Result: stopped`, `Stopped: 2: fetch failed: <exact error line>`" in text


def test_the_rules_forbid_every_other_way_to_update():
    # Act
    rule = re.search(r"^- Update only by fast-forward: .*$", skill(), re.MULTILINE)

    # Assert
    assert rule is not None
    assert "never a merge commit, rebase, stash, or reset" in rule.group(0)


@pytest.mark.parametrize(
    "case",
    ["Detached", "no commits yet", "no origin", "no `refs/remotes/origin/<current>`"],
)
def test_a_source_without_an_origin_branch_has_nothing_to_update(case):
    # Act
    found = re.search(r"Source = the current branch\. ([^→]*) → nothing to update, with that reason", step(2))

    # Assert
    assert found is not None
    assert case in found.group(1)


def test_an_unsafe_branch_name_skips_the_update():
    # Act
    rule = re.search(r"^- Update only by fast-forward: .*$", skill(), re.MULTILINE)

    # Assert
    assert rule is not None
    assert "`source not updated: unsafe branch name` under `Open:`" in rule.group(0)


@pytest.mark.parametrize("rule", ["`^[A-Za-z0-9._/+-]+$`", "holds no `..`", "does not start with `-`"])
def test_the_rules_check_a_branch_name_before_it_reaches_a_command(rule):
    # Act
    found = re.search(r"^- Update only by fast-forward: .*$", skill(), re.MULTILINE)

    # Assert
    assert found is not None
    assert rule in found.group(0)


def test_an_unsafe_name_stops_the_run_and_never_becomes_a_new_branch():
    # Act
    text = step(3)

    # Assert
    assert "`Stopped: 3: unsafe branch name`, never a new branch" in text


def test_the_carried_commits_are_counted_again_after_the_update():
    # Act
    text = step(6)

    # Assert
    assert -1 < text.find("`fast-forward`") < text.find("then `unique-commits` again") < text.find("`unstage`")


def test_the_rules_name_each_write_kept_out_of_the_allowed_tools():
    # Act
    found = re.search(r"^- (.*) stay out of `allowed-tools`", skill(), re.MULTILINE)

    # Assert
    assert found is not None
    assert {"`fetch`", "`fast-forward`", "`switch-existing`", "`switch-track`"} <= set(re.findall(r"`[^`]+`", found[1]))


def test_a_calling_skill_never_takes_the_existing_branch_route():
    # Act
    text = step(3)

    # Assert
    assert "a caller's `Switch only` never takes this route" in text


def test_the_existing_branch_route_prints_its_effects_before_it_writes():
    # Act
    route = step(6).partition("Existing branch (from step 3)")[2]

    # Assert
    assert -1 < route.find("First print") < route.find("`switch-existing`") < route.find("`fast-forward`")


def test_the_existing_branch_route_checks_a_detached_head_before_the_switch():
    # Act
    route = step(6).partition("Existing branch (from step 3)")[2]

    # Assert
    assert -1 < route.find("`refs-with-head`") < route.find("`switch-existing`")


def test_output_has_one_source_updated_line():
    # Act
    block = re.search(r"^## Output\n+```text\n([\s\S]*?)```", skill(), re.MULTILINE).group(1)

    # Assert
    assert len(re.findall(r"^Source updated: .*", block, re.MULTILINE)) == 1


def test_evals_cover_the_update_cases():
    # Act
    missing = [case for case in CASES if not eval_case("skills/switch-branch", case)]

    # Assert
    assert missing == []


def git(cwd, *args):
    base = ["git", "-c", "user.name=T", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
    return subprocess.run([*base, *args], cwd=cwd, capture_output=True, text=True, timeout=30, check=True, env=ENV)


def run_row(cwd, name, branch="main"):
    return subprocess.run(
        ["sh", "-c", command(name).replace("<branch>", branch)],
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
        env=ENV,
    )


@pytest.fixture
def behind(tmp_path):
    """A clone whose `main` is one commit behind origin; that commit changes `a.txt` only."""
    git(tmp_path, "init", "-q", "--bare", "-b", "main", "origin.git")
    git(tmp_path, "clone", "-q", "origin.git", "work")
    work = tmp_path / "work"
    git(work, "switch", "-c", "main")
    for name in ("a.txt", "b.txt"):
        (work / name).write_text("one\n", encoding="utf-8")
    git(work, "add", ".")
    git(work, "commit", "-qm", "one")
    git(work, "push", "-q", "-u", "origin", "main")
    git(tmp_path, "clone", "-q", "origin.git", "other")
    (tmp_path / "other" / "a.txt").write_text("two\n", encoding="utf-8")
    git(tmp_path / "other", "commit", "-qam", "two")
    git(tmp_path / "other", "push", "-q")
    return work


def test_the_rows_update_a_source_that_is_behind_and_keep_staged_edits(behind):
    # Arrange
    (behind / "b.txt").write_text("mine\n", encoding="utf-8")
    git(behind, "add", "b.txt")
    run_row(behind, "fetch")

    # Act
    result = run_row(behind, "fast-forward")

    # Assert
    assert result.returncode == 0
    assert run_row(behind, "behind-ahead").stdout.split() == ["0", "0"]
    assert git(behind, "status", "--porcelain").stdout == "M  b.txt\n"


def test_a_refused_fast_forward_keeps_the_edits_and_makes_no_stash(behind):
    # Arrange
    git(behind, "config", "merge.autoStash", "true")
    (behind / "a.txt").write_text("mine\n", encoding="utf-8")
    run_row(behind, "fetch")

    # Act
    result = run_row(behind, "fast-forward")

    # Assert
    assert result.returncode != 0
    assert (behind / "a.txt").read_text(encoding="utf-8") == "mine\n"
    assert git(behind, "stash", "list").stdout == ""


def test_a_diverged_source_is_never_merged(behind):
    # Arrange
    (behind / "c.txt").write_text("mine\n", encoding="utf-8")
    git(behind, "add", "c.txt")
    git(behind, "commit", "-qm", "mine")
    before = git(behind, "rev-parse", "HEAD").stdout
    run_row(behind, "fetch")

    # Act
    result = run_row(behind, "fast-forward")

    # Assert
    assert result.returncode != 0
    assert run_row(behind, "behind-ahead").stdout.split() == ["1", "1"]
    assert git(behind, "rev-parse", "HEAD").stdout == before


@pytest.mark.parametrize(("orphan", "found"), [(False, True), (True, False)])
def test_the_row_tells_a_commit_on_no_branch_from_one_on_a_branch(behind, orphan, found):
    # Arrange
    git(behind, "switch", "--detach")
    if orphan:
        git(behind, "commit", "--allow-empty", "-qm", "orphan")

    # Act
    result = run_row(behind, "refs-with-head")

    # Assert
    assert (result.stdout.strip() != "") is found


def test_a_stash_on_an_orphan_commit_does_not_count_as_a_branch(behind):
    # Arrange
    git(behind, "switch", "--detach")
    git(behind, "commit", "--allow-empty", "-qm", "orphan")
    (behind / "a.txt").write_text("mine\n", encoding="utf-8")
    git(behind, "stash")

    # Act
    result = run_row(behind, "refs-with-head")

    # Assert
    assert result.returncode == 0
    assert result.stdout == ""


def test_the_fetch_drops_a_branch_deleted_on_origin(behind):
    # Arrange
    git(behind, "push", "-q", "origin", "main:feat/gone")
    git(behind.parent / "other", "push", "-q", "origin", "--delete", "feat/gone")

    # Act
    result = run_row(behind, "fetch")

    # Assert
    assert result.returncode == 0
    assert git(behind, "for-each-ref", "refs/remotes/origin/feat").stdout == ""


@pytest.fixture
def ignored(behind):
    """`behind`, with an ignored `local.cfg` that origin tracks on both `main` and `feat/cfg`."""
    other = behind.parent / "other"
    (other / "local.cfg").write_text("theirs\n", encoding="utf-8")
    git(other, "add", "local.cfg")
    git(other, "commit", "-qm", "cfg")
    git(other, "push", "-q", "origin", "main", "main:feat/cfg")
    (behind / ".git" / "info" / "exclude").write_text("local.cfg\n", encoding="utf-8")
    (behind / "local.cfg").write_text("mine\n", encoding="utf-8")
    run_row(behind, "fetch")
    return behind


@pytest.mark.parametrize(
    ("name", "branch"), [("fast-forward", "main"), ("switch-existing", "feat/cfg"), ("switch-track", "feat/cfg")]
)
def test_no_row_overwrites_an_ignored_local_file(ignored, name, branch):
    # Arrange
    if name == "switch-existing":
        git(ignored, "branch", "feat/cfg", "origin/feat/cfg")

    # Act
    result = run_row(ignored, name, branch)

    # Assert
    assert result.returncode != 0
    assert "local.cfg" in result.stderr
    assert (ignored / "local.cfg").read_text(encoding="utf-8") == "mine\n"
    assert git(ignored, "branch", "--show-current").stdout == "main\n"
