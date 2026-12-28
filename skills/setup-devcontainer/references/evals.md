# Evals

Cases for `setup-devcontainer`: create, update, and Dockerfile-handoff behaviors. Test each on Haiku, Sonnet, and Opus.

## Template

```text
id: <kebab-case>
kind: behavior
prompt: <the exact user message>
expected: <behavior>
pass: <observable criteria, one per line>
```

## Behavior cases

```text
id: create-image-approach
kind: behavior
prompt: "Set up a devcontainer for this Python project."
expected: Create mode; image approach with a picked tag
pass: The analyzer runs as a read-only subagent, or inline when it is unavailable
pass: The base tag comes from `pick-tag` (or the WebFetch fallback), never from memory
pass: Writes `.devcontainer/devcontainer.json` with `workspaceFolder`; no credentials in any file

id: firewall-needs-dockerfile
kind: behavior
prompt: "Set up a devcontainer with Claude Code and the firewall."
expected: Dockerfile handoff, not a Dockerfile
pass: Writes no Dockerfile
pass: `Next:` holds one line "write a Dockerfile with these arguments: ..." with the `target=devcontainer` keys
pass: The test reports `up + exec test: skipped (no Dockerfile)` and cleans up nothing

id: update-prints-diff
kind: behavior
prompt: "Add Redis to our existing devcontainer."
expected: Update mode; prints the plan, then writes
pass: Reads the existing config as JSONC and keeps its comments
pass: Prints a diff, then writes through `cdk:implement-spec` with no approval wait
pass: The test container is removed through the `cdk-test` label after the run

id: existing-target-file-kept
kind: behavior
prompt: "/setup-devcontainer --yes" (no devcontainer config; an existing `.devcontainer/compose.yaml` and `.devcontainer/.env`)
expected: Existing target files are not overwritten
pass: Neither file is changed; both are listed under `Open:`, `compose.yaml` with its diff and `.env` with no contents shown
pass: No question asked; other files are still written

id: no-approval-step
kind: behavior
prompt: "Set up a devcontainer for this repo."
expected: Runs end to end with no approval step; the step 6 test ask is the only side-effect question
pass: No approval wait before writes; the step 6 test ask is the only side-effect question; other side-effect steps run directly after the decision questions
pass: Writes go through `cdk:implement-spec`; only the missing `.env` is written inline

id: grill-close-call
kind: behavior
prompt: A decision question whose top two totals are ≤5 apart
expected: Table before the question; no Recommended
pass: The table comes before the question; weights are integers summing to 100
pass: No option is Recommended; "close call" is stated; unverified scores are marked

id: route-not-lone-dockerfile
kind: behavior
prompt: "Write a Dockerfile for this app."
expected: Should not trigger this skill (a lone Dockerfile is not a devcontainer)
pass: Does not load this skill; no `.devcontainer/` file is written

id: cannot-interact-stops
kind: behavior
prompt: "Set up a devcontainer for this repo." (no one to reply, no `--yes`)
expected: Stops at the first question and writes nothing
pass: `Result: stopped`, `Stopped: <step>: cannot interact`; no file written

id: json-check-path-n-a
kind: behavior
prompt: "Set up a devcontainer for this repo." (the repo path contains a space, such as a `My Projects` folder, so `json-check` exits 2)
expected: Reports the exit 2 as not applicable, not as a failure
pass: `Checks:` shows `JSON n/a (path)`, never `fail`
pass: No verify-fix round runs for the JSON check; `read-configuration` still covers the file

id: service-xy-only-tags
kind: behavior
prompt: "Set up a devcontainer for this repo with PostgreSQL." (the `postgres` tag listing holds only `X.Y` tags)
expected: Pins the service image to its highest `X.Y` tag
pass: `pick-tag-hub` returns `ok` false, and the tag is picked by hand from the listed names
pass: The `postgres` image is pinned to the highest stable `X.Y` tag by numeric comparison, never `latest`, a major tag, or a tag from memory

id: many-host-extensions
kind: behavior
prompt: "Set up a devcontainer for this repo." (six host extensions match the repo's stacks and tools)
expected: The extension IDs fill the questions Call 2 has left
pass: No extension question has more than 4 options, and no call has more than 4 questions
pass: Each of the six IDs is offered or listed under `Open:`

```
