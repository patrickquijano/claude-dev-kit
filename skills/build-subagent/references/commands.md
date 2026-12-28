# Commands

| Name | Command | Purpose |
| --- | --- | --- |
| `python-version` | `python3 --version` | Python 3.12+ present (the skill scripts need it) |
| `check-agent` | `python3 ${CLAUDE_SKILL_DIR}/scripts/check_agent.py <agent-file> [--scope <scope>]` | Mechanical rules (frontmatter, tools, scope-ignored fields, body structure) as JSON `{ok, errors, warnings}`; scope is `personal`, `project`, or `plugin`; exit 0 ok, 1 errors, 2 bad usage. |
| `validate-agents` | `claude plugin validate <agents-dir>` | Structural check of the agents directory (frontmatter parse; the directory must be named `agents`, else the path is read as a plugin root); needs the Claude Code version in `docs-snapshot.md` `## Version gates` for `claude plugin validate`. It does not flag unknown fields. |
| `claude-version` | `claude --version` | Local version, compared with the gates in `docs-snapshot.md` `## Version gates`. |
| `delegation-test` | `claude --print < '<task file>'` | Print-mode call for the delegation test; the task text (or `@<name> task text`) is written to `<task file>` in the session scratchpad first, never passed as an argument; run per `verify.md` `## Delegation test`, never for a write-capable agent. |
| `debug-log-search` | `claude --debug-file /dev/stderr --print "hi" 2>&1 \| grep -i "does not recognize or apply"` | Searches the debug log for an ignored field message; no match → no ignored field found; a command that cannot run → `Not tested`. |
