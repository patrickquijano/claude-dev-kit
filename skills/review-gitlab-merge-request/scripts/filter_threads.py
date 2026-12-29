#!/usr/bin/env python3
"""Thread triage for review-gitlab-merge-request: which own open threads to judge.

Reads one discussions JSON file (REST array or MCP response) and prints JSON on stdout.
CLI: `filter --file <json> --author <username> --self <username> --head <sha> --marker <text>`.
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
    """The severity a note body starts with, or None when it has no valid prefix."""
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


USAGE = (
    "usage: filter_threads.py filter --file <json> --author <username> --self <username> --head <sha> --marker <text>"
)
AUTHOR = re.compile(r"[A-Za-z0-9_][A-Za-z0-9._-]{0,254}")


def _same(a: Any, b: Any) -> bool:
    return bool(a) and bool(b) and str(a).lower() == str(b).lower()


def _notes(discussion: Any) -> list[Any]:
    value = discussion.get("notes") if isinstance(discussion, dict) else None
    notes = value if isinstance(value, list) else _dig(value, "nodes")
    if not isinstance(notes, list):
        raise ValueError("unknown discussion shape: need an object with a notes list or a notes.nodes list")
    return notes


def discussion_nodes(data: Any) -> list[Any]:
    """Accept the REST discussions array, the MCP merge request response, or a bare `nodes` object."""
    if isinstance(data, list):
        return data
    found = _first(_dig(data, "discussions"), _dig(data, "nodes"))
    nodes = found if isinstance(found, list) else _dig(found, "nodes")
    if not isinstance(nodes, list):
        raise ValueError("no discussions in the input")
    return nodes


def note_head(note: Any) -> str | None:
    """The head SHA a note was written against; None when the payload carries none."""
    position = _dig(note, "position")
    return _first(
        _dig(position, "head_sha"),
        _dig(position, "headSha"),
        _dig(position, "diffRefs", "headSha"),
        _dig(position, "diff_refs", "head_sha"),
    )


def classify_threads(nodes: Sequence[Any], author: str, self_login: str, head: str, marker: str) -> dict[str, Any]:
    """Classify own threads only: opened by `self` with the marker.

    An own gating thread is judged when the MR author spoke last (unless `self` is the MR author), the last note
    predates the head, `self` answered an author reply, or someone but `self` resolved it. An open question is
    also judged once it has any reply, else it is unanswered; a resolved one is closed. A discussion of an unknown shape
    raises ValueError.
    """
    judged: list[dict[str, Any]] = []
    unjudged: list[Any] = []
    unanswered: list[Any] = []
    nongating: list[Any] = []
    ignored = 0
    for t in nodes:
        everything = _notes(t)
        # REST discussions carry the flags on their notes; the MCP shape carries them on the thread.
        resolvable = _first(t.get("resolvable"), any(n.get("resolvable") for n in everything))
        resolved = _first(t.get("resolved"), all(n.get("resolved") for n in everything if n.get("resolvable")))
        if not resolvable:
            continue
        notes = [n for n in everything if not n.get("system")]
        if not notes:
            continue
        severity = parse_severity(notes[0].get("body"))
        own = bool(
            _same(_dig(notes[0], "author", "username"), self_login)
            and marker in str(_first(notes[0].get("body"), ""))
            and severity
        )
        # An own gating discussion resolved by anyone but self (or by an unknown user) still counts as unresolved.
        resolver = _first(
            t.get("resolved_by"),
            t.get("resolvedBy"),
            next((n["resolved_by"] for n in reversed(everything) if n.get("resolved_by")), None),
        )
        reopened = bool(resolved and own and severity in GATING and not _same(_dig(resolver, "username"), self_login))
        if resolved and not reopened:
            continue
        if not own:
            ignored += 1
            continue
        if severity == "nit":
            nongating.append(t.get("id"))
            continue
        last = notes[-1]
        last_login = _dig(last, "author", "username")
        author_replied_before = any(_same(_dig(n, "author", "username"), author) for n in notes[1:-1])
        author_last = not _same(self_login, author) and _same(last_login, author)
        is_judged = (
            reopened
            or author_last
            or (severity == "question" and len(notes) > 1)
            or _first(note_head(last), head) != head
            or (_same(last_login, self_login) and author_replied_before)
        )
        if not is_judged:
            (unanswered if severity == "question" else unjudged).append(t.get("id"))
            continue
        position = notes[0].get("position")
        judged.append(
            {
                "id": t.get("id"),
                "path": _first(_dig(position, "new_path"), _dig(position, "newPath")),
                "line": _first(_dig(position, "new_line"), _dig(position, "newLine")),
                "severity": severity,
                "authorLast": author_last,
            }
        )
    return {
        "judged": judged,
        "unjudged": unjudged,
        "unanswered": unanswered,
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
    for flag, value in (("--author", args.author), ("--self", args.self)):
        if not AUTHOR.fullmatch(value):
            d.error(f"{flag} must be a GitLab username: [A-Za-z0-9_][A-Za-z0-9._-]{{0,254}}")
            return 2
    nodes = discussion_nodes(json.loads(d.read_file(args.file)))
    result = classify_threads(nodes, args.author, args.self, args.head, args.marker)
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
