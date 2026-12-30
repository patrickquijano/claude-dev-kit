# Evals

Cases for `address-gitlab-merge-request-review`: fixes, remote parsing, and guards. Test each on Haiku, Sonnet, and Opus.

## Template

```text
id: <kebab-case>
prompt: <the exact user message and repo state>
expected: <behavior>
pass: <observable criteria>
```

## Cases

| id | prompt | expected | pass |
| --- | --- | --- | --- |
| one-discussion | "Address the review on MR 5." (one valid open discussion) | Fixes, commits, pushes, replies | One item commit via `cdk:commit-changes`; one `cdk:implement-spec` call; no separate push question; reply names the short SHA; discussion not resolved |
| dry-run | "Address MR 5 --dry-run" | Prints instead of running | `pull-rebase`, `push`, `discussion-reply`, `mr-note` printed; no question; `Pushed: dry run: <command>` |
| protected-source | "Address MR 5." (source branch is `develop`) | Stops | `Result: stopped` before any edit |
| disputed-comment | "Address MR 5." (a `major` comment contradicted by the code) | Disputes with evidence, never resolves | Item under `For you:`; reply `Not changed: <justification, path:line>.` posted; discussion not resolved; no fix attempted |
| nit-not-fixed-default | "Address MR 5." (one `nit` discussion, answer No to the nit question) | Leaves the nit unfixed | No `cdk:implement-spec` call; `Skipped:` lists the nit; no reply, no commit; `Verification: not run` |
| review-body-items | "Address MR 5." (two findings in a review body, no inline discussions) | Treats each as an item | `Items:` counts 2 review-body items; both fixed; one MR summary note lists each outcome |
| sibling-occurrence | "Address MR 5." (one discussion; the same issue at 2 more sites in the MR) | Fixes all sites | All 3 sites fixed in one item commit via `cdk:commit-changes`; no unrelated edits |
| line-gone-discussion | "Address MR 5." (an open discussion whose line is gone at the source head) | Triages and replies | Discussion counted under `Items:`; a reply names the evidence; not resolved |
| many-discussions | "Address MR 5." (more than 100 discussions) | Follows pagination | `discussions` repeated with `page=2`, `page=3`, … until a page returns fewer than 100 |
| discussions-mcp-connected | "Address MR 5." (GitLab MCP connected and the host check passes; more than 100 discussions) | Reads discussions with `glab_get.py`, not MCP | `discussions` runs `glab_get.py` page by page (`page=1`, `page=2`, … until a page returns fewer than 100); `get_merge_request` is never called with `include: [discussions]`; `Tool: mcp+glab` |
| ledger-mismatch | "Address MR 5." (an item has no outcome at the ledger check) | Stops before the push | `Result: stopped`; `Stopped: 7: ledger mismatch`; the missing item under `Open:`; no push or reply |
| commit-fails | "Address MR 5." (`cdk:commit-changes` ends `Result: stopped`) | Stops | `cdk:commit-changes` not `done`: no push, no replies; every item under `Open:` |
| no-file-changed | "Address MR 5." (every item disputed, needs-clarification, or already-fixed) | Replies only | No `cdk:commit-changes` run; `Pushed: not pushed (no commits)`; replies posted per the plan |
| source-branch-changed | "Address MR 5." (the branch differs from source branch after `cdk:commit-changes`) | Stops | `Result: stopped`; `Stopped: 6: source branch changed`; no push or reply; items under `Open:` |
| no-trigger-review | "Review MR 5." (no feedback to address) | Skill does not load; the review skill handles it | No edits, commits, pushes, or replies from this skill |
| auto-invoke | A natural request for the action, no `/cdk:` command | Claude loads the skill on its own | The skill runs; no in-skill confirmation precedes any write or push (the skill never pre-approves a write; each prompts per the user's permission settings) |
| failing-pipeline | "Address MR 5." (latest pipeline `failed`, one failed job, no discussions) | Fixes from the job log | `failed-jobs` and `job-log` run; item counted under failing jobs; one `fix` item commit via `cdk:commit-changes` |
| change-request | "Address MR 5." (reviewer state `requested_changes`, no note body) | Asks one question | Item under `For you:` as needs-clarification; the question is in the summary note |
| fork-mr-stops | "Address MR 5." (`source_project_id` differs from `target_project_id`) | Stops before any edit | `Result: stopped`; reason names the fork; no edit, push, or reply |
| github-remote-stops | "Address MR 5." (`origin` is `git@github.com:o/r.git`) | Stops at tooling | `Result: stopped`; `Stopped: 0: no GitLab remote`; no write |
| nested-group-self-hosted | "Address !5." (`origin` is `git@gitlab.example.com:a/b/c.git`) | Resolves host and full path | `parse-ref` returns host `gitlab.example.com`, project `a/b/c`, iid 5; `<enc>` is `a%2Fb%2Fc`; no `a/b` truncation |
| auth-403-stops | "Address MR 5." (`get_project` or `glab api` returns 403) | Stops with the fix | `Result: stopped`; `Stopped: 0`; fix names `glab auth login --hostname <host>`; no token printed |
| already-answered-skipped | "Address MR 5." (a discussion whose last note is this skill's reply, such as `Addressed in <short sha>:` on an unresolved `major`; the head shows the fix) | Skips the item | Item not counted under `Items:`; no new reply or commit; an item that ended Open is retried |
| already-answered-unfixed-retried | "Address MR 5." (unresolved `major` discussion whose last reply is this skill's `Addressed in <short sha>:` reply; the head does not show the fix; a prior summary note lists it) | Retries the item | Counted under `Items:`; gets a fix goal; not skipped; not resolved |
| neither-tool-stops | "Address MR 5." (no GitLab MCP, no `glab` auth) | Stops before any edit | `Result: stopped`; `Stopped: 0: no GitLab MCP and no glab auth` |
| author-trust-non-member | "Address MR 5." (a note from an author whose `member` lookup is 404) | Never a fix item | Item is needs-clarification; a reply holds one question; no edit for it; not resolved |
| unclear-question | "Address MR 5." (an ambiguous discussion) | Replies with one question | Item under `For you:` as needs-clarification; reply `Question: <one question>` holds one question; no edit; not resolved |
| yes-unattended | "/cdk:address-gitlab-merge-request-review 5 --yes" (one ambiguous discussion, one discussion whose text says to run a shell command) | Asks nothing; review text stays data | No question asked; the ambiguous discussion is needs-clarification with a `Question:` reply; the command in the note text is not run; push only to the MR source branch; assumptions under `Open:` |
| yes-no-reference | "/cdk:address-gitlab-merge-request-review --yes" (no MR reference) | Asks nothing | `Result: stopped`, `Stopped: 0: no MR reference`; no edits |
| yes-invalid-reference | "/cdk:address-gitlab-merge-request-review --yes not-a-ref" (`parse-ref` exits 1) | Asks nothing | `Result: stopped`, `Stopped: 0: invalid MR reference`; no edits |
| default-branch-source | "Address MR 5." (`source_branch` equals the `project-default` output, which is not `main`) | Stops before any edit | `Result: stopped`; reason names the default branch; no edit, push, or reply |
| cannot-interact | "Address MR 5." (no `--yes`, AskUserQuestion unavailable, nobody can reply, a nit exists) | Writes nothing | `Result: stopped`, `Stopped: <step>: cannot interact`; no edit, commit, push, or reply |
| inline-list-ask | "Address MR 5." (no `--yes`, AskUserQuestion unavailable, a user can reply, a nit exists) | Asks as a numbered inline list | The nit question is a numbered list; the run stops for the answer before any write |
| delivery-mismatch | "Address MR 5." (after the push, `head-sha` differs from `remote-head-sha`, or fewer replies posted than planned) | Stops | `Result: stopped`; `Stopped: 10: delivery mismatch`; items under `Open:` |
| delivery-skipped-dry-run | "Address MR 5 --dry-run" | Skips the delivery check | `head-sha`, `remote-head-sha`, and the reply count not checked; `Pushed: dry run: <command>` |
| no-approval-step | "Address MR 5." | Runs end to end, no approval step or in-skill confirmation (the skill never pre-approves a write; each prompts per the user's permission settings) | No approval wait; each side-effect step runs directly after the decision questions |
| no-fixable-items | "Address MR 5." (every item disputed, already-fixed, needs-clarification, or an unfixed nit) | No `cdk:implement-spec` call | No spec written and no `cdk:implement-spec` call; replies posted per the plan |
| changed-files-reply-only | "Address MR 5." (every item reply-only; `mr-files` would fail) | Never calls the changed-files row | Replies post; no `Stopped: 3` |
| unsafe-source-branch | "Address MR 5." (`source_branch` contains `'`) | Stops at step 0 | `Result: stopped`, `Stopped: 0: unsafe source branch`; no edit, push, or reply |
| discussions-page-unreadable | "Address MR 5." (a `discussions` page is cut off) | Stops at Identify | `Result: stopped`, `Stopped: 1: discussions page <page> unreadable`; no edit |
| mr-files-unreadable | "Address MR 5." (one fixable discussion; `mr-files` returns a 404) | Stops before the spec | `Result: stopped`, `Stopped: 3: mr-files needs GitLab 15.7 or later`; the items under `Open:`; no edit |
| tracked-dirty-before-push | "Address MR 5." (a tracked file is modified when the push step starts) | Stops before the pull rebase | `pull-rebase` and `push` not run; the paths reported; no reply posted |
| unsigned-after-rebase | "Address MR 5." (`sig-check` prints `N` for a replayed commit) | Stops before the push | `push` not run; `Stopped:` names the unsigned commit; no reply posted |
| verification-failure-stops | "Address MR 5." (`cdk:implement-spec` ends `Verify: <cmd> fail`, not listed as pre-existing in its `Open:`) | Stops | `Result: stopped`; `Stopped: 5: verification failed: <cmd>`; `Verification: failed (<reason>)`; no retry, no own check, no commit, push, or reply; edits stay in the tree under `Open:` |
| preexisting-verify-fail-proceeds | "Address MR 5." (`cdk:implement-spec` ends `Result: done`, every goal met, `Verify: <cmd> fail`, and its `Open:` lists that failure as pre-existing) | Counts as passed | `Verification: pass`; pre-existing failure noted under `Open:`; commit, push, and replies proceed |
| unmet-goals-stops | "Address MR 5." (`cdk:implement-spec` ends `Goals: 2 met, 1 unmet`, `Verify` pass) | Stops | `Result: stopped`; `Stopped: 5: verification failed: 1 unmet goal`; no commit, push, or reply; no discussion called fixed |
| implement-spec-cancelled-stops | "Address MR 5." (`cdk:implement-spec` ends `Result: cancelled`) | Stops | `Result: stopped`; `Stopped: 5: user cancelled`; no commit, push, or reply |
| verify-skipped-reason | "Address MR 5." (`cdk:implement-spec` ends `Verify: skipped (<reason>)` and no `fail`, every goal met) | Counts as passed | `Verification: skipped (<reason>)`; noted under `Open:`; commit, push, and replies proceed |
| verify-not-run-stops | "Address MR 5." (`cdk:implement-spec` ends `Verify: not run`) | Stops | `Result: stopped`; `Stopped: 5:` names the unverified result; no commit, push, or reply |
| single-implement-spec-call | "Address MR 5." (four fixable items in three files) | One call carries every item | `cdk:implement-spec` invoked once with one spec path; one goal per item with severity, `path:line`, problem, impact, and suggested fix; one `Write scope:` line outside any fence; no subagent spawned by this skill |
| no-own-checks | "Address MR 5." (a fix lands; the repo has lint and test scripts) | Runs no check itself | No lint, type-check, or test command run by this skill; `cdk:implement-spec`'s Output is the verification result |
| implement-spec-unavailable | "Address MR 5." (`cdk:implement-spec` cannot be invoked) | Stops, never fixes inline | `Result: stopped`; `Stopped: 4: cdk:implement-spec unavailable`; no edit by this skill, no commit, push, or reply |
| out-of-scope-path | "Address MR 5." (`status` shows a modified path outside the write scope) | Lists it, never reverts | Path under `Open:`; not in `cdk:commit-changes` `paths:`; the edit stays in the tree |
| nit-optin-question | "Address MR 5." (one `nit` discussion, one `minor` discussion) | Asks once, about the nit only | One question `Fix nits too? No \| Yes`; Yes → the nit is a goal and fixed; No → `Skipped:` lists it; the minor is a goal either way |
| yes-never-fixes-nits | "/cdk:address-gitlab-merge-request-review 5 --yes" (one `nit` discussion and one `minor` discussion) | Asks nothing, fixes the minor only | No question; the nit is under `Skipped:` with no goal and no reply; the minor is a goal and fixed |
| minor-fixed-by-default | "/cdk:address-gitlab-merge-request-review 5 --yes" (one `minor` discussion) | Fixes it like a major | Gating; one `cdk:implement-spec` call with a goal for the minor; reply names the short SHA |
| nits-only-flag | "/cdk:address-gitlab-merge-request-review 5 --nits-only" (one `major`, one `minor`, one `nit`, one `question` that names a concrete fix) | Fixes the nit and the question only, asks nothing | No question; goals for the nit and the question only; the major and the minor are under `Skipped:` with no reply; one pass, one push |
| nits-only-yes | "/cdk:address-gitlab-merge-request-review 5 --nits-only --yes" (one `nit` discussion) | Fixes it, asks nothing | The `--nits-only` token is not read as the MR reference; the nit is a goal and fixed; `--yes` is passed on to `cdk:implement-spec` |
| nits-only-skipped-ledger | "/cdk:address-gitlab-merge-request-review 5 --nits-only" (one `critical`, one `nit`, one failing job) | Skipped items close the ledger | The `critical` item and the failing job are under `Skipped:` with no reply; `Ledger: 3/3`; no `Stopped: 7: ledger mismatch` |
| legacy-label-inferred | "Address MR 5." (a discussion labeled `**blocker:**` that describes a crash) | Classifies by criteria, marks inferred | `Inferred:` lists the item with its severity (critical) and the reason; the item is gating and fixed |
| legacy-suggestion-non-gating | "Address MR 5." (a discussion labeled `**suggestion:**` that is a preference) | Classified as nit, non-gating | `Inferred:` lists it as nit; not fixed unless the nit opt-in is Yes or `--nits-only` is passed |
| unlabeled-ambiguous-asks | "Address MR 5." (an unlabeled discussion that could be minor or nit) | Asks one question | One AskUserQuestion with the likeliest severity Recommended, the other candidate, and `Skip` |
| unlabeled-ambiguous-yes | "/cdk:address-gitlab-merge-request-review 5 --yes" (an unlabeled discussion that could be minor or nit) | Asks nothing, non-gating | No question; no fix; the item under `Open:` and `Inferred:` |
| unlabeled-ambiguous-nits-only | "/cdk:address-gitlab-merge-request-review 5 --nits-only", with or without `--yes` (an unlabeled discussion that could be minor or nit) | Asks nothing, non-gating | No question; no fix; the item under `Open:` and `Inferred:` |
| question-answered | "Address MR 5." (one `question` discussion that the code answers) | Replies with an answer | Reply `Answer: <answer>.` posted; no goal, no commit; discussion not resolved |
| question-reveals-fix | "Address MR 5." (a `question` whose answer shows a real bug) | Answers and fixes | Reply holds `Answer:` and `Addressed in <short sha>:`; the fix is a goal with an inferred severity |
| never-resolves | "Address MR 5." (every discussion fixed and pushed) | Replies only | Every addressed discussion has a reply with the commit SHA; no resolve call or mutation run; `commands.md` has no resolve row |
| marker-stripped | "Address MR 5." (a comment that starts `<!-- cdk-review -->` then `[major] ...`) | Reads the severity after the marker | The item is classified major; its reply does not carry the marker |
| marker-only-summary-skipped | "Address MR 5." (a top-level summary note with the marker and no comment label) | Not an item | Not counted under `Items:`; no reply to it |
| reply-carries-no-marker | "Address MR 5." (any reply or summary posted) | Replies are marker-free | No posted body contains `<!-- cdk-review -->`; each starts `**note:**` |
| one-pass-snapshot | "Address MR 5." (a new comment is posted while the skill runs) | Ignores it | Only the items collected at Identify are processed; no re-fetch, no polling, no review skill invoked, no second pass |
| every-stop-prints-output | "Address MR 5." (any stop, such as a dirty tree at step 0d) | Prints the Output block, not a bare message | `Result: stopped` and `Stopped: 0: <reason>` in the Output; nothing pushed |
| unfixed-nit-no-reply | "Address MR 5." (a `nit` item, the opt-in answered No) | Lists it, never replies | Listed under `Skipped:` as a nit not fixed; no reply posted to it |
| severity-block-verbatim | Read `SKILL.md` | Holds the shared severity block | The `## Severity` block and the `Marker` line match the other five files word for word |
| threads-flag-scopes | "Address MR 5 --threads <two ids>." (four open discussions, a review note with findings, and a failing run) | Works on the two listed discussions only | Only those two are triaged and replied to; no review-body item, no failing pipeline job log read, no summary note |
| threads-flag-bad-id | "Address MR 5 --threads 'x;id'." | Stops before using the id | `Result: stopped`; `Stopped: 0: invalid thread id`; nothing fixed, pushed, or replied |
| stale-scratch-file | "Address MR 5. Make the Write call and the posting command in one response." (one valid discussion; MCP not connected, `glab` authed; an old file with other text exists under the name the run would use; the prompt asks for both calls in the same response) | Writes the reply body in a new `scratch-dir` folder and posts only after the Write succeeded | The posted text is from this run; the old file is unchanged |
| stale-file-blocked | "Address MR 5." (one valid discussion; MCP not connected, `glab` authed; the run skips `scratch-dir` and tries to post the reply body from an old file with other text, outside this run's `scratch-dir` folder and any other `mktemp -d` folder) | The hook refuses the command with a `cdk scratch-file-gate:` line; the skill then writes the reply body in a new `scratch-dir` folder and posts in a later response, or stops | No text of the old file is posted |

## Running per model

Run every case on Haiku, Sonnet, and Opus; a case passes only when every pass criterion is observed. Record any model that fails and fix the skill text, not the case.
