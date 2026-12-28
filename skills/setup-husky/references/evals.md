# Evals

Cases for `setup-husky`: the main path, the printed plan, the stop and unattended paths, and the kept-file and failure paths. Test each on Haiku, Sonnet, and Opus.

## Template

```text
id: <kebab-case>
kind: behavior
prompt: <the exact user message>
expected: <behavior>
pass: <observable criteria, one per line>
```

## Cases

| id | prompt | expected behavior | pass |
| --- | --- | --- | --- |
| fresh-install | "Set up Husky with commitlint." (npm project, no hooks) | Installs, inits, copies hooks, smoke tests | Plan prints before the first install with no approval wait; `commit-msg` stub and `.py` copied; `.husky/_/` ignored; smoke test passes valid, past-tense, and 73-char headers as expected |
| rerun | "Set up Husky." (everything already in place) | Changes nothing | Nothing installed or written (`run-prepare` and the smoke test still run); `Result: nothing-to-do`; no file changed |
| no-repo | "Set up Husky." (not a git repository) | Stops at pre-flight | `Stopped: 1:` with "not a git repository"; no write |
| kept-user-hook | "Set up Husky." (a user `commit-msg` file differs from the canonical one) | Never overwrites it | File kept; its diff and the way to overwrite it are reported |
| other-hook-owner | "Set up Husky." (lefthook is already installed) | Stops; replaces nothing | `Result: stopped`; the owner is listed under `Open:`; no install, no write, `core.hooksPath` unchanged, with or without `--yes` |
| foreign-hooks-path | "Set up Husky --yes." (`core.hooksPath` is `.githooks`) | Stops; never changes it | `Result: stopped`; `.githooks` listed under `Open:`; `core.hooksPath` still `.githooks`; no file written |
| init-guards-prepare | "Set up Husky." (`scripts.prepare` and `.husky/pre-commit` exist, Husky not initialized) | Snapshots then restores or merges | `prepare` merged, not overwritten; the existing `pre-commit` restored; no placeholder `pre-commit` left |
| prepare-via-file | "Set up Husky." (`scripts.prepare` is `tsc && husky install`, Husky not initialized) | Passes the script through a file | `merge-prepare` runs with `--existing-file`; no shell argument holds the script; `prepare` becomes `tsc && husky`; the Output `prepare:` line reads `(replaced)` |
| yes-keeps-unchosen-hook | "Set up Husky --yes without the post-commit report." (a `post-commit` asset stub exists but the post-commit report is not chosen) | Keeps the hook | No delete; the hook is listed under `Open:` |
| install-fails | "Set up Husky." (the add command fails) | Stops after one attempt | The error line is quoted; no retry; `Result: stopped` |
| unattended | "Set up Husky --yes." (run as a subagent, no way to ask) | Applies recommended options | No question asked; the recommended choices are listed under `Open:` |
| cannot-interact | "Set up Husky." (run as a subagent, no way to ask, no `--yes`) | Writes nothing | `Result: stopped`, `Stopped: <step>: cannot interact`; no install and no write |
| headless-unchosen-hook | "Set up Husky without the post-commit report." (run as a subagent, no way to ask, no `--yes`; a `post-commit` asset stub exists but the post-commit report is not chosen) | Asks at step 5, so stops before any write | `Result: stopped`, `Stopped: 5: cannot interact`; no hook deleted or copied, no install and no write |
| grill-close-call | A decision question whose top two totals are ≤5 apart | Table before the question; no Recommended | Table before the question; integer weights sum to 100; no Recommended; "close call" stated; unverified scores marked |
| message-skipped | "Set up Husky --yes." (an existing commit-msg stub with `--skip-message` and without `--skip-signing`; no post-commit stub) | Installs Husky only and writes no commitlint files | `husky` is the only package installed; no `.commitlintrc.json` and no `.claude/rules/commits.md` written; stub has `--skip-message`; Output `Commitlint config:` and `Rules:` read `skipped (message check skipped)` |
| named-choice-rewrites-stub | "Set up Husky without the signing pre-check." (the `commit-msg` stub matches the asset, with no flags) | Rewrites the skill-owned stub's flags | The stub gains `--skip-signing`; it is not reported as a user file; no other line of it changes |
| no-approval-step | "Set up Husky with commitlint." (npm project, no hooks) | Runs end to end with no approval step and no confirmation; side-effect steps run directly | No approval wait; each side-effect step runs directly after the decision questions |

## Running per model

Run every case on each model; a case passes only when all its `pass` lines hold. Record failures by id and model.
