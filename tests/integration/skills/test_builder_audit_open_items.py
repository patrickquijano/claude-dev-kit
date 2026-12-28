import re

import pytest
from support import ROOT

M = re.MULTILINE


def read(skill, *parts):
    return ROOT.joinpath("skills", skill, *parts).read_text(encoding="utf-8")


PINS = {
    "build-skill limits fix goals to in-scope fixes": (
        "build-skill",
        (
            r"^ +c\. .*Here, in 8g, 8h, and the round cap, a fix outside `scripts/` counts only if it stays in the "
            r"target directory and keeps the skill's name, job, and scope; other Fails go to `Open:`, "
            r"and 8j counts them\."
        ),
    ),
    "build-subagent stops an ambiguous target under --yes": (
        "build-subagent",
        r"^ +e\. Under `--yes`, 2c or 2d → `Result: stopped`, `Stopped: 2: ambiguous target`\.$",
    ),
    "build-subagent limits fix goals to in-scope fixes": (
        "build-subagent",
        (
            r"^ +d\. .*Here, in 9g, 9h, and the round cap, a Fail row counts only if its fix stays in the target file "
            r"and keeps the subagent's name, job, and scope; other Fail rows go to `Open:`, and 9j counts them\."
        ),
    ),
    "build-github-action delegates standalone docs after validate": (
        "build-github-action",
        (
            r"^ +- 7a\. \*\*Standalone docs\.\*\* Standalone actions only: after the last implement-spec round of "
            r"step 6 or 7, invoke `cdk:update-readme` and, when published, `cdk:update-changelog`.*\n"
            r"8\. \*\*Report\."
        ),
    ),
    "build-github-action stops on a failed install": (
        "build-github-action",
        (
            r"a failed install → list it under `Open:`, skip the test and build, and end `Result: stopped`, "
            r"`Stopped: 7: install failed`"
        ),
    ),
    "build-github-action defines done": (
        "build-github-action",
        (
            r"^Done when `check_action\.py` passes and every test and build that exists passes .*"
            r"`Stopped: 7: <reason>`; a missing optional tool or an unresolved step 4 value stays under "
            r"`Unverified:` and does not block `done`\.$"
        ),
    ),
    "build-github-action prints new files in full": (
        "build-github-action",
        r"^6\. \*\*Write\.\*\* Print each new file in full with its purpose, the diff for existing files,",
    ),
    "build-github-workflow prints new files in full": (
        "build-github-workflow",
        r"^5\. \*\*Write\.\*\* Print each new file in full with its purpose, the diff for existing files,",
    ),
    "build-github-workflow defines done": (
        "build-github-workflow",
        (
            r"^Done when `check_workflows\.py` prints JSON and no finding is left beyond those step 6 exempts\. No "
            r"JSON, or a finding left after the fix rounds → `Result: stopped`, `Stopped: 6: <reason>`;"
        ),
    ),
    "audit-code-security stops on a check still failing": (
        "audit-code-security",
        r"^9\. \*\*Output\.\*\* .*`Result: stopped`, `Stopped: 9: <rule ids> still failing`\.$",
    ),
    "audit-code-security lists the still-failing stop cause": (
        "audit-code-security",
        r"^`stopped` covers .*a `ledger` or `findings` still failing at step 9",
    ),
}

EVALS = {
    "build-skill": [r"^\| out-of-scope-fail-open \|.*`Stopped: 8: audit fail`"],
    "build-subagent": [
        r"^\| ambiguous-target-yes-stops \|.*`Stopped: 2: ambiguous target`",
        r"^\| out-of-scope-fail-open \|.*`Stopped: 9: audit fail`",
    ],
    "build-github-action": [
        r"`Result: stopped`, `Stopped: 7: install failed`",
        r"invoked at step 7a",
        r"^- `done-with-missing-tool`",
        r"^- `check-still-failing-stops`",
        r"^- `new-files-printed`",
    ],
    "build-github-workflow": [r"^- `new-files-printed`", r"^- `checker-no-json-stops`"],
    "audit-code-security": [r"^\| check-still-failing-stops \|.*`Stopped: 9: <rule ids> still failing`"],
}


@pytest.mark.parametrize(("skill", "pattern"), PINS.values(), ids=PINS.keys())
def test_skill_states_the_rule(skill, pattern):
    # Arrange
    text = read(skill, "SKILL.md")
    # Act
    found = re.search(pattern, text, M)
    # Assert
    assert found, f"{skill} rule missing"


@pytest.mark.parametrize(
    ("skill", "pattern"),
    [(skill, pattern) for skill, patterns in EVALS.items() for pattern in patterns],
)
def test_evals_cover_the_rule(skill, pattern):
    # Arrange
    text = read(skill, "references", "evals.md")
    # Act
    found = re.search(pattern, text, M)
    # Assert
    assert found, f"{skill} eval missing"


def test_build_github_action_write_step_no_longer_invokes_the_doc_skills():
    # Arrange
    text = read("build-github-action", "SKILL.md")
    # Act
    write_step = re.search(r"^6\. \*\*Write\.\*\* .*$", text, M)
    # Assert
    assert write_step, "write step missing"
    assert "cdk:update-" not in write_step.group(0)
    assert "step 6 delegates them" not in text
