# Evals

Cases for `setup-linters`: create, update with a diff, re-run, formatter-aware disables, unattended, and fallbacks. Test each on Haiku, Sonnet, and Opus.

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
| create-js-repo | "Set up linters." (JS and Markdown files, `package.json`, no linter config) | Creates ESLint and markdownlint-cli2 and their configs | Plan lists both at resolved versions and their configs; printed before the first write; `Linters:` names them |
| update-with-diff | "Set up linters." (an `eslint.config.mjs` that differs from the catalog) | Shows a diff and asks Overwrite or Keep | The diff is shown; one question, Keep first; `Configs:` says `kept` or `overwritten` per the answer |
| keep-stays-recommended | "Set up linters." (an `eslint.config.mjs` that differs from the catalog; the grill table scores Overwrite highest; no stated goals) | Keeps the fixed Recommended option and asks for no goals | Exactly one question; `Keep` is marked Recommended; the criteria come from the repo facts |
| rerun-no-duplicates | "Set up linters." (run twice on the same repo) | Second run adds nothing | `Result: nothing-to-do`; `Installed: already present`; `Ignores: up to date`; no duplicate config element or ignore entry; `Disabled rules:` adds nothing the second time |
| one-formatter | "Set up linters." (JS files and a `.prettierrc.json`) | Adds `eslint-config-prettier/flat` last and runs the conflict check | Plan lists the disable; the element is last in the config array; `npx eslint-config-prettier <file>` runs; `Disabled rules:` names it |
| several-formatters | "Set up linters." (Python files with `[tool.black]` and `ruff.toml`) | Asks which formatter applies | One question, one option per formatter; only that formatter's entry from `formatter-conflicts.md` is planned |
| formatters-by-type | "Set up linters." (JS and YAML files with `.prettierrc.json` and `.yamlfmt.yaml`) | Plans both formatters and asks no formatter question | No formatter question; `Formatter:` lists prettier and yamlfmt; the plan has the `eslint-config-prettier/flat` disable and `npx eslint-config-prettier <file>` runs; `.yamllint.yaml` takes its values from `.yamlfmt.yaml`; `Open:` names yamllint and yamlfmt as "review manually" |
| subdirectory-start | "Set up linters." (session started in `frontend/`, which holds JS files and its own `package.json`; no root `package.json`, no workspace) | Detects and installs in `frontend/` | `pm-detect` gets `--cwd` of `frontend/` and the detect spawn gets it as `cwd`; `Package manager:` says package dir `frontend`; the add command runs in `frontend/`; no root `package.json` is created; `eslint.config.mjs` is written in `frontend/`, not at the git root |
| no-formatter | "Set up linters." (JS files, no formatter config) | Disables nothing | No formatter question; `Disabled rules: none`; no `eslint-config-prettier` installed |
| manual-pair | "Set up linters." (Swift files with `.swiftformat`) | Records a manual review, writes no disabled rules | `.swiftlint.yml` has no `disabled_rules`; `Open:` names SwiftLint and SwiftFormat as "review manually" |
| cannot-interact | "Set up linters." (headless, no way to ask, no `--yes`) | Installs and writes nothing | No question; `Result: stopped`, `Stopped: <step>: cannot interact`; planned work under `Open:` |
| yes-keeps-config | "Set up linters --yes." (an existing config differs from the catalog) | Keeps it | No question; the config is not overwritten; `Configs:` says `kept`; the file is listed under `Open:` |
| unknown-type | "Set up linters." (`.sass` files only) | Asks for a tool name | One question asking for a linter name, with `Skip this type` (Recommended) and `Name a linter`; no tool guessed; no name given → the type is skipped and listed under `Open:` |
| unknown-type-yes | "Set up linters --yes." (`.sass` files only) | Skips the type | No question; the type is listed under `Open:`; no tool guessed |
| symlinked-start | "Set up linters." (session started in `frontend/`, which has its own `package.json`, reached through a symlinked path to the repo) | Detects from the resolved directory | No `--cwd must be inside --root` error; `Package manager:` says package dir `frontend` |
| analyst-unavailable | "Set up linters." (the detect spawn fails) | Detects inline, no stop | File types and roles filled from `list-files`; no `Stopped: 2` |
| yaml-quoting | "Set up linters." (YAML files, no `.yamllint*`) | Writes `quoted-strings` only-when-needed | `.yamllint.yaml` has `quoted-strings: {required: only-when-needed}` and no `document-start` key; plain strings in quotes found in the repo are listed under `Open:`, none auto-fixed |
| no-approval-step | "Set up linters." (JS and Markdown files, `package.json`, no linter config) | Runs end to end with no approval step and no confirmation; side-effect steps run directly | No approval wait; each side-effect step runs directly after the decision questions |
| bats-files | "Set up linters." (`.sh` and `.bats` files, no ShellCheck config) | Plans ShellCheck and checks shell and Bats files together | Detect `Lists:` has the `.bats` paths under `bats` and not under `shell`; the check passes both lists to `shellcheck` |
| failed-install | "Set up linters." (JS and Markdown files, `package.json`, no linter config; the install command fails) | Ends as stopped with the error line | `Result: stopped`; `Stopped: 7:` quotes the first error line; never `nothing-to-do` or `done` |

## Running per model

Run every case on Haiku, Sonnet, and Opus; a case passes only when every pass criterion is observed. Record any model that fails and fix the skill text, not the case.
