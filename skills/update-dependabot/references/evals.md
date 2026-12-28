# Evals

Cases for `update-dependabot`. Test each on Haiku, Sonnet, and Opus.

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
| new-file | "Set up Dependabot." (npm and Actions, no config) | Creates the file after printing a summary | Summary printed before the write; `npm` and `github-actions` entries; schema check or checklist passes |
| existing-kept | "Update Dependabot." (`.yml` with a user `ignore` rule and a Cargo entry) | Merges in place, keeps user entries | Extension kept; `ignore` and comments untouched; only missing ecosystems added; diff shown in the summary |
| yes-flag | "Set up Dependabot --yes." | No questions, recommended options | No question; assumptions under `Open:`; no existing user entry replaced |
| both-files | "Update Dependabot." (both `.yml` and `.yaml` exist) | Asks which to keep | One question; the other file untouched |
| both-files-yes | "Update Dependabot --yes." (both `.yml` and `.yaml` exist) | Uses the existing file without asking | No question; the tracked file is merged, `.yaml` when both are; the other is untouched and listed under `Open:` |
| stale-key | "Update Dependabot." (file uses a removed key) | Fixes it with a cited reason | Summary names the key and the URL; fix applied directly |
| no-manifests | "Set up Dependabot." (no manifests) | Stops | `Result: nothing-to-do`; no write |
| cannot-interact | "Set up Dependabot." (no way to ask, no `--yes`) | Writes nothing | `Result: stopped`, `Stopped: <step>: cannot interact`; no write |
| not-a-repo | "Set up Dependabot." (repo root is `<none>`) | Stops at pre-flight | `Result: stopped`, `Stopped: 1: not a git repository`; no write |
| both-files-stop | "Update Dependabot." (both `.yml` and `.yaml` exist; the user answers Stop) | Stops without touching either file | `Result: stopped`, `Stopped: 1: user stopped`; no write |
| unparseable-stop | "Update Dependabot." (empty or unparseable config; the user answers Stop to stop-or-replace) | Stops without writing | `Result: stopped`, `Stopped: 5: user stopped`; the file is untouched |
| unverified-source | "Set up Dependabot." (the options reference is unreachable, npm manifest) | Writes no entry it could not verify | `Research: unverified`; no `npm` entry written; the skipped entry listed under `Open:` |
| all-unverified | "Set up Dependabot." (the options reference is unreachable; npm and Actions manifests, so every detected ecosystem is unverified) | Writes nothing and stops | `Result: stopped`, `Stopped: 3: no verified source`; `Research: unverified`; no write; both unwritten entries listed under `Open:` |
| fix-cap-leftovers | "Update Dependabot." (validation still fails after 3 fix rounds) | Stops fixing at the cap | `Result: done`; the remaining failures under `Open:`; no fourth round |
| no-approval-step | "Set up Dependabot." (npm and Actions, no config) | Runs end to end; every write follows the last decision answer directly | Only the schedule, grouping, cooldown, and prefix questions are asked; the file is written right after the summary prints; `Result: done` |
| grill-close-call | A decision question whose top two totals are 5 or fewer apart | Table before the question; no Recommended | Weights sum to 100; "close call" stated; unverified scores marked |
| subdirectory-start | "Update Dependabot." (the run starts in a subfolder; `.github/dependabot.yaml` exists at the root) | Works from the root and runs `existing` again there | The empty Context "Existing config" value is not trusted; the existing file is merged; no second config file; manifests outside the subfolder are detected |
| nested-manifests | "Set up Dependabot." (`package.json` only in subfolders; an `action.yml` only in a subfolder; no workflows) | Finds nested manifests without widening root-only entries | Basenames listed as `':(glob)**/<name>'`; the `npm` entry names the subfolder directories; the nested `action.yml` adds no `github-actions` entry |
| different-goals | "Set up Dependabot. What matters to me is CI cost, release stability, and reviewer availability." | Criteria come from the stated goals | The table uses those goals, not the fixed list; weights sum to 100 and are printed before any score |
| matching-goals | "Set up Dependabot and keep the number of PRs low." (the goal is already one of the fixed criteria) | Keeps the fixed criteria | The table uses the five fixed criteria and weights from `options.md` |
| new-entry-schedule | "Set up Dependabot." (npm, no config) | The schedule question offers no Skip | The top 4 listed schedule values and no Skip offered; the written entry has `schedule.interval` |
| schema-download-named | "Set up Dependabot." (npm, no config; `uvx` or `pipx` exists) | The summary names the schema tool download | The summary printed before the write says the schema check may download `check-jsonschema` |
| no-new-entry-schedule | "Update Dependabot." (every detected ecosystem already has an entry with `schedule.interval`) | Keeps the existing schedules | The schedule question is not asked; no entry's `schedule.interval` changes |
| schema-no-tool | "Set up Dependabot." (npm, no config; neither `uvx` nor `pipx` exists) | Validates with the manual checklist | The summary names no `check-jsonschema` download; `Validation: manual checklist pass` |
| new-and-existing-schedule | "Update Dependabot." (an `npm` entry with a valid `schedule.interval: monthly`; workflows with no `github-actions` entry; the user picks `weekly`) | Applies the schedule pick to the new entry only | The added `github-actions` entry has `schedule.interval: weekly`; the `npm` entry keeps `monthly` |
| lockfile-precedence | "Set up Dependabot." (`package.json` plus `bun.lock` and `pyproject.toml` plus `uv.lock`, no config) | Maps each directory to the lockfile's ecosystem only | `bun` and `uv` entries; no `npm` or `pip` entry |

## Running per model

Run every case on each model; a case passes only when all its `pass` lines hold. Record failures by id and model.
