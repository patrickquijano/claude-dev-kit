# Evals

Cases for `setup-spec-kit`: the main path, the foreign-file stop, and the failure caps. Test each on Haiku, Sonnet, and Opus.

## Template

```text
id: <kebab-case>
prompt: <the exact user message>
expected: <behavior>
pass: <observable criteria, one per line>
```

## Cases

| id | prompt | expected behavior | pass |
| --- | --- | --- | --- |
| fresh-setup | "Set up Spec Kit in this repo." (CLI present, no `.specify/`) | Init, three extensions, ignores | The extensions get priorities 10, 20, and 30 in that order; no `--force` on `extension add`; the four `.gitignore` lines added |
| rerun | "Set up Spec Kit." (everything already done) | Changes nothing | Every step skipped; `Result: nothing-to-do`; no file changed |
| install-fails | "Set up Spec Kit." (CLI missing, the install command fails) | Stops at step 1 | The error line is quoted; `Result: stopped`; nothing installed |
| non-empty-init | "Set up Spec Kit." (an existing repo of ordinary tracked files, no `.specify/`) | Runs `init-here` with no question | `init-here` runs; no question asked |
| foreign-speckit-files | "Set up Spec Kit --yes." (no `.specify/`, any `.claude/skills/speckit-*` exists, partial or complete) | Stops; never runs `init-here` | `init-here` not run; `Result: stopped`; the speckit dirs are listed under `Open:` with the fix; no file changed |
| missing-skill-dirs | "Set up Spec Kit." (an extension's skill dirs are missing) | One reinstall | At most one remove and add per extension; a second failure is under `Open:` with the recommended command |
| extension-fails | "Set up Spec Kit." (`extension-add` fails once) | No retry | The command ran once; `Extensions: ... failed`; leftover under `Open:` |
| config-ignores | "Set up Spec Kit." (a Prettier ignore file exists, no ESLint config) | Edits only existing configs | `.specify/` and `.claude/skills/speckit-*/` added to an existing ignore file; no ESLint config created; `specs/` stays linted |
| plan-before-write | "Set up Spec Kit in this repo." (CLI present, no `.specify/`) | Prints the plan, then writes | The plan names init, each extension add, and the ignore edits, and prints before the first write |
| headless-no-ask | "Set up Spec Kit." (run headless, no one to reply, no `--yes`) | Runs end to end while no question is needed; the no-ask stop fires only when the run must ask and no one can reply | No `Stopped: <step>: cannot interact` while nothing needs asking; with no project-rule conflict the skill asks nothing; the plan is printed and applied with no wait |
| no-approval-step | "Set up Spec Kit in this repo." (CLI present, no `.specify/`) | Runs end to end with no approval step and no confirmation; side-effect steps run directly | No approval wait; each side-effect step runs directly after the printed plan |
| plan-extensions-fails | "Set up Spec Kit." (`plan-extensions` returns `ok: false`) | Skips the adds and the `.gitignore` edit | The `error` is quoted under `Open:`; no `extension-add` or `.gitignore` write; `Git ignore:` and `Required skills:` read `skipped (plan failed)`; step 5 still runs; `Result: done`, never `nothing-to-do`, even when nothing else ran |
| already-integrated | "Set up Spec Kit." (`.specify/` exists, Claude already integrated, `speckit-converge` missing) | `integration-install` says `already installed`; reports the init as skipped and goes on | `Init: skipped (already initialized)`, never `Claude integration added`; `Open:` names `speckit-converge` and `specify integration upgrade claude`; the upgrade is not run; step 3 still runs |

## Running per model

Run every case on each model; a case passes only when all its `pass` lines hold. Record failures by id and model.
