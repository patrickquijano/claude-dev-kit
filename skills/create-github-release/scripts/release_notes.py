#!/usr/bin/env python3
"""Release notes for create-github-release: one `## [x.y.z]` changelog section and the merge into a release body.

CLI: `versions --changelog <file>`, `section --version <x.y.z> --changelog <file>`,
`merge --body <file> --notes <file>`.
JSON on stdout; exit 0 = ok, 1 = a stop code, 2 = bad arguments. Reads files only.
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

LABEL = "release-notes"
USAGE = (
    "usage: release_notes.py versions --changelog <file> | section --version <x.y.z> --changelog <file>"
    " | merge --body <file> --notes <file>"
)
START = "<!-- changelog:start -->"
END = "<!-- changelog:end -->"
HEADING = re.compile(r"##\s+\[([^\]]+)\]")
KAC = re.compile(r"###\s+(Added|Changed|Deprecated|Removed|Fixed|Security)\s*", re.IGNORECASE)
LINK_DEF = re.compile(r"\[[^\]]+\]:\s*\S+")
CHANGELOG_LINE = re.compile(r"(\s*$|\s*([-*+]|\d+\.)\s|\s{2,}\S)")
FENCE = re.compile(r"\s*(```+|~~~+)")
ANY_HEADING = re.compile(r"#{1,6}\s")
H2_SPACE = re.compile(r"##\s")
H1_OR_H2 = re.compile(r"#{1,2}\s")
LEADING_V = re.compile(r"^v(?=\d)")
FILES = {"versions": ["--changelog"], "section": ["--changelog"], "merge": ["--body", "--notes"]}


def _lines(text: object) -> list[str]:
    return str(text).replace("\r\n", "\n").split("\n")


def _fence_map(all_lines: Sequence[str]) -> list[bool]:
    """Mark each line as inside (True) or outside a fenced code block; the fence lines themselves count as inside."""
    fence: str | None = None
    flags: list[bool] = []
    for line in all_lines:
        f = FENCE.match(line)
        if not f:
            flags.append(fence is not None)
            continue
        if fence is None:
            fence = f[1]
        elif f[1][0] == fence[0] and len(f[1]) >= len(fence):
            fence = None
        flags.append(True)
    return flags


def _headings(all_lines: Sequence[str]) -> list[dict[str, Any]]:
    """Released and unreleased `## [x]` headings outside code fences, in file order, as `{label, index}`."""
    in_fence = _fence_map(all_lines)
    found = []
    for index, line in enumerate(all_lines):
        h = None if in_fence[index] else HEADING.match(line)
        if h:
            found.append({"label": h[1].strip(), "index": index})
    return found


def list_versions(changelog: object) -> list[str]:
    """Version labels of the released sections (everything but `Unreleased`), in file order."""
    labels = (h["label"] for h in _headings(_lines(changelog)))
    return [label for label in labels if label.lower() != "unreleased"]


def _first_index(items: Sequence[str], test: Callable[[int, str], bool]) -> int:
    return next((i for i, line in enumerate(items) if test(i, line)), -1)


def section(changelog: object, version: object) -> dict[str, Any]:
    """The body of the `## [version]` section without its heading and without trailing link definitions."""
    wanted = LEADING_V.sub("", "" if version is None else str(version).strip())
    if not wanted:
        return {"ok": False, "code": "no-version"}
    if wanted.lower() == "unreleased":
        return {"ok": False, "code": "unreleased"}
    all_lines = _lines(changelog)
    found = _headings(all_lines)
    at = next((i for i, h in enumerate(found) if LEADING_V.sub("", h["label"]) == wanted), -1)
    if at < 0:
        return {"ok": False, "code": "no-section"}
    in_fence = _fence_map(all_lines)
    start = found[at]["index"]
    end = _first_index(all_lines, lambda i, line: i > start and not in_fence[i] and bool(H2_SPACE.match(line)))
    body = all_lines[start + 1 : len(all_lines) if end < 0 else end]
    while body and (not body[-1].strip() or LINK_DEF.match(body[-1])):
        body.pop()
    notes = "\n".join(body).strip()
    return {"ok": True, "notes": notes} if notes else {"ok": False, "code": "empty-section"}


def _keep_from(block: Sequence[str], notes: str) -> list[str]:
    """Split a changelog block into the chunks to keep: text outside list items, and non-Keep a Changelog sections."""
    kept: list[Any] = []
    foreign: list[str] | None = None
    loose: list[str] = []

    def flush_loose() -> None:
        nonlocal loose
        if loose:
            kept.append("\n".join(loose))
        loose = []

    for line in block:
        if ANY_HEADING.match(line):
            flush_loose()
            foreign = None if KAC.fullmatch(line) or line.strip() in notes else [line]
            if foreign is not None:
                kept.append(foreign)
            continue
        if foreign is not None:
            foreign.append(line)
        elif not CHANGELOG_LINE.match(line) and line.strip() not in notes:
            loose.append(line)
        else:
            flush_loose()
    flush_loose()
    chunks = ("\n".join(c) if isinstance(c, list) else c for c in kept)
    return [text for text in (c.strip() for c in chunks) if text]


def _find_block(all_lines: Sequence[str]) -> dict[str, Any] | None:
    """Where the changelog block sits in `all_lines` (`from`/`to` indexes), or None; markers win over the KAC run."""
    s = _first_index(all_lines, lambda _i, line: line.strip() == START)
    e = _first_index(all_lines, lambda i, line: i > s and line.strip() == END)
    if s >= 0 and e > s:
        return {"from": s, "to": e + 1, "inner": list(all_lines[s + 1 : e])}
    if s >= 0 or any(line.strip() == END for line in all_lines):
        return {"error": "bad-markers"}
    in_fence = _fence_map(all_lines)
    first = _first_index(all_lines, lambda i, line: not in_fence[i] and bool(KAC.fullmatch(line)))
    if first < 0:
        return None
    nxt = _first_index(all_lines, lambda i, line: i > first and not in_fence[i] and bool(H1_OR_H2.match(line)))
    to = len(all_lines) if nxt < 0 else nxt
    return {"from": first, "to": to, "inner": list(all_lines[first:to])}


def merge(body: object, notes: object) -> dict[str, Any]:
    """Put `notes` between the changelog markers of `body`, replacing the existing changelog block."""
    all_lines = _lines("" if body is None else body)
    text = ("" if notes is None else str(notes)).strip()
    found = _find_block(all_lines)
    if found and "error" in found:
        return {"ok": False, "code": found["error"]}
    block = f"{START}\n{text}\n{END}"
    if not found:
        head = "\n".join(all_lines).rstrip()
        merged = (f"{head}\n\n" if head else "") + block + "\n"
        return {"ok": True, "merged": merged, "replaced": False, "kept": []}
    kept = _keep_from(found["inner"], text)
    tail = re.sub(r"^\s*\n", "", "\n".join(all_lines[found["to"] :]), count=1).rstrip()
    parts = [p for p in ["\n".join(all_lines[: found["from"]]).rstrip(), block, *kept, tail] if p]
    return {"ok": True, "merged": "\n\n".join(parts) + "\n", "replaced": True, "kept": kept}


def _dumps(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _read_file(file: str) -> str:
    return Path(file).read_text(encoding="utf-8")


def _error(text: str) -> None:
    print(text, file=sys.stderr)


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    read_file: Callable[[str], str] = _read_file
    log: Callable[[str], None] = print
    error: Callable[[str], None] = _error


class _UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise _UsageError(message)


def _parser() -> argparse.ArgumentParser:
    parser = _Parser(prog=LABEL, add_help=False, allow_abbrev=False)
    subs = parser.add_subparsers(dest="cmd", parser_class=_Parser)
    for name, flags in FILES.items():
        sub = subs.add_parser(name, add_help=False, allow_abbrev=False)
        for flag in flags:
            sub.add_argument(flag, default="")
        if name == "section":
            sub.add_argument("--version", default="")
    return parser


def _read_or_none(d: Deps, file: str) -> str | None:
    """Read `file`, or return None when it does not exist."""
    try:
        return d.read_file(file)
    except FileNotFoundError:
        return None


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or Deps()
    try:
        args, _extra = _parser().parse_known_args(argv)
    except _UsageError:
        d.error(USAGE)
        return 2
    cmd = args.cmd
    flags = FILES.get(cmd)
    values = [getattr(args, f[2:]) for f in flags] if flags else []
    if not flags or not all(values) or (cmd == "section" and not args.version):
        d.error(USAGE)
        return 2
    texts = [_read_or_none(d, v) for v in values]
    if any(t is None for t in texts):
        d.log(_dumps({"ok": False, "code": "no-file" if cmd == "merge" else "no-changelog"}))
        return 1
    if cmd == "versions":
        res: dict[str, Any] = {"ok": True, "versions": list_versions(texts[0])}
    elif cmd == "section":
        res = section(texts[0], args.version)
    else:
        res = merge(texts[0], texts[1])
    d.log(_dumps(res))
    return 0 if res["ok"] else 1


def entry() -> int:
    """Error boundary: an unexpected error prints one stderr line and exits 1."""
    try:
        return main(sys.argv[1:])
    except Exception as err:
        print(f"{LABEL}: {str(err).splitlines()[0][:300] if str(err) else type(err).__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(entry())
