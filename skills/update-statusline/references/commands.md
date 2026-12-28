# Commands

| Name | Command | Purpose |
| --- | --- | --- |
| `cloud` | `printenv CLAUDE_CODE_REMOTE` | `true` = a Claude cloud session: stop; empty or a failure = not cloud |
| `python-version` | `python3 --version` | Python 3.12+ present (the status line script needs it; preloaded) |
| `timestamp` | `date +%Y%m%d-%H%M%S` | Backup suffix |
| `backup` | `cp <file> <file>.bak-<timestamp>` | Back up before a change |
| `copy-asset` | `cp ${CLAUDE_SKILL_DIR}/assets/statusline.py <target>` | Create when no `statusLine` is set and `~/.claude/statusline.py` does not exist |
| `chmod-exec` | `chmod +x <target>` | Optional, for a script run directly |
| `smoke` | `printf '%s' '<json>' \| <runner> <script>` | Render with a sample session |
| `smoke-plain` | `printf '%s' '<json>' \| NO_COLOR=1 <runner> <script>` | Render without color |

- `<runner>` follows the script's file type: `node` for `.mjs` or `.js`, `bash` for `.sh`, `python3` for `.py`; any other type runs the script by its own path (its shebang), and a script with no shebang → stop and report.
- `allowed-tools` pins the default `~/.claude/statusline.py`; a status line script at another path (backup, `chmod-exec`, smoke) runs through a permission prompt.
