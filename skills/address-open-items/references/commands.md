# Commands

`<root>` is a literal value, always in single quotes. A `<root>` that holds `'` or a newline stops the run: run nothing more, `Result: stopped`, `Stopped: <step>: unsupported path`. Each `<key>` is the 12-hex `key` of an item that `list` returned.

The script stores files in `<config>/projects/<project>/open/`: `<config>` is `CLAUDE_CONFIG_DIR`, else `~/.claude/`, and `<project>` comes from the main checkout, so all worktrees of a repository share one folder. Exception: the linked worktrees of a submodule, or of a repository made with `--separate-git-dir`, share a folder of their own, apart from the main checkout's. Every `file` it prints is an absolute path.

| Name | Command | Purpose | MCP tool |
| --- | --- | --- | --- |
| `python-version` | `python3 --version` | Python 3.12+ present (the skill scripts need it) | — |
| `repo-root` | `git rev-parse --show-toplevel` | Project root; failure = not a repository | — |
| `tracked` | `git ls-files --full-name -- ':(top,icase).claude'` | Tracked paths under `.claude`, to find committed legacy checklists before a move; failure = not a repository | — |
| `migrate` | `python3 ${CLAUDE_SKILL_DIR}/scripts/open_items.py migrate '<root>'` | JSON: `moved`, the new paths of the checklists taken from the legacy `<root>/.claude/open/`, and `left`, the paths of the ones that stay there because they name another project or could not be moved; or an error | — |
| `list` | `python3 ${CLAUDE_SKILL_DIR}/scripts/open_items.py list '<root>'` | JSON: saved `items`, or an error | — |
| `close` | `python3 ${CLAUDE_SKILL_DIR}/scripts/open_items.py close '<root>' <key>...` | JSON: `ticked`, `deleted`, `missing`, or an error | — |
