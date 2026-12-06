---
paths:
  - '**/*.py'
---

# Python

Exemplar: `skills/switch-branch/scripts/branch_name.py` and `tests/unit/skills/switch-branch/scripts/test_branch_name.py`.

## Standards

Sources: [PEP 8](https://peps.python.org/pep-0008/), [PEP 257](https://peps.python.org/pep-0257/), [PEP 484](https://peps.python.org/pep-0484/), [PEP 585](https://peps.python.org/pep-0585/), the [Python Developer's Guide status of versions](https://devguide.python.org/versions/), and the [Ruff docs](https://docs.astral.sh/ruff/configuration/).

- Style is whatever `ruff format` and `ruff check` accept (PEP 8 naming through the `N` rules; docstrings per PEP 257 start with one summary line). Do not hand-format against the formatter. The 2-sentence limit in `principles.md` covers comments, not module docstrings.
- Annotate every function in scripts and hooks (tests are exempt; no `ANN` rule enforces it). Use built-in generics (`list[str]`, `dict[str, Any]`) and `X | None` in annotations only: `from __future__ import annotations` makes that valid on 3.9, but `isinstance`, runtime-evaluated aliases, and `cast` arguments still need `typing.Optional`/`Union`.
- Python 3.9 reached end of life on 2025-10-31 and 3.10 on 2026-10-01. The floor stays 3.9 (`requires-python`, `target-version`, `run-python.sh`, README, skill pre-flight) until the user decides to raise it (the dev tools need 3.10+, since `pytest` 9.2 requires it, so 3.9 compatibility of the scripts is held by `target-version` and the `UP` rules, not by a 3.9 test run); raising it is a breaking change under `.claude/rules/release.md`. Never use a feature newer than the floor (`match`, `tomllib`, `str | None` at runtime, `zip(strict=)`).
- Ruff families in `pyproject.toml`: `E W F I B UP S SIM N C4 PT RUF A FA FURB ISC PIE T10 TID ERA RET LOG`. Add a family only when it reports zero violations or the same change fixes them; never add `noqa` or `ignore` entries to pass. The two `ignore` entries carry a reason in `pyproject.toml`.
- pytest runs with `strict_markers` and `strict_config`: an unregistered marker or a config typo fails instead of passing silently.
- Dev tools are exact pins (`requirements-dev.txt`, `lint.yml`, `release.yml`); change all pins together and install them in a virtual environment or `pipx`, never with `--break-system-packages`.

## Scripts

- Python 3.9+, stdlib only. Shebang `#!/usr/bin/env python3`, module docstring (purpose, CLI, exit codes), `from __future__ import annotations` first, snake-case file names so the module is importable.
- CLI via `argparse`; JSON or text output and exit codes are a contract with `commands.md` rows and callers: change them only as a breaking change.
- Run commands with `subprocess.run([...], capture_output=True, text=True, timeout=N, check=False)` and an argument list; never `shell=True`, `eval`, or `exec`. Set an explicit `timeout`. Windows `.cmd` shims: resolve with `shutil.which` and pass the resolved path in the list.
- Read and write text with `encoding="utf-8"` explicitly; write JSON with `ensure_ascii=False` only where the script already did. Use `pathlib`; never `os.system`.
- Keep the CLI body in `main(argv, deps=None) -> int` behind `if __name__ == "__main__": sys.exit(entry())`; `entry()` is the one error boundary: it prints `<label>: <first line, max 300 chars>` to stderr and returns 1. A `try` skips only a named expected condition (`FileNotFoundError`, `json.JSONDecodeError`, ...) and re-raises the rest; never a bare `except:` or a silent `except Exception: pass`.
- Pass side effects (runner, file reads, env, clock, stdin/stdout) in through a `deps` object (a dataclass of callables with real defaults), so tests stub them.
- Path containment: resolve paths and check they stay inside `CLAUDE_PROJECT_DIR` or the repo root. Documented exceptions: caller-passed files named in a `commands.md` row; `skills/audit-skill/scripts/count.py`, `skills/audit-subagent/scripts/count.py`, and `skills/draft-prompt/scripts/word_count.py --file` take absolute, no-`..` paths; scratch-file flags resolve inside the OS temp dir.
- No network unless it is the module's purpose. Never log secrets or env values.
- Cross-platform: no POSIX-only calls (`os.fork`, `fcntl`, `signal.SIGKILL`) without a Windows branch; use `os.pathsep`/`pathlib`, and `\n` newlines on write (`newline="\n"`).
- Hook entry scripts keep the contract in `.claude/rules/hooks.md` (stdin JSON object, stdout JSON, exit codes).

## Python prerequisite in a skill

- A skill with a `scripts/*.py` runs `python3 --version` first (`commands.md` row `python-version`, `allowed-tools` entry `Bash(python3 --version)`). It stops when the command fails or reports below 3.9: `Result: stopped`, `Stopped: <step>: Python 3.9+ is required for the skill scripts and python3 was not found`, plus one line telling the user to install it and put `python3` on PATH. Place this in the skill's existing pre-flight step (or as its first step) in that skill's own stop format.
- Commands run `python3 ${CLAUDE_SKILL_DIR}/scripts/<name>.py ...`; `allowed-tools` lists `Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/<name>.py *)`.
- Plugin hooks launch through `hooks/run-python.sh`, which prints one `cdk` line to stderr and exits 1 when no Python 3.9+ is found.

## Tests

Test layout, mirrors, and I/O rules live in `.claude/rules/tests.md`; load a script with `from support import load_script`.

## Lint

- `ruff check .` and `ruff format --check .` (config in `pyproject.toml`; CI pins the version). Never add ignores to pass; fix the code.
- Verify: `ruff check . && ruff format --check . && pytest`.
