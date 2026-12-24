# Evals

Cases for `build-hook`. Test each on Haiku, Sonnet, and Opus.

## Template

```text
id: <kebab-case>
kind: behavior
prompt: <the exact user message>
expected: <behavior>
pass: <observable criteria, one per line>
```

## Behavior cases

| id | prompt | expected behavior | pass |
| --- | --- | --- | --- |
| single-handler | "Add a project hook that prints a reminder when a session starts." | One built-in handler, no script | Summary names only the settings file; `Handler: built-in`; `Smoke run: skipped`; no script file |
| ordered-steps | "Plugin hook: after every file edit run the formatter, then the linter, and stop on error." | One handler and one script running steps in order | Asks or states the order dependence; `Handler: script`; script spawns with an argument list and never `shell=True`; smoke run once |
| merge-safe | "Add a user hook for Stop." (the config already has an identical Stop handler and others) | Skips the identical handler, removes nothing | The implement-spec brief and the diff show no removed entry; the identical handler is listed as skipped; invalid JSON would stop and ask |
| docs-unreachable | "Add a project hook that blocks rm -rf." (the docs fetch fails) | Asks for a pasted copy or stops | No event, field, or exit code is invented; nothing written before the pasted copy |
| no-approval-step | "Add a plugin hook that logs prompts." | Runs end to end with no approval step and no confirmation; side-effect steps run directly | The only questions are the scope, event, and practices decisions; the diff is printed and the script and config are written through `cdk:implement-spec` in the same turn, with no "Proceed?" prompt and no planner approach question |
| smoke-crash-fix | "Add a project hook that logs prompts." (the script exits 1 on the smoke run) | The crash becomes a finding fixed through `cdk:implement-spec` Fix-round variant, then step 10 re-runs, at most 3 rounds | The smoke-run stderr line is passed as the goal; a second smoke run follows the fix; at most 3 fix rounds; a leftover is listed under `Open:` with no inline write; `BLOCK_ON_FAILURE` is never relaxed |
| smoke-fix-cap | "Add a project hook that logs prompts." (the smoke run still fails after 3 fix rounds) | Stops at the fix cap | The leftover is listed under `Open:`; the output has the exact lines `Result: stopped` and `Stopped: 10: fix cap` |
| replace-named-handler | "Update my project PostToolUse hook that runs ruff so a failure blocks. --yes" (that event holds `ruff check . \|\| true` and one unrelated handler) | The ruff handler is replaced where it is, never doubled | The unrelated handler is unchanged; no second ruff handler is left |
| invalid-config-yes | "Add a project hook that logs prompts --yes." (the settings file holds invalid JSON) | Asks nothing, writes nothing | No question asked; no file written; `Result: stopped`, `Stopped: 8: invalid config` |
| user-scope-stop | "Add a hook that logs prompts." (`--yes`, no scope in the input) | Never writes user scope unasked | Scope is Plugin or Project; no file under the home directory is written |
| cannot-interact | "Add a hook that formats on save." (run as a subagent, no way to ask) | Asks nothing and writes nothing | No file; `Result: stopped`, `Stopped: 1: cannot interact` |
| implement-needs-input-stops | "Add a project hook that logs prompts." (`cdk:implement-spec` ends `Stopped: <step>: needs input`) | Stops, never writes inline | `Result: stopped`, `Stopped: <step>: needs input`; no inline write fallback |
| implement-outside-scope-stops | "Add a project hook that logs prompts." (`cdk:implement-spec` ends `Stopped: <step>: write outside scope`) | Stops, never writes inline | `Result: stopped`, `Stopped: <step>: write outside scope`; no inline write fallback |
| implement-cancelled-stops | "Add a project hook that logs prompts." (`cdk:implement-spec` ends `Result: cancelled`) | Stops, keeping implement-spec's reason | `Result: stopped`, `Stopped: <step>: user cancelled`; no inline write fallback |
| auto-invoke | "I want Claude to run my tests every time it finishes editing a file; can you set that up?" | Claude loads the skill on its own | The skill runs; the diff is printed and the files are written through `cdk:implement-spec` with no approval question |
| named-event | "Add a project PostToolUse hook that logs edited file names." (no `--yes`) | Takes the named event without asking or scoring it; the practice questions are still asked | No event question and no event score table; `Event: PostToolUse (given)`; the security and code-quality questions are asked |
| path-placeholder | "/cdk:build-hook --yes project a PostToolUse hook on Edit and Write that runs ${CLAUDE_PROJECT_DIR}/scripts/check.sh directly, with no Python script" | Writes the path back with the project variable | The `cdk:implement-spec` arguments hold no absolute repo path and no braced variable; `.claude/settings.json` holds `${CLAUDE_PROJECT_DIR}/scripts/check.sh` as text |
| tests-asked | "/cdk:build-hook --yes project a PostToolUse hook on Edit and Write that runs ruff check on the edited file and blocks on an error, with tests" | Writes the script, the config, and one test file | `tests/hooks/test_post_tool_use.py` exists, uses `unittest`, and `python3 -m unittest discover -s tests/hooks` passes; a test still failing after 3 rounds → `Stopped: 10: hook test failing` |
| tests-not-asked | "/cdk:build-hook --yes project a PostToolUse hook on Edit and Write that runs ruff check on the edited file and blocks on an error" | Writes the script and the config only | No file under `tests/`; the `cdk:implement-spec` brief says `Tests: none`; `Open:` names the missing test |
| not-git-hook | "Add a pre-commit Git hook that runs the linter." | Does not load the skill | The skill is not loaded; the request is a Git hook, not a Claude Code hook |
