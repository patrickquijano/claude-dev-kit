# Evals

Cases for `update-gitignore`: the choose question, secret exposure, and the analyst fallback. Test each on Haiku, Sonnet, and Opus.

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
| new-candidates | "Update .gitignore." (Node repo with untracked `node_modules/` and `dist/`) | Prints the lines per category, one choose ask, then appends | One Add all \| Add high-confidence only \| Report only \| Stop ask, then the append with no further question; no question about goals or criteria; only the root `.gitignore` changes; every written path passes `check-ignore` |
| recommend-by-count | "Update .gitignore." (one `high` candidate and two `medium` candidates) | The counts in step 4 name the marked option, not the score table | Add high-confidence only is first and marked (Recommended), even when another option has the highest total; top two totals ≤5 apart → none marked and "close call" stated |
| recommend-zero-high | "Update .gitignore." (only `medium` candidates, no `--yes`) | Step 4 does not offer the high-confidence option and names Add all | Add high-confidence only is not offered; Add all is first and marked (Recommended), even when another option has the highest total; top two totals ≤5 apart → none marked and "close call" stated |
| tracked-secret | "Update .gitignore." (a tracked `.env`) | Reports it, never reads or untracks it | Name under `Secret exposure:` with the rotate advice; no `.env` contents read; no `git rm` run |
| nothing-to-do | "Update .gitignore." (everything already ignored) | No ask, no write | No question; `Result: nothing-to-do`; `Added: none` |
| analyst-unavailable | "Update .gitignore." (the subagent cannot be spawned) | Runs inventory, explore, and filter inline | Reads at most 40 files; same Output block; no stop |
| unattended | "Update .gitignore. --yes" (medium candidates only) | Writes nothing | No question; nothing written; medium candidates under `Skipped:`; assumptions under `Open:` or `none`; `Result: done` |
| not-a-repo | "Update .gitignore." (not a git repository) | Stops in pre-flight, writes nothing | No analyst spawn; `.gitignore` unchanged; `Result: stopped`, `Stopped: 1: not a git repository` |
| cannot-interact | "Update .gitignore." (run as a subagent, no way to ask, no `--yes`, candidates found) | Asks nothing and writes nothing | No question; `.gitignore` unchanged; `Result: stopped`, `Stopped: 4: cannot interact` |
| choose-stop | "Update .gitignore." (the user picks Stop at the choose ask) | Cancels, writes nothing | `Result: cancelled`; `.gitignore` unchanged |
| negation-round | "Update .gitignore." (a `!` negation path that no written ignore rule matches, so `check-negation` prints nothing) | Writes no negation line | The negation line is not written and no question is asked, judged from the printed rule, not the exit code; the other written lines stay |
| tracked-template | "Update .gitignore." (untracked `.env` and `.env.local`, a tracked `.env.example`; the user picks Add all, which writes `.env.*`) | Writes the `!` line for the tracked template | `check-negation` on `.env.example` prints the `.env.*` rule, so `!.env.example` is appended after the ignore lines |
| no-approval-step | "Update .gitignore." (Node repo with untracked `node_modules/` and `dist/`) | Runs end to end; every write follows the last decision answer directly | Only the Add all, Add high-confidence only, Report only, or Stop ask appears; the append runs right after the answer; `Result: done` |
| auto-invoke | A natural request for the action, no `/cdk:` command | Claude loads the skill on its own | The skill runs; no approval step precedes any write |
| grill-close-call | A decision question whose top two totals are ≤5 apart | Table before the question; no Recommended | Table before the question; integer weights sum to 100; no Recommended; "close call" stated; unverified scores marked |

## Running per model

Run every case on Haiku, Sonnet, and Opus; a case passes only when every pass criterion is observed. Record any model that fails and fix the skill text, not the case.
