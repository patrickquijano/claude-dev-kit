# Commands

`<root>`, `<items>`, and `<scratchpad>` are literal values, always in single quotes. A value that holds `'` or a newline stops the run: run nothing more, `Result: stopped`, `Stopped: <step>: unsupported path`.

The script stores files in `<config>/projects/<project>/open/`: `<config>` is `CLAUDE_CONFIG_DIR`, else `~/.claude/`, and `<project>` comes from the main checkout, so all worktrees of a repository share one folder. Exception: the linked worktrees of a submodule, or of a repository made with `--separate-git-dir`, share a folder of their own, apart from the main checkout's. Every `file` it prints is an absolute path.

| Name | Command | Purpose | MCP tool |
| --- | --- | --- | --- |
| `python-version` | `python3 --version` | Python 3.12+ present (the skill scripts need it) | — |
| `repo-root` | `git rev-parse --show-toplevel` | Project root; failure = not a repository | — |
| `tracked` | `git ls-files --full-name -- ':(top,icase).claude'` | Tracked paths under `.claude`, to find committed legacy checklists before a move; failure = not a repository | — |
| `migrate` | `python3 ${CLAUDE_SKILL_DIR}/scripts/open_items.py migrate '<root>'` | JSON: `moved`, the new paths of the checklists taken from the legacy `<root>/.claude/open/`, and `left`, the paths of the ones that stay there because they name another project or could not be moved; or an error | — |
| `list` | `python3 ${CLAUDE_SKILL_DIR}/scripts/open_items.py list '<root>'` | JSON: saved `items`, or an error | — |
| `scratch-dir` | `mktemp -d '<scratchpad>/open-items.XXXXXX'`, or `mktemp -d` when the session has no scratchpad | A new folder for the items file, made on every run | — |
| `add` | `python3 ${CLAUDE_SKILL_DIR}/scripts/open_items.py add '<root>' --items '<items>'` | JSON: `file`, `added`, `skipped`, `reopened`, or an error | — |

`<items>` is `items.json` in the folder that `scratch-dir` printed. It must sit inside the OS temp directory or `/tmp`; the script refuses any other path.
