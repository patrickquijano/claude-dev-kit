#!/usr/bin/env python3
"""Format check for update-changelog: header, section order, entry format, and link definitions of a changelog.

Checks a Keep a Changelog file. Read-only. CLI: `check [--changelog <path>]`, JSON on stdout.
Exit 0 = conforms, 1 = findings, 2 = bad arguments.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

LABEL = "check-changelog"
SECTION_ORDER = ["Added", "Changed", "Deprecated", "Removed", "Fixed", "Security"]
TITLE = "# Changelog"
INTRO = "All notable changes to this project will be documented in this file."
KAC = "The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)"
SEMVER_LINE = "and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html)."
HEADING = re.compile(r"##\s+\[([^\]]+)\](.*)")
VERSION_TAIL = re.compile(r" - \d{4}-\d{2}-\d{2}(?: \[YANKED\])?", re.ASCII)
DEFINITION = re.compile(r"\[([^\]]+)\]:\s*(\S+)")
VERSION = re.compile(r"(\d+)\.(\d+)\.(\d+)(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?", re.ASCII)
CALVER = re.compile(r"2\d{3}\.(?:0?[1-9]|1[0-2])(?:\.(?:0|[1-9]\d*))?(?:[-+].*)?", re.ASCII)
HEADING_HINT = "blank line required before a heading"
HEADING_HINT_AFTER = "blank line required after a heading"


def _finding(code: str, line: int, message: str) -> dict[str, Any]:
    return {"code": code, "line": line, "message": message}


def _precedence(version: str) -> tuple[list[int], bool, list[tuple[int, int, str]]]:
    """SemVer precedence sort key of a SemVer or CalVer label; build metadata is ignored."""
    core, _, pre = version.split("+")[0].partition("-")
    numbers = [int(part) for part in core.split(".")]
    ids = [(0, int(p), "") if p.isdigit() else (1, 0, p) for p in pre.split(".")] if pre else []
    return numbers + [0] * (3 - len(numbers)), not pre, ids


def _non_blank(lines: list[str], i: int) -> bool:
    return 0 <= i < len(lines) and lines[i].strip() != ""


def check_changelog(text: str) -> list[dict[str, Any]]:
    """Return `{code, line, message}` findings; an empty list means the file conforms."""
    out: list[dict[str, Any]] = []
    lines = text.replace("\r\n", "\n").split("\n")
    if not text.endswith("\n") or text.endswith("\n\n"):
        out.append(_finding("file-end", len(lines), "file must end with exactly one newline"))

    # Parse headings, subsections, entries, and definitions outside code fences.
    headings: list[dict[str, Any]] = []
    defs: list[dict[str, Any]] = []
    fence = False
    sub: str | None = None
    entry: dict[str, Any] | None = None

    def close_entry() -> None:
        nonlocal entry
        if entry is None:
            return
        last = entry["text"].strip()
        if not re.search(r"[.:]$", last) or (last.endswith(":") and not entry["nested"]):
            out.append(_finding("entry-period", entry["line"], "entry must be one sentence ending with a period"))
        entry = None

    for i, raw in enumerate(lines):
        n = i + 1
        if re.match(r"\s*(```|~~~)", raw):
            fence = not fence
        if fence:
            continue
        h = HEADING.fullmatch(raw)
        d = DEFINITION.match(raw)
        sec = re.fullmatch(r"###\s+(.*)", raw)
        bullet = re.fullmatch(r"(\s*)([-*+])\s+(.*)", raw)
        if h or d or sec or not raw.strip():
            close_entry()
        if h:
            headings.append({"label": h.group(1), "tail": h.group(2), "line": n, "subs": []})
            sub = None
            if n > 1 and lines[i - 1].strip():
                out.append(_finding("blank-lines", n, HEADING_HINT))
            if _non_blank(lines, i + 1):
                out.append(_finding("blank-lines", n, HEADING_HINT_AFTER))
        elif d:
            defs.append({"label": d.group(1), "url": d.group(2), "line": n})
        elif sec and headings:
            headings[-1]["subs"].append({"name": sec.group(1).strip(), "line": n})
            sub = sec.group(1).strip()
            if lines[i - 1].strip():
                out.append(_finding("blank-lines", n, HEADING_HINT))
            if _non_blank(lines, i + 1):
                out.append(_finding("blank-lines", n, HEADING_HINT_AFTER))
        elif bullet and headings:
            if bullet.group(2) != "-":
                out.append(_finding("bullet-style", n, "use `-` bullets"))
            if len(bullet.group(1)) == 0:
                close_entry()
                entry = {"line": n, "text": bullet.group(3), "nested": False}
                if sub is None:
                    out.append(_finding("entry-outside-section", n, "entry is not under a ### section"))
            elif entry is not None:
                entry["nested"] = True
                entry["text"] = bullet.group(3)
            if "**" in raw:
                out.append(_finding("bold-marker", n, "no bold prefixes or markers"))
        elif entry is not None and raw.strip():
            entry["text"] += f" {raw.strip()}"
            if "**" in raw:
                out.append(_finding("bold-marker", n, "no bold prefixes or markers"))
    close_entry()

    # Header: exact title and intro, then the KaC line ending `,` with the SemVer line, or `.` without it.
    # With no version heading the file cannot show whether the project uses SemVer, so its own form decides.
    header: list[str | None] = [*lines[:6], *([None] * max(0, 6 - len(lines)))]
    versions = [h for h in headings if h["label"].lower() != "unreleased"]
    calver = bool(versions) and all(CALVER.fullmatch(h["label"]) for h in versions)
    semver = not calver and any(VERSION.fullmatch(h["label"]) for h in versions) if versions else header[4] == f"{KAC},"
    if header[0] != TITLE:
        out.append(_finding("header", 1, f'first line must be "{TITLE}"'))
    if header[2] != INTRO:
        out.append(_finding("header", 3, f'line 3 must be "{INTRO}"'))
    expect_end = "," if semver else "."
    if (header[4] or "") != f"{KAC}{expect_end}":
        out.append(_finding("header", 5, f'line 5 must be "{KAC}{expect_end}"'))
    if semver and header[5] != SEMVER_LINE:
        out.append(_finding("header", 6, f'line 6 must be "{SEMVER_LINE}"'))
    if not semver and any(line.startswith("and this project adheres") for line in lines):
        out.append(_finding("header", 6, "SemVer line only belongs in a SemVer project"))

    # Order: Unreleased first and present, versions descending, headings dated, subsections canonical.
    if not headings or headings[0]["label"].lower() != "unreleased":
        line = headings[0]["line"] if headings else 1
        out.append(_finding("unreleased-first", line, "`## [Unreleased]` must be the first section"))
    elif headings[0]["label"] != "Unreleased" or headings[0]["tail"].strip():
        out.append(_finding("unreleased-heading", headings[0]["line"], "heading must be exactly `## [Unreleased]`"))
    for h in versions:
        if not calver and not VERSION.fullmatch(h["label"]):
            out.append(_finding("invalid-semver", h["line"], f'"{h["label"]}" is not a SemVer version'))
        if not VERSION_TAIL.fullmatch(h["tail"]):
            out.append(_finding("heading-date", h["line"], "use `## [x.y.z] - YYYY-MM-DD` (+ ` [YANKED]`)"))
    for h in headings:
        for k, s in enumerate(h["subs"]):
            idx = SECTION_ORDER.index(s["name"]) if s["name"] in SECTION_ORDER else -1
            if idx < 0:
                out.append(_finding("section-type", s["line"], f'"{s["name"]}" is not one of the six sections'))
            elif (
                k > 0
                and h["subs"][k - 1]["name"] in SECTION_ORDER
                and SECTION_ORDER.index(h["subs"][k - 1]["name"]) > idx
            ):
                message = f"{s['name']} is out of order (Added, Changed, Deprecated, Removed, Fixed, Security)"
                out.append(_finding("section-order", s["line"], message))
    pattern = CALVER if calver else VERSION
    valid = [h for h in versions if pattern.fullmatch(h["label"])]
    for k, h in enumerate(valid):
        if k > 0 and _precedence(valid[k - 1]["label"]) <= _precedence(h["label"]):
            message = f"{h['label']} must be below {valid[k - 1]['label']} (descending)"
            out.append(_finding("version-order", h["line"], message))

    # Links: one definition per heading plus lowercase `[unreleased]`, each used, newest first.
    labels = ["unreleased" if h["label"].lower() == "unreleased" else h["label"] for h in headings]
    def_labels = [x["label"] for x in defs]
    for label in labels:
        if label not in def_labels:
            out.append(_finding("link-missing", 0, f"no link definition for [{label}]"))
    for x in defs:
        if x["label"] not in labels:
            out.append(_finding("link-unused", x["line"], f"definition [{x['label']}] has no heading"))
    seen: set[str] = set()
    for x in defs:
        if x["label"] in seen:
            out.append(_finding("link-duplicate", x["line"], f"definition [{x['label']}] appears twice"))
        seen.add(x["label"])
    used = [label for label in def_labels if label in labels]
    order = [label for label in labels if label in used]
    if any(k >= len(order) or label != order[k] for k, label in enumerate(used)):
        line = defs[0]["line"] if defs else 0
        out.append(_finding("link-order", line, "definitions must be newest first, matching the heading order"))
    return out


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    exists: Callable[[str], bool]
    read_text: Callable[[str], str]
    log: Callable[[str], None]
    error: Callable[[str], None]


def real_deps() -> Deps:
    return Deps(
        os.path.exists,
        lambda path: Path(path).read_text(encoding="utf-8"),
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
    parser.add_argument("command")
    parser.add_argument("--changelog", default="CHANGELOG.md")
    try:
        args, _extra = parser.parse_known_args(argv)
    except _UsageError:
        args = None
    if args is None or not argv or argv[0] != "check":
        d.error("usage: check_changelog.py check [--changelog <path>]")
        return 2
    file = os.path.abspath(args.changelog)
    if not d.exists(file):
        d.log(_dump({"ok": False, "findings": [_finding("no-changelog", 0, f"{file} does not exist")]}))
        return 1
    findings = check_changelog(d.read_text(file))
    d.log(_dump({"ok": not findings, "findings": findings}))
    return 1 if findings else 0


def entry() -> int:
    """Error boundary: an unexpected error prints one stderr line and exits 1."""
    try:
        return main(sys.argv[1:])
    except Exception as err:
        print(f"{LABEL}: {str(err).splitlines()[0][:300] if str(err) else type(err).__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(entry())
