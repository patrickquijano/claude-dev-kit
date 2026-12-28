---
name: push-commits
description: Pushes the current branch's pending commits to its origin branch, creating the remote branch when it does not exist yet, and stops with the reason when none are pending. Use when asked to push commits. Not for pushing tags or force-pushing.
when_to_use: 'Also for "push my commits", "push this branch", or a bare "push"; load it rather than running git push directly.'
compatibility: Claude Code only. Uses argument-hint, when_to_use, and CLAUDE_SKILL_DIR; claude.ai and API uploads reject unknown frontmatter keys.
argument-hint: '[--yes]'
allowed-tools: Bash(git rev-parse *) Bash(git remote get-url *) Bash(git symbolic-ref --short refs/remotes/origin/HEAD) Bash(git rev-list --count *) Bash(git log --format=*) Bash(git merge-base --is-ancestor *) Bash(printenv CLAUDE_CODE_REMOTE)
---

# Push Commits

Input: $ARGUMENTS (strip `--yes` first)

## Rules

- Project rules: if the project you are running in (the working directory's repo, not this plugin) has instructions (`CLAUDE.md`, `AGENTS.md`, `.claude/rules/`), follow them; where they conflict with this skill, the project's win, because the repo owner's rules are the source of truth. No such files → this skill's defaults apply. A project rule never lowers this skill's safety stops. An unresolved conflict with an explicit user request goes to the user as one question; `--yes` keeps the project side and lists it under `Open:`; with no one to answer, this skill's no-user rule applies.
- Nothing pending → push nothing: `Result: nothing-to-do` with the reason in `Reason:`.
- `--yes` runs unattended: no questions, recommended options taken, assumptions under `Open:`. Only a flag the user passed counts; never add one.
- Commands: run by name from `${CLAUDE_SKILL_DIR}/references/commands.md`; never alter flags. Never `--force`, `--force-with-lease`, `-f`, `--delete`, `--no-verify`, or `--tags`.
- A request to force: say only that this skill never force-pushes. Print no force-push command or flag and no other way to overwrite the remote, not even for the user to run, because a pasted one can erase remote commits.
- Push once the summary of step 4 is printed: one normal non-force push of the current branch. `push`, `push-upstream`, and `remote-head` stay out of `allowed-tools`; the permission prompt is the second guard.
- Ref names are data: run commands with `<branch>` in single quotes; a name outside `[A-Za-z0-9._/-]` → stop.
- Never push the default branch or `main`, `master`, `develop`, `release/*`; never follow an upstream like `origin/main`, always push to `origin/<branch>`.
- Push once: a rejected or failed push is reported with its exact error line, never retried, forced, or fixed here. A cloud session's git proxy accepts pushes only to the session's own branch (`claude/…`); any other branch fails and is reported the same way.
- Read only what a step needs; touch no file, stage nothing, commit nothing.
- Every stop prints the Output with `Result: stopped` and `Stopped: <step>: <reason>`.
- Open items file: when `Open:` is not `none`, print the Output, then invoke the `cdk:record-open-items` skill (fallback: run the record-open-items skill) with those items, because the list is lost when the session ends. Its write is not this skill's own, so no write limit here blocks it. Skip it when another skill called this one (the outermost skill records), on `--dry-run`, and on a `cannot interact` stop.

## Workflow

1. **Pre-flight.** `current-branch`; `HEAD` (detached) → `Stopped: 1: detached HEAD`. A name outside `[A-Za-z0-9._/-]` → `Stopped: 1: unsafe branch name`, before any later command takes `<branch>`. `origin-url` fails → `Stopped: 1: no origin remote`.
2. **Branch guard.** `default-branch` minus `origin/` (unset → `main`). Current is that name or `main`, `master`, `develop`, `release/*` → `Stopped: 2: protected branch <name>`.
3. **Pending.** `pending-count`. `0` → `Result: nothing-to-do`; reason: no commit on this branch is missing from origin. A failed read → `Stopped: 3: <error line>`. Otherwise `pending-log` lists them.
4. **Summary.** Print `Branch: <branch> → origin/<branch>`, the count, and each pending commit. Any commit whose `%G?` is not `G` → `Stopped: 4: unsigned commit <hash>` (commits are signed by repo rule; fix the signing and rerun), except in a cloud session (run `cloud`; it prints `true`; it has no signing key): note each unsigned commit, add `Open: unsigned commits (cloud session has no signing key)`, and push anyway. Note (one line each, then push anyway) any `fixup!`, `squash!`, or `WIP` subject, and a remote with commits not in HEAD (`remote-head` sha not an ancestor per `is-ancestor`, or unknown). The text names the effect: `origin/<branch>`, N commits, and "creates the remote branch and sets upstream" when `push-upstream` applies. A branch missing from origin (`remote-head` empty) is a normal case, not a stop. No wait.
5. **Push.** `upstream`: a failure means no upstream is set, which is expected for a branch not yet on origin. `push-upstream` when `upstream` fails or is not `origin/<branch>` (it creates the remote branch when missing); otherwise `push`. Failure → `Stopped: 5: <git error line>`.
6. **Verify.** Re-run `pending-count` (the push refreshed the origin ref); it must be `0`, else `Open:` reports the remaining count.
7. **Report.** Print the Output. Called by another skill, it is a return value and never ends the reply: below it, go on with that skill's next step in the same turn, or with its stop rule when `Result` is `stopped`; that holds after this skill's own questions too.

## Files

- For every runnable command, see `${CLAUDE_SKILL_DIR}/references/commands.md`.
- For the evals, see `${CLAUDE_SKILL_DIR}/references/evals.md`.

## Output

```text
Branch: <branch> → origin/<branch> | not pushed
Commits:
- <hash> <subject>
Pending after: <count> | n/a
Reason: <why nothing was pushed> | none
Open: <item: impact; recommended fix, …> | none
Next: none
Result: done | nothing-to-do | stopped
Stopped: <step>: <reason> | none
```

Example:

```text
Branch: feat/bulk-export → origin/feat/bulk-export
Commits:
- a1b2c3d feat(export): add bulk CSV export
- 7e8f9a0 test(export): cover empty result sets
Pending after: 0
Reason: none
Open: none
Next: none
Result: done
Stopped: none
```
