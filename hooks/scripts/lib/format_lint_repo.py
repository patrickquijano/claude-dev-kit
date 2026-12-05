"""Stop hook logic: format and lint the whole repository with the tools in `tools.py`, one file-type group at a time.

Not a CLI. A group runs only when its files or tool configs changed since its last run; remaining issues continue
Claude with the failures (`hooks/scripts/stop.py` prints the returned object as JSON).
"""

from __future__ import annotations

import contextlib
import errno
import hashlib
import json
import os
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from git_state import git, state_path
from hook_io import Result, project_dir, stop_output
from tools import (
    FILE,
    GROUPS,
    WIN_UNSAFE,
    Deps,
    Step,
    failure_text,
    key_of,
    resolve_step,
    step_command,
    write_stdout,
)

# Total budget in seconds; below the hook `timeout` (600 s) so this script reports the timeout itself.
BUDGET = 540
# Chunk file arguments so one command line stays under the Windows cmd.exe limit (8191 characters).
CHUNK = 7000
UNWRITABLE = {errno.EACCES, errno.EPERM, errno.EROFS, errno.ENOENT, errno.ENOSPC}


@dataclass
class RepoDeps(Deps):
    """`tools.Deps` plus the git runner, clock (seconds), and state file location; stubs in tests."""

    # Binary diffs of a large repo need raw bytes and a generous timeout.
    git: Callable[[str, list[str]], Result] = lambda cwd, args: git(cwd, args, 60)
    now: Callable[[], float] = time.monotonic
    state_path: Callable[[str], str] = lambda cwd: state_path("format-lint", cwd)


def split_nul(result: Result) -> list[str]:
    """Non-empty NUL-separated entries of a git `-z` output."""
    return [p for p in result.stdout.decode("utf-8", errors="replace").split("\0") if p]


def pathspecs(exts: tuple[str, ...], steps: tuple[Step, ...]) -> dict[str, list[str]]:
    """Pathspecs for a group's files; `all` adds each step's config files so a config edit re-runs the group."""
    files: list[str] = []
    for e in exts:
        files += [":(glob)**/Dockerfile", ":(glob)**/Dockerfile.*"] if e == "dockerfile" else [f":(glob,icase)**/*.{e}"]
    configs = [c for s in steps for x in (s, *s.alt) for c in x.configs]
    return {"files": files, "all": [*files, *(f":(literal){c}" for c in dict.fromkeys(configs))]}


def fingerprint(cwd: str, specs: list[str], deps: RepoDeps | None = None) -> str | None:
    """Hash of uncommitted changes plus untracked files under the pathspecs; '' when none, None when git fails."""
    d = deps or RepoDeps()
    diff = d.git(cwd, ["diff", "HEAD", "--binary", "--", *specs])
    untracked = d.git(cwd, ["ls-files", "-o", "--exclude-standard", "-z", "--", *specs])
    if diff.error or diff.status != 0 or untracked.status != 0:
        return None
    files = split_nul(untracked)
    if not diff.stdout and not files:
        return ""
    digest = hashlib.sha256(diff.stdout)
    for file in sorted(files):
        digest.update(f"\0{file}\0".encode())
        # A file removed since listing still counts by name.
        with contextlib.suppress(FileNotFoundError):
            digest.update(d.read_bytes(os.path.join(cwd, file)))
    return digest.hexdigest()


def group_files(cwd: str, exts: tuple[str, ...], specs: list[str], deps: RepoDeps | None = None) -> list[str]:
    """Tracked and untracked (not ignored) files of the group that exist on disk, outside node_modules and .git."""
    d = deps or RepoDeps()
    res = d.git(cwd, ["ls-files", "-co", "--exclude-standard", "-z", "--", *specs])
    if res.error or res.status != 0:
        return []
    files = [
        f
        for f in split_nul(res)
        if not any(s in ("node_modules", ".git") for s in f.split("/"))
        and key_of(f) in exts
        and not (d.win and WIN_UNSAFE.search(f))
    ]
    return sorted(f for f in dict.fromkeys(files) if d.is_file(os.path.join(cwd, f)))


def chunks(files: list[str], max_len: int = CHUNK) -> list[list[str]]:
    """Split `files` into batches whose joined length (3 extra characters per file) stays under `max_len`."""
    out: list[list[str]] = []
    cur: list[str] = []
    length = 0
    for f in files:
        if cur and length + len(f) + 3 > max_len:
            out.append(cur)
            cur, length = [], 0
        cur.append(f)
        length += len(f) + 3
    if cur:
        out.append(cur)
    return out


def run_step(
    step: Step, files: list[str], cwd: str, failures: list[str], deadline: float, deps: RepoDeps | None = None
) -> bool:
    """Run one step over the files; per-file for steps that name the file in args or write it from stdout."""
    d = deps or RepoDeps()
    per_file = step.stdout or FILE in step.args
    ok = True
    for batch in [[f] for f in files] if per_file else chunks(files):
        left = deadline - d.now()
        if left <= 0:
            failures.append(f"$ {step.cmd}\nTimed out after {BUDGET}s total; not run on {len(batch)} files.")
            return False
        cmd, argv = step_command(step, batch, step.strict)
        result = d.run(cmd, argv, cwd, min(300, left))
        if result.ok and step.stdout:
            write_stdout(os.path.join(cwd, batch[0]), result.stdout, d)
        if not result.ok:
            ok = False
            failures.append(failure_text(cmd, argv, result, step))
    return ok


def _load_state(d: RepoDeps, path: str) -> dict[str, str]:
    try:
        loaded = json.loads(d.read_bytes(path).decode("utf-8"))
    except (FileNotFoundError, NotADirectoryError, ValueError):
        return {}  # First run (no state file) or a corrupt one.
    return loaded if isinstance(loaded, dict) else {}


def format_lint_repo(data: Mapping[str, Any], deps: RepoDeps | None = None) -> dict[str, Any] | None:
    """Return the hook result object, or None when there is nothing to report. `deps` overrides side effects."""
    d = deps or RepoDeps()
    deadline = d.now() + BUDGET
    cwd = project_dir(data, env=d.env, cwd=d.cwd, realpath=d.realpath)
    state = d.state_path(cwd)
    last = _load_state(d, state)
    # One status call replaces the per-group fingerprint spawns on a clean tree.
    # A saved fingerprint still needs the loop below to record the revert.
    status = d.git(cwd, ["status", "--porcelain=v1", "-z", "-uall"])
    if status.error or status.status != 0:
        return None
    if not status.stdout and not any(last.values()):
        return None
    # Skip unchanged groups: Q&A turns cost nothing and Claude can stop once it stops editing.
    stale: list[dict[str, Any]] = []
    for exts, steps in GROUPS:
        specs = pathspecs(exts, steps)
        fp = fingerprint(cwd, specs["all"], d)
        # Outside git or before the first commit there is nothing to compare, so the hook does nothing.
        if fp is None:
            return None
        if fp == last.get(exts[0]) or (exts[0] not in last and fp == ""):
            continue
        stale.append({"exts": exts, "steps": steps, "specs": specs, "fp": fp})
    if not stale:
        return None

    lines: list[str] = []
    failures: list[str] = []
    for group in stale:
        exts, specs = group["exts"], group["specs"]
        files = group_files(cwd, exts, specs["files"], d)
        for entry in group["steps"]:
            step = resolve_step(entry, cwd, d) if files else None
            if not step:
                continue
            skip = step.skip
            targets = (
                [f for f in files if not skip(d.read_bytes(os.path.join(cwd, f)).decode("utf-8", errors="replace"))]
                if skip
                else files
            )
            if not targets:
                continue
            ok = run_step(step, targets, cwd, failures, deadline, d)
            after = fingerprint(cwd, specs["all"], d)
            # Report only a failure or a step that changed the group's files.
            if not ok or after != group["fp"]:
                lines.append(f"{'✅' if ok else '❌'} {entry.kind} {step.cmd}: {len(targets)} .{exts[0]} files")
            group["fp"] = after
            # A failed formatter leaves stale content for this group's linter; other groups still run.
            if not ok and entry.kind == "Format":
                break
    # Recorded after the run, so the hook's own fixes do not trigger a rerun; failures re-run once Claude edits.
    for group in stale:
        last[group["exts"][0]] = group["fp"] or ""
    try:
        d.write_bytes(state, json.dumps(last, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    except OSError as err:
        # Unwritable temp dir; the next turn runs again.
        if err.errno not in UNWRITABLE:
            raise
    if not lines:
        return None
    message = " | ".join(lines)
    if failures:
        reason = (
            "Repository format/lint issues; fix every error and warning, then finish "
            "(this hook re-runs on changed file types):\n" + "\n\n".join(failures)
        )
        return stop_output(message, reason)
    return {"systemMessage": message}
