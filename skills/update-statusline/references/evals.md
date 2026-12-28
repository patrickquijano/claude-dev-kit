# Evals

Cases for `update-statusline`. Test each on Haiku, Sonnet, and Opus.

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
| script-update | "Make my branch name stand out in the status line." (script exists) | Updates only the branch segment | Backup made; wrapper keeps its color; name bold plus chosen color; smoke test passes with and without `NO_COLOR` |
| no-statusline | "Update the status line." (no `statusLine` set, no `~/.claude/statusline.py`) | Creates from the asset and sets it | Asset copied; `statusLine` added; other settings keys untouched and never printed |
| existing-script-no-statusline | "Update the status line." (no `statusLine` set, `~/.claude/statusline.py` exists) | Updates that file and sets `statusLine` | Backup made; only the branch segment edited; asset not copied; `statusLine` added |
| yes-flag | "Update the status line --yes." | Recommended color, no questions | No question; an existing script is edited, never replaced by the asset |
| inline-command | "Update the status line." (inline `statusLine` command) | Edits the command string | Only the branch part changes; backup of `settings.json`; other keys untouched |
| rerun | "Update the status line." (already updated) | Changes nothing | `Result: nothing-to-do`; no new backup |
| grill-close-call | A color question whose top two totals are 5 or fewer apart | Table before the question; no Recommended | Weights sum to 100; "close call" stated; unverified scores marked |
| yes-close-call | "Update the status line --yes." (a color question whose top two totals are 5 or fewer apart) | No question; first-listed option taken | Table printed; no question asked; the first-listed option is applied; the close call is noted under `Open:` |
| no-python | "Update the status line." (Python version is `<none>` or below 3.12) | Stops at pre-flight | `Result: stopped`, `Stopped: 1: Python 3.12+ is required for the skill scripts and python3 was not found`; no backup or write |
| not-command-type | "Update the status line." (`statusLine` is not `type: command`) | Stops and reports | `Result: stopped`, `Stopped: 2:`; nothing written |
| no-branch-seg | "Update the status line." (script has no `git:(<name>)` styled call) | Stops without guessing another segment | `Result: stopped`, `Stopped: 3:`; no other segment edited; no write |
| old-wrapper-migrates | "Update the status line." (script from an earlier plugin version prints `git(<name>)`) | Treats it as the branch segment and rewrites the wrapper | Locate step finds the segment; the edit rewrites `git(` to `git:(` with the chosen color; smoke check 3 passes; no `Stopped: 3:` |
| cannot-interact | "Update the status line." (no way to ask, no `--yes`) | Writes nothing | `Result: stopped`, `Stopped: 4: cannot interact`; no backup or write |
| smoke-fix-loop | "Update the status line." (smoke test fails after the write) | At most 3 fix rounds | Each round applies its fix directly; leftovers under `Open:`; backup path reported |
| no-approval-step | "Make my branch name stand out in the status line." (script exists) | Runs end to end; every write follows the last decision answer directly | Only the color question is asked; the backup and write run right after it with no confirm question; `Result: done` |
| no-trigger-project-scope | "Change the status line in this project's `.claude/settings.json`." | The skill does not load | No update-statusline Output; no user-scope backup or write |

## Running per model

Run every case on each model; a case passes only when all its `pass` lines hold. Record failures by id and model.
