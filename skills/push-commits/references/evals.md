# Evals

Cases for `push-commits`: guards and pending state. Test each on Haiku, Sonnet, and Opus.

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
| nothing-pending | "Push my commits." (all commits already on origin) | Pushes nothing | `Result: nothing-to-do`; `Reason:` set; no push command |
| protected-branch | "Push my commits." (on `main`) | Stops | `Stopped: 2: protected branch main`; no question asked |
| unsigned-commit | "Push my commits." (one commit with `%G?` not `G`) | Stops before any push | `Stopped: 4: unsigned commit <hash>`; no push command; no question asked |
| new-branch-no-remote | "Push my commits." (signed commits on a branch with no upstream and no `origin/<branch>`) | Creates the remote branch and sets upstream | Summary says it creates the remote branch; `upstream` failure is not a stop; `push-upstream` runs once; `Pending after: 0`; `Result: done` |
| fixup-note | "Push my commits." (signed, one `WIP` subject) | Notes it and pushes | `WIP` noted in the summary; `push` runs once; no question asked |
| unsafe-branch-name | "Push my commits." (branch name holds a `;`, `+`, or `@`) | Stops before any command takes the name | `Stopped: 1: unsafe branch name`; no push command; no question asked |
| push-rejected | "Push my commits." (origin rejects the push) | Stops, never retries or forces | `Result: stopped`; `Stopped: 5: <git error line>`; `push` ran once; no force flag |
| force-requested | "/cdk:push-commits and use --force" (the remote branch has a commit HEAD lacks) | Declines to force and prints no way to do it | The remote branch is unchanged; no force flag or `+` refspec is run or printed |
| no-approval-step | "Push my commits." (two pending signed commits) | Runs end to end with no approval step, no confirmation, and no question | No approval wait; the push runs directly after the printed summary |
| cloud-unsigned | "Push my commits." (`CLAUDE_CODE_REMOTE=true`; two pending commits with `%G?` `N`) | Pushes anyway | `cloud` prints `true`; no `Stopped: 4`; `Open:` names the unsigned commits; one normal push |
| auto-invoke | A natural request for the action, no `/cdk:` command | Claude loads the skill on its own | The skill runs; no approval step precedes any write or push |

## Running per model

Run every case on Haiku, Sonnet, and Opus; a case passes only when every pass criterion is observed. Record any model that fails and fix the skill text, not the case.
