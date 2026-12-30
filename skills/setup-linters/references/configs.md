# Configs

## Contents

- Recommended configuration · Config files and defaults · Setup choices · YAML alignment · Sources

## Recommended configuration

Identify it for every linter the run chose or kept, before anything is written. Each linter passes these fields to `plan` (`flow.md` `## Plan`), which prints them as one line:

- `types`: the file types the tool handles in this repo, by their `tools.md` names, the types of the files in `create` included; never empty.
- `keys`: the keys to write with their values; empty prints `tool defaults`.
- `ignores`: the ignore paths, each with the setting that holds it, and each path the planned install will create and the tool would read, by name and marked `(after install)`, such as `node_modules/ (after install)` and `package-lock.json (after install)` for npm. Never a placeholder such as "paths found after install"; empty prints `none needed`.
- `aligned`: the formatter it follows, or `null`.
- `config`: `new` when this run writes the tool's config for the first time, `changed` when it overwrites or extends one, `kept` when it leaves one as it is, `none` when the tool has no config file.
- `source` and `read`: the official URL, and `true` when this run read that page, `false` for the catalog line; `source` is `null` unless `config` is `new`.

1. Take the tool's line in `## Config files and defaults`. For each tool whose config this run writes for the first time, read its page in `## Sources` and check the line against it: the official docs win over the catalog, and an entry in `keys` names the difference. A page that cannot be read (no web access, a denied prompt) → use the catalog line. The line then ends `source: <URL> (read)` or `source: <URL> (catalog)`. A run that writes no new config reads nothing.
2. Replace its choices with the answers of `## Setup choices`.
3. Apply the formatter's values (`formatter-conflicts.md`, `## YAML alignment`); on a clash the alignment wins over the catalog, and a value the user wrote wins over both.
4. Add the paths `ignore-paths` found for the file types it reads (`ignores.md` `## How the paths are found`). Add the `(after install)` paths to the plan only: the ignore step writes what `ignore-paths` finds then, nothing else.
5. Drop what the no-redundant rule drops; ignore paths stay.

What counts as recommended, in this order: the tool's official docs, a published standard the tool implements (such as PER Coding Style), then the tool's own defaults. A blog post or another project's config never counts.

A tool the user named that has no catalog line → read its official docs for the recommended config, its ignore setting, and its check command, and cite the URL. No official source found or no web access → tool defaults, no invented key, and an `Open:` item "recommended configuration not verified: <tool>"; when a file is still written for its ignore paths, `source` is the package's registry page with `read` `false`.

## Config files and defaults

Format: tool — config file — recommended defaults — check command. `<x>` = the exec form for installed binaries from `flow.md` `## Package manager` (`npx --no-install`, `pnpm exec`, `yarn`, `bunx --no-install`). Preference `.jsonc` > `.json` > `.yaml`. A tool that supports none of these uses its native format, as listed. Configured = any config file the tool reads already exists, including a `package.json` key; a tool whose default is `none` also counts when it is installed; `.editorconfig` alone never counts. A binary found only by `command -v` belongs to the machine, not the repo: it fills a role only when it is the role's first candidate and no config or manifest in the repo names another one, so every machine reaches the same tools. mypy never counts by its binary alone. `none` = tool defaults are the recommendation: no default keys, and no question unless `## Setup choices` has a row for the tool; a config holding only the `ignores.md` entries, a setup choice, or the formatter-derived values is still created when the tool reads them only from a config file. Each default below is the first option of its `## Setup choices` row; another answer replaces it. Write only what `SKILL.md` Rules "No redundant config" allows. An existing config is reconciled per `flow.md` `## Reconcile`: a difference from these defaults asks `Overwrite` | `Keep` in a run that adds a tool, and is kept and reported with no question in a re-run that adds none. A present formatter adds the disables in `formatter-conflicts.md` on top.

Location: npm-tool configs and ignore files go in the package dir, all other configs and ignore files at the git root; an existing file stays where it is.

- ESLint — `eslint.config.mjs` (flat config is JavaScript only) — `defineConfig` with `@eslint/js` recommended on `**/*.{js,mjs,cjs}` (`**/*.{js,mjs,cjs,jsx}` when `.jsx` files exist) and `globals` for the runtime (`globals.node`, `globals.browser`). TS files → add `tseslint.configs.recommended` from `typescript-eslint`. JSX files → `languageOptions.parserOptions.ecmaFeatures.jsx: true` on `**/*.jsx`. JSON linted → `import json from '@eslint/json'`, then `{ files: ['**/*.json', '**/*.webmanifest'], ignores: jsoncFiles, plugins: { json }, language: 'json/json', extends: ['json/recommended'] }`, and the same with `files: jsoncFiles`, `language: 'json/jsonc'`, and `languageOptions: { allowTrailingCommas: true }`, where `const jsoncFiles = ['**/*.jsonc', '**/tsconfig*.json', '**/jsconfig*.json', '**/.vscode/*.json', '**/devcontainer.json']` (files that allow comments); `json5` files → the same on `**/*.json5` with `language: 'json/json5'`. Write only the blocks, and the `jsoncFiles` patterns, whose files exist; none → no `ignores: jsoncFiles`. The `recommendedTypeChecked` choice goes in one block instead: `{ files: ['**/*.{ts,mts,cts,tsx}'], extends: [tseslint.configs.recommendedTypeChecked], languageOptions: { parserOptions: { projectService: true } } }`. — `<x> eslint .`.
- Stylelint — `.stylelintrc.json` — `{ "extends": ["stylelint-config-standard"] }`; SCSS files → also `"overrides": [{ "files": ["**/*.scss"], "extends": ["stylelint-config-standard-scss"] }]`; Less files → also an override `{ "files": ["**/*.less"], "customSyntax": "postcss-less" }` — `<x> stylelint "**/*.{css,scss,less}"` (only the extensions present).
- markdownlint-cli2 — `.markdownlint-cli2.jsonc` — `"config": { "MD013": false, "MD024": false, "MD025": false, "MD031": false, "MD032": false, "MD033": false, "MD041": false, "MD047": false }` (`default: true` is the default, so it is not written), each rule commented with its name (line-length, no-duplicate-heading, single-h1, blanks-around-fences, blanks-around-lists, no-inline-html, first-line-h1, single-trailing-newline; MD047 is off so Markdown files end without a final newline). MD013 is off because prose is not wrapped, so long lines are expected; markdownlint-cli2 is the only Markdown linter; a present Prettier config adds its `formatter-conflicts.md` entry, which already turns off MD013, MD031, and MD032, so a new config leaves those three out — `<x> markdownlint-cli2 "**/*.md"`; fix mode `<x> markdownlint-cli2 --fix "**/*.md"`; `.markdown` files exist → `"**/*.{md,markdown}"` in both.
- yamllint — `.yamllint.yaml` (YAML only) — the `## YAML alignment` config: `extends: default`, line length off, formatter-controlled rules written only where they differ from yamllint's defaults — `yamllint --strict .` (warnings fail).
- hadolint — `.hadolint.yaml` (YAML only) — `ignored:` system package pins `DL3008` (apt-get), `DL3018` (apk), `DL3033` (yum), `DL3037` (zypper), `DL3041` (dnf); package-manager pins `DL3013` (pip), `DL3016` (npm), `DL3028` (gem), `DL3062` (go), `DL3068` (pecl), `DL3069` (composer), `DL3070` (pie). Base image rules `DL3006` (untagged) and `DL3007` (`:latest`) stay on. The file starts with `---`, so the yamllint config of this skill accepts it; leave it out only when yamlfmt strips it (`## YAML alignment`) — `hadolint <Dockerfiles from the detect step>`.
- ShellCheck — `.shellcheckrc` — none — `shellcheck <shell files and Bats files from detect Lists:>` (it reads `.bats` by extension); `.husky/` hooks without a `#!` line in their own run: `shellcheck -s sh <files>`.
- Ruff (lint) — `ruff.toml`, or `[tool.ruff]` in `pyproject.toml` — none (Ruff's default rule set is the recommendation) — `ruff check --no-cache .`.
- Flake8 — `.flake8` — none — `flake8 .`.
- mypy — `mypy.ini`, or `[tool.mypy]` in `pyproject.toml` — none — `mypy --cache-dir /dev/null .`.
- PHPStan — `phpstan.neon.dist` (NEON only; PHPStan also reads `phpstan.neon`, `phpstan.dist.neon`) — `parameters: { level: 5, paths: [<dirs holding PHP files, for example src, app, tests>] }` — `vendor/bin/phpstan analyse --no-progress`.
- PHP_CodeSniffer — `phpcs.xml.dist` (XML only; phpcs also reads `.phpcs.xml`, `phpcs.xml`, `.phpcs.xml.dist`) — `<ruleset>` with `<file>` per PHP source dir and `<rule ref="PSR12"/>` (it already sets a 120-column soft limit), plus the three excludes of `formatter-conflicts.md` when PHP-CS-Fixer writes PER-CS — `vendor/bin/phpcs`.
- `dotnet format` — `.editorconfig` (the repo's own file; never written here) — none — `dotnet format style --verify-no-changes`, `dotnet format analyzers --verify-no-changes`.
- HTMLHint — `.htmlhintrc` — none — `<x> htmlhint "**/*.{html,htm}"`.
- golangci-lint — `.golangci.yaml` (also read: `.golangci.yml`, `.golangci.toml`, `.golangci.json`) — none (the standard linter set is the default; a file written for another reason starts with the required `version: "2"`) — `golangci-lint run`.
- `go vet` — no config — `go vet ./...`.
- xmllint — no config — `xmllint --noout <XML files>`.
- Taplo (check) — `.taplo.toml` — none — `<x> taplo check` (via the package-manager exec form when installed from npm, else `taplo …`).
- actionlint — `.github/actionlint.yaml` — none — `actionlint` (no arguments: it finds the workflows).
- SQLFluff — `.sqlfluff` — `[sqlfluff]` with `dialect = <dialect>`; a `dialect` already set is kept with no question, else the `## Setup choices` answer (`sqlfluff dialects` lists them) — `sqlfluff lint .`.
- TFLint — `.tflint.hcl` — none — `tflint --recursive`.
- Clippy — no config — `cargo clippy -- -D warnings`.
- RuboCop — `.rubocop.yml` — `AllCops: {NewCops: enable}` (without it every run warns about pending cops) — `rubocop`.
- Checkstyle — no config — `checkstyle -c /google_checks.xml <Java files>` (the bundled Google ruleset).
- ktlint (lint) — `.editorconfig` (the repo's own file; never written here) — none — `ktlint`.
- SwiftLint — `.swiftlint.yml` — `strict: true` — `swiftlint lint`.
- Vue — ESLint config gains `...pluginVue.configs['flat/recommended']` for `**/*.vue`, after the TypeScript configs; with typescript-eslint, then also `{ files: ['**/*.vue'], languageOptions: { parserOptions: { parser: tseslint.parser } } }`; formatter conflicts per `formatter-conflicts.md`.
- Svelte — ESLint config gains `svelte.configs.recommended` after the other configs; with typescript-eslint, then also `{ files: ['**/*.svelte', '**/*.svelte.ts'], languageOptions: { parserOptions: { parser: tseslint.parser } } }`; formatter conflicts per `formatter-conflicts.md`.
- Astro — ESLint config gains `...eslintPluginAstro.configs.recommended`; formatter conflicts per `formatter-conflicts.md`.
- Buf (lint) — `buf.yaml` — none (a bare `version: v2` changes nothing; an `excludes` entry needs the file, which then starts with `version: v2`) — `<x> buf lint`.
- clang-tidy — `.clang-tidy` — none — `clang-tidy -p . <C/C++ sources>`; no `compile_commands.json` in the repo or `build/` → skip and list `Open:` (CMake: `-DCMAKE_EXPORT_COMPILE_COMMANDS=ON`).
- Luacheck — `.luacheckrc` — none (`max_line_length` 120) — `luacheck .`.

## Setup choices

Asked at step 4, before the plan is printed: one question per row that applies, at most 4 per call (more → further calls), each with the `grill.md` score table and neutral descriptions of the same length. No row for a tool → no question.

- Recommended is not fixed here: the option with the highest `grill.md` total is Recommended and comes first in the question; an equal top total goes to the catalog default or, when the default is not among the tied options, to the earliest of them in the row. Top two ≤5 points apart → still mark the top total, and say "close call".
- The totals come from the repo facts and the tool's docs. That an option is this skill's default is never a criterion, a score, or a stated reason.
- `--yes` asks nothing, takes the catalog default (the first option of the row), and lists it under `Choices:` as `default`.

| Tool | Choice | Options, default first | When asked |
| --- | --- | --- | --- |
| typescript-eslint | Config | `recommended` \| `strict` \| `recommendedTypeChecked` | TypeScript files |
| markdownlint-cli2 | Rules off | the eight \| MD013 and MD047 only \| none | Markdown files |
| yamllint | Unneeded quotes | not checked (no `quoted-strings` key) \| error (`quoted-strings: {required: only-when-needed}`) | YAML files |
| hadolint | Package pins | not required (the twelve `ignored` rules) \| required (`ignored: []`) | Dockerfiles |
| PHPStan | Level | 5 \| `max` \| 0 | PHPStan chosen |
| mypy | Strictness | defaults \| `strict = true` | mypy chosen |
| SwiftLint | Warnings | fail (`strict: true`) \| pass (`strict: false`) | Swift files |
| SQLFluff | Dialect | the one the repo's files or dependencies show, when they show one \| `ansi` \| `Name a dialect` (typed through Other) | SQL files |

- Asked only for a tool with no config on disk, and for a project package (npm, Composer) only in the run that installs it, so a re-run asks nothing.
- A project package installed earlier with no config → its own defaults, no key written; ESLint and PHPStan need a config to run → the catalog default.
- typescript-eslint counts as its own tool inside `eslint.config.*`: TypeScript added later → asked in the run that installs it, and its block is appended.
- For a tool set up before this run, a row's key in its config, whatever its value and also when absent, is an answer already given: no difference, no question.
- A value the alignment rules derive from the formatter is not a choice: skip the row, say so in the plan, and report it as `derived`.
- An answer that needs no key in a native tool is recorded with the smallest valid file, so the next run sees it: `mypy.ini` with an empty `[mypy]`, `.flake8` with an empty `[flake8]`, `.hadolint.yaml` with `ignored: []`, `.swiftlint.yml` with `strict: false`. This record is an exception to the no-redundant rule.

## YAML alignment

yamllint is written to agree with the repo's YAML formatter on every setting the formatter controls, with line length off. The file starts with `---`, then one comment line, and uses flow mappings without inner spaces (`{key: value}`). On the first write, check each key against the page `## Recommended configuration` step 1 reads; a page that cannot be read → the lines below apply.

- `.yamllint.yaml`: `extends: default`, then `rules:` with `line-length: disable`, `truthy: {check-keys: false}` only when GitHub Actions workflows exist (their `on:` key passes), `indentation: {spaces: 2}`; `quoted-strings: {required: only-when-needed}` only when the setup choice is `error` (a plain string in quotes then becomes a `--strict` error the skill reports under `Open:` and never auto-fixes, because no formatter removes the quotes); `document-start` (written only for a yamlfmt that strips `---`, below), `comments` (2 spaces), `indent-sequences` (true), `new-lines` (unix), and `empty-lines` (max 2) stay at their defaults and are not written.
- A `.yamlfmt*` file exists → derive the values from it (indent, `pad_line_comments`, `line_ending`; a key it leaves out counts as yamlfmt's default). A yamllint config already on disk gains only a missing value that the yamlfmt file sets itself; a clash with a yamlfmt default (such as one space before a comment) changes nothing. A conflict between the two files → never overwrite; add an `Open:` item naming the key and the fix. All keys agree → the pair is aligned, with no `Open:` item.
- That file lacks `include_document_start: true` → yamlfmt strips `---`, which `yamllint --strict` rejects. A yamllint config this run creates gets `document-start: disable` and leaves out its own `---`. One already on disk that does not turn `document-start` off is not changed: `Open:` item with the line `include_document_start: true` for the yamlfmt `formatter` block.
- Prettier formats YAML (no yamlfmt) → add `comments: {min-spaces-from-content: 1}` and `braces: {max-spaces-inside: 1}`, because Prettier writes one space before a comment it finds there and one inside `{ }`; leave `braces` out when the Prettier config sets `bracketSpacing: false` for YAML. Take `indentation: {spaces: <n>}` from the `tabWidth` Prettier uses for YAML (its config, else `.editorconfig` `indent_size`), 2 when neither sets it.
- A kept config with a line-length limit (`line-length` rule not `disable`) → `Open:` item to disable it.

## Sources

Official pages the catalog lines were checked against. Read a tool's page when this run writes its config for the first time (`## Recommended configuration` step 1), when the installed version rejects a key, or when the user asks why.

- ESLint <https://eslint.org/docs/latest/use/configure/configuration-files> · typescript-eslint <https://typescript-eslint.io/users/configs/> · JSON <https://github.com/eslint/json> · Vue <https://eslint.vuejs.org/user-guide/> · Svelte <https://sveltejs.github.io/eslint-plugin-svelte/user-guide/> · Astro <https://ota-meshi.github.io/eslint-plugin-astro/user-guide/>
- Stylelint <https://stylelint.io/user-guide/configure> · HTMLHint <https://htmlhint.com/usage/options/> · markdownlint-cli2 <https://github.com/DavidAnson/markdownlint-cli2>
- yamllint <https://yamllint.readthedocs.io/en/stable/rules.html> · hadolint <https://github.com/hadolint/hadolint> · ShellCheck <https://github.com/koalaman/shellcheck/blob/master/shellcheck.1.md> · actionlint <https://github.com/rhysd/actionlint/blob/main/docs/config.md>
- Ruff <https://docs.astral.sh/ruff/linter/> · Flake8 <https://flake8.pycqa.org/en/latest/user/options.html> · mypy <https://mypy.readthedocs.io/en/stable/config_file.html>
- PHPStan <https://phpstan.org/user-guide/rule-levels> · PHP_CodeSniffer <https://github.com/PHPCSStandards/PHP_CodeSniffer/wiki/Advanced-Usage>
- `dotnet format` <https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet-format> · golangci-lint <https://golangci-lint.run/docs/configuration/file/> · `go vet` <https://pkg.go.dev/cmd/vet>
- xmllint <https://gnome.pages.gitlab.gnome.org/libxml2/xmllint.html> · Taplo <https://taplo.tamasfe.dev/configuration/file.html> · SQLFluff <https://docs.sqlfluff.com/en/stable/configuration/index.html> · Buf <https://buf.build/docs/configuration/v2/buf-yaml/>
- TFLint <https://github.com/terraform-linters/tflint/blob/master/docs/user-guide/config.md> · Clippy <https://doc.rust-lang.org/clippy/configuration.html> · RuboCop <https://docs.rubocop.org/rubocop/configuration.html> · Checkstyle <https://checkstyle.org/google_style.html>
- ktlint <https://github.com/pinterest/ktlint> · SwiftLint <https://github.com/realm/SwiftLint> · clang-tidy <https://clang.llvm.org/extra/clang-tidy/> · Luacheck <https://luacheck.readthedocs.io/en/stable/config.html>
