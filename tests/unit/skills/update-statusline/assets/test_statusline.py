import json

import pytest
from support import load_script

mod = load_script("skills/update-statusline/assets/statusline.py")

ESC = chr(27)
CSI = chr(0x9B)
BIDI = chr(0x202E)
BOLD = f"{ESC}[1m"
CYAN = f"{ESC}[36m"
BLUE = f"{ESC}[34m"
MAGENTA = f"{ESC}[35m"
RESET = f"{ESC}[0m"
BRANCH = f"{ESC}[38;5;205m"
GREEN = f"{ESC}[32m"
YELLOW = f"{ESC}[33m"
ORANGE = f"{ESC}[38;5;208m"
RED = f"{ESC}[31m"
INPUT = {"cwd": "/work/app", "model": {"display_name": "Model"}}
NOW = 1_000
PLAIN = {"NO_COLOR": "1"}


def render_with(name, data=INPUT, env=None, limit=lambda _size: None, dirty=lambda _dir: False):
    return mod.render(data, now_seconds=NOW, branch=lambda _dir: name, dirty=dirty, env=env or {}, limit=limit)


class TestPaint:
    def test_wraps_text_in_the_styles_and_a_reset(self):
        # Arrange / Act
        text = mod.paint("hi", [BOLD, GREEN], {})
        # Assert
        assert text == f"{BOLD}{GREEN}hi{RESET}"

    def test_wraps_text_in_a_reset_alone_without_styles(self):
        # Arrange / Act
        text = mod.paint("hi", [], {})
        # Assert
        assert text == f"hi{RESET}"

    def test_returns_the_plain_text_when_no_color_is_set(self):
        # Arrange / Act
        text = mod.paint("hi", [BOLD], PLAIN)
        # Assert
        assert text == "hi"

    def test_does_not_treat_an_empty_no_color_as_set(self):
        # Arrange / Act
        text = mod.paint("hi", [BOLD], {"NO_COLOR": ""})
        # Assert
        assert text == f"{BOLD}hi{RESET}"


class TestRenderBranchSegment:
    def test_emphasizes_the_branch_name_with_bold_and_the_branch_color(self):
        # Arrange / Act
        line = render_with("feat/x")
        # Assert
        assert f"{BOLD}{BRANCH}feat/x{RESET}" in line

    def test_keeps_the_git_wrapper_in_its_own_color(self):
        # Arrange / Act
        line = render_with("main")
        # Assert
        assert f"{MAGENTA}git:({RESET}" in line
        assert f"{MAGENTA}){RESET}" in line

    def test_marks_a_dirty_working_tree_with_a_yellow_cross_after_the_wrapper(self):
        # Arrange / Act
        line = render_with("main", INPUT, dirty=lambda _dir: True)
        # Assert
        assert f"{MAGENTA}){RESET} {YELLOW}✗{RESET}" in line

    def test_prints_no_cross_for_a_clean_working_tree(self):
        # Arrange / Act
        line = render_with("main", INPUT, env=PLAIN)
        # Assert
        assert "✗" not in line

    def test_prints_no_escapes_when_no_color_is_set(self):
        # Arrange / Act
        line = render_with("main", INPUT, env=PLAIN)
        # Assert
        assert ESC not in line
        assert "git:(main)" in line

    def test_omits_the_branch_segment_without_a_branch(self):
        # Arrange / Act
        line = render_with(None)
        # Assert
        assert "git:(" not in line

    def test_leaves_the_other_segments_unchanged(self):
        # Arrange / Act
        line = render_with("main")
        # Assert
        assert mod.paint("app", [BOLD, CYAN], {}) in line
        assert mod.paint("Model", [BOLD, BLUE], {}) in line


class TestFormatTokens:
    def test_prints_counts_under_a_thousand_as_is(self):
        # Arrange / Act
        text = mod.format_tokens(999)
        # Assert
        assert text == "999"

    @pytest.mark.parametrize(("tokens", "expected"), [(1_234, "1.23k"), (12_345, "12.3k"), (123_456, "123k")])
    def test_prints_thousands_with_two_one_or_no_decimals_by_magnitude(self, tokens, expected):
        # Arrange / Act
        text = mod.format_tokens(tokens)
        # Assert
        assert text == expected

    @pytest.mark.parametrize(("tokens", "expected"), [(1_234_567, "1.23M"), (12_345_678, "12.3M")])
    def test_prints_millions_with_two_or_one_decimals_and_trims_trailing_zeros(self, tokens, expected):
        # Arrange / Act
        text = mod.format_tokens(tokens)
        # Assert
        assert text == expected

    @pytest.mark.parametrize(("tokens", "expected"), [(9_999, "10.0k"), (999_999, "1M")])
    def test_chooses_the_tier_on_the_rounded_value(self, tokens, expected):
        # Arrange / Act
        text = mod.format_tokens(tokens)
        # Assert
        assert text == expected

    def test_rounds_fractional_counts_below_a_thousand(self):
        # Arrange / Act
        text = mod.format_tokens(0.4)
        # Assert
        assert text == "0"

    @pytest.mark.parametrize(("tokens", "expected"), [(1_125, "1.13k"), (0.5, "1"), (1_135, "1.14k")])
    def test_rounds_halves_up_like_javascript(self, tokens, expected):
        # Arrange / Act
        text = mod.format_tokens(tokens)
        # Assert
        assert text == expected


class TestTokenColor:
    @pytest.mark.parametrize(
        ("tokens", "expected"),
        [(0, GREEN), (50_000, YELLOW), (100_000, ORANGE), (150_000, RED)],
    )
    def test_maps_each_tier_to_its_color(self, tokens, expected):
        # Arrange / Act
        color = mod.token_color(tokens)
        # Assert
        assert color == expected

    @pytest.mark.parametrize(("tokens", "expected"), [(49_999, GREEN), (99_999, YELLOW), (149_999, ORANGE)])
    def test_keeps_a_tier_just_under_its_boundary(self, tokens, expected):
        # Arrange / Act
        color = mod.token_color(tokens)
        # Assert
        assert color == expected


class TestGradientColor:
    def test_returns_the_green_and_red_end_stops_at_0_and_100(self):
        # Arrange / Act
        colors = [mod.gradient_color(0), mod.gradient_color(100)]
        # Assert
        assert colors == [f"{ESC}[38;2;64;192;87m", f"{ESC}[38;2;225;70;60m"]

    def test_returns_the_yellow_and_orange_stops_at_a_third_and_two_thirds(self):
        # Arrange / Act
        colors = [mod.gradient_color(100 / 3), mod.gradient_color(200 / 3)]
        # Assert
        assert colors == [f"{ESC}[38;2;232;190;40m", f"{ESC}[38;2;240;130;40m"]

    def test_blends_between_two_stops(self):
        # Arrange / Act
        color = mod.gradient_color(100 / 6)
        # Assert
        assert color == f"{ESC}[38;2;148;191;64m"

    def test_clamps_values_outside_0_to_100(self):
        # Arrange / Act
        colors = [mod.gradient_color(-20), mod.gradient_color(250)]
        # Assert
        assert colors == [mod.gradient_color(0), mod.gradient_color(100)]


class TestModelColor:
    def test_maps_each_known_family_to_its_color_regardless_of_case(self):
        # Arrange / Act
        colors = [mod.model_color("Opus 5.5"), mod.model_color("claude-SONNET"), mod.model_color("Haiku")]
        # Assert
        assert colors == [f"{ESC}[38;2;167;139;250m", f"{ESC}[38;2;96;165;250m", f"{ESC}[38;2;45;212;191m"]

    def test_keeps_an_unknown_family_blue(self):
        # Arrange / Act
        colors = [mod.model_color("Model"), mod.model_color("")]
        # Assert
        assert colors == [BLUE, BLUE]


class TestEffortColor:
    def test_maps_each_known_level_to_a_distinct_gradient_color(self):
        # Arrange / Act
        colors = [mod.effort_color(level) for level in ("low", "medium", "high", "xhigh", "max")]
        # Assert
        assert colors == [mod.gradient_color(p) for p in (0, 25, 50, 75, 100)]

    @pytest.mark.parametrize("level", ["turbo", "toString", ""])
    def test_falls_back_to_dim_for_an_unknown_level(self, level):
        # Arrange / Act
        color = mod.effort_color(level)
        # Assert
        assert color == f"{ESC}[2m"


class TestFormatTimeLeft:
    @pytest.mark.parametrize(("seconds", "expected"), [(59, "0m left"), (61, "1m left"), (3_599, "59m left")])
    def test_prints_minutes_only_under_an_hour_flooring_partial_minutes(self, seconds, expected):
        # Arrange / Act
        text = mod.format_time_left(seconds, False)
        # Assert
        assert text == expected

    @pytest.mark.parametrize(("seconds", "expected"), [(3_600, "1h 0m left"), (3_660, "1h 1m left")])
    def test_prints_hours_and_minutes_from_an_hour(self, seconds, expected):
        # Arrange / Act
        text = mod.format_time_left(seconds, False)
        # Assert
        assert text == expected

    @pytest.mark.parametrize(
        ("seconds", "allow_days", "expected"),
        [(90_060, True, "1d 1h 1m left"), (90_060, False, "25h 1m left"), (86_399, True, "23h 59m left")],
    )
    def test_prints_days_only_when_allowed_and_at_least_a_day_remains(self, seconds, allow_days, expected):
        # Arrange / Act
        text = mod.format_time_left(seconds, allow_days)
        # Assert
        assert text == expected

    @pytest.mark.parametrize(("allow_days", "expected"), [(True, "1d 0h 0m left"), (False, "24h 0m left")])
    def test_switches_to_days_at_exactly_86400_seconds_when_allowed(self, allow_days, expected):
        # Arrange / Act
        text = mod.format_time_left(86_400, allow_days)
        # Assert
        assert text == expected

    @pytest.mark.parametrize(("seconds", "allow_days"), [(0, False), (-50, True)])
    def test_clamps_a_negative_or_zero_time_to_zero_minutes(self, seconds, allow_days):
        # Arrange / Act
        text = mod.format_time_left(seconds, allow_days)
        # Assert
        assert text == "0m left"


def unavailable(*_args):
    raise mod.GitUnavailableError("git failed")


class TestGitBranch:
    def test_returns_the_symbolic_branch_name(self):
        # Arrange
        calls = []

        def run(args):
            calls.append(list(args))
            return "main"

        # Act
        name = mod.git_branch("/work/app", run)
        # Assert
        assert name == "main"
        assert calls[0][:2] == ["-C", "/work/app"]
        assert len(calls) == 1

    def test_falls_back_to_the_short_hash_on_a_detached_head(self):
        # Arrange
        def run(args):
            if "symbolic-ref" in args:
                raise mod.GitUnavailableError("exit 128")
            return "abc1234"

        # Act
        name = mod.git_branch("/work/app", run)
        # Assert
        assert name == "abc1234"

    @pytest.mark.parametrize("directory", [None, ""])
    def test_returns_none_without_a_directory(self, directory):
        # Arrange
        def run(_args):
            raise RuntimeError("must not run")

        # Act
        name = mod.git_branch(directory, run)
        # Assert
        assert name is None

    def test_returns_none_when_git_is_missing_times_out_or_fails(self):
        # Arrange / Act
        name = mod.git_branch("/work/app", unavailable)
        # Assert
        assert name is None

    def test_rethrows_an_unexpected_error(self):
        # Arrange
        def run(_args):
            raise PermissionError("denied")

        # Act / Assert
        with pytest.raises(PermissionError):
            mod.git_branch("/work/app", run)

    def test_rethrows_an_unexpected_error_from_the_fallback(self):
        # Arrange
        def run(args):
            if "symbolic-ref" in args:
                raise mod.GitUnavailableError("exit 128")
            raise PermissionError("denied")

        # Act / Assert
        with pytest.raises(PermissionError):
            mod.git_branch("/work/app", run)


class TestGitDirty:
    def test_returns_true_when_git_status_lists_changes(self):
        # Arrange
        calls = []

        def run(args):
            calls.append(list(args))
            return "M file.txt"

        # Act
        dirty = mod.git_dirty("/work/app", run)
        # Assert
        assert dirty is True
        assert calls[0][:2] == ["-C", "/work/app"]
        assert "status" in calls[0]
        assert "--porcelain" in calls[0]

    def test_returns_false_for_a_clean_tree(self):
        # Arrange / Act
        dirty = mod.git_dirty("/work/app", lambda _args: "")
        # Assert
        assert dirty is False

    @pytest.mark.parametrize("directory", [None, ""])
    def test_returns_false_without_a_directory(self, directory):
        # Arrange
        def run(_args):
            raise RuntimeError("must not run")

        # Act
        dirty = mod.git_dirty(directory, run)
        # Assert
        assert dirty is False

    def test_returns_false_when_git_is_missing_times_out_or_exits_non_zero(self):
        # Arrange / Act
        dirty = mod.git_dirty("/work/app", unavailable)
        # Assert
        assert dirty is False

    def test_rethrows_an_unexpected_error(self):
        # Arrange
        def run(_args):
            raise PermissionError("denied")

        # Act / Assert
        with pytest.raises(PermissionError):
            mod.git_dirty("/work/app", run)

    def test_still_rethrows_an_unexpected_git_error(self):
        # Arrange
        def run(_args):
            raise RuntimeError("boom")

        # Act / Assert
        with pytest.raises(RuntimeError, match="boom"):
            mod.git_dirty("/work/app", run)


def settings_file(settings):
    return lambda _path: json.dumps(settings)


def missing(_path):
    raise FileNotFoundError("missing")


class TestAutoCompactLimit:
    def test_caps_the_configured_window_at_the_context_window(self):
        # Arrange
        env = {"HOME": "/h", "CLAUDE_CODE_AUTO_COMPACT_WINDOW": "200k"}
        # Act
        limit = mod.auto_compact_limit(1_000_000, env, missing)
        # Assert
        assert limit == 200_000

    def test_prefers_the_environment_window_over_settings_json(self):
        # Arrange
        env = {"HOME": "/h", "CLAUDE_CODE_AUTO_COMPACT_WINDOW": "200k"}
        # Act
        limit = mod.auto_compact_limit(1_000_000, env, settings_file({"autoCompactWindow": "300k"}))
        # Assert
        assert limit == 200_000

    @pytest.mark.parametrize("value", ["abc", "200x"])
    def test_falls_back_to_the_context_window_for_an_unparseable_value(self, value):
        # Arrange
        env = {"HOME": "/h", "CLAUDE_CODE_AUTO_COMPACT_WINDOW": value}
        # Act
        limit = mod.auto_compact_limit(400_000, env, missing)
        # Assert
        assert limit == 400_000

    def test_falls_back_to_the_context_window_when_settings_json_is_not_an_object(self):
        # Arrange / Act
        limit = mod.auto_compact_limit(400_000, {"HOME": "/h"}, lambda _path: "[1]")
        # Assert
        assert limit == 400_000

    def test_caps_a_500k_window_at_a_400000_context_window(self):
        # Arrange
        env = {"HOME": "/h", "CLAUDE_CODE_AUTO_COMPACT_WINDOW": "500k"}
        # Act
        limit = mod.auto_compact_limit(400_000, env, missing)
        # Assert
        assert limit == 400_000

    def test_reads_the_window_from_settings_json_and_accepts_a_suffix(self):
        # Arrange / Act
        limit = mod.auto_compact_limit(1_000_000, {"HOME": "/h"}, settings_file({"autoCompactWindow": "0.5m"}))
        # Assert
        assert limit == 500_000

    def test_reads_a_numeric_window_from_settings_json(self):
        # Arrange / Act
        limit = mod.auto_compact_limit(1_000_000, {"HOME": "/h"}, settings_file({"autoCompactWindow": 300_000}))
        # Assert
        assert limit == 300_000

    def test_falls_back_to_the_context_window_when_none_is_configured(self):
        # Arrange / Act
        limit = mod.auto_compact_limit(400_000, {"HOME": "/h"}, missing)
        # Assert
        assert limit == 400_000

    def test_falls_back_to_the_context_window_when_the_configured_one_is_below_the_minimum(self):
        # Arrange
        env = {"HOME": "/h", "CLAUDE_CODE_AUTO_COMPACT_WINDOW": "50k"}
        # Act
        limit = mod.auto_compact_limit(400_000, env, missing)
        # Assert
        assert limit == 400_000

    def test_returns_none_when_auto_compact_is_disabled_in_settings(self):
        # Arrange / Act
        limit = mod.auto_compact_limit(400_000, {"HOME": "/h"}, settings_file({"autoCompactEnabled": False}))
        # Assert
        assert limit is None

    def test_returns_none_when_disable_auto_compact_is_1(self):
        # Arrange / Act
        limit = mod.auto_compact_limit(400_000, {"HOME": "/h", "DISABLE_AUTO_COMPACT": "1"}, missing)
        # Assert
        assert limit is None

    def test_returns_none_with_no_window_size_and_nothing_configured(self):
        # Arrange / Act
        limit = mod.auto_compact_limit(None, {"HOME": "/h"}, missing)
        # Assert
        assert limit is None

    def test_uses_the_configured_window_when_the_context_window_is_unknown(self):
        # Arrange
        env = {"HOME": "/h", "CLAUDE_CODE_AUTO_COMPACT_WINDOW": "300000"}
        # Act
        limit = mod.auto_compact_limit(None, env, missing)
        # Assert
        assert limit == 300_000

    def test_treats_invalid_settings_json_as_no_settings(self):
        # Arrange / Act
        limit = mod.auto_compact_limit(400_000, {"HOME": "/h"}, lambda _path: "{not json")
        # Assert
        assert limit == 400_000

    def test_skips_settings_when_home_is_unset(self):
        # Arrange
        def read(_path):
            raise RuntimeError("must not read")

        # Act
        limit = mod.auto_compact_limit(400_000, {}, read)
        # Assert
        assert limit == 400_000

    def test_rethrows_an_unexpected_read_error(self):
        # Arrange
        def read(_path):
            raise PermissionError("denied")

        # Act / Assert
        with pytest.raises(PermissionError):
            mod.auto_compact_limit(400_000, {"HOME": "/h"}, read)


class TestRender:
    def test_prints_the_token_count_and_context_percentage_computed_from_the_window_size(self):
        # Arrange
        data = {"context_window": {"total_input_tokens": 12_345, "context_window_size": 100_000}}
        # Act
        line = render_with(None, data, env=PLAIN)
        # Assert
        assert line == "12.3k / 100k (12%)"

    def test_prefers_the_reported_context_percentage(self):
        # Arrange
        data = {"context_window": {"total_input_tokens": 1_000, "used_percentage": 42.4}}
        # Act
        line = render_with(None, data, env=PLAIN)
        # Assert
        assert line == "1.00k (42%)"

    def test_prints_the_auto_compact_window_with_its_percentage_after_the_context_window(self):
        # Arrange
        data = {"context_window": {"total_input_tokens": 120_000, "context_window_size": 1_000_000}}
        # Act
        line = render_with(None, data, env=PLAIN, limit=lambda _size: 200_000)
        # Assert
        assert line == "120k / 1M (12%) / 200k (60%)"

    def test_colors_the_auto_compact_percentage_with_the_gradient_at_its_own_percentage(self):
        # Arrange
        def at(tokens):
            return {"context_window": {"total_input_tokens": tokens, "context_window_size": 1_000_000}}

        # Act
        low = render_with(None, at(20_000), limit=lambda _size: 200_000)
        high = render_with(None, at(180_000), limit=lambda _size: 200_000)
        # Assert
        assert low.endswith(f"{BOLD}{mod.gradient_color(10)}200k (10%){RESET}")
        assert high.endswith(f"{BOLD}{mod.gradient_color(90)}200k (90%){RESET}")

    def test_colors_the_context_part_with_the_gradient_at_the_context_percentage(self):
        # Arrange
        data = {"context_window": {"total_input_tokens": 500_000, "context_window_size": 1_000_000}}
        # Act
        line = render_with(None, data)
        # Assert
        assert line == f"{BOLD}{mod.gradient_color(50)}500k / 1M (50%){RESET}"

    def test_omits_the_auto_compact_part_when_the_limit_is_unavailable(self):
        # Arrange
        data = {"context_window": {"total_input_tokens": 4_000, "context_window_size": 200_000}}
        # Act
        line = render_with(None, data, env=PLAIN, limit=lambda _size: None)
        # Assert
        assert line == "4.00k / 200k (2%)"

    def test_prints_the_zero_token_context_and_the_limit_when_only_the_limit_is_known(self):
        # Arrange / Act
        line = render_with(None, {}, env=PLAIN, limit=lambda _size: 200_000)
        # Assert
        assert line == "0 / 200k (0%)"

    def test_prints_a_zero_limit_without_a_percentage(self):
        # Arrange / Act
        line = render_with(None, {}, env=PLAIN, limit=lambda _size: 0)
        # Assert
        assert line == "0 / 0"

    def test_prints_nothing_for_the_context_when_no_context_data_exists(self):
        # Arrange / Act
        line = render_with(None, {}, env=PLAIN)
        # Assert
        assert line == ""

    def test_separates_the_context_and_auto_compact_parts_with_a_dim_slash(self):
        # Arrange
        data = {"context_window": {"total_input_tokens": 10_000, "context_window_size": 100_000}}
        # Act
        line = render_with(None, data, limit=lambda _size: 100_000)
        # Assert
        assert f"{RESET} {ESC}[2m/{RESET} " in line

    def test_prints_the_rate_limit_usage_and_the_time_left(self):
        # Arrange
        data = {"rate_limits": {"five_hour": {"used_percentage": 50, "resets_at": NOW + 3_660}}}
        # Act
        line = render_with(None, data, env=PLAIN)
        # Assert
        assert line == "5h - 50% - 1h 1m left"

    def test_prints_both_rate_limit_windows_separated_by_a_bar(self):
        # Arrange
        data = {
            "rate_limits": {
                "five_hour": {"used_percentage": 10, "resets_at": NOW + 600},
                "seven_day": {"used_percentage": 20, "resets_at": NOW + 90_000},
            }
        }
        # Act
        line = render_with(None, data, env=PLAIN)
        # Assert
        assert line == "5h - 10% - 10m left │ 7d - 20% - 1d 1h 0m left"

    def test_colors_the_time_left_by_the_share_of_the_window_that_remains(self):
        # Arrange
        data = {"rate_limits": {"five_hour": {"used_percentage": 20, "resets_at": NOW + 4_500}}}
        # Act
        line = render_with(None, data)
        # Assert
        assert f"{BOLD}{mod.gradient_color(20)}20%{RESET}" in line
        assert f"{mod.gradient_color(25)}1h 15m left{RESET}" in line

    def test_colors_the_model_by_family_and_the_effort_by_level(self):
        # Arrange
        data = {"model": {"display_name": "Opus 5.5"}, "effort": {"level": "max"}}
        # Act
        line = render_with(None, data)
        # Assert
        assert line == f"{BOLD}{mod.model_color('Opus 5.5')}Opus 5.5{RESET} {mod.gradient_color(100)}max{RESET}"

    def test_drops_a_rate_limit_window_past_its_reset(self):
        # Arrange
        data = {"rate_limits": {"seven_day": {"used_percentage": 90, "resets_at": NOW - 1}}}
        # Act
        line = render_with(None, data, env=PLAIN)
        # Assert
        assert line == ""

    @pytest.mark.parametrize("data", [None, "text", []])
    def test_renders_an_empty_line_for_a_null_or_non_object_payload(self, data):
        # Arrange / Act
        line = render_with(None, data)
        # Assert
        assert line == ""

    def test_ignores_a_directory_that_is_not_a_string(self):
        # Arrange
        data = {"cwd": 42, "workspace": {"current_dir": {"path": "/x"}}}
        # Act
        line = render_with(None, data, env=PLAIN)
        # Assert
        assert line == ""

    def test_prints_no_directory_when_current_dir_is_empty(self):
        # Arrange
        data = {"cwd": "/work/app", "workspace": {"current_dir": ""}}
        # Act
        line = render_with(None, data, env=PLAIN)
        # Assert
        assert line == ""

    def test_falls_back_to_cwd_when_current_dir_is_absent(self):
        # Arrange
        data = {"cwd": "/work/app", "workspace": {}}
        # Act
        line = render_with(None, data, env=PLAIN)
        # Assert
        assert line == "app"

    def test_prefers_current_dir_over_cwd(self):
        # Arrange
        data = {"cwd": "/work/app", "workspace": {"current_dir": "/work/lib"}}
        # Act
        line = render_with(None, data, env=PLAIN)
        # Assert
        assert line == "lib"

    def test_uses_the_last_path_segment_when_the_directory_has_a_trailing_slash(self):
        # Arrange / Act
        line = render_with(None, {"cwd": "/work/app/"}, env=PLAIN)
        # Assert
        assert line == "app"

    def test_strips_control_characters_from_payload_text(self):
        # Arrange
        data = {"cwd": "/work/app", "model": {"display_name": f"Mo{ESC}[2Jdel"}}
        # Act
        line = render_with(f"ma{ESC}in", data, env=PLAIN)
        # Assert
        assert ESC not in line
        assert "git:(main)" in line
        assert "Mo[2Jdel" in line

    def test_strips_c1_characters_and_bidi_overrides_from_payload_text(self):
        # Arrange
        data = {"cwd": "/work/a", "model": {"display_name": f"Mo{CSI}d{BIDI}el"}}
        # Act
        line = render_with(None, data, env=PLAIN)
        # Assert
        assert line == "a │ Model"

    def test_strips_every_bidi_and_separator_code_point_at_the_range_edges(self):
        # Arrange
        stripped = [0x200E, 0x200F, 0x061C, 0x2028, 0x2029, 0x202A, 0x202E, 0x2066, 0x2069]
        data = {"cwd": "/work/a", "model": {"display_name": f"M{''.join(chr(c) for c in stripped)}x"}}
        # Act
        line = render_with(None, data, env=PLAIN)
        # Assert
        assert line == "a │ Mx"

    def test_keeps_characters_just_outside_the_bidi_ranges(self):
        # Arrange
        kept = "".join(chr(c) for c in [0x200D, 0x2027, 0x202F, 0x2065, 0x206A])
        data = {"cwd": "/work/a", "model": {"display_name": f"M{kept}x"}}
        # Act
        line = render_with(None, data, env=PLAIN)
        # Assert
        assert line == f"a │ M{kept}x"

    def test_strips_control_characters_from_the_directory_and_the_effort_level(self):
        # Arrange
        data = {"cwd": f"/work/ap{ESC}p", "effort": {"level": f"hi{ESC}gh"}}
        # Act
        line = render_with(None, data, env=PLAIN)
        # Assert
        assert line == "app │ high"


class TestMain:
    def test_writes_the_rendered_line_and_returns_0(self):
        # Arrange
        out = []
        deps = mod.Deps(lambda: '{"a":1}', out.append, lambda data: f"line {data}")
        # Act
        code = mod.main(deps)
        # Assert
        assert code == 0
        assert out == ["line {'a': 1}"]

    @pytest.mark.parametrize("text", ["", "{not json"])
    def test_renders_an_empty_payload_for_empty_or_invalid_stdin(self, text):
        # Arrange
        out = []
        deps = mod.Deps(lambda: text, out.append, lambda data: f"line {data}")
        # Act
        code = mod.main(deps)
        # Assert
        assert code == 0
        assert out == ["line {}"]

    def test_passes_a_null_payload_to_render_unchanged(self):
        # Arrange
        out = []
        deps = mod.Deps(lambda: "null", out.append, lambda data: f"line {data}")
        # Act
        code = mod.main(deps)
        # Assert
        assert code == 0
        assert out == ["line None"]
