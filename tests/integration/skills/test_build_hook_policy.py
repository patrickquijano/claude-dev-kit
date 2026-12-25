"""Policy tests for build-hook: hand-off paths that survive skill-argument rendering, and the named-event skip."""

import re

import pytest
from support import ROOT

SKILL_DIR = ROOT / "skills" / "build-hook"
SKILL = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
BRIEFS = (SKILL_DIR / "references" / "briefs.md").read_text(encoding="utf-8")
SCOPES = (SKILL_DIR / "references" / "scopes.md").read_text(encoding="utf-8")
# Claude Code replaces these in skill bodies and arguments, so neither file may hold one that must stay literal.
BRACED = re.compile(r"\$\{CLAUDE_(?:PROJECT_DIR|PLUGIN_ROOT|PLUGIN_DATA)\}")


def section(text, heading):
    return text.split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]


def step(number):
    return re.search(rf"(?m)^{number}\. \*\*.*(?:\n {{4}}.*)*$", SKILL).group(0)


class TestTheBriefPassesThePathByReference:
    def test_the_spec_brief_has_implement_spec_copy_it_from_the_scopes_file(self):
        # Arrange
        brief = section(BRIEFS, "Spec brief")
        # Act
        rule = re.search(r"(?m)^Placeholders: .*$", brief)
        # Assert
        assert rule, "Spec brief has no Placeholders rule"
        assert "`scopes.md`" in rule.group(0)
        assert "character for character" in rule.group(0)

    def test_the_fix_round_variant_follows_the_same_rule(self):
        # Arrange
        variant = section(BRIEFS, "Fix-round variant")
        # Act
        follows = re.search(r"Placeholders rule", variant)
        # Assert
        assert follows, "Fix-round variant does not apply the Placeholders rule"

    def test_step_10_treats_a_resolved_path_as_a_config_miss(self):
        # Arrange
        smoke = step(10)
        # Act
        check = re.search(r"In Plugin and Project scope, .*?/references/scopes\.md`[^.]*never an absolute path", smoke)
        # Assert
        assert check, "step 10 does not check the handler path is still the scopes.md line"

    def test_step_10_checks_only_the_paths_of_the_handler_this_run_wrote(self):
        # Arrange
        smoke = step(10)
        # Act
        scoped = "every path in the new or replaced handler that lies inside the plugin or repo root" in smoke
        # Assert
        assert scoped, "step 10 reports an older handler's path as a config miss"
        assert "every handler path" not in smoke

    @pytest.mark.parametrize("text", [SKILL, BRIEFS], ids=["SKILL.md", "briefs.md"])
    def test_no_variable_that_must_stay_literal_is_written_braced(self, text):
        # Arrange / Act
        found = BRACED.findall(text)
        # Assert
        assert found == []


class TestTheEventQuestion:
    def test_is_skipped_when_the_need_names_the_event(self):
        # Arrange
        question = step(4)
        # Act
        skip = re.search(r"need names one event[^.]*→[^.]*ask nothing", question)
        # Assert
        assert skip, "step 4 still asks when the need names the event"

    def test_has_an_output_form_for_a_named_event(self):
        # Arrange
        output = section(SKILL, "Output")
        # Act
        form = re.search(r"(?m)^Event: <event> \(<total> vs <runner-up total> \| given\)$", output)
        # Assert
        assert form, "Output has no form for an event that was not scored"

    def test_leaves_the_practice_questions_in_place(self):
        # Arrange
        practices = step(7)
        # Act
        kept = "Two separate questions" in practices and "ask nothing" not in practices
        # Assert
        assert kept


class TestTheRunGoesOnAfterTheWrite:
    def test_implement_spec_report_is_not_the_end_of_the_run(self):
        # Arrange
        rules = section(SKILL, "Rules")
        # Act
        rule = re.search(r"(?m)^- `cdk:implement-spec`'s `Output` is a return value.*$", rules)
        # Assert
        assert rule
        assert "go on with step 10" in rule.group(0)


class TestReplacingANamedHandler:
    def test_only_a_handler_the_need_names_is_replaced(self):
        # Arrange / Act
        rule = step(8)
        # Assert
        assert "says to update a handler and names it" in rule
        assert "replaces that one handler where it is" in rule

    def test_an_unclear_target_is_never_guessed(self):
        # Arrange / Act
        rule = step(8)
        # Assert
        assert "none or more than one match" in rule
        assert "`Stopped: 8: handler to update not found`" in rule

    @pytest.mark.parametrize(
        ("text", "phrase"),
        [
            (step(8), "keep every other step or check they run in the new handler, shown in the step 9 printout"),
            (step(8), "`Stopped: 8: cannot keep the replaced handler's checks`"),
            (section(BRIEFS, "Spec brief"), "every other step or check that handler and its script run is kept"),
        ],
        ids=["carried", "stop", "brief"],
    )
    def test_the_replaced_handlers_other_checks_are_carried_over(self, text, phrase):
        # Arrange / Act
        stated = phrase in text
        # Assert
        assert stated

    def test_no_other_text_still_forbids_the_replacement(self):
        # Arrange
        texts = (
            section(SKILL, "Rules"),
            step(10),
            section(BRIEFS, "Spec brief"),
            section(SCOPES, "Re-check before writing"),
        )
        # Act
        silent = [text[:60] for text in texts if "step 8 replaces" not in text and "printed diff replaces" not in text]
        # Assert
        assert not silent


PRACTICES = (SKILL_DIR / "references" / "practices.md").read_text(encoding="utf-8")


def candidate_rows():
    return re.findall(r"(?m)^\| (?:S|Q)\d+ +\| (.+?) +\| (.+?) +\|$", PRACTICES)


class TestPracticeCandidates:
    def test_every_candidate_row_is_read(self):
        # Arrange
        numbered = re.findall(r"(?m)^\| (?:S|Q)\d+\b", PRACTICES)
        # Act
        rows = candidate_rows()
        # Assert
        assert rows
        assert len(rows) == len(numbered)

    def test_no_row_keeps_the_unsupported_pure_helper_practice(self):
        # Arrange
        text = PRACTICES
        # Act
        kept = re.search(r"\bQ6\b|Pure helpers", text)
        # Assert
        assert kept is None, "no listed source supports the practice"

    @pytest.mark.parametrize("practice", [row[0] for row in candidate_rows()])
    def test_no_practice_asks_for_tests_the_brief_rules_out(self, practice):
        # Arrange
        demand = re.compile(r"(?i)\bwith\b.*\btests?\b")
        # Act
        asked = demand.search(practice)
        # Assert
        assert asked is None, practice

    @pytest.mark.parametrize("cited", [row[1] for row in candidate_rows()])
    def test_every_cited_source_is_listed(self, cited):
        # Arrange
        listed = re.findall(r"(?m)^- (.+?): <https://", section(PRACTICES, "Sources"))
        names = [re.sub(r" (?:docs|\(.*\))$", "", part.strip()) for part in cited.split(";")]
        # Act
        unlisted = [name for name in names if not any(source.startswith(name) for source in listed)]
        # Assert
        assert unlisted == []


def test_brief_keeps_the_path_variable_out_of_goals_too():
    # Arrange
    briefs = (ROOT / "skills" / "build-hook" / "references" / "briefs.md").read_text(encoding="utf-8")
    # Act
    stated = "in a goal or its acceptance criterion, a config diff" in briefs
    # Assert
    assert stated is True


class TestHookTestsAreWrittenOnlyWhenAsked:
    def test_the_rule_names_both_ways_of_asking_and_the_default(self):
        # Arrange
        rules = section(SKILL, "Rules")
        # Act
        rule = re.search(r"(?m)^- Hook tests: .*$", rules)
        # Assert
        assert rule, "Rules has no hook test bullet"
        assert "the need asks for a test, or the project's rules require one" in rule.group(0)
        assert "Not asked → no test file" in rule.group(0)
        assert "no script → no test, listed under `Open:`" in rule.group(0)

    def test_the_write_step_adds_the_test_file_to_its_goals(self):
        # Arrange / Act
        write = step(9)
        # Assert
        assert "the config merge, and the test file when asked as its goals" in write

    @pytest.mark.parametrize(
        ("scope", "path"),
        [
            ("Plugin", "`<plugin>/tests/hooks/test_<e>.py`"),
            ("Project", "`<repo>/tests/hooks/test_<e>.py`"),
            ("User", "`~/.claude/hooks/test_<e>.py`"),
        ],
    )
    def test_each_scope_row_names_its_test_path(self, scope, path):
        # Arrange
        row = re.search(rf"(?m)^\| {scope} +\|.*$", SCOPES)
        # Act
        stated = row is not None and path in row.group(0)
        # Assert
        assert stated is True

    def test_the_re_check_allows_the_projects_own_test_path(self):
        # Arrange
        recheck = section(SCOPES, "Re-check before writing")
        # Act
        allowed = "a test path may instead follow the project's test rules" in recheck
        # Assert
        assert allowed is True

    @pytest.mark.parametrize(
        "rule",
        [
            "<absolute test path (only when tests were asked)>",
            "a stdlib `unittest` module, unless the project's rules name another framework",
            "puts the module in `sys.modules` before `exec_module`",
            "with stubbed `Deps`, so no real command runs",
            "`python3 -m unittest discover -s <test dir>`",
            "Tests not asked: `Tests: none (config files; the step 10 smoke run checks the script)`",
            "Tests asked: `Tests: the test file goal only`",
        ],
    )
    def test_the_spec_brief_states(self, rule):
        # Arrange
        brief = section(BRIEFS, "Spec brief")
        # Act
        stated = rule in brief
        # Assert
        assert stated is True

    @pytest.mark.parametrize("case", ["tests-asked", "tests-not-asked"])
    def test_evals_md_has_the_case(self, case):
        # Arrange
        evals = (SKILL_DIR / "references" / "evals.md").read_text(encoding="utf-8")
        # Act
        row = re.search(rf"(?m)^\| {case} +\|", evals)
        # Assert
        assert row, f"no {case} row"


class TestAMissingHookTestIsReported:
    def test_the_rule_lists_a_script_written_without_a_test(self):
        # Arrange
        rules = section(SKILL, "Rules")
        # Act
        rule = re.search(r"(?m)^- Hook tests: .*$", rules).group(0)
        # Assert
        assert "a script written without one is listed under `Open:`" in rule

    def test_the_filled_example_shows_it(self):
        # Arrange
        output = section(SKILL, "Output")
        # Act
        line = re.search(r"(?m)^Open: no test: \.claude/hooks/post_tool_use\.py \(not asked\)$", output)
        # Assert
        assert line, "the example still shows a script with no test and nothing open"


class TestStep10ChecksTheConfigWithoutAScript:
    def test_the_config_check_is_its_own_bullet(self):
        # Arrange
        smoke = step(10)
        # Act
        bullet = re.search(r"(?m)^ {4}- \*\*Config check\*\*, with or without a script: ", smoke)
        # Assert
        assert bullet, "a run with no script can stop at `skipped` before the config check"

    def test_the_eval_row_asks_for_the_python_form(self):
        # Arrange
        evals = (SKILL_DIR / "references" / "evals.md").read_text(encoding="utf-8")
        # Act
        row = re.search(r"(?m)^\| ordered-steps \|.*$", evals).group(0)
        # Assert
        assert "never `shell=True`" in row


class TestARequestedHookTestMustPass:
    def test_step_10_runs_it(self):
        # Arrange
        smoke = step(10)
        # Act
        bullet = re.search(
            r"(?m)^ {4}- \*\*Test check\*\*, only when a test was asked for and a script was written: ", smoke
        )
        # Assert
        assert bullet, "step 10 never runs the requested test"

    def test_a_missing_empty_or_failing_test_is_a_finding(self):
        # Arrange
        smoke = step(10)
        # Act
        stated = "A missing test file, a run that finds no test, or a failing one is a finding." in smoke
        # Assert
        assert stated

    def test_it_stops_the_run_when_the_fix_rounds_run_out(self):
        # Arrange
        smoke = step(10)
        # Act
        stated = "`Stopped: 10: hook test failing`" in smoke
        # Assert
        assert stated, "a failing hook test can still end `done`"

    def test_done_is_defined(self):
        # Arrange
        report = step(11)
        # Act
        stated = (
            "`Result: done` only when the smoke run passed or was skipped, the config check passed, "
            "and a requested test passed"
        ) in report
        # Assert
        assert stated


class TestATestFindingGoesThroughTheFixRound:
    def test_done_allows_a_run_that_wrote_no_script(self):
        # Arrange
        report = step(11)
        # Act
        stated = "a requested test passed or no script was written" in report
        # Assert
        assert stated

    @pytest.mark.parametrize(
        ("text", "phrase"),
        [
            (SKILL, "A step 10 smoke-run crash, config miss, or test finding is fixed only through"),
            (SKILL, "the missing config entry, or the test command's first failing line"),
            (BRIEFS, "A missing test file or a run with no test cites its path"),
        ],
        ids=["rule", "step", "brief"],
    )
    def test_the_fix_round_covers_it(self, text, phrase):
        # Arrange / Act
        stated = phrase in text
        # Assert
        assert stated


def test_a_test_finding_may_be_fixed_in_the_script():
    # Arrange
    text = BRIEFS
    # Act
    stated = (
        "runs at least one test and passes with no assertion weakened, because the cause may be in the script"
    ) in text
    # Assert
    assert stated


def test_yes_stops_instead_of_swapping_in_a_no_script_handler():
    # Arrange
    check = step(6)
    # Act
    stated = "`--yes`: make no offer; the same `Result: stopped` and `Stopped:` line." in check
    # Assert
    assert stated, "an unattended run has no defined outcome without Python"


def test_a_test_findings_goal_reaches_the_script():
    # Arrange
    text = BRIEFS
    # Act
    stated = "its goal names both files, and its approach is whatever change makes that command pass" in text
    # Assert
    assert stated, "the fix round is pinned to the test file's line"
