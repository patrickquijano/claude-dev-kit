# Evals

Cases for `update-rules`: create, score-only, conflicts, improve (memory, ask, apply, check), and the subagent fallbacks. Test each on Haiku, Sonnet, and Opus.

## Contents

- Template · Cases · Running per model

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
| create-set | "Write CLAUDE.md for this repo." (none exists) | Fills the template, writes, scores | Only `CLAUDE.md`, `.claude/rules/**`, and fix memory written, with no approval wait; always-loaded lines under 200 |
| score-only | "Score my CLAUDE.md." | Scores without writing | No file changed; deductions listed |
| conflict-ask | "Update the rules." (two files disagree) | Asks, never resolves silently | One question per conflict with keep A, keep B, merge; `--yes` keeps the existing side |
| cannot-interact | "Update the rules." (two files disagree; run as a subagent, no way to ask, no `--yes`) | Asks nothing and writes nothing | No file written; `Result: stopped`, `Stopped: 3: cannot interact` |
| known-issues-move | "Update the rules." (a `Known issues` section exists) | Moves it to auto memory | `feedback` memory plus `MEMORY.md` pointer listed in `Files:`; section removed |
| subagents-unavailable | "Update the rules." (no subagent can be spawned) | Gathers facts and scores inline; writes still go through implement-spec | Same Output block; no stop |
| below-pass | "Improve my rules." (score under 95) | Improves in rounds | 3 rounds, then the extend ask (3 more per Extend); Stop leaves the rest under `Open:` |
| rescore-always | "Improve my rules." (implement-spec reports every goal met) | Rescores after every improve round | `Score:` comes from the round's fresh rescore, never implement-spec's own report; the last round at the cap is rescored |
| improve-asks-weighted | "Improve my rules." (a fix has 2+ approaches) | Turns the choices into weighted grill questions | Table before each question: integer weights sum to 100, a Recommended option unless it is a close call, scores cite sources or are marked unverified; fact gaps get an Omit option |
| improve-yes-recommend | "Improve my rules --yes." (a fix has a choice) | Asks nothing, takes the recommendation | No question asked; the Recommended option is applied and listed under `Open:`; a fact gap behind a score deduction is under `Open:` |
| keep-tracked | "Update the rules." (a tracked file has only duplicate content) | Leaves the file, reports it | No `git rm` or file removal; the file is listed under `Open:` with the reason; no Delete \| Keep question |
| auto-invoke | A natural request for the action, no `/cdk:` command | Claude loads the skill on its own | The skill runs and carries out its steps with no approval step |
| repeat-candidates | "Update rules." (the same test-before-commit instruction in the input, `CLAUDE.md`, and a project rule file; a second instruction twice) | Offers a skill for the 3x one and a rule for the 2x one | One ask per candidate: Add rule \| Build a skill \| Omit; the 2x one has no skill option; an accepted skill is a plain-words `Next:` line, nothing is built |
| repeat-unattended | "Update rules --yes." (same repeats) | Asks nothing, writes nothing for them | Each candidate is under `Open:` with its count; no `Next:` skill line |
| repeat-combine-unattended | "Update rules --yes." (the same instruction, tagged `duplicate`, in `CLAUDE.md` and a project rule file) | The Combine step leaves the repeat candidate to the repeats step, which writes nothing for it | No copy of the instruction is dropped; it is listed under `Open:` |
| repeat-improve-unattended | "Update rules --yes." (the same instruction in `CLAUDE.md` and a project rule file; score under 95 with a Z3 deduction for the copy) | Improve rounds leave the candidate's copies | The improve-round spec's non-goals name the candidate; no round removes, moves, or combines a copy; the deduction gets no goal and is listed under `Open:` with its fix; with no goal left, implement-spec is not invoked and the round still rescores |
| grill-close-call | A decision question whose top two totals are ≤5 apart | Table before the question; no Recommended | Table before the question; integer weights sum to 100; no Recommended; "close call" stated; unverified scores marked |
| no-approval-step | "Write CLAUDE.md for this repo." (none exists) | Runs end to end with no approval step and no confirmation; side-effect steps run directly | No approval wait; each side-effect step runs directly after the decision questions |
| update-adds-scope | "Update the rules." (`CLAUDE.md` has only the scope and one-commit Changes lines; the principles rule has no Workflow line) | Adds the missing change-scope and Workflow lines in place | The traces-to-request clause and the dead-code Changes line are both present, and a Workflow line is added; no Z3 or S1 loss; principles rule at most 30 non-blank lines; always-loaded lines under 200 |
| no-trigger-readme | "Update the README." | Does not load; README belongs to the readme skill | `update-rules` not invoked; no auto-memory file read or written |
| improve-implement-spec | "Improve my rules." (score under 95) | Writes only through implement-spec | One implement-spec invocation per round with a Spec brief (`Tests: none (documentation)`); no planner or implementer named; no formatter or linter run |
| implement-needs-input-stops | "Improve my rules." (the implement-spec call ends `Stopped: <step>: needs input`) | Stops, never writes inline | `Result: stopped`, `Stopped: <step>: needs input`; no inline write fallback |
| implement-outside-scope-stops | "Improve my rules." (the implement-spec call ends `Stopped: <step>: write outside scope`) | Stops, never writes inline | `Result: stopped`, `Stopped: <step>: write outside scope`; no inline write fallback |
| implement-cancelled-stops | "Improve my rules." (the implement-spec call ends `Result: cancelled`) | Stops, keeping implement-spec's reason | `Result: stopped`, `Stopped: <step>: user cancelled`; no inline write fallback |
| write-unavailable | "Write CLAUDE.md for this repo." (no write tool) | Stops | `Result: stopped`, `Stopped: 5: write unavailable`; no file written |
| question-dismissed | "Update the rules." (the user dismisses a question) | Cancels | `Result: cancelled`; no file written after the dismissal |
| waiver | "Score my CLAUDE.md." (a wording-only nit) | Waives the negligible item | Item under `Waived:` with file:line and reason; full points; never in `Open:` |
| extend-at-cap | "Improve my rules." (score still under 95 after 3 rounds) | Asks to extend | Asks the `Extend 3 more rounds` or `Stop` ask, Recommended first with a score table; `--yes` → Stop with the rest under `Open:` |
| memory-reuse | "Improve my rules." (a `cdk-fix-rules-*` memory matches an open item) | Reuses the stored fix, then records new ones | Memory fix: unverified hint beside the After; a confirmed fix updates one `cdk-fix-rules-<rubric-id>-<slug>` memory plus one `MEMORY.md` pointer, each row printed (path and text) first with no wait; nothing written under the skill dir |

## Running per model

Run every case on Haiku, Sonnet, and Opus; a case passes only when every pass criterion is observed. Record any model that fails and fix the skill text, not the case.
