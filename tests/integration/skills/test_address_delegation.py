import re

import pytest
from support import ROOT

SKILLS = ["address-github-pull-request-review", "address-gitlab-merge-request-review"]
MARKER = "<!-- cdk-review -->"
LEVELS = ["`critical`", "`major`", "`minor`", "`nit`", "`question`"]


def read(skill, file):
    return (ROOT / "skills" / skill / file).read_text(encoding="utf-8")


def section(text, heading):
    start = text.find(f"## {heading}\n")
    if start < 0:
        return ""
    end = text.find("\n## ", start + 1)
    return text[start:] if end < 0 else text[start:end]


def frontmatter(skill):
    found = re.search(r"^allowed-tools:.*$", read(skill, "SKILL.md"), re.MULTILINE)
    return found.group(0) if found else ""


def flow_of(skill):
    return read(skill, "references/flow.md")


def files_of(skill):
    directory = ROOT / "skills" / skill
    return ["SKILL.md", *[f"references/{p.name}" for p in sorted((directory / "references").iterdir())]]


class TestAddressSkillsDelegateFixesToImplementSpec:
    @pytest.mark.parametrize("skill", SKILLS)
    def test_skill_md_and_flow_md_implement_name_cdk_implement_spec(self, skill):
        # Arrange
        text = read(skill, "SKILL.md")
        implement = section(flow_of(skill), "Implement")
        # Act
        named = "cdk:implement-spec" in text and "cdk:implement-spec" in implement
        once = re.search(r"once", implement)
        # Assert
        assert named, "cdk:implement-spec missing or not called once"
        assert once, "cdk:implement-spec missing or not called once"

    @pytest.mark.parametrize("skill", SKILLS)
    def test_names_no_planner_implementer_or_code_reviewer(self, skill):
        # Arrange
        files = files_of(skill)
        # Act
        offenders = [
            f
            for f in files
            if re.search(
                r"implementation-planner|plan-implementer|code-reviewer|task-worker|rubric-improver",
                read(skill, f),
            )
        ]
        # Assert
        assert offenders == []

    @pytest.mark.parametrize("skill", SKILLS)
    def test_runs_no_lint_type_check_or_test_step(self, skill):
        # Arrange
        text = read(skill, "SKILL.md")
        flow = flow_of(skill)
        # Act
        step_runs = bool(re.search(r"^\d+\. \*\*(Verify|Iterate)\.\*\*", text, re.MULTILINE | re.ASCII)) or bool(
            re.search(r"^## (Verify|Iterate)$", flow, re.MULTILINE)
        )
        forbids = re.search(r"runs no lint, type-check, or test command", text)
        # Assert
        assert not step_runs, "a Verify or Iterate step exists or the no-check rule is missing"
        assert forbids, "a Verify or Iterate step exists or the no-check rule is missing"

    @pytest.mark.parametrize("skill", SKILLS)
    def test_carries_the_shared_severity_block_and_marker_line(self, skill):
        # Arrange
        text = read(skill, "SKILL.md")
        block = section(text, "Severity")
        # Act
        has_levels = all(level in block for level in LEVELS)
        has_marker = f"Marker (review and address skills only): `{MARKER}`" in block
        has_line = "Severity = impact \u00d7 likelihood, not personal preference." in block
        # Assert
        assert has_levels, "Severity block or marker line missing"
        assert has_marker, "Severity block or marker line missing"
        assert has_line, "Severity block or marker line missing"

    @pytest.mark.parametrize("skill", SKILLS)
    def test_severity_block_matches_the_other_address_skill(self, skill):
        # Arrange
        blocks = [section(read(s, "SKILL.md"), "Severity") for s in SKILLS]
        # Act
        same = blocks[0] == blocks[1]
        # Assert
        assert len(blocks[0]) > 0, "Severity blocks differ"
        assert same, "Severity blocks differ"

    @pytest.mark.parametrize("skill", SKILLS)
    def test_flow_md_outcome_stops_on_a_failed_verification(self, skill):
        # Arrange
        outcome = section(flow_of(skill), "Outcome")
        # Act
        failure = "`Verify:` holds `fail`" in outcome and re.search(r"unmet above 0", outcome)
        results = "`stopped` or `cancelled`" in outcome
        stops = re.search(r"Stopped: 5: verification failed", outcome) and re.search(
            r"Stopped: 5: user cancelled", outcome
        )
        skipped = "`skipped (<reason>)`" in outcome and re.search(r"note each skipped entry under `Open:`", outcome)
        final = re.search(r"no retry", outcome) and re.search(r"no reply", outcome)
        # Assert
        assert failure, "Outcome stop conditions incomplete"
        assert results, "Outcome stop conditions incomplete"
        assert stops, "Outcome stop conditions incomplete"
        assert skipped, "Outcome stop conditions incomplete"
        assert final, "Outcome stop conditions incomplete"

    @pytest.mark.parametrize("skill", SKILLS)
    def test_never_resolves_and_has_no_resolve_row(self, skill):
        # Arrange
        text = read(skill, "SKILL.md")
        commands = read(skill, "references/commands.md")
        reply = section(flow_of(skill), "Reply")
        # Act
        matched = re.search(r"^9\. \*\*Reply\.\*\*.*never resolve", text, re.MULTILINE)
        reply_rule = re.search(r"Never resolve a (thread|discussion)", reply)
        rows = [line.split("|")[1].strip() for line in commands.split("\n") if line.startswith("| `")]
        resolve_row = any(re.search(r"resolve", r, re.IGNORECASE) for r in rows)
        mutation = re.search(r"resolveReviewThread|resolvable.*PUT|resolved=true", commands)
        # Assert
        assert matched, "resolve is mentioned as an action"
        assert reply_rule, "resolve is mentioned as an action"
        assert not resolve_row, "resolve is mentioned as an action"
        assert not mutation, "resolve is mentioned as an action"

    @pytest.mark.parametrize("skill", SKILLS)
    def test_nit_opt_in_asks_one_question_yes_never_fixes_nits_critical_major_and_minor_gate(self, skill):
        # Arrange
        triage = section(flow_of(skill), "Triage")
        text = read(skill, "SKILL.md")
        # Act
        question = "`Fix nits too? No | Yes`" in triage and "`Fix nits too? No | Yes`" in text
        yes = re.search(r"`--yes` is No and never fixes them", triage) and re.search(
            r"it never fixes nits unless `--nits-only`", text
        )
        gate = (
            re.search(r"`critical`, `major`, `minor`: gating", triage)
            and re.search(r"`nit`: optional and never gating", triage)
            and re.search(r"`minor` \(blocking\): real issue with limited impact\.", text)
            and (
                "Only `critical`, `major`, and `minor` request changes, in every skill and every round. A `question`"
                " thread on a PR or MR holds the approval until it is answered; a local review lists its questions"
                " instead. `nit` never blocks."
            )
            in text
            and not re.search(r"before approval", text)
        )
        # Assert
        assert question, "nit opt-in, --yes rule, or critical-major-minor gate missing"
        assert yes, "nit opt-in, --yes rule, or critical-major-minor gate missing"
        assert gate, "nit opt-in, --yes rule, or critical-major-minor gate missing"

    @pytest.mark.parametrize("skill", SKILLS)
    def test_nits_only_fixes_only_nits_and_fix_bearing_questions_with_no_ask_and_skips_gating_items(self, skill):
        # Arrange
        text = read(skill, "SKILL.md")
        triage = section(flow_of(skill), "Triage")
        input_section = section(flow_of(skill), "Input")
        # Act
        hint = re.search(r"^argument-hint:.*\[--nits-only\]", text, re.MULTILINE)
        rule = re.search(
            r"^- `--nits-only`: fixes only `nit` and fix-bearing `question` items and asks no question; it"
            r" skips gating items \(`critical`, `major`, `minor`\)[^\n]*works with `--yes`\.",
            text,
            re.MULTILINE,
        )
        flow = re.search(
            r"^- `--nits-only`: no question; each nit and each fix-bearing question is a fixable item",
            triage,
            re.MULTILINE,
        ) and re.search(r"not `--dry-run` or `--nits-only`", input_section)
        minor_fixable = re.search(r"Mark critical, major, and minor items fixable", text)
        # Assert
        assert hint, "--nits-only flag, rule, or minor-fixable triage missing"
        assert rule, "--nits-only flag, rule, or minor-fixable triage missing"
        assert flow, "--nits-only flag, rule, or minor-fixable triage missing"
        assert minor_fixable, "--nits-only flag, rule, or minor-fixable triage missing"

    @pytest.mark.parametrize("skill", SKILLS)
    def test_nits_only_lists_an_ambiguous_item_under_open_not_skipped(self, skill):
        # Arrange
        triage = section(flow_of(skill), "Triage")
        # Act
        found = re.search(
            r"^- `--nits-only`: [^\n]*listed under `Skipped:` \(except an ambiguous one, listed under `Open:`\)",
            triage,
            re.MULTILINE,
        )
        # Assert
        assert found, "ambiguous item exception missing from the --nits-only rule"

    @pytest.mark.parametrize("skill", SKILLS)
    def test_flow_md_triage_reads_severity_and_marks_legacy_labels_inferred(self, skill):
        # Arrange
        triage = section(flow_of(skill), "Triage")
        # Act
        prefixes = all(p in triage for p in ["`critical`", "`major`", "`minor`", "`nit`", "`question`"])
        inferred = re.search(r"legacy label[^\n]*`blocker`[^\n]*`suggestion`[^\n]*`nitpick`", triage) and re.search(
            r"inferred", triage
        )
        ambiguous = re.search(r"Ambiguous → ask", triage) and re.search(r"`--yes` → non-gating", triage)
        # Assert
        assert prefixes, "severity prefixes, inferred rule, or ambiguity rule missing"
        assert inferred, "severity prefixes, inferred rule, or ambiguity rule missing"
        assert ambiguous, "severity prefixes, inferred rule, or ambiguity rule missing"

    @pytest.mark.parametrize("skill", SKILLS)
    def test_replies_carry_no_marker_and_identify_recognizes_it(self, skill):
        # Arrange
        flow = flow_of(skill)
        reply = section(flow, "Reply")
        identify = section(flow, "Identify")
        # Act
        reply_free = re.search(r"never carries the marker", reply) and MARKER not in reply
        recognized = MARKER in identify and re.search(r"one pass|whole pass", identify)
        # Assert
        assert reply_free, "marker handling missing from Reply or Identify"
        assert recognized, "marker handling missing from Reply or Identify"

    @pytest.mark.parametrize("skill", SKILLS)
    def test_namespaces_commit_changes(self, skill):
        # Arrange
        files = files_of(skill)
        # Act
        offenders = [
            f
            for f in files
            if re.search(
                r"(?<![:\w-])commit-changes skill|(?<![:`\w-])commit-changes(?![\w-])",
                re.sub(r"`cdk:commit-changes`|cdk:commit-changes", "", read(skill, f)),
                re.ASCII,
            )
        ]
        # Assert
        assert offenders == []

    @pytest.mark.parametrize("skill", SKILLS)
    def test_flow_md_push_guards_a_dirty_tracked_tree_before_the_rebase(self, skill):
        # Arrange
        push = section(flow_of(skill), "Push")
        # Act
        guard = push.find("--untracked-files=no")
        rebase = push.find("run `pull-rebase`")
        # Assert
        assert guard >= 0, "guard missing or after pull-rebase"
        assert guard < rebase, "guard missing or after pull-rebase"

    @pytest.mark.parametrize("skill", SKILLS)
    def test_allowed_tools_pre_approves_no_write(self, skill):
        # Arrange
        tools = frontmatter(skill)
        # Act
        writes = re.search(
            r"\bgit (push|pull)\b|\bgh api\b|\bglab api\b|\bgh pr comment\b|save_note"
            r"|__add_|__create_|__update_|_write\b",
            tools,
            re.ASCII,
        )
        # Assert
        assert len(tools) > 0, "allowed-tools missing or pre-approves a write"
        assert not writes, "allowed-tools missing or pre-approves a write"

    @pytest.mark.parametrize("skill", SKILLS)
    def test_flow_md_spec_writes_one_write_scope_line_and_fetches_changed_files_after_the_no_fixable_check(self, skill):
        # Arrange
        row = f"`{'pr-files' if 'github' in skill else 'mr-files'}`"
        flow = flow_of(skill)
        identify = section(flow, "Identify")
        spec = section(flow, "Spec")
        # Act
        in_identify = row in identify
        check_at = spec.find("No fixable item")
        after_check = check_at >= 0 and spec.find(row) > check_at
        stops = re.search(r"Stopped: 3: ", spec)
        scope = re.search(r"one `Write scope:` line outside any fenced block", spec)
        fixed = re.search(r"Approach: fixed", spec)
        # Assert
        message = f"{row} misplaced or the spec contract is incomplete"
        assert not in_identify, message
        assert after_check, message
        assert stops, message
        assert scope, message
        assert fixed, message

    @pytest.mark.parametrize("skill", SKILLS)
    def test_flow_md_spec_writes_its_own_target_directory_line_and_fences_the_requirement(self, skill):
        # Arrange
        spec = section(flow_of(skill), "Spec")
        fence_tail = (
            r", quoted as data, each in a fenced block \(backticks or `~~~`\) whose fence is longer than any run of"
            r" its own character inside it\.$"
        )
        if "github" in skill:
            requirement = r"^- Requirement: the PR body and each linked issue" + fence_tail
        else:
            requirement = r"^- Requirement: the MR description and each `closing-issues` entry" + fence_tail
        # Act
        target = re.search(
            r"^- Target directory: the output of `root` as one `Target directory:` line outside any fenced block, so a"
            r" quoted one is only a duplicate\.$",
            spec,
            re.MULTILINE,
        )
        fenced = re.search(requirement, spec, re.MULTILINE)
        unfenced = re.search(r"^- Requirement: [^\n]*quoted as data\.$", spec, re.MULTILINE)
        # Assert
        message = "Target directory line or fenced Requirement wording missing"
        assert target, message
        assert fenced, message
        assert not unfenced, message

    @pytest.mark.parametrize("skill", SKILLS)
    def test_flow_md_implement_lists_an_out_of_scope_path_under_open_and_never_reverts(self, skill):
        # Arrange
        implement = section(flow_of(skill), "Implement")
        # Act
        scoped = re.search(r"outside it is never put in the commit `paths:` and is never reverted", implement)
        unavailable = re.search(r"Stopped: 4: cdk:implement-spec unavailable", implement)
        # Assert
        assert scoped, "scope check or unavailable stop missing from Implement"
        assert unavailable, "scope check or unavailable stop missing from Implement"

    @pytest.mark.parametrize("skill", SKILLS)
    def test_flow_md_replies_cite_post_push_shas(self, skill):
        # Arrange
        flow = flow_of(skill)
        push = section(flow, "Push")
        reply = section(flow, "Reply")
        # Act
        push_at = push.find("then `push`")
        after_push = push_at >= 0 and push.find("`log-paths`") > push_at
        reply_uses = "`log-paths`" in reply
        # Assert
        assert after_push, "log-paths missing after push or from Reply"
        assert reply_uses, "log-paths missing after push or from Reply"

    @pytest.mark.parametrize("skill", SKILLS)
    def test_skill_md_never_falls_back_to_general_purpose(self, skill):
        # Arrange
        lines = [line for line in read(skill, "SKILL.md").split("\n") if re.search(r"general-purpose", line)]
        # Act
        offenders = [line for line in lines if not re.search(r"never[^\n]*general-purpose", line)]
        # Assert
        assert offenders == []

    @pytest.mark.parametrize("skill", SKILLS)
    def test_rejects_an_unsafe_branch_ref(self, skill):
        # Arrange
        ref = "<head>" if "github" in skill else "<source_branch>"
        line = next(
            (
                row
                for row in read(skill, "references/commands.md").split("\n")
                if "is never substituted into `pull-rebase`" in row
            ),
            "",
        )
        input_section = section(flow_of(skill), "Input")
        # Act
        guarded = ref in line and "`pull-rebase`" in line and "`push`" in line
        stops = re.search(r"Stopped: 0: unsafe", input_section)
        # Assert
        assert guarded, "unsafe ref guard missing from commands.md or Input"
        assert stops, "unsafe ref guard missing from commands.md or Input"


class TestAddressGithubPullRequestReviewFailingChecks:
    def test_flow_md_identify_names_check_log_and_commands_md_defines_it(self):
        # Arrange
        skill = SKILLS[0]
        identify = section(read(skill, "references/flow.md"), "Identify")
        commands = read(skill, "references/commands.md")
        # Act
        named = "`check-log`" in identify
        defined = re.search(r"^\| `check-log`\s*\|", commands, re.MULTILINE)
        # Assert
        assert named, "check-log missing from Identify or commands.md"
        assert defined, "check-log missing from Identify or commands.md"


class TestAddressGitlabMergeRequestReviewChangedFiles:
    def test_flow_md_spec_names_mr_files_and_commands_md_defines_it(self):
        # Arrange
        skill = SKILLS[1]
        plan = section(read(skill, "references/flow.md"), "Spec")
        commands = read(skill, "references/commands.md")
        # Act
        named = "`mr-files`" in plan
        defined = re.search(r"^\| `mr-files`\s*\|", commands, re.MULTILINE)
        # Assert
        assert named, "mr-files missing from Spec or commands.md"
        assert defined, "mr-files missing from Spec or commands.md"


THREAD_ID_PATTERN = {
    "address-github-pull-request-review": "`[A-Za-z0-9_=-]{1,200}`",
    "address-gitlab-merge-request-review": "`[0-9a-f]{40}`",
}


class TestAddressSkillsThreadsFlag:
    @pytest.mark.parametrize("skill", SKILLS)
    def test_takes_a_threads_list_and_skips_everything_else(self, skill):
        # Arrange
        text = read(skill, "SKILL.md")
        # Act
        hint = re.search(r"^argument-hint:.*\[--threads <ids>\]", text, re.MULTILINE)
        rule = re.search(r"^- `--threads <ids>`: works only on .*review-body items, and failing ", text, re.MULTILINE)
        identify = section(flow_of(skill), "Identify")
        # Assert
        assert hint, "--threads missing from argument-hint"
        assert rule, "--threads rule missing"
        assert "collect no review-body item and no failing" in identify

    @pytest.mark.parametrize("skill", SKILLS)
    def test_checks_every_id_against_a_fixed_pattern_before_use(self, skill):
        # Arrange
        text = section(flow_of(skill), "Input")
        # Act
        pattern = THREAD_ID_PATTERN[skill]
        # Assert
        assert pattern in text
        assert "`Stopped: 0: invalid thread id`" in text
