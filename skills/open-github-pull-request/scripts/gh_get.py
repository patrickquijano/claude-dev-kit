#!/usr/bin/env python3
"""Read-only GitHub GET for open-github-pull-request: one contents endpoint through `gh api <endpoint>`.

Checks one endpoint against the contents shape, then runs `gh api <endpoint>`; no Accept header, so the response is
JSON. CLI: `gh_get.py <endpoint>` prints the response body.
Exit 0 = ok, 1 = gh failed, 2 = bad arguments (nothing runs).
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import NoReturn

LABEL = "gh-get"
CLI = "gh"
USAGE = "usage: gh_get.py <endpoint> (one read-only endpoint this skill uses)"
SHAPE = re.compile(r"repos/[A-Za-z0-9][A-Za-z0-9_-]*/[\w.-]+/contents/[\w@+./-]+\?ref=\w[\w/.+-]*", re.ASCII)


def is_allowed(endpoint: str) -> bool:
    """True when `endpoint` matches the read-only contents shape; a `..`, a `.` segment, or an encoded dot is not."""
    if not isinstance(endpoint, str) or re.search(r"%2e", endpoint, re.IGNORECASE):
        return False
    if ".." in endpoint or "." in endpoint.split("?")[0].split("/"):
        return False
    if re.search(r"/(?:/|\?|\Z)", endpoint):
        return False
    return bool(SHAPE.fullmatch(endpoint))


@dataclass
class Result:
    """Outcome of one CLI run."""

    status: int
    stdout: str
    stderr: str


def _run(args: Sequence[str]) -> Result:
    res = subprocess.run(
        [shutil.which(CLI) or CLI, *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
        check=False,
    )
    return Result(res.returncode, res.stdout or "", res.stderr or "")


def _write(text: str) -> None:
    sys.stdout.write(text)


def _error(text: str) -> None:
    print(text, file=sys.stderr)


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    run: Callable[[Sequence[str]], Result] = _run
    write: Callable[[str], None] = _write
    error: Callable[[str], None] = _error


def first_line(stderr: str, fallback: str) -> str:
    """The first non-blank stderr line, trimmed to 300 chars; `fallback` when there is none."""
    line = next((candidate for candidate in stderr.split("\n") if candidate.strip()), fallback)
    return line.strip()[:300]


class UsageError(Exception):
    """Raised by the argument parser instead of exiting."""


def _usage_error(message: str) -> NoReturn:
    raise UsageError(message)


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or Deps()
    parser = argparse.ArgumentParser(prog=LABEL, description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.error = _usage_error
    parser.add_argument("endpoint")
    try:
        args = parser.parse_args(argv)
    except UsageError:
        d.error(USAGE)
        return 2
    if not is_allowed(args.endpoint):
        d.error(USAGE)
        return 2
    res = d.run(["api", args.endpoint])
    if res.status != 0:
        d.error(first_line(res.stderr, f"gh exited {res.status}"))
        return 1
    d.write(res.stdout)
    return 0


def entry() -> int:
    """Error boundary: an unexpected error prints one stderr line and exits 1."""
    try:
        return main(sys.argv[1:])
    except Exception as err:
        print(f"{LABEL}: {str(err).splitlines()[0][:300] if str(err) else type(err).__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(entry())
