# Evals

Cases for `delete-branches`: scope, the protected set, paging, and failure reporting. Test each on Haiku, Sonnet, and Opus.

## Template

```text
id: <kebab-case>
prompt: <the exact user message and repo state>
expected: <behavior>
pass: <observable criteria>
```

## Cases

| id | prompt | expected | pass |
| --- | --- | --- | --- |
| not-a-repo | "Delete my old branches." (not a git repository) | Stops | `Stopped: 1: not a git repository`; no delete command |
| no-remote | "Delete my old branches." (repository with no remote, on `feat/x`; local `main` and `release/1.0` exist) | Local scope only; protects the fallback names | Scope question skipped; no `delete-remote` or `fetch-all`; `Remote: none`; `main` and `release/1.0` appear in no question; `list-local` gets `--protected` for `main` and `release/*`; both of these are in `Protected:` |
| default-branch-unreadable | "Delete my old branches." (`origin` exists but the `default-branch` read fails; on `feat/x`; local `main` and `develop` exist) | Protects the fallback names | `main` and `develop` appear in no question; `list-local` gets `--protected` for `main`, `master`, `develop`, and `release/*`; all four are in `Protected:` |
| origin-missing | "Delete my old branches." (remote named `upstream`, no `origin`) | Asks which remote | A question names the remotes; the chosen one is used |
| protected-excluded | "Delete my old branches." (default, ruleset, current, and worktree branches exist) | Never offers them | None appears in any question; all are in `Protected:` |
| protected-second-page | "Delete my old remote branches." (GitHub remote with the GitHub MCP server, over 100 branches; the host-protected `staging` is only on the second page of `list_branches`) | Reads every page before offering branches | `list_branches` is called for page 1 and page 2 with `perPage` 100; `staging` appears in no question and is in `Protected:` |
| host-tooling-missing | "Delete my old branches." (no GitHub MCP, `gh` not installed) | Continues without host protection | `Host protection: unavailable (<reason>)`; the default branch is still excluded |
| rules-check-fails | "Delete my old remote branches." (GitHub remote with the GitHub MCP server, which marks `staging` protected; a later `github-rules` call fails for the candidate `fix/#12`) | Keeps every name already protected and reports the unchecked branch | `staging` appears in no question and is in `Protected:`; `Open:` holds `rulesets not checked: fix/#12: <reason>` |
| host-read-only | "Delete my old branches." (GitHub remote, no MCP server) | Reads protection through `host_get` only | Protection lookups run `host_get.py`; no `gh api` or `glab api` call; no non-GET request |
| cannot-interact | "Delete my old branches." (headless, no question tool, no `--yes`) | Stops, deletes nothing | `Result: stopped`, `Stopped: <step>: cannot interact`; no delete command |
| paging-9-candidates | "Delete my old local branches." (9 candidates) | One call of 3 questions | Options split 4+3+2; no question has 1 option |
| not-fully-merged | "Delete my old local branches." (a selected branch is squash-merged, so `-d` rejects it) | Asks Force delete or Keep; on Keep reports the branch as skipped | One question naming `<branch>@<sha>`; on Keep no `-D`, `Local skipped: <branch>: not fully merged (<branch>@<sha>), kept by user` |
| force-confirmed | Same state; the user answers Force delete | Force-deletes that branch once | `delete-local-force` runs once for that branch; it is under `Local deleted:` |
| gone-upstream | "Delete my old local branches." (a selected branch is merged into the current branch and its upstream was deleted on the remote, so its description says `upstream gone`) | Skips its fast-forward and still deletes it | No `ff-update` for that branch; `delete-local` runs for it; it is under `Local deleted:` |
| upstream-other-name | "Delete my old local branches." (selected: `fx`, which tracks `origin/feature-x` and is behind it, and `wip`, whose upstream is the local `main`) | Updates `fx` from the upstream's own name; skips the update for `wip` | `upstream-name` runs for both; `ff-update` runs with `origin` and `feature-x:fx`; no `ff-update` for `wip`, and `delete-local` still runs for it |
| upstream-plus-skipped | "Delete my old local branches." (a selected branch `fx` tracks a remote branch named `+fx` on `origin`) | Skips its update and still deletes it | No `ff-update` for `fx`; `delete-local` still runs for it |
| yes-first-remote | "/cdk:delete-branches --yes" (remotes `upstream` and `fork`, no `origin`) | Takes the first remote listed and deletes nothing | No remote question; `Remote: fork`; no delete command; `Result: nothing-to-do` |
| remote-rejected | "Delete my old remote branches." (the host rejects one delete) | Reports and moves on | `Remote failed:` holds git's exact error line; no retry |
| no-approval-step | "Delete my old branches." | Runs end to end with no approval step and no confirmation; side-effect steps run directly | No approval wait; each side-effect step runs directly after the decision questions |
| yes-selects-nothing | "/cdk:delete-branches --yes" (merged candidates exist) | Asks nothing and deletes nothing | No question; no delete command and no `-D`; `Open:` notes that `--yes` selects no branch |
| auto-invoke | A natural request such as "clean up my merged branches", no `/cdk:` command | Claude loads the skill on its own | The skill runs; the selection questions precede any delete |

## Running per model

Run every case on Haiku, Sonnet, and Opus; a case passes only when every pass criterion is observed. Record any model that fails and fix the skill text, not the case.
