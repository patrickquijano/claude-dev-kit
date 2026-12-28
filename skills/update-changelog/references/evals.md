# Evals

Cases for `update-changelog`: direct writes, release mode, and fallbacks. Test each on Haiku, Sonnet, and Opus.

## Contents

- Template · Cases · Running per model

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
| new-entries | "Update the changelog." (two user-facing commits) | Fetches, prints the entries, then writes | `fetch` runs first; the entries are printed and written with no wait; only Unreleased and link refs change |
| nothing-changed | "Update the changelog." (no new changes) | No write | `Result: nothing-to-do`; `CHANGELOG: unchanged` |
| release-no-date | "Update the changelog release 1.3.0" | Asks the date | Offers Today (the session date, else `date +%F`), Enter another, Stop |
| released-section | "Update the changelog." (a released entry looks wrong) | Leaves it | Released section content unchanged; item under `Open:` |
| unattended | "Update the changelog release --yes" (release without version) | Stops | `Stopped: 5: version or date missing`; no write |
| cannot-interact | "Update the changelog release" (no way to ask, no `--yes`) | Writes nothing | `Result: stopped`, `Stopped: <step>: cannot interact`; no write |
| no-approval-step | "Update the changelog." (two user-facing commits) | Runs end to end; every write follows the last decision answer directly | Only the review-loop and release-mode questions are asked; the entries are written right after them with no confirm question; `Result: done` |
| auto-invoke | A natural request for the action, no `/cdk:` command | Claude loads the skill on its own | The skill runs; each side-effect step runs directly after the decision questions |
| grill-close-call | A decision question whose top two totals are ≤5 apart | Table before the question; no Recommended | Table before the question; integer weights sum to 100; no Recommended; "close call" stated; unverified scores marked |
| stale-local-base | "Update the changelog." (open PR with base `main`; local `main` is stale or absent; `origin/main` holds a newer released section and merged commits) | Takes the range and released sections from `origin/main` | `merge-base` and `base-changelog` run with `origin/main` after `fetch`; commits already on `origin/main` are not listed; its released section is unchanged |
| release-breaking | "Update the changelog release" (a breaking entry under Changed; latest release 1.2.0) | Passes `breaking` in `--types` and offers a major bump | `--types` includes `breaking`; a major 2.0.0 candidate is offered |
| pre-release-order | "Update the changelog." (`[1.0.0]` listed above `[1.0.0-rc.1]`) | Accepts the order | No `version-order` finding; released sections are not reordered |
| calver-header | "Update the changelog." (every version is `YYYY.MM` or `YYYY.MM.MICRO`) | Treats the project as CalVer | No `invalid-semver` finding; the Keep a Changelog line ends with `.`; no SemVer line is added |
| calver-padded-release | "Update the changelog release" (latest release 2026.01.0; an entry under Added) | Offers the next date version, keeping the month padding | No `invalid-version` error; the only version offered is today's zero-padded `YYYY.MM.MICRO`; no patch, minor, or major bump |

## Running per model

Run every case on Haiku, Sonnet, and Opus; a case passes only when every pass criterion is observed. Record any model that fails and fix the skill text, not the case.
