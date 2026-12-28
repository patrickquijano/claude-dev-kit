#!/usr/bin/env python3
"""Release candidates for update-changelog: patch, minor, and major versions from the latest release and change types.

A CalVer latest release gets the next date version instead.

CLI: `candidates --latest <x.y.z|none> --types <Added,Removed,...>`, JSON on stdout. Read-only.
Exit 0 = ok, 1 = invalid version or date, 2 = bad arguments.
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Any

LABEL = "release-candidates"
CORE = re.compile(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:[-+].*)?", re.ASCII)
# `YYYY.MM[.MICRO]`: the month may be zero-padded, which SemVer forbids; the micro may not,
# as in create-github-release's tag parser.
CALVER = re.compile(r"(2\d{3})\.(0?[1-9]|1[0-2])(?:\.(0|[1-9]\d*))?(?:[-+].*)?", re.ASCII)
TODAY = re.compile(r"(\d{4})-(0[1-9]|1[0-2])-(?:0[1-9]|[12]\d|3[01])", re.ASCII)


def _fail(code: str, message: str, fix: str) -> dict[str, str]:
    return {"code": code, "message": message, "fix": fix}


def is_breaking(change_type: str) -> bool:
    """A type is breaking when it is `Removed`, `breaking`, or a Conventional Commit type ending in `!`."""
    return re.fullmatch(r"(removed|breaking)", change_type, re.IGNORECASE) is not None or change_type.endswith("!")


def _is_added(change_type: str) -> bool:
    return re.fullmatch(r"(added|feat)", change_type, re.IGNORECASE) is not None


def _calver_candidates(latest: re.Match[str], today: str | None) -> dict[str, Any]:
    """The next date version for `today`: micro goes up in the same month as `latest`, else restarts."""
    now = TODAY.fullmatch(today) if isinstance(today, str) else None
    if not now:
        error = _fail("invalid-today", f'"{today}" is not a YYYY-MM-DD date', "pass today's date as YYYY-MM-DD")
        return {"ok": False, "errors": [error]}
    year, month, micro = latest.groups()
    same_month = (int(year), int(month)) == (int(now[1]), int(now[2]))
    # A two-part latest stays two-part until a second release in its month.
    tail = "" if micro is None else ".0"
    if same_month:
        tail = f".{int(micro or 0) + 1}"
    reason = "next CalVer version for today"
    # A latest month of 10 to 12 reads the same padded or not, so a one-digit month today has two forms.
    if int(month) >= 10 and int(now[2]) < 10:
        forms = [(now[2], f"{reason}, zero-padded month"), (str(int(now[2])), f"{reason}, unpadded month")]
    else:
        forms = [(now[2] if month.startswith("0") else str(int(now[2])), reason)]
    out = [{"bump": "calver", "version": f"{now[1]}.{form}{tail}", "reason": why} for form, why in forms]
    shown = f"{year}.{month}" if micro is None else f"{year}.{month}.{micro}"
    return {"ok": True, "errors": [], "latest": shown, "candidates": out}


def candidates(latest: str | None = None, types: Iterable[str] = (), today: str | None = None) -> dict[str, Any]:
    """Return the version candidates for `latest` (`x.y.z`, pre-release and build parts dropped; None = no release yet).

    `types` are the change types since it. A CalVer `latest` (`YYYY.MM[.MICRO]`) ignores them and needs `today`
    (`YYYY-MM-DD`).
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
    calver = CALVER.fullmatch(str(latest))
    if calver:
        return _calver_candidates(calver, today)
    match = CORE.fullmatch(str(latest))
    if not match:
        error = _fail("invalid-version", f'"{latest}" is not an x.y.z version', "pass the latest released version")
        return {"ok": False, "errors": [error]}
    major, minor, patch = int(match.group(1)), int(match.group(2)), int(match.group(3))
    zero = major == 0
    bumps = {
        "major": f"{major + 1}.0.0",
        "minor": f"{major}.{minor + 1}.0",
        "patch": f"{major}.{minor}.{patch + 1}",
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
    return {"ok": True, "errors": [], "latest": f"{major}.{minor}.{patch}", "candidates": out}


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    log: Callable[[str], None]
    error: Callable[[str], None]
    today: Callable[[], str]


def real_deps() -> Deps:
    return Deps(print, lambda text: print(text, file=sys.stderr), lambda: datetime.date.today().isoformat())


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
    result = candidates(None if args.latest == "none" else args.latest, args.types.split(","), d.today())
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
