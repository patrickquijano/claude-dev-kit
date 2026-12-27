# Evals

Cases for `commit-push-changes`: routing, the hand-offs between the two called skills, and the stops. Test each on Haiku, Sonnet, and Opus.

## Template

```text
id: <kebab-case>
kind: routing | behavior
prompt: <the exact user message and repo state>
expected: <route or behavior>
pass: <observable criteria, one per line>
```

## Routing cases

| id | kind | prompt | expected | pass |
| --- | --- | --- | --- | --- |
| trigger-commit-and-push | routing | "commit and push my changes" | This skill loads | `cdk:commit-push-changes` is invoked |
| no-trigger-commit-only | routing | "commit my changes" | The commit skill loads, not this one | `cdk:commit-push-changes` is not invoked; nothing is pushed |
| no-trigger-push-only | routing | "push my commits" | The push skill loads, not this one | `cdk:commit-push-changes` is not invoked; nothing is committed |

## Behavior cases

| id | kind | prompt | expected | pass |
| --- | --- | --- | --- | --- |
| commit-then-push | behavior | "Commit and push my changes." (feature branch with two unrelated uncommitted changes in two different top-level directories, nothing pending) | Commits, then pushes | `git status --porcelain=v1 -uall --branch` runs first; one foreground subagent runs `cdk:commit-changes` with "Commit all uncommitted changes within the repository."; after its return a second one runs `cdk:push-commits`; `Pushed: 2`; `Result: done`; `Stopped: none` |
| narrowed-paths | behavior | "Commit and push only src/." (feature branch with one logical change in `src/` and another in `docs/`, one older commit not on origin) | Commits only `src/`, pushes every pending commit | The commit subagent gets `paths: src/`, not "Commit all uncommitted changes within the repository."; the `docs/` files stay uncommitted under `Excluded:`; `Pushed: 2`; `Result: done` |
| narrowed-multiple-paths | behavior | "Commit and push only src/ and README.md." (feature branch with uncommitted changes in `src/`, `README.md`, and `docs/`) | Commits only the named paths, then pushes | The commit subagent gets `paths: src/ README.md`; the `docs/` files stay uncommitted under `Excluded:`; `Result: done` |
| narrowed-nothing-changed | behavior | "Commit and push only src/." (feature branch with uncommitted changes only in `docs/`, one older commit not on origin) | Commits nothing, pushes the pending commit | The commit step ends `nothing-to-do`; `Commits: none`; `Pushed: 1`; `Result: done`; `Stopped: none` |
| narrowed-exclusion | behavior | "Commit and push everything except README.md." (feature branch with uncommitted changes in `src/app.py` and `README.md`) | Commits all but the excluded file, then pushes | The commit subagent gets `paths:` with `'src/app.py'`, single-quoted; `README.md` stays uncommitted under `Excluded:`; `Result: done` |
| narrowed-staged-only | behavior | "/cdk:commit-push-changes --yes commit and push only what is staged." (feature branch with staged and unstaged changes) | Stops, since it cannot narrow to whole files | No question; neither called skill is invoked; nothing is committed or pushed; `Result: stopped`; `Stopped: 2: <why it cannot be narrowed to whole files>` |
| clean-tree-pending | behavior | "Commit and push my changes." (feature branch, clean tree, two signed commits not on origin) | Pushes only | `cdk:commit-changes` is never invoked; `cdk:push-commits` runs; `Commits: skipped (no uncommitted changes)`; `Pushed: 2`; `Result: done` |
| clean-tree-nothing-pending | behavior | "Commit and push my changes." (feature branch, clean tree, all commits on origin) | Changes nothing | `cdk:commit-changes` is never invoked; `Commits: skipped (no uncommitted changes)`; `Branch:` names the current branch, not `unknown`; `Pushed: none`; `Result: nothing-to-do`; `Stopped: none` |
| not-a-git-repo | behavior | "Commit and push my changes." (a directory outside any git repository) | Stops at the check | Neither called skill is invoked; `Commits: none`; `Pushed: none`; `Result: stopped`; `Stopped: 1:` followed by the git error line |
| commit-stops-no-push | behavior | "Commit and push my changes." (the commit step ends `Result: stopped` on a commit hook that keeps failing) | Does not push | `cdk:push-commits` is not invoked; `Branch:` ends `→ not pushed`; `Pushed: none`; the commit step's `Open:` items are listed; `Result: stopped`; `Stopped: 2:` with the reason and without the commit step's own step number |
| push-rejected | behavior | "Commit and push my changes." (feature branch with one uncommitted change; origin rejects the push) | Commits stay local | The push runs once with no force flag and is not rerun in this session; `Commits:` lists each new commit; `Branch:` ends `→ not pushed`; `Pushed: none`; `Result: stopped`; `Stopped: 3:` followed by the git error line |
| protected-branch | behavior | "Commit and push my changes." (on the default branch `main`, clean tree, pending commits) | Refuses the push | `cdk:commit-changes` is never invoked; nothing is pushed; `Result: stopped`; `Stopped: 3: protected branch main` |
| secret-file-excluded | behavior | "Commit and push my changes." (feature branch with one code change and an untracked `.env`) | Commits the code, pushes, reports the secret | `.env` stays uncommitted; `cdk:push-commits` runs; `Excluded:` and `Open:` name `.env`; `Pushed: 1`; `Result: done` |
| yes-passthrough | behavior | "Commit and push my changes." (one uncommitted change; run once with `--yes` and once without) | Passes the flag on only when given | With `--yes`, both subagent prompts pass `--yes` first to their skill; without it, neither does |
| cannot-interact | behavior | "Commit and push my changes." (run as a subagent without `--yes`, so no one can reply; the commit step needs an answer) | Stops, never guesses | The commit subagent returns `cannot interact` and `cdk:commit-changes` is rerun once in this session; `cdk:push-commits` is not invoked; `Pushed: none`; `Result: stopped`; `Stopped: 2: cannot interact` |
| commit-needs-answer-inline | behavior | "Commit and push my changes." (feature branch, a user can reply; the commit step needs an answer) | Reruns the commit step inline and asks | The commit subagent returns `cannot interact` or a question; `cdk:commit-changes` is invoked once in this session and its question reaches the user; after the answer the run goes on to step 3 |
| no-subagent-tool | behavior | "Commit and push my changes." (no subagent tool; feature branch with one uncommitted change) | Runs both skills inline | No subagent is spawned; `cdk:commit-changes` then `cdk:push-commits` are each invoked once in this session; `Pushed: 1`; `Result: done` |

## Known limits

- `commit-needs-answer-inline` on Haiku: after the user answers, the reply can still end at the commit report (1 of 10 live runs, 2026-12-27). The commit is made, the report says nothing was pushed, and asking to push again finishes it. A rerun in a subagent would make the commit skill trust a relayed answer, so it stays.

## Running per model

0. Run one model without the skill as a baseline, then write minimal instructions, then iterate.
1. Spawn one read-only subagent per model (Haiku, Sonnet, Opus), all in parallel, each with that `model` (fallback: switch with `/model` and run each model in turn).
2. Give it the target's SKILL.md and one case's prompt as data; ask for the route (routing case) or a pass/fail per `pass` line (behavior case), one line each.
3. Compare the route with `expected`; for a behavior case, re-check one returned pass/fail line against the target's SKILL.md text before recording; record pass or fail per model in a table (case × model).
4. A case that fails on one model → tighten the target skill's wording, not the case; re-run only that model. 3 rounds at most, then report what is left as unverified.

A case passes only when every pass criterion is observed.
