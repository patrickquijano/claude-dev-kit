"""Shared git helpers for hooks: a git runner and temp state file paths. Not a CLI."""

from __future__ import annotations

import hashlib
import tempfile
from collections.abc import Callable
from pathlib import Path

from hook_io import Result, spawn


def sha(value: object) -> str:
    """First 16 hex characters of the SHA-256 of `str(value)`."""
    return hashlib.sha256(str(value).encode("utf-8")).hexdigest()[:16]


def git(cwd: str, args: list[str], timeout: float = 15, run: Callable[..., Result] = spawn) -> Result:
    """Run `git <args>` in `cwd`; raw bytes in the result."""
    return run("git", args, cwd, timeout)


def state_path(name: str, cwd: str, session: str = "", tmpdir: Callable[[], str] = tempfile.gettempdir) -> str:
    """Temp state file for one hook, per project and (optionally) session."""
    return str(Path(tmpdir()) / f"cdk-{name}-{sha(cwd)}-{sha(session)}.json")
