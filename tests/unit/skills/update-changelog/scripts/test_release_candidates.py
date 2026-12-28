import json

import pytest
from support import load_script

mod = load_script("skills/update-changelog/scripts/release_candidates.py")


def bumps(result):
    return [f"{c['bump']}:{c['version']}" for c in result["candidates"]]


class TestIsBreaking:
    @pytest.mark.parametrize("change_type", ["removed", "Removed", "breaking", "feat!"])
    def test_flags_removed_breaking_and_a_type_ending_in_a_bang(self, change_type):
        # Arrange / Act
        result = mod.is_breaking(change_type)
        # Assert
        assert result is True

    @pytest.mark.parametrize("change_type", ["Added", "Fixed", "removed-ish"])
    def test_does_not_flag_other_types(self, change_type):
        # Arrange / Act
        result = mod.is_breaking(change_type)
        # Assert
        assert result is False


class TestCandidates:
    def test_offers_major_minor_and_patch_for_a_breaking_and_added_range(self):
        # Arrange
        latest, types = "1.2.3", ["Removed", "Added"]
        # Act
        result = mod.candidates(latest, types)
        # Assert
        assert bumps(result) == ["major:2.0.0", "minor:1.3.0", "patch:1.2.4"]

    def test_shifts_down_one_level_while_the_major_is_0(self):
        # Arrange
        latest, types = "0.4.1", ["Removed", "Added"]
        # Act
        result = mod.candidates(latest, types)
        # Assert
        assert bumps(result) == ["minor:0.5.0", "patch:0.4.2"]

    def test_offers_0_1_0_and_1_0_0_when_nothing_is_released(self):
        # Arrange
        latest, types = None, ["Added"]
        # Act
        result = mod.candidates(latest, types)
        # Assert
        assert [c["version"] for c in result["candidates"]] == ["0.1.0", "1.0.0"]

    def test_drops_a_pre_release_suffix_from_the_latest_version(self):
        # Arrange
        latest, types = "1.0.0-rc.1", ["Fixed"]
        # Act
        result = mod.candidates(latest, types)
        # Assert
        assert bumps(result) == ["patch:1.0.1"]

    def test_rejects_a_non_version_latest(self):
        # Arrange
        latest, types = "v1", []
        # Act
        result = mod.candidates(latest, types)
        # Assert
        assert [result["ok"], result["errors"][0]["code"]] == [False, "invalid-version"]

    @pytest.mark.parametrize(
        ("latest", "today", "expected"),
        [
            ("2026.01.0", "2026-03-15", ["calver:2026.03.0"]),
            ("2026.09.3", "2026-09-30", ["calver:2026.09.4"]),
            ("2026.1.2", "2026-01-31", ["calver:2026.1.3"]),
            ("2026.1.2", "2026-03-01", ["calver:2026.3.0"]),
            ("2026.09.3", "2026-10-01", ["calver:2026.10.0"]),
            ("2026.12.5", "2026-12-29", ["calver:2026.12.6"]),
            ("2025.03.4", "2026-03-01", ["calver:2026.03.0"]),
        ],
    )
    def test_offers_only_the_next_date_version_for_a_calver_latest(self, latest, today, expected):
        # Arrange
        types = ["Removed", "Added"]
        # Act
        result = mod.candidates(latest, types, today)
        # Assert
        assert (result["latest"], bumps(result)) == (latest, expected)

    @pytest.mark.parametrize(
        ("latest", "today", "expected"),
        [
            ("2026.01", "2026-03-15", ["calver:2026.03"]),
            ("2026.3", "2026-04-01", ["calver:2026.4"]),
            ("2026.03", "2026-03-15", ["calver:2026.03.1"]),
        ],
    )
    def test_handles_a_two_part_calver_latest(self, latest, today, expected):
        # Arrange
        types = ["Fixed"]
        # Act
        result = mod.candidates(latest, types, today)
        # Assert
        assert (result["latest"], bumps(result)) == (latest, expected)

    @pytest.mark.parametrize(
        ("latest", "today", "expected"),
        [
            ("2026.12.1", "2027-01-05", ["calver:2027.01.0", "calver:2027.1.0"]),
            ("2026.10", "2027-09-05", ["calver:2027.09", "calver:2027.9"]),
        ],
    )
    def test_offers_both_month_forms_when_the_padding_is_unknowable(self, latest, today, expected):
        # Arrange
        types = ["Removed"]
        # Act
        result = mod.candidates(latest, types, today)
        # Assert
        assert bumps(result) == expected

    def test_says_which_month_form_each_of_two_calver_candidates_is(self):
        # Arrange
        latest, types = "2026.11.0", []
        # Act
        result = mod.candidates(latest, types, "2027-02-01")
        # Assert
        assert [c["reason"] for c in result["candidates"]] == [
            "next CalVer version for today, zero-padded month",
            "next CalVer version for today, unpadded month",
        ]

    def test_drops_a_suffix_from_a_calver_latest(self):
        # Arrange
        latest, types = "2026.03.1-rc.1", ["Fixed"]
        # Act
        result = mod.candidates(latest, types, "2026-03-15")
        # Assert
        assert (result["latest"], bumps(result)) == ("2026.03.1", ["calver:2026.03.2"])

    @pytest.mark.parametrize("today", [None, "", "2026-3-15", "2026-13-01", "20260315", "2026-03-15T00:00"])
    def test_rejects_a_missing_or_malformed_today_for_a_calver_latest(self, today):
        # Arrange
        latest, types = "2026.01.0", ["Fixed"]
        # Act
        result = mod.candidates(latest, types, today)
        # Assert
        assert [result["ok"], result["errors"][0]["code"]] == [False, "invalid-today"]

    @pytest.mark.parametrize(
        ("latest", "expected"),
        [("1.2.3", ["patch:1.2.4"]), ("2026.13.0", ["patch:2026.13.1"]), (None, ["initial:0.1.0", "initial:1.0.0"])],
    )
    def test_ignores_today_without_a_calver_latest(self, latest, expected):
        # Arrange
        types = ["Fixed"]
        # Act
        result = mod.candidates(latest, types, "not-a-date")
        # Assert
        assert bumps(result) == expected

    @pytest.mark.parametrize("latest", ["1.02.0", "1999.01.0", "3000.01.0", "2026.00.0", "2026.001.0", "2026.01.01"])
    def test_rejects_a_zero_padded_part_outside_a_calver_month(self, latest):
        # Arrange
        types = ["Fixed"]
        # Act
        result = mod.candidates(latest, types)
        # Assert
        assert [result["ok"], result["errors"][0]["code"]] == [False, "invalid-version"]

    def test_offers_only_patch_when_nothing_breaks_or_adds(self):
        # Arrange
        latest, types = "2.0.0", ["Fixed", ""]
        # Act
        result = mod.candidates(latest, types)
        # Assert
        assert bumps(result) == ["patch:2.0.1"]

    def test_labels_the_patch_of_a_zero_major_with_an_added_change(self):
        # Arrange
        latest, types = "0.1.0", ["feat"]
        # Act
        result = mod.candidates(latest, types)
        # Assert
        assert result["candidates"][0]["reason"] == "Added change while the major version is 0"


def run(argv, today="2026-03-15"):
    logs, errors = [], []
    code = mod.main(argv, mod.Deps(logs.append, errors.append, lambda: today))
    return code, logs, errors


class TestMain:
    def test_uses_the_injected_today_for_a_calver_latest(self):
        # Arrange
        argv = ["candidates", "--latest", "2026.01.0", "--types", "Removed"]
        # Act
        code, logs, _errors = run(argv)
        # Assert
        assert [code, json.loads(logs[0])["candidates"][0]["version"]] == [0, "2026.03.0"]

    def test_exits_1_for_a_calver_latest_with_a_malformed_today(self):
        # Arrange
        argv = ["candidates", "--latest", "2026.01.0"]
        # Act
        code, _logs, _errors = run(argv, today="today")
        # Assert
        assert code == 1

    def test_prints_candidates_json_and_exits_0(self):
        # Arrange
        argv = ["candidates", "--latest", "1.0.0", "--types", "Added,Fixed"]
        # Act
        code, logs, _errors = run(argv)
        # Assert
        assert [code, json.loads(logs[0])["candidates"][0]["version"]] == [0, "1.1.0"]

    def test_treats_none_as_no_release(self):
        # Arrange
        argv = ["candidates", "--latest", "none", "--types", ""]
        # Act
        code, logs, _errors = run(argv)
        # Assert
        assert [code, json.loads(logs[0])["latest"]] == [0, None]

    @pytest.mark.parametrize("argv", [["candidates"], [], ["nope", "--latest", "1.0.0"]])
    def test_prints_usage_and_exits_2_without_latest_or_a_known_command(self, argv):
        # Arrange / Act
        code, _logs, errors = run(argv)
        # Assert
        assert [code, len(errors)] == [2, 1]

    def test_exits_1_for_an_invalid_latest_version(self):
        # Arrange
        argv = ["candidates", "--latest", "abc"]
        # Act
        code, _logs, _errors = run(argv)
        # Assert
        assert code == 1
