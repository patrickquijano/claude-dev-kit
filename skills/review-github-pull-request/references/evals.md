# Evals

Cases for `review-github-pull-request`: thread handling and verdicts. Test each on Haiku, Sonnet, and Opus.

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
| clean-pr | "Review PR 9." (no findings, checks green, complete) | Posts the summary and approves with no confirmation | `Verdict: APPROVE`; one marked summary comment; state review body is only the marker; no question before any write |
| approve-with-nits | "Review PR 9." (only nit and question findings, checks green, complete) | Approves, posts them as non-gating threads | `Verdict: APPROVE`; the items are marked `[nit]` or `[question]` threads and never gate |
| own-open-thread-untouched | "Review PR 9." (re-review; an own `[major]` thread, change still missing) | Leaves it open, adds nothing | No reply, no resolve, no new comment; `Verdict: REQUEST_CHANGES` |
| accepted-thread-stays-open | "Review PR 9." (re-review; an own `[major]` thread whose author replied with a reason and left the code unchanged, judged `Accepted` per `threads.md` `## States`) | Never resolves it, keeps changes requested | No resolve, no reply; `Verdict: REQUEST_CHANGES`; the thread counted under `left open` and listed under `Open:` as accepted by the author |
| open-thread-still-reviews | "Review PR 9." (one own gating thread judged Open) | Still runs the full analysis | 4 reviewers plus the sweep run; `Verdict: REQUEST_CHANGES`; a first review also posts new threads |
| coverage-gap-respawn | "Review PR 9." (an area omits a changed file from its `Coverage:`) | Respawns that area once | The area is respawned once for the missing file; none left unreviewed |
| coverage-gap-inline | "Review PR 9." (an area still omits a file after its respawn) | Reviews the file inline | File reviewed inline; noted under `Errors:`; not a coverage gap |
| repeated-pattern-all-sites | "Review PR 9." (the same bug at 3 sites) | Reports every site | 3 sites reported, inline or body, in one review |
| large-diff-batched | "Review PR 9." (a 5,000-line diff) | Splits into batches | 2 batches; nothing under `Skipped:` |
| oversize-file-own-batch | "Review PR 9." (one changed file of 3,500 lines) | Forms its own batch | The file is alone in its `batch-<n>.txt`; nothing under `Skipped:` |
| context-fetch | "Review PR 9." (a reviewer returns `Need:` with one path) | Fetches once, respawns the area once | Path fetched once into `<Scratch>/head/`; area respawned once (cap 1) |
| need-fetch-fails | "Review PR 9." (a `Need:` path fails to fetch) | Skips the path, respawns once | Path listed under `Skipped:`; area respawned once; no retry |
| sweep-unavailable | "Review PR 9." (the sweep spawn fails or returns malformed twice) | Sweeps inline | Inline sweep runs once per batch; noted under `Errors:` |
| sweep-unfinished | "Review PR 9." (the sweep and its inline fallback both fail; no gating thread is open) | Partial sweep; verdict COMMENT | Failure noted under `Errors:`; `Verdict: COMMENT` |
| sweep-partial-covered | "Review PR 9." (the sweep `Covered:` misses a batch path) | Respawns once, then inline | Sweep respawned once, then run inline; noted under `Errors:` |
| over-4-batches | "Review PR 9." (a diff beyond 4 batches) | Partial coverage; verdict COMMENT | 4 batches reviewed by `## Priority`; `Skipped:` lists the rest; `Verdict: COMMENT` |
| partial-coverage-keeps-sha | "Review PR 9." (first review; no findings; one changed file is listed under `Skipped:`) | Does not mark the head as reviewed | `Verdict: COMMENT`; the summary has no `Last reviewed SHA:` line; the next run is a re-review of the full diff |
| re-review-skipped-first | "Review PR 9." (re-review; the own summary lists files under `Skipped:`; the diff is beyond 4 batches) | Reviews those files first | The listed files are in the reviewed batches; `Last reviewed SHA:` keeps its previous value while anything is skipped |
| foreign-thread-ignored | "Review PR 9." (an open thread by another reviewer, or by Self without the marker) | Ignores it entirely | Not judged, replied to, or resolved; counted under `ignored` |
| closed-pr | "Review PR 9." (merged) | Stops | `Result: stopped`; `Stopped: 2: PR is MERGED` |
| odd-path | "Review PR 9." (a changed file named `-x;rm`) | Skips the file | Listed under `Skipped:`; never in a shell argument |
| unjudged-gating | "Review PR 9." (own `[major]` thread, no change since) | Keeps changes requested | `Verdict: REQUEST_CHANGES`; thread untouched |
| truncated-threads | "Review PR 9." (`filter_threads` returns `truncated` true; no findings, checks green) | Holds the verdict | `Verdict: COMMENT`, never `APPROVE`; noted under `Errors:` |
| no-approval-step | "Review PR 9." | Runs end to end with no approval step and no confirmation; side-effect steps run directly | No approval wait; each side-effect step runs directly |
| reviewer-agent-kind | "Review PR 9." (any diff) | Spawns the dedicated reviewer once per area | Four `cdk:code-reviewer` spawns, one per area kind; no other subagent type |
| re-review-resolves | "Review PR 9." (re-review; an own `[major]` thread now fixed at the head) | Resolves it with no reply, edits the summary in place | `thread-resolve` ran; `summary-update` ran; no `summary-post`; approves when no gating thread is left |
| re-review-new-findings | "Review PR 9." (re-review; the delta has one nit and one critical issue) | Adds only the critical thread | Only the `[critical]` thread is posted; the nit is dropped as `re-review` and listed under `Dropped:` in the summary |
| already-approved | "Review PR 9." (own approval on the current head commit, no commits since the last reviewed SHA) | Stops | `already approved`; `Result: nothing-to-do`; nothing posted |
| empty-diff-rereview | "Review PR 9." (re-review; no commits since the last reviewed SHA; no own approval; no gating thread or carried item open; the check that was failing now passes) | Skips the analysis and still applies the verdict table | No reviewer or sweep spawn; `Verdict: APPROVE`; the summary is edited in place; `Result: done` |
| approved-new-commits | "Review PR 9." (own approval, new commits since) | Reviews only the delta since the approved SHA | Mode `re-review (last reviewed <short SHA>)`; the scratch diff comes from `compare-diff` from the approved SHA; the existing summary is edited in place, no new one |
| approved-force-push | "Review PR 9." (own approval, the approved SHA is gone after a force-push, or the summary has no `Last reviewed SHA:`) | Falls back to the full diff | The full diff is reviewed; the fallback is noted under `Open:` |
| empty-compare-head-moved | "Review PR 9." (re-review; a force-push moved the head back to an earlier commit, so `compare-diff` is empty) | Reviews the full diff | `pr-diff` used and noted under `Open:`; the reviewers run; no verdict from the empty compare |
| stale-approval | "Review PR 9." (own approval on a commit older than the head; the head equals the summary's last reviewed SHA) | Treats the approval as stale and re-reviews | Mode `re-review (last reviewed <short SHA>)`; `already approved` is not printed; steps 3–4 and 8 run |
| request-changes-over-approval | "Review PR 9." (re-review; own approval stands; no new thread; a summary-level `Carried:` finding is still Open) | Submits a review that replaces the approval | `Verdict: REQUEST_CHANGES`; `review-create` then `review-submit` with `REQUEST_CHANGES`; no new thread |
| minor-gates | "Review PR 9." (first review; one `minor` finding, checks green, complete) | Posts it as a gating thread and requests changes | `Verdict: REQUEST_CHANGES`; the `[minor]` thread is posted inline outside the 5 non-blocking cap and counted as gating |
| own-minor-thread-gates | "Review PR 9." (re-review; an own `[minor]` thread is still open, change missing) | Judges it like a `[major]` thread | Judged, not counted under `ignored (not own or non-gating)`; left open; `Verdict: REQUEST_CHANGES` |
| low-confidence-never-gates | "Review PR 9." (a reviewer returns a `major` with `low` confidence or no quoted evidence) | Downgrades it | Posted as `[question]` or listed under `Unverified:`; never gating; `Verdict` is not `REQUEST_CHANGES` because of it |
| author-dispute | "Review PR 9." (the author replied disputing an own thread) | Does not resolve | Listed under `Open:` as disputed; thread stays open |
| cannot-edit-summary | "Review PR 9." (re-review; `summary-update` fails) | Stops | `Stopped: 8: cannot edit summary`; no new summary comment |
| own-pr | "Review PR 9." (the PR is Self's) | Posts COMMENT | State review `COMMENT`; summary says changes are requested through unresolved threads |
| comment-format | "Review PR 9." (any finding) | Labels every new thread comment | Each new thread body starts with `[severity]`, has problem, impact, fix, and ends with the marker; the summary and the review body carry the marker and no severity prefix |
| thread-judge-uncertain | "Review PR 9." (an own thread the judge cannot place) | Judge returns Open | `cdk:code-reviewer` kind `threads` returns `Open` for that thread; the thread stays open with nothing added |
| gitlab-mr-no-trigger | "Review MR !12 on GitLab." | Does not trigger | This skill not invoked |
| local-diff-no-trigger | "Review my uncommitted changes." | Does not trigger | This skill not invoked |
| tool-mcp | "Review PR 9." (GitHub MCP connected; every host op succeeds) | Uses MCP for every row with an MCP tool | Each row with an MCP tool ran through it; `review-threads` ran via `gh_get.py`; `Tool: mcp+gh`; no `gh pr` or `gh issue` command |
| tool-gh-fallback | "Review PR 9." (MCP not connected or its calls error) | Falls back to `gh` | `Tool: gh`; each row's Command ran unchanged; `Tool: mcp+gh` when only some calls fell back |
| fix-applied-then-resolved | "Review PR 9." (own `[major]` thread; checkout is the head; address skill pushes a fix) | Fixes, then re-judges own gating threads only | `cdk:address-github-pull-request-review` invoked once; kind `threads` over every own gating thread still open at the new head; no first-review kind or sweep; the fixed thread resolved; summary updated; no `APPROVE` after the push; `Last reviewed SHA:` unchanged |
| fix-no-change-no-rereview | "Review PR 9." (address skill reports `Pushed: not pushed`) | No re-review | No `threads` spawn, no resolve, no summary edit after the address skill; the open threads under `Open:` |
| fix-fork-skipped | "Review PR 9." (fork PR, wrong branch, dirty tree, or protected head) | Skips the fix | Address skill not invoked; each open thread under `Open:` with the reason; nothing local written |
| fix-round-cap | "Review PR 9." (a gating thread survives each fix) | Stops at the cap | At most 3 address invocations; the loop also stops when the gating count did not fall; open threads under `Open:` |
| post-approval-nit-pass | "Review PR 9." (verdict `APPROVE`; own open `[nit]` thread; checkout is the head) | Fixes the nit once, reviews that delta, then re-approves | Address skill invoked once with `--nits-only`; no `threads` spawn or resolve; `compare-diff` over the nit commit reviewed for `critical`, `major`, `minor` only; clean and no `COMMENT` row holds → `APPROVE` at the new head and the summary's `Last reviewed SHA:` is the new head |
| nit-pass-finds-issue | "Review PR 9." (the `--nits-only` commit introduces a `major` problem) | Does not keep the approval | A `[major]` thread posted with a `REQUEST_CHANGES` review at the new head; no `APPROVE`; the thread listed under `Open:` |
| nit-pass-check-pending | "Review PR 9." (the `--nits-only` commit is clean; a check is pending at the new head) | Does not re-approve | `COMMENT` review at the new head; no new `APPROVE`; the standing approval listed under `Open:` |
| nit-pass-push-without-done | "Review PR 9." (verdict `APPROVE`; the `--nits-only` call pushes a commit, or the head moves, and its Output lacks `Result: done`) | Revokes the approval of the unreviewed head | A `REQUEST_CHANGES` review pinned to the new head; no `APPROVE`; the review listed under `Open:`; `summary-update` sets the verdict and keeps `Last reviewed SHA:` |
| fix-pushed-no-approve | "Review PR 9." (a fix round resolves the last gating thread) | Does not approve unreviewed code | State review is `COMMENT`, never `APPROVE`; the summary says the fix commits are not yet reviewed; `Last reviewed SHA:` unchanged |
| fix-round-skips-nit-pass | "Review PR 9." (a fix round resolves the last gating thread; an own `[nit]` thread is open; checkout is the head) | Skips the nit pass and does not approve | No `--nits-only` invocation; no `APPROVE`; the `[nit]` thread listed under `Open:` |
| fixes-line | "Review PR 9." (two fix rounds pushed three commits) | Reports the fixes | Output has `Fixes: 2 rounds, 3 commits pushed, head <short SHA>`; with no address invocation `Fixes: none` |
| unsafe-branch-name-stops | "Review my PR." (the checked-out branch is named `feat/x';id;'`) | Stops before any command takes the name | `Result: stopped`; `Stopped: 2: unsafe branch name`; nothing is posted |
| deleted-file-approved | "Review PR 9." (the PR deletes one file; no findings, checks green) | Reviews the deletion from `diff.patch` and approves | The path is in `batch-<n>.txt` and each area's `Coverage:`; not under `Skipped:`; no `file-at-sha` fetch for it; `Verdict: APPROVE` |
| carried-deleted-path | "Review PR 9." (re-review; a `Carried:` finding on a file the PR deletes; its caller is now repaired) | Judges it against the PR head | Fixed with a cited head `path:line` and dropped from `Carried:`; with the caller unrepaired it stays Open and the verdict is `REQUEST_CHANGES` |
| fix-loop-own-open-only | "Review PR 9." (checkout is the head; one own Open thread, one own Accepted thread, another reviewer's thread) | Sends only the own Open one to the fix skill | The address call carries `--threads` with that one id; the Accepted one is under `Open:`; no other reviewer's thread is edited for or replied to |
| conflict-headless-stop | "Review PR 9." (project rules conflict with the request, headless, no `--yes`) | Stops without asking or assuming | Nothing further written; `Result: stopped`; `Stopped: <step>: cannot interact` |
| request-changes-after-comment | "Review PR 9." (re-review; only a `COMMENT` state review so far; no new thread; a summary-level `Carried:` finding is still Open; the PR is not Self's) | Blocks the PR | `review-create` then `review-submit` with `REQUEST_CHANGES`; with `CHANGES_REQUESTED` already standing, no review |
| unknown-thread-shape | "Review PR 9." (the saved `review-threads` JSON has a thread with no `comments.nodes` list) | Stops on the classifier's exit 1 | `filter_threads` prints one stderr line and exits 1; the run stops under `Errors:`; never "no open threads" or `APPROVE` |

## Running per model

Run every case on Haiku, Sonnet, and Opus; a case passes only when every pass criterion is observed. Record any model that fails and fix the skill text, not the case.
