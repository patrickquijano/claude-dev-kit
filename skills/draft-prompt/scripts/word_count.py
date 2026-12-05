#!/usr/bin/env python3
"""Word count for a drafted prompt, read from stdin or `--file`; fenced-code marker lines are not counted.

CLI: `word_count.py [--limit <n>] [--file <path>] [< prompt.txt]`, JSON `{ok, words, limit}` on stdout.
Exit 0 = within the limit, 1 = over the limit, 2 = bad arguments or an unreadable `--file`.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from math import isfinite
from pathlib import Path
from typing import NoReturn

LABEL = "word-count"
DEFAULT_LIMIT = 250
PATH_OK = re.compile(r"[A-Za-z0-9._/-]+")
FENCE = re.compile(r"\s*(```|~~~)")
# JavaScript's `\s` set, so word counts match the former script.
_JS_SPACES = [
    0x20,
    9,
    10,
    11,
    12,
    13,
    0xA0,
    0x1680,
    *range(0x2000, 0x200B),
    0x2028,
    0x2029,
    0x202F,
    0x205F,
    0x3000,
    0xFEFF,
]
WORD_SEPARATOR = re.compile("[" + "".join(re.escape(chr(c)) for c in _JS_SPACES) + "]+")
USAGE = "usage: word_count.py [--limit <positive integer>] [--file <path>] [< prompt.txt]"
READ_ERRORS = {FileNotFoundError: "ENOENT", PermissionError: "EACCES", IsADirectoryError: "EISDIR"}


def is_safe_path(path: str) -> bool:
    """True for an absolute path of safe characters with no `..` segment.

    No project containment on purpose: the session scratchpad that holds the draft is outside the project.
    """
    return path.startswith("/") and PATH_OK.fullmatch(path) is not None and ".." not in path.split("/")


def count_words(text: str | None) -> int:
    """Count whitespace-separated words, skipping lines that only open or close a code fence."""
    body = " ".join(line for line in (text or "").split("\n") if not FENCE.match(line))
    return len([w for w in WORD_SEPARATOR.split(body) if w])


def _read_stdin() -> str:
    return sys.stdin.buffer.read().decode("utf-8", errors="replace")


def _read_file(path: str) -> str:
    return Path(path).read_bytes().decode("utf-8", errors="replace")


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    read_stdin: Callable[[], str] = _read_stdin
    read_file: Callable[[str], str] = _read_file
    log: Callable[[str], None] = print
    error: Callable[[str], None] = field(default=lambda text: print(text, file=sys.stderr))


class UsageError(Exception):
    """Raised by the parser instead of exiting, so `main` owns the output and exit code."""


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise UsageError(message)


def _limit(raw: str) -> int | None:
    """A positive whole number from `raw` (`3`, `3.0`, `1e2`), else None."""
    try:
        value = float(raw)
    except ValueError:
        return None
    return int(value) if isfinite(value) and value == int(value) and value >= 1 else None


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or Deps()
    parser = _Parser(prog=LABEL, allow_abbrev=False, add_help=False)
    parser.add_argument("--limit", default=str(DEFAULT_LIMIT))
    parser.add_argument("--file", default=None)
    try:
        args, _ = parser.parse_known_args(argv)
    except UsageError:
        d.error(USAGE)
        return 2
    limit = _limit(args.limit)
    if limit is None or (args.file is not None and (not args.file or not is_safe_path(args.file))):
        d.error(USAGE)
        return 2
    try:
        text = d.read_file(args.file) if args.file else d.read_stdin()
    except (FileNotFoundError, PermissionError, IsADirectoryError) as err:
        d.error(f"word_count.py: cannot read input: {READ_ERRORS[type(err)]}")
        return 2
    words = count_words(text)
    ok = words <= limit
    d.log(json.dumps({"ok": ok, "words": words, "limit": limit}, separators=(",", ":")))
    return 0 if ok else 1


def entry() -> int:
    """Error boundary: an unexpected error prints one stderr line and exits 1."""
    try:
        return main(sys.argv[1:])
    except Exception as err:
        print(f"{LABEL}: {str(err).splitlines()[0][:300] if str(err) else type(err).__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(entry())
