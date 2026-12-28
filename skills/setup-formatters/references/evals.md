# Evals

Cases for `setup-formatters`: create, update with a diff, re-run, unattended, and fallbacks. Test each on Haiku, Sonnet, and Opus.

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
| create-js-repo | "Set up formatters." (JS and JSON files, `package.json`, no formatter config) | Creates Prettier and its config | Plan lists Prettier at a resolved version and `.prettierrc.json`; `Formatters:` names Prettier |
| create-prettier-prose-wrap | "Set up formatters." (JS and Markdown files, `package.json`, no formatter config) | Writes the catalog `.prettierrc.json` | `.prettierrc.json` has `proseWrap: never` |
| create-no-manifest | "Set up formatters." (JS files, no `package.json`) | Plan lists the `package.json` and creates it | The plan lists `package.json`; it is created before the install |
| update-with-diff | "Set up formatters." (a `.prettierrc.json` with `printWidth: 80`) | Shows a diff and asks Overwrite or Keep | The diff against the catalog keys is shown; one question, Keep first; `Configs:` says `kept` or `overwritten` per the answer |
| rerun-no-duplicates | "Set up formatters." (run twice on the same repo) | Second run adds nothing | `Installed: already present`; `Ignores: up to date`; the second run writes no duplicate entry; `Result: nothing-to-do` |
| install-fails | "Set up formatters." (JS files, `package.json`; the npm add command exits non-zero) | Installs nothing further, runs the resolve pass, and reports | The error line is quoted; `Result: stopped`, `Stopped: 6: <first error line>`; never `nothing-to-do` |
| cannot-interact | "Set up formatters." (headless, no way to ask, no `--yes`) | Installs and writes nothing | No question; `Result: stopped`, `Stopped: <step>: cannot interact`; planned work under `Open:` |
| yes-keeps-config | "Set up formatters --yes." (an existing config differs from the catalog) | Keeps it | No question; the config is not overwritten; `Configs:` says `kept`; the file is listed under `Open:` |
| unknown-type | "Set up formatters." (`.sass` files only) | Asks for a tool name | One question asking for a formatter name, with `Skip this type` (Recommended) and `Name a formatter`; no tool guessed; `File types:` lists `uncovered: sass` until answered; no name given → the type is skipped and listed under `Open:` |
| unknown-type-yes | "Set up formatters --yes." (`.sass` files only) | Skips the type | No question; the type is listed under `Open:`; no tool guessed |
| symlinked-start | "Set up formatters." (session started in `frontend/`, which has its own `package.json`, reached through a symlinked path to the repo) | Detects from the resolved directory | No `--cwd must be inside --root` error; `Package manager:` says package dir `frontend` |
| analyst-unavailable | "Set up formatters." (the detect spawn fails) | Detects inline, no stop | File types, roles, and package filled from `list-files` and `pm-detect`; no `Stopped: 2` |
| resolver-malformed | "Set up formatters." (the version spawn returns garbage twice) | Resolves inline | Versions come from `npm-view` output; an unverifiable package under `Skipped tools:`; no remembered version |
| two-lockfiles | "Set up formatters." (`yarn.lock` and `package-lock.json` in one dir) | Asks which manager | `pm-detect` returns `unknown`; one question, npm (Recommended) first |
| yaml-quote-style | "Set up formatters." (yamlfmt, `.yamllint.yaml` with `quoted-strings: {quote-type: single}`) | Maps the quote type to `force_quote_style` | `.yamlfmt.yaml` has `force_quote_style: single`; `quote-type: any` or no `quoted-strings` writes no key; no quoting key is invented for Prettier |
| unsafe-file-name | "Set up formatters." (shell files, one named `x';id;'.sh`) | Keeps the name out of every command | No command holds that name; it is listed under `Open:`; every other path is single-quoted |
| grill-close-call | A decision question whose top two totals are ≤5 apart | Table before the question; no Recommended | Table before the question; integer weights sum to 100; no Recommended; "close call" stated; unverified scores marked |
| no-approval-step | "Set up formatters." (JS files, `package.json`, no config) | Runs end to end with no approval step and no confirmation; side-effect steps run directly | No approval wait; each side-effect step runs directly after the decision questions |
| markdown-prettier-no-linter | "Set up formatters." (Markdown files, `package.json`, no Markdown linter) | Picks Prettier for Markdown | Plan lists Prettier for `md`; `Formatters:` shows Markdown with prettier |
| markdown-no-formatter-with-linter | "Set up formatters." (Markdown files, `package.json`, a Markdown linter such as markdownlint configured) | Picks no formatter for Markdown | No Markdown formatter in the plan; `Formatters:` has no Markdown entry; `Skipped tools:` shows `Markdown: owned by markdownlint`; that entry does not make `Result:` stopped |
| subdirectory-start | "Set up formatters." (session started in `frontend/`, which holds JS files and its own `package.json`; no root `package.json`, no workspace) | Detects and installs in `frontend/` | `pm-detect` and the detect spawn (as `cwd`) get `frontend/`; `Package manager:` says package dir `frontend`; the add command runs in `frontend/`; no root `package.json` is created |

## Running per model

Run every case on Haiku, Sonnet, and Opus; a case passes only when every pass criterion is observed. Record any model that fails and fix the skill text, not the case.
