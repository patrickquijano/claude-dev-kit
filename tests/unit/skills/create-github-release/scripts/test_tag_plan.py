import json
from functools import cmp_to_key

import pytest
from support import load_script

mod = load_script("skills/create-github-release/scripts/tag_plan.py")


class TestParseTag:
    def test_parses_a_v_prefixed_pre_release_tag(self):
        # Arrange / Act
        result = mod.parse_tag("v1.2.3-rc.1")
        # Assert
        assert [result["prefix"], result["version"], result["pre"]] == ["v", "1.2.3-rc.1", ["rc", "1"]]

    def test_parses_a_bare_tag(self):
        # Arrange / Act
        result = mod.parse_tag("0.6.0")
        # Assert
        assert [result["prefix"], result["minor"]] == ["", 6]

    def test_drops_build_metadata_from_the_version(self):
        # Arrange / Act
        result = mod.parse_tag("v1.0.0+build.5")
        # Assert
        assert [result["tag"], result["version"]] == ["v1.0.0+build.5", "1.0.0"]

    @pytest.mark.parametrize(("tag", "version"), [("v2026.01.0", "2026.01.0"), ("2026.09.3-rc.1", "2026.09.3-rc.1")])
    def test_parses_a_zero_padded_calver_tag(self, tag, version):
        # Arrange / Act
        result = mod.parse_tag(tag)
        # Assert
        assert [result["major"], result["version"]] == [2026, version]

    @pytest.mark.parametrize("tag", ["v1.02.0", "v1999.01.0", "v12026.01.0", "v2026.00.0", "v2026.01.01"])
    def test_returns_none_for_a_leading_zero_outside_the_calver_month(self, tag):
        # Arrange / Act
        result = mod.parse_tag(tag)
        # Assert
        assert result is None

    @pytest.mark.parametrize("tag", ["latest", "v1.2", "01.2.3", "", "v", "v1.0.0\n2"])
    def test_returns_none_for_a_non_semver_tag(self, tag):
        # Arrange / Act
        result = mod.parse_tag(tag)
        # Assert
        assert result is None

    def test_returns_none_for_a_non_string(self):
        # Arrange / Act
        result = mod.parse_tag(None)
        # Assert
        assert result is None


class TestCompareTags:
    def test_orders_by_numeric_parts(self):
        # Arrange
        a, b = mod.parse_tag("v1.2.10"), mod.parse_tag("v1.2.9")
        # Act
        result = mod.compare_tags(a, b)
        # Assert
        assert result > 0

    def test_puts_a_pre_release_below_its_release(self):
        # Arrange
        a, b = mod.parse_tag("v1.0.0-rc.2"), mod.parse_tag("v1.0.0")
        # Act
        result = mod.compare_tags(a, b)
        # Assert
        assert result < 0

    def test_returns_0_for_equal_versions(self):
        # Arrange
        a, b = mod.parse_tag("v1.0.0"), mod.parse_tag("1.0.0")
        # Act
        result = mod.compare_tags(a, b)
        # Assert
        assert result == 0

    def test_compares_pre_release_identifiers_numerically(self):
        # Arrange
        a, b = mod.parse_tag("v1.0.0-rc.10"), mod.parse_tag("v1.0.0-rc.9")
        # Act
        result = mod.compare_tags(a, b)
        # Assert
        assert result > 0

    def test_puts_a_numeric_identifier_below_an_alphanumeric_one_and_a_shorter_set_below_a_longer_one(self):
        # Arrange
        pres = [mod.parse_tag(t) for t in ("v1.0.0-rc", "v1.0.0-1", "v1.0.0-rc.1", "v1.0.0-alpha")]
        # Act
        ordered = sorted(pres, key=cmp_to_key(mod.compare_tags))
        # Assert
        assert [p["tag"] for p in ordered] == ["v1.0.0-1", "v1.0.0-alpha", "v1.0.0-rc", "v1.0.0-rc.1"]


class TestDetectConvention:
    def test_detects_the_v_prefix_and_the_pre_release_style(self):
        # Arrange / Act
        result = mod.detect_convention(["v0.5.0", "v0.6.0-beta.1"])
        # Assert
        assert [result["prefix"], result["scheme"], result["style"]] == ["v", "semver", "beta"]

    def test_detects_calver_when_every_major_is_a_year(self):
        # Arrange / Act
        result = mod.detect_convention(["2026.9.0", "2026.10.1"])
        # Assert
        assert [result["prefix"], result["scheme"]] == ["", "calver"]

    @pytest.mark.parametrize("tags", [["v1.0.0", "1.1.0"], []])
    def test_prefix_is_none_for_mixed_forms_and_for_no_tags(self, tags):
        # Arrange / Act
        result = mod.detect_convention(tags)
        # Assert
        assert result["prefix"] is None

    def test_ignores_non_semver_tags(self):
        # Arrange / Act
        result = mod.detect_convention(["nightly", "v1.0.0"])
        # Assert
        assert result["parsed"] == 1

    def test_defaults_the_pre_release_style_to_rc(self):
        # Arrange / Act
        result = mod.detect_convention(["v1.0.0"])
        # Assert
        assert result["style"] == "rc"


class TestLatestStable:
    def test_returns_the_highest_stable_tag_and_skips_pre_releases(self):
        # Arrange / Act
        result = mod.latest_stable(["v1.0.0", "v1.2.0", "v1.3.0-rc.1", "v1.1.0"])
        # Assert
        assert result["tag"] == "v1.2.0"

    def test_returns_none_without_a_stable_tag(self):
        # Arrange / Act
        result = mod.latest_stable(["v1.0.0-rc.1", "latest"])
        # Assert
        assert result is None


class TestSignals:
    def test_counts_breaking_feat_fix_and_other_subjects(self):
        # Arrange
        commits = ["feat!: drop hook", "feat(x): add", "fix: bug", "docs: readme", "chore: x\n\nBREAKING CHANGE: y"]
        # Act
        result = mod.signals(commits)
        # Assert
        assert [result["breaking"], result["feat"], result["fix"], result["other"]] == [2, 1, 1, 1]

    def test_counts_labels(self):
        # Arrange / Act
        result = mod.signals([], ["bug", "bug", "enhancement"])
        # Assert
        assert result["labels"] == {"bug": 2, "enhancement": 1}

    def test_counts_a_non_conventional_subject_as_other(self):
        # Arrange / Act
        result = mod.signals(["Update things"])
        # Assert
        assert result["other"] == 1

    def test_returns_zeros_for_no_commits(self):
        # Arrange / Act
        result = mod.signals([])
        # Assert
        assert [result["breaking"], result["feat"], result["fix"], result["other"]] == [0, 0, 0, 0]


SEMVER_CONVENTION = {"prefix": "v", "scheme": "semver", "style": "rc"}


class TestCandidates:
    def test_lists_patch_minor_major_and_pre_release_with_section_flags(self):
        # Arrange / Act
        result = mod.candidates(["v0.5.0"], SEMVER_CONVENTION, ["0.6.0", "0.5.0"])
        # Assert
        assert [[c["kind"], c["tag"], c["hasSection"]] for c in result] == [
            ["patch", "v0.5.1", False],
            ["minor", "v0.6.0", True],
            ["major", "v1.0.0", False],
            ["prerelease", "v0.6.0-rc.1", False],
        ]

    def test_increments_an_existing_pre_release_of_the_same_base(self):
        # Arrange / Act
        result = next(
            c for c in mod.candidates(["v0.5.0", "v0.6.0-rc.1"], SEMVER_CONVENTION) if c["kind"] == "prerelease"
        )
        # Assert
        assert result["tag"] == "v0.6.0-rc.2"

    def test_appends_a_first_counter_to_a_non_numeric_pre_release(self):
        # Arrange / Act
        result = next(
            c for c in mod.candidates(["v0.5.0", "v0.6.0-beta"], SEMVER_CONVENTION) if c["kind"] == "prerelease"
        )
        # Assert
        assert result["tag"] == "v0.6.0-beta.1"

    def test_offers_first_versions_when_there_is_no_stable_tag(self):
        # Arrange
        convention = {**SEMVER_CONVENTION, "prefix": None}
        # Act
        result = mod.candidates([], convention)
        # Assert
        assert [c["tag"] for c in result] == ["v0.1.0", "v1.0.0"]

    def test_calver_restarts_the_micro_in_a_new_month_and_increments_in_the_same_one(self):
        # Arrange
        convention = {"prefix": "", "scheme": "calver", "style": "rc"}
        # Act
        same = mod.candidates(["2026.10.0"], convention, today="2026-10-27")
        nxt = mod.candidates(["2026.9.4"], convention, today="2026-10-27")
        # Assert
        assert [same[0]["tag"], nxt[0]["tag"]] == ["2026.10.1", "2026.10.0"]

    @pytest.mark.parametrize(
        ("tags", "expected"),
        [
            (["v2026.01.0", "v2026.12.0"], "v2027.01.0"),
            (["v2026.11.0", "v2026.12.0"], "v2027.1.0"),
        ],
        ids=["padded", "unpadded"],
    )
    def test_calver_keeps_the_zero_padding_of_the_newest_month_below_10(self, tags, expected):
        # Arrange
        convention = mod.detect_convention(tags)
        # Act
        result = mod.candidates(tags, convention, today="2027-01-05")
        # Assert
        assert [c["tag"] for c in result] == [expected]

    @pytest.mark.parametrize(
        ("tags", "expected"),
        [
            (["v2026.1.0", "v2025.01.0", "v2026.12.0"], "v2027.1.0"),
            (["v2026.01.0", "v2025.1.0", "v2026.12.0"], "v2027.01.0"),
            (["v2026.12.0"], "v2027.1.0"),
        ],
        ids=["old-padded-tag-ignored", "old-unpadded-tag-ignored", "no-month-below-10"],
    )
    def test_calver_ignores_the_padding_of_older_tags(self, tags, expected):
        # Arrange
        convention = mod.detect_convention(tags)
        # Act
        result = mod.candidates(tags, convention, today="2027-01-05")
        # Assert
        assert [c["tag"] for c in result] == [expected]

    def test_calver_without_a_valid_today_yields_no_candidate(self):
        # Arrange
        convention = {"prefix": "", "scheme": "calver", "style": "rc"}
        # Act
        result = mod.candidates(["2026.10.0"], convention, today="soon")
        # Assert
        assert result == []


class TestUnreleasedTags:
    def test_lists_pushed_tags_with_no_release_newest_first_with_section_flags(self):
        # Arrange
        tags = ["v0.5.0", "v0.6.0", "v0.7.0", "nightly"]
        # Act
        result = mod.unreleased_tags(tags, ["v0.5.0"], ["0.7.0"])
        # Assert
        assert [[t["tag"], t["hasSection"]] for t in result] == [["v0.7.0", True], ["v0.6.0", False]]

    def test_returns_nothing_when_every_tag_has_a_release(self):
        # Arrange / Act
        result = mod.unreleased_tags(["v1.0.0"], ["v1.0.0"])
        # Assert
        assert result == []

    def test_flags_a_pre_release(self):
        # Arrange / Act
        result = mod.unreleased_tags(["v1.0.0-rc.1"], [])
        # Assert
        assert [t["pre"] for t in result] == [True]


class TestPlanTags:
    def test_returns_the_convention_latest_stable_candidates_and_signals(self):
        # Arrange
        data = {"tags": ["v0.5.0", "v0.6.0"], "commits": ["feat: a"], "changelogVersions": ["0.7.0"]}
        # Act
        result = mod.plan_tags(data)
        # Assert
        assert [
            result["ok"],
            result["latestStable"],
            result["signals"]["feat"],
            result["candidates"][1]["hasSection"],
        ] == [
            True,
            "v0.6.0",
            1,
            True,
        ]

    def test_plans_a_zero_padded_calver_repo(self):
        # Arrange
        data = {"tags": ["v2026.01.0"], "changelogVersions": ["2026.01.0"], "today": "2026-01-20"}
        # Act
        result = mod.plan_tags(data)
        # Assert
        assert [
            result["convention"]["scheme"],
            result["latestStable"],
            result["candidates"][0]["tag"],
            result["unreleased"][0]["hasSection"],
        ] == ["calver", "v2026.01.0", "v2026.01.1", True]

    def test_returns_the_unreleased_tags_from_tags_and_releases(self):
        # Arrange
        data = {"tags": ["v0.5.0", "v0.6.0"], "releases": ["v0.5.0"]}
        # Act
        result = mod.plan_tags(data)
        # Assert
        assert [t["tag"] for t in result["unreleased"]] == ["v0.6.0"]

    @pytest.mark.parametrize(
        "data",
        [{"tags": ["v1.0.0"], "releases": "v1.0.0"}, {"tags": "v1.0.0"}, {"tags": ["v1.0.0"], "labels": None}, None, 3],
    )
    def test_rejects_a_non_array_field_or_a_missing_input(self, data):
        # Arrange / Act
        result = mod.plan_tags(data)
        # Assert
        assert result["code"] == "bad-input"

    @pytest.mark.parametrize("today", [None, "2026-13-45"])
    def test_rejects_calver_tags_without_a_valid_today(self, today):
        # Arrange
        data = {"tags": ["2026.10.0"], "today": today}
        # Act
        result = mod.plan_tags(data)
        # Assert
        assert result["code"] == "bad-today"


class TestMain:
    @staticmethod
    def run(argv, stdin):
        out = {"logs": [], "errors": []}
        deps = mod.Deps(lambda: stdin, out["logs"].append, out["errors"].append)
        return mod.main(argv, deps), out

    def test_prints_the_plan_and_exits_0(self):
        # Arrange
        stdin = json.dumps({"tags": ["v1.0.0"]})
        # Act
        code, out = self.run([], stdin)
        # Assert
        assert [code, json.loads(out["logs"][0])["latestStable"]] == [0, "v1.0.0"]

    def test_prints_compact_json(self):
        # Arrange
        stdin = json.dumps({"tags": []})
        # Act
        _code, out = self.run([], stdin)
        # Assert
        assert out["logs"][0].startswith('{"ok":true,"convention":{"prefix":null')

    def test_exits_1_on_invalid_json(self):
        # Arrange / Act
        code, out = self.run([], "{nope")
        # Assert
        assert [code, json.loads(out["logs"][0])["code"]] == [1, "bad-json"]

    @pytest.mark.parametrize("argv", [["--x"], ["extra"]])
    def test_exits_2_with_usage_when_given_arguments(self, argv):
        # Arrange / Act
        code, out = self.run(argv, "{}")
        # Assert
        assert [code, out["errors"]] == [2, [mod.USAGE]]

    def test_exits_1_when_the_plan_is_a_stop(self):
        # Arrange
        stdin = json.dumps({"tags": "x"})
        # Act
        code, _out = self.run([], stdin)
        # Assert
        assert code == 1
