---
paths:
  - hooks/**
  - .claude/settings.json
  - .claude/hooks/**
---

# Hooks

- `Stop` fires every turn, no matcher; the plugin continues Claude with Stop `hookSpecificOutput.additionalContext` JSON (shown as `Stop hook feedback`, no hook error), not `decision: "block"` or exit 2. Stop `additionalContext` always renders as `Stop hook feedback` and cannot be hidden, so Stop must emit nothing when no covered file changed.
- Plugin hooks never block (no exit 2, no `decision: "block"`), except `SubagentStop` with matcher `cdk:plan-implementer`, which emits `decision: "block"` while the report's `Proof:` is missing or has a nonzero exit, and never when `stop_hook_active` is true. `cdk:plan-implementer` has no `Bash` tool, so the parent runs its proof commands and the report carries the supplied exit codes or `skipped (<reason>)`; the gate checks only the report text, never the parent's runs.
- Every hook entry script imports the `hooks/scripts/lib/hook_io.py` helpers (`read_json_stdin`, `run_main`) instead of copying them; a plugin hook from `/cdk:build-hook` adapts its template to them and is advise-only.
- `SessionStart` adds one advisory line, `Project instructions found; cdk skills defer to them.`, when the working repo has `CLAUDE.md`, `.claude/CLAUDE.md`, `AGENTS.md`, or `.claude/rules`; a presence check only, never a scan of their text.
- Plugin hooks register in exec form: `"command": "sh"` with `args` `hooks/run-python.sh` and the `.py` entry script (the launcher finds `python3` or `python` 3.12+, else prints one `cdk` line to stderr and exits 1). Repo hooks use `"command": "python3"` plus `args`.
- Error policy (fail fast): errors bubble to the one boundary per entry script (`run_main` in `hooks/scripts/lib/hook_io.py`), which prints one capped `cdk <label>: <message>` line to stderr (`.claude/rules/python.md`). Exit 2 only for the `.claude/hooks/*` gates (`pre_tool_use.py` for a bad commit, `post_tool_use.py` for failed validation), which fail closed: an unexpected error also exits 2 (`fail_code=2`); `stop` exits 0 and prints a `systemMessage` JSON to stdout instead of stderr (an error notice would show every turn); every other script exits 1. A failed formatter skips its linter; independent groups keep running.
- Verify: pipe sample stdin JSON into script, check exit code + stdout (plugin hook: smoke test in `.claude/CLAUDE.md` Commands).
