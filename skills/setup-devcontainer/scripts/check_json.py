#!/usr/bin/env python3
"""JSON syntax check for setup-devcontainer; the file is read here and never embedded in a command.

CLI: `check_json.py <absolute path>` prints nothing when the file parses as JSON.
Exit 0 = valid; 1 = invalid or unreadable; 2 = bad arguments, a path outside CLAUDE_PROJECT_DIR (default: cwd),
or a missing project directory.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import NoReturn

LABEL = "check-json"
PATH_OK = re.compile(r"[A-Za-z0-9._/-]+")
USAGE = "usage: check_json.py <absolute path matching ^[A-Za-z0-9._/-]+$ with no .. segment>"


def is_safe_path(path: str) -> bool:
    """True for an absolute path of safe characters with no `..` segment."""
    return path.startswith("/") and bool(PATH_OK.fullmatch(path)) and ".." not in path.split("/")


def is_inside(root: str, target: str) -> bool:
    """True when `target` is strictly inside `root`."""
    try:
        rel = os.path.relpath(target, root)
    except ValueError:
        return False
    return rel != "." and rel != ".." and not rel.startswith(".." + os.sep) and not os.path.isabs(rel)


def _read_file(path: str) -> str:
    return Path(path).read_bytes().decode("utf-8", errors="replace")


def _realpath(path: str) -> str:
    return str(Path(path).resolve(strict=True))


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    read_file: Callable[[str], str] = _read_file
    realpath: Callable[[str], str] = _realpath
    env: Mapping[str, str] = field(default_factory=lambda: os.environ)
    cwd: Callable[[], str] = os.getcwd
    error: Callable[[str], None] = lambda text: print(text, file=sys.stderr)


def resolve_real(d: Deps, path: str) -> str:
    """Real path of `path`; a missing path resolves its parent and keeps its name so the read reports it."""
    try:
        return d.realpath(path)
    except FileNotFoundError:
        parent = os.path.dirname(path)
        if parent == path:
            return path
        return os.path.join(resolve_real(d, parent), os.path.basename(path))


def _reject_constant(name: str) -> NoReturn:
    raise json.JSONDecodeError(f"{name} is not valid JSON", name, 0)


class _UsageError(Exception):
    """Raised by the parser for any usage problem; main prints USAGE and exits 2."""


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise _UsageError(message)


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code. A parse failure reports only the path, never the file contents."""
    d = deps or Deps()
    parser = _Parser(prog=LABEL, add_help=False)
    parser.add_argument("path", nargs=1)
    try:
        path = parser.parse_args(argv).path[0]
    except _UsageError:
        d.error(USAGE)
        return 2
    if not is_safe_path(path):
        d.error(USAGE)
        return 2
    try:
        project_dir = d.env.get("CLAUDE_PROJECT_DIR")
        root = d.realpath(project_dir if project_dir is not None else d.cwd())
    except FileNotFoundError:
        d.error(f"{LABEL}: project directory not found")
        return 2
    target = resolve_real(d, path)
    if not is_inside(root, target):
        d.error(f"{LABEL}: path resolves outside the project directory")
        return 2
    try:
        json.loads(d.read_file(target), parse_constant=_reject_constant)
    except json.JSONDecodeError:
        d.error(f"{LABEL}: {path} is not valid JSON")
        return 1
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
