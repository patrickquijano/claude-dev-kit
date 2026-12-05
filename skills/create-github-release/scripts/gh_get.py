#!/usr/bin/env python3
"""Read-only GitHub GET for create-github-release: checks one endpoint against fixed shapes, then runs `gh api`.

No Accept header, so every response is JSON.
CLI: `gh_get.py <endpoint>` prints the response body.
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
USAGE = "usage: gh_get.py <endpoint> (one read-only endpoint this skill uses)"
REPO = r"repos/[A-Za-z0-9][A-Za-z0-9_-]*/[\w.-]+"
SHAPES = [
    re.compile(rf"{REPO}/compare/\w[\w/.+-]*\.\.\.\w[\w/.+-]*", re.ASCII),
    re.compile(rf"{REPO}/contents/[\w@+./-]+\?ref=\w[\w/.-]*", re.ASCII),
    re.compile(rf"{REPO}/immutable-releases", re.ASCII),
    re.compile(rf"{REPO}/releases/tags/\w[\w/.+-]*", re.ASCII),
    re.compile(rf"{REPO}/releases/\d+", re.ASCII),
    re.compile(rf"{REPO}/releases\?per_page=\d+", re.ASCII),
]
COMPARE_DOTS = re.compile(r"(?<!\.)\.{3}(?!\.)")
ENCODED_DOT = re.compile(r"%2e", re.IGNORECASE)
EMPTY_SEGMENT = re.compile(r"/(?:/|\?|\Z)")


def is_allowed(endpoint: object) -> bool:
    """True when `endpoint` matches a read-only shape.

    A `..` (outside the one `...` of compare), a `.` segment, or an encoded dot is rejected.
    """
    if not isinstance(endpoint, str) or ENCODED_DOT.search(endpoint):
        return False
    if ".." in COMPARE_DOTS.sub("/", endpoint, count=1):
        return False
    if "." in endpoint.split("?")[0].split("/") or EMPTY_SEGMENT.search(endpoint):
        return False
    return any(shape.fullmatch(endpoint) for shape in SHAPES)


@dataclass
class Result:
    """Outcome of one `gh` run."""

    status: int
    stdout: str
    stderr: str


def _run(args: Sequence[str]) -> Result:
    exe = shutil.which("gh") or "gh"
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
    if not is_allowed(args.endpoint):
        d.error(USAGE)
        return 2
    res = d.run(["api", args.endpoint])
    if res.status != 0:
        first = next((line for line in res.stderr.split("\n") if line.strip()), f"gh exited {res.status}")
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
