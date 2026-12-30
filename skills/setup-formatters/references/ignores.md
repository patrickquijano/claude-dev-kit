# Ignores

How to find the paths a tool must ignore, and each tool's syntax, for the ignore step (step 8). Look for each config in the git root and the package dir; `<entry>` is relative to the config's dir: strip that dir from the path, and write no entry for a path outside it, because the tool does not read it from there.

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
| `.prettierignore`, `.csharpierignore`, `.sqlfluffignore`, `.styluaignore` | `/build/` | `build/` |
| yamlfmt `exclude` | `build/` | each directory in `found` |
| Taplo `exclude` | `build/**` | `**/build/**` |
| Ruff `extend-exclude` | `build/` | `build` |
| Black `extend-exclude` (regex) | `^/build/` | `/build/` |
| PHP-CS-Fixer Finder | `->notPath('#^build/#')` | `->exclude('build')` |
| SwiftFormat `--exclude` | `build` | `**/build` |
| Buf `excludes` | `build` | each directory in `found` |
| `.clang-format-ignore` | `build/*`, `build/*/*`, … | `*/build/*`, … |

- yamlfmt matches no `**/` or leading-slash form in its default mode. Never turn on `doublestar` for this.
- clang-format: `*` does not cross a `/`, so write one line per folder level that holds C or C++ files.
- Escape special characters of a path: `[ ] * ? { }` and a leading `#` or `!` with a backslash in glob and gitignore forms, and every regex metacharacter in a regex setting (Black, PHP-CS-Fixer `notPath`).
- A single file in the git root is `./<file>` in Ruff and Flake8, because a bare name counts at any depth.
- A suffix pattern such as `*.gen.yaml` is written as is in gitignore-style files, as `**/*.gen.yaml` in glob lists, and as each file in `found` where the table says `found` (yamlfmt, Buf). `found` lists the real paths.

## Syntax

Format: tool — config — add `<entry>` to — skip when. Append only missing entries; keep existing entries, order, and syntax form. An ignore file may be created for a tool the run chose or kept; a config in a form not listed or not parseable → report the file, skip it.

- Prettier — `.prettierignore` — new line — never.
- yamlfmt — `.yamlfmt`, `.yamlfmt.yaml`, `.yamlfmt.yml`, `yamlfmt.yaml`, `yamlfmt.yml` — `exclude` list — never.
- Ruff `extend-exclude`, Black `extend-exclude` (regex), PHP-CS-Fixer Finder (`->exclude()` takes directories only; a file → `->notPath('#^<file>$#')` with its metacharacters escaped), CSharpier `.csharpierignore`.
- Pint — `pint.json` — `exclude` list (folders), `notPath` list (files) — never.
- Taplo — `.taplo.toml` — `exclude` glob array.
- SQLFluff — `.sqlfluffignore` — new line (gitignore syntax).
- SwiftFormat — `.swiftformat` — `--exclude <comma-separated paths>`.
- clang-format — `.clang-format-ignore` — new line with a glob, not gitignore syntax (`## Entry forms`).
- StyLua — `.styluaignore` — new line (gitignore syntax).
- Buf — `buf.yaml` v2 — `modules: [{path: ., excludes: [<dir>]}]` (`excludes` of the module that holds the directory; a new file starts with `version: v2`). It takes directories only: a single generated `.proto` file → `Open:`.
- ktlint — no ignore file: add `'!<glob>'` arguments to its check command.
- gofmt — no ignore setting: a path to skip exists → its check command names the other top-level Go files and directories instead of `.`.
- shfmt, xmlstarlet, xmllint, `terraform fmt`, rustfmt, google-java-format take explicit paths or run scoped to their project, so nothing to configure.
