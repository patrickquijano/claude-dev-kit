# Commands

| Name | Command | Purpose |
| --- | --- | --- |
| `python-version` | `python3 --version` | Python 3.12+ present (the skill scripts need it) |
| `repo-root` | `git rev-parse --show-toplevel` | Repo root; fail falls back to cwd (preloaded in Context) |
| `tracked-files` | `git ls-files` | Tracked files; inline fallback of the step 2 analyst |
| `count-context` | `python3 ${CLAUDE_SKILL_DIR}/scripts/count_context.py <root>` | Read-only JSON: non-blank line counts of always-loaded files (`project`, `ancestors`, `alwaysLoaded` as `<project n> + <ancestor n>`) and each `paths` glob's tracked-file match count (`rules`; outside a git repo it walks the directory, skipping `.git`, `node_modules`, `vendor`, `dist`, and `.venv`) |
