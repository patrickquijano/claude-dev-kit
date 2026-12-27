#!/usr/bin/env python3
"""Classify uncommitted changes as a small or an analyzed commit path.

Decides from counts, path patterns, and a secret-pattern scan, never from diff meaning. The scan reads untracked
files and the lines a diff adds: on the small path, and always for `.env.example`, which the name pattern exempts.

CLI: `[--hints] [--paths <file>...]`, run in the repo root; JSON on stdout, exit 0. Reads git status and diffs only.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

LABEL = "classify-changes"
MAX_FILES = 5
MAX_LINES = 150
HEAVY_PATH = re.compile(
    r"(^|/)(package-lock\.json|pnpm-lock\.yaml|yarn\.lock|\.gitlab-ci\.yml|Dockerfile[^/]*|docker-compose[^/]*)\Z"
    r"|\.lock\Z|(^|/)(\.github|migrations)/|\.tf\Z"
)
SECRET_NAME = re.compile(r"(^|/)(\.env(?!\.example\Z)[^/]*|id_(rsa|dsa|ecdsa|ed25519)|[^/]*\.(pem|key|p12|pfx))\Z")
SECRET_TEXT = re.compile(r"-----BEGIN|AKIA|ghp_|github_pat_|gh[ousr]_|glpat-|xox[bp]-|sk-ant-|sk-proj-|AIza")


@dataclass(frozen=True)
class Entry:
    """One `git status` record: index status `x`, worktree status `y`, and the path."""

    x: str
    y: str
    path: str


@dataclass(frozen=True)
class Stat:
    """One `git diff --numstat` record."""

    added: int
    deleted: int
    binary: bool
    path: str


def parse_status(text: str) -> list[Entry]:
    """Parse `git status --porcelain=v1 -z`; a rename or copy carries its origin path as the next record."""
    parts = [p for p in text.split("\0") if p]
    entries: list[Entry] = []
    i = 0
    while i < len(parts):
        part = parts[i]
        x, y = part[:1], part[1:2]
        entries.append(Entry(x, y, part[3:]))
        if x in ("R", "C") or y in ("R", "C"):
            i += 1
        i += 1
    return entries


def parse_numstat(text: str) -> list[Stat]:
    """Parse `git diff --numstat` lines; a binary file has `-` counts."""
    stats: list[Stat] = []
    for line in filter(None, text.split("\n")):
        added, deleted, *rest = line.split("\t")
        binary = added == "-" and deleted == "-"
        counts = (int(n) if n.isdigit() else 0 for n in (added, deleted))
        stats.append(Stat(*counts, binary, "\t".join(rest)))
    return stats


def is_secret(name: str, text: str = "") -> bool:
    """True when the file name or the added text matches a secret pattern."""
    return bool(SECRET_NAME.search(name) or SECRET_TEXT.search(text))


def added_lines(diff: str) -> str:
    """Return the lines a `git diff` adds, without the leading `+`; file headers are skipped."""
    added: list[str] = []
    header = False
    for line in diff.split("\n"):
        if line.startswith("diff --git "):
            header = True
        elif line.startswith("@@"):
            header = False
        elif line.startswith("+") and not header:
            added.append(line[1:])
    return "\n".join(added)


def classify(
    entries: Sequence[Entry], stats: Sequence[Stat], hints: bool = False, secrets: Sequence[str] = ()
) -> dict[str, Any]:
    """Return the path (`small` or `analyzed`) with its reasons, from `parse_status` and `parse_numstat` results."""
    reasons: list[str] = []
    lines = sum(s.added + s.deleted for s in stats)
    if len(entries) > MAX_FILES:
        reasons.append("more-than-5-files")
    if lines > MAX_LINES:
        reasons.append("more-than-150-lines")
    if any(s.binary for s in stats):
        reasons.append("binary")
    if any(re.search(r"[DRC]", e.x + e.y) for e in entries):
        reasons.append("delete-or-rename")
    if any(HEAVY_PATH.search(e.path) for e in entries):
        reasons.append("lockfile-ci-migration-or-infra-path")
    if len({e.path.split("/")[0] if "/" in e.path else "." for e in entries}) > 1:
        reasons.append("several-top-level-dirs")
    if hints:
        reasons.append("grouping-hints")
    if secrets:
        reasons.append("secret-pattern")
    return {
        "path": "analyzed" if reasons else "small",
        "reasons": reasons,
        "files": len(entries),
        "lines": lines,
        "secrets": list(secrets),
    }


def _git(args: Sequence[str]) -> str:
    """Return stdout; raise when git cannot run or exits above 1 (a `--no-index` diff exits 1 when files differ)."""
    try:
        # Decoded by hand: text mode turns a bare `\r` into `\n`, and what follows it would lose its `+`.
        result = subprocess.run(["git", *args], capture_output=True, timeout=20, check=False)
    except (OSError, subprocess.TimeoutExpired) as err:
        raise RuntimeError(f"git {args[0]} failed") from err
    if result.returncode > 1:
        raise RuntimeError(f"git {args[0]} failed")
    return result.stdout.decode("utf-8", errors="replace")


def _read_file(path: str) -> str:
    return Path(path).read_text(encoding="utf-8", errors="replace")


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    git: Callable[[Sequence[str]], str] = _git
    read_file: Callable[[str], str] = _read_file
    log: Callable[[str], None] = print


def _added(d: Deps, scope: Sequence[str]) -> str:
    """Return the added lines of the tracked diff; the flags keep user config from hiding one."""
    return added_lines(d.git(["diff", "--no-color", "--no-ext-diff", "--no-textconv", "HEAD", *scope]))


def _scan(d: Deps, entries: list[Entry], stats: list[Stat], hints: bool, scope: list[str]) -> dict[str, Any]:
    untracked = [e for e in entries if e.x == "?"]
    for u in untracked:
        stats.extend(parse_numstat(d.git(["diff", "--no-index", "--numstat", "--", "/dev/null", u.path])))
    small = classify(entries, stats, hints)
    # Only a small candidate reads the whole diff and every untracked file; a `.env.example` is always scanned.
    secrets = [e.path for e in entries if is_secret(e.path)]
    if small["path"] == "small":
        if is_secret("", _added(d, scope)):
            secrets.append("<tracked diff>")
        secrets.extend(u.path for u in untracked if is_secret("", d.read_file(u.path)))
    for e in entries:
        if e.path.split("/")[-1] != ".env.example" or e.path in secrets:
            continue
        text = d.read_file(e.path) if e.x == "?" else _added(d, ["--", e.path])
        if is_secret("", text):
            secrets.append(e.path)
    return classify(entries, stats, hints, secrets)


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code. Any read failure or doubt gives the analyzed path."""
    d = deps or Deps()
    parser = argparse.ArgumentParser(prog=LABEL, description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.add_argument("--hints", action="store_true")
    parser.add_argument("--paths", nargs="*", default=[])
    args, _ = parser.parse_known_args(argv)
    scope = ["--", *args.paths] if args.paths else []
    try:
        entries = parse_status(d.git(["status", "--porcelain=v1", "-z", "-uall", *scope]))
        stats = parse_numstat(d.git(["diff", "HEAD", "--numstat", *scope]))
        result = _scan(d, entries, stats, args.hints, scope)
    except (RuntimeError, OSError, ValueError) as err:
        result = {"path": "analyzed", "reasons": ["read-failed"], "error": str(err)[:200]}
    d.log(json.dumps(result, separators=(",", ":"), ensure_ascii=False))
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
