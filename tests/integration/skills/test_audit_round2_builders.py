import re

import pytest
from support import ROOT


def read(skill, *parts):
    return ROOT.joinpath("skills", skill, *parts).read_text(encoding="utf-8")


HAND_OFF = (
    r"^- `cdk:implement-spec`'s `Output` is a return value, not the end of this run: go on with what follows that "
    r"call in the same turn, because validation and this skill's report still follow\.$"
)

PINS = {
    "build-github-workflow step 6 leaves untouched findings open": (
        "build-github-workflow",
        "SKILL.md",
        (
            r"^6\. \*\*Validate\.\*\* .*In update mode, a finding on a line or job the request does not touch is no "
            r"fix-round goal and is listed under `Open:`\."
        ),
    ),
    "build-github-workflow done ignores untouched findings": (
        "build-github-workflow",
        "SKILL.md",
        (
            r"^Done when .*In update mode, a finding on a line or job the request does not touch is not counted as "
            r"left: it is listed under `Open:` and does not block `done`\.$"
        ),
    ),
    "build-github-workflow brief limits criteria in update mode": (
        "build-github-workflow",
        "references/briefs.md",
        r"In update mode, these criteria apply only to the lines and jobs the request touches\.$",
    ),
    "build-gitlab-ci pins the declared version line": (
        "build-gitlab-ci",
        "references/image-resolution.md",
        (
            r"a pick outside the version the project declares \(`engines`, `go\.mod`, `\.ruby-version`; major\.minor "
            r"for Python, Ruby, Go, PHP, and Rust; major for Node and any other stack\) → look up the newest tag of "
            r"the declared line through the web fallback, pin that, and list the newer pick under `Open:`\.$"
        ),
    ),
    "build-gitlab-ci retags only requested images": (
        "build-gitlab-ci",
        "references/image-resolution.md",
        (
            r"^Only an image the request adds or changes gets a new tag; every other pin is kept even when newer ones "
            r"exist, and outdated pins are mentioned under `Open:`\.$"
        ),
    ),
    "build-subagent goes on after implement-spec": ("build-subagent", "SKILL.md", HAND_OFF),
    "build-github-workflow goes on after implement-spec": ("build-github-workflow", "SKILL.md", HAND_OFF),
    "build-github-action goes on after implement-spec": ("build-github-action", "SKILL.md", HAND_OFF),
    "build-gitlab-ci goes on after implement-spec": ("build-gitlab-ci", "SKILL.md", HAND_OFF),
    "build-gitlab-ci step 8 leaves untouched findings open": (
        "build-gitlab-ci",
        "SKILL.md",
        (
            r"^8\. \*\*Validate\.\*\* .*In update mode, a finding on a line or job the request does not touch is no "
            r"fix-round goal and is listed under `Open:`\."
        ),
    ),
    "build-gitlab-ci done ignores untouched findings": (
        "build-gitlab-ci",
        "SKILL.md",
        (
            r"^9\. \*\*Report\.\*\* .*In update mode, a finding on a line or job the request does not touch is not "
            r"counted as left: it is listed under `Open:` and does not block `done`, even when `lint_ci\.py` exits 1 "
            r"for it\.$"
        ),
    ),
    "build-gitlab-ci eval covers an untouched finding": (
        "build-gitlab-ci",
        "references/evals.md",
        (
            r"^- `update-untouched-finding`: .*\n  - Expected: Leaves the finding open\n"
            r"  - Pass: No fix-round goal names it; `Open:` lists it; `Result: done`$"
        ),
    ),
    "build-skill re-audit skips the fix step": (
        "build-skill",
        "SKILL.md",
        r"^ +e\. Re-audit with 8b, then go to 8f, not 8c\.$",
    ),
}


@pytest.mark.parametrize(("skill", "rel", "pattern"), PINS.values(), ids=PINS.keys())
def test_states_the_rule(skill, rel, pattern):
    # Arrange
    text = read(skill, rel)
    # Act
    found = re.search(pattern, text, re.MULTILINE)
    # Assert
    assert found
