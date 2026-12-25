import re

import pytest
from support import ROOT

CASES = [
    (("skills", "address-github-pull-request-review", "SKILL.md"), "address PR feedback"),
    (("skills", "address-gitlab-merge-request-review", "SKILL.md"), "address MR feedback"),
    ((".claude", "skills", "release-plugin", "SKILL.md"), "cut a release"),
    (("skills", "build-workflow-skill", "SKILL.md"), "turn a repeated workflow into a skill"),
    (("skills", "build-format-lint-hooks", "SKILL.md"), "set up format-and-lint hooks"),
]


def read_description(path):
    text = ROOT.joinpath(*path).read_text(encoding="utf-8")
    match = re.search(r"^description: (.*)$", text, re.MULTILINE)
    return re.sub(r"^(['\"])(.*)\1\Z", r"\2", match.group(1)) if match else ""


def js_length(text):
    """String length in UTF-16 code units, as the JS test counted it."""
    return len(text.encode("utf-16-le")) // 2


SKILL_ROOTS = [("skills",), (".claude", "skills")]
DISCOVERED = [
    ((*base, entry.name, "SKILL.md"), entry.name)
    for base in SKILL_ROOTS
    for entry in sorted(ROOT.joinpath(*base).iterdir())
    if entry.is_dir()
]
ALL_SKILL_NAMES = [skill for _, skill in DISCOVERED]
DISCOVERED_IDS = ["/".join(path[:-1]) for path, _ in DISCOVERED]


class TestSkillDescriptionsStayShortAndStandalone:
    @pytest.mark.parametrize(("path", "term"), CASES, ids=["/".join(path[:-1]) for path, _ in CASES])
    def test_description_keeps_the_trigger_term(self, path, term):
        # Arrange
        description = read_description(path)
        # Act
        has_term = term in description
        # Assert
        assert has_term


class TestEverySkillDescriptionIsNonEmptyShortBoundedAndStandalone:
    @pytest.mark.parametrize(("path", "skill"), DISCOVERED, ids=DISCOVERED_IDS)
    def test_description_is_not_empty(self, path, skill):
        # Arrange
        description = read_description(path)
        # Act
        length = len(description.strip())
        # Assert
        assert length > 0, "description not found or empty"

    @pytest.mark.parametrize(("path", "skill"), DISCOVERED, ids=DISCOVERED_IDS)
    def test_description_is_at_most_400_chars(self, path, skill):
        # Arrange
        description = read_description(path)
        # Act
        length = js_length(description)
        # Assert
        assert length <= 400, f"description is {length} chars"

    @pytest.mark.parametrize(("path", "skill"), DISCOVERED, ids=DISCOVERED_IDS)
    def test_description_has_a_not_for_clause(self, path, skill):
        # Arrange
        description = read_description(path)
        # Act
        boundary = re.search(r"Not for [^.]+\.", description) is not None
        # Assert
        assert boundary, f"description: {description}"

    @pytest.mark.parametrize(("path", "skill"), DISCOVERED, ids=DISCOVERED_IDS)
    def test_description_names_no_other_skill(self, path, skill):
        # Arrange
        description = read_description(path)
        # Act
        references = re.search(r"cdk:|/cdk", description) is not None
        named = [other for other in ALL_SKILL_NAMES if other != skill and other in description]
        # Assert
        assert len(description) > 0, "description not found"
        assert references is False
        assert named == []
