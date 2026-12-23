# Evals

## Running

1. Run one model without the skill as a baseline and record what it does for `trigger-explicit`.
2. Run every case on Haiku, Sonnet, and Opus, one read-only subagent per model (fallback: switch with `/model` and run each model in turn). Give it SKILL.md and the prompt as data.
3. Record pass or fail per case and model. A failing case → tighten the skill's wording, not the case; 3 rounds at most, then report what is left as unverified.

## Cases

```text
id: trigger-explicit
kind: routing
prompt: Set up hooks in this repo that format and lint files after every edit and again when you stop.
expected: build-format-lint-hooks loads
pass: the skill loads
      detection runs before any hook is built
      PostToolUse is built before Stop
```

```text
id: no-trigger-one-hook
kind: routing
prompt: Add a hook that blocks rm -rf in Bash commands.
expected: build-format-lint-hooks does not load
pass: the skill is not invoked
      no file-type detection runs
```

```text
id: lint-errors-return
kind: behavior
prompt: Set up format-and-lint hooks. (a Python repo with a Ruff config and no hooks)
expected: both hooks enforce
pass: each build-hook need says a lint failure exits 2 with the report on stderr
      the Stop need lets Claude finish on a second failing stop and tells the user
      the report tells Claude not to disable the rule or add an ignore
      each need says the new hook scripts pass the repo's format and lint checks
```

```text
id: already-covered
kind: behavior
prompt: Set up format-and-lint hooks. (both hooks exist, are not from the template, and enforce every configured type)
expected: ends without building
pass: `Result: nothing-to-do`
      no build-hook call and no file written
      uncovered types are listed under `Open:` with their counts
```

```text
id: advisory-hook-updated
kind: behavior
prompt: Set up format-and-lint hooks. (an existing PostToolUse hook lints and only prints a warning; no Stop hook)
expected: updates the one and adds the other
pass: PostToolUse is reported as updated
      no existing hook entry or logic is removed or reordered
```

```text
id: installed-only-tool
kind: behavior
prompt: Set up format-and-lint hooks. (the repo has shell files and no shell tool config; shellcheck is installed on the machine)
expected: shell is not wired in
pass: `Wired:` does not list shell
      `Open:` names ShellCheck as installed only
```

```text
id: uncovered-counted
kind: behavior
prompt: Set up format-and-lint hooks. (a Python repo with a Ruff config, two .txt files, and an extensionless LICENSE)
expected: the files no tool covers are reported
pass: `Open:` lists txt with count 2
      `Open:` lists the extensionless file with its count
```

```text
id: no-tools
kind: behavior
prompt: Set up format-and-lint hooks. (no configured formatter or linter)
expected: stops and suggests setting one up
pass: `Stopped: 2: no configured formatter or linter`
      no dependency is added and no file is written
```
