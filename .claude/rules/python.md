---
paths:
  - '**/*.py'
---

# Python

Exemplar: `skills/switch-branch/scripts/branch_name.py` and `tests/unit/skills/switch-branch/scripts/test_branch_name.py`.

## Scripts

- Python 3.9+, stdlib only. Shebang `#!/usr/bin/env python3`, module docstring (purpose, CLI, exit codes), `from __future__ import annotations` first, type hints on every function, snake-case file names (importable; a hyphenated Node name becomes `branch_name.py`).
- CLI via `argparse`; JSON or text output exactly as the replaced script printed it, so `commands.md` rows and callers keep working. Exit codes are unchanged.
- Run commands with `subprocess.run([...], capture_output=True, text=True, timeout=N, check=False)` and an argument list; never `shell=True`, `eval`, or `exec`. Set an explicit `timeout`. Windows `.cmd` shims: resolve with `shutil.which` and pass the resolved path in the list.
- Read and write text with `encoding="utf-8"` explicitly; write JSON with `ensure_ascii=False` only where the old script did. Use `pathlib`; never `os.system`.
- Keep the CLI body in `main(argv, deps=None) -> int` behind `if __name__ == "__main__": sys.exit(entry())`; `entry()` is the one error boundary: it prints `<label>: <first line, max 300 chars>` to stderr and returns 1. A `try` skips only a named expected condition (`FileNotFoundError`, `json.JSONDecodeError`, ...) and re-raises the rest; never a bare `except:` or a silent `except Exception: pass`.
- Pass side effects (runner, file reads, env, clock, stdin/stdout) in through a `deps` object (a dataclass of callables with real defaults), so tests stub them.
- Path containment, secret handling, and "no network unless it is the module's purpose" rules from the former Node rule still apply: resolve paths and check they stay inside `CLAUDE_PROJECT_DIR` or the repo root, with the same documented exceptions (caller-passed files named in a `commands.md` row; `skills/audit-skill/scripts/count.py`, `skills/audit-subagent/scripts/count.py`, `skills/draft-prompt/scripts/word_count.py --file` take absolute, no-`..` paths; scratch-file flags resolve inside the OS temp dir). Never log secrets or env values.
- Cross-platform: no POSIX-only calls (`os.fork`, `fcntl`, `signal.SIGKILL`) without a Windows branch; use `os.pathsep`/`pathlib`, and `\n` newlines on write (`newline="\n"`).
- Hook entry scripts keep the contract in `.claude/rules/hooks.md` (stdin JSON object, stdout JSON, exit codes).

## Python prerequisite in a skill

- A skill with a `scripts/*.py` runs `python3 --version` first (`commands.md` row `python-version`, `allowed-tools` entry `Bash(python3 --version)`). It stops when the command fails or reports below 3.9: `Result: stopped`, `Stopped: <step>: Python 3.9+ is required for the skill scripts and python3 was not found`, plus one line telling the user to install it and put `python3` on PATH. Place this in the skill's existing pre-flight step (or as its first step) in that skill's own stop format.
- Commands run `python3 ${CLAUDE_SKILL_DIR}/scripts/<name>.py ...`; `allowed-tools` lists `Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/<name>.py *)`.
- Plugin hooks launch through `hooks/run-python.sh`, which prints one `cdk` line to stderr and exits 1 when no Python 3.9+ is found.

## Tests

- pytest (`pyproject.toml`: importlib mode, `tests/` on `pythonpath`). Load a script with `from support import load_script`; `mod = load_script("skills/<name>/scripts/<file>.py")`.
- A runtime Python file (`hooks/`, `.claude/hooks/`, `.husky/`, `skills/*/scripts/`, `skills/*/assets/`) has a unit test under `tests/unit/` at the mirrored path (`test_<file>.py`) with at least 2 positive and 2 negative cases per public function. Use `# Arrange`, `# Act`, `# Assert` comments, one Act per test, and `pytest.mark.parametrize` for table cases.
- Unit tests do I/O only through stubbed `deps`: `grep -rn "subprocess\|tempfile\|mkdtemp" tests/unit` stays empty. Behavior that needs real I/O (temp git repos, spawned CLIs, stdin to stdout contracts) goes in `tests/integration/` at the mirrored path, using `tmp_path`, no network.
- Tests that read Markdown, frontmatter, or workflow text are policy tests, not script tests; they live in `tests/integration/` and read files with `pathlib`.
- Mirrored files (Husky copies, `count.py` pair) stay byte-identical except for the documented difference.

## Lint

- `ruff check .` and `ruff format --check .` (config in `pyproject.toml`; CI pins the version). Never add ignores to pass; fix the code.
- Verify: `ruff check . && ruff format --check . && pytest`.
