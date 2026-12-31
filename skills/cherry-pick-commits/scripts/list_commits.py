#!/usr/bin/env python3
"""Commit listing for cherry-pick-commits: commits the source has and the target lacks, with question pages.

Leaves out merge commits (counted) and commits whose patch is already on the target.
CLI: `list_commits.py <root> <target ref> <source ref>` prints JSON.
Both refs are full names under `refs/heads/` or `refs/remotes/`. Reads refs only.
More than 48 commits (3 question calls) are all listed, with `pages` empty.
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
from itertools import batched
from typing import Any, NoReturn

LABEL = "list-commits"
USAGE = "usage: list_commits.py <root> <target ref> <source ref>"
# AskUserQuestion takes at most 4 options per question, 4 questions per call, and 12 header characters.
MAX_OPTIONS = 4
MAX_QUESTIONS = 4
# Past 3 question calls, picking from pages is slower than naming the commits, so no pages are built.
MAX_CALLS = 3
MAX_PAGED = MAX_CALLS * MAX_QUESTIONS * MAX_OPTIONS
MAX_HEADER = 12
# A long subject must not flood the option text.
MAX_DESCRIPTION = 120
# Keeps an option label on one line of the question.
MAX_LABEL_SUBJECT = 50
# Comparing patches reads every differing commit, so a long-lived branch needs more than a plain ref read.
TIMEOUT_SECONDS = 60
# Git ends a commit message at NUL, so no subject or author name can hold one.
SEP = "\x00"
FIELDS = ("sha", "short", "date", "author", "subject")
FORMAT = "%H%x00%h%x00%as%x00%an%x00%s%x00"
REF = re.compile(r"refs/(?:heads|remotes)/[A-Za-z0-9._/+-]+")


def valid_ref(value: str) -> bool:
    """True when `value` is a full branch ref with safe characters and no `..`."""
    return REF.fullmatch(value) is not None and ".." not in value


def parse_commits(text: str) -> list[dict[str, str]]:
    """Parse `git log` output in `FORMAT` into commits, in the order git printed them."""
    commits = []
    for values in batched(text.split(SEP), len(FIELDS)):
        if len(values) < len(FIELDS):
            continue
        commit = dict(zip(FIELDS, values, strict=True))
        # The record's line break, and any signature text from `log.showSignature`, come before the sha.
        commit["sha"] = commit["sha"].rpartition("\n")[2]
        commit["subject"] = " ".join(commit["subject"].split())
        commits.append(commit)
    return commits


def page_sizes(count: int) -> list[int]:
    """Split `count` options into questions of at most 4, never a lone option after a full one (4+1 becomes 3+2)."""
    sizes = []
    left = count
    while left > 0:
        take = MAX_OPTIONS - 1 if left == MAX_OPTIONS + 1 else min(MAX_OPTIONS, left)
        sizes.append(take)
        left -= take
    return sizes


def commit_option(commit: dict[str, str]) -> dict[str, str]:
    """Build the question option of one commit; its label starts with the short sha, so labels are unique."""
    return {
        "label": f"{commit['short']} {commit['subject'][:MAX_LABEL_SUBJECT]}".strip(),
        "description": f"{commit['date']} {commit['author']}: {commit['subject']}"[:MAX_DESCRIPTION],
    }


def page_commits(commits: Sequence[dict[str, str]]) -> list[list[dict[str, Any]]]:
    """Group commits into question calls; a single commit gets a `Pick nothing` option so it still has 2 options."""
    options = [commit_option(commit) for commit in commits]
    if len(options) == 1:
        options.append({"label": "Pick nothing", "description": "Cherry-pick no commit"})
    sizes = page_sizes(len(options))
    questions = []
    at = 0
    for number, size in enumerate(sizes, start=1):
        questions.append(
            {
                "header": f"Page {number}/{len(sizes)}"[:MAX_HEADER],
                "question": f"Which commits do you want to cherry-pick? (page {number} of {len(sizes)})",
                "multiSelect": True,
                "options": options[at : at + size],
            }
        )
        at += size
    return [questions[i : i + MAX_QUESTIONS] for i in range(0, len(questions), MAX_QUESTIONS)]


@dataclass
class Result:
    """Outcome of one git run."""

    status: int
    stdout: str
    stderr: str


def _run(args: Sequence[str]) -> Result:
    res = subprocess.run(
        ["git", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=TIMEOUT_SECONDS,
        check=False,
    )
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


def error_line(res: Result) -> str:
    """Return the first non-empty stderr line of a failed run, else its exit code."""
    return next((line.strip() for line in res.stderr.split("\n") if line.strip()), f"git exited {res.status}")


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or Deps()
    parser = argparse.ArgumentParser(prog=LABEL, description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.error = _usage_error
    parser.add_argument("root")
    parser.add_argument("target")
    parser.add_argument("source")
    try:
        args = parser.parse_args(argv)
    except UsageError:
        d.error(USAGE)
        return 2
    if not (args.root and valid_ref(args.target) and valid_ref(args.source)):
        d.error(USAGE)
        return 2
    git = ["-C", args.root]
    # Commit dates can be skewed, so `--topo-order` keeps every parent before its child.
    selection = ["--reverse", "--topo-order", "--no-merges", "--cherry-pick", "--right-only", f"--format={FORMAT}"]
    log = d.run([*git, "log", *selection, f"{args.target}...{args.source}", "--"])
    if log.status != 0:
        d.log(_dumps({"ok": False, "code": "git-error", "message": error_line(log)}))
        return 1
    merges = d.run([*git, "rev-list", "--count", "--merges", f"{args.target}..{args.source}", "--"])
    if merges.status != 0:
        d.log(_dumps({"ok": False, "code": "git-error", "message": error_line(merges)}))
        return 1
    commits = parse_commits(log.stdout)
    pages = page_commits(commits) if len(commits) <= MAX_PAGED else []
    d.log(_dumps({"ok": True, "commits": commits, "merges": int(merges.stdout), "pages": pages}))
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
