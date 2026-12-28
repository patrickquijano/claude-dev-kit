# Flow details

## File types (step 2)

- A type is a `defaults.md` row. Map each listed file to one by extension or name; count per type.
- No catalog entry, or an extensionless script (EditorConfig matches names, not shebangs) → `uncovered`; the `[*]` base applies.

## Existing config (step 3)

- A pattern is configured when a section glob without a path separator matches its extension or name (`[*.{js,ts}]` matches `.ts`).
- A section glob lists only the row patterns that match a step 2 file; judge `configured` per pattern, not per row.
- Catch-all (`[*]`, `[**]`) and path-scoped globs (`[src/**.php]`) do not count.
- Note nested `.editorconfig` files (they override the root for their directory).

## Choose per type (step 5)

- Base = the actual `[*]` after step 4. For each type's unconfigured detected patterns keep only the `defaults.md` properties whose value differs from the base; no differing property → no section.
- Group types with identical remaining properties.

## Write (step 6)

- Stale section = an existing section whose every pattern matches no file from step 2; never `[*]`. Its `# <Types>` comment goes with it. Run `python3 ${CLAUDE_SKILL_DIR}/scripts/stale_sections.py --root <git root>` and read `stale` from its JSON (`ok: false` or a section with `note` → judge it by hand and keep it).
- Removal follows the step 6 stale-removal answer. A dismissed or unanswered question counts as keep. Kept → list under `Kept:`. `--yes` → remove nothing, list each under `Open:` as "stale section: <glob>; remove it by hand or re-run interactively". Headless without `--yes` → write nothing, `Result: stopped`, `Stopped: 6: cannot interact`.
- Append one section per group, after a blank line and a `# <Types>` comment, with only its differing properties.
- Glob: one pattern as is (`[*.php]`); several → one top-level brace list (`[{*.sh,*.bash,Makefile,*.mk}]`).
- Line endings follow the file's `end_of_line`; the file's own final newline follows the `.editorconfig` type (none), not whichever section comes last.

## Check (step 7)

- Fix loop (step 8): rerun the checker after each correction; the step 7 run is the first pass.
- Checker = `editorconfig-checker` when `tool-check` finds it, else `ec` only when `ec-version` exits 0 and prints just a version number (another tool named `ec` fails this).
- Neither found → `Check: not run`.
