#!/usr/bin/env python3
"""Read-only GitHub GET for merge-github-pull-request: checks an endpoint and jq filter against fixed pairs.

CLI: `gh_get.py <endpoint> [--jq <expr>]` prints the response.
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
USAGE = "usage: gh_get.py <endpoint> [--jq <expr>] (one read-only endpoint and filter this skill uses)"
OWNER = r"[A-Za-z0-9][A-Za-z0-9_-]*"
REPO = r"[\w.-]+"
REF = r"\w[\w/.+-]*"
# Each shape allows one endpoint form with exactly one jq filter (None = no `--jq`).
SHAPES: list[tuple[re.Pattern[str], str | None]] = [
    (re.compile(r"user", re.ASCII), ".login"),
    (re.compile(rf"repos/{OWNER}/{REPO}/rules/branches/{REF}", re.ASCII), None),
    (re.compile(rf"repos/{OWNER}/{REPO}/commits/[0-9a-fA-F]{{7,40}}", re.ASCII), ".parents | length"),
    (re.compile(rf"repos/{OWNER}/{REPO}/branches/{REF}", re.ASCII), None),
]
ENCODED_DOT = re.compile(r"%2e", re.IGNORECASE)
EMPTY_SEGMENT = re.compile(r"/(?:/|\Z)")


def is_allowed(endpoint: object, jq: str | None = None) -> bool:
    """True when `endpoint` with `jq` (None = none) is one of the read-only pairs.

    A `..`, a `.` segment, or an encoded dot is rejected.
    """
    if not isinstance(endpoint, str) or ENCODED_DOT.search(endpoint) or ".." in endpoint:
        return False
    if "." in endpoint.split("/") or EMPTY_SEGMENT.search(endpoint):
        return False
    return any(shape.fullmatch(endpoint) and shape_jq == jq for shape, shape_jq in SHAPES)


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
    parser.add_argument("--jq", default=None)
    return parser


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or Deps()
    try:
        args = _parser().parse_args(argv)
    except _UsageError:
        d.error(USAGE)
        return 2
    if not is_allowed(args.endpoint, args.jq):
        d.error(USAGE)
        return 2
    command = ["api", args.endpoint]
    if args.jq is not None:
        command += ["--jq", args.jq]
    res = d.run(command)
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
