#!/usr/bin/env python3
"""Conventional Commits title check for open-gitlab-merge-request: `type(scope)!: description`, 11 types.

Lowercase start, no trailing period, at most 72 chars. The title is read from stdin
(`check_title.py < <file>`), so it never reaches a shell argument.
JSON on stdout: `{ok:true}` and exit 0, or `{ok:false,errors:[...]}` and exit 1. Exit 2 = bad input.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import NoReturn

LABEL = "check-title"
USAGE = "usage: check_title.py < <file>"
MAX_LENGTH = 72
TYPES = frozenset({"feat", "fix", "docs", "style", "refactor", "perf", "test", "build", "ci", "chore", "revert"})
SCOPE = re.compile(r"\([a-z0-9._/-]+\)")
SHELL_METACHARACTERS = frozenset("'\"`$\\;&|<>")


def _prefix_ok(prefix: str) -> bool:
    """True when `prefix` (the text before `: `) is a known type, then an optional `(scope)` and an optional `!`."""
    bare = prefix[:-1] if prefix.endswith("!") else prefix
    paren = bare.find("(")
    if paren < 0:
        return bare in TYPES
    return bare[:paren] in TYPES and bool(SCOPE.fullmatch(bare[paren:]))


def title_errors(title: str | None) -> list[str]:
    """Reasons `title` is not a valid MR title; an empty list means valid."""
    text = title or ""
    errors = []
    length = len(text.encode("utf-16-le", "surrogatepass")) // 2
    if length > MAX_LENGTH:
        errors.append(f"longer than {MAX_LENGTH} chars ({length})")
    colon = text.find(": ")
    description = "" if colon < 0 else text[colon + 2 :]
    if any(unicodedata.category(c) == "Cc" or c in SHELL_METACHARACTERS for c in text):
        errors.append("contains control characters or shell metacharacters")
    if colon < 0 or not _prefix_ok(text[:colon]) or not description.strip():
        errors.append("not `type(scope)!: description` with a known type and a lowercase scope")
        return errors
    if re.match(r"[A-Z]", description):
        errors.append("description must start lowercase")
    if description.endswith("."):
        errors.append("description must not end with a period")
    if description != description.strip():
        errors.append("description has leading or trailing spaces")
    return errors


def _read_stdin() -> str:
    return sys.stdin.buffer.read().decode("utf-8")


def _error(text: str) -> None:
    print(text, file=sys.stderr)


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    read_stdin: Callable[[], str] = _read_stdin
    log: Callable[[str], None] = print
    error: Callable[[str], None] = _error


class UsageError(Exception):
    """Raised by the argument parser instead of exiting."""


def _usage_error(message: str) -> NoReturn:
    raise UsageError(message)


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or Deps()
    parser = argparse.ArgumentParser(prog=LABEL, description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.error = _usage_error
    try:
        parser.parse_args(argv)
    except UsageError:
        d.error(USAGE)
        return 2
    title = d.read_stdin()
    title = title[:-1] if title.endswith("\n") else title
    if title == "":
        d.error(USAGE)
        return 2
    errors = title_errors(title)
    if not errors:
        d.log(json.dumps({"ok": True}, separators=(",", ":")))
        return 0
    d.log(json.dumps({"ok": False, "errors": errors}, separators=(",", ":"), ensure_ascii=False))
    return 1


def entry() -> int:
    """Error boundary: an unexpected error prints one stderr line and exits 1."""
    try:
        return main(sys.argv[1:])
    except Exception as err:
        print(f"{LABEL}: {str(err).splitlines()[0][:300] if str(err) else type(err).__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(entry())
