#!/usr/bin/env python3
"""Read-only host GET for delete-branches: `gh api` or `glab api` on a fixed read-only endpoint shape.

Checks the host kind and endpoint against fixed shapes, then runs `gh api <endpoint>` or `glab api <endpoint>`
with no method or field flag.
CLI: `host_get.py <github|gitlab> <endpoint>` prints the response body.
Exit 0 = ok, 1 = CLI failed, 2 = bad arguments (nothing runs).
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

LABEL = "host-get"
USAGE = "usage: host_get.py <github|gitlab> <endpoint> (a read-only endpoint this skill uses)"
ENDPOINTS = {
    "github": [
        re.compile(r"repos/[\w.-]+/[\w.-]+/branches\?protected=true", re.ASCII),
        re.compile(r"repos/[\w.-]+/[\w.-]+/rules/branches/[\w.~%+-]+", re.ASCII),
    ],
    "gitlab": [re.compile(r"projects/[\w.~%-]+/protected_branches", re.ASCII)],
}


def is_allowed(kind: str, endpoint: str) -> bool:
    """True when `kind` is a known host and `endpoint` matches one of its read-only shapes."""
    return (
        kind in ENDPOINTS
        and ".." not in endpoint
        and "." not in endpoint.split("?")[0].split("/")
        and not re.search(r"%2e", endpoint, re.IGNORECASE)
        and any(shape.fullmatch(endpoint) for shape in ENDPOINTS[kind])
    )


@dataclass
class Result:
    """Outcome of one CLI run."""

    status: int
    stdout: str
    stderr: str


def _run(cli: str, args: Sequence[str]) -> Result:
    res = subprocess.run(
        [shutil.which(cli) or cli, *args],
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

    run: Callable[[str, Sequence[str]], Result] = _run
    write: Callable[[str], None] = _write
    error: Callable[[str], None] = _error


class UsageError(Exception):
    """Raised by the argument parser instead of exiting."""


def _usage_error(message: str) -> NoReturn:
    raise UsageError(message)


def first_line(stderr: str, fallback: str) -> str:
    """The first non-blank stderr line, trimmed to 300 chars; `fallback` when there is none."""
    line = next((candidate for candidate in stderr.split("\n") if candidate.strip()), fallback)
    return line.strip()[:300]


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code. The GitHub branches listing and the GitLab listing add `--paginate`."""
    d = deps or Deps()
    parser = argparse.ArgumentParser(prog=LABEL, description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.error = _usage_error
    parser.add_argument("kind")
    parser.add_argument("endpoint")
    try:
        args = parser.parse_args(argv)
    except UsageError:
        d.error(USAGE)
        return 2
    if not is_allowed(args.kind, args.endpoint):
        d.error(USAGE)
        return 2
    cli_args = ["api", args.endpoint]
    if args.kind == "gitlab" or args.endpoint.endswith("/branches?protected=true"):
        cli_args.append("--paginate")
    res = d.run("gh" if args.kind == "github" else "glab", cli_args)
    if res.status != 0:
        d.error(first_line(res.stderr, f"{args.kind} CLI exited {res.status}"))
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
