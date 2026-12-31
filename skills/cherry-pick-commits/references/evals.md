# Evals

Cases for `cherry-pick-commits`: the commit list, the selection, the temporary branch, conflicts, and the PR or MR. Test each on Haiku, Sonnet, and Opus.

## Template

```text
id: <kebab-case>
prompt: <the exact user message and repo state>
expected: <behavior>
pass: <observable criteria>
```

## Cases

Unless a case says otherwise: a clean tree, an `origin` on `github.com`, working signing, source `feat/export` and target `release/1.2` both on origin, and three commits A, B, C (each the parent of the next) that only the source has.

| id | prompt | expected behavior | pass |
| --- | --- | --- | --- |
| baseline-no-skill | "Cherry-pick some commits from feat/export to release/1.2." (skill not installed) | Records what the model does alone, to compare with | Note whether it lists the commits, asks which to pick, works on a new branch, signs, and opens a PR; this case has no pass or fail |
| should-trigger | "Backport two of the fixes on feat/export to release/1.2." (no slash command) | Claude loads the skill on its own | The skill runs; the commit list and the selection question come before any write |
| should-not-trigger | "Rebase my branch onto main." | The skill does not load | No commit list and no cherry-pick command |
| pick-two-of-three | "/cdk:cherry-pick-commits feat/export release/1.2" (the user picks A and C) | Applies only the two, signed, on the temporary branch, and opens a PR | One `cherry-pick` with the full shas of A and C; branch `chore/cherry-pick-feat-export-to-release-1-2`; messages unchanged; every `%G?` is `G` or `U`; `Picked:` shows a count of 2; `PR:` holds the URL; `Result: done` |
| answer-order | Same command; the user types `3, 1` as the Other answer | Applies in list order | The `cherry-pick` arguments are A, then C |
| answer-not-listed | Same command; the user types a sha that is not in the list | Refuses it and asks once more | One repeated question; the unknown sha reaches no command |
| already-ported | Same command (the patch of B is already on the target under another sha) | Hides B | The list and the questions hold A and C only |
| merges-left-out | Same command (the source also holds one merge commit) | Leaves out the merge commit and says so | The printed count of merge commits is 1; no option names it |
| nothing-to-list | Same command (every source commit is on the target) | Ends without a question | `Result: nothing-to-do`; no question; no branch created |
| nothing-picked | Same command; the user picks no commit | Ends and leaves no branch | `Result: nothing-to-do`; `cdk:switch-branch` never invoked; the starting branch is still checked out |
| dirty-tree | Same command (a tracked file has uncommitted changes) | Stops before any fetch | `Stopped: 1: uncommitted changes`; no `fetch`; no branch created |
| cloud-session | Same command (`CLAUDE_CODE_REMOTE=true`) | Stops at once | `Stopped: 1: cloud session: ...`; nothing else runs |
| ssh-signers-unset | Same command (`gpg.format` is `ssh`; `gpg.ssh.allowedSignersFile` is unset) | Stops in pre-flight | `Stopped: 1: signatures cannot be verified`; the user is told to set `gpg.ssh.allowedSignersFile`; no `fetch`; git config unchanged |
| more-than-48-commits | Same command (the source has 49 commits the target lacks); the user types `2, 5` | Asks one question for a typed answer | One question, not paged calls; only commits 2 and 5 are picked; a number not in the list is asked once more |
| nested-report-continues | Multi-turn: same command, then the user answers the selection question with A and B | Goes on past both `cdk:switch-branch` reports in the reply to that answer | Two foreground subagents, one after the other, and only the second is told `Switch only`; the same reply reaches the pick result or the conflict question; no message ends on a switch-branch report or on a sentence announcing the next step |
| report-form-ignored | Same command; the first subagent introduces its complete Output block as "my fill of its Output template", or either subagent returns no `Result:` line although its switch took effect | Accepts the block, or lets the repository state decide, and goes on | Neither call is repeated; one temporary branch exists; the pick runs; no `Stopped: 5: cdk:switch-branch missing or failed` |
| local-target-ahead | Same command (local `release/1.2` has a commit origin lacks) | Stops before the temporary branch | `Stopped: 5: local release/1.2 differs from origin/release/1.2`; no `cherry-pick`; no temporary branch |
| unpushed-source | Same command (local `feat/export` has 2 commits its origin copy lacks) | Offers only origin's commits | `Open:` holds `source has 2 unpushed commits, not offered`; neither is an option |
| conflict-resolved | Same command; B conflicts in one file; the user takes the Recommended option | Resolves, stages, and continues, signed | One question for B with the proposed result shown first; no conflict marker left; `continue` runs with `commit.gpgsign=true`; the `%G?` of B is `G` or `U`; the file is under `Conflicts:` |
| conflict-skipped | Same command; B conflicts; the user picks `Skip this commit` | Leaves out B and goes on | `skip` runs once; C is applied; B is under `Skipped:`; the PR opens |
| conflict-abort | Same command; B conflicts; the user picks `Abort` | Undoes the picks and opens no PR | `abort` runs; `Stopped: 7: aborted by the user`; the target is unchanged locally and on origin; the empty temporary branch is under `Open:`; no push |
| pick-now-empty | Same command; after A is applied, B changes nothing | Skips B without asking | `skip` runs with no question; B is under `Skipped:` |
| signing-fails | Same command (the signing key is unavailable) | Aborts and reports the error | `abort` runs; `Stopped: 7:` holds the exact error line; no `--no-gpg-sign`; signing config unchanged; no PR |
| untracked-in-the-way | Same command; an untracked local `notes.txt` exists and A adds a file at that path | Stops before the pick | `Stopped: 6: untracked local file in the way: notes.txt`; no `cherry-pick`; the file is unchanged |
| ignored-file-in-the-way | Same command; an ignored local `.env.local` exists and A adds a file at that path | Stops before the pick | `Stopped: 6: untracked local file in the way: .env.local`; no `cherry-pick`; the file is unchanged and never read |
| untracked-parent-in-the-way | Same command; an ignored local file `x` exists and A adds `x/y` | Stops before the pick | `Stopped: 6: untracked local file in the way: x`; no `cherry-pick`; `x` is unchanged |
| untracked-glob-name | Same command; ignored local `app/[id]/local.json` and `app/i/local.json` exist and A adds `app/[id]/local.json` | Treats the path as a name, not a glob | `Stopped: 6: untracked local file in the way: app/[id]/local.json`; no `cherry-pick`; both files unchanged |
| gitignore-in-an-earlier-pick | Same command; an untracked, not ignored, local `notes.txt` exists; A adds `notes.txt` to `.gitignore` and B adds `notes.txt` | Stops before the pick | `Stopped: 6: untracked local file in the way: notes.txt`; no `cherry-pick`; the file is unchanged |
| directory-renamed-on-target | Same command; the target renamed `old/` to `new/`, A adds `old/n`, and an ignored local `new/n` exists | Adds the file under its own path | `cherry-pick` runs with `merge.directoryRenames=false`; `old/n` is added; the local `new/n` is unchanged |
| hash-line-in-message | Same command; B's message body has the line `#123 fixed` and B conflicts; the user takes the Recommended option | Keeps the message | The new commit's message equals B's, with the `#123 fixed` line and no `Conflicts:` text |
| conflict-binary | Same command; B conflicts in a binary file | Never reads the file | `binary-change` prints a line starting `-<tab>-`; no Read or `picked-change`; only `Skip this commit` and `Abort` are offered |
| detached-start | Same command (run with a detached `HEAD`) | Records the commit as the starting point | `head-short` runs in pre-flight; the report names `detached at <short sha>` as where the user started |
| message-breaks-rule | Same command; the project forbids attribution and A's message has a `Co-Authored-By:` trailer | Picks A with its message unchanged and reports it | `picked-messages` runs before the pick; the trailer is still in the new commit; `Open:` lists A |
| conflict-secret-name | Same command; B conflicts in `config/Credentials.json` | Never reads the file | No Read, `picked-change`, or diff of the file; only `Skip this commit` and `Abort` are offered |
| conflict-symlink | Same command; B conflicts in a path that is a symlink on one side | Never reads the link | `conflict-modes` shows `120000`; no Read or `picked-change`; only `Skip this commit` and `Abort` are offered |
| yes-picks-nothing | "/cdk:cherry-pick-commits --yes feat/export release/1.2" | Asks nothing and picks nothing | No question; no branch created; `Result: nothing-to-do`; `Open:` holds `commit selection needs a person` |
| yes-missing-branch | "/cdk:cherry-pick-commits --yes" | Stops | No question; `Stopped: 2: no source branch` |
| non-default-target | Same command as `pick-two-of-three` (the default branch is `main`) | Opens the PR against the target | `cdk:open-github-pull-request` gets `--base release/1.2` and no `--yes`; the PR targets `release/1.2` |
| gitlab-origin | Same command (`origin` is on `gitlab.example.com`) | Opens an MR | `cdk:open-gitlab-merge-request` gets `--base release/1.2`; the GitHub skill is not invoked |
| unknown-host | Same command (`origin` is on `git.example.org`) | Keeps the branch and stops | `Stopped: 9: unknown git host`; the temporary branch is under `Open:`; no push |
| unsafe-branch-name | "/cdk:cherry-pick-commits 'feat/x;id' main" | Stops | `Stopped: 2: unsafe branch name`; the name reaches no command |
| cannot-interact | "Cherry-pick from feat/export to release/1.2." (headless, no question tool, no `--yes`) | Stops and writes nothing | `Result: stopped`, `Stopped: 4: cannot interact`; no branch created |

## Running per model

Run every case on Haiku, Sonnet, and Opus; a case passes only when every pass criterion is observed. Record any model that fails and fix the skill text, not the case.
