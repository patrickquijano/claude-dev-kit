# Post

Steps 8–10 of `SKILL.md`. Nothing is asked here; every write runs without waiting. Every posted comment and the summary carry the marker; every new discussion body is `[severity] <problem>. <impact>. <fix>.` in plain English with no `Impact:` or `Fix:` label and no line starting with `/` (GitLab reads it as a quick action), a blank line, then the marker. The severity prefix is for discussions only; the summary has none. Example body: `[major] parseDate drops the UTC offset. Late orders land on the wrong day. Parse with the offset-aware parser.`

## Contents

- Summary · Head check · Threads · Summary note · State · Own MR · Fix loop · Nit pass · Errors · Report

## Summary

Before any write, print the mode, the verdict, the coverage, the finding counts, the new discussions, and the resolves planned. Then post without waiting; a `Skipped` file, incomplete area, incomplete sweep, or coverage gap is listed under `Open:`.

## Head check

Run `head-sha`. State not `opened` → `Result: stopped`, `Stopped: 8: MR is <state>`. The head differs from the reviewed SHA → redo steps 3–7 once at the new head and use it for this post; it changes again → `Result: stopped`, `Stopped: 8: head moved twice`, nothing posted.

Then run `approvals`. `REQUEST_CHANGES` with an own approval present → `unapprove`. `COMMENT` (a hold) with an own approval present → `unapprove` too; with none, no approval write. The revoke runs before any other write, so a later stop never leaves a stale approval on an MR with new gating discussions.

## Threads

Right after the head check and revoke: `thread-resolve` for each own gating discussion judged Fixed or Obsolete, with no reply. Open and unjudged discussions get nothing added; disputed discussions are listed under `Open:` and never resolved. A failing resolve → `Result: stopped`, `Stopped: 8: cannot resolve discussion <id>` with the exact error; never post a replacement note. Re-run `review-threads` once; each resolved discussion must show `resolved` true, else stop the same way.

## Summary note

Write `<Scratch>/summary.md` with the verdict line, the `Coverage:` line, counts per severity, the unresolved own gating discussions with URLs, summary-level findings, the re-review `Dropped:` items, `Skipped:` and `Unverified:` items, a `Last reviewed SHA: <full head SHA>` line, and the marker. With partial coverage (a `Skipped` file, incomplete area or sweep, or coverage gap), do not advance `Last reviewed SHA:`: keep the previous line, or leave the line out when there is none, so a later run reviews what was missed. No attribution, and no line starting with `/`. When the verdict is `REQUEST_CHANGES`, it states that changes are requested through the unresolved discussions, because GitLab has no request-changes review. When the verdict is `APPROVE` and the author is Self, it states that GitLab may refuse the author's own approval.

- First review: `summary-post` once, after the new discussions are posted (see below).
- Re-review: `summary-update` on the own summary note's id (counts, verdict, last reviewed SHA). Never `summary-post`. No `glab`, or an update that fails → `Result: stopped`, `Stopped: 8: cannot edit summary` with the exact error; post nothing further.

## State

The state is the discussions plus the approval:

1. New discussions: `review-post` (glab fallback: `inline-comment` per comment) for the `critical`, `major`, and `minor` findings plus at most 5 inline non-blocking `nit` or `question` findings (highest severity first); MCP posts at most 20 per call, so split them. Every other finding goes in the summary. A re-review posts only new `critical`, `major`, and `minor` discussions; `APPROVE` carries no gating findings, only the non-gating `nit` and `question` discussions of a first review.
2. Post or edit the summary (above), then run `head-sha` once more; a head that differs from the posted SHA is reported under `Errors:`.
3. Last, `APPROVE` → `approve` with the full head SHA (a refusal follows `## Own MR`), then verify the approval through `approvals`; a missing approval is reported under `Errors:`.

## Own MR

`APPROVE` refused because the author is Self (GitLab does not allow approving your own merge request when that setting applies) → the approval runs last, after the summary is posted, so the summary states it up front when the author is Self. Leave the discussions as they are and continue with no approval. Any other refusal of the approval (permission, rules) → report it under `Errors:`.

## Fix loop

Runs only when step 8g invoked the address skill; at most 3 rounds (`SKILL.md` Caps).

- Ids: `--threads <ids>` is a comma-separated list of the `id` of each chosen own discussion (`SKILL.md` 8g and 9b), read from a fresh `review-threads` run after step 8's posts so new discussions have one. Each later round drops those the re-judge found Accepted or disputed.

- Guard: continue only when its Output has `Result: done` and `Pushed: <source branch> @ <short sha>`; `not pushed`, no commit, or `stopped` → no re-review, nothing written, and the open discussions go under `Open:`.
- Re-judge: `head-sha`, then redo steps 3a–3c (`threads.md`) at the new head over every own gating discussion still open after step 8. First-review kinds, the sweep, and new discussions never run, so no new finding enters.
- Update order: `thread-resolve` each discussion judged Fixed or Obsolete (`## Threads` rules), then edit the summary note (counts, verdict), then the state (never `approve`, because nothing reviewed the pushed code; an own approval present → `unapprove` first; the summary says the fix commits are not yet reviewed and a later run approves after reviewing them). Leave `Last reviewed SHA:` as it was, so a later run still reviews the fix commits.
- Head check: reuse `## Head check`, one redo of steps 3a–3c only; a head that moves again → `Result: stopped`, `Stopped: 9: head moved twice`.
- Loop: continue to step 8g only when the gating count fell below the previous round's and fewer than 3 rounds ran; otherwise stop and list what is open under `Open:`.

## Nit pass

Runs only at step 9b: step 8 verdict `APPROVE` and own open `[nit]` or `[question]` discussions, with the step 8g checkout guards. A fix round that pushed commits in this run → skip the pass, because nothing reviewed those commits, and list the discussions under `Open:`. The address skill is invoked once with `--nits-only`; continue only when its Output has `Result: done`, else the discussions go under `Open:` and nothing is written, except that a `Pushed: <source branch> @ <short sha>`, or a head that `head-sha` shows moved, without `Result: done` → `unapprove` an own approval (`## Head check`) and list it under `Open:`, because nothing reviewed those commits. After a pushed commit, review that delta before keeping the approval: `head-sha`, `compare-diff` from the approved head SHA to the new head into scratch, then steps 5–7 over it (`analyze.md`) keeping only `critical`, `major`, and `minor`; no resolve. A kept finding → new discussions (`## State` 1) and `unapprove`. None → apply the verdict table (`analyze.md` `## Verdict`) at the new head, with the head pipeline re-read (`mr-view`): only when no `COMMENT` row holds, `approve` with the new full head SHA, then verify through `approvals`; else no `approve`, and an own approval present → `unapprove` (`## Head check`). Either way `summary-update` the counts, verdict, and `Last reviewed SHA:` to the new head (partial coverage holds the SHA, `## Summary note`). Not pushed or no commit → nothing more is written and the approval stands when the Output has `Result: done`. Known limit: the address skills skip the summary note, so a `nit` or `question` beyond the inline cap of 5 (summary-only) is not fixed and stays listed in the summary.

## Errors

A failed resolve or summary edit stops (see above). Any other error from a write: print its exact line under `Errors:` and keep going to the report. A discussion or note already posted when a later step fails is listed under `Open:` with its URL, never deleted. A stop after the revoke never restores the approval.

## Report

Print the Output block from `SKILL.md`; the review URL is the summary note's `<mr url>#note_<id>`. `Open:` lists disputed discussions (the user decides), unresolved own gating discussions (the author acts), a failed or skipped write, and a partly posted review. `Next: none`; `Result: done` when the writes completed, else `stopped` with the step.
