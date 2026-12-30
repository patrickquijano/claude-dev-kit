# Ignores

How to find the paths a tool must ignore, and each tool's syntax, for the ignore step (step 9). Look for each config in the git root and the package dir; `<entry>` is relative to the config's dir: strip that dir from the path, and write no entry for a path outside it, because the tool does not read it from there.

## How the paths are found

Run `ignore-paths` (`commands.md`). It inspects this repository and returns every path to ignore with its evidence: what the repo's own `.gitignore` files match on disk, installed packages, lock files, minified files, files `.gitattributes` marks as generated or vendored, files whose first lines say a tool wrote them, and other repositories inside this one (submodules and nested clones). Its output is the only source. Never take a path from a tool's documented default skips, from a generic list, or from memory.

- `types`: write the path to every chosen or kept tool that reads at least one of these file types, in that tool's own ignore setting. A linter and a formatter that read the same type both get it, so they agree. A tool that reads none of them gets nothing.
- Write the path even when the tool skips it by default or git ignores it. This is the one exception to the no-redundant-config rule: each config shows what its tool leaves out.
- `anywhere: true`: the name counts at any depth; write the any-depth form of `## Entry forms`. `anywhere: false`: only this one path counts; write the root form, so `build/` never hides the repo's own `src/build/`. `found` lists the real paths behind an any-depth name or a suffix pattern such as `*.gen.yaml`, for a tool with no any-depth form.
- `review` with the reason `partly git-ignored`: a directory (`./` is the git root) that holds many single git-ignored files next to kept ones. Write no entry for it or its files, and name the directory in one `Open:` item.
- `review` with the reason `output name`: directories with a name such as `build/` and no evidence. Look at the scripts and configs in the repo (`outDir`, an output option, a build command). One of them writes there, or the other kind of tool already ignores the directory → treat it as a path to ignore. Else it is the repo's own source: write nothing, and say so in one `Open:` item in the run that adds a tool.
- Already covered → no write: an entry the tool's config has, in any form that matches the path, or an option the user wrote in that config that reads the `.gitignore`, for a git-ignored path. A tool that reads the `.gitignore` by default still gets the entry. Configs this run writes get no such option.
- A tool limited to source directories (PHPStan `paths`, PHP_CodeSniffer `<file>`) gets only the paths inside them. A tool that takes a file list gets the list without these paths.
- An entry whose path is gone stays. Never remove one.
- The command fails → quote its error under `Open:`, then collect the same evidence with `list-ignored` and `list-files`.

## Entry forms

For a directory `build/`; a file takes the same form without the trailing slash or wildcard. A tool not listed uses the form its documentation gives for each case.

| Setting | Only this path | At any depth |
| --- | --- | --- |
| `.stylelintignore`, `.markdownlintignore`, `.eslintignore`, `.sqlfluffignore`, yamllint `ignore` | `/build/` | `build/` |
| ESLint flat `ignores` | `build/` | `**/build/` |
| markdownlint-cli2 `ignores` | `build/` | `**/build/**` |
| Taplo `exclude`, Luacheck `exclude_files` | `build/**` | `**/build/**` |
| Ruff `extend-exclude`, Flake8 `extend-exclude` | `build/` | `build` |
| mypy `exclude`, golangci-lint `paths` (regexes) | `^build/` | `^(.*/)?build/` |
| PHPStan `analyseAndScan` | `build (?)` | `*/build/*` |
| PHP_CodeSniffer `<exclude-pattern>` | `^build/*` with `type="relative"` | `/build/*` |
| RuboCop `Exclude` | `build/**/*` | `**/build/**/*` |
| SwiftLint `excluded` | `build` | `**/build` |
| Buf `excludes` | `build` | each directory in `found` |

- PHPStan stops when an excluded path does not exist, and a git-ignored path is missing in a fresh clone; `(?)` marks it as optional.
- Escape special characters of a path: `[ ] * ? { }` and a leading `#` or `!` with a backslash in glob and gitignore forms, and every regex metacharacter in a regex setting (mypy, golangci-lint, PHP_CodeSniffer).
- A single file in the git root is `./<file>` in Ruff and Flake8, because a bare name counts at any depth.
- A suffix pattern such as `*.gen.yaml` is written as is in gitignore-style files, as `**/*.gen.yaml` in glob lists, and as each file in `found` where the table says `found` (Buf). `found` lists the real paths.

## Syntax

Format: tool — config — add `<entry>` to — skip when. Append only missing entries; keep existing entries, order, and syntax form. An ignore file may be created for a tool the run chose or kept; a config in a form not listed or not parseable → report the file, skip it.

- markdownlint — `.markdownlintignore` — new line — never.
- markdownlint-cli2 — `.markdownlint-cli2.jsonc`, `.markdownlint-cli2.yaml` — `ignores` array — never.
- Stylelint — `.stylelintignore` — new line — never.
- ESLint legacy — `.eslintignore` — new line — an `eslint.config.*` exists (flat config never reads this file).
- ESLint flat — `eslint.config.*` — existing `globalIgnores([...])` call or ignores-only object; none → `{ ignores: ['<entry>'] }` as its own array element — never.
- yamllint — `.yamllint`, `.yamllint.yaml`, `.yamllint.yml` — `ignore:` in its existing form (block string or list); none → add a list, because yamlfmt rewrites a block string that ends the file — never.
- Ruff `extend-exclude`, Flake8 `extend-exclude`, PHPStan `excludePaths.analyseAndScan`, PHP_CodeSniffer `<exclude-pattern>`.
- mypy — `exclude` regex in `mypy.ini` `[mypy]` or `[tool.mypy]`.
- Taplo — `.taplo.toml` — `exclude` glob array.
- SQLFluff — `.sqlfluffignore` — new line (gitignore syntax).
- RuboCop — `.rubocop.yml` — `AllCops: Exclude` list, with `inherit_mode: {merge: [Exclude]}`, because a written list replaces RuboCop's own.
- Buf — `buf.yaml` with `version: v2` — `modules: [{path: ., excludes: [<dir>]}]` for a directory, `lint.ignore` for a file.
- SwiftLint — `.swiftlint.yml` — `excluded:` list.
- golangci-lint — `.golangci.yaml` — `linters.exclusions.paths` list of regexes (the files are still read, but their issues are not reported).
- Luacheck — `.luacheckrc` — `exclude_files` array of globs.
- ktlint — no ignore file: add `'!<glob>'` arguments to its check command.
- HTMLHint has no ignore file: add `--ignore "<pattern>,…"` to its check command.
- `dotnet format` takes `--exclude <paths>` on its check commands.
- hadolint, ShellCheck, `go vet`, xmllint, actionlint, TFLint, Clippy, Checkstyle, clang-tidy take explicit paths or run scoped to their project, so nothing to configure.
