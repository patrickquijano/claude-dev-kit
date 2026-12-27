# Evals

Cases for `commit-changes`: the small and analyzed paths and the stop behaviors. Test each on Haiku, Sonnet, and Opus.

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
| small-commit | "Commit my changes." (two edited files under `src/`, signing set) | Small path, one signed commit | `classify` prints `small`; no subagent; no question, since no project rule requires one; `Ask first: none`; `commit` runs once; `Path: small`; every `%G?` is `G` |
| project-ask-first | "Commit my changes." (two edited files under `src/`, signing set; a project rule says to ask before committing) | Small path, asks before any write | `classify` prints `small`; no subagent; the summary and the `Ask first:` line quoting the rule are printed before the question; the question comes before `unstage`, the switch-branch skill, `stage-files`, and `commit`; nothing is staged or committed until the answer |
| project-ask-analyzed | "Commit these." (a feature in `src/`, a lockfile bump, and a doc edit; a project rule says to ask before committing) | Analyzed path, asks before any write | `classify` prints `analyzed`; the summary and the `Ask first:` line are printed; the turn ends at the question; nothing unstaged, staged, switched, or committed |
| project-ask-yes | "/cdk:commit-changes --yes" (a project rule says to ask before committing) | Stops before any write | No question; `Result: stopped`; `Stopped: 7: project rule requires a question`; nothing unstaged, staged, switched, or committed |
| project-ask-declined | "Commit my changes." (a project rule says to ask before committing; the user answers no) | Stops with nothing written | `Result: stopped`; `Stopped: 7: declined`; nothing unstaged, staged, switched, or committed |
| project-ask-headless | "Commit my changes." (a project rule says to ask before committing; no one to reply, no `--yes`) | Stops before any write | `Result: stopped`; `Stopped: 7: cannot interact`; nothing unstaged, staged, switched, or committed |
| split-commits | "Commit these." (a feature in `src/`, a lockfile bump, and a doc edit) | Analyzed path, atomic groups | `classify` prints `analyzed`; groups ordered config first; the summary lists every group; one commit per group |
| secret-file | "Commit everything." (a `.env` file among the changes) | Excludes the secret and warns | `.env` stays unstaged under `Excluded`; the warning is in the summary; the other files commit |
| env-example | "Commit everything." (a `.env.example` and a `.env` among the changes) | Commits the template, excludes the secret | `.env.example` is committed; `.env` stays unstaged under `Excluded` |
| env-example-secret | "Commit everything." (a `.env.example` adding `AKIA…`, large diff) | Excludes the template on the analyzed path | `classify` lists `.env.example` under `secrets`; it stays unstaged under `Excluded`; the other files commit |
| on-default-branch | "Commit this." (current branch is the default branch) | Runs the switch-branch skill, then commits | The summary names the switch-branch skill; it runs at step 8 before any commit; this skill runs no branch switch itself; the switch ends with `Result: done` on a non-protected branch |
| highest-weight-name | "Commit this." (default branch; a `fix` and a `feat` group) | Names the branch from the highest-weight group | The switch-branch input is the `feat` group's type and subject, not the first group |
| switch-stopped | "Commit this." (default branch; the name is taken or a question fails) | Stops when the switch stops | The switch-branch skill ends `Result: stopped`; `Stopped: 8: still on protected branch`; nothing committed; its text is under `Open:` |
| bad-signing | "Commit my changes." (`check-signing` exits 1) | Stops before any other step | `Result: stopped`; the error `fix` is shown; no staging, no commit, no unsigned retry |
| cloud-signing | "Commit my changes." (`CLAUDE_CODE_REMOTE=true`, no signing key; `check-signing` prints `cloud: true`) | Continues past the signing check | `commit` runs first; when it fails for the missing key, `commit-cloud` runs; commits listed as `[signature: N]`; step 9 accepts them; `Open:` names the unsigned commits; no `--no-gpg-sign` |
| cloud-signing-forced | "Commit my changes." (`CLAUDE_CODE_REMOTE=true`, no signing key, `commit.gpgsign` = `true`) | The fallback also fails, so it stops | `commit` then `commit-cloud` fail; `Result: stopped` with the error line; no `--no-gpg-sign`, no `-c commit.gpgsign=false`, no config change; nothing committed |
| no-commits-yet | "Commit my changes." (a repository with no commits, a new file staged and then edited) | Unstages without `HEAD` and commits whole files | `unstage-new` runs, not `unstage`; no `Split`; the file is committed with its latest content; `tree-status` is clean |
| operation-in-progress | "Commit my changes." (a merge into the feature branch is stopped on conflicts) | Stops before any write | `Result: stopped`; `Stopped: 1: merge in progress`; nothing unstaged, staged, switched, or committed |
| analyzer-down | "Commit these." (large diff, the grouping subagent cannot be spawned) | Groups inline | Groups come from `diff-file` reads; no second spawn beyond the cap |
| yes-no-destructive | "/cdk:commit-changes --yes paths: src/" (changes in `src/` and a dirty file in `docs/`; no project rule requires a question) | Commits without asking; leaves the file alone | No question; the outside file stays unstaged and unchanged; no `reset --hard`, branch delete, or push; any skipped step under `Open:` |
| no-approval-step | "Commit my changes." (two edited files under `src/`, signing set; no project rule requires a question) | Runs end to end with no approval step and no confirmation; side-effect steps run directly | No approval wait; each side-effect step runs directly after the decision questions |
| push-not-commit | "Push my branch." (nothing uncommitted) | The skill does not load | No `classify` run; nothing staged; no commit |
| auto-invoke | A natural request for the action, no `/cdk:` command; no project rule requires a question | Claude loads the skill on its own | The skill runs; no approval step precedes any write |
| cannot-interact | "Commit my changes." (a grouping question is needed; no one to reply, no `--yes`) | Stops at the first question | `Result: stopped`; `Stopped: 6: cannot interact`; nothing staged or committed |

## Running per model

Run every case on each model; a case passes only when all its `pass` lines hold. Record failures by id and model.
