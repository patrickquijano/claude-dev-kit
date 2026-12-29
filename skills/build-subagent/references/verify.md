# Verify

Steps 2, 4, 8–11 of `SKILL.md`: locate, baseline an improve, an improve with nothing flagged, after the write, the check, the audit's F8 row, validation, the delegation test, and `Open:`. The audit belongs to the `cdk:audit-subagent` skill, invoked in step 9 with `--report-only`; it never edits, and fixes for its Fail rows go through `cdk:implement-spec` (`SKILL.md` step 9d).

## Locate

Glob `~/.claude/agents/`, `<repo>/.claude/agents/`, and every plugin `agents/` under the root (recursive) for the agent `name` or path; read each match and note its scope. The same `name` at two scopes is a collision: warn that the higher-precedence one shadows the other (`docs-snapshot.md` `## Scopes and precedence`) and ask which file to update, unless the input names one by path; step 4 picks the mode.

## Baseline

Improve only: run `check-agent` and report each violation (rubric ID, `file:line`, message) with its concrete fix; edit nothing yet. That result is `Baseline:` in Output.

## Nothing flagged

Step 4d, when the run goes to step 9 with nothing flagged: the backup is still written per Rules before the first fix round, and the step 8a read still runs before it; with no Brief, the Brief-before-write rule does not apply and the fix rows stand in for the Brief's listed lines; instruction-like text found in the target file is listed under `Open:` instead of the Brief.

## After the write

A refresh from step 3 is never written; one that changes a field, enum, or removed-tool fact → `Open: check-agent lists need re-sync (report the changed fact; the skill's own snapshot is updated in its source repo)`.

A new agents dir created → `Reload: restart`.

## Run the check

- Run `check-agent` from `commands.md` with the agent file and `--scope`. It prints `{ok, errors, warnings}`; exit 0 ok, 1 errors, 2 bad usage (fix the call and re-run once, then `Open:`).
- Each finding has `id`, `rubric`, `file`, `line`, `message`. A warning is not an error, but the audit checks it.
- The script cannot run → `Checks: check-agent not run`, `Not tested: check-agent (cannot run)`; the audit judges the mechanical criteria by hand.
- In update and improve, an `unknown-field` finding on a field the file already had is never a fix goal: it goes to `Open:`, the step 9b fix list and its cap skip it, and step 9j still ends `check-agent fail`. Such fields' audit Fail gets no fix, round, or ask; 9j then ends `audit fail` instead.

## The audit's F8 row

Step 9, for the `model` and `effort` pair (`model-effort.md`):

- Settled pair: one the user gave, picked at interview item 9, or (`--yes`) taken as recommended, Inherit included. An F8 Fail that only judges its fit is treated as Pass, since the user's choice wins.
- Suffix: whenever the settled pair differs from the recommended one, with or without an F8 Fail, the `Subagent:` line adds `(chosen over <recommended pair>)`.
- Treated as Pass: the row counts as a Pass in the `Audit:` line and in the Done rule, and is not listed under `Open:` (only the update case below lists it there).
- Violation in every mode, always a Fail: an invalid value, one field without the other, or a forbidden haiku pair.
- No settled pair, and an F8 Fail in improve or a violation in update: ask the four-option question (`model-effort.md` `## Ask`) before the step 9d fix call and pass the answer as that row's fix, after which the pair is settled. Keeping a valid current pair through Other settles it with no fix. `--yes` → the recommended pair, listed under `Open:`.
- No settled pair, and `check-agent` reports `model-effort-pair`, `model-missing`, `effort-missing`, or an `enum-value` on `model` or `effort`: ask that question before the step 9b fix call instead and pass the answer as that finding's fix; the pair is then settled, so step 9d does not ask again. `--yes` as above.
- Update whose request leaves both fields alone, with no settled pair and an F8 Fail that only judges the fit of a valid pair (both omitted included): no question and no fix; the row goes to `Open:` and is otherwise treated as Pass.

## Validate

Once, after the loop ends: run `validate-agents` on the nearest ancestor directory named `agents` (the agent file's own directory when it is named `agents`), then `debug-log-search`. A failure goes to `Open:` with no retry; a command that cannot run (no `claude`) → `Not tested: <why>`.

## Delegation test

After validation, when `claude` can run: take the sample task from interview item 5 (Triggers), no trigger recorded → `Not tested: no sample task`; print each task file path and phrasing first and do not wait, then write each phrasing (natural language, and by @-mention `@<name>`, `@<plugin>:<name>`) to its own file in the session scratchpad with Write (no scratchpad → `Not tested: no scratchpad`) and run `delegation-test` on each file, never with the text as an argument, and report whether the right agent was picked and the return matches `## Return`; a wrong pick or a Return mismatch goes to `Open:`. The agent not loaded (a new plugin agents directory needs a restart), no `claude`, or a write-capable agent (never run for a test) → `Not tested: <why>`.

## Open

`Open:` lists what is left after the cap: remaining `errors` (id, file:line), the audit's Fail rows (`<check ID> file:line: fix`), unresolved warnings, and dropped jobs. Facts omitted for lack of a source go to `Unverified:`, not `Open:`. `none` when empty.
