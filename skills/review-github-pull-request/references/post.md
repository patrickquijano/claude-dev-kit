# Post

Steps 8–10 of `SKILL.md`. Nothing is asked here; every write runs without waiting. Every posted comment and the summary carry the marker; every new thread body is `<comment label> <problem>. <impact>. <fix>.` (labels: `SKILL.md` `## Severity`) in plain English with no `Impact:` or `Fix:` label, a blank line, then the marker. The label is for threads only; the summary has none.

## Contents

- Pre-post report · Head check · Threads · Summary comment · State review · Release nits · Errors · Report

## Pre-post report

Before any write, print the mode, the verdict, the coverage, the finding counts, the new threads, and the resolves planned. Then post without waiting; a `Skipped` file, incomplete area, incomplete sweep, or coverage gap is listed under `Open:`.

## Head check

Run `head-sha`. State not `OPEN` (a late review: not `MERGED`) → `Result: stopped`, `Stopped: 8: PR is <state>`. The head differs from the reviewed SHA → redo steps 3–7 once at the new head and use it for this post; it changes again → `Result: stopped`, `Stopped: 8: head moved twice`, nothing posted.

## Threads

Right after the head check: `thread-resolve` for each own gating thread judged Fixed or Obsolete, with no reply. Open and unjudged threads get nothing added; disputed threads are listed under `Open:` and never resolved. A failing resolve → `Result: stopped`, `Stopped: 8: cannot resolve thread <id>` with the exact error; never post a replacement comment. Re-run `review-threads` once; each resolved thread must show `isResolved` true, else stop the same way.

## Summary comment

Post the summary in two responses, in this order:

- **Response 1, Write.** Write `<Scratch>/summary.md`, in the run's `scratch-dir` folder, with the content below. A failed Write → `Result: stopped`, `Stopped: 8: scratch file not written`, nothing further posted.
- **Response 2, post.** Send a command that reads a scratch file only after its Write succeeded, never in the same response as a Write call, even when asked to.

The content is the verdict line, the `Coverage:`, `Size:`, and `Owners:` lines, counts per severity, the unresolved own gating and question threads with URLs, the `nit` items with `path:line`, summary-level findings (requirements and design first), the re-review `Dropped:` items, `Skipped:` and `Unverified:` items, a `Last reviewed SHA: <full head SHA>` line, and the marker. With partial coverage (a `Skipped` file, incomplete area or sweep, or coverage gap), do not advance `Last reviewed SHA:`: keep the previous line, or leave the line out when there is none, so a later run reviews what was missed. No attribution.

- First review: `summary-post` once, after the new threads are queued (see below) and before the state review is submitted.
- Re-review: `summary-update` on the own summary's comment id (counts, verdict, last reviewed SHA). Never `summary-post`. An update that fails → `Result: stopped`, `Stopped: 8: cannot edit summary` with the exact error; submit nothing further.

## State review

The review is the state: `REQUEST_CHANGES` while any gating thread is unresolved, `APPROVE` when none is and no hold applies, `COMMENT` for a hold (`analyze.md` `## Verdict`) and always for a late review (`resolve.md` `## Late review`), which submits it even with no new thread. Its body is only the marker; the summary comment is the report. Every body or input file here is a scratch file: Write it in the `scratch-dir` folder, then send the command that reads it in a later response, after the Write succeeded (`## Summary comment`).

1. First review: `review-create` (`commit_id` = the full head SHA, `body` = the marker), then `add-comment` for each new thread: `critical`, `major`, `minor`, and `question` findings plus at most 5 inline non-blocking `nit` findings, so non-blocking noise does not bury the others. Every other finding goes in the summary. Post the summary comment, then `review-submit` with the verdict event.
2. A late review that is a re-review: `review-create` with any new thread, then `review-submit` as `COMMENT`; the rest of this item does not apply. Any other re-review: submit a review only when it carries something GitHub cannot express otherwise: new `critical`, `major`, or `minor` threads (created as in item 1 with `review-create` and `add-comment`, since a thread needs a review object; the review keeps the event `REQUEST_CHANGES`), a `REQUEST_CHANGES` verdict while Self's latest review among those in state `APPROVED`, `CHANGES_REQUESTED`, or `DISMISSED` (`threads.md` `## Mode`) is not `CHANGES_REQUESTED`, even with no new thread, such as for a summary-level `Carried:` finding (`review-create`, then `review-submit`), or an `APPROVE` once no gating or question thread is unresolved. Nothing new, still unresolved, and `CHANGES_REQUESTED` already standing → no review; the state stays as it is. `APPROVE` carries no findings.
3. Verify with `pr-view` that the review's `commit.oid` equals the head SHA; a mismatch is reported under `Errors:`.
4. GitHub rejects the event → resubmit the same pending review once as `COMMENT`, note the exact error under `Errors:`, and continue.

## Release nits

Runs at step 9. A `nit` never blocks, but a host rule that all threads must be resolved would block the merge on it. So after an approval: re-run `review-threads`, then `thread-resolve` each own open `nit` thread, with no reply. The summary keeps the list. A failed resolve here goes under `Errors:` and does not stop the run. Without an approval the `nit` threads stay open; a later approving run resolves them.

## Errors

A failed resolve (except in `## Release nits`) or summary edit stops (see above). Any other error from a write: print its exact line under `Errors:` and keep going to the report. A pending review left behind by a failed step is listed under `Open:` with its URL, never deleted.

## Report

Print the Output block from `SKILL.md`. `Open:` lists disputed threads (the user decides), unresolved own gating and question threads (the author acts), owners whose approval is needed, a failed or skipped write, and a left-behind pending review. `Next: none`; `Result: done` when the writes completed, else `stopped` with the step.
