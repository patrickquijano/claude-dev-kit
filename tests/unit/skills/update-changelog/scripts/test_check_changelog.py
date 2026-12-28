import json
import os

import pytest
from support import load_script

mod = load_script("skills/update-changelog/scripts/check_changelog.py")

REPO = "https://github.com/o/r"
SEMVER_LINE = "\nand this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html)."
GOOD = f"""# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Add a thing.

## [1.1.0] - 2026-02-01

### Added

- Add b.

### Fixed

- Fix c.

## [1.0.0] - 2026-01-01

### Added

- Add a.

[unreleased]: {REPO}/compare/v1.1.0...HEAD
[1.1.0]: {REPO}/compare/v1.0.0...v1.1.0
[1.0.0]: {REPO}/releases/tag/v1.0.0
"""


UNRELEASED_ONLY = f"{GOOD.split('## [1.1.0]')[0]}[unreleased]: {REPO}/compare/HEAD...HEAD\n"


def codes(text):
    return [f["code"] for f in mod.check_changelog(text)]


class TestCheckChangelog:
    def test_accepts_a_conforming_file(self):
        # Arrange
        text = GOOD
        # Act
        result = mod.check_changelog(text)
        # Assert
        assert result == []

    def test_accepts_an_unreleased_only_file_with_a_period_ended_keep_a_changelog_line(self):
        # Arrange
        head = GOOD.split("## [1.1.0]")[0].replace(
            "/en/1.1.0/),\nand this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).",
            "/en/1.1.0/).",
        )
        text = f"{head}[unreleased]: {REPO}/compare/HEAD...HEAD\n"
        # Act
        result = mod.check_changelog(text)
        # Assert
        assert result == []

    def test_accepts_an_unreleased_only_file_with_the_semver_line(self):
        # Arrange
        text = UNRELEASED_ONLY
        # Act
        result = mod.check_changelog(text)
        # Assert
        assert result == []

    @pytest.mark.parametrize(
        ("old", "new"),
        [(SEMVER_LINE, ""), ("/en/1.1.0/),", "/en/1.1.0/).")],
        ids=["comma-without-semver-line", "period-with-semver-line"],
    )
    def test_flags_a_mixed_header_form_in_an_unreleased_only_file(self, old, new):
        # Arrange
        text = UNRELEASED_ONLY.replace(old, new)
        # Act
        result = codes(text)
        # Assert
        assert "header" in result

    def test_flags_a_missing_semver_line_in_a_semver_project(self):
        # Arrange
        text = GOOD.replace(SEMVER_LINE, "")
        # Act
        result = codes(text)
        # Assert
        assert "header" in result

    def test_flags_versions_out_of_descending_order(self):
        # Arrange
        text = GOOD.replace("## [1.1.0] - 2026-02-01", "## [0.9.0] - 2026-02-01").replace("[1.1.0]:", "[0.9.0]:")
        # Act
        result = codes(text)
        # Assert
        assert "version-order" in result

    def test_flags_sections_out_of_canonical_order(self):
        # Arrange
        text = GOOD.replace(
            "### Added\n\n- Add b.\n\n### Fixed\n\n- Fix c.", "### Fixed\n\n- Fix c.\n\n### Added\n\n- Add b."
        )
        # Act
        result = codes(text)
        # Assert
        assert "section-order" in result

    def test_flags_a_heading_without_a_date(self):
        # Arrange
        text = GOOD.replace("## [1.0.0] - 2026-01-01", "## [1.0.0]")
        # Act
        result = codes(text)
        # Assert
        assert "heading-date" in result

    def test_flags_a_missing_link_definition(self):
        # Arrange
        text = GOOD.replace(f"[1.0.0]: {REPO}/releases/tag/v1.0.0\n", "")
        # Act
        result = codes(text)
        # Assert
        assert "link-missing" in result

    def test_flags_an_unused_link_definition(self):
        # Arrange
        text = f"{GOOD}[0.5.0]: {REPO}/releases/tag/v0.5.0\n"
        # Act
        result = codes(text)
        # Assert
        assert "link-unused" in result

    def test_flags_a_duplicate_link_definition(self):
        # Arrange
        text = f"{GOOD}[1.0.0]: {REPO}/releases/tag/v1.0.0\n"
        # Act
        result = codes(text)
        # Assert
        assert "link-duplicate" in result

    def test_flags_link_definitions_that_are_not_newest_first(self):
        # Arrange
        text = GOOD.replace(
            f"[1.1.0]: {REPO}/compare/v1.0.0...v1.1.0\n[1.0.0]: {REPO}/releases/tag/v1.0.0\n",
            f"[1.0.0]: {REPO}/releases/tag/v1.0.0\n[1.1.0]: {REPO}/compare/v1.0.0...v1.1.0\n",
        )
        # Act
        result = codes(text)
        # Assert
        assert "link-order" in result

    def test_flags_a_bold_marker_a_missing_period_a_star_bullet_and_a_missing_final_newline(self):
        # Arrange
        text = GOOD.replace("- Add a thing.", "* **Breaking:** Add a thing").rstrip()
        # Act
        result = codes(text)
        # Assert
        assert [c for c in ["bold-marker", "entry-period", "bullet-style", "file-end"] if c not in result] == []

    def test_flags_a_lowercase_mismatched_unreleased_heading(self):
        # Arrange
        text = GOOD.replace("## [Unreleased]", "## [unreleased]")
        # Act
        result = codes(text)
        # Assert
        assert "unreleased-heading" in result

    def test_flags_a_missing_unreleased_section(self):
        # Arrange
        text = GOOD.replace("## [Unreleased]\n\n### Added\n\n- Add a thing.\n\n", "").replace("[unreleased]:", "[x]:")
        # Act
        result = codes(text)
        # Assert
        assert "unreleased-first" in result

    def test_flags_an_unknown_section_type(self):
        # Arrange
        text = GOOD.replace("### Fixed", "### Misc")
        # Act
        result = codes(text)
        # Assert
        assert "section-type" in result

    def test_flags_an_entry_outside_a_section(self):
        # Arrange
        text = GOOD.replace("## [Unreleased]\n\n### Added\n\n- Add a thing.", "## [Unreleased]\n\n- Add a thing.")
        # Act
        result = codes(text)
        # Assert
        assert "entry-outside-section" in result


def changelog(*versions, semver=False):
    end = f",{SEMVER_LINE}" if semver else "."
    head = GOOD.split("## [Unreleased]")[0].replace(f",{SEMVER_LINE}", end)
    sections = "".join(f"## [{v}] - 2026-01-01\n\n### Added\n\n- Add a.\n\n" for v in versions)
    links = "".join(f"[{v}]: {REPO}/releases/tag/v{v}\n" for v in versions)
    return f"{head}## [Unreleased]\n\n{sections}[unreleased]: {REPO}/compare/HEAD...HEAD\n{links}"


class TestVersionPrecedence:
    @pytest.mark.parametrize(
        "versions",
        [
            ("1.0.0", "1.0.0-rc.2", "1.0.0-rc.1", "0.9.0"),
            ("1.0.0-rc.10", "1.0.0-rc.9", "1.0.0-rc", "1.0.0-alpha", "1.0.0-1"),
        ],
        ids=["pre-release-below-release", "identifier-rules"],
    )
    def test_accepts_semver_precedence_order(self, versions):
        # Arrange
        text = changelog(*versions, semver=True)
        # Act
        result = mod.check_changelog(text)
        # Assert
        assert result == []

    @pytest.mark.parametrize(
        "versions",
        [
            ("1.0.0-rc.1", "1.0.0"),
            ("1.0.0-rc.9", "1.0.0-rc.10"),
            ("1.0.0", "1.0.0"),
            ("1.0.0+build.2", "1.0.0+build.1"),
        ],
        ids=["release-below-pre-release", "numeric-identifiers", "duplicate", "build-ignored"],
    )
    def test_flags_a_precedence_violation(self, versions):
        # Arrange
        text = changelog(*versions, semver=True)
        # Act
        result = codes(text)
        # Assert
        assert "version-order" in result


class TestCalVer:
    @pytest.mark.parametrize(
        "versions",
        [("2026.02", "2026.01"), ("2026.01.1", "2026.1.0"), ("2026.01.0", "2026.01.0-rc.1")],
        ids=["two-part", "mixed-padding", "pre-release"],
    )
    def test_accepts_a_calver_changelog_without_the_semver_line(self, versions):
        # Arrange
        text = changelog(*versions)
        # Act
        result = mod.check_changelog(text)
        # Assert
        assert result == []

    @pytest.mark.parametrize(
        "versions",
        [("2026.01", "2026.02"), ("2026.1.0", "2026.01.1")],
        ids=["two-part", "mixed-padding"],
    )
    def test_flags_calver_versions_out_of_order(self, versions):
        # Arrange
        text = changelog(*versions)
        # Act
        result = codes(text)
        # Assert
        assert result == ["version-order"]

    @pytest.mark.parametrize("version", ["2026.01.0+build.5", "2026.1+build"], ids=["three-part", "two-part"])
    def test_accepts_calver_build_metadata(self, version):
        # Arrange
        text = changelog(version)
        # Act
        result = mod.check_changelog(text)
        # Assert
        assert result == []

    @pytest.mark.parametrize("version", ["2026.01.01", "2026.1.00"], ids=["padded-micro", "double-zero-micro"])
    def test_does_not_read_a_zero_padded_micro_as_calver(self, version):
        # Arrange
        text = changelog(version)
        # Act
        result = codes(text)
        # Assert
        assert result == ["header", "header"]

    def test_flags_a_semver_line_in_a_calver_changelog(self):
        # Arrange
        text = changelog("2026.01.0", semver=True)
        # Act
        result = codes(text)
        # Assert
        assert result == ["header", "header"]

    @pytest.mark.parametrize(
        "versions",
        [("2026.01", "1.0.0"), ("1999.01",), ("2026.13",)],
        ids=["mixed-with-semver", "year-out-of-range", "month-out-of-range"],
    )
    def test_keeps_invalid_semver_for_a_non_calver_changelog(self, versions):
        # Arrange
        text = changelog(*versions, semver=True)
        # Act
        result = codes(text)
        # Assert
        assert "invalid-semver" in result


def run(argv, exists=True, text=GOOD):
    logs, errors, seen = [], [], []

    def check_exists(path):
        seen.append(path)
        return exists

    deps = mod.Deps(check_exists, lambda path: text, logs.append, errors.append)
    return mod.main(argv, deps), logs, errors, seen


class TestMain:
    def test_exits_0_with_ok_true_for_a_conforming_file(self):
        # Arrange
        argv = ["check"]
        # Act
        code, logs, _errors, _seen = run(argv)
        # Assert
        assert [code, json.loads(logs[0])["ok"]] == [0, True]

    def test_reads_the_path_given_by_changelog(self):
        # Arrange
        argv = ["check", "--changelog", "CHANGELOG.md"]
        # Act
        code, _logs, _errors, seen = run(argv)
        # Assert
        assert [code, seen[0]] == [0, os.path.abspath("CHANGELOG.md")]

    def test_exits_1_with_findings_for_a_bad_file(self):
        # Arrange
        argv = ["check"]
        # Act
        code, logs, _errors, _seen = run(argv, text=GOOD.replace("## [1.0.0] - 2026-01-01", "## [1.0.0]"))
        # Assert
        assert [code, json.loads(logs[0])["ok"]] == [1, False]

    def test_exits_1_when_the_file_is_missing(self):
        # Arrange
        argv = ["check"]
        # Act
        code, logs, _errors, _seen = run(argv, exists=False)
        # Assert
        assert [code, json.loads(logs[0])["findings"][0]["code"]] == [1, "no-changelog"]

    @pytest.mark.parametrize("argv", [["nope"], [], ["--changelog", "x", "check"]])
    def test_prints_usage_and_exits_2_for_a_missing_or_unknown_command(self, argv):
        # Arrange / Act
        code, _logs, errors, _seen = run(argv)
        # Assert
        assert [code, len(errors)] == [2, 1]
