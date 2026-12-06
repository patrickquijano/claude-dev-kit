import json

import pytest
from support import load_script

mod = load_script("skills/create-github-release/scripts/release_notes.py")

CL = """# Changelog

## [Unreleased]

## [0.6.0] - 2026-10-27

### Added

- new thing

```md
## [9.9.9] - 2026-01-01
```

### Removed

- old thing

## [0.5.0] - 2026-10-01

### Fixed

- a bug

[0.6.0]: https://example.com/0.6.0
[0.5.0]: https://example.com/0.5.0
"""


class TestListVersions:
    def test_lists_released_versions_and_skips_unreleased_and_fenced_headings(self):
        # Arrange / Act
        result = mod.list_versions(CL)
        # Assert
        assert result == ["0.6.0", "0.5.0"]

    def test_returns_an_empty_list_when_only_unreleased_exists(self):
        # Arrange / Act
        result = mod.list_versions("## [Unreleased]\n\n- x\n")
        # Assert
        assert result == []

    def test_reads_crlf_text(self):
        # Arrange / Act
        result = mod.list_versions("## [1.0.0] - 2026-01-01\r\n- a\r\n")
        # Assert
        assert result == ["1.0.0"]


class TestSection:
    def test_returns_the_body_without_the_heading_keeping_the_fenced_heading(self):
        # Arrange / Act
        result = mod.section(CL, "0.6.0")
        # Assert
        notes = result["notes"]
        assert [result["ok"], notes.startswith("### Added"), "## [9.9.9]" in notes, notes.endswith("- old thing")] == [
            True,
            True,
            True,
            True,
        ]

    def test_strips_trailing_link_definitions_from_the_last_section_and_accepts_a_v_prefix(self):
        # Arrange / Act
        result = mod.section(CL, "v0.5.0")
        # Assert
        assert result["notes"] == "### Fixed\n\n- a bug"

    def test_matches_a_v_prefixed_heading(self):
        # Arrange / Act
        result = mod.section("## [v1.2.3] - 2026-01-01\n- a\n", "1.2.3")
        # Assert
        assert result == {"ok": True, "notes": "- a"}

    def test_ends_the_section_at_any_h2_heading(self):
        # Arrange
        text = "## [1.2.3] - 2026-01-01\n### Added\n- a\n\n## Notes\n- other\n"
        # Act
        result = mod.section(text, "1.2.3")
        # Assert
        assert result["notes"] == "### Added\n- a"

    def test_reports_a_missing_section(self):
        # Arrange / Act
        result = mod.section(CL, "1.0.0")
        # Assert
        assert result == {"ok": False, "code": "no-section"}

    @pytest.mark.parametrize(
        ("version", "code"),
        [("Unreleased", "unreleased"), ("1.0.0", "empty-section"), ("", "no-version")],
    )
    def test_reports_unreleased_an_empty_section_and_an_empty_version(self, version, code):
        # Arrange
        text = "## [Unreleased]\n\n## [1.0.0] - 2026-01-01\n\n## [0.9.0]\n- x\n"
        # Act
        result = mod.section(text, version)
        # Assert
        assert result["code"] == code


class TestMerge:
    def test_appends_the_marked_block_when_the_body_has_no_changelog_block(self):
        # Arrange / Act
        result = mod.merge("Intro text.", "### Added\n\n- x")
        # Assert
        assert [result["replaced"], result["merged"]] == [
            False,
            "Intro text.\n\n<!-- changelog:start -->\n### Added\n\n- x\n<!-- changelog:end -->\n",
        ]

    def test_replaces_the_generated_keep_a_changelog_run_and_keeps_text_around_it(self):
        # Arrange
        body = "Intro.\n\n### Added\n\n- old\n\n### Fixed\n\n- older\n\n## Footer\n\nBye.\n"
        # Act
        result = mod.merge(body, "### Added\n\n- new")
        # Assert
        merged = result["merged"]
        assert [result["replaced"], "- old" in merged, merged.startswith("Intro."), merged.endswith("Bye.\n")] == [
            True,
            False,
            True,
            True,
        ]

    def test_replaces_the_content_between_markers_and_moves_a_foreign_section_after_the_block(self):
        # Arrange
        body = (
            "A\n<!-- changelog:start -->\n### Added\n\n- old\n\n### Contributors\n\n- @someone\n"
            "<!-- changelog:end -->\nB\n"
        )
        # Act
        result = mod.merge(body, "### Added\n\n- new")
        # Assert
        assert [result["kept"], result["merged"]] == [
            ["### Contributors\n\n- @someone"],
            (
                "A\n\n<!-- changelog:start -->\n### Added\n\n- new\n<!-- changelog:end -->\n\n"
                "### Contributors\n\n- @someone\n\nB\n"
            ),
        ]

    def test_keeps_a_prose_line_inside_the_block_unless_the_notes_already_hold_it(self):
        # Arrange
        body = "### Added\n\n- old\n\n**Full Changelog**: https://x/y\n"
        # Act
        keeps = mod.merge(body, "### Added\n\n- new")
        drops = mod.merge(body, "**Full Changelog**: https://x/y\n\n- new")
        # Assert
        assert [keeps["kept"], drops["kept"]] == [["**Full Changelog**: https://x/y"], []]

    def test_is_stable_merging_the_same_notes_twice_changes_nothing(self):
        # Arrange
        once = mod.merge("Intro.", "### Added\n\n- x")["merged"]
        # Act
        twice = mod.merge(once, "### Added\n\n- x")["merged"]
        # Assert
        assert twice == once

    def test_reports_unpaired_markers(self):
        # Arrange
        body = "<!-- changelog:end -->\n<!-- changelog:start -->\n"
        # Act
        result = mod.merge(body, "- x")
        # Assert
        assert result == {"ok": False, "code": "bad-markers"}

    def test_reports_a_lone_start_marker(self):
        # Arrange / Act
        result = mod.merge("<!-- changelog:start -->\ntext\n", "- x")
        # Assert
        assert result == {"ok": False, "code": "bad-markers"}


class TestMain:
    @staticmethod
    def run(argv, files):
        out = {"logs": [], "errors": []}

        def read_file(name):
            if name not in files:
                raise FileNotFoundError(name)
            return files[name]

        deps = mod.Deps(read_file, out["logs"].append, out["errors"].append)
        return mod.main(argv, deps), out

    def test_versions_prints_the_list(self):
        # Arrange / Act
        code, out = self.run(["versions", "--changelog", "c.md"], {"c.md": CL})
        # Assert
        assert [code, json.loads(out["logs"][0])["versions"]] == [0, ["0.6.0", "0.5.0"]]

    def test_section_prints_the_notes(self):
        # Arrange / Act
        code, out = self.run(["section", "--version", "0.5.0", "--changelog", "c.md"], {"c.md": CL})
        # Assert
        assert [code, json.loads(out["logs"][0])["notes"]] == [0, "### Fixed\n\n- a bug"]

    def test_section_exits_1_for_a_missing_section(self):
        # Arrange / Act
        code, out = self.run(["section", "--version", "2.0.0", "--changelog", "c.md"], {"c.md": CL})
        # Assert
        assert [code, json.loads(out["logs"][0])["code"]] == [1, "no-section"]

    def test_merge_prints_the_merged_body(self):
        # Arrange / Act
        code, out = self.run(["merge", "--body", "b.md", "--notes", "n.md"], {"b.md": "Hi", "n.md": "- x"})
        # Assert
        assert [code, json.loads(out["logs"][0])["replaced"]] == [0, False]

    def test_exits_1_with_no_changelog_when_the_file_is_missing(self):
        # Arrange / Act
        code, out = self.run(["versions", "--changelog", "gone.md"], {})
        # Assert
        assert [code, json.loads(out["logs"][0])["code"]] == [1, "no-changelog"]

    def test_merge_exits_1_with_no_file_when_a_file_is_missing(self):
        # Arrange / Act
        code, out = self.run(["merge", "--body", "b.md", "--notes", "gone.md"], {"b.md": "Hi"})
        # Assert
        assert [code, json.loads(out["logs"][0])["code"]] == [1, "no-file"]

    @pytest.mark.parametrize("argv", [["nope"], ["section", "--changelog", "c.md"], ["versions"], []])
    def test_exits_2_with_usage_on_an_unknown_command_or_a_missing_flag(self, argv):
        # Arrange / Act
        code, out = self.run(argv, {"c.md": CL})
        # Assert
        assert [code, out["errors"]] == [2, [mod.USAGE]]
