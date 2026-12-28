# Verify

Steps 2, 4, 8–11 of `SKILL.md`: locate, baseline an improve, an improve with nothing flagged, after the write, the check, validation, the delegation test, and `Open:`. The audit belongs to the `cdk:audit-subagent` skill, invoked in step 9 with `--report-only`; it never edits, and fixes for its Fail rows go through `cdk:implement-spec` (`SKILL.md` step 9d).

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

## Validate

Once, after the loop ends: run `validate-agents` on the nearest ancestor directory named `agents` (the agent file's own directory when it is named `agents`), then `debug-log-search`. A failure goes to `Open:` with no retry; a command that cannot run (no `claude`) → `Not tested: <why>`.

## Delegation test

After validation, when `claude` can run: take the sample task from interview item 5 (Triggers), no trigger recorded → `Not tested: no sample task`; print each task file path and phrasing first and do not wait, then write each phrasing (natural language, and by @-mention `@<name>`, `@<plugin>:<name>`) to its own file in the session scratchpad with Write (no scratchpad → `Not tested: no scratchpad`) and run `delegation-test` on each file, never with the text as an argument, and report whether the right agent was picked and the return matches `## Return`; a wrong pick or a Return mismatch goes to `Open:`. The agent not loaded (a new plugin agents directory needs a restart), no `claude`, or a write-capable agent (never run for a test) → `Not tested: <why>`.

## Open

`Open:` lists what is left after the cap: remaining `errors` (id, file:line), the audit's Fail rows (`<check ID> file:line: fix`), unresolved warnings, and dropped jobs. Facts omitted for lack of a source go to `Unverified:`, not `Open:`. `none` when empty.
