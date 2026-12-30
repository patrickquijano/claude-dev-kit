# cdk — Claude Dev Kit

Claude Code plugin (`name: cdk`): skills and subagents for any framework or language.

## Architecture

- Skills: `skills/<name>/SKILL.md` — workflows invoked by the user or another skill, with `scripts/`, `references/`, and `assets/` beside it.
- Project skills: `.claude/skills/<name>/SKILL.md` — repo tooling, not shipped; `release-plugin` runs the full release (`.claude/rules/release.md`).
- Subagents: `agents/` — workers spawned by skills; read-only except the editing agent (`plan-implementer`).
- Open items: task skills save their `Open:` items to `<config>/projects/<project>/open/` (`<config>` = `CLAUDE_CONFIG_DIR`, else `~/.claude`) through `record-open-items`, and `address-open-items` works from them. The `- Open items file:` Rules bullet is identical in every skill that has it: change all copies, `BULLET` in `tests/integration/skills/test_open_items_record_rule.py`, and `skills/build-skill/assets/SKILL.template.md` together.
- Tests: pytest for scripts in `tests/unit/` and `tests/integration/`; Markdown and workflow policy tests are pytest too. Rules `.claude/rules/tests.md`, `.claude/rules/python.md`.
- Project Claude config: the `.claude/settings.json` `PostToolUse` hook (`.claude/hooks/post_tool_use.py`) formats and lints each project file Claude writes, skipping gitignored ones, and runs `claude plugin validate --strict .` after a plugin component edit. `Stop` (`stop.py`) formats and lints the whole repo when a turn ends. `PreToolUse` (`pre_tool_use.py`, matcher `Bash`) gates `git commit`: a header over `.commitlintrc.json` `header-max-length` or a hook or signing bypass (`--no-verify`, `-n`, `--no-gpg-sign`, `HUSKY=0`, `core.hooksPath`, `commit.gpgsign=false`) exits 2, and so does a `-c core.hooksPath` or `-c commit.gpgsign=false` option on any git subcommand. Shared helpers: `.claude/hooks/lib/hook_io.py`; hook rules and error policy: `.claude/rules/hooks.md`.
- LSP: the unshipped local marketplace `cdk-lsp-servers` (marksman, yaml-language-server) is a gitignored per-developer folder under `.claude/`, registered in the gitignored `.claude/settings.local.json` (a `directory` source pointing at that folder plus an `enabledPlugins` entry `cdk-lsp-servers@cdk-lsp`); the two servers are brew-installed system tools.
- Git hooks (Husky): `.husky/` + `.commitlintrc.json` enforce `.claude/rules/git.md`; canonical copies in `skills/setup-husky/assets/`, sync rule in `.claude/rules/git-hooks.md`.
- CI: `.github/workflows/`: lint, test, and audit on PRs to `main`; the tag and release on every push to `main` (`tag-release.yml` calls `release.yml`, which a `vX.Y.Z` tag push also runs); weekly Dependabot update PRs.
- Release policy: rules `.claude/rules/release.md`.

## Commands

- Lint: `pnpm run lint` (needs `ruff`, `yamllint`, and `yamlfmt` on PATH; CI pins their versions in `lint.yml`); format: `pnpm run format`. Python dev tools: `pip install -r requirements-dev.txt`.
- Test: `pnpm test` (runs `pytest`); audit: `pnpm run audit` (bare `pnpm audit` is pnpm's built-in, not this script). Node tools: `pnpm install`.
- Validate plugin: `claude plugin validate --strict .`
- Test local: `claude --plugin-dir .`
- Commit-gate hook smoke test: `echo '{"tool_input":{"command":"git commit -m \"<73-char header>\""}}' | CLAUDE_PROJECT_DIR=$PWD python3 .claude/hooks/pre_tool_use.py` (exit 2 and one stderr line; exit 0 for a header within `.commitlintrc.json` `header-max-length`)
- Validate hook smoke test: `echo '{"tool_input":{"file_path":"'"$PWD"'/.claude-plugin/plugin.json"}}' | CLAUDE_PROJECT_DIR=$PWD python3 .claude/hooks/post_tool_use.py` (exit 0 and no output when valid)
- Stop hook smoke test: `echo '{}' | CLAUDE_PROJECT_DIR=$PWD python3 .claude/hooks/stop.py` (formats the repo; exit 0 and no output when clean, exit 2 with the report when not)

## Precedence

- Order: explicit user request > running `cdk` skill's safety stops > project rules (path-scoped rule > this file > unconditional rules: `principles.md`, `git.md`, `release.md`, `reuse-before-creating.md`) > running `cdk` skill's defaults.
- Trade-off order: correctness > security > clarity > simplicity > maintainability > testability > measured performance.
- Conflict between two instructions → ask user; never resolve silently.

## Replies

- Address the user by first name at the start of every reply: the first word of the effective `git config user.name` (local, then global, then system), resolved once per session.
- Empty or failed → ask once with AskUserQuestion (a free-text first-name option; never guess it from paths, emails, remotes, commit authors, or the OS account name), then, only if the answer is one word with no quotes or shell metacharacters, run `git config --local user.name '<first-name>'` and `git config --global user.name '<first-name>'`.
- Never write the name into any repo file, commit, PR, issue, or memory; the two `git config` writes above are the only exception. Skill Output blocks keep their fixed format, with the name only in the prose before them.
- Verify: before commit, `git diff --cached -U0 --no-renames` has no added (`+`) line containing the session's name (from `git config user.name` or the user's answer) as a whole, case-sensitive word.

## Boundaries

- Ask first before `git reset --hard`, deleting branches, or `rm` of tracked files, except where a running `cdk` skill's own step does it, and that step still obeys the skill's safety stops.
- Never commit or push directly to a protected branch (`.claude/rules/git.md`); work on a Conventional Branch.
- Never commit secrets or credentials, or read or print the contents of `.env*`, private key, or credential files; read secrets from env vars.
- Edit `README.md` only through `/cdk:update-readme` and `CHANGELOG.md` only through `/cdk:update-changelog` or `release-plugin` applying their instructions; no other rule, instruction, skill, or subagent changes them. Exception: the format step of the repo hooks and `pnpm run format` may fix their formatting.
- Ask first before `git push` (branches or tags), publishing a release, creating or updating an issue, creating a merge request or changing its title, description, branches, or merge options, approving, or merging. A running `cdk` skill's own step covers its commit, push, merge, issue, and release actions with no ask, but never past that skill's safety stops (moved head, protected target, foreign-owned file); the ask applies to actions Claude takes outside a skill. A version tag push publishes its release via `release.yml`, so one confirmation covers both. Outside a running skill's own step, commit only when the user explicitly asks. Review comments, thread replies and resolves, and reviewer requests need no ask; the permission prompt stays the second guard.

## Changes

- Change only what the task needs; every changed line traces to the request; no unrelated edits or refactors.
- Mention unrelated dead code outside the lines you edit, never delete it; remove only what your own change left unused, or dead code inside lines you already edit; tidy only lines the change already edits.
- One logical change per commit.

## Definition of done

- [ ] `pnpm run lint` passes.
- [ ] `pnpm test` passes; new or changed behavior has a test.
- [ ] `pnpm run audit` passes.
- [ ] Each changed component passes the `Verify:` check in its `.claude/rules/` file.
- [ ] Before claiming done, run each check above once per session after the last change to the files it covers; never re-run a check when none of its files changed since it last passed, and while iterating run only the single-suite command covering the changed files (for example `pytest <file>`).

## Maintenance

- Record a resolved issue in Claude auto memory (`feedback` memory + `MEMORY.md` pointer), never in the repo, only when it recurs or blocks the workflow; check auto memory before debug; reuse same fix for same issue. A running `cdk` skill's own fix-memory step saves its memory as that step says.
