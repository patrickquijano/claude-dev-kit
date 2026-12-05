#!/usr/bin/env python3
"""Read-only GitLab GET for merge-gitlab-merge-request: checks host and endpoint against fixed shapes, then `glab api`.

CLI: `glab_get.py <host> <endpoint>` prints the response body.
Exit 0 = ok, 1 = glab failed, 2 = bad arguments (nothing runs).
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
USAGE = "usage: glab_get.py <host> <endpoint> (a read-only endpoint this skill uses)"
HOST = re.compile(r"[A-Za-z0-9.:-]+", re.ASCII)
ENDPOINTS = [
    re.compile(r"projects/[\w.~%-]+", re.ASCII),
    re.compile(r"projects/[\w.~%-]+/merge_requests/\d+/approvals", re.ASCII),
    re.compile(r"projects/[\w.~%-]+/repository/commits/[0-9a-f]{7,64}", re.ASCII),
    re.compile(r"projects/[\w.~%-]+/repository/branches/[\w.~%-]+", re.ASCII),
]


def is_allowed(host: str, endpoint: str) -> bool:
    """True when `host` is a plain hostname and `endpoint` matches a read-only shape."""
    return bool(
        HOST.fullmatch(host)
        and not host.startswith("-")
        and ".." not in endpoint
        and any(shape.fullmatch(endpoint) for shape in ENDPOINTS)
    )


@dataclass
class Result:
    """Outcome of one `glab` run."""

    status: int
    stdout: str
    stderr: str


def _run(args: Sequence[str]) -> Result:
    exe = shutil.which("glab") or "glab"
    res = subprocess.run([exe, *args], capture_output=True, text=True, encoding="utf-8", timeout=60, check=False)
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


class _UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise _UsageError(message)


def _parser() -> argparse.ArgumentParser:
    parser = _Parser(prog=LABEL, add_help=False, allow_abbrev=False)
    parser.add_argument("host")
    parser.add_argument("endpoint")
    return parser


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or Deps()
    try:
        args = _parser().parse_args(argv)
    except _UsageError:
        d.error(USAGE)
        return 2
    if not is_allowed(args.host, args.endpoint):
        d.error(USAGE)
        return 2
    res = d.run(["api", "--hostname", args.host, args.endpoint])
    if res.status != 0:
        first = next((line for line in res.stderr.split("\n") if line.strip()), f"glab exited {res.status}")
        d.error(first.strip()[:300])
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
