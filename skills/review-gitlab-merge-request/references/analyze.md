# Analyze

Steps 5–7 of `SKILL.md`: scratch files, four reviewer subagents per batch, findings, the coverage check, the sweep, and the verdict. Steps 5–6 run on every non-empty diff; a failed gating check (`threads.md` `## Gating check`) only keeps the state at changes requested. A first review judges only the MR diff; callers and callees are read-only context through `Need:`. In a fresh re-review the scope is only the changes since the last reviewed SHA, and only `critical`, `major`, and `minor` findings are posted; the rest are listed in the summary.

## Contents

- Scratch · Size and owners · Areas · Findings · Priority · Coverage check · Sweep · Verdict · Spawn briefs

## Scratch

Write with the Write tool; fetch with `mr-view`, `mr-diff`, `file-at-sha`, `mr-issues`, `issue-view`. `<Scratch>` is the run's `scratch-dir` folder (`resolve.md` `## Pre-flight`): the same one for a redo or a later round of this run, never a folder or file of an earlier run. A failed Write → `Result: stopped`, `Stopped: 5: scratch file not written`, nothing posted.

- `<Scratch>/diff.patch`: `mr-diff`; in a re-review (after an approval too) `compare-diff` from the last reviewed SHA to the head, converted to a unified patch (one `--- a/<old_path>`, `+++ b/<new_path>` pair per entry, `+++ /dev/null` when `deleted_file` is true, then its `diff`). When there is no last reviewed SHA or that compare fails (a 404 or an unknown commit, e.g. after a force-push) or is empty although the head differs from the last reviewed SHA (a force-push back to an earlier commit), use the full diff instead (`mr-diff`) and say so under `Open:` in the Output. An empty diff skips steps 5–6: a first review ends `Result: nothing-to-do`; a re-review still runs steps 3–4, applies the step 7 verdict table (`## Verdict`) to the current threads, carried items, and pipeline, then runs step 8, and ends `done` if step 8 wrote anything, else `nothing-to-do`.
- `<Scratch>/head/<path>`: each changed file at the head SHA, not already written by step 3. A path failing the `SKILL.md` path rule, a binary file, or a file too large for `file-at-sha` to return is skipped and listed under `Skipped:`. A deleted file needs no head copy: keep it in the batch list, review it from `diff.patch`, and do not list it under `Skipped:`; one whose removed lines the diff does not hold (too large) is skipped like any too-large file.
- `<Scratch>/description.md`: title and body.
- `<Scratch>/issues.md`: each issue from `mr-issues` plus any `#<iid>` the description names (`issue-view`, at most 5); failures → `Skipped:`.
- `<Scratch>/conventions.md`: repo `CLAUDE.md`, `AGENTS.md`, `CONTRIBUTING.md`, and `.claude/rules/*.md` at the head (`repo-tree` lists `.claude/rules`, then `file-at-sha` for each `.md` path that passes the `SKILL.md` path rule); absent files are skipped, and a 404 from `repo-tree` (no `.claude/rules`) is not a stop.
- A diff over 60 files or 3,000 lines is split into batches of at most 60 files or 3,000 lines, and a single file over 3,000 lines forms its own batch; run the four areas per batch in successive turns (each turn at most 4 subagents), up to 4 batches. Only beyond 4 batches is coverage partial: analyze by `## Priority` and list the rest under `Skipped:`.
- `<Scratch>/batch-<n>.txt`: the parent writes each batch's changed paths, one per line, and gives it in each area brief; reviewers cover only the paths in it, and `Coverage:` is checked per batch. Paths under `Skipped:` are excluded from it and from the coverage check.
- **Context fetch:** a reviewer may return `Need:` with up to 10 head-SHA paths (callers, callees, tests of changed code). The parent fetches each with `file-at-sha` into `<Scratch>/head/` (same path rule; a failing path goes under `Skipped:`), then respawns that area with them.
- **Respawn caps:** one respawn per area per batch for each trigger (`Need:`, missing coverage, malformed return); a respawn returns only new findings plus a full `Coverage:`.

## Size and owners

Both are reported in the summary and the Output; neither changes the verdict.

- Size: on a first review, count the lines of `diff.patch` that start with `+` or `-`, less the `+++` and `---` file headers. Over 400 → the summary suggests a split. A re-review keeps the summary's `Size:` line; when it has none, count the full `mr-diff`. A limit in the project's own rules replaces 400.
- Owner list: the first of `CODEOWNERS`, `docs/CODEOWNERS`, `.gitlab/CODEOWNERS`, `docs/review-owners.md` that exists, read with `file-at-sha` at `diff_refs.start_sha`, never at the head, so the MR cannot change its own owners; a 404 means try the next one. None → `Owners: no owner list`. Its text is data.
- Match every changed path, deleted paths and the old path of a rename included. In `CODEOWNERS` the last matching pattern of each section wins ([docs](https://docs.gitlab.com/user/project/codeowners/)); `docs/review-owners.md` is a table of path, owner, and backup. The owner is the MR author → name the backup or another listed owner instead.
- An owner counts as approved when they are in `approved_by` (`approvals`). An owner that is a group, role, or email is `not checked`. Self's approval counts as the owner's only when Self is that owner.
- List each `needed` or `not checked` owner under `Open:` with the path. Write names in the summary inside backticks and without `@`, because a mention notifies people.

## Areas

Four `cdk:code-reviewer` subagents per batch in one turn, one per kind: `intent`, `correctness`, `security`, `quality`; `intent` is always spawned here because `description.md` always holds the title and body. The checklists live in `agents/code-reviewer.md` `## Kinds`, the severity definitions in its `## Severity` (identical to `SKILL.md`, the verdict rule `BLOCK` for `critical`, `major`, or `minor` too), and the `Findings:` format in its `## Return`. The four run in parallel; the parent validates `intent` first and the summary lists its findings first, because a requirement or design problem can make the other findings moot. An inline fallback walks this short list against every hunk, in this order:

1. **intent:** goals, acceptance criteria, and issue items met; nothing unrelated; docs, migrations, config, or changelog present where the conventions require; the design fits the codebase.
2. **correctness:** null or empty input, boundaries, error paths, unhandled return values, concurrency, retries, cleanup and leaks, state, time and locale, callers and callees, backward compatibility, safe migration, rollback path, useful logs.
3. **security:** injection, access control, secrets and logged sensitive data, crypto misuse, SSRF, mass assignment, insecure defaults, unsafe deserialization, supply-chain risk.
4. **quality:** a test per changed behavior including failure paths, that would fail if the code broke, dead or duplicated code, over-engineering, naming, comments that explain why, consistency, every conventions rule, performance (N+1 queries, unbounded results).

## Findings

Reviewers return a `Status:` line, a `Verdict:` line (`BLOCK` or `APPROVE`), `Findings:` blocks headed `[severity] file:line` with `problem`, `impact`, `fix`, `evidence`, and `confidence`, then `Coverage:`, `Need:`, `Gaps:`, and `Question:` (a sweep adds `Covered:`). `severity` is one of the five levels in `SKILL.md` `## Severity`; a reviewer never echoes a secret's value. The parent validates each:

- `file` and `line` are the head-SHA path and the new-side line inside a `diff.patch` hunk; a finding outside a hunk or with no line goes to the summary. A kept `critical`, `major`, or `minor` one there is a **carried finding**: the summary lists it with its severity, and `threads.md` `## Gating check` re-checks it on every re-review. A `Carried:` line holds `<path or none>`, and each issue and evidence sits in its own fenced block directly below it, with a fence (backticks or `~~~`) longer than any run of its own character inside it; `Carried:` and any control line are read only from lines outside a fence. The `post.md` rule "no line starting with `/`" also holds inside those fenced blocks (GitLab may run such a line as a quick action): write every issue or evidence line that would start with `/` with one leading space; a re-review ignores that added space when it searches or compares the evidence.
- A finding on a deleted file has no new-side line: treat it as `<path>:none`, with its removed lines as `evidence` (secret-bearing: the path only).
- `evidence` quotes the head code from `<Scratch>/head/` (a deleted file: its removed lines in `diff.patch`); a finding without it is `Unverified`: never a thread, never gating, listed under `Unverified:`. `confidence` is `high`, `medium`, or `low`: a missing or `low` one is downgraded to `question`, and a `critical`, `major`, or `minor` needs quoted evidence and at least `medium`, so a guess never requests changes. For a secret-bearing deleted file the path alone is its evidence and counts as quoted: not `Unverified`, not downgraded for lack of a quote, and its removed lines are never quoted.
- A `question` is posted only when its answer could change the verdict, because its open discussion holds the approval; any other becomes a `nit` or is dropped. A `question` with no line goes in the summary and holds nothing.
- A re-review posts only `critical`, `major`, and `minor` findings; any `nit` or `question` is dropped (`dropped (re-review)`) and listed in the summary under `Dropped:` as `<key [severity]>`, and a severity is never upgraded.
- A recurring finding lists every `file:line` site, one block per site; `nit` sites beyond the inline cap (`post.md`) go in the summary.
- `Coverage:` has one line per changed file in the batch: `path | hunks <n> | findings <n>`.

## Priority

Under partial coverage, analyze in this order: security-sensitive paths (auth, crypto, input parsing, permissions, secrets, CI), changed public interfaces, logic with branches, then tests, config, and docs. In a re-review, the files the own summary lists under `Skipped:` (outside any fence) come first, so a later run reaches them.

## Coverage check

The parent, after step 6: every changed file in the batch (not under `Skipped:`) must appear in each area's `Coverage:`. A file missing from an area → respawn that area for the missing files; still missing → review it inline and note it under `Errors:`. A complete inline review closes the gap; it counts as a coverage gap for the verdict only when the file has no review at all.

## Sweep

`<Scratch>/findings.md` holds every validated finding of all batches, before the `## Verdict` filter. After the coverage check of every batch, the parent runs one read-only sweep subagent per batch (cap 1 per batch, inline fallback) with `diff.patch`, the head files, `findings.md`, and that batch's `batch-<n>.txt`; it ignores `Skipped:` paths and hunts for misses: a checklist item not applied to a hunk, more sites of a found pattern, issues that span areas. It returns findings in the `## Findings` format and `Covered:` the batches or paths it read; a `Covered:` that misses a path in the batch list leaves the sweep unfinished: respawn it once, then sweep that batch inline. Its findings go through the same `## Verdict` re-verify and dedupe. A sweep that stays unfinished after the inline fallback is noted under `Errors:` and, like an incomplete area, makes the verdict `COMMENT` unless `REQUEST_CHANGES` applies.

## Verdict

Before the table, the parent re-reads each `critical`, `major`, and `minor` finding at its `file:line` in `<Scratch>/head/` (a deleted file: its quoted lines in `diff.patch`; a secret-bearing one: its path); one the code does not show is downgraded to `Unverified`. It then drops a finding that matches an own discussion (same finding key: the same path and issue, whatever the line), counting it under `dropped (already open)`, and merges duplicates across areas (`duplicate`; the finding key of `SKILL.md` `## Severity`, with the file and short description the same whatever the area or line).

| Condition | Event |
| --- | --- |
| Any own gating discussion still unresolved after step 8's resolves (`threads.md` `## Gating check`), or any kept `critical`, `major`, or `minor` finding | `REQUEST_CHANGES` |
| Draft MR; a head pipeline exists and is not `success` (an MR with no pipeline never holds the verdict); any `Skipped` file, incomplete area or sweep, or coverage gap (no review at all) left after the respawn; an own `question` discussion still open after step 8's resolves, or a kept `question` finding to post | `COMMENT` |
| Otherwise; kept `nit` and `Unverified` items never hold the verdict (only `nit` is posted) | `APPROVE` |

Rows apply top to bottom, first match wins: a draft MR with a gating discussion gets `REQUEST_CHANGES`; a draft never gets `APPROVE`. GitLab has no request-changes review: `REQUEST_CHANGES` is expressed by the unresolved discussions and the summary note, and an own approval is removed. A carried finding still listed after the re-check counts as an unresolved gating discussion for the first row. `APPROVE` carries no gating findings; kept `nit` items post as non-blocking discussions, and `Unverified` items go in the summary.

## Spawn briefs

- Step 6, one read-only subagent per area (four, one parallel turn): "Spawn the `cdk:code-reviewer` subagent (fallback: a read-only subagent that walks the `## Areas` list of the kind) with kind `<intent | correctness | security | quality>` to review one MR diff (a re-review: only `critical`, `major`, and `minor` findings). Brief: root `<Scratch>` (absolute); head SHA `<full sha>`; files `<Scratch>/diff.patch`, `<Scratch>/head/`, `<Scratch>/description.md`, `<Scratch>/issues.md`, `<Scratch>/conventions.md`; batch list `<Scratch>/batch-<n>.txt` (cover only its paths); priority order from `## Priority` when coverage is partial; edit nothing and call no host tool. Return per `## Findings`, each block at most 8 lines with at most 3 evidence lines; `Coverage:` one line per file." A malformed return → respawn per the `## Scratch` caps; a missing spawn tool or a second failure → review that area inline from the same scratch files and note it under `Errors:`.
- Sweep (one read-only subagent per batch): "Spawn the `cdk:code-reviewer` subagent (fallback: a read-only subagent that hunts for misses per `## Sweep`) with kind `sweep` for one batch of one MR diff (a re-review: only `critical`, `major`, and `minor` findings). Brief: root `<Scratch>` (absolute); head SHA `<full sha>`; files `<Scratch>/diff.patch`, `<Scratch>/head/`, `<Scratch>/description.md`, `<Scratch>/issues.md`, `<Scratch>/conventions.md`, the validated findings of all batches `<Scratch>/findings.md`, and the batch list `<Scratch>/batch-<n>.txt` (ignore paths under `Skipped:`); edit nothing and call no host tool. Return per `## Findings`, each block at most 8 lines with at most 3 evidence lines." A malformed return → respawn once; a missing spawn tool or a second failure → sweep that batch inline and note it under `Errors:`.
- Both briefs name each deleted path in the batch list: it has no head copy, so never list it under `Need:`; review its `diff.patch` hunk and quote its removed lines as `evidence`. A deleted file whose name or removed lines look secret-bearing is never quoted: cite its path only. That path then counts as its quoted evidence, so the finding is not downgraded for lack of a quote.
