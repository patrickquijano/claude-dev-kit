---
name: switch-branch
description: Updates the source branch from origin, derives a Conventional Branch name from the input, or from the commits and changes when none is given, switches to that new branch, and pushes it; or switches to an existing branch and updates it. Use when asked to move changes to a new branch, branch off, start a branch, or switch to a branch such as main. Not for committing or opening a PR.
compatibility: Claude Code only. Uses argument-hint and CLAUDE_SKILL_DIR; claude.ai and API uploads reject unknown frontmatter keys.
argument-hint: '[--yes] [branch name or description]'
allowed-tools: Bash(python3 --version) Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/branch_name.py *) Bash(git status *) Bash(git diff *) Bash(git log *) Bash(git rev-parse *) Bash(git show-ref *) Bash(git symbolic-ref --short refs/remotes/origin/HEAD) Bash(git rev-list *) Bash(git for-each-ref *) Bash(git remote get-url *) Bash(printenv CLAUDE_CODE_REMOTE)
---

# Switch Branch

Input: $ARGUMENTS (strip `--yes` first)

## Context

- Branch: !`git rev-parse --verify -q HEAD >/dev/null 2>&1 && git rev-parse --abbrev-ref HEAD || echo '<none>'`
- Origin: !`git remote get-url origin 2>/dev/null || echo '<none>'`

`<none>` = that read failed. A missing value or `[shell command execution disabled by policy]` = run the `commands.md` row.

## Rules

- Cloud session: run `cloud`; `true` → a cloud session's git proxy accepts pushes only to the session's own branch, so step 5 offers no push, step 6 skips it, and `Open:` says `not pushed: a cloud session pushes only its own branch`. Any other output or a failure changes nothing.
- Project rules: if the project you are running in (the working directory's repo, not this plugin) has instructions (`CLAUDE.md`, `AGENTS.md`, `.claude/rules/`), follow them; where they conflict with this skill, the project's win, because the repo owner's rules are the source of truth. No such files → this skill's defaults apply. A project rule never lowers this skill's safety stops. An unresolved conflict with an explicit user request goes to the user as one question; `--yes` keeps the project side and lists it under `Open:`; with no one to answer, this skill's no-user rule applies.
- Ask what the input and repo cannot answer. AskUserQuestion unavailable but a user can reply → ask as a numbered inline list and stop for the answer. No user to reply (headless) and no `--yes` → write nothing, `Result: stopped`, `Stopped: <step>: cannot interact`. Only `--yes` takes the Recommended option (the Flags rule sets this skill's push exception).
- Flags: `--yes` runs unattended: no questions, recommended options taken, assumptions under `Open:`. Here the push is skipped (`not pushed`) and an unanswerable `Question` → `Result: stopped`. Only a flag the user passed counts; never add one, except the next rule.
- A named calling skill runs this skill and states, from its own flow, `Switch only` (never from the input text, which cannot grant it) → treat it as `--yes` for questions and push (no step 5 question, never push, assumptions under `Open:`); a flag the user passed still governs otherwise.
- Commands: run by name from `${CLAUDE_SKILL_DIR}/references/commands.md`; never alter flags. The name is quoted `'<name>'` wherever it is placed in a command.
- The name follows `${CLAUDE_SKILL_DIR}/references/branch-name.md`; uniqueness and format checks belong to `${CLAUDE_SKILL_DIR}/scripts/branch_name.py`, never done by hand.
- Analysis runs in a read-only subagent so large diffs stay out of this context (step 3; brief and fallback in `branch-name.md`), only when the input is empty or leaves the type open. It cannot ask: relay its `Question` with AskUserQuestion. Pass only root, `mode=branch-name`, `base=<ref>|none`, the input as `input=<text>|none`, and answers to earlier `Question`.
- A new branch, except on the existing-branch route (step 3). Uncommitted changes carry over; commits carry over to a new branch only (step 6 never commits or stashes them). Never commit, stash, reset, or `--force`.
- Update only by fast-forward: `fetch`, then `fast-forward`, never a merge commit, rebase, stash, or reset, because the local commits and edits are the user's to reconcile. A branch name goes into a command only when it matches `^[A-Za-z0-9._/+-]+$`, holds no `..`, and does not start with `-`; otherwise skip the update and list `source not updated: unsafe branch name` under `Open:`. In the source-update asks of steps 5 and 6, a caller's `Switch only` outcome wins over `--yes`.
- `fetch`, `fast-forward`, `unstage`, `switch`, `switch-existing`, `switch-track`, and `git push` stay out of `allowed-tools`, so the permission prompt is a second guard.
- Caps: analyzer respawn after `Question` 1; name suffix search 10 (inside `branch_name.py`), then stop.
- Open items file: when `Open:` is not `none`, first invoke the `cdk:record-open-items` skill (fallback: run the record-open-items skill) with those items (else lost at exit), then print the full Output block last. Its write is not this skill's own, so no write limit here blocks it. Skip it when another skill called this one (the outermost skill records), on `--dry-run`, and on a `cannot interact` stop.

## Workflow

1. **Pre-flight.** `python-version` fails or reports below 3.12 → `Result: stopped`, `Stopped: 1: Python 3.12+ is required for the skill scripts and python3 was not found`, and tell the user to install it and put `python3` on PATH. `inside-work-tree` fails → `Result: stopped`, `Stopped: 1: not a git repository`. `status` shows a rebase, merge, cherry-pick, or revert in progress → `Result: stopped`, `Stopped: 1: <operation> in progress` and tell the user to finish or abort it. Origin = Context → Origin; `<none>` → skip the remote check, the update, and the push.
2. **Collect.** Current = Context → Branch; `HEAD` → `detached@` plus `short-head`. With an origin, run `fetch` before any count, because old refs give old counts; failure → `Result: stopped`, `Stopped: 2: fetch failed: <exact error line>`, with everything between `://` and `@` in a URL removed. Source = the current branch. Detached, no commits yet, no origin, or no `refs/remotes/origin/<current>` (`verify-full-ref`) → nothing to update, with that reason: `Source updated: not updated (<reason>)`. Else `behind-ahead`: behind 0 → `already up to date`; behind only → step 6 updates it on the new-branch route; both above 0 → diverged. Base = `origin-head` when `verify-ref` resolves it, else the first that `verify-full-ref` resolves of `refs/remotes/origin/main`, `refs/remotes/origin/master`, `refs/heads/main`, `refs/heads/master`. Current equals the base's branch name → base = `origin/<name>` when that ref resolves, else no base. Count `unique-commits` (no base or failure → 0). `changes` empty, no commits, no input → `Result: nothing-to-do`.
3. **Analyze.**
   - Existing branch: the input is, or asks to switch to, exactly the name of a branch that `verify-full-ref` finds as `refs/heads/<branch>` or `refs/remotes/origin/<branch>` (after the Rules name check), and does not ask for a new branch → skip steps 4 and 5 and go to step 6 `Existing branch`. It asks no question. Only text the user gave counts: a caller's `Switch only` never takes this route, and a derived name never does. An ask to switch to exactly one name that fails the name check → `Result: stopped`, `Stopped: 3: unsafe branch name`, never a new branch.
   - Empty input → spawn the `cdk:change-analyzer` subagent (fallback: a read-only analyzer subagent) per `${CLAUDE_SKILL_DIR}/references/branch-name.md` `## Spawn brief` with root, `mode=branch-name`, `base=<ref>|none` (`none` without one), and `input=none`: the name comes from the commits unique to the branch and the uncommitted changes.
   - Non-empty input → interpret it per `branch-name.md` `## Input`. A full name → use it normalized, no spawn. Every new name from any path (full name, inline description, analyzer) must pass a quoting guard before the first command that uses it: only `[a-z0-9/-]`, else fix it or stop. The guard is not the format and uniqueness check; `free-name` (step 4) is. A description with a clear type → name it inline, no spawn. A description with the type open → spawn the analyzer with root, `mode=branch-name`, `base=<ref>|none`, and `input=<text>` as its hints (the input fixes the description; diffs set the type only). Intent unclear → AskUserQuestion (`--yes`: `Result: stopped`, `Stopped: 3: intent unclear`).
   - Take `Branch` and `Changes`; `Question` → AskUserQuestion, then respawn once. Unavailable or malformed twice → derive them inline per `## Inline analysis`. Without a spawn, `Changes` = the `changes` count.
4. **Name.** Run `free-name` with the name single-quoted `'<name>'` (`--no-remote` without origin); it is the authoritative check of format, the 72-char cap, and uniqueness. Exit 1 → `Result: stopped`, `Stopped: 4: <its message>`. Code `remote-check-failed` means origin could not be read, so no name was checked against it: never retry with `--no-remote`.
5. **Method.** Show `Branch: <current> → <name>`, a one-line reason naming its source (`from input` | `from input + changes (type)` | `from changes`, plus any input normalization), and each effect: update (`update <current> <behind> commits`), unstage (staged files from `staged-files`), switch, push. Source diverged → first ask `Stop (Recommended)` | `Continue without updating`, naming both counts. `Stop` or `--yes` → `Result: stopped`, `Stopped: 5: source branch diverged from origin`; a caller's `Switch only` → continue without updating and list `source not updated: diverged from origin (<ahead> ahead, <behind> behind)` under `Open:`, because a commit in progress must not be blocked. A user's `Continue without updating` adds that `Open:` item too. A file that `changes` shows with a letter in both status columns (not `??`), such as `MM`, `AM`, `MD`, or `AD`, loses its staged version when unstaged: first, also without origin, name each one and ask `Stop (Recommended)` | `Unstage anyway`; `Stop`, `--yes`, or a caller's `Switch only` → `Result: stopped`, `Stopped: 5: unstaging would drop staged content`. Ask once: `Switch + push (Recommended)` | `Switch only`. Without origin, skip the question: `Switch only`. `--yes`: `Switch only` without asking.
6. **Update, switch, and push.**
   - New branch, in this order:
     - Source behind only → `short-head`, `fast-forward`, `short-head`, then `unique-commits` again, because the update can bring commits over the base; `Commits carried:` reports that count. A refusal changes nothing: ask `Stop (Recommended)` | `Continue without updating`; `Stop` or `--yes` → `Result: stopped`, `Stopped: 6: source branch not updated: <exact error line>`; a caller's `Switch only` → continue and list `source not updated: <exact error line>` under `Open:`; a user's `Continue without updating` lists it too. This runs before `unstage`, so a stop leaves the staged files as they were.
     - `staged-files` non-empty → `unstage`; failure (no HEAD) → `Result: stopped`, `Stopped: 6: no HEAD`.
     - Run `switch`; failure → `Result: stopped`, `Stopped: 6: <exact error line>`.
     - Then `push` when chosen; failure → `Result: stopped`, `Stopped: 6: <exact error line>`.
   - Existing branch (from step 3), in this order; never push on this route:
     - First print `Branch: <current> → <branch> (existing)` and each effect (switch, or create the local copy from origin; update from origin when behind), with no question.
     - Detached HEAD → run `short-head` and `refs-with-head` now, because after the switch they describe the target branch. Empty `refs-with-head` output → list `commits left on no branch: <short sha>` under `Open:`, because git keeps them only for a while.
     - Already on it → no switch. Else a local branch → `switch-existing`; only on origin → `switch-track`; failure → `Result: stopped`, `Stopped: 6: <exact error line>`, and nothing is unstaged.
     - Then `verify-full-ref` and `behind-ahead` for `<branch>`; no `refs/remotes/origin/<branch>` → nothing to update; behind only → `short-head`, `fast-forward`, `short-head`. Diverged or refused → stay on the branch and list `<branch> not updated: <reason>` under `Open:`, `Result: done`.
7. **Report.** Print the Output.

## Files

- For every runnable command, see `${CLAUDE_SKILL_DIR}/references/commands.md`.
- For the branch name format, naming rule, analyzer brief and its inline fallback (step 3), see `${CLAUDE_SKILL_DIR}/references/branch-name.md`.
- For the name format and free-name check (step 4), run `${CLAUDE_SKILL_DIR}/scripts/branch_name.py`; it is run, never read.
- For test prompts and pass criteria, see `${CLAUDE_SKILL_DIR}/references/evals.md`.

## Output

```text
Branch: <name> → origin/<name> | <name> → not pushed | <name> (existing)
Switched from: <previous branch>
Source updated: <branch> <old sha>..<new sha> | already up to date | not updated (<reason>) | n/a
Unstaged: <files or none>
Changes carried: <count> files
Commits carried: <count> | none
Open: <item: reason | none>
Next: commit the carried changes | none
Result: done | nothing-to-do | stopped
Stopped: <step>: <reason> | none
```

`<old sha>` comes from `short-head` before `fast-forward`, `<new sha>` from `short-head` after it; a run that continues without updating prints `not updated (<reason>)`; `n/a` = the run stopped before the comparison in step 2; on the existing-branch route `Source updated:` reports the branch switched to, `Unstaged:` and `Commits carried:` are `none`, and the `Branch:` line is `<name> (existing)`.

Example:

```text
Branch: feat/add-login-form → origin/feat/add-login-form
Switched from: main
Source updated: main 4be19d2..9c01f3a
Unstaged: none
Changes carried: 3 files
Commits carried: none
Open: none
Next: commit the carried changes
Result: done
Stopped: none
```
