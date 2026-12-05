#!/usr/bin/env python3
"""Read-only GitLab GET for open-gitlab-merge-request: a fixed host and endpoint allowlist.

Checks the host and endpoint against fixed shapes, then runs `glab api --hostname <host> <endpoint>`.
CLI: `glab_get.py <host> <endpoint>` prints the response body.
Exit 0 = ok, 1 = glab failed, 2 = bad arguments.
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

LABEL = "glab-get"
CLI = "glab"
USAGE = "usage: glab_get.py <host> <endpoint> (a read-only endpoint this skill uses)"
HOST = re.compile(r"[A-Za-z0-9.:-]+")
ENDPOINTS = [
    re.compile(r"projects/[\w.~%-]+/merge_requests/[0-9]+/diffs", re.ASCII),
    re.compile(r"projects/[\w.~%-]+/repository/tree\?[\w.~%=&/-]+", re.ASCII),
    re.compile(r"projects/[\w.~%-]+/repository/files/[\w.~%-]+/raw\?ref=[\w.~%/-]+", re.ASCII),
]


def is_allowed(host: str, endpoint: str) -> bool:
    """True when `host` is a plain hostname and `endpoint` matches one of the read-only shapes."""
    return (
        bool(HOST.fullmatch(host))
        and not host.startswith("-")
        and ".." not in endpoint
        and any(shape.fullmatch(endpoint) for shape in ENDPOINTS)
    )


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
    parser.add_argument("host")
    parser.add_argument("endpoint")
    try:
        args = parser.parse_args(argv)
    except UsageError:
        d.error(USAGE)
        return 2
    if not is_allowed(args.host, args.endpoint):
        d.error(USAGE)
        return 2
    res = d.run(["api", "--hostname", args.host, args.endpoint])
    if res.status != 0:
        d.error(first_line(res.stderr, f"glab exited {res.status}"))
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
