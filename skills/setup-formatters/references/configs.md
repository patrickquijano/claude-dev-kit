# Configs

## Contents

- Recommended configuration · Config files and defaults · Setup choices · Overlaps · YAML alignment · Sources

## Recommended configuration

Identify it for every formatter the run chose or kept, before anything is written. Each formatter passes these fields to `plan` (`flow.md` `## Plan`), which prints them as one line:

- `types`: the file types the tool handles in this repo, by their `tools.md` names, the types of the files in `create` included; never empty.
- `keys`: the keys to write with their values; empty prints `tool defaults`.
- `ignores`: the ignore paths, each with the setting that holds it, and each path the planned install will create and the tool would read, by name and marked `(after install)`, such as `node_modules/ (after install)` and `package-lock.json (after install)` for npm. Never a placeholder such as "paths found after install"; empty prints `none needed`.
- `aligned`: the linter it follows, or `null`.
- `config`: `new` when this run writes the tool's config for the first time, `changed` when it overwrites or extends one, `kept` when it leaves one as it is, `none` when the tool has no config file.
- `source` and `read`: the official URL, and `true` when this run read that page, `false` for the catalog line; `source` is `null` unless `config` is `new`.

1. Take the tool's line in `## Config files and defaults`. For each tool whose config this run writes for the first time, read its page in `## Sources` and check the line against it: the official docs win over the catalog, and an entry in `keys` names the difference. A page that cannot be read (no web access, a denied prompt) → use the catalog line. The line then ends `source: <URL> (read)` or `source: <URL> (catalog)`. A run that writes no new config reads nothing.
2. Replace its choices with the answers of `## Setup choices`.
3. Apply the linter's values (`linter-alignment.md`, `## YAML alignment`); on a clash the alignment wins over the catalog, and a value the user wrote wins over both.
4. Add the paths `ignore-paths` found for the file types it reads (`ignores.md` `## How the paths are found`). Add the `(after install)` paths to the plan only: the ignore step writes what `ignore-paths` finds then, nothing else.
5. Drop what the no-redundant rule drops; ignore paths stay.

What counts as recommended, in this order: the tool's official docs, a published standard the tool implements (such as PER Coding Style), then the tool's own defaults. A blog post or another project's config never counts.

A tool the user named that has no catalog line → read its official docs for the recommended config, its ignore setting, and its check command, and cite the URL. No official source found or no web access → tool defaults, no invented key, and an `Open:` item "recommended configuration not verified: <tool>"; when a file is still written for its ignore paths, `source` is the package's registry page with `read` `false`.

## Config files and defaults

Format: tool — config file — recommended defaults — check command. `<x>` = the exec form for installed binaries from `package-manager.md` (`npx --no-install`, `pnpm exec`, `yarn`, `bunx --no-install`). Preference `.jsonc` > `.json` > `.yaml`. A tool that supports none of these uses its native format, as listed. Configured = a config file the tool reads already exists, including a `package.json` key; `.editorconfig` alone never counts. A tool whose default is `none` also counts when it is installed. A binary found only by `command -v` belongs to the machine, not the repo: it fills a role only when it is the role's first candidate and no config or manifest in the repo names another one, so every machine reaches the same tools. XML is the one exception (`tools.md`). Ruff fills the formatter role only with a `[format]` or `[tool.ruff.format]` table, or when Ruff is configured and no other Python formatter is configured. A configured formatter also fills the role of any other type, one added later included, when `tools.md` lists it for that type, it formats the type as configured now, and its ignore file does not exclude the type: Prettier configured and yamlfmt not → Prettier formats YAML, and yamlfmt is not added. A project package installed earlier with no config counts as configured here. Several qualify → the catalog's first applies. A Prettier config fills the PHP or XML formatter role only when it loads that type's plugin and `.prettierignore` does not exclude the type. `none` = tool defaults are the recommendation: no default keys, no file, and no question unless `## Setup choices` has a row; a file is still created when an alignment value or an `ignores.md` entry needs it. Every key follows the no-redundant rule in `SKILL.md` Rules. An existing config is reconciled per `flow.md` `## Reconcile`; only a difference from these defaults asks `Overwrite` | `Keep`, and a re-run that adds no tool keeps and reports it instead.

Location: npm-tool configs and ignore files go in the package dir, all other configs and ignore files at the git root; an existing file stays where it is.

- Prettier — `.prettierrc.json` (Prettier reads no `.jsonc`) — `{ "singleQuote": true, "trailingComma": "none" }`, plus `"plugins"` with `@prettier/plugin-xml` when Prettier formats XML and `@prettier/plugin-php` when it formats PHP; no width key (lines wrap at 80, or at `.editorconfig` `max_line_length`) — `<x> prettier --check .`.
- yamlfmt — `.yamlfmt.yaml` (YAML only) — the `## YAML alignment` `formatter` block, no `max_line_length` — `yamlfmt -lint .`.
- shfmt — `.editorconfig` — none — `shfmt -d <shell files>` (the `shell` list, no Bats paths); Bats files in their own run from the `bats` list: `shfmt -d <Bats files>`. Never `-ln`, for Bats files or for `.husky/` hooks without a `#!` line: shfmt detects the dialect itself, and any parser flag makes it ignore `.editorconfig`.
- Ruff (format) — `ruff.toml`, or `[tool.ruff]` in `pyproject.toml` — none — `ruff format --no-cache --check .`.
- Black — `[tool.black]` in `pyproject.toml` — none — `black --check .`.
- Pint — `pint.json` — none, or the preset `linter-alignment.md` gives — `vendor/bin/pint --test`.
- PHP-CS-Fixer — `.php-cs-fixer.dist.php` (PHP only) — `(new PhpCsFixer\Config())->setFinder(PhpCsFixer\Finder::create()->in(__DIR__))`, always written (without a config file, a run with no path fails, and an interactive run prompts to create one), plus `->setRules(['<set>' => true])` only when the chosen set differs from the resolved version's default (`@PSR12` in v3, `@PER-CS` in v4) — `vendor/bin/php-cs-fixer fix --dry-run --diff --using-cache=no`.
- CSharpier — `.csharpierrc.json` (CSharpier also reads `.csharpierrc`, `.csharpierrc.yaml`, `.editorconfig`) — none (100 columns, or `.editorconfig`); a `.csharpierrc*` file stops it reading `.editorconfig`, so one written for a choice also carries over what `.editorconfig` set for its files — `dotnet csharpier check .`.
- gofmt — no config — `gofmt -l .`.
- xmlstarlet — no config — none (no check command); xmllint formats with `--format` and has no check flag either.
- Taplo (format) — `.taplo.toml` — none — `<x> taplo fmt --check` (via the package-manager exec form when installed from npm, else `taplo fmt --check`).
- SQLFluff (format) — `.sqlfluff` — `[sqlfluff]` with `dialect = <dialect>` (required; `sqlfluff dialects` lists them) — no check flag exists; report `not checked`.
- `terraform fmt` — no config — `terraform fmt -check -recursive`.
- rustfmt — `rustfmt.toml` (none written) — `cargo fmt --all -- --check`.
- google-java-format — no config — `google-java-format --dry-run --set-exit-if-changed <Java files>`.
- ktlint (format) — `.editorconfig` (the repo's own file; never written here) — none — `ktlint`.
- SwiftFormat — `.swiftformat` — none — `swiftformat --lint .`.
- clang-format — `.clang-format` — `BasedOnStyle: <chosen style>` (without a file it falls back to LLVM) — `clang-format --dry-run --Werror <C/C++ files>`.
- StyLua — `stylua.toml` — none (120 columns, or `.editorconfig`); a `stylua.toml` stops it reading `.editorconfig`, so one is written only for an alignment value and then carries over what `.editorconfig` set for Lua — `stylua --check .`.
- Svelte — `.prettierrc.json` gains `"plugins": ["prettier-plugin-svelte"]`; no `overrides`, because the plugin already maps `.svelte` to its parser.
- Astro — `.prettierrc.json` gains `"plugins": ["prettier-plugin-astro"]`; no `overrides`, for the same reason.
- Buf (format) — `buf.yaml` — none (a bare `version: v2` changes nothing) — `<x> buf format -d --exit-code`.
- Vue, GraphQL, MDX — Prettier formats them itself; no config change.

## Setup choices

One question per row that applies, asked after the tools are chosen and before the plan is printed, at most 4 per call (more → further calls). Each shows the `grill.md` score table first and has neutral descriptions of similar length. A tool with no row → no question.

- Recommended is not fixed here: the option with the highest `grill.md` total is Recommended and comes first in the question; an equal top total goes to the catalog default or, when the default is not among the tied options, to the earliest of them in the row. Top two ≤5 points apart → still mark the top total, and say "close call".
- The totals come from the repo facts and the tool's docs. That an option is this skill's default is never a criterion, a score, or a stated reason.
- `--yes` asks nothing, takes the catalog default (the first option of the row), and lists it under `Choices:` as `default`.

| Tool | Choice | Options, default first | When asked |
| --- | --- | --- | --- |
| Prettier | Style | Single quotes and no trailing commas \| Prettier defaults | Any type Prettier formats that uses a key: `.json`, `.webmanifest`, GraphQL, and XML use neither, `.jsonc` only `trailingComma`, `.json5` both. Write only the keys the repo's types use; none → no question |
| CSharpier | Line width | Default: 100, or `.editorconfig` \| 120 | C# files |
| PHP-CS-Fixer | Rule set | `@PER-CS` \| `@PSR12` \| `@Symfony` | PHP files |
| clang-format | Base style | LLVM \| Google \| Microsoft | C or C++ files |
| SQLFluff | Dialect | the one the repo's files or dependencies show, when they show one \| `ansi` \| `Name a dialect` (typed through Other) | SQL files |

- Asked only for a tool with no config on disk; one installed as a project package (npm, Composer, .NET) is asked about only in the run that installs it. So a re-run never asks again.
- A project package installed earlier with no config is on its defaults by choice: keep it so, and write only the plugins, alignment values, and ignore entries it still needs. PHP-CS-Fixer still gets its Finder-only file.
- A key a row covers is the user's answer: in a config that exists it is never a difference from the catalog.
- A native tool leaves no trace in the repo, so an answer that needs no key is recorded in the smallest valid file: `.clang-format` with `BasedOnStyle: LLVM`. This record is an exception to the no-redundant rule.
- A value the alignment rules derive from a linter is not a choice: skip its row, and say so in the plan and under `Choices:` as `derived`.

## Overlaps

Apply whatever each tool's config status is; append only missing entries, and only for extensions the repo has.

- Prettier used and a Markdown linter in the repo (`.markdownlint*` config or `markdownlint-cli2` in the manifest) → add `*.md` and `*.markdown` to `.prettierignore`, so only the Markdown tool touches Markdown.
- Prettier used and yamlfmt chosen or kept for YAML, even when yamlfmt is skipped → add `*.yaml` and `*.yml` to `.prettierignore`, so only yamlfmt formats YAML and Prettier never replaces a skipped yamlfmt.
- Prettier used and another formatter chosen for XML or PHP → leave out its plugin, so one formatter owns each type; no ignore entry, because Prettier reads neither type without the plugin.
- CSharpier used and another formatter chosen for XML → add `*.xml`, `*.csproj`, `*.props`, and `*.targets` to `.csharpierignore`, because CSharpier formats those too.

## YAML alignment

The yamlfmt file has line length off. It starts with `---` (the form yamlfmt enforces), then one comment line, and puts each `formatter` key on its own line, so no line passes a yamllint length limit. On the first write, check each key against the page `## Recommended configuration` step 1 reads; a page that cannot be read → the lines below apply.

- `.yamlfmt.yaml`: `formatter:` with `include_document_start: true`, `pad_line_comments: 2`, `line_ending: lf` (its default is `crlf` on Windows, and yamllint wants unix), `retain_line_breaks_single: true`, `trim_trailing_whitespace: true` (without it, `retain_line_breaks_single` turns a `|` block with trailing spaces into a broken quoted string); never `max_line_length` (unset = no wrapping).
- A `.yamllint*` file exists → read its indent, comment padding, document start, and sequence indent, and write the `formatter` block to match it; a value it cannot match is an `Open:` item naming the key.
- Quoting is not a formatter key (neither yamlfmt nor Prettier has an "only when needed" option): yamllint checks it when its config has `quoted-strings`, and the formatter leaves quotes as written. A `.yamllint*` file exists with `quoted-strings.quote-type` `single` or `double` → write yamlfmt `force_quote_style` with that value; any other value writes no key.
- Prettier formats YAML (fallback) → no yamlfmt file is written.
- An existing `.yamlfmt.yaml` differing from these values → the `Overwrite` | `Keep` ask applies, except on a re-run (`flow.md` `## Reconcile`); never merge a default key silently. The diff is taken after the `.yamllint*` values are applied, so a file this skill wrote shows none.

## Sources

Official pages the catalog lines were checked against. Read a tool's page when this run writes its config for the first time (`## Recommended configuration` step 1), when the installed version rejects a key, or when the user asks why.

- Prettier <https://prettier.io/docs/options> · its plugins: XML <https://github.com/prettier/plugin-xml>, PHP <https://github.com/prettier/plugin-php>, Svelte <https://github.com/sveltejs/prettier-plugin-svelte>, Astro <https://github.com/withastro/prettier-plugin-astro>
- yamlfmt <https://github.com/google/yamlfmt/blob/main/docs/config-file.md> · shfmt <https://github.com/mvdan/sh/blob/master/cmd/shfmt/shfmt.1.scd>
- Ruff <https://docs.astral.sh/ruff/formatter/> · Black <https://black.readthedocs.io/en/stable/usage_and_configuration/the_basics.html>
- Pint <https://laravel.com/docs/pint> · PHP-CS-Fixer <https://cs.symfony.com/doc/config.html> · PER Coding Style <https://www.php-fig.org/per/coding-style/>
- CSharpier <https://csharpier.com/docs/Configuration> · gofmt <https://pkg.go.dev/cmd/gofmt> · rustfmt <https://rust-lang.github.io/rustfmt/> · google-java-format <https://github.com/google/google-java-format>
- Taplo <https://taplo.tamasfe.dev/configuration/file.html> · SQLFluff <https://docs.sqlfluff.com/en/stable/configuration/index.html> · Buf <https://buf.build/docs/configuration/v2/buf-yaml/> · `terraform fmt` <https://developer.hashicorp.com/terraform/cli/commands/fmt>
- ktlint <https://github.com/pinterest/ktlint> · SwiftFormat <https://github.com/nicklockwood/SwiftFormat> · clang-format <https://clang.llvm.org/docs/ClangFormatStyleOptions.html> · StyLua <https://github.com/JohnnyMorganz/StyLua>
- xmlstarlet <https://xmlstar.sourceforge.net/doc/UG/xmlstarlet-ug.html> · xmllint <https://gnome.pages.gitlab.gnome.org/libxml2/xmllint.html>
