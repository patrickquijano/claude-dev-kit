#!/usr/bin/env python3
"""Read-only GitHub GET for address-github-pull-request-review: one fixed endpoint or a fixed GraphQL query.

Checks one endpoint against fixed shapes, then runs `gh api <endpoint>`.
CLI: `gh_get.py <endpoint>` or `gh_get.py graphql <query-name> <owner> <repo> <n> [<cursor>]` prints the response body.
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
from types import MappingProxyType
from typing import NoReturn

LABEL = "gh-get"
CLI = "gh"
USAGE = "usage: gh_get.py <endpoint> | graphql <pr-files|review-threads> <owner> <repo> <n> [<cursor>] (read-only only)"
OWNER_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")
REPO_RE = re.compile(r"[\w.-]+", re.ASCII)
NUMBER_RE = re.compile(r"[1-9][0-9]{0,9}")
CURSOR_RE = re.compile(r"[A-Za-z0-9+/=_-]{1,200}")

# Fixed read-only GraphQL queries by name; every one is a `query`, so a mutation cannot be sent.
QUERIES = MappingProxyType(
    {
        "pr-files": (
            "query($o:String!,$r:String!,$n:Int!,$c:String){repository(owner:$o,name:$r){pullRequest(number:$n)"
            "{files(first:100,after:$c){pageInfo{hasNextPage endCursor} nodes{path}}}}}"
        ),
        "review-threads": (
            "query($o:String!,$r:String!,$n:Int!,$c:String){repository(owner:$o,name:$r){pullRequest(number:$n)"
            "{reviewThreads(first:100,after:$c){pageInfo{hasNextPage endCursor} nodes{id isResolved isOutdated path "
            "line comments(first:20){pageInfo{hasNextPage} nodes{databaseId author{login} authorAssociation body url "
            "createdAt}} lastComment: comments(last:1){nodes{databaseId author{login} authorAssociation body url "
            "createdAt}}}}}}}"
        ),
    }
)


def is_allowed(endpoint: str) -> bool:
    """True when `endpoint` is the one read-only endpoint, `user`."""
    return endpoint == "user"


def graphql_args(args: Sequence[str]) -> list[str] | None:
    """The `gh` argv for `<query-name> <owner> <repo> <n> [<cursor>]`, or None when any input is invalid."""
    if len(args) < 4 or len(args) > 5:
        return None
    name, owner, repo, n = args[:4]
    cursor = args[4] if len(args) == 5 else None
    if name not in QUERIES:
        return None
    if (
        not OWNER_RE.fullmatch(owner)
        or not REPO_RE.fullmatch(repo)
        or repo in (".", "..")
        or not NUMBER_RE.fullmatch(n)
    ):
        return None
    if cursor is not None and not CURSOR_RE.fullmatch(cursor):
        return None
    argv = ["api", "graphql", "-f", f"query={QUERIES[name]}", "-f", f"o={owner}", "-f", f"r={repo}", "-F", f"n={n}"]
    if cursor is not None:
        argv.extend(["-f", f"c={cursor}"])
    return argv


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
    parser.add_argument("args", nargs="*")
    try:
        args = parser.parse_args(argv).args
    except UsageError:
        d.error(USAGE)
        return 2
    gh_args = None
    if args and args[0] == "graphql":
        gh_args = graphql_args(args[1:])
    elif len(args) == 1 and is_allowed(args[0]):
        gh_args = ["api", args[0]]
    if not gh_args:
        d.error(USAGE)
        return 2
    res = d.run(gh_args)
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
