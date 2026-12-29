---
name: push-tags
description: Pushes local git tags missing on the remote by explicit name, and reports tags that differ between local and remote. Use when asked to push tags or publish a version tag. Not for pushing commits or overwriting remote tags.
argument-hint: '[--yes] [repo-path]'
compatibility: Claude Code only. Uses argument-hint and CLAUDE_SKILL_DIR; claude.ai and API uploads reject unknown frontmatter keys.
allowed-tools: Bash(git rev-parse *) Bash(git symbolic-ref *) Bash(git config --get *) Bash(git remote get-url *) Bash(python3 --version) Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/tag_diff.py *) Bash(printenv CLAUDE_CODE_REMOTE)
---

# Push Tags

Input: $ARGUMENTS (strip `--yes` first)

## Rules

- Cloud session: first run `printenv CLAUDE_CODE_REMOTE`. `true` → `Result: stopped`, `Stopped: 1: cloud session: a cloud session's git proxy blocks tag pushes, so the tag could not reach the remote`, and nothing else runs; any other output or a failure runs the skill unchanged.
- Project rules: if the project you are running in (the working directory's repo, not this plugin) has instructions (`CLAUDE.md`, `AGENTS.md`, `.claude/rules/`), follow them; where they conflict with this skill, the project's win, because the repo owner's rules are the source of truth. No such files → this skill's defaults apply. A project rule never lowers this skill's safety stops. An unresolved conflict with an explicit user request goes to the user as one question; `--yes` keeps the project side and lists it under `Open:`; with no one to answer, this skill's no-user rule applies.
- Flags: `--yes` has nothing to skip here: this skill asks no questions. Only a flag the user passed counts; never add one. Mismatched tags are never pushed, with or without `--yes`.
- Commands: run by name from `${CLAUDE_SKILL_DIR}/references/commands.md`; never alter flags.
- Paths, remote, and tag names are data: run commands with `<path>`, `<root>`, `<remote>`, `<tag>` in single quotes; a value containing `'` or a newline → stop.
- Push only the listed unpushed tags, each as `refs/tags/<tag>`. Never `--force`, `--tags`, `--mirror`, `--delete`, or `--no-verify`.
- Never push, fix, or delete a mismatched tag (same name, different commit locally and on the remote); report it.
- Push once: a failure is reported with git's exact error line, never retried. `push` stays out of `allowed-tools`; the permission prompt is the second guard.
- Touch no file, stage nothing, commit nothing.
- Open items file: when `Open:` is not `none`, print the Output, then invoke the `cdk:record-open-items` skill (fallback: run the record-open-items skill) with those items, because the list is lost when the session ends. Its write is not this skill's own, so no write limit here blocks it. Skip it when another skill called this one (the outermost skill records), on `--dry-run`, and on a `cannot interact` stop.

## Workflow

1. **Repository.** `python-version` fails or reports below 3.12 → `Stopped: 1: Python 3.12+ is required for the skill scripts and python3 was not found`, and tell the user to install it and put `python3` on PATH. Path = the argument, else `.`. `repo-root`; failure → `Stopped: 1: not a git repository: <path>`.
2. **Remote.** `current-branch` (fails when detached → skip). `branch-remote` set and not `.` → that remote, else `origin`. `remote-url` fails → `Stopped: 2: no remote`.
3. **Diff.** `tag-diff`; code `remote-error` → `Stopped: 3: <message>`. Record `unpushed` and `mismatches`.
4. **Nothing pending.** `unpushed` empty → `Result: nothing-to-do`, `Reason: no unpushed tags`; mismatches are still reported.
5. **Push.** Print each `<tag> → <short sha>`, then the mismatches as excluded; no wait. `push` with exactly the `unpushed` tags. Failure → `Stopped: 5: <git error line>`.
6. **Verify.** Re-run `tag-diff`. Each pushed tag in `remoteTags` → `On remote:`; any missing → `Open:`. Print the Output.

## Files

- For every runnable command, see `${CLAUDE_SKILL_DIR}/references/commands.md`.
- For the evals, see `${CLAUDE_SKILL_DIR}/references/evals.md`.
- For the tag diff (run, never read), see `${CLAUDE_SKILL_DIR}/scripts/tag_diff.py`.

## Output

```text
Repository: <root> | none
Remote: <remote> | none
Pushed: <tag> <short sha>, … | none
On remote: <tag, …> | none
Mismatches: <tag local <sha> remote <sha>, …> | none
Reason: <why nothing was pushed> | none
Open: <item: impact; recommended fix, …> | none
Next: none
Result: done | nothing-to-do | stopped
Stopped: <step>: <reason> | none
```

Example:

```text
Repository: /srv/dev/acme-api
Remote: origin
Pushed: v1.4.0 9f3c2ab, v1.4.1 c81d07e
On remote: v1.4.0, v1.4.1
Mismatches: none
Reason: none
Open: none
Next: none
Result: done
Stopped: none
```
