#!/usr/bin/env python3
"""Classify a failed release step and pick its handler: retry up to 2 times per class, then escalate with a diagnosis.

CLI: `failure_handlers.py <attempts | root> <command>` with the failure output on stdin prints
`{class, action, handler, delayMs, diagnosis}`; exit 0. An absolute `root` reads the attempts of the classified failure
from `.release/state.json` and records each `retry` there; an integer is the attempts so far. Exit 2 = usage.
"""

from __future__ import annotations

import math
import os
import re
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "hooks" / "scripts" / "lib"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from hook_io import dumps, read_stdin, run_main, write_stdout
from release_state import empty_state, load_state, save_state

RETRY_CAP = 2
BACKOFF_MS = 2000
NETWORK = re.compile(
    r"ECONNRESET|ETIMEDOUT|ENOTFOUND|EAI_AGAIN|socket hang up|Could not resolve host|rate limit|HTTP 5[0-9]{2}", re.I
)
FAILING = re.compile(r"\bfail(?:ed|ing|ure|s)?\b|^not ok\b|^# fail [1-9]|^\s*[X✗✖]\s|\berror\b", re.I)
CODEQL = re.compile(r"code.?scanning|codeql", re.I)
LINT = re.compile(r"\b(lint|format|eslint|prettier|ruff|markdownlint|yamllint|yamlfmt)\b", re.I)
TEST = re.compile(r"\b(test|pytest|node --test)\b|^not ok\b|^# fail [1-9]", re.I | re.M)

# Handler per class: what the model does before the rerun; `commands` are exact, `rerun` is the check to repeat.
HANDLERS: dict[str, dict[str, Any]] = {
    "test": {
        "steps": (
            "decide whether the test is stale (the change is intended) or a regression; fix the code or re-point the "
            "test, never weaken it; then commit through `cdk:commit-changes` and push through `cdk:push-commits` "
            "so the PR head changes"
        ),
        "commands": [],
        "rerun": "npm test",
    },
    "lint": {
        "steps": (
            "apply the formatter and eslint autofix, review the diff, then commit through `cdk:commit-changes` "
            "and push through `cdk:push-commits` so the PR head changes"
        ),
        "commands": ["npm run format", "npx eslint . --fix"],
        "rerun": "npm run lint",
    },
    "codeql": {
        "steps": "read the alerts (read-only), spawn a fix agent for each open alert on this branch, commit, re-push",
        "commands": ["gh api repos/{owner}/{repo}/code-scanning/alerts?ref={branch}&state=open"],
        "rerun": "gh pr checks",
    },
    "network": {
        "steps": "wait out the backoff and repeat the same call unchanged",
        "commands": [],
        "rerun": "the failed command",
    },
}


def classify(failure: Mapping[str, str] | None = None) -> str:
    """Return the failure class (`network`, `codeql`, `lint`, `test`, or `unknown`) from the command and its output.

    Only the failing lines of the output count, so a passing `CodeQL` or `Lint` row in `gh pr checks` never matches;
    output with no failing line is read whole.
    """
    command = (failure or {}).get("command", "")
    output = str((failure or {}).get("output", ""))
    if NETWORK.search(output):
        return "network"
    lines = output.split("\n")
    failing = [line for line in lines if FAILING.search(line)]
    text = "\n".join(failing or lines)
    if CODEQL.search(command) or CODEQL.search(text):
        return "codeql"
    if LINT.search(command):
        return "lint"
    if TEST.search(command):
        return "test"
    if LINT.search(text):
        return "lint"
    if TEST.search(text):
        return "test"
    return "unknown"


def first_line(output: str) -> str:
    """First non-empty output line, capped at 200 characters, for the escalation diagnosis."""
    return next((line.strip()[:200] for line in str(output).split("\n") if line.strip()), "no output")


def delay_for(cls: str, attempts: int) -> int:
    """Backoff in ms for the nth retry (0-based): doubles from BACKOFF_MS, only for the network class."""
    return BACKOFF_MS * 2**attempts if cls == "network" else 0


def decide(failure: Mapping[str, str], attempts: int) -> dict[str, Any]:
    """Decide retry or escalate for a failure after `attempts` earlier handler runs of the same class."""
    if not isinstance(attempts, int) or isinstance(attempts, bool) or attempts < 0:
        raise ValueError("attempts must be a non-negative integer")
    cls = classify(failure)
    if cls == "unknown" or attempts >= RETRY_CAP:
        diagnosis = f"{cls} failure after {attempts} handler attempt(s): {first_line(failure.get('output', ''))}"
        return {"class": cls, "action": "escalate", "handler": None, "delayMs": 0, "diagnosis": diagnosis}
    return {
        "class": cls,
        "action": "retry",
        "handler": HANDLERS[cls],
        "delayMs": delay_for(cls, attempts),
        "diagnosis": None,
    }


def record_attempt(failures: Mapping[str, int], cls: str) -> dict[str, int]:
    """Return a new `failures` counter with one more attempt for `cls`; the CLI saves it in the state file."""
    return {**failures, cls: failures.get(cls, 0) + 1}


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    read_stdin: Callable[[], str] = read_stdin
    stdout: Callable[[str], None] = write_stdout
    load: Callable[[str], dict[str, Any]] = load_state
    save: Callable[[str, dict[str, Any]], None] = save_state


def _attempts(text: str) -> int:
    try:
        value = float(text)
    except ValueError:
        value = math.nan
    if not math.isfinite(value) or not value.is_integer():
        raise ValueError("attempts must be a non-negative integer")
    return int(value)


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """Print the decision for the failure on stdin and return the exit code."""
    d = deps or Deps()
    if not argv or len(argv) < 2:
        return 2
    first, command = argv[0], argv[1:]
    failure = {"command": " ".join(command), "output": d.read_stdin()}
    if not os.path.isabs(first):
        d.stdout(dumps(decide(failure, _attempts(first))) + "\n")
        return 0
    base = d.load(first)["state"] or empty_state()
    cls = classify(failure)
    decision = decide(failure, base["failures"].get(cls, 0))
    if decision["action"] == "retry":
        d.save(first, {**base, "failures": record_attempt(base["failures"], cls)})
    d.stdout(dumps(decision) + "\n")
    return 0


def entry() -> int:
    """Error boundary: an unexpected error prints one `cdk failure-handlers:` stderr line and exits 1."""
    return run_main(lambda: main(sys.argv[1:]), label="failure-handlers")


if __name__ == "__main__":
    sys.exit(entry())
