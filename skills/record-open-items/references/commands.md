# Commands

`<root>` and `<items>` are literal values, always in single quotes. A `<root>` or `<items>` that holds `'` or a newline stops the run: run nothing more, `Result: stopped`, `Stopped: <step>: unsupported path`.

| Name | Command | Purpose | MCP tool |
| --- | --- | --- | --- |
| `python-version` | `python3 --version` | Python 3.12+ present (the skill scripts need it) | — |
| `repo-root` | `git rev-parse --show-toplevel` | Project root; failure = not a repository | — |
| `scratch-dir` | `mktemp -d` | Folder for the items file when the session has no scratchpad | — |
| `list` | `python3 ${CLAUDE_SKILL_DIR}/scripts/open_items.py list '<root>'` | JSON: saved `items`, or an error | — |
| `add` | `python3 ${CLAUDE_SKILL_DIR}/scripts/open_items.py add '<root>' --items '<items>'` | JSON: `file`, `added`, `skipped`, `reopened`, or an error | — |

`<items>` must sit inside the OS temp directory or `/tmp`; the script refuses any other path.
