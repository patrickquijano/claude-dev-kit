#!/usr/bin/env python3
"""Stop hook: format the whole repo, then lint it, when the agent finishes a turn.

Reads the hook event JSON object on stdin. Runs nothing in plan mode. Exit 0: clean, or still failing after one blocked
stop (the user then gets a `systemMessage`). Exit 2: first failure, reported on stderr so Claude fixes it. Exit 1: an
unexpected error, which does not block because exit 2 would repeat the block.
"""

from __future__ import annotations

import os
import shutil
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))

from hook_io import MAX, Result, dumps, project_dir, read_json_stdin, run_main, spawn, write_stdout

SCRIPTS = ("format", "lint")
TIMEOUT = 120
FIX_THE_CAUSE = "Fix the cause; never disable a rule or add an ignore."


def _run(cwd: str, script: str, env: Mapping[str, str]) -> Result:
    pnpm = shutil.which("pnpm", path=env.get("PATH")) or "pnpm"
    return spawn(pnpm, ["--reporter=silent", "run", script], cwd, TIMEOUT, {**env, "NO_COLOR": "1"})


def _realpath(path: str) -> str:
    return str(Path(path).resolve(strict=True))


def _stderr(text: str) -> None:
    sys.stderr.write(text)


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    run: Callable[[str, str, Mapping[str, str]], Result] = _run
    env: Mapping[str, str] = field(default_factory=lambda: os.environ)
    realpath: Callable[[str], str] = _realpath
    read_json_stdin: Callable[[], dict[str, Any]] = read_json_stdin
    stdout: Callable[[str], None] = write_stdout
    stderr: Callable[[str], None] = _stderr


def failure(script: str, res: Result, limit: int) -> str | None:
    """Report for one pnpm script run, keeping at most `limit` characters of output, or None when it passed."""
    command = f"pnpm --reporter=silent run {script}"
    if res.status == 0:
        return None
    if isinstance(res.error, TimeoutError):
        return f"{command} timed out after {TIMEOUT} s"
    if res.error:
        return f"{command} could not run: {res.error}"
    out = "\n".join(p for p in (res.out, res.err) if p).strip()
    return f"{command} failed (exit {res.status}):\n{out[-limit:]}"


def check(cwd: str, deps: Deps | None = None) -> str | None:
    """Run every script, even after a failure; return the combined report, or None when all passed."""
    d = deps or Deps()
    limit = MAX // len(SCRIPTS) - 200
    reports = [failure(script, d.run(cwd, script, d.env), limit) for script in SCRIPTS]
    return "\n\n".join(r for r in reports if r) or None


def main(deps: Deps | None = None) -> int:
    """Return the exit code: 2 for the first failing stop, else 0."""
    d = deps or Deps()
    event = d.read_json_stdin()
    if event.get("permission_mode") == "plan":
        return 0
    report = check(project_dir(event, env=d.env, realpath=d.realpath), d)
    if not report:
        return 0
    if event.get("stop_hook_active") is True:
        warning = f"Format and lint still fail; run `pnpm run lint`.\n{report}"
        d.stdout(dumps({"systemMessage": warning[:MAX]}))
        return 0
    d.stderr(f"{report}\nFix every error before finishing; the hook runs again when you stop. {FIX_THE_CAUSE}\n")
    return 2


def entry() -> int:
    """Error boundary: an unexpected error prints one stderr line and exits 1 (does not block)."""
    return run_main(main, label="stop (format-lint)", fail_code=1)


if __name__ == "__main__":
    sys.exit(entry())
