import re

import pytest
from support import ROOT

BRIEF_SKILLS = [
    "audit-skill",
    "audit-subagent",
    "build-docker-compose",
    "build-docker-swarm-compose",
    "build-dockerfile",
    "build-github-action",
    "build-github-workflow",
    "build-gitlab-ci",
    "build-hook",
    "build-skill",
    "build-subagent",
    "setup-devcontainer",
    "upgrade-dependencies",
]
SUBAGENT_PASS = (
    r"Every check Pass or Not checked and that run exits 0 → step 10; the report lists the Not checked checks"
    r" \(with any `Unverified:` reasons\) under `Not checked:`\."
)


def read(*parts):
    return ROOT.joinpath(*parts).read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("skill", "sentence"),
    [
        ("build-skill", r"Otherwise → step 9; the report lists Not checked checks\."),
        ("build-subagent", SUBAGENT_PASS),
    ],
)
def test_passing_audit_goes_on_to_the_next_step(skill, sentence):
    # Arrange
    text = read("skills", skill, "SKILL.md")
    # Act
    match = re.search(rf"^ +j\. Any Fail left after .* {sentence}$", text, re.MULTILINE)
    # Assert
    assert match, "passing branch does not go on to the next step"


@pytest.mark.parametrize("skill", BRIEF_SKILLS)
def test_over_cap_return_keeps_result_and_stopped(skill):
    # Arrange
    text = read("skills", skill, "references", "briefs.md")
    # Act
    match = re.search(
        r"^Return: (?:cdk:)?implement-spec's Output block only \(`Files:`, `Open:`, `Result:`, `Stopped:`\), at most"
        r" 30 lines; over the cap → keep the `Result:` and `Stopped:` lines and the first 28 others, and add"
        r" `\+<k> more` under `Open:`; never treat it as malformed\.$",
        text,
        re.MULTILINE,
    )
    # Assert
    assert match, "over-cap rule can drop Result: and Stopped:"
