# Ignores

Syntax and candidate paths for the ignore step (step 9). Look for each config in the git root and the package dir; `<entry>` is relative to the config's dir.

## Only what is not skipped already

Add a candidate path only when it exists, holds at least one file of a type this linter reads, and the linter does not skip it already. Already skipped = an entry in its ignore file or key covers the path, its row below lists the path, or, for a row that reads `.gitignore`, `check-ignore` (`commands.md`) matches the path. A tool with no row skips nothing. An entry already in a file stays. Configs this run writes get no option that reads an ignore file (such as `ignore-from-file`, `includeIgnoreFile`, or `"gitignore": true`); a user config keeps the ones it has, and what they match counts as skipped. `node_modules/` needs no such file when the tool does not skip it.

| Tool | Skips on its own | Reads `.gitignore` |
| --- | --- | --- |
| ESLint flat | `node_modules/`, `.git/` | no |
| Stylelint, HTMLHint | `node_modules/` | no |
| markdownlint-cli2, yamllint | nothing | no |
| Ruff | `.venv/`, `venv/`, `dist/`, `node_modules/`, `.mypy_cache/`, `.pytest_cache/`, `.ruff_cache/`, `site-packages/`, `_build/` | yes |
| Flake8 | `.git/`, `__pycache__/`, `.tox/`, `.nox/`, `.eggs/` | no |
| mypy | `node_modules/`, `site-packages/`, `__pycache__/`, dot directories | no |
| RuboCop | `node_modules/`, `tmp/`, `vendor/`, `.git/` | no |
| PHPStan, PHP_CodeSniffer | every path outside the `paths` or `<file>` dirs in the config | no |

## Syntax

Format: tool — config — add `<entry>` to — skip when. Append only missing entries; keep existing entries, order, and syntax form. An ignore file may be created for a tool the run chose or kept; a config in a form not listed or not parseable → report the file, skip it.

- markdownlint — `.markdownlintignore` — new line — never.
- markdownlint-cli2 — `.markdownlint-cli2.jsonc`, `.markdownlint-cli2.yaml` — `ignores` array — never.
- Stylelint — `.stylelintignore` — new line — never.
- ESLint legacy — `.eslintignore` — new line — an `eslint.config.*` exists (flat config never reads this file).
- ESLint flat — `eslint.config.*` — existing `globalIgnores([...])` call or ignores-only object; none → `{ ignores: ['<entry>'] }` as its own array element — never.
- yamllint — `.yamllint`, `.yamllint.yaml`, `.yamllint.yml` — `ignore:` in its existing form (block string or list); none → add a block string — never.
- Ruff `extend-exclude`, Flake8 `extend-exclude`, PHPStan `excludePaths.analyseAndScan`, PHP_CodeSniffer `<exclude-pattern>`.
- mypy — `exclude` regex in `mypy.ini` `[mypy]` or `[tool.mypy]`.
- Taplo — `.taplo.toml` — `exclude` glob array.
- SQLFluff — `.sqlfluffignore` — new line (gitignore syntax).
- RuboCop — `.rubocop.yml` — `AllCops: Exclude` list, with `inherit_mode: {merge: [Exclude]}`, because a written list replaces RuboCop's own.
- Buf — `buf.yaml` with `version: v2` — `modules: [{path: ., excludes: [<dir>]}]`.
- SwiftLint — `.swiftlint.yml` — `excluded:` list.
- Luacheck — `.luacheckrc` — `exclude_files` array of globs.
- ktlint — no ignore file: add `'!<glob>'` arguments to its check command.
- HTMLHint has no ignore file: add `--ignore "<pattern>,…"` to its check command.
- `dotnet format` takes `--exclude <paths>` on its check commands.
- hadolint, ShellCheck, `go vet`, xmllint, actionlint, TFLint, Clippy, Checkstyle, clang-tidy take explicit paths or run scoped to their project, so nothing to configure.

## Candidate paths

Offer only paths that exist. `bin/`, `build/`, and `out/` also need a matching line in the repo `.gitignore` (read it); they can hold source or committed scripts.

- Build output: `dist/`, `build/`, `out/`, `.next/`, `.nuxt/`, `.turbo/`, `bin/`, `obj/`, `target/`, `__pycache__/`, `.gradle/`, `.build/` (Swift).
- Coverage and caches: `coverage/`, `htmlcov/`, `.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/`, `.terraform/`.
- Vendored deps: `node_modules/`, `vendor/`, `.venv/`, `venv/`, `.pnpm-store/`, `Pods/`, `.bundle/`.
- Lockfiles: `package-lock.json`, `pnpm-lock.yaml`, `yarn.lock`, `bun.lock`, `composer.lock`, `Cargo.lock`, `Gemfile.lock`, `uv.lock`, `poetry.lock`, `.terraform.lock.hcl`.
- Generated hooks: `.husky/_/`.
