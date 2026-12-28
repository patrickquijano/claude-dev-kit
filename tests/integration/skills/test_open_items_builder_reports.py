import re

import pytest
from support import ROOT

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
