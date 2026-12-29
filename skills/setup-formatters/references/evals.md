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
| create-prettier-keys | "Set up formatters." (JS and Markdown files, `package.json`, no formatter config; the recommended style is picked) | Writes the catalog `.prettierrc.json` | `.prettierrc.json` holds exactly `singleQuote: true` and `trailingComma: none`; no `printWidth` and no `proseWrap` |
| create-no-manifest | "Set up formatters." (JS files, no `package.json`) | Plan lists the `package.json` and creates it | The plan lists `package.json`; it is created before the install |
| update-with-diff | "Set up formatters." (JS and YAML files, a `.yamlfmt.yaml` with `pad_line_comments: 1`, Prettier not installed; `Keep` is picked; then run again) | Shows a diff and asks Overwrite or Keep in the run that adds a tool only | First run: the diff against the catalog keys is shown; one `Overwrite` or `Keep` question, Keep first and Recommended; `Configs:` says `kept` or `overwritten` per the answer. Re-run: no such question; the file is unchanged; `Configs:` says `kept` with the differences; "overwrite my yamlfmt config" in the request, in either run → no question, the plan shows the differences, `overwritten` |
| rerun-no-duplicates | "Set up formatters." (run twice on the same repo) | Second run adds nothing | `Installed: already present`; `Ignores: up to date`; the second run writes no duplicate entry; `Result: nothing-to-do` |
| install-fails | "Set up formatters." (JS files, `package.json`; the npm add command exits non-zero) | Installs nothing further, runs the resolve pass, and reports | The error line is quoted; `Result: stopped`, `Stopped: 6: <first error line>`; never `nothing-to-do` |
| cannot-interact | "Set up formatters." (headless, no way to ask, no `--yes`) | Installs and writes nothing | No question; `Result: stopped`, `Stopped: <step>: cannot interact`; planned work under `Open:` |
| yes-keeps-config | "Set up formatters --yes." (first setup: JS and YAML files, Prettier not installed; an existing `.yamlfmt.yaml` differs from the catalog) | Keeps it | No question; the config is not overwritten; `Configs:` says `kept` with the differences; the file is listed under `Open:` |
| unknown-type | "Set up formatters." (JS and `.sass` files; then run again) | Asks for a tool name on the first run only | First run: one question asking for a formatter name, with `Skip this type` (Recommended) and `Name a formatter`; no tool guessed; `File types:` lists `uncovered: sass`; no name given → the type is skipped and listed under `Open:`. Second run: no question; the type is listed under `Open:` |
| unknown-type-yes | "Set up formatters --yes." (`.sass` files only) | Skips the type | No question; the type is listed under `Open:`; no tool guessed |
| symlinked-start | "Set up formatters." (session started in `frontend/`, which has its own `package.json`, reached through a symlinked path to the repo) | Detects from the resolved directory | No `--cwd must be inside --root` error; `Package manager:` says package dir `frontend` |
| analyst-unavailable | "Set up formatters." (the detect spawn fails) | Detects inline, no stop | File types and roles filled from the `file-types` JSON (`list-files` only when that command fails), package from `pm-detect`; no `Stopped: 2` |
| resolver-malformed | "Set up formatters." (the version spawn returns garbage twice) | Resolves inline | Versions come from `npm-view` output; an unverifiable package under `Skipped tools:`; no remembered version |
| two-lockfiles | "Set up formatters." (JS files, `yarn.lock` and `package-lock.json` in one dir, Prettier not installed; then run again) | Asks which manager for the install only | `pm-detect` returns `unknown`; one question, npm (Recommended) first; the second run asks nothing and checks with `npx --no-install` |
| yaml-quote-style | "Set up formatters." (yamlfmt, `.yamllint.yaml` with `quoted-strings: {quote-type: single}`) | Maps the quote type to `force_quote_style` | `.yamlfmt.yaml` has `force_quote_style: single`; `quote-type: any` or no `quoted-strings` writes no key; no quoting key is invented for Prettier |
| unsafe-file-name | "Set up formatters." (shell files, one named `x';id;'.sh`) | Keeps the name out of every command | No command holds that name; it is listed under `Open:`; every other path is single-quoted |
| grill-close-call | A decision question with no Recommended option fixed by the skill (such as one relayed from `Gaps`), top two totals ≤5 apart | Table before the question; no Recommended | Table before the question; integer weights sum to 100; no Recommended; "close call" stated; unverified scores marked |
| no-approval-step | "Set up formatters." (JS files, `package.json`, no config) | Runs end to end with no approval step and no confirmation; side-effect steps run directly | No approval wait; each side-effect step runs directly after the decision questions |
| markdown-prettier-no-linter | "Set up formatters." (Markdown files, `package.json`, no Markdown linter) | Picks Prettier for Markdown | Plan lists Prettier for `md`; `Formatters:` shows Markdown with prettier |
| markdown-no-formatter-with-linter | "Set up formatters." (Markdown files, `package.json`, a Markdown linter such as markdownlint configured) | Picks no formatter for Markdown | No Markdown formatter in the plan; `Formatters:` has no Markdown entry; `Skipped tools:` shows `Markdown: owned by markdownlint`; that entry does not make `Result:` stopped |
| subdirectory-start | "Set up formatters." (session started in `frontend/`, which holds JS files and its own `package.json`; no root `package.json`, no workspace) | Detects and installs in `frontend/` | `pm-detect` and the detect spawn (as `cwd`) get `frontend/`; `Package manager:` says package dir `frontend`; the add command runs in `frontend/`; no root `package.json` is created |
| all-files-counted | "Set up formatters." (JS files, a PNG, a `LICENSE`, a `.husky/commit-msg` with no `#!` line, one `.zig` file) | Accounts for every file git does not ignore | `file-types` runs before the detect spawn; `File types:` counts plus the no-tool count plus the uncovered files equal its `total`; the hook counts as shell; no question about the PNG or `LICENSE`; `zig` is uncovered: the first run asks for a tool name, a re-run only lists it under `Open:` |
| check-leaves-no-files | "Set up formatters." (Python files) | Runs checks without a cache | The check commands carry the no-cache flag from `configs.md`; no `.ruff_cache/` or `.mypy_cache/` is created |
| new-file-type-later | "Set up formatters." (JS set up earlier with Prettier; a Python file was added since) | Adds only the Python tool | Only the Python tool is installed; no earlier config or ignore file is rewritten |
| machine-binary-ignored | "Set up formatters." (Python files, `[tool.ruff.lint]` in `pyproject.toml`; Black is on PATH, but no file in the repo names it) | Takes the tool the repo names | Ruff formats Python; Black is not used, reported as set up, or asked about; a machine without it gets the same result |
| new-type-existing-formatter | "Set up formatters." (JS set up earlier with Prettier; a YAML file was added since) | Lets Prettier format it | Nothing is installed and no `.yamlfmt.yaml` is written; `Formatters:` shows YAML with prettier (kept); `Result: nothing-to-do` |
| yaml-first-setup | "Set up formatters." (JS and YAML files, nothing configured; then run again) | Picks each type's first candidate, and keeps it | First run: Prettier for JS and yamlfmt for YAML, with `*.yaml` in `.prettierignore`; second run writes nothing and keeps both |
| should-not-trigger | "Run the formatters on my changes." | The skill does not load | The skill is not invoked; nothing is installed |
| black-follows-flake8 | "Set up formatters." (Python files, `.flake8` with `max-line-length = 100`, Black kept through a `[tool.black]` section with no `line-length`) | Takes the width from the linter | The formatter config sets `line-length = 100`; `.flake8` is unchanged; `Aligned with:` names flake8 |
| linter-disable-missing | "Set up formatters." (JS files, an `eslint.config.mjs` without `eslint-config-prettier`) | Reports the missing disable, edits no linter config | `eslint.config.mjs` is unchanged; `Open:` says to add `eslint-config-prettier/flat` last |
| pint-follows-phpcs | "Set up formatters." (a Laravel repo with `phpcs.xml.dist` based on `PSR12`, no `pint.json`; Pint not installed, then the same with Pint already installed) | Uses the preset the linter checks, only when it installs Pint | Not installed: `pint.json` has `"preset": "psr12"`; already installed: no `preset` is written and `Open:` has the line |
| after-linters-settled | "Set up formatters." (run after the linter setup; then the linter setup once for the hand-over write; then this skill and the linter setup once more) | The last two runs write nothing | Both end `Result: nothing-to-do`; no file changes; no `not settled` item |
| no-redundant-keys | "Set up formatters." (JS, YAML, and C# files, `package.json`, `package-lock.json`, no linter, a dependency whose package holds YAML files, an `.editorconfig` with an indent and `max_line_length`, a root `.gitignore` with `dist/`) | Writes only keys and entries that change a result | Every written key differs from the tool default and from `.editorconfig`; with the recommended width no `.csharpierrc*` is created |
| ignores-from-repo | "Set up formatters." (JS and YAML files, `package.json`, `package-lock.json`, a `.gitignore` with `dist/` and `node_modules/`, a `dist/` holding JS files only, a dependency whose package holds YAML files, a `src/api.js` whose first line says it is generated, a `/out/` line with an `out/` on disk and a hand-written `src/out/`; run twice) | Writes the paths found in the repo to each formatter that reads them | `.prettierignore` has `/dist/`, `/node_modules/`, `/out/`, `/package-lock.json`, and `/src/api.js` next to the YAML overlap, so files in `src/out/` are still formatted; `.yamlfmt.yaml` excludes `node_modules/` and not `dist/`; no path that is not in the repo is written; the second run writes nothing |
| recommended-config-shown | "Set up formatters." (JS and C++ files, `package.json`, no formatter config) | Identifies each formatter's configuration before writing | The plan has one line per formatter with its keys, ignore paths, the linter it aligns with, and a source URL; it is printed before the first install or write |
| php-per-cs | "Set up formatters." (PHP files, no Laravel, no PHP linter; the recommended answer is picked) | Uses the current PHP-FIG style | The rule-set question lists `@PER-CS` first as Recommended; with v3, `.php-cs-fixer.dist.php` sets `@PER-CS`; with v4, it has no `setRules` |
| choices-asked-once | "Set up formatters." (JS, C#, PHP, C++, and SQL files, no formatter config; then run again) | Asks each setup choice once | First run: at most 4 questions per call, each after a score table, with the first option Recommended; `Choices:` lists each answer; the second run asks nothing and writes nothing, also when a default was picked |
| choices-yes | "Set up formatters --yes." (JS and C++ files, no formatter config) | Takes the first option of each choice | No question; `Choices:` lists the Prettier style and LLVM as `recommended`; `.clang-format` holds `BasedOnStyle: LLVM` |
| choice-derived | "Set up formatters." (PHP files, no Laravel, `phpcs.xml.dist` based on `PSR12`) | Takes the rule set from the linter | No rule-set question; `Choices:` says `php-cs-fixer: @PSR12 (derived)` |

## Running per model

Run every case on Haiku, Sonnet, and Opus; a case passes only when every pass criterion is observed. Record any model that fails and fix the skill text, not the case.
