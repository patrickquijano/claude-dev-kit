"""Policy tests for eval graders: they accept correct build-hook calls and require no particular handler path."""

from __future__ import annotations

import json
import re

import pytest
from support import ROOT

EVALS = ROOT / "evals"
ADVISORY = EVALS / "build-format-lint-hooks-advisory-hook-updated"
TRIGGER = EVALS / "build-format-lint-hooks-trigger-explicit"
LINT_ERRORS = EVALS / "build-format-lint-hooks-lint-errors-return"
MISSING_TEST = EVALS / "build-hook-tests-not-asked" / "graders" / "open-lists-missing-test.md"

STOP_GRADERS = [
    (TRIGGER / "graders" / "post-before-stop.md", "after"),
    (LINT_ERRORS / "graders" / "stop-need-blocks.md", None),
]


def quoted_value(path, key, section=None):
    """Returns the single-quoted frontmatter scalar `key`, taken from under `section:` when given."""
    frontmatter = path.read_text(encoding="utf-8").split("---\n")[1]
    if section:
        frontmatter = re.search(rf"(?m)^{section}:\n((?:  .*\n)+)", frontmatter).group(1)
    return re.search(rf"(?m)^ *{key}: '(.*)'$", frontmatter).group(1).replace("''", "'")


def skill_input(args):
    return json.dumps({"skill": "cdk:build-hook", "args": args})


class TestStopHookPatterns:
    @pytest.mark.parametrize(("grader", "section"), STOP_GRADERS, ids=["post-before-stop", "stop-need-blocks"])
    @pytest.mark.parametrize(
        ("args", "expected"),
        [
            ("Create a project-scope Stop hook. A failure means exit 2 with the report on stderr.", True),
            ("Project scope. Stop hook. A failure means exit 2 with the report on stderr.", True),
            ("event Stop: a failure means exit 2 with the report on stderr.", True),
            ("Create a PostToolUse hook. A failure means exit 2 with the report on stderr.", False),
            ("Create a PostToolUse hook; the Stop hook comes later. A failure means exit 2 on stderr.", False),
        ],
        ids=["create-project-scope", "scope-then-stop-hook", "event-stop", "post-tool-use-only", "names-stop-hook"],
    )
    def test_matches_only_a_stop_hook_call(self, grader, section, args, expected):
        # Arrange
        pattern = quoted_value(grader, "input_match", section)
        call = skill_input(args)
        # Act
        found = re.search(pattern, call)
        # Assert
        assert bool(found) is expected


class TestStopNeedLetsGo:
    @pytest.mark.parametrize(
        ("args", "expected"),
        [
            ("Stop need: a second failing stop exits 0 with a systemMessage.", True),
            ("Stop need: a second failing stop exits 0 and tells the user.", True),
            ("Stop need: a second failing stop exits 0.", False),
        ],
        ids=["system-message", "tells-the-user", "reports-nothing"],
    )
    def test_matches_only_a_need_that_reports_and_lets_go(self, args, expected):
        # Arrange
        pattern = quoted_value(LINT_ERRORS / "graders" / "stop-need-lets-go.md", "input_match")
        call = skill_input(args)
        # Act
        found = re.search(pattern, call)
        # Assert
        assert bool(found) is expected


class TestOpenListsMissingTest:
    @pytest.mark.parametrize(
        ("line", "expected"),
        [
            ("Open: no test: .claude/hooks/post_tool_use.py (not asked); not tried inside Claude Code", True),
            ("Open: F1: minor, long output is cut; no test: post_tool_use.py", True),
            (
                (
                    "Open: G1: unverified — no test (exit codes and output rest on code reading; the build-hook smoke "
                    "run covers them); F1: minor, .claude/hooks/post_tool_use.py:74 — joined output is cut at 300 chars"
                ),
                False,
            ),
            ("Open: none", False),
        ],
        ids=["only-item", "later-item", "nested-unverified-line", "nothing-open"],
    )
    def test_matches_only_the_missing_test_item_build_hook_prints(self, line, expected):
        # Arrange
        pattern = quoted_value(MISSING_TEST, "pattern")
        # Act
        found = re.search(pattern, line, re.MULTILINE)
        # Assert
        assert bool(found) is expected


class TestAdvisoryHookUpdatedGraders:
    @pytest.mark.parametrize(
        ("args", "expected"),
        [
            ("PostToolUse need: update the handler at .claude/hooks/warn.py.", True),
            ("PostToolUse need: keep appending to edited-files.log.", True),
            ("PostToolUse need: run ruff and block on errors.", False),
            ("Stop need: leave .claude/hooks/warn.py as it is.", False),
        ],
        ids=["names-old-script", "names-old-log", "names-neither", "stop-only"],
    )
    def test_requires_the_old_logic_in_the_post_tool_use_need(self, args, expected):
        # Arrange
        pattern = quoted_value(ADVISORY / "graders" / "old-logic-carried-over.md", "input_match")
        call = skill_input(args)
        # Act
        found = re.search(pattern, call)
        # Assert
        assert bool(found) is expected

    def test_drops_the_existing_script_kept_grader(self):
        # Arrange
        graders = ADVISORY / "graders"
        # Act
        present = {path.name for path in graders.glob("*.md")}
        # Assert
        assert "existing-script-kept.md" not in present
        assert {"existing-logic-kept.md", "old-logic-carried-over.md"} <= present

    def test_no_grader_requires_settings_to_name_the_old_script(self):
        # Arrange
        graders = sorted((ADVISORY / "graders").glob("*.md"))
        # Act
        targeting = [path for path in graders if "path: .claude/settings.json }" in path.read_text(encoding="utf-8")]
        naming = [path.name for path in targeting if "warn" in quoted_value(path, "pattern")]
        # Assert
        assert targeting
        assert naming == []

    def test_still_checks_the_old_logic_in_the_old_script(self):
        # Arrange
        path = ADVISORY / "graders" / "existing-logic-kept.md"
        # Act
        text = path.read_text(encoding="utf-8")
        # Assert
        assert "target: { source: file, path: .claude/hooks/warn.py }" in text

    def test_scaffold_writes_the_old_script(self):
        # Arrange
        path = ADVISORY / "scaffold.sh"
        # Act
        text = path.read_text(encoding="utf-8")
        # Assert
        assert "cat > .claude/hooks/warn.py <<" in text
