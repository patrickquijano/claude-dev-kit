#!/usr/bin/env python3
"""Validate a Conventional Branch name and append `-2`, `-3`, ... until neither a local nor an origin branch has it.

CLI: `--name <type/description> [--no-remote]`, run in the repo root. JSON on stdout.
Exit 0 = a free name; 1 = invalid, no free name, or origin could not be checked. Reads refs only.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass

LABEL = "branch-name"
MAX_LENGTH = 72
MAX_SUFFIX = 10
NAME = re.compile(r"^(feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert)/[a-z0-9-]+$")
BAD_SHAPE = re.compile(r"--|-$|/-")
URL_USERINFO = re.compile(r"([A-Za-z][A-Za-z0-9+.-]*://)[^/\s]*@")


def name_error(name: str) -> str | None:
    """Return None when `name` is `<type>/<lowercase-description>` of at most 72 chars; else the reason."""
    if not NAME.match(name) or BAD_SHAPE.search(name):
        return "not `<type>/<lowercase-hyphenated-description>` with a known type"
    if len(name) > MAX_LENGTH:
        return f"longer than {MAX_LENGTH} chars"
    return None


def free_name(name: str, taken: Callable[[str], bool]) -> str | None:
    """Return the first free name: `name`, then `name-2` ... `name-<MAX_SUFFIX + 1>`; None when all are taken.

    The base is truncated so that base plus suffix fits in MAX_LENGTH.
    """
    if not taken(name):
        return name
    for n in range(2, MAX_SUFFIX + 2):
        suffix = f"-{n}"
        candidate = name[: MAX_LENGTH - len(suffix)].rstrip("-") + suffix
        if not taken(candidate):
            return candidate
    return None


class RemoteCheckError(Exception):
    """`ls-remote` failed, so whether origin holds a name is unknown."""


def _git(args: Sequence[str], timeout: int) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], capture_output=True, text=True, timeout=timeout, check=False)


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    local_exists: Callable[[str], bool]
    remote_exists: Callable[[str], bool]
    log: Callable[[str], None]


def _local_exists(name: str) -> bool:
    return _git(["show-ref", "--verify", "--quiet", f"refs/heads/{name}"], 10).returncode == 0


def _remote_exists(name: str) -> bool:
    """A failed or timed-out `ls-remote` raises, so an unchecked name is never reported free."""
    try:
        result = _git(["ls-remote", "--heads", "origin", f"refs/heads/{name}"], 20)
    except subprocess.TimeoutExpired as err:
        raise RemoteCheckError("ls-remote timed out") from err
    if result.returncode != 0:
        lines = result.stderr.strip().splitlines()
        error = URL_USERINFO.sub(r"\1", lines[0])[:300] if lines else f"ls-remote exited {result.returncode}"
        raise RemoteCheckError(error)
    return result.stdout.strip() != ""


def real_deps() -> Deps:
    return Deps(_local_exists, _remote_exists, print)


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or real_deps()
    parser = argparse.ArgumentParser(prog=LABEL, description=__doc__.splitlines()[0])
    parser.add_argument("--name", default="")
    parser.add_argument("--no-remote", action="store_true")
    args = parser.parse_args(argv)

    reason = name_error(args.name)
    if reason:
        d.log(json.dumps({"ok": False, "code": "invalid-name", "message": f"{args.name}: {reason}"}))
        return 1
    try:
        free = free_name(args.name, lambda n: d.local_exists(n) or (not args.no_remote and d.remote_exists(n)))
    except RemoteCheckError as err:
        message = f"cannot check origin for {args.name}: {err}"
        d.log(json.dumps({"ok": False, "code": "remote-check-failed", "message": message}))
        return 1
    if free is None:
        message = f"{MAX_SUFFIX} suffixes of {args.name} are taken"
        d.log(json.dumps({"ok": False, "code": "suffix-cap", "message": message}))
        return 1
    d.log(json.dumps({"ok": True, "name": free, "renamed": free != args.name}))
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
