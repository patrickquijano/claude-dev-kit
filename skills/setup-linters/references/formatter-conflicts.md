# Formatter conflicts

Per-pair rules for step 3 (which formatters are present), step 6 (the disables to plan), step 8 (the disables to write), and step 10 (the conflict checks). Disable only what each formatter's own docs list as conflicting, through the toolchain's official mechanism; write only entries missing from the config, and list every disabled rule in `Disabled rules:`. A pair not listed → no disable is written; add an `Open:` item "review manually: <linter> vs <formatter>".

## Detecting the formatter

`flow.md` `## Formatters present` says which formatters are present (config, manifest, or ignore file) and which applies when two format the same file type. Plan the disables of each present formatter. A formatter counts only for the types it formats: a type its ignore file excludes (such as `*.md` in `.prettierignore`) gets no entry. A yamlfmt config takes YAML from Prettier, so that pair is no overlap. None → disable nothing.

## Entries

- ESLint + Prettier (also Vue and Astro): append `eslint-config-prettier/flat` as the last element of the config array, so it comes after the configs it overrides. Package `eslint-config-prettier`. Check: `eslint-prettier-check` (`commands.md`) exits 0 (no problems), 1 (error), 2 (conflicts remain). <https://github.com/prettier/eslint-config-prettier>
- ESLint + Prettier (Svelte): `svelte.configs.prettier` from `eslint-plugin-svelte`, which the docs describe as disabling rules that may conflict with Prettier; place it after the other Svelte configs. <https://sveltejs.github.io/eslint-plugin-svelte/user-guide/>
- Ruff lint + Ruff format: avoid `W191`, `E111`, `E114`, `E117`, `D203`, `D206`, `D300`, `Q000`–`Q004`, `COM812`, and `COM819`, plus `ISC002` when used without `ISC001` and `flake8-implicit-str-concat.allow-multiline = false`. None is in Ruff's defaults, and `E111`, `E114`, and `E117` are preview rules that a selected `E` enables only with `preview = true`; when a kept `select` enables one (or its category, such as `Q`), add it to `lint.ignore`. `ruff format` warns when a selected rule conflicts. <https://docs.astral.sh/ruff/formatter/#conflicting-lint-rules>
- Flake8 + Black or Ruff format: in `.flake8` set `max-line-length` to Black's `line-length` (88 when unset) or Ruff's (same default), and `extend-ignore = E203,E701`. <https://black.readthedocs.io/en/stable/guides/using_black_with_other_tools.html>
- Pylint + Black or Ruff format: set `max-line-length` the same way. Same source.
- `dotnet format` + CSharpier: nothing to disable in the check, because `style` and `analyzers` skip the whitespace rules. The build can still report `IDE0055`, and StyleCop.Analyzers has its own conflict list → when `.editorconfig` lacks `dotnet_diagnostic.IDE0055.severity = none`, or StyleCop.Analyzers is referenced without that list, add an `Open:` item with the lines (`.editorconfig` is never written here). <https://csharpier.com/docs/IntegratingWithLinters>
- PHP_CodeSniffer + PHP-CS-Fixer with `@PER-CS` (set in its config, or no `setRules` in v4): PER-CS puts an empty body on the declaration line as `{}`, which the `PSR12` standard rejects → under `<rule ref="PSR12">` add `<exclude name="…"/>` for `PSR2.Classes.ClassDeclaration.OpenBraceNewLine`, `Squiz.Functions.MultiLineFunctionDeclaration.BraceOnSameLine`, and `Squiz.WhiteSpace.ScopeClosingBrace.ContentBefore`; PHP-CS-Fixer still places those braces. With `@PSR12`: nothing to disable. <https://www.php-fig.org/per/coding-style/>
- golangci-lint + gofmt: nothing to disable; its formatters are off unless the config enables them.
- Stylelint 16 or newer + Prettier: nothing to disable; the stylistic rules were removed in 16. An older Stylelint → `Open:` "upgrade or review manually". <https://stylelint.io/migration-guide/to-16/>
- markdownlint + Prettier: extend `markdownlint/style/prettier` in the markdownlint config. <https://github.com/DavidAnson/markdownlint/blob/main/doc/Prettier.md>

## Same tool on both sides

Ruff, Taplo, SQLFluff, ktlint, and Buf lint and format from one shared config, so there is no pair to review beyond the Ruff entry above; append only this skill's keys (`flow.md` `## Reconcile`).

## Shared settings

The formatter owns layout: line length, indent, quotes, commas, and line endings. A linter config this run writes repeats a layout value only when its own default differs from what the formatter writes, and then takes the formatter's value from disk: Flake8 and Pylint `max-line-length` from Black or Ruff `line-length`; SwiftLint `line_length` from SwiftFormat `--max-width`; Luacheck `max_line_length` from StyLua `column_width`. A user's own differing linter value stays → `Open:` item naming both values.

## Manual review

Every other pair has no official conflict list, among them SwiftLint with SwiftFormat, PHP_CodeSniffer with Pint (no item when `pint.json` has `"preset": "psr12"`), PHP_CodeSniffer with PHP-CS-Fixer on another rule set, Checkstyle with google-java-format, and Luacheck with StyLua. yamllint is not in this list: `configs.md` `## YAML alignment` aligns it. Record each as an `Open:` item naming both tools and the formatter's config path; never invent a disabled-rule list.
