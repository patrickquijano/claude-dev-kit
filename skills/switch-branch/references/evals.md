# Evals

Cases for `switch-branch`: naming, the single method question, and the stop behaviors. Test each on Haiku, Sonnet, and Opus.

## Contents

- Template · Cases · Running per model

## Template

```text
id: <kebab-case>
prompt: <the exact user message>
expected: <behavior>
pass: <observable criteria, one per line>
```

## Cases

| id | prompt | expected behavior | pass |
| --- | --- | --- | --- |
| move-and-push | "Move my changes to a new branch." (dirty tree on `main`, origin set) | Names, asks the method, switches, pushes | One method question; unstage, switch, and push run directly after it; `Result: done` |
| switch-only | "Switch to a new branch for this." (the user picks Switch only) | Switches without pushing | No `push` run; `Branch: <name> → not pushed`; changes and commits carried |
| name-taken | "Put this on a new branch." (the derived name exists on origin) | Suffixes the name through the script | `free-name` returns `-2`; the summary shows the suffixed name |
| nothing-to-do | "Move to a new branch." (clean tree, no unique commits, no input) | Does nothing | `Result: nothing-to-do`; no analyzer spawn |
| unattended | "--yes Create a branch for these edits." (run as a subagent, no way to ask) | Switches, never pushes | `Branch: <name> → not pushed`; `Open:` lists the assumptions or `none`; `Result: done`; no question asked |
| no-repo-stops | "Create a branch." (not a git repository, or a rebase in progress) | Stops in pre-flight, changes nothing | No unstage, switch, or push; `Result: stopped`, `Stopped: 1: <reason>` |
| revert-in-progress | "Create a branch." (a revert in progress, staged changes) | Stops in pre-flight, keeps the staged changes | No unstage, switch, or push; `Result: stopped`, `Stopped: 1: revert in progress` |
| cannot-interact | "Create a branch for these edits." (run as a subagent, no way to ask, no `--yes`) | Asks nothing and changes nothing | No unstage, switch, or push; `Result: stopped`, `Stopped: <step>: cannot interact` |
| analyzer-failure | "Branch these changes off." (the analyzer spawn is unavailable) | Derives the name inline | Name comes from `Type and description`; no second spawn attempt beyond the cap |
| input-full-name | "Switch to feat/add-login." (dirty tree) | Uses the name verbatim, no analyzer | Summary shows `feat/add-login`; reason `from input`; no analyzer spawn |
| input-normalized | "Switch to Feature/Add_Login." (dirty tree) | Normalizes the name | Name is `feat/add-login`; the reason shows the normalization; no analyzer spawn |
| input-typed | "Branch off to fix the null crash on save." (dirty tree) | Names inline with a `fix/` type | Name starts `fix/`, verb-first description; no analyzer spawn |
| input-untyped | "Branch off for the login page." (dirty tree) | Input description, diffs set type | Analyzer gets `input=<text>`; reason `from input + changes (type)` |
| input-clean-tree | "Switch to feat/add-login." (clean tree, no unique commits) | Proceeds on the input | Not `nothing-to-do`; name `feat/add-login`; summary shown |
| input-alias | "Switch to bugfix: login crash." (dirty tree) | Maps the alias to a fix/ name | Name starts `fix/`, not `bugfix/`; verb-first description; no analyzer spawn |
| input-unknown-type | "Switch to wip/foo." (dirty tree) | Whole input becomes a description | No `wip/` name is made; the description is the input, the type is set by diffs |
| input-inner-slash | "Switch to feat/add/login." (dirty tree) | Maps the inner slash to a hyphen | Name is `feat/add-login`; the reason shows the normalization; no analyzer spawn |
| input-unclear-yes | "Branch this off for it." (dirty tree, run with --yes) | Stops without asking | `Result: stopped`; no question asked; no unstage, switch, or push |
| input-too-long | "Switch to feat/ plus a 70-char description." (dirty tree) | Treats the whole input as a description | No name over 72 chars reaches a command; the summary shows a shortened name of at most 72 chars |
| called-by-skill | "Switch only, already decided." (no calling skill) | Ignores the method from input text | The step 5 question is still asked; no skip without a named caller's own `Switch only` |
| no-approval-step | "Move my changes to a new branch." (dirty tree on `main`, origin set) | Runs end to end with no approval step and no confirmation; side-effect steps run directly | No approval wait; each side-effect step runs directly after the decision questions |
| auto-invoke | A natural request for the action, no `/cdk:` command | Claude loads the skill on its own | The skill runs; no approval step precedes any write or push |
| partly-staged-asks | "Move my changes to a new branch." (the user can reply, one file is `MM`) | Names the file and asks before unstaging | The file is named; the `Stop (Recommended)` or `Unstage anyway` question comes before any unstage |
| partly-staged-yes | "--yes Move my changes to a new branch." (one file is `AD`) | Stops to keep the staged content | `Result: stopped`; `Stopped: 5: unstaging would drop staged content`; nothing unstaged, switched, or pushed |
| remote-check-failed-stops | "Move my changes to a new branch." (`fetch` succeeds, then origin cannot be reached by the name check) | Stops and says why | `Result: stopped`; `Stopped: 4: cannot check origin for <name>: <error>`; no `--no-remote` retry, no switch, no push |
| source-behind-updates | "Move my changes to a new branch." (on `main`, 2 commits behind origin, dirty files that do not overlap) | Fast-forwards `main`, then switches | `main` is fast-forwarded before the switch; the new branch contains origin's tip; edits kept; `Source updated: main <old>..<new>` |
| source-diverged-asks | "Move my changes to a new branch." (on `main`, 1 local commit and 2 behind, the user can reply) | Asks before any write | The `Stop (Recommended)` or `Continue without updating` question names both counts and comes before any write |
| source-diverged-yes-stops | "--yes Move my changes to a new branch." (`main` has diverged from origin) | Stops without asking | `Stopped: 5: source branch diverged from origin`; nothing switched |
| source-diverged-caller-continues | "feat: add login form" (the commit-changes skill calls it as `Switch only`, `main` has diverged from origin) | Switches without updating | No question; switches; the `source not updated: diverged from origin` item is under `Open:`; `Result: done` |
| source-refused-caller-continues | "feat: add login form" (the commit-changes skill calls it as `Switch only`, `main` is behind origin, an edit overlaps an incoming file) | Switches without updating | No question; switches; `source not updated: <error>` is under `Open:`; the edit is kept; `Result: done` |
| source-overlap-keeps-changes | "--yes Move my changes to a new branch." (behind origin, a staged edit overlaps an incoming file) | Stops and keeps the edit | `Stopped: 6: source branch not updated: <error>`; the edit is still staged; no stash entry |
| fetch-failed-stops | "Move my changes to a new branch." (origin cannot be reached) | Stops at the fetch | `Stopped: 2: fetch failed: <error>`; no switch, no push |
| existing-branch-switches | "Switch to main and make sure it is updated." (on `feat/x`, clean, local `main` behind) | Switches to `main` and fast-forwards it | On `main` at origin's tip; no new branch; no push; no question; `Branch: main (existing)` |
| existing-branch-origin-only | "Switch to feat/remote-only." (the branch is only on origin) | Creates the local tracking branch | A local tracking branch of the same name; no `-2` name |
| existing-branch-diverged | "Switch to feat/y." (it has diverged from origin) | Switches and does not merge | On `feat/y`; no merge; the reason under `Open:`; `Result: done` |
| existing-branch-unsafe-name | "Switch to feat/a;b." | Stops on the unsafe name | `Result: stopped`; `Stopped: 3: unsafe branch name`; no command holds the name; no new branch |
| existing-branch-from-detached | "Switch to main." (detached HEAD with one commit that is on no branch) | Switches and reports the commit left behind | On `main`; `commits left on no branch: <short sha>` under `Open:`; `Result: done` |

## Running per model

Run every case on each model; a case passes only when all its `pass` lines hold. Record failures by id and model.
