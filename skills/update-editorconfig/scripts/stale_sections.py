#!/usr/bin/env python3
"""List the root `.editorconfig` sections whose glob matches no repo file (for update-editorconfig).

CLI: `--root <abs git root>`, JSON on stdout; files = tracked plus untracked, not ignored. Read-only.
Exit 0 = ok, 1 = no `.editorconfig`, 2 = bad arguments.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

LABEL = "stale-sections"
NUMERIC_RANGE = re.compile(r"-?\d+\.\.-?\d+")
SECTION_HEADER = re.compile(r"\s*\[(.+)\]\s*")
COMMENT = re.compile(r"\s*[#;]")
CLASS_ESCAPES = set("\\]^[&~|")


class UnsupportedGlobError(ValueError):
    """The glob uses syntax this finder does not translate (a numeric range)."""


def _closing_brace(g: str, start: int) -> int:
    """Index of the `}` closing the `{` at `start`, or -1."""
    depth = 0
    i = start
    while i < len(g):
        if g[i] == "\\":
            i += 1
        elif g[i] == "{":
            depth += 1
        elif g[i] == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def _split_alternatives(body: str) -> list[str]:
    """Top-level comma split of a brace body."""
    parts: list[str] = []
    depth = 0
    cur = ""
    i = 0
    while i < len(body):
        c = body[i]
        if c == "\\":
            i += 1
            cur += c + (body[i] if i < len(body) else "")
        elif c == "," and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            if c == "{":
                depth += 1
            if c == "}":
                depth -= 1
            cur += c
        i += 1
    parts.append(cur)
    return parts


def _convert(g: str) -> str:
    """EditorConfig glob body to regex source; a numeric range `{1..3}` raises UnsupportedGlobError."""
    out = ""
    i = 0
    while i < len(g):
        c = g[i]
        if c == "\\" and i + 1 < len(g):
            i += 1
            out += re.escape(g[i])
        elif c == "*" and g[i + 1 : i + 2] == "*":
            out += ".*"
            i += 1
        elif c == "*":
            out += "[^/]*"
        elif c == "?":
            out += "[^/]"
        elif c == "[" and g.find("]", i + 2) > 0:
            j = g.find("]", i + 2)
            body = g[i + 1 : j]
            negated = body.startswith("!")
            kept = body[1:] if negated else body
            kept = "".join("\\" + ch if ch in CLASS_ESCAPES else ch for ch in kept)
            out += f"[{'^' if negated else ''}{kept}]"
            i = j
        elif c == "{" and _closing_brace(g, i) > 0:
            j = _closing_brace(g, i)
            body = g[i + 1 : j]
            if NUMERIC_RANGE.fullmatch(body):
                raise UnsupportedGlobError("numeric range")
            parts = _split_alternatives(body)
            out += "(?:" + "|".join(_convert(p) for p in parts) + ")" if len(parts) > 1 else f"\\{{{_convert(body)}\\}}"
            i = j
        else:
            out += re.escape(c)
        i += 1
    return out


def glob_to_regexp(glob: str) -> re.Pattern[str] | None:
    """Compile a regex for repo-relative paths, or None for an unsupported glob.

    No `/` in the glob means any depth; otherwise it is relative to the config dir.
    """
    try:
        has_slash = "/" in glob
        body = _convert(glob.removeprefix("/") if has_slash else glob)
    except UnsupportedGlobError:
        return None
    return re.compile(f"^{body}\\Z" if has_slash else f"^(?:.*/)?{body}\\Z")


def parse_sections(text: str) -> list[dict[str, Any]]:
    """Section headers after the preamble, with their 1-based line; comment lines are skipped."""
    sections = []
    for i, line in enumerate(text.replace("\r\n", "\n").split("\n")):
        match = SECTION_HEADER.fullmatch(line)
        if match and not COMMENT.match(line):
            sections.append({"glob": match.group(1), "line": i + 1})
    return sections


def stale_sections(text: str, files: Sequence[str]) -> list[dict[str, Any]]:
    """Mark a section stale when it is not a catch-all and its glob matches none of `files`.

    An unsupported glob is never stale.
    """
    names = [f.removeprefix("./") for f in files]
    result: list[dict[str, Any]] = []
    for section in parse_sections(text):
        glob, line = section["glob"], section["line"]
        if glob in ("*", "**"):
            result.append({"glob": glob, "line": line, "matches": len(names), "stale": False})
            continue
        pattern = glob_to_regexp(glob)
        if pattern is None:
            note = "unsupported glob (numeric range); check by hand"
            result.append({"glob": glob, "line": line, "matches": None, "stale": False, "note": note})
            continue
        matches = sum(1 for f in names if pattern.match(f))
        result.append({"glob": glob, "line": line, "matches": matches, "stale": matches == 0})
    return result


def _run(file: str, args: Sequence[str]) -> str:
    result = subprocess.run(
        [file, *args], capture_output=True, encoding="utf-8", errors="replace", timeout=15, check=False
    )
    if result.returncode != 0:
        raise RuntimeError(f"{file} exited {result.returncode}: {result.stderr.strip()}")
    return result.stdout


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    read_text: Callable[[str], str]
    run: Callable[[str, Sequence[str]], str]
    log: Callable[[str], None]
    error: Callable[[str], None]


def real_deps() -> Deps:
    return Deps(
        lambda path: Path(path).read_text(encoding="utf-8"),
        _run,
        print,
        lambda text: print(text, file=sys.stderr),
    )


class _UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message: str):
        raise _UsageError(message)


def _dump(value: dict[str, Any]) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or real_deps()
    parser = _Parser(prog=LABEL, allow_abbrev=False)
    parser.add_argument("--root")
    try:
        args, _extra = parser.parse_known_args(argv)
    except _UsageError:
        args = argparse.Namespace(root=None)
    if not args.root or not os.path.isabs(args.root):
        d.error("usage: stale_sections.py --root <absolute git root>")
        return 2
    file = os.path.join(os.path.normpath(args.root), ".editorconfig")
    try:
        text = d.read_text(file)
    except FileNotFoundError:
        error = {
            "code": "no-editorconfig",
            "message": f"{file} does not exist",
            "fix": "write the base first; nothing is stale",
        }
        d.log(_dump({"ok": False, "errors": [error]}))
        return 1
    # -z keeps git from quoting and octal-escaping non-ASCII names.
    listing = d.run("git", ["-C", args.root, "ls-files", "-z", "--cached", "--others", "--exclude-standard"])
    files = [name for name in listing.split("\0") if name]
    sections = stale_sections(text, files)
    d.log(_dump({"ok": True, "errors": [], "sections": sections, "stale": [s["glob"] for s in sections if s["stale"]]}))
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
