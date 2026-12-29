# Commands

`<root>` is a literal value, always in single quotes. A `<root>` that holds `'` or a newline stops the run: run nothing more, `Result: stopped`, `Stopped: <step>: unsupported path`. Each `<key>` is the 12-hex `key` of an item that `list` returned.

| Name | Command | Purpose | MCP tool |
| --- | --- | --- | --- |
| `python-version` | `python3 --version` | Python 3.12+ present (the skill scripts need it) | — |
| `repo-root` | `git rev-parse --show-toplevel` | Project root; failure = not a repository | — |
| `list` | `python3 ${CLAUDE_SKILL_DIR}/scripts/open_items.py list '<root>'` | JSON: saved `items`, or an error | — |
| `tracked` | `git ls-files --full-name -- ':(top,icase).claude'` | Tracked paths under `.claude`, to find committed checklists; failure = not a repository | — |
| `close` | `python3 ${CLAUDE_SKILL_DIR}/scripts/open_items.py close '<root>' <key>...` | JSON: `ticked`, `deleted`, `missing`, or an error | — |
