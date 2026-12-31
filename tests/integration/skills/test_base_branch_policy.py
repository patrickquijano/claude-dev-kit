"""Policy: `--base` sets only the diff, commits, and create rows, is checked before any write, and never retargets."""

from __future__ import annotations

import re

import pytest
from support import ROOT, eval_case

GITHUB = "open-github-pull-request"
GITLAB = "open-gitlab-merge-request"
SKILLS = [GITHUB, GITLAB]
CREATE_ROWS = {GITHUB: 2, GITLAB: 1}
CASES = [
    "base-used-on-create",
    "base-omitted-uses-default",
    "base-no-value-stops",
    "base-missing-stops",
    "base-update-other-repo",
    "base-unsafe-name-stops",
    "base-differs-on-update",
    "base-equals-head-stops",
    "base-named-in-words",
    "base-from-calling-skill",
]


def read(skill, path):
    return (ROOT / "skills" / skill / path).read_text(encoding="utf-8")


def step(skill, number, title):
    pattern = rf"^{number}\. \*\*{title}\.\*\*[\s\S]*?(?=^{number + 1}\. )"
    return re.search(pattern, read(skill, "SKILL.md"), re.MULTILINE).group(0)


def rows(skill, name):
    return [line for line in read(skill, "references/commands.md").splitlines() if line.startswith(f"| `{name}` ")]


@pytest.mark.parametrize("skill", SKILLS)
def test_the_argument_hint_offers_the_base(skill):
    # Act
    hint = re.search(r"^argument-hint: (.*)$", read(skill, "SKILL.md"), re.MULTILINE).group(1)
    # Assert
    assert "[--base <branch>]" in hint


@pytest.mark.parametrize("skill", SKILLS)
@pytest.mark.parametrize("name", ["commits", "diff", "create"])
def test_the_base_rows_use_the_base_and_not_the_default_branch(skill, name):
    # Act
    found = rows(skill, name)
    # Assert
    assert len(found) == (CREATE_ROWS[skill] if name == "create" else 1)
    assert all("<base>" in row and "<default>" not in row for row in found)


@pytest.mark.parametrize("skill", SKILLS)
def test_the_template_lookup_stays_on_the_default_branch(skill):
    # Act
    found = rows(skill, "template-lookup")
    # Assert
    assert found
    assert all("<default>" in row and "<base>" not in row for row in found)


@pytest.mark.parametrize("skill", SKILLS)
def test_the_base_fetch_names_only_the_tracking_ref(skill):
    # Act
    found = rows(skill, "base-fetch")
    # Assert
    assert len(found) == 1
    assert "`git fetch origin '+refs/heads/<base>:refs/remotes/origin/<base>'`" in found[0]


@pytest.mark.parametrize("skill", SKILLS)
@pytest.mark.parametrize(
    "stop",
    [
        "Stopped: 2: --base needs a branch name",
        "Stopped: 2: unsafe base branch name",
        "Stopped: 2: base branch not fetched: <exact error line>",
    ],
)
def test_a_bad_base_stops_in_the_target_step(skill, stop):
    # Act
    target = step(skill, 2, "Target")
    # Assert
    assert stop in target


@pytest.mark.parametrize("skill", SKILLS)
def test_an_empty_base_value_counts_as_no_value(skill):
    # Act
    target = step(skill, 2, "Target")
    # Assert
    assert "No value (nothing, an empty value, or a word that starts with `--`, follows it)" in target


@pytest.mark.parametrize(("skill", "branch"), [(GITHUB, "head"), (GITLAB, "source")])
def test_a_base_equal_to_the_branch_itself_stops(skill, branch):
    # Act
    target = step(skill, 2, "Target")
    # Assert
    assert f"Stopped: 2: base is the {branch} branch" in target


@pytest.mark.parametrize("skill", SKILLS)
def test_an_update_never_fetches_the_base(skill):
    # Act
    bullet = re.search(r"^ +- \*\*Update\*\* .*$", step(skill, 2, "Target"), re.MULTILINE).group(0)
    # Assert
    assert "never run `base-fetch`" in bullet


@pytest.mark.parametrize("skill", SKILLS)
def test_a_create_reads_the_diff_and_commits_against_the_base(skill):
    # Act
    diff = step(skill, 4, "Diff")
    # Assert
    assert "Create: `diff` and `commits` against `<base>`" in diff


@pytest.mark.parametrize("skill", SKILLS)
def test_a_base_from_a_calling_skill_counts(skill):
    # Act
    rule = re.search(r"^- Base: .*$", read(skill, "SKILL.md"), re.MULTILINE).group(0)
    # Assert
    assert "a calling skill's `--base` counts" in rule


@pytest.mark.parametrize("skill", SKILLS)
def test_the_flags_rule_excepts_a_base_from_a_calling_skill(skill):
    # Act
    rule = re.search(r"^- Flags: .*$", read(skill, "SKILL.md"), re.MULTILINE).group(0)
    # Assert
    assert re.search(r"counts, except [^;.]*`--base`[^;.]*calling skill[^;.]*\(see the Base bullet\)", rule)


@pytest.mark.parametrize(("skill", "noun"), [(GITHUB, "PR"), (GITLAB, "MR")])
def test_a_different_base_on_an_open_one_is_reported(skill, noun):
    # Act
    text = read(skill, "SKILL.md")
    # Assert
    assert f"base not changed: {noun} targets <actual>, --base asked for <base>" in text


@pytest.mark.parametrize("skill", SKILLS)
def test_a_base_named_without_the_flag_is_reported(skill):
    # Act
    rule = re.search(r"^- Base: .*$", read(skill, "SKILL.md"), re.MULTILINE).group(0)
    # Assert
    assert "`base not used: <branch> was named without --base` under `Open:`" in rule


@pytest.mark.parametrize("skill", SKILLS)
def test_no_update_command_changes_the_base(skill):
    # Act
    found = rows(skill, "update")
    # Assert
    assert found
    assert not any(re.search(r"--base|--target-branch|base=|<base>", row) for row in found)


@pytest.mark.parametrize("skill", SKILLS)
@pytest.mark.parametrize("case", CASES)
def test_the_evals_cover_the_base(skill, case):
    # Act
    row = eval_case(f"skills/{skill}", case)
    # Assert
    assert row


@pytest.mark.parametrize("skill", SKILLS)
def test_the_output_reports_the_base_after_the_action(skill):
    # Act
    output = read(skill, "SKILL.md").split("\n## Output\n", 1)[1]
    # Assert
    assert re.search(r"^Action: created \| updated \| none\nBase: <branch[^>]*> \| none$", output, re.MULTILINE)
    assert re.search(r"^Action: created\nBase: main$", output, re.MULTILINE)
