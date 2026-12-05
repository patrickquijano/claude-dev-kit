#!/usr/bin/env python3
"""Read-only GitLab GET for address-gitlab-merge-request-review: a fixed host and endpoint allowlist.

Checks the host and endpoint against fixed shapes, then runs `glab api --hostname <host> <endpoint>`.
CLI: `glab_get.py <host> <endpoint>` prints the response body (for /diffs only a JSON array of `new_path`, for the
project only `{"default_branch":<name>}`).
Exit 0 = ok, 1 = glab failed or a bad /diffs or project body, 2 = bad arguments.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import NoReturn

LABEL = "glab-get"
CLI = "glab"
USAGE = "usage: glab_get.py <host> <endpoint> (a read-only endpoint this skill uses)"
HOST = re.compile(r"[A-Za-z0-9.:-]+")
DIFFS = re.compile(r"projects/[\w.~%-]+/merge_requests/[0-9]+/diffs\?per_page=[0-9]+&page=[0-9]+", re.ASCII)
PROJECT = re.compile(r"projects/[\w.~%-]+", re.ASCII)
ENDPOINTS = [
    PROJECT,
    re.compile(r"projects/[\w.~%-]+/merge_requests/[0-9]+/discussions\?per_page=[0-9]+", re.ASCII),
    re.compile(r"projects/[\w.~%-]+/merge_requests/[0-9]+/discussions\?per_page=[0-9]+&page=[0-9]+", re.ASCII),
    DIFFS,
    re.compile(r"projects/[\w.~%-]+/merge_requests/[0-9]+/(?:reviewers|closes_issues)", re.ASCII),
    re.compile(r"projects/[\w.~%-]+/merge_requests/[0-9]+/pipelines\?per_page=[0-9]+", re.ASCII),
    re.compile(r"projects/[\w.~%-]+/pipelines/[0-9]+/jobs\?scope=failed&per_page=[0-9]+", re.ASCII),
    re.compile(r"projects/[\w.~%-]+/jobs/[0-9]+/trace", re.ASCII),
    re.compile(r"projects/[\w.~%-]+/members/all/[0-9]+", re.ASCII),
    re.compile(r"user"),
]


def is_allowed(host: str, endpoint: str) -> bool:
    """True when `host` is a plain hostname and `endpoint` matches one of the read-only shapes."""
    return (
        bool(HOST.fullmatch(host))
        and not host.startswith("-")
        and ".." not in endpoint
        and not re.search(r"%2e", endpoint, re.IGNORECASE)
        and any(shape.fullmatch(endpoint) for shape in ENDPOINTS)
    )


@dataclass
class Result:
    """Outcome of one CLI run."""

    status: int
    stdout: str
    stderr: str


def _run(args: Sequence[str]) -> Result:
    res = subprocess.run(
        [shutil.which(CLI) or CLI, *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
        check=False,
    )
    return Result(res.returncode, res.stdout or "", res.stderr or "")


def _write(text: str) -> None:
    sys.stdout.write(text)


def _error(text: str) -> None:
    print(text, file=sys.stderr)


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    run: Callable[[Sequence[str]], Result] = _run
    write: Callable[[str], None] = _write
    error: Callable[[str], None] = _error


def first_line(stderr: str, fallback: str) -> str:
    """The first non-blank stderr line, trimmed to 300 chars; `fallback` when there is none."""
    line = next((candidate for candidate in stderr.split("\n") if candidate.strip()), fallback)
    return line.strip()[:300]


class UsageError(Exception):
    """Raised by the argument parser instead of exiting."""


def _usage_error(message: str) -> NoReturn:
    raise UsageError(message)


def new_paths(body: str) -> list[str] | None:
    """The `new_path` of each /diffs entry, or None when the body is not a complete JSON array of such entries."""
    try:
        entries = json.loads(body)
    except json.JSONDecodeError:
        return None
    if not isinstance(entries, list) or not all(
        isinstance(e, dict) and isinstance(e.get("new_path"), str) for e in entries
    ):
        return None
    return [e["new_path"] for e in entries]


def default_branch(body: str) -> str | None:
    """The `default_branch` of a project body, or None when the body is not a JSON object carrying one."""
    try:
        project = json.loads(body)
    except json.JSONDecodeError:
        return None
    branch = project.get("default_branch") if isinstance(project, dict) else None
    return branch if isinstance(branch, str) and branch else None


def _dumps(value: object) -> str:
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or Deps()
    parser = argparse.ArgumentParser(prog=LABEL, description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.error = _usage_error
    parser.add_argument("host")
    parser.add_argument("endpoint")
    try:
        args = parser.parse_args(argv)
    except UsageError:
        d.error(USAGE)
        return 2
    if not is_allowed(args.host, args.endpoint):
        d.error(USAGE)
        return 2
    res = d.run(["api", "--hostname", args.host, args.endpoint])
    if res.status != 0:
        d.error(first_line(res.stderr, f"glab exited {res.status}"))
        return 1
    if DIFFS.fullmatch(args.endpoint):
        paths = new_paths(res.stdout)
        if paths is None:
            d.error("/diffs response is not a JSON array of entries with new_path")
            return 1
        d.write(_dumps(paths))
        return 0
    if PROJECT.fullmatch(args.endpoint):
        branch = default_branch(res.stdout)
        if not branch:
            d.error("project response has no default_branch")
            return 1
        d.write(_dumps({"default_branch": branch}))
        return 0
    d.write(res.stdout)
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
