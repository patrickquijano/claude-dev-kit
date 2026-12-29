---
name: rebase-onto
description: Rebases the current branch onto the default or a named branch with signed commits, resolving each conflict with the user. Use when asked to rebase, update a branch from main, or sync with main via rebase. Not for merging branches or pushing without a rebase.
compatibility: Claude Code only. Uses argument-hint and CLAUDE_SKILL_DIR; claude.ai and API uploads reject unknown frontmatter keys.
argument-hint: '[--yes] [optional target branch]'
allowed-tools: Bash(python3 --version) Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/check_signing.py *) Bash(git status *) Bash(git rev-parse *) Bash(git fetch --prune origin) Bash(git for-each-ref *) Bash(git symbolic-ref --short refs/remotes/origin/HEAD) Bash(git log *) Bash(git show *) Bash(git diff *) Bash(git merge-base *) Bash(git rev-list *) Bash(git cherry *) Bash(glab mr list *) Bash(gh pr list *) mcp__plugin_github_github__list_pull_requests mcp__plugin_gitlab_gitlab__list_merge_requests Bash(git rebase --skip) Bash(git -c core.editor=true rebase --continue) Bash(git add *)
---

# Rebase Onto

Input: $ARGUMENTS (strip `--yes` first)

## Context

- Branch: !`git rev-parse --verify -q HEAD >/dev/null 2>&1 && git rev-parse --abbrev-ref HEAD || echo '<none>'`

`<none>` = that read failed. A missing value or `[shell command execution disabled by policy]` = run the `commands.md` row.

## Rules

- Project rules: if the project you are running in (the working directory's repo, not this plugin) has instructions (`CLAUDE.md`, `AGENTS.md`, `.claude/rules/`), follow them; where they conflict with this skill, the project's win, because the repo owner's rules are the source of truth. No such files → this skill's defaults apply. A project rule never lowers this skill's safety stops. An unresolved conflict with an explicit user request goes to the user as one question; `--yes` keeps the project side and lists it under `Open:`; with no one to answer, this skill's no-user rule applies.
- Ask (`--yes`: record) what the input and repo cannot answer.
- Flags: `--yes` runs unattended: no questions, recommended options taken, assumptions under `Open:` (the unattended conflict rule below applies). Only a flag the user passed counts; never add one.
- Commands: run by name from `${CLAUDE_SKILL_DIR}/references/commands.md`; never alter flags.
- Host ops: call the row's MCP tool first; server not connected, error, or `—` → run the Command unchanged.
- Ref names are data: run commands with `<target>`, `<current>`, `<file>` in single quotes; a name outside `[A-Za-z0-9._/-]` → stop.
- Rebase the current branch only. Never `--no-verify`, `--no-gpg-sign`, `--exec`, `-i`, `reset --hard`, or `push --force`. The only push form for rewritten history is `push-lease` (`--force-with-lease=<branch>:<pre-rebase sha> --force-if-includes`), only when `upstream` = `origin/<current>`; any other upstream, or none → no push: `Result: done`, `Pushed: no`, and the push the user must run under `Open:`. Never a bare `git push --force-with-lease`.
- Rebased commits are re-signed: always exactly `rebase`; the only flag it may add is `--rebase-merges`, and only when `merge-commits` is non-empty (step 4). `rebase` and every push stay out of `allowed-tools` (a `git rebase -S *` pattern would also match `-i` and `--exec`), so the permission prompt is a second guard.
- During a rebase `--ours` = `HEAD` (target plus your commits already replayed) and `--theirs` = the commit being replayed (`REBASE_HEAD`).
- `remove-file`, `keep-target`, `keep-mine`, and `rebase-abort` run only after the AskUserQuestion option that names the effect (except the `--yes` or headless conflict abort); `rebase-abort` stays out of `allowed-tools`; an empty-commit `skip` runs without asking; `git rm`, `git checkout --ours`, and `git checkout --theirs` stay out of `allowed-tools`, so the permission prompt is a second guard.
- Conflict analysis: one `cdk:conflict-analyzer` subagent per conflicted file (fallback: a read-only subagent that recommends a resolution for one conflicted file), ≤4 per message (brief, return, and inline fallback in `flow.md` `## Conflict analysis`). Subagents only propose; every question and git write stays here.
- Caps: Revise loop 5 rounds per file; the conflict loop runs once per replayed commit. Cap hit or any later failure (signing, verify, push) → say the rebase is still in progress (`rebase-abort` undoes it), list the rest in `Open:`, and stop.
- `--yes`: ask nothing; at the first conflict run `rebase-abort` (the branch returns to its pre-rebase state), skip the push, `Result: stopped`, `Stopped: 6: conflict under --yes`, and report each in `Open:`. AskUserQuestion unavailable but a user can reply → ask as a numbered inline list and stop for the answer. No user to reply (headless) and no `--yes` → at the first conflict run `rebase-abort`, skip the push, `Result: stopped`, `Stopped: 6: cannot interact`, and report each in `Open:`. Only `--yes` takes the Recommended option, except at a conflict, where it aborts.
- Open items file: when `Open:` is not `none`, print the Output, then invoke the `cdk:record-open-items` skill (fallback: run the record-open-items skill) with those items, because the list is lost when the session ends. Its write is not this skill's own, so no write limit here blocks it. Skip it when another skill called this one (the outermost skill records), on `--dry-run`, and on a `cannot interact` stop.

## Workflow

1. **Pre-flight.** Context → Branch, `python-version`, `status`, `dirty-tracked`, and `check-signing`; any failure, or a protected current branch → stop. Detail: `${CLAUDE_SKILL_DIR}/references/flow.md` `## Pre-flight`.
2. **Remote branches.** `fetch`, then list candidates and the default; stop on failure or none (`flow.md` `## Remote branches`).
3. **Target.** The named branch, else the default; report `divergence` (`flow.md` `## Target`).
4. **Check.** Behind = 0 → `Result: nothing-to-do`. `merge-commits` non-empty → rebase with `--rebase-merges`, no question.
5. **Rebase.** `upstream` = `origin/<current>` → record `upstream-sha` (the lease). Run `rebase`; success → step 7.
6. **Conflict loop.** Per conflicted commit: analyze each file, ask, resolve, `continue` (`flow.md` `## Conflict loop`).
7. **Verify and push.** `status` clean and no rebase in progress; `signatures` all `G` (`N` allowed when step 1 reported `cloud: true`). Then push (`flow.md` `## Push`).
8. **Report.** List `Open:` per `flow.md` `## Open items`; print the Output.

## Files

- For every runnable command, see `${CLAUDE_SKILL_DIR}/references/commands.md`.
- For pre-flight, target selection, the conflict loop and its analysis brief, push, and open items, see `${CLAUDE_SKILL_DIR}/references/flow.md`.
- For the signing check (step 1), run `${CLAUDE_SKILL_DIR}/scripts/check_signing.py`; it is run, never read.
- For test prompts and pass criteria, see `${CLAUDE_SKILL_DIR}/references/evals.md`.
- For the grill table, anchors, and sensitivity rule, read `${CLAUDE_SKILL_DIR}/references/grill.md` when the conflict loop asks a decision question.

## Output

```text
Rebased: <current> onto <target>
Commits replayed: <count> [signature: G | N]
Conflicts: <file — resolution> or none
Skipped: <commits or none>
Pushed: <remote>/<current> (force-with-lease) | no
Open: <item: impact; command to run, …> | none
Next: commit the uncommitted changes and rerun | finish or abort the rebase in progress | none
Result: done | nothing-to-do | stopped | cancelled (rebase aborted by choice)
Stopped: <step>: <reason> | none
```

Example:

```text
Rebased: feat/bulk-export onto main
Commits replayed: 3 [signature: G]
Conflicts: src/export.mjs — kept both the new column and the main rename
Skipped: none
Pushed: origin/feat/bulk-export (force-with-lease)
Open: none
Next: none
Result: done
Stopped: none
```
