#!/usr/bin/env python3
"""Release for create-git-tag: the newest dated version in a CHANGELOG.md, its `v<version>` tag, and the tag message.

The annotated-tag message is `Release <version>` plus the section body.
CLI: `changelog_tag.py <file>` prints JSON, `--message <file>` prints the raw message.
Exit 0 = a release, 1 = a stop code, 2 = bad arguments. Reads one file; no git or network access.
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

LABEL = "changelog-tag"
USAGE = "usage: changelog_tag.py [--message] <CHANGELOG.md>"
# Official SemVer 2.0.0 pattern (semver.org), unanchored for use inside the heading pattern.
# The one extension is a zero-padded CalVer month (`2026.01.0`).
SEMVER_SRC = (
    r"(?:(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)|2\d{3}\.0[1-9])\.(?:0|[1-9]\d*)"
    r"(?:-(?:(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?"
    r"(?:\+(?:[0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?"
)
HEADING = re.compile(rf"## +\[?({SEMVER_SRC})\]? +- +(\d{{4}}-\d{{2}}-\d{{2}})(?: +\[YANKED\])? *", re.ASCII)
LINK_REF = re.compile(r"\[[^\]]+\]:\s*\S+")
NEWLINE = re.compile(r"\r?\n")


def _fail(code: str, message: str, fix: str) -> dict[str, Any]:
    return {"ok": False, "code": code, "message": message, "fix": fix}


def find_release(text: object) -> dict[str, Any]:
    """`{ok, version, date, body}` for the first dated version heading (`## [1.2.3] - 2026-01-31`) and its body."""
    lines = NEWLINE.split("" if text is None else str(text))
    start = next((i for i, line in enumerate(lines) if HEADING.fullmatch(line)), -1)
    if start < 0:
        return _fail("no-dated-version", "no `## [x.y.z] - YYYY-MM-DD` heading", "run the changelog release step first")
    heading = HEADING.fullmatch(lines[start])
    rest = lines[start + 1 :]
    nxt = next((i for i, line in enumerate(rest) if line.startswith("## ")), -1)
    body = [line.rstrip() for line in (rest if nxt < 0 else rest[:nxt])]
    while body and (body[-1] == "" or LINK_REF.match(body[-1])):
        body.pop()
    while body and body[0] == "":
        body.pop(0)
    return {"ok": True, "version": heading[1], "date": heading[2], "body": "\n".join(body)}


def build_message(version: str, body: str) -> str:
    """The annotated-tag message: `Release <version>`, then a blank line and the body when there is one."""
    return f"Release {version}\n\n{body}" if body else f"Release {version}"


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
    parser.add_argument("--message", action="store_true")
    parser.add_argument("file")
    return parser


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or Deps()
    try:
        args = _parser().parse_args(argv)
    except _UsageError:
        d.error(USAGE)
        return 2
    if not args.file:
        d.error(USAGE)
        return 2
    try:
        text = d.read_file(args.file)
    except FileNotFoundError:
        d.log(_dumps(_fail("no-changelog", "CHANGELOG.md not found", "create it first")))
        return 1
    rel = find_release(text)
    if not rel["ok"]:
        d.log(_dumps(rel))
        return 1
    message = build_message(rel["version"], rel["body"])
    if args.message:
        d.log(message)
    else:
        d.log(_dumps({"ok": True, "version": rel["version"], "tag": f"v{rel['version']}", "message": message}))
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
