# Post

Steps 8–10 of `SKILL.md`. Nothing is asked here; every write runs without waiting. Every posted comment and the summary carry the marker; every new thread body is `<comment label> <problem>. <impact>. <fix>.` (labels: `SKILL.md` `## Severity`) in plain English with no `Impact:` or `Fix:` label, a blank line, then the marker. The label is for threads only; the summary has none.

## Contents

- Pre-post report · Head check · Threads · Summary comment · State review · Own PR · Fix loop · Nit pass · Release nits · Errors · Report

## Pre-post report

Before any write, print the mode, the verdict, the coverage, the finding counts, the new threads, and the resolves planned. Then post without waiting; a `Skipped` file, incomplete area, incomplete sweep, or coverage gap is listed under `Open:`.

## Head check

Run `head-sha`. State not `OPEN` → `Result: stopped`, `Stopped: 8: PR is <state>`. The head differs from the reviewed SHA → redo steps 3–7 once at the new head and use it for this post; it changes again → `Result: stopped`, `Stopped: 8: head moved twice`, nothing posted.

## Threads

Right after the head check: `thread-resolve` for each own gating thread judged Fixed or Obsolete, with no reply. Open and unjudged threads get nothing added; disputed threads are listed under `Open:` and never resolved. A failing resolve → `Result: stopped`, `Stopped: 8: cannot resolve thread <id>` with the exact error; never post a replacement comment. Re-run `review-threads` once; each resolved thread must show `isResolved` true, else stop the same way.

## Summary comment

Write `<Scratch>/summary.md` with the verdict line, the `Coverage:`, `Size:`, and `Owners:` lines, counts per severity, the unresolved own gating and question threads with URLs, the `nit` items with `path:line`, summary-level findings (requirements and design first), the re-review `Dropped:` items, `Skipped:` and `Unverified:` items, a `Last reviewed SHA: <full head SHA>` line, and the marker. With partial coverage (a `Skipped` file, incomplete area or sweep, or coverage gap), do not advance `Last reviewed SHA:`: keep the previous line, or leave the line out when there is none, so a later run reviews what was missed. No attribution.

- First review: `summary-post` once, after the new threads are queued (see below) and before the state review is submitted.
- Re-review: `summary-update` on the own summary's comment id (counts, verdict, last reviewed SHA). Never `summary-post`. An update that fails → `Result: stopped`, `Stopped: 8: cannot edit summary` with the exact error; submit nothing further.

## State review

The review is the state: `REQUEST_CHANGES` while any gating thread is unresolved, `APPROVE` when none is and no hold applies, `COMMENT` for a hold (`analyze.md` `## Verdict`). Its body is only the marker; the summary comment is the report.

1. First review: `review-create` (`commit_id` = the full head SHA, `body` = the marker), then `add-comment` for each new thread: `critical`, `major`, `minor`, and `question` findings plus at most 5 inline non-blocking `nit` findings, so non-blocking noise does not bury the others. Every other finding goes in the summary. Post the summary comment, then `review-submit` with the verdict event.
2. Re-review: submit a review only when it carries something GitHub cannot express otherwise: new `critical`, `major`, or `minor` threads (created as in item 1 with `review-create` and `add-comment`, since a thread needs a review object; the review keeps the event `REQUEST_CHANGES`), a `REQUEST_CHANGES` verdict while Self's latest review among those in state `APPROVED`, `CHANGES_REQUESTED`, or `DISMISSED` (`threads.md` `## Mode`) is not `CHANGES_REQUESTED`, even with no new thread, such as for a summary-level `Carried:` finding (`review-create`, then `review-submit`; never for this reason alone on Self's own PR, `## Own PR`), or an `APPROVE` once no gating or question thread is unresolved (never inside the fix loop, `## Fix loop`). Nothing new, still unresolved, and `CHANGES_REQUESTED` already standing or Self's own PR → no review; the state stays as it is. `APPROVE` carries no findings.
3. Verify with `pr-view` that the review's `commit.oid` equals the head SHA; a mismatch is reported under `Errors:`.

## Own PR

GitHub rejects `REQUEST_CHANGES` and `APPROVE` on the author's own PR ("can not approve your own pull request"), and the process needs a reviewer who is not the author: submit the same pending review once as `COMMENT`, say in the summary that changes are requested through the unresolved threads, or, with none open, that another person must approve, and continue. Any other rejection of the event → resubmit as `COMMENT` once.

## Fix loop

Runs only when step 8g invoked the address skill; at most 3 rounds (`SKILL.md` Caps).

- Ids: `--threads <ids>` is a comma-separated list of the `id` of each chosen own thread (`SKILL.md` 8g and 9b), read from a fresh `review-threads` run after step 8's posts so new threads have one. Each later round drops those the re-judge found Accepted or disputed.

- Guard: continue only when its Output has `Result: done` and `Pushed: <head ref> @ <short sha>`; `not pushed`, no commit, or `stopped` → no re-review, nothing written, and the open threads go under `Open:`.
- Re-judge: `head-sha`, then redo steps 3a–3c (`threads.md`) at the new head over every own gating or question thread still open after step 8. First-review kinds, the sweep, and new threads never run, so no new finding enters.
- Update order: `thread-resolve` each thread judged Fixed or Obsolete (`## Threads` rules), then `summary-update` (counts, verdict), then the state: never `APPROVE`, because nothing reviewed the pushed code; no new review is needed on Self's own PR (`## Own PR`), and the summary says the fix commits are not yet reviewed and a later run reviews them. Leave `Last reviewed SHA:` as it was, so a later run still reviews the fix commits.
- Head check: reuse `## Head check`, one redo of steps 3a–3c only; a head that moves again → `Result: stopped`, `Stopped: 9: head moved twice`.
- Loop: continue to step 8g only when the count of open gating and question threads fell below the previous round's and fewer than 3 rounds ran; otherwise stop and list what is open under `Open:`.

## Nit pass

Runs only at step 9b, on Self's own PR. The address skill is invoked once with `--nits-only`; continue only when its Output has `Result: done`, else the threads go under `Open:` and nothing is written, except that a `Pushed: <head ref> @ <short sha>`, or a head that `head-sha` shows moved, without `Result: done` → `summary-update` the verdict to `COMMENT`, keeping `Last reviewed SHA:`, and list the unreviewed commits under `Open:`. After a pushed commit, review that delta: `head-sha`, `compare-diff` from the reviewed head SHA to the new head into scratch, then steps 5–7 over it (`analyze.md`) keeping only `critical`, `major`, and `minor`; no resolve. A kept finding → new threads in one review (`## State review` 2, submitted as `COMMENT`, `## Own PR`). Then `summary-update` the counts, verdict, and `Last reviewed SHA:` to the new head (partial coverage holds the SHA, `## Summary comment`). Not pushed or no commit → nothing more is written. Known limit: the address skills skip the summary comment, so a `nit` beyond the inline cap of 5 (summary-only) is not fixed and stays listed in the summary.

## Release nits

Runs at step 9c. A `nit` never blocks, but a host rule that all threads must be resolved would block the merge on it. So after an approval, or a nit pass that ended `Result: done` with no gating thread open: re-run `review-threads`, then `thread-resolve` each own open `nit` thread, with no reply. The summary keeps the list. A failed resolve here goes under `Errors:` and does not stop the run. In every other case leave the `nit` threads open and list them under `Open:`.

## Errors

A failed resolve (except in `## Release nits`) or summary edit stops (see above). Any other error from a write: print its exact line under `Errors:` and keep going to the report. A pending review left behind by a failed step is listed under `Open:` with its URL, never deleted.

## Report

Print the Output block from `SKILL.md`. `Open:` lists disputed threads (the user decides), unresolved own gating and question threads (the author acts), owners whose approval is needed, a failed or skipped write, and a left-behind pending review. `Next: none`; `Result: done` when the writes completed, else `stopped` with the step.
