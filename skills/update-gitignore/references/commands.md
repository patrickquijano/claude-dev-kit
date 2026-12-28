# Commands

| Name | Command | Purpose |
| --- | --- | --- |
| `repo-root` | `git rev-parse --show-toplevel` | Repo root; preloaded in Context. |
| `tracked-files` | `git ls-files` | Tracked files; inline fallback of step 2. |
| `untracked-dirs` | `git ls-files --others --exclude-standard --directory` | Untracked, not ignored; inline fallback of step 2. |
| `ignored-dirs` | `git ls-files --others --ignored --exclude-standard --directory` | Ignored paths; inline fallback of step 2. |
| `check-ignore` | `git check-ignore -v '<path>'...` | Shows which rule ignores each path; paths are repo-relative to the root, never a leading `/` pattern; single-quote each path, with each embedded `'` escaped as `'\''`, because the paths come from repo file names; a `!` negation rule also prints and exits 0, even when no earlier rule ignores the path, so run `check-negation` on a negation path before its `!` line is written; exit 1 only when no rule matches, so decide from the printed rule, not the exit code. |
| `check-negation` | `git check-ignore --no-index -v <path>...` | For negation paths, because the plain form prints nothing for a tracked file; single-quote each path, with each embedded `'` escaped as `'\''`, because the paths come from repo file names. |
