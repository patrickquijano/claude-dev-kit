#!/usr/bin/env python3
"""File-type inventory of every path git tracks or does not ignore.

Counts each path exactly once, so no type is missed or guessed. Read-only; `.env*` and key files are never opened.
Untracked paths under `node_modules/`, or under a `vendor/` that a package manager filled, are installed packages:
counted as skipped, never opened.

CLI: `file_types.py --root <abs git root>`, JSON on stdout.
Exit 0 = listed; 1 = git failed; 2 = bad arguments.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

LABEL = "file-types"
GIT_TIMEOUT = 60  # seconds; listing is local, so a longer run means a hung git
HEAD_BYTES = 8000  # the prefix git itself reads to tell a binary file from text
SECRET = re.compile(r"(^|/)(\.env[^/]*|[^/]+\.(pem|key|p12|pfx))$", re.IGNORECASE)  # named, never opened
SAMPLES = 3  # enough paths to recognize an unknown type without flooding the output
# What Go, Composer, and Bundler leave in `vendor/`; without it, the directory may hold the repo's own files.
VENDOR_PROOF = ("modules.txt", "autoload.php", "composer/", "bundle/")


def _list_files(root: str, *select: str) -> bytes:
    command = ["git", "-C", root, "ls-files", *select, "-z"]
    result = subprocess.run(command, capture_output=True, timeout=GIT_TIMEOUT, check=False)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.decode("utf-8", "replace").strip() or "git ls-files failed")
    return result.stdout


def _read_head(path: str) -> bytes | None:
    """First bytes of a regular file; None for a symlink, a submodule directory, or a deleted path."""
    target = Path(path)
    if target.is_symlink() or not target.is_file():
        return None
    with target.open("rb") as handle:
        return handle.read(HEAD_BYTES)


def _error(text: str) -> None:
    print(text, file=sys.stderr)


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    list_files: Callable[..., bytes] = _list_files
    read_head: Callable[[str], bytes | None] = _read_head
    log: Callable[[str], None] = print
    error: Callable[[str], None] = _error


def interpreter(head: bytes) -> str | None:
    """Interpreter name from a `#!` first line, without its path and version, or None."""
    if not head.startswith(b"#!"):
        return None
    words = head.splitlines()[0][2:].decode("utf-8", "replace").split()
    if words and os.path.basename(words[0]) == "env":
        words = [word for word in words[1:] if not word.startswith("-") and "=" not in word]
    if not words:
        return None
    return re.sub(r"[\d.]+$", "", os.path.basename(words[0])) or None


def classify(path: str, head: bytes | None) -> tuple[str, str]:
    """Return `(kind, key)`: skipped or binary, else by extension, else by shebang, else by file name."""
    if head is None:
        return "skipped", "symlink, submodule, or deleted"
    name = path.rsplit("/", 1)[-1]
    stem, dot, extension = name.rpartition(".")
    has_extension = bool(stem and dot and extension)
    if b"\0" in head:
        return "binary", extension.lower() if has_extension else name
    if has_extension:
        return "extension", extension.lower()
    shell = interpreter(head)
    return ("shebang", shell) if shell else ("name", name)


def vendor_dirs(paths: Iterable[str]) -> set[str]:
    """Each `vendor/` directory that holds what a package manager leaves there."""
    found = set()
    for path in paths:
        parts = path.split("/")
        for index, part in enumerate(parts[:-1], start=1):
            if part == "vendor" and "/".join(parts[index:]).startswith(VENDOR_PROOF):
                found.add("/".join(parts[:index]) + "/")
    return found


def in_package_dir(path: str, vendors: set[str]) -> bool:
    """Whether a directory of the path, not its file name, holds packages; `vendors` comes from `vendor_dirs`."""
    parts = path.split("/")[:-1]
    return "node_modules" in parts or any("/".join(parts[: i + 1]) + "/" in vendors for i in range(len(parts)))


def _split(raw: bytes) -> set[str]:
    return {os.fsdecode(path) for path in raw.split(b"\0") if path}


def inventory(root: str, deps: Deps) -> dict[str, Any]:
    """Group every listed path; the group counts add up to `total`."""
    tracked = _split(deps.list_files(root, "--cached"))
    paths = sorted(tracked | _split(deps.list_files(root, "--others", "--exclude-standard")))
    vendors = vendor_dirs(paths)
    groups: dict[tuple[str, str], list[str]] = {}
    for path in paths:
        if path not in tracked and in_package_dir(path, vendors):
            group = ("skipped", "untracked installed package")
        else:
            head = b"" if SECRET.search(path) else deps.read_head(os.path.join(root, path))
            group = classify(path, head)
        groups.setdefault(group, []).append(path)
    ordered = sorted(groups.items(), key=lambda item: (-len(item[1]), item[0]))
    return {
        "total": len(paths),
        "groups": [
            # An extension finds its files again; a shebang does not, so those paths are listed in full.
            {"kind": kind, "key": key, "count": len(found), "paths": found if kind == "shebang" else found[:SAMPLES]}
            for (kind, key), found in ordered
        ],
    }


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or Deps()
    parser = argparse.ArgumentParser(prog=LABEL, description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.add_argument("--root")
    args, _ = parser.parse_known_args(argv)
    if not args.root or not os.path.isabs(args.root):
        d.error("usage: file_types.py --root <absolute git root>")
        return 2
    d.log(json.dumps({"ok": True, "errors": [], **inventory(args.root, d)}, separators=(",", ":")))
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
