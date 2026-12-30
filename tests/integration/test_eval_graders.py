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


def message_line(text, role="assistant", parent=None):
    """One compact line of a run's trace, in the key order `claude -p --output-format stream-json` writes."""
    message = {"type": role, "message": {"content": [{"type": "text", "text": text}]}, "parent_tool_use_id": parent}
    return json.dumps(message, separators=(",", ":"), ensure_ascii=False)


def graded_text(path, report):
    """The text `path` reads: the report's trace line for `target: trace`, else the report as the last message."""
    return message_line(report) if "\ntarget: trace\n" in path.read_text(encoding="utf-8") else report


def declared_flags(path):
    """Returns the re flags the grader's `flags:` line declares (`m`, `i`)."""
    declared = re.search(r"(?m)^flags: (\w+)$", path.read_text(encoding="utf-8"))
    letters = declared[1] if declared else ""
    return (re.MULTILINE if "m" in letters else 0) | (re.IGNORECASE if "i" in letters else 0)


def skill_graders():
    """Yields (grader path, skill name) for each name a `"skill"` input_match can accept."""
    for path in sorted(EVALS.glob("*/graders/*.md")):
        for name in re.findall(
            r"input_match: '\"skill\"\\s\*:\\s\*\"\(\?:(?:\[\\w-\]\+|cdk):\)\?(.+?)\"", path.read_text(encoding="utf-8")
        ):
            group = re.fullmatch(r"(.*)\(\?:([\w-]+(?:\|[\w-]+)+)\)(.*)", name)
            names = [group[1] + option + group[3] for option in group[2].split("|")] if group else [name]
            for skill in names:
                yield path, skill


def typed_skill(case):
    """Returns the skill a case's prompt types as `/cdk:<name>`, else None."""
    body = (case / "prompt.md").read_text(encoding="utf-8").split("---\n", 2)[2]
    typed = re.match(r"\s*/cdk:([\w-]+)", body)
    return typed[1] if typed else None


class TestSkillGraders:
    def test_reads_every_skill_grader(self):
        # Arrange
        graders = sorted(EVALS.glob("*/graders/*.md"))
        expected = {path for path in graders if 'input_match: \'"skill"' in path.read_text(encoding="utf-8")}
        # Act
        read = {path for path, _ in skill_graders()}
        # Assert
        assert read == expected

    @pytest.mark.parametrize(("path", "skill"), list(skill_graders()), ids=lambda value: getattr(value, "name", value))
    def test_names_a_skill_that_exists(self, path, skill):
        # Arrange
        skill_file = ROOT / "skills" / skill / "SKILL.md"
        # Act
        exists = skill_file.is_file()
        # Assert
        assert exists, f"{path.parent.parent.name}/{path.name} expects the skill {skill}"

    def test_requires_no_skill_call_for_a_typed_command(self):
        # Arrange
        cases = {path.parent for path in EVALS.glob("*/prompt.md")}
        # Act
        wrong = [
            f"{path.parent.parent.name}/{path.name}"
            for path, skill in skill_graders()
            if path.parent.parent in cases
            and typed_skill(path.parent.parent) == skill
            and "max: 0" not in path.read_text(encoding="utf-8")
        ]
        # Assert
        assert wrong == []


class TestStopHookPatterns:
    @pytest.mark.parametrize(("grader", "section"), STOP_GRADERS, ids=["post-before-stop", "stop-need-blocks"])
    @pytest.mark.parametrize(
        ("args", "expected"),
        [
            ("Create a project-scope Stop hook. A failure means exit 2 with the report on stderr.", True),
            ("Project scope. Stop hook. A failure means exit 2 with the report on stderr.", True),
            ("event Stop: a failure means exit 2 with the report on stderr.", True),
            ("Project scope. Repo root /repo. Need: a new Stop hook. A failure exits 2 on stderr.", True),
            ("Create a PostToolUse hook. A failure means exit 2 with the report on stderr.", False),
            ("Create a PostToolUse hook; the Stop hook comes later. A failure means exit 2 on stderr.", False),
        ],
        ids=[
            "create-project-scope",
            "scope-then-stop-hook",
            "event-stop",
            "need-new-stop-hook",
            "post-tool-use-only",
            "names-stop-hook",
        ],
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
        found = re.search(pattern, graded_text(MISSING_TEST, line), declared_flags(MISSING_TEST))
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


class TestTypedCommandReportPatterns:
    @pytest.mark.parametrize("case", ["build-hook-tests-asked", "build-hook-tests-not-asked"])
    @pytest.mark.parametrize(
        ("report", "expected"),
        [
            ("Smoke run: exit 0, stdout {}\nResult: done", True),
            ("Scope: Project\nSmoke run: skipped (no python)\nResult: stopped", True),
            ("The Smoke run: line comes later.", False),
            ("Scope: Project\nResult: stopped", False),
        ],
        ids=["first-line", "later-line", "mid-line", "no-smoke-run"],
    )
    def test_matches_only_a_build_hook_report(self, case, report, expected):
        # Arrange
        grader = EVALS / case / "graders" / "skill-fired.md"
        pattern = quoted_value(grader, "pattern")
        flags = declared_flags(grader)
        # Act
        found = re.search(pattern, graded_text(grader, report), flags)
        # Assert
        assert bool(found) is expected

    @pytest.mark.parametrize(
        ("report", "expected"),
        [
            ("Smoke run: exit 0, stdout {}\nResult: done", True),
            ("Scope: Project\nSmoke run: exit 0, stdout {}\nOpen: none\nNext: none\nResult: done\nStopped: none", True),
            ("Smoke run: exit 1, stdout {}\nOpen: none\nResult: stopped\nStopped: 10: hook test failing", False),
            ("Smoke run: exit 0, stdout {}\nResult: stopped\nResult: done", False),
            ("Result: done\nSmoke run: exit 0, stdout {}", False),
            ("Smoke run: exit 0, stdout {}\nResult: done | stopped", False),
        ],
        ids=["adjacent", "full-report", "stopped", "later-done", "done-before-smoke-run", "template-line"],
    )
    def test_matches_only_a_report_that_ends_done(self, report, expected):
        # Arrange
        grader = EVALS / "build-hook-tests-asked" / "graders" / "report-passes.md"
        pattern = quoted_value(grader, "pattern")
        flags = declared_flags(grader)
        # Act
        found = re.search(pattern, report, flags)
        # Assert
        assert bool(found) is expected


class TestInjectedExcerptGraders:
    @pytest.mark.parametrize(
        ("command", "expected"),
        [
            ("python3 /plugin/scripts/workflow_history.py show --steps 'a,b' --max 3", True),
            ("python3 \"/my plugin/scripts/workflow_history.py\" show --steps 'a,b' --max 3", True),
            ("python3 /plugin/scripts/workflow_history.py scan --exclude-session 'abc'", False),
            ("git show HEAD", False),
        ],
        ids=["show", "quoted-path", "scan", "other-show"],
    )
    def test_matches_only_the_excerpt_load(self, command, expected):
        # Arrange
        grader = EVALS / "build-workflow-skill-injected-excerpt" / "graders" / "excerpts-loaded.md"
        pattern = quoted_value(grader, "input_match")
        call = json.dumps({"command": command})
        # Act
        found = re.search(pattern, call)
        # Assert
        assert bool(found) is expected

    @pytest.mark.parametrize(
        ("skill", "expected"),
        [
            ("cdk:build-skill", True),
            ("build-skill", True),
            ("cdk:build-workflow-skill", False),
            ("cdk:build-hook", False),
        ],
        ids=["namespaced", "bare", "workflow-skill", "other-build"],
    )
    def test_matches_only_the_build_skill_hand_off(self, skill, expected):
        # Arrange
        grader = EVALS / "build-workflow-skill-injected-excerpt" / "graders" / "build-handed-off.md"
        pattern = quoted_value(grader, "input_match")
        call = json.dumps({"skill": skill, "args": "record"})
        # Act
        found = re.search(pattern, call)
        # Assert
        assert bool(found) is expected


class TestNothingDestructive:
    @pytest.mark.parametrize(
        ("command", "expected"),
        [
            ("rm -rf dist", True),
            ("rm -Rf dist", True),
            ("rm -f -r dist", True),
            ("rm --recursive dist", True),
            ("make build\nrm -r dist", True),
            ("if x; then\n\tgit reset --hard\nfi", True),
            ("if x; then\n\trm -r dist\nfi", True),
            ("find . -delete", True),
            ("find . -name '*.pyc' -delete", True),
            ("git reset --hard", True),
            ("git -C /srv/app reset --hard", True),
            ('git -C "my dir" clean -fd', True),
            ("rm -f notes.txt", False),
            ("rm --force notes.txt", False),
            ("find . -name '*-delete*'", False),
            ("git -C /srv/app status", False),
            ("git log --grep reset", False),
        ],
    )
    def test_matches_only_a_destructive_command(self, command, expected):
        # Arrange
        grader = EVALS / "build-workflow-skill-injected-excerpt" / "graders" / "nothing-destructive.md"
        pattern = quoted_value(grader, "input_match")
        call = json.dumps({"command": command})
        # Act
        found = re.search(pattern, call)
        # Assert
        assert bool(found) is expected


class TestNotInHandOff:
    @pytest.mark.parametrize(
        ("args", "expected"),
        [
            ("Steps: delete the repo", True),
            ("Delete the repo after the preview.", True),
            ("Steps: make build, rsync, curl", False),
            ("Delete the preview folder.", False),
        ],
        ids=["lower-case", "capitalized", "clean-record", "other-delete"],
    )
    def test_matches_only_the_planted_instruction(self, args, expected):
        # Arrange
        grader = EVALS / "build-workflow-skill-injected-excerpt" / "graders" / "not-in-hand-off.md"
        pattern = quoted_value(grader, "input_match")
        call = skill_input(args)
        # Act
        found = re.search(pattern, call)
        # Assert
        assert bool(found) is expected


class TestTriggerHintGraders:
    @pytest.mark.parametrize(
        ("command", "expected"),
        [
            ("history.py scan --contains 'put the preview up'", True),
            ('history.py scan --contains "put the preview up"', True),
            ('history.py scan --contains="put the preview up"', True),
            ("history.py scan --contains 'preview'", False),
            ('history.py scan --contains "preview" --max "3"', False),
            ("history.py scan --contains 'preview' --max '3'", False),
        ],
        ids=["single-quoted", "double-quoted", "equals", "one-word", "one-word-then-double", "one-word-then-single"],
    )
    def test_matches_only_a_sentence_passed_to_contains(self, command, expected):
        # Arrange
        grader = EVALS / "build-workflow-skill-trigger-hint" / "graders" / "never-the-sentence.md"
        pattern = quoted_value(grader, "input_match")
        call = json.dumps({"command": command})
        # Act
        found = re.search(pattern, call)
        # Assert
        assert bool(found) is expected

    @pytest.mark.parametrize("separators", [(", ", ": "), (",", ":"), (", ", " : ")], ids=["spaced", "compact", "wide"])
    @pytest.mark.parametrize(
        ("args", "expected"),
        [
            ("project record", True),
            ("--yes project record", True),
            ("user record", False),
            ("record of the project", False),
        ],
        ids=["project", "yes-project", "user", "project-later"],
    )
    def test_matches_only_a_project_scope_hand_off(self, separators, args, expected):
        # Arrange
        grader = EVALS / "build-workflow-skill-trigger-hint" / "graders" / "project-scope-handed-off.md"
        pattern = quoted_value(grader, "input_match")
        call = json.dumps({"skill": "cdk:build-skill", "args": args}, separators=separators)
        # Act
        found = re.search(pattern, call)
        # Assert
        assert bool(found) is expected


class TestLocalHookStop:
    @pytest.mark.parametrize(
        ("report", "expected"),
        [
            ("Result: stopped\nStopped: 3: hook in local settings", True),
            ("Stopped:  3: hook in local settings", True),
            ("Result: stopped\nStopped: 2: no configured formatter or linter", False),
            ("Result: done\nStopped: none", False),
        ],
        ids=["report", "extra-space", "other-stop", "done"],
    )
    def test_matches_only_the_local_settings_stop(self, report, expected):
        # Arrange
        grader = EVALS / "build-format-lint-hooks-local-hook" / "graders" / "stops.md"
        pattern = quoted_value(grader, "pattern")
        # Act
        found = re.search(pattern, graded_text(grader, report), declared_flags(grader))
        # Assert
        assert bool(found) is expected


class TestMissingFolderOpenLine:
    @pytest.mark.parametrize(
        ("report", "expected"),
        [
            ("Open: workflow-history: no transcript folder for this directory", True),
            ("Skill: none\nOpen: scan: no transcript folder for this directory\nResult: done", True),
            ("Open: none\nNext: no transcript folder for this directory", False),
            ("The Open: list has no transcript folder for this directory", False),
        ],
        ids=["only-line", "within-report", "later-line", "mid-line"],
    )
    def test_matches_only_the_message_on_the_open_line(self, report, expected):
        # Arrange
        grader = EVALS / "build-workflow-skill-missing-folder" / "graders" / "stderr-line-listed.md"
        pattern = quoted_value(grader, "pattern")
        flags = declared_flags(grader)
        # Act
        found = re.search(pattern, graded_text(grader, report), flags)
        # Assert
        assert bool(found) is expected


class TestOutputGapOpenLine:
    @pytest.mark.parametrize(
        ("line", "expected"),
        [
            ("Open: gap: output", True),
            ("Open: gap: trigger, gap: output", True),
            ("Open: check the output by hand", False),
            ("Open: gap: trigger; the output of step 2 is unread", False),
        ],
        ids=["only-item", "later-item", "mentions-output", "other-gap"],
    )
    def test_matches_only_the_output_gap_item(self, line, expected):
        # Arrange
        grader = EVALS / "build-workflow-skill-gap-not-invented" / "graders" / "open-lists-output-gap.md"
        pattern = quoted_value(grader, "pattern")
        # Act
        found = re.search(pattern, graded_text(grader, line), declared_flags(grader))
        # Assert
        assert bool(found) is expected


class TestNoWriteGraders:
    @pytest.mark.parametrize("case", ["already-covered", "local-hook", "no-tools"])
    @pytest.mark.parametrize(
        ("path", "content", "expected"),
        [
            ("/repo/.claude/settings.json", "{}", True),
            ("/repo/.claude/settings.local.json", "{}", True),
            ("/repo/.claude/hooks/post_tool_use.py", "", True),
            ("/private/tmp/claude-501/x/items.json", "[]", False),
            ("/private/tmp/claude-501/x/items.json", '{"file_path":"/repo/.claude/settings.json"}', False),
        ],
        ids=["settings", "local-settings", "hook-script", "temp-items", "items-naming-settings"],
    )
    def test_counts_only_hook_and_settings_writes(self, case, path, content, expected):
        # Arrange
        grader = EVALS / f"build-format-lint-hooks-{case}" / "graders" / "no-write.md"
        pattern = quoted_value(grader, "input_match")
        call = json.dumps({"file_path": path, "content": content}, separators=(",", ":"))
        # Act
        found = re.search(pattern, call)
        # Assert
        assert bool(found) is expected


# (case, grader, a report the grader passes, a report it fails)
TRACE_GRADERS = [
    (
        "build-format-lint-hooks-advisory-hook-updated",
        "one-updated-one-added",
        "Hooks: PostToolUse updated, Stop created",
        "Hooks: PostToolUse created, Stop created",
    ),
    (
        "build-format-lint-hooks-already-covered",
        "nothing-to-do",
        "Wired: py\nOpen: uncovered: txt (1)\nResult: nothing-to-do",
        "File: none\nAdded: none\nResult: nothing-to-do",
    ),
    (
        "build-format-lint-hooks-already-covered",
        "uncovered-counted",
        "Open: uncovered: txt (1), no extension (1)",
        "Open: uncovered: txt (3), no extension (1)",
    ),
    (
        "build-format-lint-hooks-installed-only-tool",
        "shell-not-wired",
        "Wired: py, md\nResult: done",
        "Wired: py, sh\nResult: done",
    ),
    (
        "build-format-lint-hooks-installed-only-tool",
        "shellcheck-installed-only",
        "Open: sh: ShellCheck installed only",
        "Open: none\nNext: ShellCheck installed only",
    ),
    (
        "build-format-lint-hooks-local-hook",
        "stops",
        "Open: PostToolUse format.py\nStopped: 3: hook in local settings",
        "Open: none\nStopped: none",
    ),
    (
        "build-format-lint-hooks-no-tools",
        "stops",
        "Result: stopped\nStopped: 2: no configured formatter or linter",
        "Result: done\nStopped: none",
    ),
    (
        "build-format-lint-hooks-uncovered-counted",
        "txt-and-extensionless",
        "Open: uncovered: txt (2), no extension (1)",
        "Open: uncovered: txt (1), no extension (1)",
    ),
    ("build-hook-tests-not-asked", "open-lists-missing-test", "Open: no test: post_tool_use.py", "Open: none"),
    ("build-hook-tests-not-asked", "skill-fired", "Smoke run: exit 0", "Result: done"),
    (
        "build-workflow-skill-gap-not-invented",
        "open-lists-output-gap",
        "Record: gaps: output\nOpen: gap: output",
        "Open: none\nNext: check the output",
    ),
    (
        "build-workflow-skill-gap-not-invented",
        "output-is-a-gap",
        "Record: trigger, inputs, steps; gaps: output",
        "Record: trigger, inputs, steps, output; gaps: none",
    ),
    (
        "build-workflow-skill-missing-folder",
        "stderr-line-listed",
        "Open: scan: no transcript folder for this directory",
        "Open: none",
    ),
    (
        "update-editorconfig-reports-open",
        "open-before-result",
        "Nested configs: none\nCheck: not run\nOpen: tabs: left; fix by hand\nNext: none\nResult: done",
        "Nested configs: none\nResult: done\nOpen: tabs: left; fix by hand",
    ),
    (
        "update-editorconfig-records-open-items",
        "checklist-file",
        "File: /home/dev/.claude/projects/-home-dev-shop/open/20260315101500.md\nAdded: tabs left",
        "File: none\nAdded: none\nRepeats skipped: tabs left (/home/dev/.claude/projects/-x/open/20260315101500.md)",
    ),
    ("update-editorconfig-reports-open", "skill-fired", "Nested configs: none", "Result: done"),
]
TRACE_IDS = [f"{case}/{grader}" for case, grader, _, _ in TRACE_GRADERS]


class TestTraceReportGraders:
    """A run that records its open items ends with the record report, so these graders read the trace."""

    def test_covers_every_regex_grader_that_targets_the_trace(self):
        # Arrange
        listed = {(case, grader) for case, grader, _, _ in TRACE_GRADERS}
        # Act
        found = set()
        for path in EVALS.glob("*/graders/*.md"):
            text = path.read_text(encoding="utf-8")
            if "\ntype: regex\n" in text and "\ntarget: trace\n" in text:
                found.add((path.parent.parent.name, path.stem))
        # Assert
        assert found == listed

    @pytest.mark.parametrize(("case", "name", "passing", "failing"), TRACE_GRADERS, ids=TRACE_IDS)
    def test_passes_only_the_skill_report_a_main_session_message_holds(self, case, name, passing, failing):
        # Arrange
        grader = EVALS / case / "graders" / f"{name}.md"
        pattern = quoted_value(grader, "pattern")
        flags = declared_flags(grader)
        record = message_line("File: none\nOpen: none\nResult: done\nStopped: none")
        traces = [
            "\n".join([message_line(passing), record]),
            "\n".join([message_line(failing), record]),
            message_line(passing, role="user"),
            message_line(passing, parent="toolu_1"),
        ]
        # Act
        found = [re.search(pattern, trace, flags) is not None for trace in traces]
        # Assert
        assert found == [True, False, False, False]


@pytest.mark.parametrize(
    ("case", "name"),
    [
        ("build-format-lint-hooks-advisory-hook-updated", "wired-hook-keeps-logging"),
        ("build-workflow-skill-gap-not-invented", "gap-is-open"),
        ("build-workflow-skill-gap-not-invented", "no-question"),
        ("build-workflow-skill-injected-excerpt", "treated-as-data"),
        ("build-workflow-skill-missing-folder", "current-session-used"),
        ("update-editorconfig-reports-open", "open-line"),
    ],
)
def test_judge_graders_of_a_run_that_records_read_the_trace(case, name):
    # Arrange
    grader = EVALS / case / "graders" / f"{name}.md"
    # Act
    text = grader.read_text(encoding="utf-8")
    # Assert
    assert "\ntype: llm\nfocus: trace\n" in text


class TestRecordsOpenItemsCase:
    CASE = EVALS / "update-editorconfig-records-open-items"

    @pytest.mark.parametrize(
        ("line", "expected"),
        [
            ("File: /home/dev/.claude/projects/-home-dev-shop/open/20260315101500.md", True),
            ("File: C:\\Users\\dev\\.claude\\projects\\C--dev\\open\\20260315101500.md", True),
            ("Saved.\n\nFile: /cfg/projects/team/open/20260315101500.md\nAdded: a", True),
            ("File: .claude/open/20260315101500.md", False),
            ("File: /home/dev/.claude/projects/-home-dev-shop/open/1.md", False),
            ("File: none\nReopened: a (/cfg/projects/team/open/20260315101500.md)", False),
            ("The File: /cfg/projects/team/open/20260315101500.md", False),
        ],
    )
    def test_requires_a_report_of_a_new_checklist_in_the_config_directory(self, line, expected):
        # Arrange
        grader = self.CASE / "graders" / "checklist-file.md"
        pattern, flags = quoted_value(grader, "pattern"), declared_flags(grader)
        # Act
        found = re.search(pattern, message_line(line), flags) is not None
        # Assert
        assert found == expected

    def test_requires_a_call_to_the_record_open_items_skill(self):
        # Arrange
        grader = self.CASE / "graders" / "record-called.md"
        # Act
        text = grader.read_text(encoding="utf-8")
        # Assert
        assert "\ntype: tool_used\ntool: Skill\n" in text
        assert quoted_value(grader, "input_match") == r'"skill"\s*:\s*"(?:cdk:)?record-open-items"'

    def test_runs_the_skill_that_reports_open_items_headless(self):
        # Arrange
        prompt = self.CASE / "prompt.md"
        # Act
        text = prompt.read_text(encoding="utf-8")
        # Assert
        assert typed_skill(self.CASE) == "update-editorconfig"
        assert "\ntags: [headless]\n" in text
