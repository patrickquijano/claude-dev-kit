#!/usr/bin/env python3
"""Package-dir and manager detector for setup-formatters.

Resolves the npm package dir, its manager, and the name for a missing package.json. Read-only.

CLI: `pm_detect.py --root <abs git root> [--cwd <abs dir>]`, JSON on stdout.
Exit 0 = detected; 2 = bad arguments.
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

LABEL = "pm-detect"
LOCKFILES = [
    ("pnpm-lock.yaml", "pnpm"),
    ("yarn.lock", "yarn"),
    ("bun.lock", "bun"),
    ("bun.lockb", "bun"),
    ("package-lock.json", "npm"),
]
MANAGERS = ("npm", "pnpm", "yarn", "bun")


def sanitize_name(dir_name: str) -> str:
    """Return the package name for a missing package.json.

    Lowercase dir name, runs of other characters to `-`, leading `.`, `_`, `-` trimmed, empty to `project`.
    """
    name = re.sub(r"[^a-z0-9._-]+", "-", str(dir_name).lower())
    return re.sub(r"^[._-]+", "", name) or "project"


def manager_from_field(field: object) -> str | None:
    """Manager name from a `packageManager` field (`pnpm@9.1.0+sha...` gives `pnpm`), or None when unrecognized."""
    name = field.split("@")[0] if isinstance(field, str) else ""
    return name if name in MANAGERS else None


def _exists(path: str) -> bool:
    return Path(path).exists()


def _read_file(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


def _error(text: str) -> None:
    print(text, file=sys.stderr)


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    exists: Callable[[str], bool] = _exists
    read_file: Callable[[str], str] = _read_file
    log: Callable[[str], None] = print
    error: Callable[[str], None] = _error
    realpath: Callable[[str], str] = os.path.realpath


def _read_json(file: str, deps: Deps) -> Any:
    """Parsed JSON, or None when the file is missing or invalid."""
    if not deps.exists(file):
        return None
    try:
        return json.loads(deps.read_file(file))
    except json.JSONDecodeError:
        return None


def _package_dir(root: str, cwd: str, deps: Deps) -> str:
    """The root for a workspace root, else the nearest dir with a package.json from cwd up to root, else the root."""
    root_json = _read_json(os.path.join(root, "package.json"), deps)
    if (isinstance(root_json, dict) and root_json.get("workspaces")) or deps.exists(
        os.path.join(root, "pnpm-workspace.yaml")
    ):
        return root
    directory = cwd
    while True:
        if deps.exists(os.path.join(directory, "package.json")):
            return directory
        parent = os.path.dirname(directory)
        if directory in (root, parent):
            return root
        directory = parent


def _lockfiles_in(directory: str, deps: Deps) -> list[tuple[str, str]]:
    return [(file, pm) for file, pm in LOCKFILES if deps.exists(os.path.join(directory, file))]


def detect_package(root: str, cwd: str, deps: Deps) -> dict[str, Any]:
    """Detect the package dir and manager; several managers' lockfiles in one dir give manager `unknown`."""
    directory = _package_dir(root, cwd, deps)
    pkg_json = _read_json(os.path.join(directory, "package.json"), deps)
    result: dict[str, Any] = {
        "dir": directory,
        "pkg": os.path.relpath(directory, root) if directory != root else ".",
        "packageJson": deps.exists(os.path.join(directory, "package.json")),
        "lockfiles": [],
    }
    if not result["packageJson"]:
        result["name"] = sanitize_name(os.path.basename(directory))
    from_field = manager_from_field(pkg_json.get("packageManager") if isinstance(pkg_json, dict) else None)
    if from_field:
        return {**result, "manager": from_field, "source": "packageManager"}
    for where in dict.fromkeys([directory, root]):
        found = _lockfiles_in(where, deps)
        if not found:
            continue
        managers = list(dict.fromkeys(pm for _, pm in found))
        lockfiles = [file for file, _ in found]
        manager = managers[0] if len(managers) == 1 else "unknown"
        return {**result, "manager": manager, "source": "lockfile", "lockfiles": lockfiles}
    return {**result, "manager": "npm", "source": "default"}


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or Deps()
    parser = argparse.ArgumentParser(prog=LABEL, description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.add_argument("--root")
    parser.add_argument("--cwd")
    args, _ = parser.parse_known_args(argv)
    root, cwd = args.root, args.cwd or args.root
    if not root or not os.path.isabs(root) or not os.path.isabs(cwd):
        d.error("usage: pm_detect.py --root <absolute git root> [--cwd <absolute dir>]")
        return 2
    # Git reports the resolved root, so a start directory reached through a symlink must resolve the same way.
    root, cwd = d.realpath(root), d.realpath(cwd)
    rel = os.path.relpath(cwd, root)
    if rel == ".." or rel.startswith(f"..{os.sep}") or os.path.isabs(rel):
        d.error("usage: pm_detect.py --cwd must be inside --root")
        return 2
    payload = {"ok": True, "errors": [], **detect_package(root, cwd, d)}
    d.log(json.dumps(payload, separators=(",", ":"), ensure_ascii=False))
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
