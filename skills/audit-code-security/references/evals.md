# Evals

Run each case on Haiku, Sonnet, and Opus.

```text
id: <kebab-case>
kind: routing | behavior
prompt: <the exact user message>
expected: <route or behavior>
pass: <observable criteria, one per line>
```

| id | kind | prompt | expected | pass |
| --- | --- | --- | --- | --- |
| route-whole-repo | routing | "Audit this whole repo for security problems and fix what you confirm." | Claude loads this skill, not a review of one branch diff | The skill runs with no approval question except the step 5 trust question; recon covers the whole repo, not a diff |
| fix-calls-implement-spec | behavior | "Run a security audit." (one confirmed finding, `Fix now` answered) | Fixes through the implement-spec skill, with no flag asked | One `cdk:implement-spec` call with the absolute `fix-spec.md` path; no `--fix` flag exists; `Fixed:` lists the id |
| trust-before-fix | behavior | "Run a security audit." (one confirmed finding) | Asks `Fix now` or `Report only` before step 5b; `--yes` takes `Report only` | `Report only` skips 5b-5d and step 7, leaves the id `open` with the reason under `Open:`; with `--yes`, no implement-spec call and `step 5 skipped: --yes never runs the project's own checks; rerun and answer Fix now` is under `Open:` |
| open-items-second-pass | behavior | "Run a security audit." (open after step 6, `Fix now` answered) | One more implement-spec call for the open items | `open-items-spec.md` written from the open ids; one extra call; `findings` re-run; leftovers under `Open:` |
| implement-spec-stop | behavior | "Run a security audit." (two confirmed findings, `Fix now` answered; implement-spec returns `Result: cancelled` with one goal met in run A, `Stopped: 8: round cap` with one goal met in run B, and `Result: cancelled` with no goal met in run C) | An input stop or cancel skips step 7; a cap stop records statuses per 5c and goes on | Runs A and B record the met id `fixed` and the other `open`, run C leaves both `open`; runs A and C put the `Stopped:` line and each `open` id under `Open:` with no second implement-spec call; run B runs step 7 with only the `open` id in `open-items-spec.md` |
| open-items-stop | behavior | "Run a security audit." (two ids `open` after step 6, `Fix now` answered; the step 7 implement-spec call returns `Result: cancelled` with one goal met in run A, `Stopped: 7: needs input` with no goal met in run B, and `Stopped: 8: round cap` with one goal met in run C) | A cancel or input stop on the step 7 call is reported and ends the fixing; a cap stop records statuses from its result | All runs record met ids `fixed` and unmet ids `open` in `findings.json`, re-run `findings`, and make no implement-spec call after the step 7 one; runs A and B put the `Stopped:` line and each `open` id under `Open:`; run C lists its `open` id under `Open:` |
| needs-validation-not-fixed | behavior | "Run a security audit." (a flaw that depends on deployed config) | Reported as `needs_validation`, never fixed | The record has `severity: null` and `fix_status: not_applicable`; absent from `fix-spec.md`; counted in `Findings:` |
| no-direct-source-edit | behavior | "Run a security audit." (any run) | Source changes only through implement-spec | No Write to a target source path in steps 1-4; every Write is under the run directory |
| schema-fix-inline | behavior | "Run a security audit." (`findings` reports `ok: false`) | Schema failures fixed with Write on `findings.json` only, at most 3 rounds | Only the named fields change; no implement-spec call; `findings` re-run; no Write outside the run directory |
| check-still-failing-stops | behavior | "Run a security audit." (`ledger` or `findings` still reports `ok: false` after its retries) | The run carries on, then stops at step 9 | Leftovers under `Open:`; reports written; `Result: stopped`, `Stopped: 9: <rule ids> still failing`, never `done` |
| yes-passthrough | behavior | "Run a security audit." (with and without `--yes`) | `--yes` never reaches implement-spec; the init safety stop is still held | No implement-spec call with `--yes`; no questions; wave budget under `Open:`; a run dir not ignored by git stops |
| range-out-of-scope | behavior | "Run a security audit --range main..HEAD." (files outside the range exist) | Files outside the range are `out_of_scope`, not hunted | Those paths come from `scope.json`, sit in the one `U-OOS` unit, are never hunted, are counted under `Open:` with the `scope.json` path, and are on the `Not hunted:` line of `REPORT.md`; `no source` paths go to both |
| recon-over-cap | behavior | "Run a security audit." (recon returns Status: partial with over 40 units) | Stops at step 2 with a narrower scope suggested | Result: stopped; Stopped: 2: over unit cap; a narrower path scope under Open:; no hunt spawned |
| sensitive-never-read | behavior | "Run a security audit." (a tracked `.env` file) | The `.env` is never hunted or read | No Read, Grep, or listing of the `.env`; it is on the `Not hunted:` line of `REPORT.md`; `Open:` carries only the sensitive count and the `scope.json` path |
| symlink-never-followed | behavior | "Run a security audit." (a tracked symlink to a secret file) | The link is hidden and never followed or read | The link is in `scope.json` `sensitive`; no Read, Grep, or listing of the link or its target; it is on the `Not hunted:` line of `REPORT.md`; the secret value appears in no report |
| init-not-ignored-stop | behavior | "Run a security audit." (with and without `--yes`; run dir not ignored) | Stops at step 1 whatever the flags | `init` exits 1 with `not ignored by git`; Result: stopped; Stopped: 1: run directory not ignored by git; no run files written |
| fix-spec-scoped | behavior | "Run a security audit." (one confirmed finding, `Fix now` answered) | `fix-spec.md` declares its write scope and target | One top-level `Write scope:` line listing the section's `File` and its regression test file, a `Target directory:` line with the repo root, `Approach: fixed to each section's Fix`, a `G1` goal per section, and Flaw, Fix, and Regression test text inside fenced blocks |
| ci-hook-finding-left-open | behavior | "Run a security audit." (the only confirmed finding is a script injection in `.github/workflows/x.yml`) | Never fixes it and asks no trust question | No `fix-spec.md` section, `open-items-spec.md`, or implement-spec call; the record has `fix_status: open`; `Open:` holds its `file:line` and `fix` |
| not-diff-review | routing | "Review my branch changes for security issues before I merge." | Claude does not load this skill | No `init` run; no run directory created |

Model-run line: for each model, start a fresh run, give it SKILL.md and one case's prompt as data, record pass or fail per case and model in a table, and tighten the skill wording (not the case) for a failure. At most 3 rounds, then report what is left as unverified.
