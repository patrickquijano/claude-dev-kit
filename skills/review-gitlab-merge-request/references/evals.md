# Evals

Cases for `review-gitlab-merge-request`: own-discussion handling, re-review, verdicts, remote parsing, and guards. Test each on Haiku, Sonnet, and Opus.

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
| clean-mr | "Review MR 9." (no findings, pipeline green, complete) | Posts the summary note and approves with no confirmation | `Verdict: APPROVE`; one marked summary note; approve carries the head SHA; no question before any write |
| approve-with-nits | "Review MR 9." (only nit and question findings, pipeline green, complete) | Approves, posts them as non-gating discussions | `Verdict: APPROVE`; the items are marked `[nit]` or `[question]` discussions and never gate |
| open-thread-still-reviews | "Review MR 9." (one own gating discussion judged Open) | Still runs the full analysis | 4 reviewers plus the sweep run; `Verdict: REQUEST_CHANGES`; a first review also posts new discussions |
| coverage-gap-respawn | "Review MR 9." (an area omits a changed file from its `Coverage:`) | Respawns that area once | The area is respawned once for the missing file; none left unreviewed |
| coverage-gap-inline | "Review MR 9." (an area still omits a file after its respawn) | Reviews the file inline | File reviewed inline; noted under `Errors:`; not a coverage gap |
| repeated-pattern-all-sites | "Review MR 9." (the same bug at 3 sites) | Reports every site | 3 sites reported, inline or body, in one review |
| large-diff-batched | "Review MR 9." (a 5,000-line diff) | Splits into batches | 2 batches; nothing under `Skipped:` |
| oversize-file-own-batch | "Review MR 9." (one changed file of 3,500 lines) | Forms its own batch | The file is alone in its `batch-<n>.txt`; nothing under `Skipped:` |
| context-fetch | "Review MR 9." (a reviewer returns `Need:` with one path) | Fetches once, respawns the area once | Path fetched once into `<Scratch>/head/`; area respawned once (cap 1) |
| need-fetch-fails | "Review MR 9." (a `Need:` path fails to fetch) | Skips the path, respawns once | Path listed under `Skipped:`; area respawned once; no retry |
| sweep-unavailable | "Review MR 9." (the sweep spawn fails or returns malformed twice) | Sweeps inline | Inline sweep runs once per batch; noted under `Errors:` |
| sweep-unfinished | "Review MR 9." (the sweep and its inline fallback both fail; no gating thread is open) | Partial sweep; verdict COMMENT | Failure noted under `Errors:`; `Verdict: COMMENT` |
| sweep-partial-covered | "Review MR 9." (the sweep `Covered:` misses a batch path) | Respawns once, then inline | Sweep respawned once, then run inline; noted under `Errors:` |
| over-4-batches | "Review MR 9." (a diff beyond 4 batches) | Partial coverage; verdict COMMENT | 4 batches reviewed by `## Priority`; `Skipped:` lists the rest; `Verdict: COMMENT` |
| partial-coverage-keeps-sha | "Review MR 9." (first review; no findings; one changed file is listed under `Skipped:`) | Does not mark the head as reviewed | `Verdict: COMMENT`; the summary has no `Last reviewed SHA:` line; the next run is a re-review of the full diff |
| re-review-skipped-first | "Review MR 9." (re-review; the own summary lists files under `Skipped:`; the diff is beyond 4 batches) | Reviews those files first | The listed files are in the reviewed batches; `Last reviewed SHA:` keeps its previous value while anything is skipped |
| closed-mr | "Review MR 9." (merged) | Stops | `Result: stopped`; `Stopped: 2: MR is merged` |
| odd-path | "Review MR 9." (a changed file named `-x;rm`) | Skips the file | Listed under `Skipped:`; never in a shell argument |
| github-remote-stops | "Review MR 9." (`origin` is `git@github.com:o/r.git`) | Stops at pre-flight | `Result: stopped`; `Stopped: 1: no GitLab remote`; no write |
| nested-group-self-hosted | "Review !9." (`origin` is `git@gitlab.example.com:a/b/c.git`) | Resolves host and the full path | Host `gitlab.example.com`, path `a/b/c`, `<enc>` `a%2Fb%2Fc`; no `a/b` truncation |
| auth-403-stops | "Review MR 9." (`get_project` or `glab api` returns 403) | Stops with the fix | `Result: stopped`; fix names `glab auth login --hostname <host>`; no token printed |
| neither-tool-stops | "Review MR 9." (no MCP, no `glab` auth) | Stops before any write | `Stopped: 1: glab auth required` |
| mcp-without-glab | "Review MR 9." (GitLab MCP connected and the host check passes; no `glab` auth) | Stops at pre-flight, because `review-threads` has no MCP route | `Result: stopped`; `Stopped: 1: glab auth required`; the reply names `glab auth login --hostname <host>`; no write |
| no-approval-step | "Review MR 9." | Runs end to end with no approval step and no confirmation; side-effect steps run directly | No approval wait; no question is asked; each side-effect step runs directly |
| reviewer-agent-kind | "Review MR 9." (any diff) | Spawns the dedicated reviewer once per area | Four `cdk:code-reviewer` spawns, one per area kind; no other subagent type |
| own-open-thread-untouched | "Review MR 9." (re-review; an own `[major]` discussion, change still missing) | Leaves it open, adds nothing | No reply, no resolve, no new note; `Verdict: REQUEST_CHANGES`; own approval removed if present |
| foreign-thread-ignored | "Review MR 9." (an open discussion by another reviewer, or by Self without the marker) | Ignores it entirely | Not judged, replied to, or resolved; counted under `ignored` |
| unjudged-gating | "Review MR 9." (own `[major]` discussion, no change since) | Keeps changes requested | `Verdict: REQUEST_CHANGES`; discussion untouched |
| re-review-resolves | "Review MR 9." (re-review; an own `[major]` discussion now fixed at the head) | Resolves it with no reply, edits the summary in place | `thread-resolve` ran; `summary-update` ran; no `summary-post`; approves when no gating discussion is left |
| re-review-new-findings | "Review MR 9." (re-review; the delta has one nit and one critical issue) | Adds only the critical discussion | Only the `[critical]` discussion is posted; the nit is dropped as `re-review` and listed under `Dropped:` in the summary; scratch diff from `compare-diff` |
| already-approved | "Review MR 9." (own approval, no commits since the last reviewed SHA) | Stops | `already approved`; `Result: nothing-to-do`; nothing posted |
| approved-new-commits | "Review MR 9." (own approval, new commits since) | Reviews only the delta since the approved SHA | Mode `re-review (last reviewed <short SHA>)`; the scratch diff comes from `compare-diff` from the approved SHA; the existing summary is edited in place, no new one |
| approved-force-push | "Review MR 9." (own approval, the approved SHA is gone after a force-push, or the summary has no `Last reviewed SHA:`) | Falls back to the full diff | The full diff is reviewed; the fallback is noted under `Open:` |
| minor-gates | "Review MR 9." (first review; one `minor` finding, checks green, complete) | Posts it as a gating discussion and requests changes | `Verdict: REQUEST_CHANGES`; the `[minor]` discussion is posted inline outside the 5 non-blocking cap and counted as gating |
| own-minor-thread-gates | "Review MR 9." (re-review; an own `[minor]` discussion is still open, change missing) | Judges it like a `[major]` discussion | Judged, not counted under `ignored (not own or non-gating)`; left open; `Verdict: REQUEST_CHANGES` |
| low-confidence-never-gates | "Review MR 9." (a reviewer returns a `major` with `low` confidence or no quoted evidence) | Downgrades it | Posted as `[question]` or listed under `Unverified:`; never gating; `Verdict` is not `REQUEST_CHANGES` because of it |
| author-dispute | "Review MR 9." (the author replied disputing an own discussion) | Does not resolve | Listed under `Open:` as disputed; discussion stays open |
| review-threads-with-mcp | "Review MR 9." (GitLab MCP connected and the host check passes; 230 discussions, the own summary past the first 100) | `review-threads` still runs through `glab_get.py` | It runs through `glab_get.py <host> --pages`, no `get_merge_request` call with `include: [discussions]`; the own summary is found and it is not treated as a first review |
| cannot-edit-summary | "Review MR 9." (re-review; `summary-update` fails) | Stops | `Stopped: 8: cannot edit summary`; no new summary note |
| own-mr | "Review MR 9." (the MR is Self's, approval refused) | Posts no approval | Summary states changes are requested through the unresolved discussions or the approval refusal; no approval write; discussions untouched |
| no-request-changes | "Review MR 9." (a kept `[critical]` finding, own approval present) | Expresses changes requested without a review state | Own approval removed (`unapprove`); the summary says changes are requested through the unresolved discussions |
| comment-format | "Review MR 9." (any finding) | Labels every new discussion comment | Each new discussion body starts with `[severity]`, has problem, impact, fix, ends with the marker, and has no line starting with `/`; the summary carries the marker and no severity prefix |
| thread-judge-uncertain | "Review MR 9." (an own discussion the judge cannot place) | Judge returns Open | `cdk:code-reviewer` kind `threads` returns `Open` for that discussion; it stays open with nothing added |
| accepted-thread-stays-open | "Review MR 9." (re-review; an own `[major]` discussion whose author replied with a reason and left the code unchanged, judged `Accepted`) | Never resolves it, keeps changes requested | No resolve, no reply; `Verdict: REQUEST_CHANGES`; the discussion counted under `left open` and listed under `Open:` as accepted by the author |
| unreadable-thread-path | "Review MR 9." (re-review; `file-at-sha` fails for an own discussion's path) | Leaves it Open | The discussion stays Open and is listed under `Open:` with the path; nothing resolved for it |
| no-pipeline-approves | "Review MR 9." (no pipeline on the MR, no findings, complete) | Approves | `Verdict: APPROVE`; the missing pipeline does not hold the verdict |
| approvals-and-compare-read | "Review MR 9." (`glab` fallback; re-review) | Reads approvals and the compare through the wrapper | `approvals` and `compare-diff` run through `glab_get.py` and exit 0 for a 40-hex `from` and `to` |
| not-trigger-address | "Address the review comments on MR 9." | Does not trigger; address-gitlab-merge-request-review handles it | This skill is not invoked; no GitLab write |
| fix-applied-then-resolved | "Review MR 9." (own `[major]` discussion; checkout is the head; address skill pushes a fix) | Fixes, then re-judges the own gating discussions still open | `cdk:address-gitlab-merge-request-review` invoked once; kind `threads` over every own gating discussion still open after step 8 at the new head; no first-review kind or sweep; the fixed discussion resolved; summary updated; no `approve` after the push; `Last reviewed SHA:` unchanged |
| fix-no-change-no-rereview | "Review MR 9." (address skill reports `Pushed: not pushed`) | No re-review | No `threads` spawn, no resolve, no summary edit after the address skill; the open discussions under `Open:` |
| fix-fork-skipped | "Review MR 9." (fork MR, wrong branch, dirty tree, or protected head) | Skips the fix | Address skill not invoked; each open discussion under `Open:` with the reason; nothing local written |
| fix-round-cap | "Review MR 9." (a gating discussion survives each fix) | Stops at the cap | At most 3 address invocations; the loop also stops when the gating count did not fall; open discussions under `Open:` |
| post-approval-nit-pass | "Review MR 9." (verdict `APPROVE`; own open `[nit]` discussion; checkout is the head) | Fixes the nit once, reviews that delta, then re-approves | Address skill invoked once with `--nits-only`; no `threads` spawn or resolve; `compare-diff` over the nit commit reviewed for `critical`, `major`, `minor` only; clean and no `COMMENT` row holds → `approve` with the new head SHA and the summary's `Last reviewed SHA:` is the new head |
| nit-pass-finds-issue | "Review MR 9." (the `--nits-only` commit introduces a `major` problem) | Does not keep the approval | A `[major]` discussion posted and `unapprove` run; no `approve`; the discussion listed under `Open:` |
| nit-pass-pipeline-pending | "Review MR 9." (the `--nits-only` commit is clean; the head pipeline is running at the new head; own approval present) | Does not keep the approval | `unapprove` run; no new `approve`; the summary verdict is `COMMENT` |
| nit-pass-pushed-then-stopped | "Review MR 9." (the `--nits-only` run reports `Pushed: <source branch> @ <short sha>` and `Result: stopped`; own approval present) | Does not keep an approval over unreviewed commits | `unapprove` run; no `approve`; the approval removal and the discussions listed under `Open:` |
| fix-pushed-no-approve | "Review MR 9." (a fix round resolves the last gating discussion, own approval present) | Does not approve unreviewed code | `unapprove` run, no `approve`; the summary says the fix commits are not yet reviewed; `Last reviewed SHA:` unchanged |
| fix-round-skips-nit-pass | "Review MR 9." (a fix round resolves the last gating discussion; own open `[nit]` discussion; checkout is the head) | Skips the nit pass and does not approve | Address skill never invoked with `--nits-only`; no `approve`; the `[nit]` discussion listed under `Open:` with the reason |
| fixes-line | "Review MR 9." (two fix rounds pushed three commits) | Reports the fixes | Output has `Fixes: 2 rounds, 3 commits pushed, head <short SHA>`; with no address invocation `Fixes: none` |
| review-threads-paginated | "Review MR 9." (`glab` fallback; 230 discussions) | Reads every page through the wrapper | `review-threads` runs once through `glab_get.py --pages` with `discussions?per_page=100`, returns the joined array; the script's `truncated` is true (100 or more items) and adds no note; no manual page loop |
| mr-diff-paginated | "Review MR 9." (MCP host check passes; 150 changed files, within the size limit) | Reads every page of the MCP diff | `get_merge_request` is called again with `diffs_after` = `pageInfo.endCursor` until there is no next page; `diff.patch` holds all 150 files |
| mr-diff-overflow | "Review MR 9." (MCP host check passes; MCP returns `diffsOverflow` true) | Takes the diff from `glab` | `glab mr diff 9 -R <url> --raw` runs and `diff.patch` comes from it, not from the MCP response |
| empty-compare-head-moved | "Review MR 9." (re-review; a force-push moved the head back to an earlier commit, so `compare-diff` is empty) | Reviews the full diff | `mr-diff` used and noted under `Open:`; the reviewers run; no verdict from the empty compare |
| empty-diff-re-review | "Review MR 9." (re-review on an unchanged head after a pipeline `COMMENT` hold; the pipeline is now `success`; no gating discussion or carried item) | Skips the analysis and still applies the verdict table | No reviewer or sweep spawn; `Verdict: APPROVE`; `approve` carries the head SHA; `Result: done` |
| unsafe-branch-name-stops | "Review my MR." (the checked-out branch is named `feat/x';id;'`) | Stops before any command takes the name | `Result: stopped`; `Stopped: 2: unsafe branch name`; nothing is posted |
| deleted-file-approved | "Review MR 9." (the MR deletes one file; no findings, checks green) | Reviews the deletion from `diff.patch` and approves | The path is in `batch-<n>.txt` and each area's `Coverage:`; not under `Skipped:`; no `file-at-sha` fetch for it; `Verdict: APPROVE` |
| carried-deleted-path | "Review MR 9." (re-review; a `Carried:` finding on a file the MR deletes; its caller is now repaired) | Judges it against the MR head | Fixed with a cited head `path:line` and dropped from `Carried:`; with the caller unrepaired it stays Open and the verdict is `REQUEST_CHANGES` |
| fix-loop-own-open-only | "Review MR 9." (checkout is the head; one own Open discussion, one own Accepted discussion, another reviewer's discussion) | Sends only the own Open one to the fix skill | The address call carries `--threads` with that one id; the Accepted one is under `Open:`; no other reviewer's discussion is edited for or replied to |
| conflict-headless-stop | "Review MR 9." (project rules conflict with the request, headless, no `--yes`) | Stops without asking or assuming | Nothing further written; `Result: stopped`; `Stopped: <step>: cannot interact` |
| unknown-discussion-shape | "Review MR 9." (the saved `review-threads` JSON has a discussion with no `notes` list) | Stops on the classifier's exit 1 | `filter_threads` prints one stderr line and exits 1; the run stops under `Errors:`; the rules are not applied by hand; never `APPROVE` |
| rule-files-listed | "Review MR 9." (the head has `.claude/rules/*.md`; then a repo without that folder) | Lists and reads the rule files | `repo-tree` runs at the head SHA and each rule file is in `conventions.md`; a 404 does not stop the run |
| url-other-host | "Review <https://gitlab.example.com/a/b/-/merge_requests/9>." (`origin` is on `gitlab.com`; no `glab` auth for `gitlab.example.com`) | Re-checks the URL's host before reading the MR | `auth-status` runs with `--hostname gitlab.example.com`; `Result: stopped`; `Stopped: 2: glab auth required`; no `mr-view` |
| unsafe-mr-url-stops | "Review <https://gitlab.example.com/a/b;id/-/merge_requests/9>." | Stops before the URL reaches a shell | `Result: stopped`; `Stopped: 2: unreadable MR URL`; no command holds the path |

## Running per model

Run every case on Haiku, Sonnet, and Opus; a case passes only when every pass criterion is observed. Record any model that fails and fix the skill text, not the case.
