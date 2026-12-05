#!/usr/bin/env python3
"""Size counts and score means for audit-subagent; the file is read here and never embedded in a command.

CLI: `count.py <absolute path>` prints JSON `{ok, lines, chars, words, bodyLines, bodyChars, descriptionChars,
whenToUseChars}`; `count.py --mean <n>...` prints `{ok, mean}` to one decimal.
Exit 0 = ok, 1 = read failed, 2 = bad arguments.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from math import floor
from pathlib import Path
from typing import NoReturn

LABEL = "count"
COMPACT = (",", ":")
PATH_OK = re.compile(r"[A-Za-z0-9._/-]+")
NUMBER = re.compile(r"-?[0-9]+(\.[0-9]+)?")
FRONTMATTER = re.compile(r"---\r?\n[\s\S]*?\r?\n---[ \t]*(\r?\n|\Z)")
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
USAGE_PATH = "usage: count.py <absolute path matching ^[A-Za-z0-9._/-]+$ with no .. segment> | --mean <number>…"
USAGE_MEAN = "usage: count.py --mean <number>…"


def is_safe_path(path: str) -> bool:
    """True for an absolute path of safe characters with no `..` segment.

    No project containment on purpose: audits read user-scope (`~/.claude`) and plugin-scope skills/agents,
    not only the repo.
    """
    return path.startswith("/") and PATH_OK.fullmatch(path) is not None and ".." not in path.split("/")


def _lines(text: str) -> int:
    if text == "":
        return 0
    return len(text.split("\n")) - (1 if text.endswith("\n") else 0)


def _field_chars(block: str, key: str) -> int:
    rows = re.split(r"\r?\n", block)
    at = next((i for i, row in enumerate(rows) if row.startswith(f"{key}:")), -1)
    if at < 0:
        return 0
    value = rows[at][len(key) + 1 :].strip()
    if value[:1] in (">", "|"):
        lines = []
        for row in rows[at + 1 :]:
            if not (row[:1] in (" ", "\t") or row.strip() == ""):
                break
            lines.append(row.strip())
        while lines and lines[-1] == "":
            lines.pop()
        return len((" " if value[0] == ">" else "\n").join(lines))
    quoted = re.fullmatch(r"([\"'])(.*)\1", value)
    return len(quoted.group(2) if quoted else value)


def count_text(text: str | None) -> dict[str, int]:
    """Count lines (a trailing newline adds none), characters, and words.

    `body*` skip a leading `---` frontmatter block; `descriptionChars` and `whenToUseChars` count that block's
    `description:` and `when_to_use:` values, including a `>` or `|` block scalar's indented lines (0 when absent).
    """
    everything = text or ""
    match = FRONTMATTER.match(everything)
    block = match.group(0) if match else ""
    body = everything[len(block) :]
    return {
        "lines": _lines(everything),
        "chars": len(everything),
        "words": len([w for w in WORD_SEPARATOR.split(everything) if w]),
        "bodyLines": _lines(body),
        "bodyChars": len(body),
        "descriptionChars": _field_chars(block, "description"),
        "whenToUseChars": _field_chars(block, "when_to_use"),
    }


def mean(values: Sequence[str]) -> float | None:
    """Mean of numeric strings, half up to one decimal (an int when whole); None for no values or a non-number."""
    if not values or any(NUMBER.fullmatch(v) is None for v in values):
        return None
    rounded = floor(sum(float(v) for v in values) / len(values) * 10 + 0.5) / 10
    return int(rounded) if rounded == int(rounded) else rounded


def _read_file(path: str) -> str:
    return Path(path).read_bytes().decode("utf-8", errors="replace")


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    read_file: Callable[[str], str] = _read_file
    log: Callable[[str], None] = print
    error: Callable[[str], None] = field(default=lambda text: print(text, file=sys.stderr))


class UsageError(Exception):
    """Raised by the parser instead of exiting, so `main` owns the output and exit code."""


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise UsageError(message)


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or Deps()
    parser = _Parser(prog=LABEL, allow_abbrev=False, add_help=False)
    parser.add_argument("--mean", nargs="*", default=None)
    parser.add_argument("path", nargs="*")
    try:
        args = parser.parse_args(argv)
    except UsageError:
        d.error(USAGE_MEAN if argv and argv[0] == "--mean" else USAGE_PATH)
        return 2
    if args.mean is not None:
        value = mean(args.mean) if not args.path else None
        if value is None:
            d.error(USAGE_MEAN)
            return 2
        d.log(json.dumps({"ok": True, "mean": value}, separators=COMPACT))
        return 0
    if len(args.path) != 1 or not is_safe_path(args.path[0]):
        d.error(USAGE_PATH)
        return 2
    d.log(json.dumps({"ok": True, **count_text(d.read_file(args.path[0]))}, separators=COMPACT))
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
