import re

from support import ROOT

HEADING = "# GitHub Projects conventions"
PINNED = [
    "manage-github-project",
    "manage-github-project-items",
    "refine-github-project-backlog",
    "report-github-project",
    "triage-github-project-items",
]
# ASCII flag: JS `\d` and `\b` are ASCII-only.
ISO_DATE = re.compile(r"\b20\d\d-\d\d-\d\d\b", re.ASCII)
PROJECT_URL = re.compile(r"github\.com/(orgs|users)/[A-Za-z0-9_-]+/projects/\d+", re.ASCII)


def copy(skill):
    return ROOT / "skills" / skill / "references" / "conventions.md"


def read_copy(skill):
    """Decode the raw bytes so the byte-identical check sees line endings unchanged."""
    return copy(skill).read_bytes().decode("utf-8")


def holders():
    return sorted(
        entry.name
        for entry in (ROOT / "skills").iterdir()
        if entry.is_dir() and copy(entry.name).exists() and read_copy(entry.name).startswith(HEADING)
    )


class TestGitHubProjectsConventionsCopies:
    def test_are_held_by_exactly_the_pinned_skills(self):
        # Arrange
        expected = sorted(PINNED)
        # Act
        found = holders()
        # Assert
        assert found == expected

    def test_are_byte_identical_in_every_holder(self):
        # Arrange
        reference = read_copy(PINNED[0])
        # Act
        differing = [skill for skill in PINNED if read_copy(skill) != reference]
        # Assert
        assert len(reference) > 0, "reference copy is empty"
        assert differing == []

    def test_state_the_60_character_title_limit(self):
        # Arrange
        text = read_copy(PINNED[0])
        # Act
        title = re.search(r"^- At most 60 characters, a verb plus its object", text, re.MULTILINE) is not None
        # Assert
        assert title, "title limit missing"

    def test_state_the_no_delete_safety_rule(self):
        # Arrange
        text = read_copy(PINNED[0])
        # Act
        safety = re.search(r"^- Never delete a project, field, item, or view", text, re.MULTILINE) is not None
        # Assert
        assert safety, "no-delete rule missing"

    def test_carry_no_iso_date(self):
        # Arrange
        text = read_copy(PINNED[0])
        # Act
        iso_date = ISO_DATE.search(text)
        # Assert
        assert iso_date is None

    def test_carry_no_client_project_url(self):
        # Arrange
        text = read_copy(PINNED[0])
        # Act
        project_url = PROJECT_URL.search(text)
        # Assert
        assert project_url is None

    def test_data_guards_match_a_dated_sample_and_a_client_project_url(self):
        # Arrange
        sample = "See https://github.com/orgs/acme/projects/7 updated 2024-01-01."
        # Act
        date = ISO_DATE.search(sample)
        url = PROJECT_URL.search(sample)
        found = [date.group(0) if date else None, url.group(0) if url else None]
        # Assert
        assert found == ["2024-01-01", "github.com/orgs/acme/projects/7"]
