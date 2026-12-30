# Commands

| Name | Command | Purpose |
| --- | --- | --- |
| `git-root` | `git rev-parse --show-toplevel` | Repository root (preloaded in Context) |
| `python-version` | `python3 --version` | Python 3.12+ present (the skill scripts need it) |
| `pm-detect` | `python3 ${CLAUDE_SKILL_DIR}/scripts/pm_detect.py --root '<git root>' --cwd '<directory the session started in>'` | JSON: package dir, manager, missing-package name; escape each embedded `'` in a value as `'\''` |
| `file-types` | `python3 ${CLAUDE_SKILL_DIR}/scripts/file_types.py --root '<git root>'` | JSON: every tracked or not-ignored file, grouped and counted; escape each embedded `'` as `'\''` |
| `list-files` | `git ls-files --cached --others --exclude-standard` | Tracked and untracked files when `file-types` fails (fallback) |
| `ignore-paths` | `python3 ${CLAUDE_SKILL_DIR}/scripts/ignore_paths.py --root '<git root>'` | JSON: the paths of this repo to ignore, each with its evidence and file types; escape each embedded `'` as `'\''` |
| `plan` | `python3 ${CLAUDE_SKILL_DIR}/scripts/plan.py <<'PLAN'`, then the JSON of `flow.md` `## Plan` on the lines between, then `PLAN` alone on the last line | Prints the plan as tool output before the install; exit 2 lists what is missing. JSON escapes line breaks, so no value can end the heredoc |
| `list-ignored` | `git ls-files --others --ignored --directory --exclude-per-directory=.gitignore` | Git-ignored paths on disk when `ignore-paths` fails (fallback) |
| `runtime-probe` | `node --version`, `php --version`, `dotnet --version`, `python3 --version`, `go version` | Runtime for engine checks (fallback) |
| `npm-view` | `npm view <pkg>[@<version>] <fields> --json` | Resolve an npm version (fallback) |
| `registry-fetch` | WebFetch of the PyPI, Packagist, or Go proxy URL in `tools.md` | Resolve a non-npm version (fallback) |
| `check-tool` | The tool's check command from `configs.md`, `NO_COLOR=1` | Check run for step 10 (fallback); asks permission |
| `tool-check` | `command -v <tool>` | Check a native binary or package manager exists |
| `npm-add-dev` | `npm install -D <pkg>@<version> …` | Install npm dev packages (npm) |
| `pnpm-add-dev` | `pnpm add -D <pkg>@<version> …` | Install npm dev packages (pnpm; `-w` at root) |
| `yarn-add-dev` | `yarn add -D <pkg>@<version> …` | Install npm dev packages (yarn; `-W` yarn 1) |
| `bun-add-dev` | `bun add -d <pkg>@<version> …` | Install npm dev packages (bun) |
| `brew-info` | `brew info --json=v2 <formula>` | Verify a Homebrew formula and its version |
| `composer-require` | `composer require --dev <pkg>:^<version> …` | Install Composer dev packages |
| `uv-install` | `uv tool install <pkg>==<version>` | Install a Python tool with uv |
| `pipx-install` | `pipx install <pkg>==<version>` | Install a Python tool with pipx |
| `go-install` | `go install <module>@<version>` | Install a Go tool |
| `brew-install` | `brew install <formula>` | Install a verified Homebrew formula |
| `npm-view-exports` | `npm view eslint@<version> exports --json` | Check the resolved ESLint exports `./config` |
| `eslint-prettier-check` | `<x> eslint-config-prettier <file>` (the exec form per `flow.md`) | Conflict check: exit 0 none, 1 error, 2 conflicts |
| `ruff-format-check` | `ruff format --no-cache --check .` | Warns when a lint rule conflicts with the formatter |
