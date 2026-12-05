#!/usr/bin/env python3
"""Read-only plan for setup-spec-kit: extension adds and priority fixes, missing skill dirs, missing `.gitignore` lines.

CLI: `plan_extensions.py [--wanted id=n,id=n] [--gitignore <path>]` runs `specify extension list --json`;
`--latest-tag` runs `git ls-remote`. JSON on stdout.
Exit 0 = plan printed; 1 = a check failed (`ok: false` on stdout); 2 = usage error.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, NoReturn

LABEL = "plan-extensions"
SPEC_KIT_REPO = "https://github.com/github/spec-kit.git"
# Ids and priorities from the skill Rules (lower number wins).
DEFAULT_WANTED = "agent-context=10,assess=20,bug=30"
# Lines from step 4 of the skill.
IGNORE_LINES = [
    ".specify/extensions/.cache/",
    ".specify/extensions/.backup/",
    ".specify/extensions/*/*.local.yml",
    ".specify/extensions/.registry",
]
# Skill dirs under `.claude/skills/` per source, from references/required-skills.md.
REQUIRED_SKILLS: dict[str, list[str]] = {
    "core": [
        "speckit-constitution",
        "speckit-specify",
        "speckit-clarify",
        "speckit-plan",
        "speckit-checklist",
        "speckit-tasks",
        "speckit-analyze",
        "speckit-implement",
        "speckit-converge",
    ],
    "assess": [
        "speckit-assess-intake",
        "speckit-assess-research",
        "speckit-assess-define",
        "speckit-assess-shape",
        "speckit-assess-decide",
    ],
    "bug": ["speckit-bug-assess", "speckit-bug-fix", "speckit-bug-test"],
}
USAGE = "usage: plan_extensions.py [--latest-tag | --wanted id=n,id=n --gitignore <path>]"
TAG_LINE = re.compile(r"\trefs/tags/(v([0-9]+)\.([0-9]+)\.([0-9]+))\Z")
WANTED_ENTRY = re.compile(r"([a-z0-9][a-z0-9-]*)=([0-9]+)")
_UNSET = object()


class PlanError(ValueError):
    """A malformed `--wanted` value or an unexpected `extension list` shape."""


class RunError(Exception):
    """A command that is missing, timed out, or exited non-zero."""


def latest_tag(text: str | None) -> str | None:
    """Highest `vX.Y.Z` tag in `git ls-remote --tags --refs` output, or None when none matches."""
    best: tuple[tuple[int, int, int], str] | None = None
    for line in (text or "").split("\n"):
        m = TAG_LINE.search(line.strip())
        if not m:
            continue
        nums = (int(m.group(2)), int(m.group(3)), int(m.group(4)))
        if best is None or nums > best[0]:
            best = (nums, m.group(1))
    return best[1] if best else None


def missing_skills(
    exists: Callable[[str], bool], skills: Mapping[str, Sequence[str]] | None = None
) -> dict[str, list[str]]:
    """Return the missing skill dir names per source; `exists(dir)` tells whether a dir is present."""
    table = REQUIRED_SKILLS if skills is None else skills
    missing = {source: [n for n in names if not exists(n)] for source, names in table.items()}
    return {source: names for source, names in missing.items() if names}


def parse_wanted(text: str | None) -> list[dict[str, Any]]:
    """Parse `id=n,id=n` into ordered `{id, priority}` entries; raise PlanError on a malformed entry."""
    entries: list[dict[str, Any]] = []
    for pair in (s.strip() for s in (text or "").split(",")):
        if not pair:
            continue
        m = WANTED_ENTRY.fullmatch(pair)
        if not m:
            raise PlanError(f'invalid --wanted entry "{pair}"; use id=number')
        entries.append({"id": m.group(1), "priority": int(m.group(2))})
    if not entries:
        raise PlanError("--wanted lists no extensions")
    if len({e["id"] for e in entries}) != len(entries):
        raise PlanError("--wanted repeats an id")
    return entries


def _number(value: Any) -> float:
    """JavaScript `Number(value)` for the JSON values a priority can hold; NaN when not numeric."""
    if value is _UNSET:
        return math.nan
    if value is None:
        return 0.0
    if isinstance(value, (bool, int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip() or 0)
        except ValueError:
            return math.nan
    return math.nan


def plan_extensions(list_json: Any, wanted: Sequence[Mapping[str, Any]]) -> dict[str, list[Any]]:
    """Plan from the parsed `extension list --json` (a list or `{extensions: [...]}`) and the `parse_wanted` result."""
    items = list_json.get("extensions") if isinstance(list_json, dict) else list_json
    if not isinstance(items, list):
        raise PlanError("extension list JSON is neither an array nor has an `extensions` array")
    have: dict[str, Any] = {}
    for item in items:
        if isinstance(item, dict) and isinstance(item.get("id"), str):
            have[item["id"]] = item.get("priority", _UNSET)
    plan: dict[str, list[Any]] = {"adds": [], "priorityFixes": [], "ok": []}
    for entry_ in wanted:
        ext_id, priority = entry_["id"], entry_["priority"]
        if ext_id not in have:
            plan["adds"].append({"id": ext_id, "priority": priority})
        elif _number(have[ext_id]) != priority:
            current = None if have[ext_id] is _UNSET else have[ext_id]
            plan["priorityFixes"].append({"id": ext_id, "from": current, "to": priority})
        else:
            plan["ok"].append(ext_id)
    return plan


def missing_ignore_lines(content: str | None, lines: Sequence[str] = IGNORE_LINES) -> list[str]:
    """Return the `lines` the ignore file text lacks, in order; `content` is None when the file is absent."""
    present = {line.strip() for line in (content or "").replace("\r\n", "\n").split("\n")}
    return [line for line in lines if line not in present]


def _run(cmd: str, args: Sequence[str]) -> str:
    try:
        result = subprocess.run(
            [shutil.which(cmd) or cmd, *args], capture_output=True, text=True, timeout=30, check=False
        )
    except FileNotFoundError as err:
        raise RunError(f"spawnSync {cmd} ENOENT") from err
    except subprocess.TimeoutExpired as err:
        raise RunError(f"spawnSync {cmd} ETIMEDOUT") from err
    if result.returncode != 0:
        raise RunError(f"Command failed: {cmd} {' '.join(args)}\n{result.stderr}")
    return result.stdout


def _read_file(path: str) -> str:
    return Path(path).read_bytes().decode("utf-8")


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    exists: Callable[[str], bool] = lambda p: Path(p).exists()
    read_file: Callable[[str], str] = _read_file
    run: Callable[[str, Sequence[str]], str] = _run
    cwd: Callable[[], str] = os.getcwd
    log: Callable[[str], None] = print
    error: Callable[[str], None] = lambda text: print(text, file=sys.stderr)


class _UsageError(Exception):
    """Raised by the parser for any usage problem; main prints USAGE and exits 2."""


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise _UsageError(message)


def _dumps(value: Any) -> str:
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


def _first_line(err: BaseException) -> str:
    return str(err).split("\n")[0]


def _outside(root: str, file: str) -> bool:
    try:
        rel = os.path.relpath(file, root)
    except ValueError:
        return True
    return rel == "." or rel.startswith("..") or os.path.isabs(rel)


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or Deps()
    parser = _Parser(prog=LABEL, allow_abbrev=False, add_help=False)
    parser.add_argument("--latest-tag", action="store_true")
    parser.add_argument("--wanted")
    parser.add_argument("--gitignore")
    try:
        args = parser.parse_args(argv)
        if args.latest_tag and (args.wanted is not None or args.gitignore is not None):
            raise _UsageError("--latest-tag stands alone")
    except _UsageError:
        d.error(USAGE)
        return 2
    if args.latest_tag:
        try:
            tag = latest_tag(d.run("git", ["ls-remote", "--tags", "--refs", SPEC_KIT_REPO]))
        except RunError as err:
            d.log(_dumps({"ok": False, "error": _first_line(err)}))
            return 1
        d.log(_dumps({"ok": True, "tag": tag} if tag else {"ok": False, "error": "no vX.Y.Z tag found"}))
        return 0 if tag else 1
    root = os.path.abspath(d.cwd())
    file = os.path.abspath(os.path.join(root, args.gitignore if args.gitignore is not None else ".gitignore"))
    if _outside(root, file):
        d.log(_dumps({"ok": False, "error": f"{file} is outside the project directory"}))
        return 1
    try:
        wanted = parse_wanted(args.wanted if args.wanted is not None else DEFAULT_WANTED)
        list_json = json.loads(d.run("specify", ["extension", "list", "--json"]))
        extensions = plan_extensions(list_json, wanted)
    except (PlanError, json.JSONDecodeError, RunError) as err:
        d.log(_dumps({"ok": False, "error": _first_line(err)}))
        return 1
    exists = d.exists(file)
    missing = missing_ignore_lines(d.read_file(file) if exists else None)
    skills = missing_skills(lambda n: d.exists(os.path.join(root, ".claude", "skills", n)))
    d.log(
        _dumps(
            {
                "ok": True,
                "extensions": extensions,
                "skills": {"missing": skills},
                "gitignore": {"file": file, "exists": exists, "missing": missing},
            }
        )
    )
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
