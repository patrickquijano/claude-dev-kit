---
paths:
  - .claude/settings.json
  - .claude/hooks/**
---

# Hooks

- The plugin ships no hooks; these rules cover the repo hooks registered in `.claude/settings.json`.
- Every hook entry script imports the `.claude/hooks/lib/hook_io.py` helpers (`read_json_stdin`, `run_main`) instead of copying them.
- Repo hooks register in exec form: `"command": "python3"` plus `args`.
- Error policy (fail fast): errors bubble to the one boundary per entry script (`run_main` in `.claude/hooks/lib/hook_io.py`), which prints one capped `cdk <label>: <message>` line to stderr (`.claude/rules/python.md`). The `.claude/hooks/*` gates exit 2 (`pre_tool_use.py` for a bad commit, `post_tool_use.py` for failed validation) and fail closed: an unexpected error also exits 2 (`fail_code=2`).
- Verify: pipe sample stdin JSON into the script, check exit code + stdout (smoke tests in `.claude/CLAUDE.md` Commands).
