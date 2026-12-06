---
paths:
  - .claude-plugin/**
  - hooks/hooks.json
---

# Plugin

Sources: Claude Code [plugin manifest reference](https://code.claude.com/docs/en/plugins/manifest-reference), [marketplace reference](https://code.claude.com/docs/en/plugins/marketplace-reference), and [Create a plugin](https://code.claude.com/docs/en/plugins/create).

## Manifest and layout

- Exactly one `plugin.json` in the repo, at `.claude-plugin/plugin.json`, with only `plugin.json` and `marketplace.json` inside `.claude-plugin/`. Components (`skills/`, `agents/`, `hooks/`) sit at the plugin root; one saved inside `.claude-plugin/` does not load.
- Set `name` (kebab-case; never `claude-`, `anthropic-`, or another reserved prefix), `description`, `version`, `author`, `license`, `homepage`, and `repository`. An unknown top-level key is stripped and `--strict` fails on it.
- `version` pins users until it changes, so bump it only through `.claude/rules/release.md`; keep the marketplace entry without its own `version` so `plugin.json` stays the one source.
- Component paths start with `./`, stay inside the plugin root, and never contain `..`. Prefer skills over the legacy `commands` directory.
- Scripts a hook runs use `${CLAUDE_PLUGIN_ROOT}`; state that must survive updates goes in `${CLAUDE_PLUGIN_DATA}`, never under the plugin root, which changes on update.
- `hooks/hooks.json` keeps the top-level `"hooks"` wrapper and registers commands in exec form (`command` plus `args`); event rules are in `.claude/rules/hooks.md`.
- No `bin` directory: claude.ai and Cowork do not install a plugin that has one.
- Marketplace: `name` uses letters, digits, `.`, `_`, `-` and is not a reserved name; every entry has `name` and `source`; the `source` is `./` here, and `claude.ai` "Add marketplace" works only with "Sync automatically" off.

## Checks

- Validate with `claude plugin validate --strict .` after any plugin component edit; reload a live session with `/reload-plugins` and try the plugin with `claude --plugin-dir .`.
- Behavior of skills and agents is checked by the `evals/` cases (`claude plugin eval`).

## Skill conflicts

Shipped skill defaults that differ from this repo's rules. Here the project rule wins; the skill default is unchanged for other repos.

- `build-hook`: its hook template can block; `.claude/rules/hooks.md` makes plugin hooks advise-only.
- `setup-husky`, `setup-formatters`, `setup-linters`: they install dependencies; `.claude/rules/principles.md` asks first.
- `review-code-changes` (commits) and `switch-branch` (push): `.claude/CLAUDE.md` asks first outside a running skill's own step.
- `setup-graphify`: it installs git hooks; this repo uses Husky.

- Verify: `claude plugin validate --strict .`.
