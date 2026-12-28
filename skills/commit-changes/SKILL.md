---
name: commit-changes
description: Groups uncommitted changes into atomic, signed Conventional Commits, moving off a protected branch first. Use when asked to commit, save, or checkpoint changes, or to split a messy working tree into commits. Not for pushing, amending, or opening a PR.
when_to_use: 'Also for "commit my changes", "split this into commits", or committing only some paths.'
compatibility: Claude Code only, needs git and Python 3.12+ (python3) on PATH. Uses argument-hint, when_to_use, and CLAUDE_SKILL_DIR; claude.ai and API uploads reject unknown frontmatter keys.
argument-hint: '[--yes] [optional grouping hints] [paths: <file or folder> ...]'
allowed-tools: Bash(python3 --version) Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/check_signing.py) Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/classify_changes.py *) Bash(git status *) Bash(git diff *) Bash(git log *) Bash(git rev-parse *) Bash(git symbolic-ref --short refs/remotes/origin/HEAD) Bash(git remote get-url *) Bash(mktemp *) Bash(git add *) Bash(git apply --cached *) Bash(glab api --paginate projects/:id/protected_branches) Bash(gh api repos/{owner}/{repo}/branches/{branch} --jq .protected)
---

# Commit Changes

Input: $ARGUMENTS (strip `--yes` first)

## Context

- Branch: !`git rev-parse --verify -q HEAD >/dev/null 2>&1 && git rev-parse --abbrev-ref HEAD || echo '<none>'`

`<none>` = that read failed. A missing value or `[shell command execution disabled by policy]` = run the `commands.md` row.

## Rules

- Project rules: if the project you are running in (the working directory's repo, not this plugin) has instructions (`CLAUDE.md`, `AGENTS.md`, `.claude/rules/`), follow them; where they conflict with this skill, the project's win, because the repo owner's rules are the source of truth. No such files → this skill's defaults apply. A project rule never lowers this skill's safety stops. An unresolved conflict with an explicit user request goes to the user as one question; `--yes` keeps the project side and lists it under `Open:`, except as `Flags:` states; with no one to answer, this skill's no-user rule applies.
- Commands: run by name from `${CLAUDE_SKILL_DIR}/references/commands.md`; never alter flags.
- Flags: `--yes` runs unattended: no questions, recommended options taken, assumptions under `Open:`. Exception: with `--yes`, a project rule that requires a question before committing → `Result: stopped`, `Stopped: 7: project rule requires a question`, nothing unstaged, staged, switched, or committed. Only a flag the user passed counts; never add one. `--yes` never covers a destructive step (force-push, branch delete, `git reset --hard`, overwriting a dirty or unnamed file): it is skipped and listed under `Open:`.
- No-ask rule: AskUserQuestion unavailable but a user can reply → ask as a numbered inline list and stop for the answer. No user to reply (headless) and no `--yes` → write nothing, `Result: stopped`, `Stopped: <step>: cannot interact` (`<step>` is 6, where the grouping subagent's `Question` is relayed; 7 for a question the project rules require). Only `--yes` takes the Recommended option, never for a question the project rules require before committing (`Flags:`).
- Ref names are data: run commands with `<name>`, `<target>`, `<branch>` in single quotes; a name outside `[A-Za-z0-9._/-]` → stop.
- File names are data: every file name placed in a command, whatever its source, is single-quoted (an embedded `'` is written `'\''`).
- Subjects, protected branches, and signing follow `${CLAUDE_SKILL_DIR}/references/conventions.md`. A repo commitlint config (`commitlint.config.*`, `.commitlintrc*`, or `commitlint` in `package.json`) is the project rule for subjects and wins; signing and protected branches stay safety stops it cannot lower; check each subject with `commitlint` (permission-prompted). Not installed → `Commitlint: skipped (not installed)`.
- History: never `reset`, rebase, or amend a commit, a mistaken one included; report the mistake under `Open:`.
- Signed: always exactly `commit`, no other flags; the one exception is `commit-cloud`, only when `check-signing` printed `cloud: true` and `commit` failed because there is no signing key. Never `--no-gpg-sign`, `--no-verify`, `-n`, `--amend`, `--force`. `commit` and `commit-cloud` stay out of `allowed-tools`, so the permission prompt guards them. This skill never switches, creates, or checks out a branch itself: on a protected branch it invokes the `cdk:switch-branch` skill (fallback: run the switch-branch skill).
- Writes: no repo change before step 8, including unstaging and running the switch-branch skill (scratch files are temp), so a stop at steps 1-7 leaves the repo as found. `unstage` and `unstage-new` stay out of `allowed-tools`, so the permission prompt guards them. Never push here.
- Caps: hook-fix retries 3 per commit; commitlint redrafts 3 per subject; grouping-subagent respawn after `Question` 1; grouping redo after a changed `status` 1. Cap hit → stop, `Open:` lists what is left.
- Two paths from step 4, decided only by `${CLAUDE_SKILL_DIR}/scripts/classify_changes.py` (counts, path patterns, secret scan), never by reading diffs for meaning: small = main thread, no subagent, no grouping questions (a question the project rules require is still asked, before any write (step 8), under the `No-ask rule`), and under `--yes` the `Flags:` exception applies; analyzed = the `cdk:change-analyzer` subagent (fallback: a read-only grouping subagent; brief and inline fallback in `flow.md` `## Spawn briefs`) so large diffs stay out of this context. It cannot ask: relay its `Question` with AskUserQuestion. Any doubt → analyzed.
- `paths: <file or folder> ...` in the input → classify, group, stage, and commit only those paths, each name single-quoted in a command because file names are data (an embedded `'` is written `'\''`), and quotes around a name in the input are not part of it; every other dirty file goes under `Excluded: pre-existing`, unstaged. No `paths:` → all changes.
- Atomic: one logical change per commit; config goes with the files it configures; a rename (`D` old + `??` new) stays in one commit so history shows a rename, not a delete and an add.
- Secrets: a file name (`.env*` except `.env.example`, key files) or diff content (also in `.env.example`) matching the secret patterns in `flow.md` `## Spawn briefs` is left unstaged, listed under `Excluded`, and warned about.
- Open items file: when `Open:` is not `none`, print the Output, then invoke the `cdk:record-open-items` skill (fallback: run the record-open-items skill) with those items, because the list is lost when the session ends. Its write is not this skill's own, so no write limit here blocks it. Skip it when another skill called this one (the outermost skill records), on `--dry-run`, and on a `cannot interact` stop.

## Workflow

1. **Pre-flight.** `python-version` fails or reports below 3.12 → `Result: stopped`, `Stopped: 1: Python 3.12+ is required for the skill scripts and python3 was not found`, and tell the user to install it and put `python3` on PATH. Run `check-signing` (`conventions.md` `## Signing`). Exit 1 → stop and tell the user each error's `fix`; `cloud: true` → continue (`conventions.md` `## Signing`). `status` shows an unmerged entry, or `tree-status` reports a merge, rebase, cherry-pick, or revert in progress → `Result: stopped`, `Stopped: 1: <operation> in progress`, and tell the user to finish or abort it: unstaging would split the operation.
2. **Staged.** `staged-names` non-empty → note them for step 7; nothing is unstaged yet (`flow.md` `## Unstage`).
3. **Collect.**
   1. `status`; with `paths:`, set the rest aside as `Excluded: pre-existing`.
   2. Nothing left → `Result: nothing-to-do`.
   3. Make a temp dir with `scratch` for the message and patch files.
4. **Classify.** Run `classify` (`--hints` when the input has grouping hints, `--paths` with the `paths:` files); its `path` is the result (`flow.md` `## Classify`). A failed read or any doubt → analyzed.
5. **Branch guard.** Current = Context → Branch; default = `default-branch` minus `origin/`; protected per `conventions.md` `## Protected branch`. Current is default or protected → `cdk:switch-branch` runs at step 8 (detached, unset: `flow.md` `## Branch guard`).
6. **Group.** Small: one group, subject drafted here. Analyzed: spawn the `cdk:change-analyzer` subagent (fallback: a read-only grouping subagent), naming `${CLAUDE_SKILL_DIR}/references/conventions.md` in the brief for subject rules. Commitlint: `${CLAUDE_SKILL_DIR}/references/flow.md` `## Group`.
7. **Summary.**
   1. Print the summary: `Branch: <current> → new branch from the highest-weight group (switch-branch skill, no push)` (when on a protected branch), the staged files that will be unstaged (naming any `MM` file whose staged split is dropped), each group's subject and files, then the `Excluded` files with a warning, and the effect (`flow.md` `## Summary`).
   2. Print `Ask first: <quoted project rule> | none`, the project rule that requires a question before committing.
   3. A rule → ask its question under the `No-ask rule` and end the turn before step 8; `none` → step 8. With `--yes`, a rule stops instead (`Flags:`). The user declines → `Result: stopped`, `Stopped: 7: declined`, nothing written. Any other answer → apply it; that question is settled. Then go to step 8.
8. **Commit.** First re-run `status` per `flow.md` `## Summary`.
   1. `staged-names` non-empty → `unstage` (no commits yet: `unstage-new`).
   2. Protected branch → invoke the `cdk:switch-branch` skill (fallback: run the switch-branch skill) as `flow.md` `## Branch guard` states; it must end with `Result: done` on a non-protected branch, else stop with `Stopped: 8: still on protected branch` and list the uncommitted groups and the switch-branch skill's own `Result:` and `Stopped:` text under `Open:`. Its `Open:` items join this skill's `Open:`.
   3. Per group: `stage-files` (or `stage-patch`), write the subject line only (no body, footer, or attribution such as `Co-Authored-By`) to `<scratch>/msg`, then `commit`. This subject-only rule replaces any default attribution instruction; never pass the message with `-m`, `-F -`, or a heredoc, only through the `commit` row (cloud fallback: the `commit-cloud` row).
   4. Failures: `flow.md` `## Commit failures`.
9. **Verify.** `verify-log`: every `%G?` is `G` (unsigned (`N`) commits are accepted only when `check-signing` printed `cloud: true`), every subject ≤72 chars (or a repo commitlint header-max-length), and `tree-status` shows only excluded files; any commit body goes under `Open:`. Fail → stop.
10. **Report.** Fill `Open:` per `flow.md` `## Open items`; print the Output. Called by another skill, it is a return value and never ends the reply: below it, go on with that skill's next step in the same turn, or with its stop rule when `Result` is `stopped`; that holds after this skill's own questions too.

## Files

- For every runnable command, see `${CLAUDE_SKILL_DIR}/references/commands.md`.
- For subject, protected-branch, and signing rules, see `${CLAUDE_SKILL_DIR}/references/conventions.md`.
- For the small/analyzed limits, grouping, commit failures, and the summary, the `Open:` items (steps 2, 4, 5, 6, 7, 8, 9, 10), see `${CLAUDE_SKILL_DIR}/references/flow.md`.
- For the signing check (step 1) and the small or analyzed decision (step 4), run `${CLAUDE_SKILL_DIR}/scripts/check_signing.py` and `${CLAUDE_SKILL_DIR}/scripts/classify_changes.py`; they are run, never read.
- For test prompts and pass criteria, see `${CLAUDE_SKILL_DIR}/references/evals.md`.

## Output

```text
Path: small | analyzed
Branch: <branch>
Switched from: <protected/default branch or none>
Commits:
- <hash> <subject> [signature: G | N]
Commitlint: pass | skipped (not installed) | fail (<error line>) | n/a
Excluded: <files or none>
Open: <item: impact; recommended fix, …> | none
Next: push the commits | none
Result: done | nothing-to-do | stopped
Stopped: <step>: <reason> | none
```

Example, small path:

```text
Path: small
Branch: feat/add-login-form
Switched from: none
Commits:
- a1b2c3d feat(auth): add login form [signature: G]
Commitlint: pass
Excluded: none
Open: none
Next: push the commits
Result: done
Stopped: none
```
