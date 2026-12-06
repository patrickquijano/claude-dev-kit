import re

import pytest
from support import ROOT

REPORT_TEMPLATES = ROOT / "skills" / "audit-code-security" / "assets" / "report-templates.md"
CHANGELOG_FORMAT = ROOT / "skills" / "update-changelog" / "references" / "format.md"


class TestTemplateFencesKeepTheirLineBreaksUnderProseWrapNever:
    @pytest.mark.parametrize(
        "pattern",
        [
            r"^Open: ",
            r"^Not hunted: ",
            r"^Repo root: ",
            r"^Edit only files inside the repo",
            r"^Target directory: ",
            r"^Write scope: ",
            r"^Approach: fixed to each section",
        ],
    )
    def test_report_templates_has_a_line_matching(self, pattern):
        # Arrange
        text = REPORT_TEMPLATES.read_text(encoding="utf-8")
        # Act
        found = re.search(pattern, text, re.MULTILINE) is not None
        # Assert
        assert found is True

    def test_format_keeps_the_keep_a_changelog_and_semver_header_lines_apart(self):
        # Arrange
        text = CHANGELOG_FORMAT.read_text(encoding="utf-8")
        # Act
        found = re.search(r"1\.1\.0/\),\nand this project adheres to", text) is not None
        # Assert
        assert found is True
