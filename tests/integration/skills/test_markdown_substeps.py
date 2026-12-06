import re
import subprocess

from support import ROOT

UNFORMATTED = {"README.md", "CHANGELOG.md"}
MERGED = re.compile(r"[.;:)] \d*[a-z]\. (\*\*|[A-Z`$])")
FENCE = re.compile(r"^\s*(```|~~~)")


def merged_lines(text):
    fenced = False
    hits = []
    for index, line in enumerate(text.split("\n")):
        if FENCE.search(line):
            fenced = not fenced
        elif not fenced and MERGED.search(line):
            hits.append(index + 1)
    return hits


class TestMarkdownSubStepsStaySeparateUnderProseWrapNever:
    def test_detector_flags_a_merged_sub_step_line(self):
        # Arrange
        text = "1. **Step.** a. First. b. Second."
        # Act
        hits = merged_lines(text)
        # Assert
        assert hits == [1]

    def test_detector_passes_sub_steps_in_their_own_paragraphs_and_fenced_text(self):
        # Arrange
        text = "1. **Step.**\n\n   a. First.\n\n   b. Second.\n\n```\nx. a. First. b. Second.\n```"
        # Act
        hits = merged_lines(text)
        # Assert
        assert hits == []

    def test_no_tracked_markdown_file_has_a_sub_step_merged_mid_line(self):
        # Arrange
        listing = subprocess.run(
            ["git", "ls-files", "*.md"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=10,
            check=True,
        ).stdout
        files = [file for file in listing.split("\n") if file and file not in UNFORMATTED]
        # Act
        found = [f"{file}:{line}" for file in files for line in merged_lines((ROOT / file).read_text(encoding="utf-8"))]
        # Assert
        assert found == []
