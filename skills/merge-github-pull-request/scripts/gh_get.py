#!/usr/bin/env python3
"""Read-only GitHub GET for merge-github-pull-request: checks an endpoint and jq filter against fixed pairs.

CLI: `gh_get.py <endpoint> [--jq <expr>]` or `gh_get.py graphql review-threads <owner> <repo> <n>` prints the response.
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
USAGE = (
    "usage: gh_get.py <endpoint> [--jq <expr>] | graphql review-threads <owner> <repo> <n>"
    " (read-only requests this skill uses)"
)
OWNER = r"[A-Za-z0-9][A-Za-z0-9_-]*"
REPO = r"[\w.-]+"
REF = r"\w[\w/.+-]*"
OWNER_LISTS = r"(?:\.github/CODEOWNERS|CODEOWNERS|docs/CODEOWNERS|docs/review-owners\.md)"
RULE_FILES = r"(?:CLAUDE\.md|\.claude/CLAUDE\.md|AGENTS\.md|\.claude/rules/[\w-]+\.md)"
CHANGED_PATHS_JQ = ".[] | .filename, (.previous_filename // empty)"
RAW = ("-H", "Accept: application/vnd.github.raw")
# Each shape allows one endpoint form with exactly one jq filter (None = no `--jq`) and adds its own fixed flags.
SHAPES: list[tuple[re.Pattern[str], str | None, tuple[str, ...]]] = [
    (re.compile(r"user", re.ASCII), ".login", ()),
    (re.compile(rf"repos/{OWNER}/{REPO}/rules/branches/{REF}", re.ASCII), None, ()),
    (re.compile(rf"repos/{OWNER}/{REPO}/commits/[0-9a-fA-F]{{7,40}}", re.ASCII), ".parents | length", ()),
    (re.compile(rf"repos/{OWNER}/{REPO}/branches/{REF}", re.ASCII), None, ()),
    (
        re.compile(rf"repos/{OWNER}/{REPO}/pulls/[1-9][0-9]{{0,9}}/files\?per_page=100", re.ASCII),
        CHANGED_PATHS_JQ,
        ("--paginate",),
    ),
    (
        re.compile(rf"repos/{OWNER}/{REPO}/contents/(?:{OWNER_LISTS}|{RULE_FILES})\?ref=[0-9a-f]{{40}}", re.ASCII),
        None,
        RAW,
    ),
]
NUMBER = r"[1-9][0-9]{0,9}"
# Fixed read-only query: the caller supplies only the owner, repo, and number.
THREADS_QUERY = (
    "query($o:String!,$r:String!,$n:Int!){repository(owner:$o,name:$r){pullRequest(number:$n)"
    "{reviewThreads(first:100){pageInfo{hasNextPage} nodes{isResolved isOutdated path line "
    "firstComment: comments(first:1){nodes{author{login} body url}} "
    "lastComment: comments(last:1){nodes{author{login}}}}}}}}"
)
ENCODED_DOT = re.compile(r"%2e", re.IGNORECASE)
EMPTY_SEGMENT = re.compile(r"/(?:/|\Z)")


def flags_of(endpoint: object, jq: str | None = None) -> tuple[str, ...] | None:
    """The fixed flags of the read-only pair `endpoint` with `jq` (None = none), or None when it is not one.

    A `..`, a `.` segment, or an encoded dot is rejected.
    """
    if not isinstance(endpoint, str) or ENCODED_DOT.search(endpoint) or ".." in endpoint:
        return None
    if "." in endpoint.split("/") or EMPTY_SEGMENT.search(endpoint):
        return None
    return next((flags for shape, shape_jq, flags in SHAPES if shape.fullmatch(endpoint) and shape_jq == jq), None)


def is_allowed(endpoint: object, jq: str | None = None) -> bool:
    """True when `endpoint` with `jq` (None = none) is one of the read-only pairs."""
    return flags_of(endpoint, jq) is not None


def threads_args(args: Sequence[str]) -> list[str] | None:
    """`gh api graphql` arguments for `review-threads <owner> <repo> <n>`, or None when a value is invalid."""
    if len(args) != 4 or args[0] != "review-threads":
        return None
    _, owner, repo, n = args
    if not re.fullmatch(OWNER, owner) or not re.fullmatch(REPO, repo, re.ASCII) or repo in (".", ".."):
        return None
    if not re.fullmatch(NUMBER, n):
        return None
    return ["api", "graphql", "-f", f"query={THREADS_QUERY}", "-f", f"o={owner}", "-f", f"r={repo}", "-F", f"n={n}"]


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
    if argv and argv[0] == "graphql":
        command = threads_args(argv[1:])
        if command is None:
            d.error(USAGE)
            return 2
        return _request(command, d)
    try:
        args = _parser().parse_args(argv)
    except _UsageError:
        d.error(USAGE)
        return 2
    flags = flags_of(args.endpoint, args.jq)
    if flags is None:
        d.error(USAGE)
        return 2
    command = ["api", args.endpoint, *flags]
    if args.jq is not None:
        command += ["--jq", args.jq]
    return _request(command, d)


def _request(command: list[str], d: Deps) -> int:
    """Run one checked `gh` command; print its body or its first error line."""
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
