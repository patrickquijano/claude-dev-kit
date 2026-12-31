"""Policy: the open PR and MR skills only add labels that exist, and a label problem never blocks them."""

from __future__ import annotations

import re

import pytest
from support import ROOT, eval_case

GITHUB = "open-github-pull-request"
GITLAB = "open-gitlab-merge-request"
SKILLS = {GITHUB: "PR", GITLAB: "MR"}
CASES = [
    "label-clear-fit",
    "label-no-fit",
    "label-none-in-repo",
    "label-named-missing",
    "label-update-keeps-existing",
    "label-no-permission",
    "label-unsafe-name",
]
# A command or MCP hint that creates, removes, or replaces labels, or that lets a bad label fail the create.
FORBIDDEN = [
    r"\blabel (create|delete|edit|clone)\b",
    r"--remove-label|--unlabel|-u '<label>'",
    r"-X (PUT|PATCH|DELETE)[^|]*labels",
    r"issue_write|remove_labels",
    r"\b(pr|mr) create\b[^|]*(--label| -l )",
    r"pulls -F[^|]*labels",
]


def read(skill, path):
    return (ROOT / "skills" / skill / path).read_text(encoding="utf-8")


def labels_rule(skill):
    found = re.search(r"^- Labels: .*$", read(skill, "SKILL.md"), re.MULTILINE)
    return found.group(0) if found else ""


def rows(skill, name):
    return [line for line in read(skill, "references/commands.md").splitlines() if line.startswith(f"| `{name}` ")]


@pytest.mark.parametrize(("skill", "noun"), SKILLS.items())
@pytest.mark.parametrize(
    "rule",
    [
        "clearly fits",
        "do not guess",
        "no fit → add none",
        "the user names that does not exist goes under `Open:`",
        "never create it",
        "never remove or replace",
        "never block the {noun}",
        "keep the {noun} and list the reason under `Open:`",
    ],
)
def test_the_labels_rule_states_each_guard(skill, noun, rule):
    # Act
    text = labels_rule(skill)

    # Assert
    assert rule.format(noun=noun) in text


@pytest.mark.parametrize("skill", SKILLS)
@pytest.mark.parametrize("pattern", FORBIDDEN)
def test_no_command_creates_removes_or_replaces_a_label(skill, pattern):
    # Arrange
    commands = read(skill, "references/commands.md")

    # Act
    found = [line for line in commands.splitlines() if line.startswith("| `") and re.search(pattern, line)]

    # Assert
    assert rows(skill, "label-add") != []
    assert found == []


@pytest.mark.parametrize("skill", SKILLS)
@pytest.mark.parametrize("name", ["create", "update", "label-add"])
def test_no_write_row_passes_the_mcp_field_that_replaces_the_labels(skill, name):
    # Act
    hints = [line.split("|")[2] for line in rows(skill, name)]

    # Assert
    assert [hint for hint in hints if "`labels`" in hint] == []


@pytest.mark.parametrize(("skill", "count"), [(GITHUB, 2), (GITLAB, 1)])
@pytest.mark.parametrize("name", ["label-list", "label-add"])
def test_every_route_has_the_label_rows(skill, count, name):
    # Act
    found = rows(skill, name)

    # Assert
    assert len(found) == count


def test_the_gitlab_mcp_route_adds_and_never_sets_the_whole_list():
    # Act
    row = rows(GITLAB, "label-add")

    # Assert
    assert "add_labels" in "".join(row)


@pytest.mark.parametrize(("skill", "cli"), [(GITHUB, "gh"), (GITLAB, "glab")])
def test_only_the_label_read_is_pre_approved(skill, cli):
    # Arrange
    text = read(skill, "SKILL.md")

    # Act
    tools = re.search(r"^allowed-tools: (.*)$", text, re.MULTILINE).group(1)

    # Assert
    assert f"Bash({cli} label list *)" in tools
    assert not re.search(r"label create|pr edit|mr update|save_merge_request|issue_write|gh api", tools)


@pytest.mark.parametrize("skill", SKILLS)
def test_output_has_one_labels_line(skill):
    # Act
    block = re.search(r"^## Output\n+```text\n([\s\S]*?)```", read(skill, "SKILL.md"), re.MULTILINE).group(1)

    # Assert
    assert re.findall(r"^Labels: .*", block, re.MULTILINE) == ["Labels: <labels added> | none"]


@pytest.mark.parametrize(
    ("skill", "cases"),
    [(GITHUB, CASES), (GITLAB, [*CASES, "label-scoped-key-kept"])],
)
def test_evals_cover_the_label_cases(skill, cases):
    # Act
    missing = [case for case in cases if not eval_case(f"skills/{skill}", case)]

    # Assert
    assert missing == []


@pytest.mark.parametrize("skill", SKILLS)
def test_nothing_left_to_add_writes_nothing(skill):
    # Act
    step = re.search(r"^9\. \*\*[\s\S]*?(?=^## )", read(skill, "SKILL.md"), re.MULTILINE).group(0)

    # Assert
    assert "None left → `Labels: none`, no write" in step


@pytest.mark.parametrize("skill", SKILLS)
def test_a_named_label_does_not_replace_the_fitting_ones(skill):
    # Act
    text = read(skill, "references/body.md")

    # Assert
    assert "still add every other label that clearly fits" in text


@pytest.mark.parametrize("skill", SKILLS)
def test_the_named_labels_are_added_after_the_first_choice(skill):
    # Act
    step = re.search(r"^6\. \*\*.*$", read(skill, "SKILL.md"), re.MULTILINE).group(0)

    # Assert
    assert "A named label, found or missing, never changes the first pass." in step


def test_a_named_scoped_label_wins_over_the_own_pick():
    # Act
    text = read(GITLAB, "references/body.md")

    # Assert
    assert "A label the user named wins over your own pick of the same key." in text
