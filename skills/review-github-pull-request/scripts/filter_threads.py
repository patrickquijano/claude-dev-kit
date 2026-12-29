#!/usr/bin/env python3
"""Thread triage for review-github-pull-request: which own open threads to judge.

Reads one `review-threads` JSON file and prints JSON on stdout.
CLI: `filter --file <json> --author <login> --self <login> --head <sha> --marker <text>`.
Exit 0 = result, 1 = unreadable input, 2 = bad arguments.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, NoReturn

LABEL = "filter-threads"
PAGE = 100
# Gating severities: an own thread of one of these is judged. A question is judged once answered; a nit never is.
GATING = frozenset({"critical", "major", "minor"})
# A comment label (`issue (blocking, major):`, `question:`, `nitpick (non-blocking):`) or the older `[major]` prefix.
SEVERITY = re.compile(
    r"\s*(?:\[(critical|major|minor|nit|question)\]"
    r"|issue \(blocking, (critical|major|minor)\):"
    r"|(question|nitpick)(?: \((?:non-)?blocking\))?:)"
)


def _dig(value: Any, *keys: str) -> Any:
    """`value?.a?.b` of JSON data: None as soon as a level is missing or not an object."""
    for key in keys:
        if not isinstance(value, dict):
            return None
        value = value.get(key)
    return value


def _first(*values: Any) -> Any:
    """The first value that is not None (`a ?? b ?? c`); None when all are."""
    return next((v for v in values if v is not None), None)


def parse_severity(body: Any) -> str | None:
    """The severity a comment body starts with, or None when it has no valid prefix."""
    match = SEVERITY.match("" if body is None else str(body))
    severity = match.group(match.lastindex) if match and match.lastindex else None
    return "nit" if severity == "nitpick" else severity


def _read_file(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


def _error(text: str) -> None:
    print(text, file=sys.stderr)


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    read_file: Callable[[str], str] = _read_file
    log: Callable[[str], None] = print
    error: Callable[[str], None] = _error


class UsageError(Exception):
    """Raised by the argument parser instead of exiting."""


def _usage_error(message: str) -> NoReturn:
    raise UsageError(message)


def _parse(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog=LABEL, description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.error = _usage_error
    parser.add_argument("command", nargs="?")
    for flag in ("--file", "--author", "--self", "--head", "--marker"):
        parser.add_argument(flag, default=None)
    return parser.parse_args(argv)


USAGE = "usage: filter_threads.py filter --file <json> --author <login> --self <login> --head <sha> --marker <text>"
# A GitHub login: alphanumerics, hyphens, and underscores (EMU), with an optional `[bot]` suffix.
LOGIN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,38}(\[bot\])?")


def to_login(value: str) -> str:
    """`gh` reports a bot as `app/<name>`; GraphQL may report `<name>[bot]` or the bare `<name>`."""
    return re.sub(r"^app/(.+)\Z", r"\1[bot]", value)


def _bare(login: Any) -> str:
    return re.sub(r"\[bot\]\Z", "", re.sub(r"^app/", "", str(login).lower()))


def _is_bot(login: Any) -> bool:
    return bool(re.search(r"^app/|\[bot\]\Z", str(login), re.IGNORECASE))


def _same(login: Any, expected: Any) -> bool:
    """`login` is a GraphQL login, `expected` a given one.

    A plain `expected` matches only itself; a bot-form one also matches the bare and `[bot]` forms.
    """
    if not login or not expected:
        return False
    if _is_bot(expected):
        return _bare(login) == _bare(expected)
    return str(login).lower() == str(expected).lower()


def thread_nodes(data: Any) -> list[Any]:
    """Accept the raw GraphQL response or a bare `nodes` array."""
    if isinstance(data, list):
        return data
    nodes = _first(_dig(data, "data", "repository", "pullRequest", "reviewThreads", "nodes"), _dig(data, "nodes"))
    if not isinstance(nodes, list):
        raise ValueError("no reviewThreads nodes in the input")
    return nodes


def classify_threads(nodes: Sequence[Any], author: str, self_login: str, head: str, marker: str) -> dict[str, Any]:
    """Classify own threads only: opened by `self` with the marker.

    A resolved own gating thread is judged unless `self` resolved it. An open one is judged when the PR author spoke
    last (unless `self` is the PR author), the comment predates the head, it is outdated, or `self` answered an author
    reply. An open question is also judged once it has any reply, else it is unanswered; a resolved one is closed. A
    thread of an unknown shape raises ValueError.
    """
    judged: list[dict[str, Any]] = []
    unjudged: list[Any] = []
    unanswered: list[Any] = []
    unresolvable: list[Any] = []
    nongating: list[Any] = []
    ignored = 0
    for t in nodes:
        comments = _dig(t, "comments", "nodes")
        if not isinstance(comments, list) or "isResolved" not in t:
            raise ValueError("unknown review thread shape: need an object with isResolved and a comments.nodes list")
        resolved = bool(t["isResolved"])
        if resolved and _same(_dig(t, "resolvedBy", "login"), self_login):
            continue
        first = comments[0] if comments else None
        severity = parse_severity(_dig(first, "body"))
        has_marker = marker in str(_first(_dig(first, "body"), ""))
        if not _same(_dig(first, "author", "login"), self_login) or not has_marker or not severity:
            if not resolved:
                ignored += 1
            continue
        if severity == "nit" or (severity == "question" and resolved):
            if not resolved:
                nongating.append(t.get("id"))
            continue
        if not resolved and not t.get("viewerCanResolve"):
            unresolvable.append(t.get("id"))
            continue
        last_nodes = _dig(t, "lastComment", "nodes")
        last = last_nodes[0] if isinstance(last_nodes, list) and last_nodes else None
        if last is None:
            last = comments[-1] if comments else None
        last_login = _dig(last, "author", "login")
        author_replied_before = any(_same(_dig(c, "author", "login"), author) for c in comments[1:-1])
        author_last = not _same(author, self_login) and _same(last_login, author)
        is_judged = (
            resolved
            or author_last
            or (severity == "question" and len(comments) > 1)
            or bool(t.get("isOutdated"))
            or _first(_dig(last, "originalCommit", "oid"), head) != head
            or (_same(last_login, self_login) and author_replied_before)
        )
        if not is_judged:
            (unanswered if severity == "question" else unjudged).append(t.get("id"))
            continue
        judged.append(
            {
                "id": t.get("id"),
                "path": t.get("path"),
                "line": t.get("line"),
                "severity": severity,
                "authorLast": author_last,
            }
        )
    return {
        "judged": judged,
        "unjudged": unjudged,
        "unanswered": unanswered,
        "unresolvable": unresolvable,
        "nongating": nongating,
        "ignored": ignored,
        "truncated": len(nodes) >= PAGE,
    }


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or Deps()
    try:
        args = _parse(argv)
    except UsageError:
        d.error(USAGE)
        return 2
    if args.command != "filter" or not (args.file and args.author and args.self and args.head and args.marker):
        d.error(USAGE)
        return 2
    author, self_login = to_login(args.author), to_login(args.self)
    if not all(LOGIN.fullmatch(login) for login in (author, self_login)):
        d.error("filter-threads: --author and --self must be GitHub logins")
        return 2
    nodes = thread_nodes(json.loads(d.read_file(args.file)))
    result = classify_threads(nodes, author, self_login, args.head, args.marker)
    d.log(json.dumps({"ok": True, **result}, separators=(",", ":"), ensure_ascii=False))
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
