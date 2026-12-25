"""Policy tests for build-format-lint-hooks: what it may put in a need it hands to build-hook."""

import re

import pytest
from support import ROOT

SKILL = (ROOT / "skills" / "build-format-lint-hooks" / "SKILL.md").read_text(encoding="utf-8")
UPDATE_STEP = re.search(r"(?m)^ +c\. A hook that exists for that event .*$", SKILL).group(0)


class TestUpdatingAnExistingHook:
    def test_the_need_names_the_script_by_its_path_in_the_repo(self):
        # Arrange / Act
        named = re.search(r"script path relative to the repo root", UPDATE_STEP)
        # Assert
        assert named, "step 3c does not name the script by a repo-relative path"

    def test_the_need_never_holds_the_handler_entry(self):
        # Arrange / Act
        kept_out = re.search(r"never the handler entry", UPDATE_STEP)
        # Assert
        assert kept_out, "step 3c still copies the handler entry into skill arguments"


def line(pattern):
    found = re.search(pattern, SKILL, re.MULTILINE)
    return found.group(0) if found else ""


class TestOnlyAFormatOrLintHandlerIsReplaced:
    def test_the_update_applies_to_a_handler_that_already_formats_or_lints(self):
        # Arrange / Act
        limited = "already formats or lints but is not covered is updated in place" in UPDATE_STEP
        # Assert
        assert limited, "step 3c can replace a handler that neither formats nor lints"

    def test_any_other_handler_is_left_and_the_hook_added_beside_it(self):
        # Arrange / Act
        kept = "a handler that does neither is left unchanged, and the new hook is added beside it" in UPDATE_STEP
        # Assert
        assert kept


class TestEachHookGoesThroughItsOwnCall:
    def test_two_uncovered_events_take_two_build_hook_calls(self):
        # Arrange
        rule = line(r"^- Each hook is its own `cdk:build-hook` skill call.*$")
        # Act
        missing = [part for part in ("never one call for both", "never a hook written here") if part not in rule]
        # Assert
        assert rule
        assert not missing

    def test_a_called_skill_report_does_not_end_the_run(self):
        # Arrange / Act
        rule = line(r"^- A called skill's `Output` or report is a return value.*$")
        # Assert
        assert "in the same turn" in rule

    def test_yes_is_forwarded_on_every_call(self):
        # Arrange / Act
        rule = line(r"^- Every write to the repo goes through .*$")
        # Assert
        assert "on every such call when they did" in rule

    def test_the_analyzer_is_spawned_for_small_repos_too(self):
        # Arrange / Act
        step = line(r"^2\. \*\*Detect\.\*\* .*$")
        # Assert
        assert "whatever the repo's size" in step

    def test_each_output_field_stays_on_one_line(self):
        # Arrange / Act
        step = line(r"^8\. \*\*Report\.\*\* .*$")
        # Assert
        assert "stays on one line" in step


class TestTheOldHookIsReplacedNotDoubled:
    def test_the_need_says_to_update_the_named_handler(self):
        # Arrange / Act
        asked = re.search(r"say to update that handler", UPDATE_STEP)
        # Assert
        assert asked, "step 3c does not ask build-hook to replace the handler it names"


def test_pre_approves_no_git_status_because_no_step_runs_it():
    # Arrange
    front = SKILL.split("---\n", 2)[1]
    # Act
    approved = "Bash(git status" in front
    # Assert
    assert approved is False


def test_pre_approves_no_git_check_ignore_because_no_step_runs_it():
    # Arrange
    front = SKILL.split("---\n", 2)[1]
    # Act
    approved = "Bash(git check-ignore" in front
    # Assert
    assert approved is False


def test_report_step_keeps_its_output_after_a_nested_skill_reports():
    # Arrange
    skill = SKILL
    # Act
    stated = "A nested skill's report does not replace this one" in skill
    # Assert
    assert stated is True


def test_a_build_hook_report_after_step_4_does_not_end_the_run():
    # Arrange
    skill = SKILL
    # Act
    stated = re.search(
        r"^4\. \*\*PostToolUse hook\.\*\* .*Its report ends step 4 only: go on to step 5\.", skill, re.MULTILINE
    )
    # Assert
    assert stated


@pytest.mark.parametrize("number", [4, 5])
def test_a_hook_need_asks_for_a_test_only_when_tests_were_asked_for(number):
    # Arrange
    need = re.search(rf"(?ms)^{number}\. \*\*.*?(?=^{number + 1}\. \*\*)", SKILL).group(0)
    # Act
    stated = "A test for the script, only when the request or the project's rules ask for hook tests." in need
    # Assert
    assert stated is True


def test_step_6_no_longer_says_build_hook_writes_no_tests():
    # Arrange
    skill = SKILL
    # Act
    step = re.search(r"(?m)^6\. \*\*Tests and docs\.\*\* .*$", skill).group(0)
    # Assert
    assert "`cdk:build-hook` writes the tests its need asks for (steps 4 and 5) and no docs" in step
    assert "writes neither" not in step


def test_the_example_counts_every_verify_case():
    # Arrange
    skill = SKILL
    # Act
    example = line(r"Verified: 8 passed, 0 failed, 0 not run")
    # Assert
    assert example, "the example count differs from the step 7 cases"
    assert "Verified: 6 passed" not in skill


def test_a_hook_in_local_settings_stops_the_run_before_any_write():
    # Arrange
    skill = SKILL
    # Act
    rule = line(
        r" +d\. A handler in `\.claude/settings\.local\.json` that formats or lints on an event this run would build "
        r"→ `Result: stopped`, `Stopped: 3: hook in local settings`"
    )
    # Assert
    assert rule, "a second hook can be built beside a local one"
    assert "write nothing" in skill


def test_a_failing_hook_test_does_not_drop_the_stop_hook():
    # Arrange
    skill = SKILL
    # Act
    rule = line(r"- Every write to the repo .*only its `10: fix cap` and `10: hook test failing` stops continue")
    # Assert
    assert rule, "a failing test on the first hook ends the run before the second"
    assert "after a failing test the run ends `Result: stopped` with that reason, unless a later" in skill


def test_the_example_lists_each_hook_written_without_a_test():
    # Arrange
    skill = SKILL
    # Act
    listed = line(r"Open: .*no test: \.claude/hooks/post_tool_use\.py; no test: \.claude/hooks/stop\.py")
    # Assert
    assert listed, "the example drops the missing tests that build-hook reports"
    assert skill.count("no test: .claude/hooks/") == 2


def test_the_long_evals_reference_has_a_contents_list():
    # Arrange
    text = (ROOT / "skills" / "build-format-lint-hooks" / "references" / "evals.md").read_text(encoding="utf-8")
    # Act
    head = text.split("\n## Running", 1)[0]
    # Assert
    assert "## Contents\n\n- Running · Headless cases · Cases" in head


def test_the_report_step_carries_the_hook_test_stop():
    # Arrange
    skill = SKILL
    # Act
    rule = line(r"8\. \*\*Report\.\*\* .*A `10: hook test failing` stop that no later `cdk:build-hook` call")
    # Assert
    assert rule, "step 8 can report done after a failing hook test"
    assert "ahead of `7: fix cap`" in skill


@pytest.mark.parametrize(
    "bullet",
    [
        r"   - Smoke run: the sample file path names no existing file, so it cannot reformat one",
        r"   - Smoke run: the sample input has permission mode `plan`, so it cannot reformat the working tree",
    ],
    ids=["post-tool-use", "stop"],
)
def test_a_nested_smoke_run_cannot_reformat_the_users_files(bullet):
    # Arrange
    pattern = bullet
    # Act
    stated = line(pattern)
    # Assert
    assert stated, "cdk:build-hook runs the new hook once against the real repo"
