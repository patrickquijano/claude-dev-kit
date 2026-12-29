import re

import pytest
from support import ROOT

SKILLS = ["review-code-changes", "review-github-pull-request", "review-gitlab-merge-request"]
TWINS = [
    {"skill": "review-github-pull-request", "unit": "thread", "own_phrase": r"never `APPROVE` here"},
    {"skill": "review-gitlab-merge-request", "unit": "discussion", "own_phrase": r"never `approve`s here"},
]
TWIN_IDS = [twin["skill"] for twin in TWINS]
START = "Each finding carries exactly one severity:"
END = re.compile(r"Finding key: [^\n]*\n")


def read(*parts):
    return ROOT.joinpath(*parts).read_text(encoding="utf-8")


def matches(pattern, text, flags=0):
    return re.search(pattern, text, flags) is not None


SOURCES = [
    {"name": "agents/code-reviewer.md", "text": read("agents", "code-reviewer.md")},
    *[{"name": f"{s}/SKILL.md", "text": read("skills", s, "SKILL.md")} for s in SKILLS],
]


def block(text):
    a = text.find(START)
    m = END.search(text[a:])
    return "" if a < 0 or not m else text[a : a + m.start() + len(m.group(0))]


class TestReviewSeverityText:
    def test_is_identical_in_the_agent_and_the_three_skills(self):
        # Arrange
        reference = block(SOURCES[0]["text"])
        # Act
        differing = [s["name"] for s in SOURCES if block(s["text"]) != reference]
        # Assert
        assert reference != ""
        assert differing == []

    def test_gives_every_severity_a_calibration_anchor(self):
        # Arrange
        levels = ["critical", "major", "minor", "nit", "question"]
        text = block(SOURCES[0]["text"])
        # Act
        missing = [
            level
            for level in levels
            if not any(line.startswith(f"- `{level}`") and " Anchor: " in line for line in text.split("\n"))
        ]
        # Assert
        assert missing == []

    def test_lets_only_critical_major_and_minor_block_and_carries_a_line_free_key(self):
        # Arrange
        text = block(SOURCES[0]["text"])
        # Act
        rule = matches(
            r"Only `critical`, `major`, and `minor` request changes, in every skill and every round\. A `question`"
            r" thread on a PR or MR holds the approval until it is answered; a local review lists its questions"
            r" instead\. `nit` never blocks\.",
            text,
        )
        key = matches(r"Finding key: `<file>:<category>:<short-description>`.*no line number", text)
        # Assert
        assert rule, "blocking rule missing"
        assert key, "finding key missing"

    def test_has_no_stale_minor_gating_or_local_only_blocking_sentence_anywhere_in_the_review_files(self):
        # Arrange
        stale = (
            r"must be resolved before approval|In local review, only critical and major block"
            r"|Only `critical` and `major` block|`minor`: real issue with limited impact; never blocks"
        )
        files = [{"name": "agents/code-reviewer.md", "text": read("agents", "code-reviewer.md")}]
        for s in SKILLS:
            for f in [
                "SKILL.md",
                "references/review.md",
                "references/analyze.md",
                "references/threads.md",
                "references/post.md",
            ]:
                try:
                    files.append({"name": f"skills/{s}/{f}", "text": read("skills", s, f)})
                except FileNotFoundError:
                    continue
        # Act
        hits = [file["name"] for file in files if matches(stale, file["text"])]
        # Assert
        assert hits == []

    def test_agent_sets_approve_when_no_critical_major_or_minor_finding_exists_and_caps_thread_reasons(self):
        # Arrange
        agent = SOURCES[0]["text"]
        # Act
        verdict = matches(
            r"Set `Verdict:` .* to `BLOCK` when any finding is `critical`, `major`, or `minor`, else `APPROVE`\.",
            agent,
        )
        cap = matches(
            r"Kind `threads`: one line per listed thread id, never dropped,.*at most 20 words and never cap the"
            r" number of lines\.",
            agent,
        )
        # Assert
        assert verdict, "verdict rule missing"
        assert cap, "threads return cap missing"


class TestReviewPrAndMrTwinsStaySymmetric:
    @pytest.mark.parametrize("twin", TWINS, ids=TWIN_IDS)
    def test_gates_on_critical_major_and_minor_units_only(self, twin):
        # Arrange
        skill, unit = twin["skill"], twin["unit"]
        skill_md = read("skills", skill, "SKILL.md")
        rule = (
            f"- Gating {unit}s are the own `critical`, `major`, and `minor` {unit}s, cleared only when resolved."
            f" An own `question` {unit} still open holds the verdict at `COMMENT` until it is answered."
        )
        # Act
        found = any(line.startswith(rule) for line in skill_md.split("\n"))
        # Assert
        assert found, "gating rule missing"

    @pytest.mark.parametrize("twin", TWINS, ids=TWIN_IDS)
    def test_verdict_table_blocks_on_critical_major_or_minor_and_approves_with_non_blocking_items(self, twin):
        # Arrange
        analyze = read("skills", twin["skill"], "references", "analyze.md")
        blocking = r"or any kept `critical`, `major`, or `minor` finding \| `REQUEST_CHANGES` \|"
        approving = (
            r"\| Otherwise; kept `nit` and `Unverified` items never hold the verdict \(only `nit` is posted\)"
            r" \| `APPROVE` \|"
        )
        holding = (
            r"an own `question` (thread|discussion) still open .* or a kept `question` finding to post \| `COMMENT` \|"
        )
        # Act
        results = [matches(blocking, analyze), matches(approving, analyze), matches(holding, analyze)]
        # Assert
        assert results == [True, True, True]

    @pytest.mark.parametrize("twin", TWINS, ids=TWIN_IDS)
    def test_re_reviews_only_the_delta_since_the_approved_sha_with_a_full_diff_fallback(self, twin):
        # Arrange
        analyze = read("skills", twin["skill"], "references", "analyze.md")
        threads = read("skills", twin["skill"], "references", "threads.md")
        mode = (
            r"^- Own approval and the head SHA differs → \*\*re-review\*\*: only the first review covers the whole"
            r" (PR|MR), so the scope is the changes since the approved SHA"
        )
        fallback = r"When there is no last reviewed SHA or that compare fails"
        stale = r"→ \*\*first review\*\* \(a new summary; later runs use the newest\)"
        # Act
        results = [matches(mode, threads, re.MULTILINE), matches(fallback, analyze), matches(stale, threads)]
        # Assert
        assert results == [True, True, False]

    @pytest.mark.parametrize("twin", TWINS, ids=TWIN_IDS)
    def test_lists_dropped_re_review_findings_in_the_summary(self, twin):
        # Arrange
        analyze = read("skills", twin["skill"], "references", "analyze.md")
        post = read("skills", twin["skill"], "references", "post.md")
        rule = r"listed in the summary under `Dropped:` as `<key \[severity\]>`"
        summary = r"the re-review `Dropped:` items"
        # Act
        results = [matches(rule, analyze), matches(summary, post)]
        # Assert
        assert results == [True, True]

    @pytest.mark.parametrize("twin", TWINS, ids=TWIN_IDS)
    def test_downgrades_a_finding_with_no_evidence_or_low_confidence(self, twin):
        # Arrange
        analyze = read("skills", twin["skill"], "references", "analyze.md")
        rule = (
            r"a missing or `low` one is downgraded to `question`, and a `critical`, `major`, or `minor` needs quoted"
            r" evidence and at least `medium`"
        )
        # Act
        found = matches(rule, analyze)
        # Assert
        assert found

    @pytest.mark.parametrize("twin", TWINS, ids=TWIN_IDS)
    def test_matches_own_units_and_duplicates_by_a_line_free_key(self, twin):
        # Arrange
        analyze = read("skills", twin["skill"], "references", "analyze.md")
        own = r"same finding key: the same path and issue, whatever the line"
        stale = r"overlapping line|path \+ line \+ issue"
        # Act
        results = [matches(own, analyze), matches(stale, analyze)]
        # Assert
        assert results == [True, False]

    @pytest.mark.parametrize("twin", TWINS, ids=TWIN_IDS)
    def test_fixes_through_the_address_skill_then_re_judges_only_its_own_units(self, twin):
        # Arrange
        skill = twin["skill"]
        skill_md = read("skills", skill, "SKILL.md")
        post = read("skills", skill, "references", "post.md")
        addr = (
            "address-github-pull-request-review"
            if skill == "review-github-pull-request"
            else "address-gitlab-merge-request-review"
        )
        exception = (
            "The one exception is the address-skill invocation in steps 8g and 9b: the invoked"
            f" `cdk:{addr}` skill alone edits, commits, and pushes, under its own guards"
        )
        loop = (
            r"- Fix loop: only when Self is the (PR|MR) author, .* at most 3 rounds and only while their count"
            r" decreases, plus one last invocation with `--nits-only` \(step 9b\);"
        )
        step = r"9\. \*\*Re-judge the fixes\*\*.*no first-review kind, no sweep, no new"
        fix_loop = r"## Fix loop[\s\S]*no new finding enters[\s\S]*Leave `Last reviewed SHA:` as it was"
        stale = r"invoke the address skills\.|One pass per invocation"
        # Act
        results = [
            exception in skill_md,
            matches(loop, skill_md),
            matches(step, skill_md),
            matches(fix_loop, post),
            matches(stale, skill_md),
        ]
        # Assert
        assert results == [True, True, True, True, False]

    @pytest.mark.parametrize("twin", TWINS, ids=TWIN_IDS)
    def test_runs_the_nit_pass_on_the_own_unit_only_reviews_its_delta_and_never_approves(self, twin):
        # Arrange
        skill = twin["skill"]
        skill_md = read("skills", skill, "SKILL.md")
        post = read("skills", skill, "references", "post.md")
        step = (
            r"9b\. \*\*Nit pass\.\*\* Only on Self's own (PR|MR).*`--nits-only`.*Then review the pushed delta"
            r" \(critical, major, minor only\) before the state is final; never `(APPROVE|approve)`\. No re-judge\."
        )
        section = (
            r"## Nit pass[\s\S]*`Result: done`[\s\S]*review that delta: [\s\S]*"
            r"`compare-diff`[\s\S]*Not pushed or no commit → nothing more is written\."
        )
        no_approve = r"never `(?:APPROVE|approve)`, because nothing reviewed the pushed code"
        stale = r"stale-approval"
        # Act
        results = [
            matches(step, skill_md),
            matches(section, post),
            matches(no_approve, post),
            matches(twin["own_phrase"], skill_md),
            matches(stale, post),
            matches(stale, skill_md),
        ]
        # Assert
        assert results == [True, True, True, True, False, False]

    @pytest.mark.parametrize("twin", TWINS, ids=TWIN_IDS)
    def test_reports_unreviewed_commits_when_a_nit_pass_push_ends_without_done(self, twin):
        # Arrange
        post = read("skills", twin["skill"], "references", "post.md")
        nit_pass = post[post.find("## Nit pass") : post.find("## Release nits")]
        rule = (
            r"a head that `head-sha` shows moved, without `Result: done` → `summary-update` the verdict to `COMMENT`,"
            r" keeping `Last reviewed SHA:`, and list the unreviewed commits under `Open:`"
        )
        # Act
        found = matches(rule, nit_pass)
        # Assert
        assert found

    @pytest.mark.parametrize("twin", TWINS, ids=TWIN_IDS)
    def test_stops_on_an_unsafe_branch_name_before_it_reaches_a_shell(self, twin):
        # Arrange
        skill_md = read("skills", twin["skill"], "SKILL.md")
        guard = (
            "- A branch name goes into a shell argument only when it matches `^[A-Za-z0-9._/+-]+$`, holds no `..`,"
            " and does not start with `-`, and it is single-quoted; otherwise `Result: stopped`,"
            " `Stopped: 2: unsafe branch name`"
        )
        # Act
        found = any(line.startswith(guard) for line in skill_md.split("\n"))
        # Assert
        assert found, "unsafe branch name guard missing"

    @pytest.mark.parametrize("twin", TWINS, ids=TWIN_IDS)
    def test_posts_non_blocking_items_under_one_cap_of_5(self, twin):
        # Arrange
        post = read("skills", twin["skill"], "references", "post.md")
        rule = r"`minor`, and `question` findings plus at most 5 inline non-blocking `nit` findings"
        # Act
        found = matches(rule, post)
        # Assert
        assert found

    def test_both_twins_print_a_tool_line_in_the_output(self):
        # Arrange
        lines = {
            "review-github-pull-request": "mcp | gh | mcp+gh",
            "review-gitlab-merge-request": "glab | mcp+glab",
        }
        # Act
        results = [f"\nTool: {lines[t['skill']]}\n" in read("skills", t["skill"], "SKILL.md") for t in TWINS]
        # Assert
        assert results == [True, True]

    def test_neither_twin_skill_description_says_in_full(self):
        # Arrange
        descriptions = [
            re.search(r"^description: '?(.*?)'?$", read("skills", t["skill"], "SKILL.md"), re.MULTILINE).group(1)
            for t in TWINS
        ]
        # Act
        in_full = any(matches(r"in full", d) for d in descriptions)
        # Assert
        assert in_full is False

    def test_threads_md_mode_rules_match_across_the_twins_apart_from_host_terms(self):
        # Arrange
        texts = [read("skills", t["skill"], "references", "threads.md") for t in TWINS]
        no_digest = [t["skill"] for t, text in zip(TWINS, texts, strict=True) if "## Digest" not in text]
        modes = [
            re.sub(r"\b(PR|MR)\b", "X", text[text.find("- No own summary") : text.find("## Digest")], flags=re.ASCII)
            for text in texts
        ]
        # Act
        same = modes[0] == modes[1]
        # Assert
        assert no_digest == [], "threads.md has no ## Digest heading"
        assert modes[0] != ""
        assert modes[1] != ""
        assert same, "Mode rules differ between the twins"


class TestReviewCodeChangesReReviewState:
    def test_keeps_state_in_auto_memory_under_a_scoped_grant_and_falls_back_to_full_scope(self):
        # Arrange
        skill_md = read("skills", "review-code-changes", "SKILL.md")
        grant = r"^allowed-tools: .*Edit\(//\*\*/memory/cdk-review-state-\*\.md\)"
        rule = r"^- Re-review state: only the first review of a branch covers the whole scope;"
        fallback = r"means full scope, never an error, and state is written only after a completed review"
        # Act
        results = [
            matches(grant, skill_md, re.MULTILINE),
            matches(rule, skill_md, re.MULTILINE),
            matches(fallback, skill_md),
        ]
        # Assert
        assert results == [True, True, True]

    def test_validates_the_branch_line_and_commit_and_writes_only_after_a_completed_review(self):
        # Arrange
        review = read("skills", "review-code-changes", "references", "review.md")
        valid = r"valid only when its `branch:` line equals the current branch exactly"
        write = r"Write \(step 9\): only after a completed review, meaning `Result: done` or a stop of `round cap`"
        delta = r"the first-review kinds run on the delta manifest and keep every severity"
        # Act
        results = [matches(valid, review), matches(write, review), matches(delta, review)]
        # Assert
        assert results == [True, True, True]

    def test_passes_since_to_scope_and_reads_the_branch_through_a_granted_command(self):
        # Arrange
        skill_md = read("skills", "review-code-changes", "SKILL.md")
        commands = read("skills", "review-code-changes", "references", "commands.md")
        scope = r"diff_manifest\.py scope --root <root> \[--since <commit>\]"
        branch = r"\| `branch` \| `git branch --show-current` \|"
        grant = r"^allowed-tools: .*Bash\(git branch --show-current\)"
        # Act
        results = [matches(scope, commands), matches(branch, commands), matches(grant, skill_md, re.MULTILINE)]
        # Assert
        assert results == [True, True, True]

    def test_prints_the_mode_line_and_no_dropped_line_in_the_output(self):
        # Arrange
        skill_md = read("skills", "review-code-changes", "SKILL.md")
        mode = r"^Mode: full \| delta since <short sha> \(<p> prior blocking: <f> fixed, <o> open\)$"
        dropped = r"^Dropped:"
        # Act
        results = [matches(mode, skill_md, re.MULTILINE), matches(dropped, skill_md, re.MULTILINE)]
        # Assert
        assert results == [True, False]


class TestReviewTwinsFixOnlyOwnOpenThreads:
    @pytest.mark.parametrize("twin", TWINS, ids=TWIN_IDS)
    @pytest.mark.parametrize("step", [r"8g\. ", r"9b\. \*\*Nit pass\.\*\*"], ids=["8g", "9b"])
    def test_passes_thread_ids_to_the_address_skill(self, twin, step):
        # Arrange
        skill_md = read("skills", twin["skill"], "SKILL.md")
        # Act
        found = matches(rf"^\s*(?:- )?{step}.*`--threads <ids>`", skill_md, re.MULTILINE)
        # Assert
        assert found, "address call without --threads"

    @pytest.mark.parametrize("twin", TWINS, ids=TWIN_IDS)
    def test_keeps_accepted_and_disputed_threads_out_of_the_fix_call(self, twin):
        # Arrange
        skill_md = read("skills", twin["skill"], "SKILL.md")
        # Act
        found = matches(r"^\s*- 8g\. .*an Accepted or disputed one is listed under `Open:`", skill_md, re.MULTILINE)
        # Assert
        assert found


class TestReviewTwinsReviewDeletions:
    @pytest.mark.parametrize("twin", TWINS, ids=TWIN_IDS)
    def test_keeps_a_deleted_file_in_its_batch_and_still_skips_a_binary_one(self, twin):
        # Arrange
        analyze = read("skills", twin["skill"], "references", "analyze.md")
        # Act
        kept = "A deleted file needs no head copy: keep it in the batch list" in analyze
        skipped = matches(r"a binary file, or a file too large .* is skipped and listed under `Skipped:`", analyze)
        # Assert
        assert kept
        assert skipped

    @pytest.mark.parametrize("twin", TWINS, ids=TWIN_IDS)
    def test_judges_a_carried_item_on_a_deleted_path_by_what_relied_on_it(self, twin):
        # Arrange
        threads = read("skills", twin["skill"], "references", "threads.md")
        # Act
        found = "judges the item Fixed, never Obsolete" in threads
        repair = (
            "only when a cited head `path:line` shows the described breakage repaired at every site the issue names,"
            " else Open"
        ) in threads
        # Assert
        assert found
        assert repair

    @pytest.mark.parametrize("twin", TWINS, ids=TWIN_IDS)
    def test_never_quotes_a_secret_bearing_deleted_file(self, twin):
        # Arrange
        analyze = read("skills", twin["skill"], "references", "analyze.md")
        rule = "A deleted file whose name or removed lines look secret-bearing is never quoted: cite its path only."
        unconditional = "quote its removed lines as `evidence`.\n"
        counts = "That path then counts as its quoted evidence, so the finding is not downgraded for lack of a quote."
        # Act
        results = [rule in analyze, unconditional in analyze, counts in analyze]
        # Assert
        assert results == [True, False, True]


class TestReviewAuditFixes:
    def test_local_review_cites_a_secret_bearing_deleted_file_by_path_without_downgrading_it(self):
        # Arrange
        review = read("skills", "review-code-changes", "references", "review.md")
        rule = (
            "A deleted file whose name or removed lines look secret-bearing is never quoted: cite its path only. That"
            " path is its evidence, so no line or quote is required and the finding is not downgraded for lack of one."
        )
        # Act
        found = rule in review
        # Assert
        assert found

    def test_local_review_keeps_a_lineless_secret_bearing_deletion_as_a_finding(self):
        # Arrange
        review = read("skills", "review-code-changes", "references", "review.md")
        skill_md = read("skills", "review-code-changes", "SKILL.md")
        # Act
        results = [
            "A secret-bearing deleted file cited by path only (next bullet) needs no `line` and stays" in review,
            "name the file and line (a secret-bearing deleted file: the path only)." in skill_md,
        ]
        # Assert
        assert results == [True, True]

    @pytest.mark.parametrize("twin", TWINS, ids=TWIN_IDS)
    def test_keeps_a_path_only_secret_bearing_deletion_through_the_re_read(self, twin):
        # Arrange
        analyze = read("skills", twin["skill"], "references", "analyze.md")
        skill_md = read("skills", twin["skill"], "SKILL.md")
        # Act
        results = [
            "its quoted lines in `diff.patch`; a secret-bearing one: its path)" in analyze,
            "its path and removed lines, or the path alone when secret-bearing)" in skill_md,
        ]
        # Assert
        assert results == [True, True]

    @pytest.mark.parametrize("twin", TWINS, ids=TWIN_IDS)
    def test_defines_the_no_user_rule_it_refers_to(self, twin):
        # Arrange
        skill_md = read("skills", twin["skill"], "SKILL.md")
        rule = (
            r"^- No-user rule: .*No user to reply \(headless\) and no `--yes` → write nothing further, `Result:"
            r" stopped`, `Stopped: <step>: cannot interact`\."
        )
        # Act
        found = matches(rule, skill_md, re.MULTILINE)
        # Assert
        assert found

    def test_github_re_review_requests_changes_unless_changes_are_already_requested(self):
        # Arrange
        post = read("skills", "review-github-pull-request", "references", "post.md")
        rule = "or `DISMISSED` (`threads.md` `## Mode`) is not `CHANGES_REQUESTED`, even with no new thread"
        own = "never for this reason alone on Self's own PR"
        stale = "while an own approval stands"
        # Act
        results = [rule in post, own in post, stale in post]
        # Assert
        assert results == [True, True, False]

    def test_gitlab_judges_discussions_only_after_the_script_and_re_judges_every_open_own_one(self):
        # Arrange
        skill_md = read("skills", "review-gitlab-merge-request", "SKILL.md")
        # Act
        results = [
            matches(r"- 3a\. .*all others ignored\)\.$", skill_md, re.MULTILINE),
            matches(r"- 3c\. .*to judge each discussion as fixed", skill_md),
            "re-judges the own gating and question discussions still open" in skill_md,
        ]
        # Assert
        assert results == [True, True, True]

    def test_gitlab_lists_the_rule_files_with_a_granted_command(self):
        # Arrange
        skill_md = read("skills", "review-gitlab-merge-request", "SKILL.md")
        commands = read("skills", "review-gitlab-merge-request", "references", "commands.md")
        analyze = read("skills", "review-gitlab-merge-request", "references", "analyze.md")
        # Act
        results = [
            matches(r"^allowed-tools: .*mcp__plugin_gitlab_gitlab__list_repository_tree", skill_md, re.MULTILINE),
            matches(r"^\| `repo-tree` \|.*repository/tree\?path=\.claude/rules&ref=<sha>", commands, re.MULTILINE),
            "`repo-tree` lists `.claude/rules`" in analyze,
        ]
        # Assert
        assert results == [True, True, True]

    def test_gitlab_stops_on_a_classifier_exit_1_and_applies_rules_by_hand_only_when_the_script_is_missing(self):
        # Arrange
        threads = read("skills", "review-gitlab-merge-request", "references", "threads.md")
        # Act
        results = [
            "stops the run under `Errors:`; never apply the rules by hand to that file" in threads,
            "Script file missing (never a run that exited non-zero) → apply the same rules by hand." in threads,
        ]
        # Assert
        assert results == [True, True]

    @pytest.mark.parametrize("twin", TWINS, ids=TWIN_IDS)
    def test_names_the_re_review_scope_without_pointing_at_an_undefined_one(self, twin):
        # Arrange
        threads = read("skills", twin["skill"], "references", "threads.md")
        # Act
        results = [
            "**re-review**: the scope is the changes since the last reviewed SHA" in threads,
            "scope as above" in threads,
        ]
        # Assert
        assert results == [True, False]


class TestGitlabReviewRequiresGlab:
    def test_resolve_reference_requires_glab_auth_when_the_mcp_check_passes(self):
        # Arrange
        resolve = read("skills", "review-gitlab-merge-request", "references", "resolve.md")
        rule = "then `auth-status`, which must succeed even when that check passes"
        stale = "when it fails, `auth-status` must succeed"
        # Act
        results = [rule in resolve, stale in resolve]
        # Assert
        assert results == [True, False]

    def test_requires_glab_auth_at_pre_flight_even_with_mcp(self):
        # Arrange
        skill_md = read("skills", "review-gitlab-merge-request", "SKILL.md")
        evals = read("skills", "review-gitlab-merge-request", "references", "evals.md")
        rule = r"^ +- 1b\. Run the MCP host check and `auth-status`\. `glab` is required even when MCP works"
        stale = "Run the MCP host check or `auth-status`"
        # Act
        results = [
            matches(rule, skill_md, re.MULTILINE),
            matches(r"^\| mcp-without-glab \|", evals, re.MULTILINE),
            stale in skill_md,
        ]
        # Assert
        assert results == [True, True, False]

    def test_agent_reviews_a_deleted_file_from_its_removed_lines(self):
        # Arrange
        agent = read("agents", "code-reviewer.md")
        # Act
        found = matches(r"A file the diff deletes has no head file: judge its removed lines", agent)
        # Assert
        assert found


class TestReviewProcessAlignment:
    @pytest.mark.parametrize("twin", TWINS, ids=TWIN_IDS)
    def test_labels_comments_per_conventional_comments_and_still_reads_the_older_prefix(self, twin):
        # Arrange
        skill_md = read("skills", twin["skill"], "SKILL.md")
        labels = [
            "`issue (blocking, critical):`",
            "`issue (blocking, major):`",
            "`issue (blocking, minor):`",
            "`question:`",
            "`nitpick (non-blocking):`",
            "older `[<severity>]` prefix keeps that severity",
        ]
        # Act
        missing = [label for label in labels if label not in skill_md]
        # Assert
        assert missing == []

    @pytest.mark.parametrize("twin", TWINS, ids=TWIN_IDS)
    def test_invokes_the_fix_skill_only_when_self_is_the_author(self, twin):
        # Arrange
        skill_md = read("skills", twin["skill"], "SKILL.md")
        # Act
        found = matches(r"8g\. .*With ids, Self is the (PR|MR) author, and the local checkout", skill_md)
        # Assert
        assert found

    @pytest.mark.parametrize("twin", TWINS, ids=TWIN_IDS)
    def test_reads_the_owner_list_at_the_base_and_reports_size_and_owners_without_gating(self, twin):
        # Arrange
        analyze = read("skills", twin["skill"], "references", "analyze.md")
        skill_md = read("skills", twin["skill"], "SKILL.md")
        # Act
        results = [
            matches(r"## Size and owners\n\nBoth are reported .*; neither changes the verdict\.", analyze),
            matches(r"Owner list: .*`docs/review-owners\.md` that exists, read .* never at the head", analyze),
            matches(r"^Size: <n> changed lines .*\nOwners: ", skill_md, re.MULTILINE),
        ]
        # Assert
        assert results == [True, True, True]

    @pytest.mark.parametrize("twin", TWINS, ids=TWIN_IDS)
    def test_releases_nits_only_after_an_approval_or_a_finished_nit_pass(self, twin):
        # Arrange
        skill_md = read("skills", twin["skill"], "SKILL.md")
        rule = r"9c\. \*\*Release nits\.\*\* After an approval, or a nit pass whose Output has `Result: done`"
        # Act
        found = matches(rule, skill_md)
        # Assert
        assert found

    def test_gitlab_never_approves_an_own_mr(self):
        # Arrange
        analyze = read("skills", "review-gitlab-merge-request", "references", "analyze.md")
        post = read("skills", "review-gitlab-merge-request", "references", "post.md")
        # Act
        results = [
            "| Own MR (the approver is never the author);" in analyze,
            "`approve` is never called, and an own approval already present is removed" in post,
        ]
        # Assert
        assert results == [True, True]
