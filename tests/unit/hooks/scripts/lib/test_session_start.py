from datetime import datetime

import pytest
from support import load_script

mod = load_script("hooks/scripts/lib/session_start.py")


def deps(existing=(), now=datetime(2026, 12, 5, 15, 4), env=None):
    return mod.Deps(
        now=lambda: now,
        exists=lambda p: p in existing,
        env=env or {"CLAUDE_PROJECT_DIR": "/proj"},
        cwd=lambda: "/proc",
        realpath=lambda p: p,
    )


class TestDateLine:
    def test_formats_weekday_date_and_12_hour_time(self):
        # Arrange / Act
        result = mod.date_line(datetime(2026, 12, 5, 15, 4))
        # Assert
        assert result == "Today is Saturday, December, 5, 2026 and the current time is 3:04 PM"

    def test_marks_the_morning_as_am(self):
        # Arrange / Act
        result = mod.date_line(datetime(2026, 1, 2, 9, 7))
        # Assert
        assert result.endswith("9:07 AM")

    @pytest.mark.parametrize(("hour", "text"), [(0, "12:00 AM"), (12, "12:00 PM")])
    def test_shows_midnight_and_noon_as_12(self, hour, text):
        # Arrange / Act
        result = mod.date_line(datetime(2026, 3, 4, hour, 0))
        # Assert
        assert result.endswith(text)

    def test_does_not_leak_the_previous_day_at_midnight(self):
        # Arrange / Act
        result = mod.date_line(datetime(2026, 3, 4, 0, 30))
        # Assert
        assert "Wednesday, March, 4, 2026" in result


class TestInstructionsLine:
    @pytest.mark.parametrize("rel", ["CLAUDE.md", ".claude/CLAUDE.md", "AGENTS.md", ".claude/rules"])
    def test_finds_an_instruction_path(self, rel):
        # Arrange
        found = {"/p/" + rel}
        # Act
        result = mod.instructions_line("/p", found.__contains__)
        # Assert
        assert result == "Project instructions found; cdk skills defer to them."

    @pytest.mark.parametrize("existing", [set(), {"/p/README.md", "/p/.claude/settings.json"}])
    def test_is_empty_when_none_exists(self, existing):
        # Arrange / Act
        result = mod.instructions_line("/p", existing.__contains__)
        # Assert
        assert result == ""


class TestSessionStart:
    def test_returns_the_date_line_as_additional_context(self):
        # Arrange / Act
        result = mod.session_start({}, deps())
        # Assert
        assert result["hookSpecificOutput"]["hookEventName"] == "SessionStart"
        assert result["hookSpecificOutput"]["additionalContext"].startswith("Today is Saturday")

    def test_adds_the_notice_when_a_project_instruction_file_exists(self):
        # Arrange
        d = deps(existing={"/proj/CLAUDE.md"})
        # Act
        text = mod.session_start({}, d)["hookSpecificOutput"]["additionalContext"]
        # Assert
        assert text.endswith("\nProject instructions found; cdk skills defer to them.")

    def test_adds_no_notice_when_none_exists(self):
        # Arrange / Act
        text = mod.session_start({}, deps())["hookSpecificOutput"]["additionalContext"]
        # Assert
        assert "\n" not in text

    def test_resolves_an_empty_project_dir_variable_to_the_event_cwd(self):
        # Arrange
        d = deps(existing={"/event/AGENTS.md"}, env={"CLAUDE_PROJECT_DIR": ""})
        # Act
        text = mod.session_start({"cwd": "/event"}, d)["hookSpecificOutput"]["additionalContext"]
        # Assert
        assert "Project instructions found" in text
