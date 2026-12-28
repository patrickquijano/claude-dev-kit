#!/usr/bin/env python3
"""Tag candidates for create-github-release.

Reports the tag convention, the latest stable version, the pushed tags with no release, and the next patch, minor,
major, and pre-release tags, each flagged with whether the changelog has its section.
CLI: reads `{tags, releases, commits, labels, changelogVersions, today}` JSON on stdin; JSON on stdout.
Exit 0 = a plan, 1 = a stop code, 2 = bad arguments. No git or network access.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import cmp_to_key
from typing import Any, NoReturn

LABEL = "tag-plan"
USAGE = "usage: tag_plan.py < <json file>"
# Official SemVer 2.0.0 regex (semver.org), applied to a version string only.
# The one extension is a zero-padded CalVer month (`2026.01.0`).
SEMVER = re.compile(
    r"(0|[1-9]\d*)\.(0|[1-9]\d*|(?<=^2\d{3}\.)0[1-9])\.(0|[1-9]\d*)"
    r"(?:-((?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?"
    r"(?:\+([0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?",
    re.ASCII,
)
TODAY = re.compile(r"(\d{4})-(\d{2})-(\d{2})", re.ASCII)
DIGITS = re.compile(r"\d+", re.ASCII)
BREAKING_FOOTER = re.compile(r"^BREAKING[ -]CHANGE:", re.MULTILINE)
TYPE_NAME = re.compile(r"[a-z]+")
LETTER_START = re.compile(r"[a-z]", re.IGNORECASE)
CALVER_PADDED = re.compile(r"\d{4}\.0\d", re.ASCII)

Tag = dict[str, Any]


def valid_day(today: object) -> bool:
    """True for a `YYYY-MM-DD` string whose month is 1-12 and day is 1-31."""
    t = TODAY.fullmatch(today) if isinstance(today, str) else None
    return bool(t) and 1 <= int(t[2]) <= 12 and 1 <= int(t[3]) <= 31


def _fail(code: str, message: str, fix: str) -> dict[str, Any]:
    return {"ok": False, "code": code, "message": message, "fix": fix}


def parse_tag(tag: object) -> Tag | None:
    """`{tag, prefix, version, major, minor, patch, pre}` for a SemVer or CalVer tag with an optional `v`, else None."""
    text = "" if tag is None else str(tag).strip()
    if not text:
        return None
    prefix = "v" if text.startswith("v") and len(text) > 1 else ""
    rest = text[len(prefix) :]
    s = SEMVER.fullmatch(rest)
    if not s:
        return None
    return {
        "tag": text,
        "prefix": prefix,
        "version": rest.split("+")[0],
        "major": int(s[1]),
        "minor": int(s[2]),
        "patch": int(s[3]),
        "pre": s[4].split(".") if s[4] else [],
    }


def compare_tags(a: Tag, b: Tag) -> int:
    """SemVer precedence: negative when `a` is lower than `b`; a version with a pre-release is lower than without."""
    for k in ("major", "minor", "patch"):
        if a[k] != b[k]:
            return a[k] - b[k]
    if not a["pre"] or not b["pre"]:
        return len(b["pre"]) - len(a["pre"])
    for i in range(max(len(a["pre"]), len(b["pre"]))):
        x = a["pre"][i] if i < len(a["pre"]) else None
        y = b["pre"][i] if i < len(b["pre"]) else None
        if x is None:
            return -1
        if y is None:
            return 1
        if x == y:
            continue
        nx, ny = bool(DIGITS.fullmatch(x)), bool(DIGITS.fullmatch(y))
        if nx and ny:
            return int(x) - int(y)
        if nx != ny:
            return -1 if nx else 1
        return -1 if x < y else 1
    return 0


def _parsed(tags: Sequence[object]) -> list[Tag]:
    return [p for p in map(parse_tag, tags) if p]


def detect_convention(tags: Sequence[object]) -> dict[str, Any]:
    """The convention of the tags: `prefix` (`v`, empty, or None), `scheme` (`semver`/`calver`), pre-release `style`."""
    parsed = _parsed(tags)
    prefixes = {p["prefix"] for p in parsed}
    calver = bool(parsed) and all(2000 <= p["major"] < 3000 for p in parsed)
    style = next((p["pre"][0] for p in parsed if p["pre"] and LETTER_START.match(p["pre"][0])), "rc")
    return {
        "prefix": next(iter(prefixes)) if len(prefixes) == 1 else None,
        "scheme": "calver" if calver else "semver",
        "style": style,
        "parsed": len(parsed),
    }


def latest_stable(tags: Sequence[object]) -> Tag | None:
    """The highest non-pre-release tag, or None."""
    stable = sorted((p for p in _parsed(tags) if not p["pre"]), key=cmp_to_key(compare_tags))
    return stable[-1] if stable else None


def _conventional_type(header: str) -> dict[str, Any] | None:
    """The type and breaking flag of a Conventional Commits header (`type(scope)!: subject`), or None."""
    colon = header.find(": ")
    if colon < 0:
        return None
    head = header[:colon]
    breaking = head.endswith("!")
    if breaking:
        head = head[:-1]
    paren = head.find("(")
    if paren >= 0 and not head.endswith(")"):
        return None
    name = (head if paren < 0 else head[:paren]).lower()
    return {"name": name, "breaking": breaking} if TYPE_NAME.fullmatch(name) else None


def signals(commits: Sequence[object], labels: Sequence[object] = ()) -> dict[str, Any]:
    """Counts of breaking, feat, fix, and other commit subjects, plus the count per label.

    A `!:` header or a BREAKING CHANGE line is breaking.
    """
    out: dict[str, Any] = {"breaking": 0, "feat": 0, "fix": 0, "other": 0, "labels": {}}
    for c in commits:
        text = str(c)
        kind = _conventional_type(text.split("\n")[0])
        if (kind and kind["breaking"]) or BREAKING_FOOTER.search(text):
            out["breaking"] += 1
        elif kind and kind["name"] == "feat":
            out["feat"] += 1
        elif kind and kind["name"] == "fix":
            out["fix"] += 1
        else:
            out["other"] += 1
    for label in labels:
        out["labels"][label] = out["labels"].get(label, 0) + 1
    return out


def _next_pre(base: str, tags: Sequence[object], style: str) -> str:
    """The next pre-release of `base` after the highest existing one: `rc.1` to `rc.2`, none to `<style>.1`."""
    same = sorted(
        (p for p in _parsed(tags) if p["pre"] and f"{p['major']}.{p['minor']}.{p['patch']}" == base),
        key=cmp_to_key(compare_tags),
    )
    if not same:
        return f"{base}-{style}.1"
    pre = same[-1]["pre"]
    if DIGITS.fullmatch(pre[-1]):
        return f"{base}-{'.'.join([*pre[:-1], str(int(pre[-1]) + 1)])}"
    return f"{base}-{'.'.join(pre)}.1"


def _next_calver(latest: Tag | None, today: object, padded: bool) -> str | None:
    """CalVer `YYYY.MM.MICRO` for `today`: micro goes up in the same month as the latest tag, else restarts at 0."""
    t = TODAY.fullmatch(today) if isinstance(today, str) else None
    if not t:
        return None
    month = t[2] if padded else str(int(t[2]))
    same_month = bool(latest) and latest["major"] == int(t[1]) and latest["minor"] == int(t[2])
    return f"{t[1]}.{month}.{latest['patch'] + 1 if same_month and latest else 0}"


def candidates(
    tags: Sequence[object],
    convention: dict[str, Any],
    changelog_versions: Sequence[object] = (),
    today: object = None,
) -> list[dict[str, Any]]:
    """Candidates `{kind, version, tag, hasSection}`; `first` kinds with no stable tag, `calver` for CalVer repos."""
    latest = latest_stable(tags)
    prefix = convention["prefix"] if convention["prefix"] is not None else "v"
    versions: list[dict[str, str]] = []
    if convention["scheme"] == "calver":
        # Months 10 to 12 read the same padded or not, so only a month below 10 shows the repo's current style.
        below_ten = sorted((p for p in _parsed(tags) if p["minor"] < 10), key=cmp_to_key(compare_tags))
        padded = bool(below_ten) and bool(CALVER_PADDED.match(below_ten[-1]["version"]))
        nxt = _next_calver(latest, today, padded)
        if nxt:
            versions.append({"kind": "calver", "version": nxt})
    elif not latest:
        versions += [{"kind": "first", "version": "0.1.0"}, {"kind": "first", "version": "1.0.0"}]
    else:
        major, minor, patch = latest["major"], latest["minor"], latest["patch"]
        minor_base = f"{major}.{minor + 1}.0"
        versions += [
            {"kind": "patch", "version": f"{major}.{minor}.{patch + 1}"},
            {"kind": "minor", "version": minor_base},
            {"kind": "major", "version": f"{major + 1}.0.0"},
            {"kind": "prerelease", "version": _next_pre(minor_base, tags, convention["style"])},
        ]
    return [{**c, "tag": f"{prefix}{c['version']}", "hasSection": c["version"] in changelog_versions} for c in versions]


def unreleased_tags(
    tags: Sequence[object], releases: Sequence[object] = (), changelog_versions: Sequence[object] = ()
) -> list[dict[str, Any]]:
    """Pushed SemVer or CalVer tags with no release, newest first, as `{tag, version, pre, hasSection}`."""
    found = [p for p in _parsed(tags) if p["tag"] not in releases]
    found.sort(key=cmp_to_key(lambda a, b: compare_tags(b, a)))
    return [
        {
            "tag": p["tag"],
            "version": p["version"],
            "pre": bool(p["pre"]),
            "hasSection": p["version"] in changelog_versions,
        }
        for p in found
    ]


def plan_tags(data: object) -> dict[str, Any]:
    """The whole plan for the tag question; a stop code when the input is not usable."""
    src = data if isinstance(data, dict) else {}
    tags = src.get("tags")
    releases = src.get("releases", [])
    commits = src.get("commits", [])
    labels = src.get("labels", [])
    changelog_versions = src.get("changelogVersions", [])
    today = src.get("today")
    if not all(isinstance(v, list) for v in (tags, releases, commits, labels, changelog_versions)):
        return _fail(
            "bad-input",
            "`tags`, `releases`, `commits`, `labels`, `changelogVersions` must be arrays",
            "pass the JSON shape",
        )
    names = [t for t in tags if isinstance(t, str) and t]
    convention = detect_convention(names)
    if convention["scheme"] == "calver" and not valid_day(today):
        return _fail("bad-today", "`today` is not YYYY-MM-DD", "pass today as YYYY-MM-DD")
    latest = latest_stable(names)
    return {
        "ok": True,
        "convention": {k: convention[k] for k in ("prefix", "scheme", "style")},
        "latestStable": latest["tag"] if latest else None,
        "unreleased": unreleased_tags(names, [r for r in releases if isinstance(r, str)], changelog_versions),
        "candidates": candidates(names, convention, changelog_versions, today),
        "signals": signals(commits, labels),
    }


def _dumps(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _read_stdin() -> str:
    return sys.stdin.buffer.read().decode("utf-8")


def _error(text: str) -> None:
    print(text, file=sys.stderr)


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    read_stdin: Callable[[], str] = _read_stdin
    log: Callable[[str], None] = print
    error: Callable[[str], None] = _error


class _UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise _UsageError(message)


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or Deps()
    try:
        _Parser(prog=LABEL, add_help=False, allow_abbrev=False).parse_args(argv)
    except _UsageError:
        d.error(USAGE)
        return 2
    try:
        data = json.loads(d.read_stdin())
    except json.JSONDecodeError:
        d.log(_dumps(_fail("bad-json", "stdin is not valid JSON", "pass the JSON shape")))
        return 1
    res = plan_tags(data)
    d.log(_dumps(res))
    return 0 if res["ok"] else 1


def entry() -> int:
    """Error boundary: an unexpected error prints one stderr line and exits 1."""
    try:
        return main(sys.argv[1:])
    except Exception as err:
        print(f"{LABEL}: {str(err).splitlines()[0][:300] if str(err) else type(err).__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(entry())
