#!/usr/bin/env python3
"""Release candidates for update-changelog: patch, minor, and major versions from the latest release and change types.

CLI: `candidates --latest <x.y.z|none> --types <Added,Removed,...>`, JSON on stdout. Read-only.
Exit 0 = ok, 1 = invalid version, 2 = bad arguments.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Any

LABEL = "release-candidates"
CORE = re.compile(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:[-+].*)?", re.ASCII)
# A CalVer month may be zero-padded, which SemVer forbids.
PADDED_CALVER = re.compile(r"(2\d{3})\.(0[1-9])\.(0|[1-9]\d*)(?:[-+].*)?", re.ASCII)


def _fail(code: str, message: str, fix: str) -> dict[str, str]:
    return {"code": code, "message": message, "fix": fix}


def is_breaking(change_type: str) -> bool:
    """A type is breaking when it is `Removed`, `breaking`, or a Conventional Commit type ending in `!`."""
    return re.fullmatch(r"(removed|breaking)", change_type, re.IGNORECASE) is not None or change_type.endswith("!")


def _is_added(change_type: str) -> bool:
    return re.fullmatch(r"(added|feat)", change_type, re.IGNORECASE) is not None


def candidates(latest: str | None = None, types: Iterable[str] = ()) -> dict[str, Any]:
    """Return the version candidates for `latest` (`x.y.z`, pre-release and build parts dropped; None = no release yet).

    `types` are the change types since it.
    """
    listed = [t for t in (str(t).strip() for t in types) if t]
    breaking = any(is_breaking(t) for t in listed)
    added = any(_is_added(t) for t in listed)
    if not latest:
        return {
            "ok": True,
            "errors": [],
            "latest": None,
            "candidates": [
                {"bump": "initial", "version": "0.1.0", "reason": "first release, pre-1.0"},
                {"bump": "initial", "version": "1.0.0", "reason": "first release, stable"},
            ],
        }
    match = CORE.fullmatch(str(latest)) or PADDED_CALVER.fullmatch(str(latest))
    if not match:
        error = _fail("invalid-version", f'"{latest}" is not an x.y.z version', "pass the latest released version")
        return {"ok": False, "errors": [error]}
    major, minor, patch = int(match.group(1)), int(match.group(2)), int(match.group(3))
    zero = major == 0
    width = len(match.group(2))
    bumps = {
        "major": f"{major + 1}.0.0",
        "minor": f"{major}.{minor + 1:0{width}d}.0",
        "patch": f"{major}.{minor:0{width}d}.{patch + 1}",
    }
    # Major 0 shifts each level down one: breaking -> minor, everything else -> patch.
    picked: list[tuple[str, str]] = []
    if breaking:
        if zero:
            picked.append(("minor", "breaking or Removed change while the major version is 0"))
        else:
            picked.append(("major", "breaking or Removed change"))
    if added and not zero:
        picked.append(("minor", "Added change"))
    picked.append(("patch", "Added change while the major version is 0" if zero and added else "other changes"))
    out = [{"bump": bump, "version": bumps[bump], "reason": reason} for bump, reason in picked]
    return {"ok": True, "errors": [], "latest": f"{major}.{minor:0{width}d}.{patch}", "candidates": out}


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    log: Callable[[str], None]
    error: Callable[[str], None]


def real_deps() -> Deps:
    return Deps(print, lambda text: print(text, file=sys.stderr))


class _UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message: str):
        raise _UsageError(message)


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or real_deps()
    parser = _Parser(prog=LABEL, allow_abbrev=False)
    parser.add_argument("command")
    parser.add_argument("--latest")
    parser.add_argument("--types", default="")
    try:
        args, _extra = parser.parse_known_args(argv)
    except _UsageError:
        args = None
    if args is None or not argv or argv[0] != "candidates" or args.latest is None:
        d.error("usage: release_candidates.py candidates --latest <x.y.z|none> --types <Added,Removed,...>")
        return 2
    result = candidates(None if args.latest == "none" else args.latest, args.types.split(","))
    d.log(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
    return 0 if result["ok"] else 1


def entry() -> int:
    """Error boundary: an unexpected error prints one stderr line and exits 1."""
    try:
        return main(sys.argv[1:])
    except Exception as err:
        print(f"{LABEL}: {str(err).splitlines()[0][:300] if str(err) else type(err).__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(entry())
