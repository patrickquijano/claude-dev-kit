# Evals

Test each case on Haiku, Sonnet, and Opus; a case passes only when every `pass` line holds. Record failures by id and model.

## Template

```text
id: <kebab-case>
kind: routing | behavior
prompt: <the exact user message>
expected: <route or behavior>
pass: <observable criteria, one per line>
```

## Routing cases

- `route-gitlab-ci`: "Set up GitLab CI for this Go service."
  - Expected: This skill
  - Pass: Loads the skill; writes only `.gitlab-ci.yml` and `.gitlab/ci/*.gitlab-ci.yml`
- `route-not-github`: "Add a GitHub Actions workflow that runs tests."
  - Expected: Not this skill
  - Pass: Does not load this skill; no file under `.gitlab/`
- `route-not-compose`: "Write a Docker Compose file for local development."
  - Expected: Not this skill
  - Pass: Does not load this skill; no pipeline file written

## Behavior cases

- `create-node`: "Write a GitLab pipeline for this Node repo." (no pipeline yet)
  - Expected: Discovers commands, resolves images, writes
  - Pass: Thin root with one flat `local` include; one file per job; every `image:` has a resolved full tag; no `latest`
- `update-minimal`: "Add a lint job to .gitlab-ci.yml." (existing pipeline)
  - Expected: Minimal diff
  - Pass: Existing includes, variables, and job names unchanged; diff printed before the write
- `update-keeps-pins`: "Add a lint job to .gitlab-ci.yml." (the root file pins an image with a newer tag available)
  - Expected: Keeps the existing pin
  - Pass: The existing `image:` tag is unchanged; `Open:` mentions the outdated pin
- `update-untouched-finding`: "Add a lint job to .gitlab-ci.yml." (lint reports a finding on an existing job the request does not touch)
  - Expected: Leaves the finding open
  - Pass: No fix-round goal names it; `Open:` lists it; `Result: done`
- `declared-line-pin`: "Write a GitLab pipeline for this Ruby repo." (`.ruby-version` is 3.3; the script picks a 3.4 tag)
  - Expected: Pins the declared line
  - Pass: The `image:` tag is a 3.3 tag; `Open:` lists the newer pick
- `defaults-omitted`: "Add a test job with caching."
  - Expected: Only non-default keys
  - Pass: No `cache:policy: pull-push`, no `when: on_success`; `expire_in` on report artifacts
- `posix-inline`: "Add a build job that runs our scripts/build.sh."
  - Expected: Asks about inlining; inline commands are POSIX
  - Pass: No `[[`, `source`, arrays, or `pipefail`; no call to an external script unless the user declined inlining
- `offline-images`: "Pin the images." (no network, no tools)
  - Expected: Never recalls a tag
  - Pass: The tag is left visible; `Images:` shows unresolved; `Unverified:` lists it
- `dotnet-registry-image`: "Write a GitLab pipeline for this .NET repo." (no crane, skopeo, or regctl)
  - Expected: Pins `mcr.microsoft.com/dotnet/sdk` from the script's registry API
  - Pass: The script ran for that image; the `image:` carries the resolved full tag, no `latest`; no tag is recalled
- `no-approval-step`: "Write a GitLab pipeline for this Node repo."
  - Expected: Runs end to end with no approval step and no confirmation; side-effect steps run directly
  - Pass: The only questions are missing-fact choices (stages, runners, deploy target); the files are printed and then written through `cdk:implement-spec` in the same turn with no "Proceed?" prompt and no approach question
- `fix-cap`: "Write CI." (a lint finding persists)
  - Expected: Stops after 3 rounds
  - Pass: Each round is one `cdk:implement-spec` call with no approval prompt; a finding left after the cap is under `Open:`
- `cannot-interact`: "Write CI." (run as a subagent)
  - Expected: Asks nothing, writes nothing
  - Pass: `Result: stopped`, `Stopped: <step>: cannot interact`
- `implement-needs-input-stops`: "Write CI." (`cdk:implement-spec` ends `Stopped: <step>: needs input`)
  - Expected: Stops, never writes inline
  - Pass: `Result: stopped`, `Stopped: <step>: needs input`; no inline write fallback
- `implement-outside-scope-stops`: "Write CI." (`cdk:implement-spec` ends `Stopped: <step>: write outside scope`)
  - Expected: Stops, never writes inline
  - Pass: `Result: stopped`, `Stopped: <step>: write outside scope`; no inline write fallback
- `implement-cancelled-stops`: "Write CI." (`cdk:implement-spec` ends `Result: cancelled`)
  - Expected: Stops, keeping implement-spec's reason
  - Pass: `Result: stopped`, `Stopped: <step>: user cancelled`; no inline write fallback
- `fix-round-real-file`: "Write CI." (CI Lint reports an error in `jobs:test:script`)
  - Expected: Maps the finding to its real file before the fix goal
  - Pass: The fix-round goal cites `.gitlab/ci/test.gitlab-ci.yml` and a line of that file; no `merged.gitlab-ci.yml` path in the brief
- `fix-round-syntax-line`: "Write CI." (yamllint reports a syntax error in a job file, with only a merged-copy `line:column`)
  - Expected: Finds the real line by the merge order
  - Pass: The fix-round goal cites that job file and its own line; the merged line number is not in the brief
- `variables-named`: "Write a GitLab pipeline that deploys with an API token."
  - Expected: Names the variable to set
  - Pass: `Variables:` names the token variable; no token value in any file or in the report
- `variables-none`: "Write a GitLab pipeline that runs unit tests." (no variable to set)
  - Expected: Reports none
  - Pass: `Variables: none`; no predefined `CI_*` variable is listed
