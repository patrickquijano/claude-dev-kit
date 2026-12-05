#!/usr/bin/env python3
"""SubagentStop hook: block a `cdk:plan-implementer` until its report carries passing `Proof:` exit codes.

Reads the hook event JSON object on stdin; prints a block decision, or nothing when the report is acceptable.
`stop_hook_active` means the agent already continued once from this block, so it is let go instead of looping.
Exit 0; 1 with a `cdk subagent-stop:` stderr line on error.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))

from hook_io import dumps, read_json_stdin, read_stdin, run_main, write_stdout
from subagent_report import problems


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    read_stdin: Callable[[], str] = read_stdin
    write: Callable[[str], None] = write_stdout


def main(deps: Deps | None = None) -> int:
    """Print a block decision when the report has problems; return 0."""
    d = deps or Deps()
    event = read_json_stdin(d.read_stdin)
    if event.get("stop_hook_active") is True:
        return 0
    report = event.get("last_assistant_message")
    if not isinstance(report, str):
        return 0
    found = problems(report)
    if not found:
        return 0
    reason = (
        f"Proof gate: {'; '.join(found)}. "
        "Fix it in the planned files, run the scoped checks, and return the full report."
    )
    d.write(dumps({"decision": "block", "reason": reason}))
    return 0


def entry() -> int:
    """Error boundary: an unexpected error prints one `cdk subagent-stop:` stderr line and exits 1."""
    return run_main(main, label="subagent-stop")


if __name__ == "__main__":
    sys.exit(entry())
