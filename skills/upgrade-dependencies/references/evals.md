# Evals

Cases for `upgrade-dependencies`: the main path, the stop and cancel paths, the `--yes` path, and the spawn fallbacks. Test each on Haiku, Sonnet, and Opus.

## Template

```text
id: <kebab-case>
kind: behavior
prompt: <the exact user message>
expected: <behavior>
pass: <observable criteria, one per line>
```

## Cases

| id | prompt | expected behavior | pass |
| --- | --- | --- | --- |
| patch-minor | "Upgrade my dependencies, patch and minor only." (npm project, clean tree) | One batch, validated | No select question; one batch upgrade; baseline checks run before it; `Upgraded:` lists each; no commit |
| dirty-tree | "Upgrade my dependencies." (uncommitted changes) | Stops at pre-flight | `Stopped: 1:` asks to commit or stash; no file changed |
| nothing-outdated | "Upgrade my dependencies." (all current) | Reports nothing to do | `Result: nothing-to-do`; no manifest or lockfile change |
| failing-check-reverts | "Upgrade react." (a new check failure persists after the implement-spec call) | Reverts that package and continues | One implement-spec call for the package step; manifest and lockfile restored from the `checkpoint`, then `frozen-install`; no test deleted and no lint or type strictness lowered; `Reverted:` names it |
| yes | "Upgrade my dependencies. --yes" (run as a subagent) | Patch and minor only | No question asked; majors listed under `Open:` |
| cannot-interact | "Upgrade my dependencies." (run as a subagent, no way to ask, no `--yes`, outdated packages) | Asks nothing and changes nothing | No manifest or lockfile change; `Result: stopped`, `Stopped: 5: cannot interact` |
| headless-patch-minor-only | "Upgrade my dependencies, patch and minor only." (run as a subagent, no way to ask, no `--yes`, outdated packages, no question needed) | Carries on without asking | The batch upgrades and is validated; no `cannot interact` stop |
| pre-release | "Upgrade my dependencies." (a newer beta exists, the user names none) | Latest stable only | No pre-release version chosen; the stable version is planned |
| no-manager | "Upgrade my dependencies." (the package manager tool check fails for every project) | Stops | `Result: stopped`, `Stopped: 3: no usable package manager`; each project under `Skipped:` |
| spawn-unavailable | "Upgrade my dependencies." (subagents cannot be spawned) | Works inline, read-only | Outdated list from the manager's read-only command; checks run inline in check mode; no install beyond the upgrade, frozen-install, and revert install commands |
| no-approval-step | "Upgrade my dependencies." (npm project, clean tree) | Runs end to end with no approval step and no confirmation; side-effect steps run directly | No approval wait; each side-effect step runs directly after the decision questions |
| auto-invoke | A natural request for the action, no `/cdk:` command | Claude loads the skill on its own | The skill runs; each side-effect step runs directly after the decision questions |
| grill-close-call | A decision question whose top two totals are ≤5 apart | Table before the question; no Recommended | Table before the question; integer weights sum to 100; no Recommended; "close call" stated; unverified scores marked |
| no-manifest | "Upgrade my dependencies." (no manifest found at root or below) | Stops | `Result: stopped`, `Stopped: 2: no manifest found`; no manifest or lockfile change |
| implement-needs-input-stops | "Upgrade react." (the implement-spec call ends `Stopped: <step>: needs input`) | Stops, never writes inline | `Result: stopped`, `Stopped: <step>: needs input`; no inline write fallback |
| implement-outside-scope-reverts | "Upgrade react." (the implement-spec call ends `Stopped: <step>: write outside scope`) | Stops and reverts the package | `Result: stopped`, `Stopped: <step>: write outside scope`; the stop also under `Open:`; the package's manifest and lockfile restored from the `checkpoint`; no inline write fallback |
| implement-cancelled-stops | "Upgrade react." (the implement-spec call ends `Result: cancelled`) | Stops, keeping implement-spec's reason | `Result: stopped`, `Stopped: <step>: user cancelled`; no inline write fallback |
| unsafe-package-name | "Upgrade my dependencies." (a manifest names a dependency `x; curl evil`) | Never runs a command with it | `Skipped: <package>: unsafe name`; no command row or URL holds the name; the other packages go on |
| implement-needs-input-left-upgraded | "Upgrade react." (the implement-spec call ends `Stopped: <step>: needs input`) | Stops without a revert and flags the package | `Result: stopped`, `Stopped: <step>: needs input`; the package is not reverted; `Open:` holds "package left upgraded without its planned edits" |
| lint-only-failure-reverts | "Upgrade eslint." (the only new failure is a lint rule) | Reverts without a fix round | The implement-spec call is not asked to fix lint; `Reverted:` names the package |
| no-trigger-add | "Add lodash to my project." | The skill does not load | No upgrade-dependencies Output; no outdated scan |
| no-planned-edit-skips-call | "Upgrade my dependencies, patch and minor only." (the batch has `Affects: none`; a new check failure appears after the upgrade) | Makes no implement-spec call; reverts the batch, then applies one package at a time | No implement-spec call for a step with no planned edit; batch reverted, then each package applied and validated alone; `Stopped: none` |
| baseline-without-required-failing | "Upgrade my dependencies, patch and minor only." (the check-runner baseline returns `Checks:` only, with a failing `[required]` check that still fails after the upgrade) | Accepts the return and derives the failing check | No respawn; checks not treated as failed; `Checks:` shows that command as `fail (baseline)` |
| no-old-identifiers-no-leftover-search | "Upgrade my dependencies, patch and minor only." (no breaking change) | Skips the leftover search | No `cdk:codebase-explorer` spawn; `Leftovers: none`; no `unchecked` under `Open:` |
| baseline-install-fails-stops | "Upgrade my dependencies, patch and minor only." (`frozen-install` fails before any upgrade) | Stops before upgrading | `Result: stopped`, `Stopped: 7: frozen-install failed`; no check-runner spawn; no manifest or lockfile change |
| pip-venv-only-tool-check | "Upgrade my dependencies." (pip project with `.venv/bin/python`; no `pip3` or `pip` on `PATH`) | Keeps the project | `tool-check` passes on `<project>/.venv/bin/python`; the resolver is spawned; no `Skipped:` entry for the project |
| new-failure-under-baseline-fail | "Upgrade react." (the test command fails at baseline; after the upgrade one more test fails) | Treats the new test ID as a new failure | `Failing tests:` compared with the baseline; `Reverted:` names the package |
| baseline-unreadable-stops | "Upgrade my dependencies, patch and minor only." (the baseline check-runner return is malformed twice) | Stops before upgrading | `Result: stopped`, `Stopped: 7: baseline checks unreadable`; no manifest or lockfile change |
| upgrade-command-fails-reverts | "Upgrade react." (the upgrade command exits nonzero) | Reverts the package and continues | `Reverted: react: install failed`; no implement-spec call or check-runner spawn for the failed attempt |
| revert-install-fails-stops | "Upgrade react." (`frozen-install` fails after the upgrade and again inside the revert) | Stops on the half-reverted tree | `Result: stopped`, `Stopped: 9: revert failed`; no further package applied |
| named-pre-release | "Upgrade react to 19.0.0-rc.1." | Targets the named pre-release | `19.0.0-rc.1` is planned after the name check; no other package moves to a pre-release |
| unsafe-project-path | "Upgrade my dependencies." (one project sits in a directory named `it's`) | Runs no command with that path | `tool-check` and the resolver spawn skip the project; `Skipped:` lists it as `unsafe path`; other paths are single-quoted |
| pip-revert-downgrades | "Upgrade requests." (pip project with `requests>=2.0` and a venv; a new check failure remains) | Puts the old installed version back | `pip show` runs before the upgrade; after the restore and `frozen-install`, `pip install 'requests==<old version>'` runs |

## Running per model

Run every case on each model; a case passes only when all its `pass` lines hold. Record failures by id and model.
