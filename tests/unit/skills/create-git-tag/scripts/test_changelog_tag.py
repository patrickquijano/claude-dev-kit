import json

import pytest
from support import load_script

mod = load_script("skills/create-git-tag/scripts/changelog_tag.py")

CHANGELOG = "\n".join(
    [
        "# Changelog",
        "",
        "## [Unreleased]",
        "",
        "### Added",
        "- pending",
        "",
        "## [1.2.0] - 2026-03-01",
        "",
        "### Added",
        "- thing",
        "",
        "### Fixed",
        "- bug",
        "",
        "## [1.1.0] - 2026-02-01",
        "- old",
        "",
        "[1.2.0]: https://example.com/1.2.0",
        "[1.1.0]: https://example.com/1.1.0",
        "",
    ]
)


class TestFindRelease:
    def test_returns_the_newest_dated_version_with_h3_lines_kept(self):
        # Arrange / Act
        result = mod.find_release(CHANGELOG)
        # Assert
        assert [result["version"], result["date"], result["body"]] == [
            "1.2.0",
            "2026-03-01",
            "### Added\n- thing\n\n### Fixed\n- bug",
        ]

    def test_matches_a_bracketless_heading_and_trims_trailing_link_references(self):
        # Arrange
        text = "## 0.3.0-rc.1 - 2026-01-02\n- a\n\n[0.3.0-rc.1]: https://example.com\n"
        # Act
        result = mod.find_release(text)
        # Assert
        assert [result["version"], result["body"]] == ["0.3.0-rc.1", "- a"]

    def test_stops_with_no_dated_version_when_only_unreleased_exists(self):
        # Arrange / Act
        result = mod.find_release("# Changelog\n\n## [Unreleased]\n- x\n")
        # Assert
        assert [result["ok"], result["code"]] == [False, "no-dated-version"]

    def test_skips_an_undated_or_non_semver_heading(self):
        # Arrange / Act
        result = mod.find_release("## [1.0.0]\n- a\n\n## [1.0] - 2026-01-01\n- b\n")
        # Assert
        assert result["ok"] is False

    @pytest.mark.parametrize("version", ["2026.01.0", "2026.09.2-rc.1", "2026.12.0"])
    def test_finds_a_calver_heading_above_an_older_one(self, version):
        # Arrange
        text = f"## [{version}] - 2026-01-31\n- new\n\n## [2025.12.0] - 2025-12-01\n- old\n"
        # Act
        result = mod.find_release(text)
        # Assert
        assert [result["version"], result["body"]] == [version, "- new"]

    @pytest.mark.parametrize("version", ["1.02.0", "1999.01.0", "12026.01.0", "2026.00.0", "2026.01.01"])
    def test_skips_a_leading_zero_outside_the_calver_month(self, version):
        # Arrange / Act
        result = mod.find_release(f"## [{version}] - 2026-01-31\n- a\n")
        # Assert
        assert result["ok"] is False

    def test_matches_a_yanked_heading_as_the_newest_version(self):
        # Arrange
        text = "## [1.3.0] - 2026-04-01 [YANKED]\n- bad\n\n## [1.2.0] - 2026-03-01\n- ok\n"
        # Act
        result = mod.find_release(text)
        # Assert
        assert [result["version"], result["date"]] == ["1.3.0", "2026-04-01"]

    def test_stops_on_a_non_string_input(self):
        # Arrange / Act
        result = mod.find_release(None)
        # Assert
        assert result["code"] == "no-dated-version"

    def test_reads_crlf_text(self):
        # Arrange / Act
        result = mod.find_release("## [1.0.0] - 2026-01-01\r\n- a\r\n")
        # Assert
        assert [result["version"], result["body"]] == ["1.0.0", "- a"]


class TestBuildMessage:
    def test_joins_the_title_and_body_with_a_blank_line(self):
        # Arrange / Act
        result = mod.build_message("1.0.0", "### Added\n- a")
        # Assert
        assert result == "Release 1.0.0\n\n### Added\n- a"

    def test_is_the_title_alone_for_an_empty_body(self):
        # Arrange / Act
        result = mod.build_message("1.0.0", "")
        # Assert
        assert result == "Release 1.0.0"

    def test_does_not_end_with_a_blank_line(self):
        # Arrange / Act
        result = mod.build_message("2.0.0", "- a")
        # Assert
        assert not result.endswith("\n")


class TestMain:
    @staticmethod
    def run(argv, read_file):
        out = {"logs": [], "errors": []}
        deps = mod.Deps(read_file, out["logs"].append, out["errors"].append)
        return mod.main(argv, deps), out

    def test_prints_the_release_json_and_exits_0(self):
        # Arrange / Act
        code, out = self.run(["CHANGELOG.md"], lambda _f: CHANGELOG)
        # Assert
        data = json.loads(out["logs"][0])
        assert [code, data["version"], data["tag"]] == [0, "1.2.0", "v1.2.0"]

    def test_tags_a_zero_padded_calver_version(self):
        # Arrange / Act
        code, out = self.run(["CHANGELOG.md"], lambda _f: "## [2026.01.0] - 2026-01-31\n- a\n")
        # Assert
        assert [code, json.loads(out["logs"][0])["tag"]] == [0, "v2026.01.0"]

    def test_prints_the_raw_message_with_message(self):
        # Arrange / Act
        code, out = self.run(["--message", "CHANGELOG.md"], lambda _f: CHANGELOG)
        # Assert
        assert [code, out["logs"][0].startswith("Release 1.2.0\n\n### Added")] == [0, True]

    def test_exits_1_with_no_changelog_when_the_file_is_missing(self):
        # Arrange
        def read_file(_f):
            raise FileNotFoundError("nope")

        # Act
        code, out = self.run(["CHANGELOG.md"], read_file)
        # Assert
        assert [code, json.loads(out["logs"][0])["code"]] == [1, "no-changelog"]

    def test_exits_1_with_no_dated_version(self):
        # Arrange / Act
        code, out = self.run(["CHANGELOG.md"], lambda _f: "## [Unreleased]\n")
        # Assert
        assert [code, json.loads(out["logs"][0])["code"]] == [1, "no-dated-version"]

    @pytest.mark.parametrize("argv", [["--message"], [], ["a", "b"], [""]])
    def test_exits_2_with_usage_on_a_missing_or_extra_file_argument(self, argv):
        # Arrange / Act
        code, out = self.run(argv, lambda _f: "")
        # Assert
        assert [code, out["errors"]] == [2, [mod.USAGE]]

    def test_rethrows_a_read_error_that_is_not_a_missing_file(self):
        # Arrange
        def read_file(_f):
            raise PermissionError("denied")

        # Act / Assert
        with pytest.raises(PermissionError, match="denied"):
            self.run(["CHANGELOG.md"], read_file)
