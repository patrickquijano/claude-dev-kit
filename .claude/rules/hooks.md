---
paths:
  - .claude/settings.json
  - .claude/hooks/**
---

# Hooks

- The plugin ships no hooks; these rules cover the repo hooks registered in `.claude/settings.json`.
- Every hook entry script imports the `.claude/hooks/lib/hook_io.py` helpers (`read_json_stdin`, `run_main`) instead of copying them.
- Repo hooks register in exec form: `"command": "python3"` plus `args`.
- `post_tool_use.py` (`PostToolUse`, `Write|Edit`): formats and lints an edited project file that exists and is not gitignored, then validates a plugin path. Every step runs and the failures go into one stderr report.
- `stop.py` (`Stop`): runs `pnpm run format` then `pnpm run lint`, and nothing in plan mode. It exits 2 on the first failing stop; with `stop_hook_active` it exits 0 with a `systemMessage`, so it never blocks twice.
- Error policy (fail fast): errors bubble to the one boundary per entry script (`run_main` in `.claude/hooks/lib/hook_io.py`), which prints one capped `cdk <label>: <message>` line to stderr (`.claude/rules/python.md`). The `pre_tool_use.py` gate (bad commit, or a `-c` hook or signing bypass) and `post_tool_use.py` gate (failed format, lint, or validation) exit 2 and fail closed: an unexpected error also exits 2 (`fail_code=2`). `stop.py` is the exception: an unexpected error exits 1, because exit 2 would repeat the block.
- Handler `timeout` in `.claude/settings.json` is at least the sum of the script's step timeouts plus 5 s.
- Verify: pipe sample stdin JSON into the script, check exit code + stdout (smoke tests in `.claude/CLAUDE.md` Commands).
