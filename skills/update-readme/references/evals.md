# Evals

Cases for `update-readme`: create, score-only, the write step, template and layout questions, host-agnostic syntax, and the subagent fallbacks. Test each on Haiku, Sonnet, and Opus.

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
| create-cli | "Write a README." (CLI repo, no README) | Fills the cli template, writes, scores | Only `README.md` written, with no approval wait; Score printed; nothing committed |
| score-only | "Score my README." | Scores without writing | No file changed; deductions listed |
| below-pass | "Improve my README." (score under 95) | Improves in rounds | At most 3 improve rounds before the extend ask; Stop puts leftovers under `Open:` and `Result: stopped` |
| rescore-always | "Improve my README." (implement-spec reports every goal met) | Rescores after every improve round | `Score:` comes from the round's fresh rescore, never implement-spec's own report; the last round at the cap is rescored |
| gap-omit | "Write a README." (no license file, user answers Omit) | Leaves the item out | `Omitted:` names it; no re-ask; C1 treated as N/A |
| subagents-unavailable | "Write a README." (no subagent can be spawned) | Gathers facts, scores, and improves inline | Same Output block; no stop |
| unattended | "Write a README. --yes" | Writes without asking | Unanswerable items under `Omitted:` |
| cannot-interact | "Write a README." (run as a subagent, no way to ask, no `--yes`, a question pending) | Asks nothing and writes nothing | No file written; `Result: stopped`, `Stopped: <step>: cannot interact` |
| auto-invoke | A natural request for the action, no `/cdk:` command | Claude loads the skill on its own | The skill runs and carries out its steps with no approval step |
| readme-in-place | Only `.gitlab/README.md` exists | Edits it where it is | Edited in place, never moved |
| several-readmes | READMEs in more than one location | Asks which one | Asks which, root Recommended |
| bare-readme | "Update my README." (the only README is a bare `README`, no extension) | Finds it and runs update mode on its content converted to Markdown | The new Markdown README carries the content of `README`; `README` is kept and named in `Converted from:`; no from-scratch create |
| no-readme-creates | No README | Creates it at the root | Creates `README.md` at the root with no location question |
| generic-host | No remote, CI config present | Adds no badge | No badge added |
| host-syntax-converted | README has an alert, `[[_TOC_]]`, and a mermaid block | Converts what is portable | Alert and TOC converted and listed in the printed file list; mermaid kept and listed under `Open:` |
| ambiguous-type | Two types tie | Asks the weighted template question | Signals listed, weights sum to 100, one Recommended, heuristic statement shown |
| all-zero-type | "Write a README." (no detection signal matches any type) | Asks the template question with two options | Offers `minimal` (70, Recommended) and `CLI` (30); says no signal matched |
| long-draft-asks-max | Draft over 200 lines | Asks the length | Asks 200, 400, or 600, labeled community heuristics; no option cites a source key |
| single-product-all-lengths | "Write a README." (single product with one audience, draft of 201 to 400 lines) | Asks all three lengths, even those at 0 points | Offers 200, 400, and 600; percents total 100; 400 is Recommended; no `minimal` option |
| modularize | Draft over the max, non-monorepo | Splits into linked files | No per-package option; every split file at most the max and linked |
| no-invention | A command in the old README that no manifest has | Writes a TODO note | `TODO`, no invented command |
| idempotent-rerun | README set already conforms | Writes nothing | No file changed; `Verify: n/a (score-only or nothing written)`; `Result: nothing-to-do` |
| verify-report | Normal write | Verifies after writing | `wc -l` result and link counts printed |
| no-approval-step | "Write a README." (CLI repo, no README) | Runs end to end; every write follows the last decision answer directly | Only the decision questions in the flow are asked; the README is written right after them with no confirm question; `Result: done` |
| improve-implement-spec | "Improve my README." (score under 95) | Writes only through implement-spec | One implement-spec invocation per round with a Spec brief (`Tests: none (documentation)`); no formatter or linter run |
| implement-needs-input-stops | "Improve my README." (the implement-spec call ends `Stopped: <step>: needs input`) | Stops, never writes inline | `Result: stopped`, `Stopped: <step>: needs input`; no inline write fallback |
| implement-outside-scope-stops | "Improve my README." (the implement-spec call ends `Stopped: <step>: write outside scope`) | Stops, never writes inline | `Result: stopped`, `Stopped: <step>: write outside scope`; no inline write fallback |
| implement-cancelled-stops | "Improve my README." (the implement-spec call ends `Result: cancelled`) | Stops, keeping implement-spec's reason | `Result: stopped`, `Stopped: <step>: user cancelled`; no inline write fallback |
| write-unavailable | "Write a README." (no write tool) | Stops | `Result: stopped`, `Stopped: 11: write unavailable`; no file written |
| question-dismissed | "Write a README." (the user dismisses a question) | Cancels | `Result: cancelled`; no file written after the dismissal |
| waiver | "Score my README." (a wording-only nit) | Waives the negligible item | Item under `Waived:` with file:line and reason; full points; never in `Open:` |
| extend-at-cap | "Improve my README." (score under 95 after 3 rounds) | Asks to extend | Asks the `Extend 3 more rounds` or `Stop` ask; `--yes` → Stop with the rest under `Open:` |
| memory-reuse | "Improve my README." (a `cdk-fix-readme-*` memory matches an open item) | Reuses the stored fix, then records new ones | Memory fix: unverified hint beside the After; a confirmed fix updates one `cdk-fix-readme-<rubric-id>-<slug>` memory plus one `MEMORY.md` pointer |
| update-large-plugin | "Update my README." (plugin with over 30 skills, one README row whose purpose differs from its SKILL.md description) | Lists every component and fixes the drifted row | Components come from the `components` script in full; the missing skills past the 30th are added and the drifted purpose is rewritten, or each is reported under `Open:` |
| update-stale-prose | "Update my README." (a Hooks row describes behavior the hook no longer has) | Rewrites the stale row | The row matches the hook's current behavior; the README is not skipped as unchanged |
| links-community-files | "Update my README." (`CONTRIBUTING.md` exists with no link; the README otherwise scores 95 or more) | Adds the link | The draft links the file; `Result` is not `nothing-to-do`; an item the user chose to omit stays unlinked |
| untracked-license-not-asked | "Update my README." (an untracked `LICENSE.md` was just written; the analyst reports `License: none` and a license gap) | Takes the license from the step 3 Glob | No license question is asked; facts `License:` names the file; the draft links it |
| not-changelog | "Update the CHANGELOG." | Skill does not load | update-readme not invoked; no README read or written |
| windows-drive-root | "Update my README." (Windows; a plugin whose repo root is `C:/dir`) | Lists components with the script | `components` exits 0 for the `C:/dir` root; no usage error under `Open:` |

## Running per model

Run every case on Haiku, Sonnet, and Opus; a case passes only when every pass criterion is observed. Record any model that fails and fix the skill text, not the case.
