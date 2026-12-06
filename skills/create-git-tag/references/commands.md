# Commands

`<path>` is the argument or `.`, `<root>` the output of `repo-root`, `<tag>` the `tag` from `release-json`; each is always in single quotes.

Rows use the plain `git <subcommand> …` form with the repository root as the working directory. Only when `<path>` is not the working directory, run `repo-root` and every later `git` row as `git -C '<root>' <subcommand> …` (`repo-root` with `-C '<path>'`); `-C` is outside `allowed-tools`, so the permission prompt approves it.

| Name | Command | Purpose | MCP tool |
| --- | --- | --- | --- |
| `cloud` | `printenv CLAUDE_CODE_REMOTE` | `true` = a Claude cloud session: stop; empty or a failure = not cloud | — |
| `python-version` | `python3 --version` | Python 3.12+ present (the skill scripts need it) | — |
| `repo-root` | `git rev-parse --show-toplevel` | Repository root; failure = not a repository | — |
| `release-json` | `python3 ${CLAUDE_SKILL_DIR}/scripts/changelog_tag.py '<root>/CHANGELOG.md'` | JSON `{ok, version, tag, message}` or a stop code (`no-changelog`, `no-dated-version`) | — |
| `tag-exists` | `git tag -l '<tag>'` | Non-empty = the tag exists locally | — |
| `head` | `git rev-parse --short HEAD` and `git log -1 --format=%s` (both in `allowed-tools`) | HEAD short sha and subject, recorded at step 5 | — |
| `create-tag` | `msg=$(python3 ${CLAUDE_SKILL_DIR}/scripts/changelog_tag.py --message '<root>/CHANGELOG.md') && git tag -s --cleanup=whitespace -m "$msg" '<tag>'` | Signed annotated tag at HEAD (`-s` implies annotated) with the release message; a script failure creates no tag | — |
| `tag-sha` | `git rev-parse --short '<tag>^{commit}'` | Commit the tag points to | — |
