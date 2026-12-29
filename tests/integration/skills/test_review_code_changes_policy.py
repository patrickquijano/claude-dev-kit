import re

from support import ROOT, load_script

SKILL_DIR = ROOT / "skills" / "review-code-changes"


def md_files(skill):
    return sorted(p for p in (ROOT / "skills" / skill).rglob("*") if p.is_file() and p.name.endswith(".md"))


def skill_md(skill):
    return (ROOT / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")


def fix_md():
    return (SKILL_DIR / "references" / "fix.md").read_text(encoding="utf-8")


def review_md():
    return (SKILL_DIR / "references" / "review.md").read_text(encoding="utf-8")


def found(pattern, text, flags=0):
    return re.search(pattern, text, flags) is not None


class TestReviewCodeChangesPolicy:
    def test_keeps_no_fix_memory(self):
        # Arrange
        paths = md_files("review-code-changes")
        # Act
        hits = [
            str(p.relative_to(ROOT))
            for p in paths
            if found(r"fix memory|cdk-fix-review|memory fix", p.read_text(encoding="utf-8"), re.IGNORECASE)
        ]
        # Assert
        assert hits == []

    def test_runs_no_formatter_or_linter(self):
        # Arrange
        forbidden = r"prettier|eslint|markdownlint|--fix"
        # Act
        hits = [
            p for p in md_files("review-code-changes") if found(forbidden, p.read_text(encoding="utf-8"), re.IGNORECASE)
        ]
        rule = found(r"^- Runs no formatter or linter", skill_md("review-code-changes"), re.MULTILINE)
        # Assert
        assert hits == []
        assert rule, "no-formatter rule missing"

    def test_fixes_nit_and_question_findings_once_after_approval_and_lists_the_rest_as_unaddressed(self):
        # Arrange
        text = skill_md("review-code-changes")
        # Act
        rule = found(
            r"^- `nit` and `question` findings never block or count as open; once after APPROVE they are fixed in one "
            r"pass \(step 7\), a `question` only when its quoted evidence still matches the head and it names a "
            r"concrete fix\. The rest are listed under `Unaddressed:`; definition in "
            r"`\$\{CLAUDE_SKILL_DIR\}/references/review\.md` Validation\.",
            text,
            re.MULTILINE,
        )
        definition = found(
            r"^- Unaddressed: a `nit` or `question` that Phase 2 does not fix.*stale item goes under `Open:`.*"
            r"`Unaddressed:` in the Output",
            review_md(),
            re.MULTILINE,
        )
        # Assert
        assert rule, "unaddressed pointer missing"
        assert definition, "unaddressed definition missing in review.md"

    def test_runs_phase_2_only_over_fixable_nits_and_questions_and_sends_a_stale_item_to_open(self):
        # Arrange
        skill = skill_md("review-code-changes")
        # Act
        guard = found(r"7a\. No fixable nit or question \(after the stale and no-concrete-fix drops", skill)
        spec = found(r"7b\. Write `<scratch>/fix-spec-nits\.md` with only the nit and question findings", skill)
        stale = found(r"stale item goes under `Open:`", skill)
        # Assert
        assert guard, "step 7a no-fixable guard missing"
        assert spec, "step 7b nit spec rule missing"
        assert stale, "stale-item Open rule missing"

    def test_caps_phase_1_at_3_rounds_with_no_extension_ask(self):
        # Arrange
        text = skill_md("review-code-changes")
        # Act
        cap = found(
            r"^- Caps: Phase 1 runs at most 3 rounds of fix → re-review, with no extension and no extra loop; "
            r"Phase 2 runs once",
            text,
            re.MULTILINE,
        )
        all_texts = [p.read_text(encoding="utf-8") for p in md_files("review-code-changes")]
        stale = any(found(r"Extend 3 more rounds", t) for t in all_texts)
        # Assert
        assert cap, "Phase 1 cap rule missing"
        assert stale is False

    def test_stops_and_escalates_when_cdk_implement_spec_reports_a_verification_failure(self):
        # Arrange
        skill = skill_md("review-code-changes")
        fix = fix_md()
        # Act
        skill_rule = found(
            r"^- Fixes go through .*is in `\$\{CLAUDE_SKILL_DIR\}/references/fix\.md` `## Implement`\.$",
            skill,
            re.MULTILINE,
        )
        failure = found(
            r"`Verify:` is `not run`, or has a `fail` that `Open:` does not list as pre-existing; "
            r"`Goals:` has unmet above 0; `Result:` is `stopped` or `cancelled`\. Then STOP and escalate",
            fix,
        )
        no_retry = found(r"Never re-invoke it to retry and never run a check of your own\.", fix)
        skipped = found(
            r"`Verify: skipped \(<reason>\)` with every goal met and `Result: done` counts as passed",
            fix,
        )
        stale = found(r"any other `Stopped:` is a cap stop", skill + fix)
        # Assert
        assert skill_rule, "SKILL.md pointer to the fix.md mapping missing"
        assert failure, "fix.md verification-failure rule missing"
        assert no_retry, "no-retry rule missing"
        assert skipped, "skipped-verification rule missing"
        assert stale is False

    def test_reverts_phase_2_fixes_from_the_snapshot_and_never_deletes_new_files(self):
        # Arrange
        fix = fix_md()
        # Act
        revert = found(
            r"^- Verification failed or could not be completed \(same conditions\) → restore: .*"
            r"`<scratch>/snap/<path>`",
            fix,
            re.MULTILINE,
        )
        new_file = found(r"A path in `absent` that now exists is a new file: leave it and list it under `Open:`\.", fix)
        no_reviewer = found(r"Do not spawn the reviewer\.", fix)
        nit_spec = found(r"`nit` and `question` findings in Phase 2 \(`fix-spec-nits\.md`\)", fix)
        stale_spec = found(r"fix-spec-minor", fix + skill_md("review-code-changes"))
        question_rule = found(
            r"Fix a `question` only when it names a concrete fix; otherwise list it under `Unaddressed:`",
            fix,
        )
        # Assert
        assert revert, "Phase 2 restore rule missing"
        assert new_file, "new-file rule missing"
        assert no_reviewer, "no-reviewer rule missing"
        assert nit_spec, "Phase 2 nit spec rule missing"
        assert question_rule, "question concrete-fix rule missing"
        assert stale_spec is False

    def test_keeps_the_flags_no_approval_carve_out_for_implement_spec_clarify_questions(self):
        # Arrange
        text = skill_md("review-code-changes")
        # Act
        no_approval = found(
            r"^- Flags: .*This skill itself asks no approval question and no question of its own",
            text,
            re.MULTILINE,
        )
        carve_out = found(r"^- Flags: .*; cdk:implement-spec may ask its own Clarify questions\.$", text, re.MULTILINE)
        # Assert
        assert no_approval, "no-approval sentence missing"
        assert carve_out, "Clarify carve-out missing"

    def test_names_the_test_file_in_each_fix_spec_goal(self):
        # Arrange
        text = fix_md()
        # Act
        rule = found(r"^- Goals: .*and the test file to add or update", text, re.MULTILINE)
        # Assert
        assert rule, "test file in goals missing"

    def test_scopes_the_fix_spec_writes_to_the_goal_and_test_files(self):
        # Arrange
        text = fix_md()
        # Act
        rule = found(
            r"^- Write scope: exactly the goal files and the test files they name, the set written to `paths\.txt`; "
            r"never overwrite a user hunk",
            text,
            re.MULTILINE,
        )
        # Assert
        assert rule, "write-scope sentence missing"

    def test_ends_a_user_cancel_with_the_user_cancelled_stop_reason(self):
        # Arrange
        fix = fix_md()
        # Act
        in_fix = found(
            r"^Its reported outcome is the verification result.*a cancel is `Stopped: <step>: user cancelled`",
            fix,
            re.MULTILINE,
        )
        # Assert
        assert in_fix, "fix.md cancel literal missing"

    def test_ends_a_round_cap_stop_with_the_round_cap_stop_reason(self):
        # Arrange
        text = skill_md("review-code-changes")
        # Act
        rule = found(
            r"^- Caps: .*`round cap`, `blocking count did not decrease`, `no fix applied`, or `verification failed`; "
            r"a dismissed `cdk:implement-spec` question ends with `Stopped: <step>: user cancelled`",
            text,
            re.MULTILINE,
        )
        # Assert
        assert rule, "round-cap stop rule missing"

    def test_re_judges_the_reported_items_only_and_skips_the_re_review_when_no_fix_changed_a_file(self):
        # Arrange
        skill = skill_md("review-code-changes")
        review = review_md()
        fix = fix_md()
        # Act
        step = found(
            r"^6\. \*\*Re-judge the reported items\.\*\*.*\n {3}- 6a\. Re-judge only the prior blocking findings "
            r"\(`threads`\); no first-review kind runs and no new finding enters\.",
            skill,
            re.MULTILINE,
        )
        empty = found(
            r"5e\. Run `delta`; an empty delta \(no file changed\) → `Verdict: BLOCKED`, "
            r"`Stopped: 5: no fix applied`, skip step 6",
            skill,
        )
        later = found(
            r"Rounds after the first judge the reported items only:.*No first-review kind and no sweep runs",
            review,
        )
        fix_delta = found(
            r"an empty delta \(no changed path\) means no fix was applied: stop with `Stopped: 5: no fix applied`",
            fix,
        )
        diff_only = found(
            r"judge only the diff hunks; callers and callees are read-only context, requested through `Need:`",
            review,
        )
        stale = found(r"Dropped:|regression filter|blocking finding repeated", skill + review + fix)
        # Assert
        assert step, "step 6 re-judge wording missing"
        assert empty, "step 5e empty-delta stop missing"
        assert later, "review.md later-rounds rule missing"
        assert fix_delta, "fix.md empty-delta rule missing"
        assert diff_only, "first-review diff-only rule missing"
        assert stale is False, "stale Dropped/regression-filter wording present"

    def test_fences_every_quoted_fix_spec_field_and_counts_one_real_write_scope_line(self):
        # Arrange
        text = fix_md()
        # Act
        fenced = found(
            r"^- Goals: .*each quoted field in a fenced block \(backticks or `~~~`\) whose fence is longer than any "
            r"run of its own character inside it \(so a quoted fence line cannot close it early and a quoted "
            r"`Write scope:` or `Target directory:` line never counts\)",
            text,
            re.MULTILINE,
        )
        old_fenced = found(r"or a `~~~` fence", text)
        one_line = found(
            r"^- Write scope: .*write it as one `Write scope:` line outside any fenced block\.",
            text,
            re.MULTILINE,
        )
        # Assert
        assert fenced, "fenced field rule missing in fix.md"
        assert old_fenced is False
        assert one_line, "single Write scope line rule missing in fix.md"

    def test_leaves_reverted_phase_2_files_out_of_the_commit_paths(self):
        # Arrange
        skill = skill_md("review-code-changes")
        fix = fix_md()
        # Act
        fix_rule = found(
            r"^- `paths:` comes from the `scope` manifest: every reviewed file that is not skipped, plus any new file "
            r"of an accepted \(verified\) fix run created inside the write scope, so a dirty file outside the review "
            r"is never committed\. When Phase 2 was reverted, leave out of `paths:` every file Phase 2 created or "
            r"touched outside its snapshot and list them only under `Open:`\.$",
            fix,
            re.MULTILINE,
        )
        skill_rule = found(
            r"^ {3}- 8b\. .* with `paths:` listing the reviewed, non-skipped manifest files plus any new file of an "
            r"accepted \(verified\) fix run created inside the write scope, and none that a reverted Phase 2 created "
            r"or touched outside its snapshot \(those go under `Open:`\), and `--yes` only when the user passed it\.$",
            skill,
            re.MULTILINE,
        )
        stale = found(r"plus any new file a fix created inside the write scope", skill + fix)
        # Assert
        assert fix_rule, "fix.md reverted Phase 2 paths rule missing"
        assert skill_rule, "SKILL.md step 8b reverted Phase 2 paths rule missing"
        assert stale is False

    def test_prints_the_round_line_and_the_unaddressed_line_in_the_output(self):
        # Arrange
        text = skill_md("review-code-changes")
        # Act
        round_line = found(r"^Round <n>: Open <n> \(critical <a>, major <b>, minor <c>\)$", text, re.MULTILINE)
        unaddressed = found(r"^Unaddressed: <key \[question\] <path>:<line> — problem>, … \| none$", text, re.MULTILINE)
        verdict = found(r"^Verdict: APPROVE \| BLOCKED$", text, re.MULTILINE)
        nits = found(r"^Nits: applied <key>, … \| reverted <key>: <reason>, … \| none$", text, re.MULTILINE)
        fixed = found(
            r"^Fixed: critical <a>, major <b>, minor <c>, nit <d>, question <e>$",
            text,
            re.MULTILINE,
        )
        # Assert
        assert round_line, "Round line missing"
        assert unaddressed, "Unaddressed line missing"
        assert verdict, "Verdict line missing"
        assert nits, "Nits line missing"
        assert fixed, "Fixed line missing"


class TestNothingReviewableAndRenames:
    def test_stops_without_approve_when_only_skipped_files_are_left(self):
        # Arrange
        skill = skill_md("review-code-changes")
        # Act
        stop = found(r"`Verdict: BLOCKED`, `Result: stopped`, `Stopped: 2: nothing reviewable`", skill)
        # Assert
        assert stop, "nothing-reviewable stop missing"

    def test_commits_the_old_path_of_a_rename_with_the_new_one(self):
        # Arrange
        skill = skill_md("review-code-changes")
        fix = fix_md()
        rule = r"`paths:` also lists the `oldPath` of each reviewed renamed file"
        # Act
        in_skill = found(rule, skill)
        in_fix = found(rule, fix)
        # Assert
        assert in_skill, "SKILL.md step 8b must pass the old path of a rename"
        assert in_fix, "fix.md must pass the old path of a rename"

    def test_commits_tracked_files_a_fix_run_deleted_or_renamed(self):
        # Arrange
        fix = fix_md()
        evals = (SKILL_DIR / "references" / "evals.md").read_text(encoding="utf-8")
        rule = r"each tracked file such a run deleted or renamed inside the write scope \(both sides of a rename\)"
        # Act
        in_fix = found(rule, fix)
        in_evals = found(r"^\| commits-fix-deletion \|", evals, re.MULTILINE)
        # Assert
        assert in_fix, "fix.md must pass deleted and renamed paths"
        assert in_evals, "eval row missing"


def script_secret_names():
    """The names `SENSITIVE` matches, grouped by how each pattern anchors them."""
    names = {"starts": set(), "ends": set(), "exact": set()}
    for pattern in load_script("skills/review-code-changes/scripts/diff_manifest.py").SENSITIVE:
        source = pattern.pattern
        kind = "ends" if source.startswith(".*") else "exact" if source.endswith(r"\Z") else "starts"
        body = source.removeprefix(".*").removesuffix(r"\Z").replace("\\.", ".")
        head, _, rest = body.partition("(")
        alternatives, _, tail = rest.partition(")")
        names[kind].update(head + alternative + tail for alternative in alternatives.split("|"))
    return names


class TestSecretNamesAndGoneFiles:
    def test_lists_the_same_secret_names_in_review_md_as_the_script_matches(self):
        # Arrange
        sentence = re.search(r"it starts with (.+?); ends with (.+?); or is exactly (.+?)\), the same", review_md())
        # Act
        listed = {
            kind: set(re.findall(r"`([^`]+)`", group))
            for kind, group in zip(("starts", "ends", "exact"), sentence.groups(), strict=True)
        }
        # Assert
        assert listed == script_secret_names()

    def test_judges_a_prior_finding_on_a_gone_file_inline_and_not_from_the_patch(self):
        # Arrange
        review = review_md()
        # Act
        inline = found(
            r"except a file that no longer exists: the parent judges that finding inline, never through `threads`, "
            r"from its stored evidence and the head callers",
            review,
        )
        stale = found(r"which is judged from `diff\.patch`", review)
        # Assert
        assert inline, "gone-file inline judge rule missing"
        assert stale is False

    def test_never_touches_a_pr_or_mr(self):
        # Arrange
        text = skill_md("review-code-changes")
        # Act
        rule = found(
            r"^- Local only \(safety stop, `--yes` never skips it\): this skill never reads, reviews, opens, updates, "
            r"comments on, approves, or merges a PR or MR, and never invokes a skill that does\..*"
            r"`Stopped: 1: PR or MR request`",
            text,
            re.MULTILINE,
        )
        invoked = found(r"Invoke the `cdk:(review-git|open-git|merge-git|address-git)", text)
        granted = found(r"^allowed-tools: .*(gh |glab |mcp__)", text, re.MULTILINE)
        # Assert
        assert rule, "local-only rule missing"
        assert invoked is False
        assert granted is False
