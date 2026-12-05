#!/usr/bin/env python3
"""Candidate listing for delete-branches: branches minus the protected set, with descriptions and question pages.

Lists local or remote-tracking branches.
CLI: `list_branches.py <root> <local|remote> [<remote>] [--protected <name-or-glob>]...` prints JSON.
`<remote>` is required for `remote` and unused for `local`. Reads refs only.
Exit 0 = listing, 1 = git-error, 2 = bad arguments.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, NoReturn

LABEL = "list-branches"
USAGE = "usage: list_branches.py <root> <local|remote> [<remote>] [--protected <name-or-glob>]..."
MAX_OPTIONS = 4
MAX_QUESTIONS = 4
SEP = "\x1f"
FORMAT = "%1f".join(
    ["%(refname)", "%(upstream:short)", "%(upstream:track)", "%(committerdate:short)", "%(contents:subject)"]
)


def parse_track(upstream: str | None, track: str | None) -> str:
    """Describe a local branch's upstream state from `%(upstream:short)` and `%(upstream:track)`."""
    if not upstream:
        return "no upstream"
    text = (track or "").strip()
    if text == "[gone]":
        return "upstream gone"
    match = re.fullmatch(r"\[(.+)\]", text)
    return match.group(1) if match else f"in sync with {upstream}"


def _glob_match(name: str, pattern: str) -> bool:
    """True when `name` equals `pattern` or matches it as a glob; `*` matches any run of characters, `/` included."""
    head, *rest = pattern.split("*")
    if not rest:
        return name == pattern
    tail = rest.pop()
    if not name.startswith(head) or not name[len(head) :].endswith(tail):
        return False
    at = len(head)
    end = len(name) - len(tail)
    for part in rest:
        found = name.find(part, at)
        if found < 0 or found + len(part) > end:
            return False
        at = found + len(part)
    return at <= end


def is_protected(name: str, patterns: Sequence[str]) -> bool:
    """True when `name` matches any protected name or glob."""
    return any(_glob_match(name, pattern) for pattern in patterns)


def page_candidates(candidates: Sequence[dict[str, str]], label: str) -> list[list[dict[str, Any]]]:
    """Chunk candidates into question pages of at most 4 options, grouped at most 4 questions per call.

    Never leaves a lone 1-option chunk after a full one (4+1 becomes 3+2). A single candidate gets a `Keep all`
    option so its question still has 2 options.
    """
    names = [{"label": c["name"], "description": c["description"][:120]} for c in candidates]
    if not names:
        return []
    if len(names) == 1:
        names.append({"label": "Keep all", "description": "Delete nothing"})
    sizes = []
    left = len(names)
    while left > 0:
        take = MAX_OPTIONS - 1 if left == MAX_OPTIONS + 1 else min(MAX_OPTIONS, left)
        sizes.append(take)
        left -= take
    questions = []
    at = 0
    for i, size in enumerate(sizes):
        questions.append(
            {
                "header": f"{label} {i + 1}/{len(sizes)}"[:12],
                "question": f"Which {label.lower()} branches do you want to delete? (page {i + 1} of {len(sizes)})",
                "multiSelect": True,
                "options": names[at : at + size],
            }
        )
        at += size
    return [questions[i : i + MAX_QUESTIONS] for i in range(0, len(questions), MAX_QUESTIONS)]


def parse_ref_lines(text: str | None, prefix: str, local: bool) -> list[dict[str, str]]:
    """Parse `for-each-ref` lines into name and description; refs outside `prefix` and a remote `HEAD` are dropped."""
    out = []
    for line in re.split(r"\r?\n", text or ""):
        if not line:
            continue
        ref, upstream, track, date, subject = (line.split(SEP) + [None] * 5)[:5]
        if not ref or not ref.startswith(prefix):
            continue
        name = ref[len(prefix) :]
        if not name or (not local and name == "HEAD"):
            continue
        state = f"{parse_track(upstream, track)}; " if local else ""
        out.append({"name": name, "description": f"{state}{date or ''} {subject or ''}".strip()})
    return sorted(out, key=lambda c: c["name"])


def valid_pattern(value: str) -> bool:
    """True when a `--protected` value is a non-empty name or glob with no leading `-`, quote, or control character."""
    return value != "" and not value.startswith("-") and not any(c == "'" or c <= "\x1f" or c == "\x7f" for c in value)


@dataclass
class Result:
    """Outcome of one git run."""

    status: int
    stdout: str
    stderr: str


def _run(args: Sequence[str]) -> Result:
    res = subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8", timeout=30, check=False)
    return Result(res.returncode, res.stdout or "", res.stderr or "")


def _error(text: str) -> None:
    print(text, file=sys.stderr)


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    run: Callable[[Sequence[str]], Result] = _run
    log: Callable[[str], None] = print
    error: Callable[[str], None] = _error


class UsageError(Exception):
    """Raised by the argument parser instead of exiting."""


def _usage_error(message: str) -> NoReturn:
    raise UsageError(message)


def _dumps(value: dict[str, Any]) -> str:
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or Deps()
    parser = argparse.ArgumentParser(prog=LABEL, description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.error = _usage_error
    parser.add_argument("positional", nargs="*")
    parser.add_argument("--protected", action="append", default=[])
    try:
        args = parser.parse_intermixed_args(argv)
    except UsageError:
        d.error(USAGE)
        return 2
    root, kind, remote = [*args.positional, None, None, None][:3]
    count = len(args.positional)
    valid = (
        root
        and all(valid_pattern(p) for p in args.protected)
        and (count <= 3 if kind == "local" else kind == "remote" and remote and count == 3)
    )
    if not valid:
        d.error(USAGE)
        return 2
    local = kind == "local"
    prefix = "refs/heads/" if local else f"refs/remotes/{remote}/"
    res = d.run(["-C", root, "for-each-ref", f"--format={FORMAT}", prefix])
    if res.status != 0:
        message = next((line for line in res.stderr.split("\n") if line.strip()), f"git exited {res.status}").strip()
        d.log(_dumps({"ok": False, "code": "git-error", "message": message}))
        return 1
    candidates, excluded, skipped = [], [], []
    for c in parse_ref_lines(res.stdout, prefix, local):
        if re.search(r"['\n]", c["name"]):
            skipped.append({"name": c["name"], "reason": "name contains ' or a newline"})
        elif is_protected(c["name"], args.protected):
            excluded.append(c["name"])
        else:
            candidates.append(c)
    pages = page_candidates(candidates, "Local" if local else "Remote")
    d.log(_dumps({"ok": True, "candidates": candidates, "excluded": excluded, "skipped": skipped, "pages": pages}))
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
