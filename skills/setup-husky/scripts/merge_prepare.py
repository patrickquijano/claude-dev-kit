#!/usr/bin/env python3
"""Merge the Husky `prepare` target into an existing `scripts.prepare` value for setup-husky.

CLI: `--pkg <pkg> [--existing <script> | --existing-file <abs path> | --package-json <abs path>]`
(`<pkg>` is `.` at the git root). JSON on stdout. The file forms keep the script out of a shell argument.
Exit 0 = merged; 2 = bad arguments. Reads a file only through `deps`, and only when given a path.
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePath
from typing import Any

LABEL = "merge-prepare"
# An `--existing-file` holds one short script line; a larger or multi-line file is never echoed.
MAX_EXISTING_BYTES = 4096
SOURCES = {"--existing": "existing", "--existing-file": "existing_file", "--package-json": "package_json"}
# Names as the old CLI reported them in its error text.
SOURCE_LABELS = {"existing_file": "existingFile", "package_json": "packageJson"}


class UsageError(Exception):
    """A bad command line; `main` reports it and returns 2, while any other error propagates."""


def _read_file(path: str) -> str:
    with open(path, encoding="utf-8", errors="replace", newline="") as handle:
        return handle.read()


def _realpath(path: str) -> str:
    return str(Path(path).resolve(strict=True))


def _tmpdirs() -> list[str]:
    return [tempfile.gettempdir(), os.path.join(os.sep, "tmp")]


def _error(line: str) -> None:
    print(line, file=sys.stderr)


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests. `realpath` raises FileNotFoundError for a missing path."""

    log: Callable[[str], None] = print
    error: Callable[[str], None] = _error
    read_file: Callable[[str], str] = _read_file
    realpath: Callable[[str], str] = _realpath
    tmpdirs: Callable[[], list[str]] = _tmpdirs


def _split(script: str | None) -> list[str]:
    return [s.strip() for s in str(script or "").split("&&") if s.strip()]


def _is_husky(segment: str) -> bool:
    return segment == "husky" or segment.startswith("husky ")


def target(pkg: str | None) -> str:
    """Return `husky` at the git root, else `cd <path up to the root> && husky <pkg>/.husky`."""
    clean = re.sub(r"^\./|/\Z", "", str(pkg or "").replace("\\", "/"))
    if not clean or clean == ".":
        return "husky"
    up = "/".join(".." for _ in clean.split("/"))
    return f"cd {up} && husky {clean}/.husky"


def merge_prepare(pkg: str | None, existing: str | None = None) -> dict[str, str]:
    """Return `{prepare, action}`, existing commands first; action is `set`, `unchanged`, `replaced`, or `merged`."""
    want = target(pkg)
    want_segments = _split(want)
    segments = _split(existing)
    if not segments:
        return {"prepare": want, "action": "set"}

    for i in range(len(segments) - len(want_segments) + 1):
        if all(segments[i + j] == s for j, s in enumerate(want_segments)):
            return {"prepare": " && ".join(segments), "action": "unchanged"}

    at = next((i for i, s in enumerate(segments) if _is_husky(s)), -1)
    if at == -1:
        return {"prepare": " && ".join([*segments, want]), "action": "merged"}
    start = at - 1 if at > 0 and re.match(r"cd\s", segments[at - 1]) else at
    return {"prepare": " && ".join([*segments[:start], want, *segments[at + 1 :]]), "action": "replaced"}


def read_prepare(text: str) -> str | None:
    """Return `scripts.prepare` of a `package.json` text; None when absent or not a string.

    Invalid JSON raises JSONDecodeError.
    """
    data = json.loads(text)
    scripts = data.get("scripts") if isinstance(data, dict) else None
    prepare = scripts.get("prepare") if isinstance(scripts, dict) else None
    return prepare if isinstance(prepare, str) else None


def parse_args(argv: Sequence[str]) -> dict[str, str]:
    """Parse `--pkg` and at most one existing-script source; raise UsageError on a bad command line."""
    out: dict[str, str] = {}
    for i in range(0, len(argv), 2):
        is_pkg = argv[i] == "--pkg"
        if not is_pkg and argv[i] not in SOURCES:
            raise UsageError(f"unknown argument {argv[i]}")
        if i + 1 >= len(argv):
            raise UsageError(f"{argv[i]} needs a value")
        out["pkg" if is_pkg else SOURCES[argv[i]]] = argv[i + 1]
    if "pkg" not in out:
        raise UsageError("--pkg is required")
    if sum(key in out for key in SOURCES.values()) > 1:
        raise UsageError("use only one of --existing, --existing-file, --package-json")
    for key in ("existing_file", "package_json"):
        if key not in out:
            continue
        if ".." in re.split(r"[\\/]", out[key]):
            raise UsageError(f"{SOURCE_LABELS[key]} must not contain a .. segment")
        if not (PurePath(out[key]).is_absolute() or out[key].startswith("/")):
            raise UsageError(f"{SOURCE_LABELS[key]} must be an absolute path")
    if "package_json" in out and not re.search(r"[\\/]package\.json\Z", out["package_json"]):
        raise UsageError("--package-json must end in /package.json")
    return out


def _inside_tmp(d: Deps, file: str) -> bool:
    """True when the real path of `file` sits inside a real temp directory; an unresolvable path is outside."""
    try:
        real = d.realpath(file)
    except FileNotFoundError:
        return False
    for directory in d.tmpdirs():
        try:
            base = d.realpath(directory)
        except FileNotFoundError:
            continue
        try:
            rel = PurePath(real).relative_to(base)
        except ValueError:
            continue
        if str(rel) != ".":
            return True
    return False


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or Deps()
    try:
        args = parse_args(argv)
    except UsageError as err:
        d.error(f"{LABEL}: {err}")
        return 2
    existing: str | None = args.get("existing")
    if "existing_file" in args:
        if not _inside_tmp(d, args["existing_file"]):
            d.error(f"{LABEL}: --existing-file must be a file inside the temp directory")
            return 2
        existing = d.read_file(args["existing_file"])
        if len(existing.encode("utf-8")) > MAX_EXISTING_BYTES or re.search(r"[\r\n]", existing.rstrip("\r\n")):
            d.error(f"{LABEL}: --existing-file must hold a single script line of at most {MAX_EXISTING_BYTES} bytes")
            return 2
    if "package_json" in args:
        try:
            existing = read_prepare(d.read_file(args["package_json"]))
        except json.JSONDecodeError as err:
            raise ValueError("--package-json is not valid JSON") from err
    result: dict[str, Any] = merge_prepare(args["pkg"], existing)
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
