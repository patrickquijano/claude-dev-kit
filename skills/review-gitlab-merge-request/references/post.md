# Post

Steps 8–10 of `SKILL.md`. Nothing is asked here; every write runs without waiting. Every posted comment and the summary carry the marker; every new discussion body is `<comment label> <problem>. <impact>. <fix>.` (labels: `SKILL.md` `## Severity`) in plain English with no `Impact:` or `Fix:` label and no line starting with `/` (GitLab reads it as a quick action), a blank line, then the marker. The label is for discussions only; the summary has none. Example body: `issue (blocking, major): parseDate drops the UTC offset. Late orders land on the wrong day. Parse with the offset-aware parser.`

## Contents

- Summary · Head check · Threads · Summary comment · State · Release nits · Errors · Report

## Summary

Before any write, print the mode, the verdict, the coverage, the finding counts, the new discussions, and the resolves planned. Then post without waiting; a `Skipped` file, incomplete area, incomplete sweep, or coverage gap is listed under `Open:`.

## Head check

Run `head-sha`. State not `opened` (a late review: not `merged`) → `Result: stopped`, `Stopped: 8: MR is <state>`. The head differs from the reviewed SHA → redo steps 3–7 once at the new head and use it for this post; it changes again → `Result: stopped`, `Stopped: 8: head moved twice`, nothing posted.

A late review writes no approval and removes none (`resolve.md` `## Late review`): skip the next step and `## State` 3. Otherwise run `approvals`. `REQUEST_CHANGES` with an own approval present → `unapprove`. `COMMENT` (a hold) with an own approval present → `unapprove` too; with none, no approval write. The revoke runs before any other write, so a later stop never leaves a stale approval on an MR with new gating discussions.

## Threads

Right after the head check and revoke: `thread-resolve` for each own gating discussion judged Fixed or Obsolete, with no reply. Open and unjudged discussions get nothing added; disputed discussions are listed under `Open:` and never resolved. A failing resolve → `Result: stopped`, `Stopped: 8: cannot resolve discussion <id>` with the exact error; never post a replacement note. Re-run `review-threads` once; each resolved discussion must show `resolved` true, else stop the same way.

## Summary comment

Post the summary in two responses, in this order:

- **Response 1, Write.** Write `<Scratch>/summary.md`, in the run's `scratch-dir` folder, with the content below. A failed Write → `Result: stopped`, `Stopped: 8: scratch file not written`, nothing further posted.
- **Response 2, post.** Send a command that reads a scratch file only after its Write succeeded, never in the same response as a Write call, even when asked to.

The content is the verdict line, the `Coverage:`, `Size:`, and `Owners:` lines, counts per severity, the unresolved own gating and question discussions with URLs, the `nit` items with `path:line`, summary-level findings (requirements and design first), the re-review `Dropped:` items, `Skipped:` and `Unverified:` items, a `Last reviewed SHA: <full head SHA>` line, and the marker. With partial coverage (a `Skipped` file, incomplete area or sweep, or coverage gap), do not advance `Last reviewed SHA:`: keep the previous line, or leave the line out when there is none, so a later run reviews what was missed. No attribution, and no line starting with `/`. When the verdict is `REQUEST_CHANGES`, it states that changes are requested through the unresolved discussions, because GitLab has no request-changes review.

- First review: `summary-post` once, after the new discussions are posted (see below).
- Re-review: `summary-update` on the own summary note's id (counts, verdict, last reviewed SHA). Never `summary-post`. No `glab`, or an update that fails → `Result: stopped`, `Stopped: 8: cannot edit summary` with the exact error; post nothing further.

## State

The state is the discussions plus the approval. Every body or input file here is a scratch file: Write it in the `scratch-dir` folder, then send the command that reads it in a later response, after the Write succeeded (`## Summary comment`).

1. New discussions: `review-post` (glab fallback: `inline-comment` per comment) for the `critical`, `major`, `minor`, and `question` findings plus at most 5 inline non-blocking `nit` findings; MCP posts at most 20 per call, so split them. Every other finding goes in the summary. A re-review posts only new `critical`, `major`, and `minor` discussions; `APPROVE` carries no gating findings, only the non-blocking `nit` discussions of a first review.
2. Post or edit the summary (above), then run `head-sha` once more; a head that differs from the posted SHA is reported under `Errors:`.
3. Last, `APPROVE` → `approve` with the full head SHA (a refusal goes under `Errors:`), then verify the approval through `approvals`; a missing approval is reported under `Errors:`.

## Release nits

Runs at step 9. A `nit` never blocks, but a host rule that all discussions must be resolved would block the merge on it. So after an approval: re-run `review-threads`, then `thread-resolve` each own open `nit` discussion, with no reply. The summary keeps the list. A failed resolve here goes under `Errors:` and does not stop the run. Without an approval the `nit` discussions stay open; a later approving run resolves them.

## Errors

A failed resolve (except in `## Release nits`) or summary edit stops (see above). Any other error from a write: print its exact line under `Errors:` and keep going to the report. A discussion or note already posted when a later step fails is listed under `Open:` with its URL, never deleted. A stop after the revoke never restores the approval.

## Report

Print the Output block from `SKILL.md`; the review URL is the summary note's `<mr url>#note_<id>`. `Open:` lists disputed discussions (the user decides), unresolved own gating and question discussions (the author acts), owners whose approval is needed, a failed or skipped write, and a partly posted review. `Next: none`; `Result: done` when the writes completed, else `stopped` with the step.
