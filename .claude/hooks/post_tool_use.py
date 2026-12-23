#!/usr/bin/env python3
"""PostToolUse hook: format and lint a file Claude edits, check plugin structure, and advise on tests that may pin it.

Reads the hook event JSON object on stdin. A file in the project that exists and is not gitignored is formatted in
place and linted. A file under a plugin path also gets `claude plugin validate --strict .` (never the LLM-graded eval).
Every step runs; the failures go to stderr together with exit 2 so Claude fixes them. A reformatted file and the tests
that mention an edited skill or agent are reported as context. This gate fails closed: an unexpected error also exits 2.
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

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))

from hook_io import MAX, Result, context_output, dumps, project_dir, read_json_stdin, run_main, spawn, write_stdout

PATHS = ("skills", "commands", "agents", "evals", "hooks", ".claude-plugin")
TIMEOUT = 100
FIX_THE_CAUSE = "Fix the cause; never disable a rule or add an ignore."
GIT_TIMEOUT = 10
STEP_TIMEOUT = 20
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


def _read_bytes(path: str) -> bytes:
    return Path(path).read_bytes()


def _realpath(path: str) -> str:
    return str(Path(path).resolve(strict=True))


def _spawn(cwd: str, env: Mapping[str, str]) -> Result:
    claude = shutil.which("claude", path=env.get("PATH")) or "claude"
    return spawn(claude, ["plugin", "validate", "--strict", "."], cwd, TIMEOUT, {**env, "NO_COLOR": "1"})


def _run(name: str, args: list[str], cwd: str, timeout: int, env: Mapping[str, str]) -> Result:
    """Run a tool, taking it from the project's `node_modules/.bin` before `PATH`."""
    search = os.pathsep.join([os.path.join(cwd, "node_modules", ".bin"), env.get("PATH", os.defpath)])
    tool = shutil.which(name, path=search) or name
    return spawn(tool, args, cwd, timeout, {**env, "NO_COLOR": "1"})


def _stderr(text: str) -> None:
    sys.stderr.write(text)


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    spawn: Callable[[str, Mapping[str, str]], Result] = _spawn
    run: Callable[[str, list[str], str, int, Mapping[str, str]], Result] = _run
    exists: Callable[[str], bool] = os.path.isfile
    read_bytes: Callable[[str], bytes] = _read_bytes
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


def checkable(rel: str, cwd: str, deps: Deps | None = None) -> bool:
    """Whether to format and lint a project file: it exists, is not under `.git/`, and is not gitignored.

    Raises RuntimeError when git cannot answer, so the gate fails closed.
    """
    d = deps or Deps()
    if ".git" in re.split(r"[\\/]", rel) or not d.exists(os.path.join(cwd, rel)):
        return False
    res = d.run("git", ["check-ignore", "-q", "--", rel], cwd, GIT_TIMEOUT, d.env)
    if res.status in (0, 1):
        return res.status == 1
    raise RuntimeError(f"git check-ignore failed: {res.error or res.err.strip()}")


def steps(rel: str) -> list[tuple[str, list[str]]]:
    """Format and lint commands for one file, in the order they run."""
    # The `./` keeps a file name that starts with `-` from being read as an option.
    target = os.path.join(".", rel)
    prettier = ("prettier", ["--write", "--ignore-unknown", target])
    suffix = os.path.splitext(rel)[1].lower()
    if suffix == ".py":
        return [
            ("ruff", ["format", "--force-exclude", target]),
            ("ruff", ["check", "--force-exclude", target]),
        ]
    if suffix == ".md":
        # `:` makes markdownlint-cli2 take the path literally instead of as a glob.
        return [prettier, ("markdownlint-cli2", ["--no-globs", "--fix", f":{rel}"])]
    if suffix in (".yaml", ".yml"):
        return [prettier, ("yamlfmt", [target]), ("yamllint", ["--strict", target])]
    return [prettier]


def format_and_lint(rel: str, cwd: str, deps: Deps | None = None) -> list[str]:
    """Run every step for one file; return one report per failed step."""
    d = deps or Deps()
    reports = []
    for name, args in steps(rel):
        res = d.run(name, args, cwd, STEP_TIMEOUT, d.env)
        if res.status == 0:
            continue
        command = " ".join([name, *args])
        if isinstance(res.error, TimeoutError):
            reports.append(f"{command} timed out after {STEP_TIMEOUT} s")
        elif res.error:
            reports.append(f"{name} could not run: {res.error}")
        else:
            out = "\n".join(p for p in (res.out, res.err) if p).strip()
            reports.append(f"{command} failed (exit {res.status}):\n{out}")
    return reports


def _clip(text: str, limit: int) -> str:
    """Cut text to `limit` characters, keeping its first line and its tail."""
    if len(text) <= limit:
        return text
    head = text.split("\n", 1)[0][: limit // 2]
    return f"{head}\n…{text[-(limit - len(head) - 2) :]}"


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
    """Return the exit code: 2 when a format, lint, or validation step reports a problem, else 0."""
    d = deps or Deps()
    event = d.read_json_stdin()
    cwd = project_dir(event, env=d.env, realpath=d.realpath)
    tool_input = event.get("tool_input")
    work = plan(tool_input.get("file_path") if isinstance(tool_input, dict) else None, cwd, d.realpath)
    if not work:
        return 0
    reports: list[str] = []
    notes: list[str] = []
    if checkable(work.rel, cwd, d):
        path = os.path.join(cwd, work.rel)
        before = d.read_bytes(path)
        reports = format_and_lint(work.rel, cwd, d)
        if d.read_bytes(path) != before:
            notes.append(f"{work.rel} was reformatted by the hook; re-read it before editing it again.")
    if work.validate:
        report = validate(cwd, d)
        if report:
            reports.append(report)
    if reports:
        limit = (MAX - 500) // len(reports)
        d.stderr("\n\n".join([*(_clip(r, limit) for r in reports), FIX_THE_CAUSE, *notes]))
        return 2
    pinned = find_pin_tests(cwd, work.pin, d) if work.pin else []
    if pinned:
        notes.append(
            f"{work.rel} changed; these tests mention it and may pin its old wording: {', '.join(pinned)}. "
            "Update pinned assertions in the same change."
        )
    if notes:
        d.stdout(dumps(context_output("PostToolUse", "\n".join(notes))))
    return 0


def entry() -> int:
    """Error boundary: an unexpected error prints one stderr line and also exits 2 (fails closed)."""
    return run_main(main, label="post-tool-use (validate)", fail_code=2)


if __name__ == "__main__":
    sys.exit(entry())
