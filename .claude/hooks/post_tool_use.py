#!/usr/bin/env python3
"""PostToolUse hook: structural plugin check after Claude edits a plugin file, plus advice on tests that may pin it.

Reads the hook event JSON object on stdin. Runs `claude plugin validate --strict .` (never the LLM-graded eval) for
a file under a plugin path; a nonzero exit goes to stderr with exit 2 so Claude fixes it. An edited skill or agent also
prints advice listing tests that mention it. This gate fails closed: an unexpected error also exits 2.
"""

from __future__ import annotations

import os
import re
import shutil
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hooks" / "scripts" / "lib"))

from hook_io import MAX, Result, context_output, dumps, project_dir, read_json_stdin, run_main, spawn, write_stdout

PATHS = ("skills", "commands", "agents", "evals", "hooks", ".claude-plugin")
TIMEOUT = 100
MAX_PIN_TESTS = 8


class Entry(NamedTuple):
    """A directory entry: its name and whether it is a directory (symlinks are not followed)."""

    name: str
    is_dir: bool


class Plan(NamedTuple):
    """The hook's work for one edited file: its project-relative path, whether to validate, and the pin hint."""

    rel: str
    validate: bool
    pin: str | None = None


def _readdir(path: str) -> list[Entry]:
    with os.scandir(path) as it:
        return [Entry(e.name, e.is_dir(follow_symlinks=False)) for e in it]


def _read_text(path: str) -> str:
    return Path(path).read_text(encoding="utf-8", errors="replace")


def _realpath(path: str) -> str:
    return str(Path(path).resolve(strict=True))


def _spawn(cwd: str, env: Mapping[str, str]) -> Result:
    claude = shutil.which("claude", path=env.get("PATH")) or "claude"
    return spawn(claude, ["plugin", "validate", "--strict", "."], cwd, TIMEOUT, {**env, "NO_COLOR": "1"})


def _stderr(text: str) -> None:
    sys.stderr.write(text)


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    spawn: Callable[[str, Mapping[str, str]], Result] = _spawn
    env: Mapping[str, str] = field(default_factory=lambda: os.environ)
    realpath: Callable[[str], str] = _realpath
    readdir: Callable[[str], list[Entry]] = _readdir
    read_text: Callable[[str], str] = _read_text
    read_json_stdin: Callable[[], dict[str, Any]] = read_json_stdin
    stdout: Callable[[str], None] = write_stdout
    stderr: Callable[[str], None] = _stderr


def _real_target(path: str, realpath: Callable[[str], str]) -> str:
    """Resolve symlinks so a link cannot point outside the project; a missing file keeps its path."""
    try:
        return realpath(path)
    except FileNotFoundError:
        return path


def pin_name(parts: list[str]) -> str | None:
    """Skill or agent name an edited path belongs to (`skills/<name>/...`, `agents/<name>.md`), else None."""
    if parts[0] == "skills" and len(parts) > 2:
        return parts[1]
    if parts[0] == "agents" and len(parts) == 2 and parts[1].endswith(".md"):
        return parts[1][:-3]
    return None


def plan(file: object, cwd: str, realpath: Callable[[str], str] = _realpath) -> Plan | None:
    """Plan the work for one edited file, or None when it is empty or outside the project.

    `cwd` must already be a real path (`project_dir`).
    """
    if not isinstance(file, str) or not file:
        return None
    try:
        rel = os.path.relpath(_real_target(os.path.join(cwd, file), realpath), cwd)
    except ValueError:
        return None  # a different drive on Windows: outside the project
    if rel == "." or rel.startswith("..") or os.path.isabs(rel):
        return None
    parts = re.split(r"[\\/]", rel)
    return Plan(rel, parts[0] in PATHS, pin_name(parts))


def _mentions(text: str, needles: list[str]) -> bool:
    for needle in needles:
        i = text.find(needle)
        while i != -1:
            after = text[i + len(needle) : i + len(needle) + 1]
            if not re.match(r"[\w-]", after):
                return True
            i = text.find(needle, i + 1)
    return False


def _is_test_file(name: str) -> bool:
    return name.endswith(".test.mjs") or (name.startswith("test_") and name.endswith(".py"))


def find_pin_tests(cwd: str, name: str, deps: Deps | None = None) -> list[str]:
    """List up to MAX_PIN_TESTS test files under `tests/` that mention `skills/<name>` or `agents/<name>`.

    A text search finds candidates, not changed wording.
    """
    d = deps or Deps()
    needles = [f"skills/{name}", f"agents/{name}"]
    found: list[str] = []

    def walk(directory: str) -> None:
        try:
            entries = d.readdir(directory)
        except FileNotFoundError:
            return
        for entry in sorted(entries, key=lambda e: e.name):
            if len(found) >= MAX_PIN_TESTS:
                return
            path = os.path.join(directory, entry.name)
            if entry.is_dir:
                walk(path)
            elif _is_test_file(entry.name) and _mentions(d.read_text(path), needles):
                found.append(os.path.relpath(path, cwd))

    walk(os.path.join(cwd, "tests"))
    return found


def validate(cwd: str, deps: Deps | None = None) -> str | None:
    """Run the strict plugin validation; return the report when it exits nonzero, else None."""
    d = deps or Deps()
    res = d.spawn(cwd, d.env)
    if res.status == 0:
        return None
    if isinstance(res.error, TimeoutError):
        return f"claude plugin validate --strict . timed out after {TIMEOUT} s"
    if res.error:
        return f"claude CLI could not run: {res.error}"
    out = "\n".join(p for p in (res.out, res.err) if p).strip()
    return (
        f"claude plugin validate --strict . failed (exit {res.status}):\n{out[-MAX:]}\n"
        "Fix every error and warning; validation re-runs after the next plugin file edit."
    )


def main(deps: Deps | None = None) -> int:
    """Return the exit code: 2 when validation reports a problem, else 0."""
    d = deps or Deps()
    event = d.read_json_stdin()
    cwd = project_dir(event, env=d.env, realpath=d.realpath)
    tool_input = event.get("tool_input")
    work = plan(tool_input.get("file_path") if isinstance(tool_input, dict) else None, cwd, d.realpath)
    if not work:
        return 0
    if work.validate:
        report = validate(cwd, d)
        if report:
            d.stderr(report)
            return 2
    pinned = find_pin_tests(cwd, work.pin, d) if work.pin else []
    if pinned:
        advice = (
            f"{work.rel} changed; these tests mention it and may pin its old wording: {', '.join(pinned)}. "
            "Update pinned assertions in the same change."
        )
        d.stdout(dumps(context_output("PostToolUse", advice)))
    return 0


def entry() -> int:
    """Error boundary: an unexpected error prints one stderr line and also exits 2 (fails closed)."""
    return run_main(main, label="post-tool-use (validate)", fail_code=2)


if __name__ == "__main__":
    sys.exit(entry())
