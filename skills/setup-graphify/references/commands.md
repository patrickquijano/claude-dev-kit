# Commands

| Name | Command | Purpose |
| --- | --- | --- |
| `python-version` | `python3 --version` | Python 3.12+ present (the skill scripts need it) |
| `git-root` | `git rev-parse --show-toplevel` | Repo root (preloaded in Context) |
| `has-graphify` | `command -v graphify` | Succeeds when installed |
| `has-uv` | `command -v uv` | Succeeds when uv exists |
| `has-pipx` | `command -v pipx` | Succeeds when pipx exists |
| `install-uv` | `uv tool install graphifyy` | Install latest stable with uv |
| `install-pipx` | `pipx install graphifyy` | Install latest stable with pipx |
| `version` | `graphify --version` | Installed version |
| `install-skill` | `graphify install --project` | Register the Claude skill |
| `install-claude-hooks` | `graphify claude install --project` | Add Claude hooks and the `## graphify` section (instruction file) |
| `hook-status` | `graphify hook status` | Git hook install state |
| `install-git-hooks` | `graphify hook install` | Add git hooks, merge driver |
| `label-missing` | `graphify label . --missing-only` | Name placeholder communities |
| `state` | `python3 ${CLAUDE_SKILL_DIR}/scripts/graphify_state.py state --root <repo root>` | Read-only JSON of the setup state |
| `append-ignores` | `python3 ${CLAUDE_SKILL_DIR}/scripts/graphify_state.py append --root <repo root> [--create-gitignore]` | Append missing ignore lines (writes) |
