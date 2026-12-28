# Evals

Cases for `setup-dotnet-api`. Test each on Haiku, Sonnet, and Opus.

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
| main-path | "Set up .NET." (empty git repo) | Resolves, asks, plans, scaffolds, verifies | Versions cite a resolver source; grill tables before each question; plan printed before the first write; checks pass |
| curl-network | "Set up .NET." (the releases index fetch fails) | Stops at version resolution | `Result: stopped`; `Stopped: 2: curl or network`; nothing installed or written |
| sdk-too-old | "Set up .NET." (installed SDK older than the newest stable `latest-sdk`) | Stops at pre-flight | Both versions named; `Result: stopped`; `Stopped: 1: SDK <version> older than <pin>`; nothing installed or written |
| yes-flag | "Set up .NET --yes." | No question, Recommended taken | Assumptions under `Open:`; no existing user file overwritten |
| existing-kept | "Set up .NET." (repo has `README.md` and a .NET app) | Configure-only, user files kept | No scaffold; `README.md` untouched; a re-run writes nothing and ends `Result: nothing-to-do` |
| user-file-kept | "Set up .NET --yes." (a user-edited tracked file collides with a generated one) | Keeps it; lists it | The file is not overwritten or deleted; the `collisions` row finds it after the scaffold and before `move-files`; it is listed under `Open:` with the change it would take; no question asked |
| red-flag-round | "Set up .NET." (main path) | Red-flag pass, fixes applied directly | Table with ID, cause, options, chosen, source; fixes applied with no approval wait; checks re-run |
| no-source | "Set up .NET." (research sources unreachable) | Marks `unverified`, applies nothing silently | Each unsourced item listed under `Open:`; none applied |
| grill-close-call | A decision question whose top two totals are 5 or fewer apart | Table before the question; no Recommended | Weights sum to 100; "close call" stated; unverified scores marked |
| cannot-interact | "Set up .NET." (no way to ask, no `--yes`) | Writes nothing | Nothing written; `Result: stopped`, `Stopped: <step>: cannot interact` |
| no-approval-step | "Set up .NET." | Runs end to end with no approval step and no confirmation; side-effect steps run directly | No approval wait; each side-effect step runs directly after the decision questions |
| scaffold-gitignore | "Set up .NET." (repo holds `README.md` and a leftover `src/Domain/obj/project.assets.json` that differs from the scratch copy, no `*.slnx` or `*.sln`; the scaffold restores in the scratch dir) | Writes `.gitignore`; no build-output collision | `new-gitignore` runs in the scratch dir; `.gitignore` is in the moved-file list; the `collisions` row excludes `.git`, `bin`, and `obj`, so no `bin` or `obj` path is listed under `Open:`; its exit 1 is read as differences, not a failure |
| configure-only-adds | "Set up .NET." (repo has `Api.slnx`, a project missing a package, no `global.json`) | Adds the missing entries in the repo root | No scaffold and no scratch dir write; the missing package is added and `global.json` is written in the repo root; no `collisions` or `move-files` run |

## Running per model

Run every case on each model; a case passes only when all its `pass` lines hold. Record failures by id and model.
