#!/usr/bin/env python3
"""Untracked-file check for cherry-pick-commits: local untracked files that are in the way of a cherry-pick.

Reads the paths the commits touch, checks which of them already exist locally, and lists the untracked files there.
Ignored files count too: git overwrites one without asking, and an earlier pick can add the pattern that ignores it.
CLI: `untracked_paths.py <root> <full sha>...` prints JSON.
Each sha is 40 or 64 lowercase hex characters. Reads only.
Exit 0 = paths, 1 = git-error, 2 = bad arguments.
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
from itertools import batched
from typing import Any, NoReturn

LABEL = "untracked-paths"
USAGE = "usage: untracked_paths.py <root> <full sha>..."
# Listing everything under a large untracked directory takes far longer than a plain ref read.
TIMEOUT_SECONDS = 60
# One git run per 200 pathspecs keeps the command line within the system's argument length limit.
MAX_SPECS = 200
SHA = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")


def split_paths(text: str) -> list[str]:
    """Split NUL-separated git output into unique paths, in the order git printed them."""
    return list(dict.fromkeys(path for path in text.split("\x00") if path))


@dataclass
class Result:
    """Outcome of one git run."""

    status: int
    stdout: str
    stderr: str


def _decode(data: bytes) -> str:
    # `surrogateescape` lets a file name that is not UTF-8 round-trip between the git runs.
    return data.decode("utf-8", "surrogateescape")


def _run(args: Sequence[str]) -> Result:
    # Bytes instead of the project rule's `text=True`: text mode turns a carriage return in a name into a line break.
    res = subprocess.run(["git", *args], capture_output=True, timeout=TIMEOUT_SECONDS, check=False)
    return Result(res.returncode, _decode(res.stdout), _decode(res.stderr))


def _is_real_dir(path: str) -> bool:
    return os.path.isdir(path) and not os.path.islink(path)


def _error(text: str) -> None:
    print(text, file=sys.stderr)


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    run: Callable[[Sequence[str]], Result] = _run
    lexists: Callable[[str], bool] = os.path.lexists
    is_real_dir: Callable[[str], bool] = _is_real_dir
    log: Callable[[str], None] = print
    error: Callable[[str], None] = _error


def blocking_path(root: str, path: str, deps: Deps) -> str | None:
    """Return the entry to list for the local entry that `path` would replace, else None.

    That is the outermost parent directory holding `.git`, else a non-directory parent, else `path` itself.
    """
    parts = path.split("/")
    nested = None
    for end in range(1, len(parts)):
        prefix = "/".join(parts[:end])
        local = os.path.join(root, prefix)
        if deps.lexists(local):
            # Git does not look beyond a symbolic link, so nothing deeper is checked.
            if not deps.is_real_dir(local):
                return nested or prefix
            # `ls-files` lists nothing for a path inside an untracked nested repository, only the repository itself.
            if nested is None and deps.lexists(os.path.join(root, f"{prefix}/.git")):
                nested = prefix
    return (nested or path) if deps.lexists(os.path.join(root, path)) else None


class UsageError(Exception):
    """Raised by the argument parser instead of exiting."""


def _usage_error(message: str) -> NoReturn:
    raise UsageError(message)


def _dumps(value: dict[str, Any]) -> str:
    # ASCII output: a lone surrogate from a non-UTF-8 name cannot be printed as it is.
    return json.dumps(value, separators=(",", ":"))


def error_line(res: Result) -> str:
    """Return the first non-empty stderr line of a failed run, else its exit code."""
    return next((line.strip() for line in res.stderr.split("\n") if line.strip()), f"git exited {res.status}")


def _git_error(res: Result, deps: Deps) -> int:
    deps.log(_dumps({"ok": False, "code": "git-error", "message": error_line(res)}))
    return 1


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or Deps()
    parser = argparse.ArgumentParser(prog=LABEL, description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.error = _usage_error
    parser.add_argument("root")
    parser.add_argument("shas", nargs="+")
    try:
        args = parser.parse_args(argv)
    except UsageError:
        d.error(USAGE)
        return 2
    if not (args.root and all(SHA.fullmatch(sha) for sha in args.shas)):
        d.error(USAGE)
        return 2
    git = ["-C", args.root]
    # `log.showSignature` would print signature text into stdout.
    # `--diff-filter=d` leaves out deleted paths, because a deletion overwrites no untracked file.
    selection = ["-z", "--no-show-signature", "--no-walk", "--name-only", "--diff-filter=d", "--format="]
    log = d.run([*git, "log", *selection, *args.shas, "--"])
    if log.status != 0:
        return _git_error(log, d)
    found = (blocking_path(args.root, path, d) for path in split_paths(log.stdout))
    candidates = list(dict.fromkeys(path for path in found if path is not None))
    # `icase`: on a case-insensitive disk a picked file `X` replaces a local directory `x`.
    specs = [f":(literal,icase){path}" for path in candidates]
    paths: dict[str, None] = {}
    for chunk in batched(specs, MAX_SPECS):
        # No exclude option, so ignored and plain untracked files are both listed.
        listed = d.run([*git, "ls-files", "-z", "--others", "--", *chunk])
        if listed.status != 0:
            return _git_error(listed, d)
        paths.update(dict.fromkeys(split_paths(listed.stdout)))
    d.log(_dumps({"ok": True, "paths": list(paths)}))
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
