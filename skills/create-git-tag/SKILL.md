---
name: create-git-tag
description: Creates a signed annotated git tag at HEAD from the newest dated version in CHANGELOG.md, local only and never pushed. Use when asked to tag a release, create a version tag, or tag from the changelog. Not for pushing tags or bumping versions.
argument-hint: '[--yes] [repo-path]'
compatibility: Claude Code only. Uses argument-hint and CLAUDE_SKILL_DIR; claude.ai and API uploads reject unknown frontmatter keys.
allowed-tools: Bash(git rev-parse *) Bash(git tag -l *) Bash(git log -1 --format=%s) Bash(python3 --version) Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/changelog_tag.py *) Bash(printenv CLAUDE_CODE_REMOTE)
---

# Create Git Tag

Input: $ARGUMENTS (strip `--yes` first)

## Rules

- Cloud session: first run `printenv CLAUDE_CODE_REMOTE`. `true` → `Result: stopped`, `Stopped: 1: cloud session: a local tag would live only in the throwaway cloud container and cannot be pushed from it`, and nothing else runs; any other output or a failure runs the skill unchanged.
- Project rules: if the project you are running in (the working directory's repo, not this plugin) has instructions (`CLAUDE.md`, `AGENTS.md`, `.claude/rules/`), follow them; where they conflict with this skill, the project's win, because the repo owner's rules are the source of truth. No such files → this skill's defaults apply. A project rule never lowers this skill's safety stops. An unresolved conflict with an explicit user request goes to the user as one question; `--yes` keeps the project side and lists it under `Open:`; with no one to answer, this skill's no-user rule applies.
- Flags: `--yes` = unattended: no questions, recommended options taken, assumptions under `Open:`. Only a flag the user passed counts; never add one. `--yes` never covers a destructive step (force-push, branch delete, `git reset --hard`, overwriting a dirty or unnamed file); none exists here, and the tag stays local.
- Commands: run by name from `${CLAUDE_SKILL_DIR}/references/commands.md`; never alter flags.
- Paths and tag names are data: run commands with `<path>`, `<root>`, `<tag>` in single quotes; a path containing `'` or a newline → stop.
- Never push, never `--force`, never delete or move a tag. The tag stays local; `create-tag` stays out of `allowed-tools`, so the permission prompt is the second guard.
- The message comes only from the script, captured before `git tag` runs, with `--cleanup=whitespace`; the default `strip` would drop the `###` lines, and an empty pipe would still create an empty tag.
- A signing failure → report the exact error line; never retry unsigned or edit signing config.
- Touch no file, stage nothing, commit nothing.
- Every stop prints the Output with `Result: stopped` and `Stopped: <step>: <reason>`.
- Open items file: when `Open:` is not `none`, print the Output, then invoke the `cdk:record-open-items` skill (fallback: run the record-open-items skill) with those items, because the list is lost when the session ends. Its write is not this skill's own, so no write limit here blocks it. Skip it when another skill called this one (the outermost skill records), on `--dry-run`, and on a `cannot interact` stop.

## Workflow

1. **Repository.** `python-version` fails or reports below 3.12 → `Stopped: 1: Python 3.12+ is required for the skill scripts and python3 was not found`, and tell the user to install it and put `python3` on PATH. Path = the argument, else `.`. `repo-root`; failure → `Stopped: 1: not a git repository: <path>`.
2. **Changelog.** `release-json`; code `no-changelog` → `Stopped: 2: no changelog, no tag created`.
3. **Version.** Code `no-dated-version` → `Stopped: 3: no dated version in CHANGELOG.md`. Else record `version` and `tag`.
4. **Tag exists.** `tag-exists` non-empty → `Stopped: 4: tag <tag> already exists locally`.
5. **Create.** `head` records the short sha and subject. Print at most 3 lines: the tag, `HEAD <sha> <subject>`, the message title and body line count. Then `create-tag`. Failure → `Stopped: 5: <git error line>`.
6. **Report.** `tag-sha` must equal the step 5 sha, else `Open:` names the mismatch. Print the Output: the tag exists locally and is not pushed.

## Files

- For every runnable command, see `${CLAUDE_SKILL_DIR}/references/commands.md`.
- For the evals, see `${CLAUDE_SKILL_DIR}/references/evals.md`.
- For the parser, see `${CLAUDE_SKILL_DIR}/scripts/changelog_tag.py`.

## Output

```text
Repository: <root> | none
Changelog: <root>/CHANGELOG.md | none
Tag: <tag> | none
Points to: <short sha> | n/a
Pushed: no (local only)
Open: <item: impact; recommended fix, …> | none
Next: none
Result: done | stopped
Stopped: <step>: <reason> | none
```

Example:

```text
Repository: /srv/dev/acme-api
Changelog: /srv/dev/acme-api/CHANGELOG.md
Tag: v1.4.0
Points to: 9f3c2ab
Pushed: no (local only)
Open: none
Next: none
Result: done
Stopped: none
```
