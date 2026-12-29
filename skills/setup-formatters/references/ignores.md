# Ignores

Syntax and candidate paths for the ignore step (step 8). Look for each config in the git root and the package dir; `<entry>` is relative to the config's dir.

## Only what is not skipped already

Add a candidate path only when it exists, holds at least one file of a type this formatter reads, and the formatter does not skip it already. Already skipped = an entry in its ignore file or key covers the path, its row below lists the path, or, for a row that reads `.gitignore`, `check-ignore` (`commands.md`) matches the path. A tool with no row skips nothing. An entry already in a file stays. Configs this run writes get no option that reads an ignore file (such as `gitignore_excludes`); a user config keeps the ones it has, and what they match counts as skipped. `node_modules/` needs no such file when the tool does not skip it.

| Tool | Skips on its own |
| --- | --- |
| Prettier | `node_modules/`, and what the `.gitignore` in the directory it runs from matches: read that one file instead of `check-ignore`, because a package dir below the git root does not see the root file |
| yamlfmt | Nothing, not even git-ignored paths |
| Ruff | Reads `.gitignore`; `.venv/`, `venv/`, `dist/`, `node_modules/`, `.mypy_cache/`, `.pytest_cache/`, `.ruff_cache/`, `site-packages/`, `_build/` |
| Black | Reads `.gitignore`; its default excludes (a written `extend-exclude` keeps them) |
| PHP-CS-Fixer | `vendor/`, dot directories |
| Pint | `vendor/`, `node_modules/`, `build/`, `storage/`, `bootstrap/cache/`, dot files |
| CSharpier | Reads `.gitignore`; `node_modules/`, `obj/` |

## Syntax

Format: tool — config — add `<entry>` to — skip when. Append only missing entries; keep existing entries, order, and syntax form. An ignore file may be created for a tool the run chose or kept; a config in a form not listed or not parseable → report the file, skip it.

- Prettier — `.prettierignore` — new line — never.
- yamlfmt — `.yamlfmt`, `.yamlfmt.yaml`, `.yamlfmt.yml`, `yamlfmt.yaml`, `yamlfmt.yml` — `exclude` list — never.
- Ruff `extend-exclude`, Black `extend-exclude` (regex), PHP-CS-Fixer `Finder->exclude()`, CSharpier `.csharpierignore`.
- Pint — `pint.json` — `exclude` list (folders), `notPath` list (files) — never.
- Taplo — `.taplo.toml` — `exclude` glob array.
- SQLFluff — `.sqlfluffignore` — new line (gitignore syntax).
- SwiftFormat — `.swiftformat` — `--exclude <comma-separated paths>`.
- clang-format — `.clang-format-ignore` — new line (gitignore syntax).
- StyLua — `.styluaignore` — new line (gitignore syntax).
- Buf — `buf.yaml` v2 — `modules: [{path: ., excludes: [<dir>]}]` (`excludes` of the module that holds the directory; a new file starts with `version: v2`).
- ktlint — no ignore file: add `'!<glob>'` arguments to its check command.
- shfmt, gofmt, xmlstarlet, xmllint, `terraform fmt`, rustfmt, google-java-format take explicit paths or run scoped to their project, so nothing to configure.

## Candidate paths

Offer only paths that exist. `bin/`, `build/`, and `out/` also need a matching line in the repo `.gitignore` (read it); they can hold source or committed scripts.

- Build output: `dist/`, `build/`, `out/`, `.next/`, `.nuxt/`, `.turbo/`, `bin/`, `obj/`, `target/`, `__pycache__/`, `.gradle/`, `.build/` (Swift).
- Coverage and caches: `coverage/`, `htmlcov/`, `.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/`, `.terraform/`.
- Vendored deps: `node_modules/`, `vendor/`, `.venv/`, `venv/`, `.pnpm-store/`, `Pods/`, `.bundle/`.
- Lockfiles: `package-lock.json`, `pnpm-lock.yaml`, `yarn.lock`, `bun.lock`, `composer.lock`, `Cargo.lock`, `Gemfile.lock`, `uv.lock`, `poetry.lock`, `.terraform.lock.hcl`.
- Generated hooks: `.husky/_/`.
