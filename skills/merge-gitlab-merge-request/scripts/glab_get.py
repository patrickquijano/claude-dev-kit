#!/usr/bin/env python3
"""Read-only GitLab GET for merge-gitlab-merge-request: checks host and endpoint against fixed shapes, then `glab api`.

CLI: `glab_get.py <host> <endpoint>` prints the response body; `glab_get.py <host> --pages <list endpoint with
per_page=100>` joins every page into one JSON array.
Exit 0 = ok, 1 = glab failed or the list is truncated, 2 = bad arguments (nothing runs).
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
USAGE = "usage: glab_get.py <host> [--pages] <endpoint> (a read-only endpoint this skill uses)"
MR = r"projects/[\w.~%-]+/merge_requests/[0-9]+"
OWNER_LISTS = r"(?:CODEOWNERS|docs%2FCODEOWNERS|\.gitlab%2FCODEOWNERS|docs%2Freview-owners\.md)"
HOST = re.compile(r"[A-Za-z0-9.:-]+", re.ASCII)
RULE_FILES = r"(?:CLAUDE\.md|\.claude%2FCLAUDE\.md|AGENTS\.md|\.claude%2Frules%2F[\w-]+\.md)"
ENDPOINTS = [
    re.compile(r"projects/[\w.~%-]+", re.ASCII),
    re.compile(r"projects/[\w.~%-]+/repository/commits/[0-9a-f]{7,64}", re.ASCII),
    re.compile(r"projects/[\w.~%-]+/repository/branches/[\w.~%-]+", re.ASCII),
    re.compile(rf"{MR}/(?:approvals|approval_state|versions)", re.ASCII),
    re.compile(
        rf"projects/[\w.~%-]+/repository/files/(?:{OWNER_LISTS}|{RULE_FILES})/raw\?ref=[0-9a-f]{{40,64}}", re.ASCII
    ),
]
PAGED = [re.compile(rf"{MR}/(?:discussions|diffs)\?per_page=100", re.ASCII)]
PAGE_SIZE = 100
MAX_PAGES = 20


def is_allowed(host: str, endpoint: str, paged: bool = False) -> bool:
    """True when `host` is a plain hostname and `endpoint` matches a read-only shape (`paged`: a list shape)."""
    return bool(
        HOST.fullmatch(host)
        and not host.startswith("-")
        and ".." not in endpoint
        and any(shape.fullmatch(endpoint) for shape in (PAGED if paged else ENDPOINTS))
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
    parser.add_argument("--pages", action="store_true")
    return parser


def _get(host: str, endpoint: str, d: Deps) -> str | None:
    """The response body, or None after printing the first error line."""
    res = d.run(["api", "--hostname", host, endpoint])
    if res.status != 0:
        first = next((line for line in res.stderr.split("\n") if line.strip()), f"glab exited {res.status}")
        d.error(first.strip()[:300])
        return None
    return res.stdout


def _get_pages(host: str, endpoint: str, d: Deps) -> str | None:
    """Every page joined into one JSON array, or None on an error or when the list is still full after MAX_PAGES."""
    everything: list[object] = []
    for page in range(1, MAX_PAGES + 1):
        body = _get(host, f"{endpoint}&page={page}", d)
        if body is None:
            return None
        items = json.loads(body)
        if not isinstance(items, list):
            raise ValueError(f"page {page} is not a JSON array")
        everything.extend(items)
        if len(items) < PAGE_SIZE:
            return json.dumps(everything, separators=(",", ":"), ensure_ascii=False)
    d.error(f"truncated: more than {MAX_PAGES * PAGE_SIZE} entries")
    return None


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or Deps()
    try:
        args = _parser().parse_args(argv)
    except _UsageError:
        d.error(USAGE)
        return 2
    if not is_allowed(args.host, args.endpoint, args.pages):
        d.error(USAGE)
        return 2
    body = (_get_pages if args.pages else _get)(args.host, args.endpoint, d)
    if body is None:
        return 1
    d.write(body)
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
