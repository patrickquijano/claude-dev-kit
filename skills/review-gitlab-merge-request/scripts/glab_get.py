#!/usr/bin/env python3
"""Read-only GitLab GET for review-gitlab-merge-request: a fixed host and endpoint allowlist.

Checks the host and endpoint against fixed shapes, then runs `glab api --hostname <host> <endpoint>`.
CLI: `glab_get.py <host> <endpoint>` prints the response body; `glab_get.py <host> --pages <discussions endpoint with
per_page=100>` joins every page into one JSON array.
Exit 0 = ok, 1 = glab failed or the list is truncated, 2 = bad arguments.
"""

from __future__ import annotations

import argparse
import json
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
PAGED_USAGE = "usage: glab_get.py <host> --pages <projects/<enc>/merge_requests/<iid>/discussions?per_page=100>"
HOST = re.compile(r"[A-Za-z0-9.:-]+")
ENDPOINTS = [
    re.compile(r"user"),
    re.compile(r"projects/[\w.~%-]+/merge_requests/[0-9]+/closes_issues", re.ASCII),
    re.compile(r"projects/[\w.~%-]+/merge_requests/[0-9]+/discussions\?per_page=[0-9]+&page=[0-9]+", re.ASCII),
    re.compile(r"projects/[\w.~%-]+/merge_requests/[0-9]+/approvals", re.ASCII),
    re.compile(r"projects/[\w.~%-]+/repository/compare\?from=[0-9a-f]{40}&to=[0-9a-f]{40}", re.ASCII),
    re.compile(r"projects/[\w.~%-]+/repository/tree\?[\w.~%=&/-]+", re.ASCII),
    re.compile(r"projects/[\w.~%-]+/repository/files/[\w.~%-]+/raw\?ref=[\w.~%/-]+", re.ASCII),
]
PAGED = re.compile(r"projects/[\w.~%-]+/merge_requests/[0-9]+/discussions\?per_page=100", re.ASCII)
PAGE_SIZE = 100
MAX_PAGES = 20


def is_allowed(host: str, endpoint: str) -> bool:
    """True when `host` is a plain hostname and `endpoint` matches one of the read-only shapes."""
    return (
        bool(HOST.fullmatch(host))
        and not host.startswith("-")
        and ".." not in endpoint
        and any(shape.fullmatch(endpoint) for shape in ENDPOINTS)
    )


def is_paged_allowed(host: str, endpoint: str) -> bool:
    """True when `host` is a plain hostname and `endpoint` is the discussions list with `per_page=100` and no `page`."""
    return bool(HOST.fullmatch(host)) and not host.startswith("-") and bool(PAGED.fullmatch(endpoint))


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


def _main_paged(host: str, endpoint: str, d: Deps) -> int:
    """Read page 1, 2, ... until a page holds fewer than 100 entries and print the joined array.

    Still full after MAX_PAGES: exit 1 and no output, so a partial list is never used as complete.
    """
    if not is_paged_allowed(host, endpoint):
        d.error(PAGED_USAGE)
        return 2
    everything: list[object] = []
    for page in range(1, MAX_PAGES + 1):
        res = d.run(["api", "--hostname", host, f"{endpoint}&page={page}"])
        if res.status != 0:
            d.error(first_line(res.stderr, f"glab exited {res.status}"))
            return 1
        items = json.loads(res.stdout)
        if not isinstance(items, list):
            raise ValueError(f"page {page} is not a JSON array")
        everything.extend(items)
        if len(items) < PAGE_SIZE:
            d.write(json.dumps(everything, separators=(",", ":"), ensure_ascii=False))
            return 0
    d.error(f"truncated: more than {MAX_PAGES * PAGE_SIZE} discussions")
    return 1


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or Deps()
    parser = argparse.ArgumentParser(prog=LABEL, description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.error = _usage_error
    parser.add_argument("host")
    parser.add_argument("endpoint")
    parser.add_argument("--pages", action="store_true")
    try:
        args = parser.parse_args(argv)
    except UsageError:
        d.error(USAGE)
        return 2
    if args.pages:
        return _main_paged(args.host, args.endpoint, d)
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
