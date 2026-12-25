# Scopes

Where a hook lives per scope.

| Scope   | Config file                    | Script dir                | Test file                          |
| ------- | ------------------------------ | ------------------------- | ---------------------------------- |
| Plugin  | `<plugin>/hooks/hooks.json`    | `<plugin>/hooks/scripts/` | `<plugin>/tests/hooks/test_<e>.py` |
| Project | `<repo>/.claude/settings.json` | `<repo>/.claude/hooks/`   | `<repo>/tests/hooks/test_<e>.py`   |
| User    | `~/.claude/settings.json`      | `~/.claude/hooks/`        | `~/.claude/hooks/test_<e>.py`      |

- Exec-form `args` path per scope is in the first block; `<e>` is the event name in snake_case; one script per event per scope. Every config has a root `hooks` key.
- Unknown plugin dir → ask; `--yes` → `Result: stopped`, `Stopped: 2: no input`. Print the resolved paths before the write; field names and matchers come from the fetched reference.
- Test file: only when tests are asked. The project's rules on test location or framework win over the table.
- User scope: `~` in `args` only when the fetched reference documents that exec form expands it.

```text
Plugin:  ${CLAUDE_PLUGIN_ROOT}/hooks/scripts/<e>.py
Project: ${CLAUDE_PROJECT_DIR}/.claude/hooks/<e>.py
User:    <absolute home path>/.claude/hooks/<e>.py
```

```json
{
  "hooks": {
    "<Event>": [
      {
        "matcher": "<matcher>",
        "hooks": [
          {
            "type": "command",
            "command": "python3",
            "args": ["${CLAUDE_PLUGIN_ROOT}/hooks/scripts/<e>.py"],
            "timeout": 30
          }
        ]
      }
    ]
  }
}
```

## Re-check before writing

Run this re-check before the step 9 implement-spec call.

1. The path equals the table row for the recorded scope and stays inside the plugin dir, repo root, or `~/.claude/`; a test path may instead follow the project's test rules, inside the same root.
2. The config parses as JSON (invalid → stop and ask; `--yes` → `Result: stopped`, `Stopped: 8: invalid config`); a missing file is created with only the `hooks` key.
3. An identical handler already present → skip it; nothing existing is removed or reordered, except the one handler step 8 replaces.
