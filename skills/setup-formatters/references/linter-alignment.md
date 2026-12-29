# Linter alignment

Per-pair rules for step 3 (which linters are present) and steps 7 and 8 (what to write). The formatter config must not produce output a present linter rejects. This skill never edits a linter config: a missing disable or a clash there is an `Open:` item with the exact line to add, and the fix is to run the linter setup again.

## How a value is chosen

- A formatter config this run creates: the catalog default, replaced by the linter's value when the linter sets that layout option explicitly. A linter default that nobody wrote down never replaces a catalog value.
- A formatter config that exists: a missing alignment key, except the Pint preset, is appended (`flow.md` `## Reconcile`); a value it already sets is never changed for a linter. A mismatch → `Open:` item naming both files, both values, and the fix.
- Two linters disagree on one value → keep the catalog default and list both under `Open:`.

## Entries

- ESLint + Prettier: `eslint-config-prettier` missing, or not last in the config → `Open:` "add `eslint-config-prettier/flat` as the last config element". For Svelte the element is `svelte.configs.prettier`. <https://prettier.io/docs/integrating-with-linters>
- Stylelint + Prettier: Stylelint 16 or newer needs nothing. An older version, or the `@stylistic/stylelint-plugin` plugin → `Open:` item. <https://stylelint.io/migration-guide/to-16/>
- Markdown linter + Prettier: `configs.md` `## Overlaps` leaves Markdown to the linter.
- yamllint + yamlfmt or Prettier: `configs.md` `## YAML alignment`. When Prettier formats YAML and `.yamllint*` has no `braces: {max-spaces-inside: 1}` or `comments: {min-spaces-from-content: 1}` → `Open:` item with the missing line.
- Flake8, pycodestyle, or Pylint + Black or Ruff format: an explicit `max-line-length` → write it as `line-length`. Flake8 without `E203,E701` in `extend-ignore` → `Open:` item. <https://black.readthedocs.io/en/stable/guides/using_black_with_other_tools.html>
- Ruff lint + Ruff format: one shared `line-length`. A `select` that enables `W191`, `E111`, `E114`, `E117`, `D203`, `D206`, `D300`, `Q000`–`Q004`, `COM812`, or `COM819` without a matching `ignore` → `Open:` item (`E111`, `E114`, and `E117` are preview rules: enabled only with `preview = true`). <https://docs.astral.sh/ruff/formatter/#conflicting-lint-rules>
- PHP_CodeSniffer + Pint: a ruleset based on `PSR12` or `PSR2` → write `{ "preset": "psr12" }` only in the run that installs Pint, because Pint's default is the `laravel` preset. Pint already installed with no `preset`, or with another one → no write, and an `Open:` item with that line. The same ruleset with PHP-CS-Fixer → its rule set is derived as `@PSR12`, with no question. <https://laravel.com/docs/pint#presets>
- `dotnet format` or StyleCop.Analyzers + CSharpier: `.editorconfig` lacks `dotnet_diagnostic.IDE0055.severity = none`, or StyleCop.Analyzers is referenced without CSharpier's list of rules to turn off → `Open:` item with the lines. <https://csharpier.com/docs/IntegratingWithLinters>
- golangci-lint + gofmt: its `formatters.enable` lists a formatter → `Open:` item, because two formatters would own Go.
- SwiftLint + SwiftFormat: an explicit `line_length` → `--max-width` with its warning value.
- Luacheck + StyLua: an explicit `max_line_length` → `column_width`.
- Checkstyle + google-java-format: a ruleset other than the bundled Google one → `Open:` item, because google-java-format has no layout options.
- Taplo, SQLFluff, ktlint, and Buf: one tool and one shared config on both sides; nothing to align.
- Any other pair, RuboCop included → nothing to write; an `Open:` item only when the step 9 check shows a clash.
