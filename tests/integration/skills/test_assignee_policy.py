"""Policy: the open PR and MR skills assign the current user only when nobody is assigned, and never block on it."""

from __future__ import annotations

import re

import pytest
from support import ROOT, eval_case

GITHUB = "open-github-pull-request"
GITLAB = "open-gitlab-merge-request"
SKILLS = {GITHUB: "PR", GITLAB: "MR"}
USERS = {GITHUB: "<login>", GITLAB: "<username>"}
CASES = [
    "assignee-set-on-create",
    "assignee-existing-kept",
    "assignee-already-me",
    "assignee-no-permission",
    "assignee-not-applied",
    "assignee-named-other",
    "assignee-asked-none",
    "assignee-read-failed",
    "assignee-user-unknown",
]
# A command or MCP hint that removes assignees, or that lets a bad assignee fail the create.
FORBIDDEN = [
    r"--remove-assignee|--unassign",
    r"issue_write|assignee_ids",
    r"-X (PUT|PATCH|DELETE)[^|]*assignees",
    r"\b(pr|mr) create\b[^|]*--assignee",
    r"pulls -F[^|]*assignees",
]


def read(skill, path):
    return (ROOT / "skills" / skill / path).read_text(encoding="utf-8")


def rows(skill, name):
    return [line for line in read(skill, "references/commands.md").splitlines() if line.startswith(f"| `{name}` ")]


def step_ten(skill):
    found = re.search(r"^10\. \*\*Assignee\.\*\*[\s\S]*?(?=^## )", read(skill, "SKILL.md"), re.MULTILINE)
    return found.group(0) if found else ""


@pytest.mark.parametrize(("skill", "noun"), SKILLS.items())
@pytest.mark.parametrize(
    "rule",
    [
        "only when nobody is assigned",
        "never remove or replace",
        "Ask no question about the assignee",
        "never blocks the {noun}",
        "keep the {noun} and list the reason under `Open:`",
    ],
)
def test_the_assignee_rule_states_each_guard(skill, noun, rule):
    # Act
    found = re.search(r"^- Assignee: .*$", read(skill, "SKILL.md"), re.MULTILINE)

    # Assert
    assert found is not None
    assert rule.format(noun=noun) in found.group(0)


@pytest.mark.parametrize("skill", SKILLS)
@pytest.mark.parametrize("pattern", FORBIDDEN)
def test_no_command_removes_or_replaces_an_assignee(skill, pattern):
    # Arrange
    commands = read(skill, "references/commands.md")

    # Act
    found = [line for line in commands.splitlines() if line.startswith("| `") and re.search(pattern, line)]

    # Assert
    assert rows(skill, "assignee-add") != []
    assert found == []


@pytest.mark.parametrize(("skill", "count"), [(GITHUB, 2), (GITLAB, 1)])
@pytest.mark.parametrize("name", ["current-user", "assignee-add"])
def test_every_route_has_the_assignee_rows(skill, count, name):
    # Act
    found = rows(skill, name)

    # Assert
    assert len(found) == count


@pytest.mark.parametrize(
    ("skill", "command"),
    [
        (GITHUB, "gh pr edit <n> --repo <owner>/<repo> --add-assignee '@me'"),
        (GITHUB, "gh api -X POST repos/<owner>/<repo>/issues/<n>/assignees -f 'assignees[]=<login>'"),
        (GITLAB, "glab mr update <iid> -R <url> --assignee '+<username>' --yes"),
    ],
)
def test_each_assignee_command_only_adds(skill, command):
    # Act
    found = "\n".join(rows(skill, "assignee-add"))

    # Assert
    assert f"`{command}`" in found


@pytest.mark.parametrize("skill", SKILLS)
def test_a_read_without_the_assignees_field_never_counts_as_nobody_assigned(skill):
    # Act
    text = step_ten(skill)

    # Assert
    assert "no `assignees` field → run its Command" in text


@pytest.mark.parametrize(("skill", "user"), USERS.items())
def test_someone_already_assigned_means_no_write(skill, user):
    # Act
    text = step_ten(skill)

    # Assert
    assert f"Someone is assigned → no write, `Assignee: {user} (already set)`" in text


def test_the_gitlab_mcp_write_that_replaces_the_list_needs_an_empty_one():
    # Act
    text = read(GITLAB, "SKILL.md")

    # Assert
    assert "sent only when `mr-get` showed nobody assigned" in text


@pytest.mark.parametrize(
    ("login", "valid"), [("mona", True), ("mona_acme", True), ("app[bot]", True), ("a';id", False)]
)
def test_each_github_login_pattern_takes_managed_users_and_no_shell_text(login, valid):
    # Arrange
    patterns = [re.search(r"matches `([^`]+)`", row).group(1) for row in rows(GITHUB, "current-user")]

    # Act
    found = [bool(re.search(pattern, login)) for pattern in patterns]

    # Assert
    assert found == [valid, valid]


def test_the_github_read_returns_the_assignees():
    # Act
    found = rows(GITHUB, "pr-get")

    # Assert
    assert len(found) == 2
    assert all("assignees" in row for row in found)


@pytest.mark.parametrize("skill", SKILLS)
def test_no_assignee_write_is_pre_approved(skill):
    # Act
    tools = re.search(r"^allowed-tools: (.*)$", read(skill, "SKILL.md"), re.MULTILINE).group(1)

    # Assert
    assert not re.search(r"pr edit|mr update|save_merge_request|issue_write|gh api", tools)


@pytest.mark.parametrize("skill", SKILLS)
@pytest.mark.parametrize("rule", ["un `assignee-add` once", "A failure → no retry", "-get` again"])
def test_the_step_writes_once_and_reads_back(skill, rule):
    # Act
    text = step_ten(skill)

    # Assert
    assert rule in text


@pytest.mark.parametrize("skill", SKILLS)
def test_a_failed_first_read_writes_nothing(skill):
    # Act
    text = step_ten(skill)

    # Assert
    assert "ailed read → no write, `Assignee: none`, `assignee not set: <error line>`" in text


@pytest.mark.parametrize("skill", SKILLS)
def test_the_labels_step_never_ends_the_run_before_the_assignee(skill):
    # Act
    step = re.search(r"^9\. \*\*Labels\.\*\*[\s\S]*?(?=^10\. )", read(skill, "SKILL.md"), re.MULTILINE).group(0)

    # Assert
    assert "stop here" not in step
    assert step.count("go to step 10") == 2


@pytest.mark.parametrize("skill", SKILLS)
def test_the_planned_assignee_is_printed_before_any_write(skill):
    # Act
    step = re.search(r"^7\. \*\*Submit\.\*\*.*$", read(skill, "SKILL.md"), re.MULTILINE).group(0)

    # Assert
    assert -1 < step.find("the planned assignee") < step.find("Then `push`")


@pytest.mark.parametrize(("skill", "user"), USERS.items())
def test_output_has_one_assignee_line(skill, user):
    # Act
    block = re.search(r"^## Output\n+```text\n([\s\S]*?)```", read(skill, "SKILL.md"), re.MULTILINE).group(1)

    # Assert
    assert re.findall(r"^Assignee: .*", block, re.MULTILINE) == [f"Assignee: {user} | {user} (already set) | none"]


@pytest.mark.parametrize("skill", SKILLS)
def test_evals_cover_the_assignee_cases(skill):
    # Act
    missing = [case for case in CASES if not eval_case(f"skills/{skill}", case)]

    # Assert
    assert missing == []
