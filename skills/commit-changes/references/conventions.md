# Git conventions

A repo commitlint config wins over these rules.

## Commit subject

- Format: `<type>(<optional scope>): <subject>`. Max 72 chars. Imperative ("add", not "added"). Lowercase subject, no trailing period.
- Types: feat, fix, docs, style, refactor, perf, test, build, ci, chore, revert.
- Subject line only: no body, no footer, no attribution (`Co-Authored-By`, "Generated with").

## Protected branch

Host from `origin-url`; run the `commands.md` rows verbatim:

- gitlab → `protected-gitlab`; match `.[].name`, names may be globs (`release/*`).
- github → `protected-github` = `true`.
- CLI missing, any API error (401/403/404), or other host → protected = `main`, `master`, `develop`, `release/*`.
- Default branch and detached `HEAD` count as protected.

## Signing

- `check-signing` verifies the signing key, the SSH allowed signers file holding that key (for `gpg.format` = `ssh`), and `commit.gpgsign` = `true` when `.husky/` exists. Exit 1 → stop, tell the user each error's `fix`.
- Commit, rebase, or hook fails on signing → stop, tell user the exact error line. Never edit signing config (git config, keys, allowed signers file) or retry unsigned, except the cloud `commit-cloud` fallback below.
- Cloud session (`check-signing` prints `cloud: true`; the environment has `CLAUDE_CODE_REMOTE=true` and no signing key): its `warnings` are not a stop. Run `commit` first; only when it fails because there is no signing key, run `commit-cloud`, never `--no-gpg-sign`. With `commit.gpgsign` = `true` the fallback also tries to sign and fails: stop with its error line, and add no flag or config override. Report each unsigned commit as `[signature: N]` and add `Open: unsigned commits (cloud session has no signing key)`. Outside cloud nothing changes: a failed check still stops.
