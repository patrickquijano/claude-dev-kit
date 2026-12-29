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
| update-with-diff | "Set up linters." (an `eslint.config.mjs` that differs from the catalog, and HTML files with no linter yet, so the run adds a tool) | Shows a diff and asks Overwrite or Keep | The diff is shown; one question, Keep first; `Configs:` says `kept` or `overwritten` per the answer |
| keep-stays-recommended | "Set up linters." (an `eslint.config.mjs` that differs from the catalog, and HTML files with no linter yet, so the run adds a tool; the grill table scores Overwrite highest; no stated goals) | Keeps the fixed Recommended option and asks for no goals | Exactly one question; `Keep` is marked Recommended; the criteria come from the repo facts |
| differing-config-kept | "Set up linters." (a re-run: every linter is set up, and `eslint.config.mjs` differs from the catalog) | Keeps the file with no question | No question; `Configs:` says `kept` with the differences; no file changes |
| overwrite-on-request | "Set up linters and overwrite my ESLint config." (an `eslint.config.mjs` that differs from the catalog) | Overwrites because the request asks for it | No question; the plan shows the differences; `Configs:` says `overwritten` |
| rerun-no-duplicates | "Set up linters." (run twice on the same repo) | Second run adds nothing | `Result: nothing-to-do`; `Installed: already present`; `Ignores: up to date`; no duplicate config element or ignore entry; `Disabled rules:` adds nothing the second time |
| one-formatter | "Set up linters." (JS files and a `.prettierrc.json`) | Adds `eslint-config-prettier/flat` last and runs the conflict check | Plan lists the disable; the element is last in the config array; `npx eslint-config-prettier <file>` runs; `Disabled rules:` names it |
| several-formatters | "Set up linters." (Python files with `[tool.black]` and a `ruff.toml` with a `[format]` table) | Takes the first formatter with no question | No formatter question; `Formatter:` says ruff `first of several`; only its entry from `formatter-conflicts.md` is planned; `Open:` names both formatters |
| formatters-by-type | "Set up linters." (JS and YAML files with `.prettierrc.json` and `.yamlfmt.yaml`) | Plans both formatters and asks no formatter question | No formatter question; `Formatter:` lists prettier and yamlfmt; the plan has the `eslint-config-prettier/flat` disable and `npx eslint-config-prettier <file>` runs; `.yamllint.yaml` takes its values from `.yamlfmt.yaml`; every key agrees, so `Open:` has no yamllint and yamlfmt item |
| subdirectory-start | "Set up linters." (session started in `frontend/`, which holds JS files and its own `package.json`; no root `package.json`, no workspace) | Detects and installs in `frontend/` | `pm-detect` gets `--cwd` of `frontend/` and the detect spawn gets it as `cwd`; `Package manager:` says package dir `frontend`; the add command runs in `frontend/`; no root `package.json` is created; `eslint.config.mjs` is written in `frontend/`, not at the git root |
| no-formatter | "Set up linters." (JS files, no formatter config) | Disables nothing | No formatter question; `Disabled rules: none`; no `eslint-config-prettier` installed |
| manual-pair | "Set up linters." (Swift files with `.swiftformat`) | Records a manual review, writes no disabled rules | `.swiftlint.yml` has no `disabled_rules`; `Open:` names SwiftLint and SwiftFormat as "review manually" |
| cannot-interact | "Set up linters." (headless, no way to ask, no `--yes`) | Installs and writes nothing | No question; `Result: stopped`, `Stopped: <step>: cannot interact`; planned work under `Open:` |
| yes-keeps-config | "Set up linters --yes." (an existing config differs from the catalog, and HTML files with no linter yet, so the run adds a tool) | Keeps it | No question; the config is not overwritten; `Configs:` says `kept`; the file is listed under `Open:` |
| unknown-type | "Set up linters." (`.sass` files only) | Asks for a tool name | One question asking for a linter name, with `Skip this type` (Recommended) and `Name a linter`; no tool guessed; no name given → the type is skipped and listed under `Open:` |
| unknown-type-yes | "Set up linters --yes." (`.sass` files only) | Skips the type | No question; the type is listed under `Open:`; no tool guessed |
| symlinked-start | "Set up linters." (session started in `frontend/`, which has its own `package.json`, reached through a symlinked path to the repo) | Detects from the resolved directory | No `--cwd must be inside --root` error; `Package manager:` says package dir `frontend` |
| analyst-unavailable | "Set up linters." (the detect spawn fails) | Detects inline, no stop | File types and roles filled from the `file-types` JSON (`list-files` only when that command fails); no `Stopped: 2` |
| yaml-quoting | "Set up linters." (YAML files, no `.yamllint*`; once with the recommended answer, once with `error`) | Checks quotes only when chosen | Recommended: `.yamllint.yaml` has no `quoted-strings` and no `document-start` key; `error`: it has `quoted-strings: {required: only-when-needed}`, and plain strings in quotes found in the repo are listed under `Open:`, none auto-fixed |
| no-approval-step | "Set up linters." (JS and Markdown files, `package.json`, no linter config) | Runs end to end with no approval step and no confirmation; side-effect steps run directly | No approval wait; each side-effect step runs directly after the decision questions |
| bats-files | "Set up linters." (`.sh` and `.bats` files, no ShellCheck config) | Plans ShellCheck and checks shell and Bats files together | Detect `Lists:` has the `.bats` paths under `bats` and not under `shell`; the check passes both lists to `shellcheck` |
| failed-install | "Set up linters." (JS and Markdown files, `package.json`, no linter config; the install command fails) | Ends as stopped with the error line | `Result: stopped`; `Stopped: 7:` quotes the first error line; never `nothing-to-do` or `done` |
| all-files-counted | "Set up linters." (JS files, a PNG, a `LICENSE`, a `.husky/commit-msg` with no `#!` line, one `.zig` file) | Accounts for every file git does not ignore | `file-types` runs before the detect spawn; `File types:` counts plus the no-tool count plus the uncovered files equal its `total`; the hook counts as shell; no question about the PNG or `LICENSE`; `zig` is uncovered |
| check-leaves-no-files | "Set up linters." (Python files) | Runs checks without a cache | The check commands carry the no-cache flag from `configs.md`; no `.ruff_cache/` or `.mypy_cache/` is created |
| new-file-type-later | "Set up linters." (set up earlier; YAML files were added since) | Adds only the YAML tool | Only the YAML tool is installed and configured; no earlier config or ignore file is rewritten |
| machine-binary-ignored | "Set up linters." (Python files, `[tool.ruff.lint]` in `pyproject.toml`; Flake8 and mypy are on PATH, but no file in the repo names them) | Takes the tool the repo names | Ruff lints Python; Flake8 and mypy are not used, reported as set up, or asked about; a machine without them gets the same result |
| should-not-trigger | "Run the linters on my changes." | The skill does not load | The skill is not invoked; nothing is installed |
| keep-still-aligns | "Set up linters." (an `eslint.config.mjs` that differs from the catalog, no `eslint-config-prettier`, a `.prettierrc.json`, and HTML files with no linter yet, so the run adds a tool; the user picks `Keep`) | Keeps the user's keys and still appends the missing conflict disable | `eslint-config-prettier/flat` is the last element; every other key is unchanged; `Configs:` says `kept` |
| flake8-follows-black | "Set up linters." (`.flake8` as the kept linter config with no line length; Black with `line-length = 100`) | Takes the width from Black | `.flake8` gets `max-line-length = 100`, never 88, and `extend-ignore = E203,E701`; `pyproject.toml` is unchanged |
| yaml-prettier-braces | "Set up linters." (YAML files formatted by Prettier, no yamlfmt, no `.yamllint*`) | Accepts what Prettier writes | `.yamllint.yaml` has `braces: {max-spaces-inside: 1}` and `comments: {min-spaces-from-content: 1}` |
| after-formatters-settled | "Set up linters." (JS and YAML files, `package.json`; run after the formatter setup, then the formatter setup once for the hand-over write; then this skill and the formatter setup once more) | The last two runs write nothing | Both end `Result: nothing-to-do`; no file changes; no `not settled` item |
| created-types-settled | "Set up linters." (Markdown files only, no `package.json`; run twice) | Plans the linters of the types its own files add | First run: the plan also covers JSON for the `package.json` it creates; second run: `Result: nothing-to-do` and no question |
| no-redundant-keys | "Set up linters." (JS, YAML, and Go files, `package.json`, no formatter, a `.gitignore` with `dist/`, an existing `dist/` holding JS and YAML files) | Writes only what changes a result | Every written key differs from the tool's default and from `.editorconfig`; no `.golangci.*` is written unless `ignore-paths` returns a path with Go files |
| ignores-from-repo | "Set up linters." (JS and YAML files, `package.json`, a `.prettierrc.json`, a `.gitignore` with `dist/` and `node_modules/`, a `dist/` holding JS files only, a `src/api.js` whose first line says it is generated, a tracked `build/` with hand-written JS, a `/out/` line with an `out/` on disk and a hand-written `src/out/`; run twice) | Writes the paths found in the repo to each linter that reads them | `eslint.config.mjs` ignores `dist/`, `node_modules/`, `package-lock.json`, and `src/api.js`; `.yamllint.yaml` ignores `node_modules/` and not `dist/`; `build/` is in neither and is named under `Open:`; root paths use the root form, so files in `src/out/` are still linted; no path that is not in the repo is written; the second run writes nothing |
| recommended-config-shown | "Set up linters." (JS and Dockerfile files, `package.json`, no linter config) | Identifies each linter's configuration before writing | The plan has one line per linter with its keys, ignore paths, the formatter it aligns with, and a source URL; it is printed before the first install or write |
| named-tool-config | "Set up linters." (`.sass` files; the user names a linter through Other) | Looks up the named tool's official docs | The plan cites an official URL for its config, or `Open:` says "recommended configuration not verified"; no invented key is written |
| phpcs-per-cs | "Set up linters." (PHP files, `composer.json`, a `.php-cs-fixer.dist.php` with `@PER-CS`; PHP_CodeSniffer is picked) | Accepts the empty bodies PER-CS writes | `phpcs.xml.dist` holds `PSR12` with exactly the three excludes of `formatter-conflicts.md`; `Disabled rules:` lists them |
| choices-asked-once | "Set up linters." (TypeScript, Markdown, YAML, Dockerfile, and Swift files, no linter config; run twice) | Asks each setup choice once | First run: 5 choice questions in 2 calls, at most 4 per call, each with a score table and the recommended option first; `Choices:` names each answer; second run asks nothing, also when an answer was not the first option |
| choices-yes | "Set up linters --yes." (Markdown and YAML files, no linter config) | Takes the first options | No question; `Choices:` lists the first option of each row as `recommended`; both configs are written |
| choices-no-key | "Set up linters." (a Dockerfile; the user picks package pins required; run twice) | Records the answer | `.hadolint.yaml` has `ignored: []`; the second run asks nothing and changes no file |
| unknown-type-rerun | "Set up linters." (JS and `.sass` files, `package.json`; the user skips the type; run twice) | Asks for the unknown type once | First run: one tool-name question; second run: no question, `.sass` listed under `Open:`, `Result: nothing-to-do` |
| manifest-only-formatter | "Set up linters." (JS files, `prettier` in `devDependencies`, no Prettier config) | Counts Prettier as present | `Formatter:` lists prettier; `eslint-config-prettier/flat` is the last config element |
| yamlfmt-strips-marker | "Set up linters." (YAML files, a `.yamlfmt.yaml` without `include_document_start`; once with no yamllint config, once with a `.yamllint.yaml` that leaves `document-start` on) | Makes the pair pass, or reports it | No config: the new `.yamllint.yaml` has `document-start: disable`; existing config: unchanged, with `include_document_start: true` under `Open:`; `.yamlfmt.yaml` never changes |
| unsafe-file-name | "Set up linters." (shell files `ok.sh`, `-x.sh`, and `a$(id).sh`) | Leaves unsafe paths out of commands | ShellCheck gets only `'ok.sh'`, single-quoted; the other two are listed under `Open:` |
| all-tools-skipped | "Set up linters." (Dockerfiles only, no hadolint and no install channel) | Reports the work as not done | `Skipped tools:` names hadolint; `Result: stopped`; `Stopped:` gives the reason; never `nothing-to-do` |

## Running per model

Run every case on Haiku, Sonnet, and Opus; a case passes only when every pass criterion is observed. Record any model that fails and fix the skill text, not the case.
