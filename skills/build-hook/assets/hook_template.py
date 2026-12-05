#!/usr/bin/env python3
"""Hook script skeleton: reads the event JSON from stdin, runs the steps in order, prints one JSON object.

Exit 0 = allow (one JSON line on stdout), 2 = block (only where the event allows it), 1 = the script crashed.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any, BinaryIO

# Steps to run, each {"name", "cmd", "args", "timeout" in seconds}; args is a list, never a shell string.
STEPS: list[dict[str, Any]] = []
# True: a failed step blocks the event (exit 2, only where the event allows it); False: it only warns.
BLOCK_ON_FAILURE = False
MAX_INPUT_BYTES = 1024 * 1024


def parse_input(text: str) -> dict[str, Any]:
    """Parsed stdin object; raises when the text is empty, invalid, or not a JSON object."""
    parsed = json.loads(text)
    if not isinstance(parsed, dict):
        raise TypeError("hook input is not a JSON object")
    return parsed


def require_field(data: dict[str, Any], path: str, expected: type) -> Any:
    """Value at a dotted path such as `tool_input.command`; raises naming the path when its type is not `expected`."""
    value: Any = data
    for key in path.split("."):
        value = value.get(key) if isinstance(value, dict) else None
    if not isinstance(value, expected) or (expected is not bool and isinstance(value, bool)):
        raise TypeError(f"hook input field {path} must be of type {expected.__name__}")
    return value


@dataclass
class Outcome:
    """Result of one step: `status` is None when the command did not run to completion."""

    status: int | None
    stdout: str = ""
    stderr: str = ""
    error: str = ""


def _spawn(command: Sequence[str], timeout: float) -> Outcome:
    exe = shutil.which(command[0]) or command[0]
    try:
        res = subprocess.run(
            [exe, *command[1:]], capture_output=True, text=True, encoding="utf-8", timeout=timeout, check=False
        )
    except (OSError, subprocess.TimeoutExpired) as err:
        return Outcome(None, error=str(err) or type(err).__name__)
    return Outcome(res.returncode, res.stdout or "", res.stderr or "")


def run_steps(
    steps: Sequence[dict[str, Any]], spawn: Callable[[Sequence[str], float], Outcome] = _spawn
) -> dict[str, Any]:
    """Run the steps one by one and stop at the first failure, naming it."""
    results: list[dict[str, Any]] = []
    for step in steps:
        run = spawn([step["cmd"], *step["args"]], step["timeout"])
        ok = run.status == 0 and not run.error
        detail = (run.stderr or run.stdout or run.error)[:300]
        results.append({"name": step["name"], "ok": ok, "detail": detail})
        if not ok:
            return {"ok": False, "failed": step["name"], "results": results}
    return {"ok": True, "failed": None, "results": results}


def read_all(stream: BinaryIO | None = None, max_bytes: int = MAX_INPUT_BYTES) -> str:
    """Read the whole stream as text; raises past `max_bytes` so a runaway input cannot exhaust memory."""
    source = stream if stream is not None else sys.stdin.buffer
    data = source.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ValueError(f"hook input exceeds {max_bytes} bytes")
    return data.decode("utf-8", errors="replace")


def _write_stdout(text: str) -> None:
    sys.stdout.write(text)


def _write_stderr(text: str) -> None:
    sys.stderr.write(text)


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    read_stdin: Callable[[], str] = read_all
    spawn: Callable[[Sequence[str], float], Outcome] = _spawn
    steps: list[dict[str, Any]] = field(default_factory=lambda: list(STEPS))
    block: bool = BLOCK_ON_FAILURE
    stdout: Callable[[str], None] = _write_stdout
    stderr: Callable[[str], None] = _write_stderr


def main(deps: Deps | None = None) -> int:
    """Return the exit code: 0 allow (one JSON line on stdout), 2 block."""
    d = deps or Deps()
    data = parse_input(d.read_stdin())
    event = require_field(data, "hook_event_name", str)
    result = run_steps(d.steps, d.spawn)
    if not result["ok"] and d.block:
        d.stderr(f"{event}: step {result['failed']} failed: {result['results'][-1]['detail']}\n")
        return 2
    count = len(result["results"])
    if result["ok"]:
        message = f"{event}: {count} {'step' if count == 1 else 'steps'} ok"
    else:
        message = f"{event}: step {result['failed']} failed"
    d.stdout(json.dumps({"systemMessage": message}, ensure_ascii=False, separators=(",", ":")) + "\n")
    return 0


def entry() -> int:
    """The one error boundary: an unexpected error prints one stderr line and exits 1 (non-blocking)."""
    try:
        return main()
    except Exception as err:
        print(f"hook: {str(err).splitlines()[0][:300] if str(err) else type(err).__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(entry())
