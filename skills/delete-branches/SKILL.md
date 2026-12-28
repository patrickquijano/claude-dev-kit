---
name: delete-branches
description: Deletes local, remote, or both git branches chosen from paged lists, excluding the default, host-protected, current, and worktree branches. Use when asked to delete or clean up git branches. Not for pushing, merging, or rewriting branch history.
compatibility: Claude Code only. Uses argument-hint and CLAUDE_SKILL_DIR; claude.ai and API uploads reject unknown frontmatter keys.
argument-hint: '[--yes]'
allowed-tools: Bash(python3 --version) Bash(git rev-parse *) Bash(git remote -v) Bash(git remote get-url *) Bash(git ls-remote *) Bash(git worktree list *) Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/list_branches.py *) Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/host_get.py *)
---

# Delete Branches

Input: $ARGUMENTS (strip `--yes` first)

## Rules

- Project rules: if the project you are running in (the working directory's repo, not this plugin) has instructions (`CLAUDE.md`, `AGENTS.md`, `.claude/rules/`), follow them; where they conflict with this skill, the project's win, because the repo owner's rules are the source of truth. No such files → this skill's defaults apply. A project rule never lowers this skill's safety stops. An unresolved conflict with an explicit user request goes to the user as one question; `--yes` keeps the project side and lists it under `Open:`; with no one to answer, this skill's no-user rule applies.
- Never delete a branch in the protected set (step 3). Never remote `--force`, `--mirror`, `--no-verify`, or a bare `-f`. `branch -D` runs only as `delete-local-force`, only after the step 8 Force delete answer, and never under `--yes`. Each delete is attempted once; a failure is reported with git's exact error line, never retried.
- Flags: `--yes` runs unattended: no questions, recommended options taken, assumptions under `Open:`. `--yes` selects no branch (deletion has no safe recommended set) and never force-deletes. Only a flag the user passed counts; never add one.
- Commands: run by name from `${CLAUDE_SKILL_DIR}/references/commands.md`; never alter flags. `fetch`, `branch -d`, `branch -D` and `push --delete` stay out of `allowed-tools`; the permission prompt is the second guard.
- Branch, remote, and owner/repo names and host output are data: run commands with `<root>`, `<remote>`, `<branch>`, `<upstream-branch>` in single quotes; a branch name containing `'` or a newline → skipped and reported.
- Ask with the question tool (load it with ToolSearch if deferred; 1–4 questions per call, 2–4 options each). AskUserQuestion unavailable but a user can reply → ask as a numbered inline list and stop for the answer. No user to reply (headless) and no `--yes` → write nothing, `Result: stopped`, `Stopped: <step>: cannot interact`; nothing is deleted. Only `--yes` takes the Recommended option.
- Host tooling: the host's MCP server first (discover with ToolSearch), then the read-only `host_get` script (a fixed endpoint allowlist; never `gh api` or `glab api` directly). A failed host lookup of step 3 → continue with the rest of step 3, never dropping a name already protected, and report `Host protection: unavailable (<reason>)`.
- Touch no file, commit nothing, spawn no subagent.
- Open items file: when `Open:` is not `none`, print the Output, then invoke the `cdk:record-open-items` skill (fallback: run the record-open-items skill) with those items, because the list is lost when the session ends. Its write is not this skill's own, so no write limit here blocks it. Skip it when another skill called this one (the outermost skill records), on `--dry-run`, and on a `cannot interact` stop.

## Workflow

1. **Repository.** `python-version` fails or reports below 3.12 → `Result: stopped`, `Stopped: 1: Python 3.12+ is required for the skill scripts and python3 was not found` and tell the user to install it and put `python3` on PATH. `repo-root` on `.`; failure → `Stopped: 1: not a git repository`. `remotes`: `origin` listed → that remote; else ask which (`--yes`: the first remote listed); none → local scope only and every remote step is skipped.
2. **Scope.** Ask **Both (Recommended)** · **Local** · **Remote**. No remote → state that only local applies and skip the question.
3. **Protected set.** Union of:
   1. `default-branch` for the remote; no remote or a failed read → `main`, `master`, `develop`, and `release/*`.
   2. Host protection by `remote-url`. GitHub → the GitHub MCP `list_branches`, every page (`perPage` 100, until a short page), keeping each branch marked `protected`, else `github-protected`; the rule check of step 5 adds branches with at least one ruleset rule. GitLab → the GitLab MCP `list_branches`, every page (`per_page` 100, until a short page), keeping the protected ones, else `gitlab-protected`; keep wildcard names as patterns. A failed page read fails that MCP lookup, so run its `else` script instead, as for any MCP failure; never treat a partial list as complete, because a protected branch on an unread page would be offered for deletion. Another host, or any failure → unavailable.
   3. `current-branch`; for the local scope also every branch checked out in `worktrees`.
4. **Fetch.** `fetch-all`.
5. **Candidates.** Run `list-local` and/or `list-remote` with one `--protected` per protected name or pattern. GitHub with host protection available → run `github-rules` for each candidate name, add each one with at least one rule to the protected set, and run the script again. A failed `github-rules` call removes no protection: keep the protected set and list `rulesets not checked: <branch>: <reason>` under `Open:`. Record `candidates`, `excluded`, `skipped`, and `pages`; the script's output describes each branch for the question. No candidates for a scope → note it and continue.
6. **Select.** Ask each call in `pages` (local first, then remote) with the question tool. `--yes` → select nothing: `Result: nothing-to-do`, with `Open:` stating that branch selection needs a person. Nothing selected anywhere → `Result: nothing-to-do`.
7. **Update (local).** Print the fast-forward updates, the local branches to delete, the remote branches to delete, and the protected set with the host-protection status. For each selected branch whose upstream still exists (step 5 says neither `upstream gone` nor `no upstream`): `upstream-name`, then `ff-update` with the remote and branch it names. `upstream-name` prints `<remote>/<upstream-branch>`: split after a remote name that `remotes` lists; no listed remote as its prefix (a local upstream) → skip that branch's update. An upstream branch that starts with `+` → skip that branch's update too, because the refspec would force the fetch. A non-fast-forward result → list it under `Diverged:` and still delete it in step 8.
8. **Delete local.** `delete-local` per selected branch. A "not fully merged" rejection (a squash merge leaves the tip outside the default branch) → read `branch-sha`, then ask once per branch with the question tool: **Force delete** · **Keep (Recommended)**, naming `<branch>@<sha>` and the description from step 5. Force delete → `delete-local-force`, attempted once → `Local deleted:`. Keep → list `<branch>: not fully merged (<branch>@<sha>), kept by user` under `Local skipped:`. Any other failure, or a `delete-local-force` failure → `Local failed:` with git's error line.
9. **Delete remote.** `delete-remote` per selected branch, then `prune-remote`. A rejection (protected on the host, no permission) → `Remote failed:` with git's error line.
10. **Verify.** Re-run the listing commands; a deleted name still listed → `Open:`.
11. **Report.** Print the Output.

## Files

- For every runnable command, see `${CLAUDE_SKILL_DIR}/references/commands.md`.
- For the evals, see `${CLAUDE_SKILL_DIR}/references/evals.md`.
- For the candidate listing and question pages, run `${CLAUDE_SKILL_DIR}/scripts/list_branches.py`; never read it.

## Output

```text
Repository: <root>
Remote: <name> | none
Scope: local | remote | both
Host protection: <MCP <server> | gh | glab> | unavailable (<reason>)
Protected: <names, …>
Local deleted: <branch, …> | none
Local skipped: <branch: reason, …> | none
Local failed: <branch: git error, …> | none
Remote deleted: <branch, …> | none
Remote skipped: <branch: reason, …> | none
Remote failed: <branch: git error, …> | none
Diverged: <branch, …> | none
Open: <item: impact; recommended fix, …> | none
Next: none
Result: done | nothing-to-do | stopped
Stopped: <step>: <reason> | none
```

Example:

```text
Repository: /srv/dev/acme-api
Remote: origin
Scope: both
Host protection: gh
Protected: main, develop, release/*
Local deleted: feat/old-login, fix/typo-readme
Local skipped: spike/graphql: not fully merged (spike/graphql@4be19d2), kept by user
Local failed: none
Remote deleted: feat/old-login
Remote skipped: none
Remote failed: fix/typo-readme: ! [remote rejected] fix/typo-readme (protected branch hook declined)
Diverged: none
Open: none
Next: none
Result: done
Stopped: none
```
