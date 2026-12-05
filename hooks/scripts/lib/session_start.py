"""SessionStart hook logic: tell Claude the local date and time, and that project instructions exist.

Not a CLI; `hooks/scripts/session_start.py` prints the returned object as JSON.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from hook_io import context_output, project_dir

INSTRUCTION_PATHS = ("CLAUDE.md", ".claude/CLAUDE.md", "AGENTS.md", ".claude/rules")
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests so nothing touches the clock or the file system."""

    now: Callable[[], datetime] = datetime.now
    exists: Callable[[str], bool] = lambda path: Path(path).exists()
    env: Mapping[str, str] = field(default_factory=lambda: os.environ)
    cwd: Callable[[], str] = os.getcwd
    realpath: Callable[[str], str] = lambda path: str(Path(path).resolve(strict=True))


def instructions_line(directory: str, exists: Callable[[str], bool] = lambda p: Path(p).exists()) -> str:
    """Advisory line when the repo has project instructions; a presence check, never a scan of the files' text."""
    found = any(exists(str(Path(directory) / rel)) for rel in INSTRUCTION_PATHS)
    return "Project instructions found; cdk skills defer to them." if found else ""


def date_line(now: datetime) -> str:
    """`Today is Friday, December, 5, 2026 and the current time is 3:04 PM` in English, whatever the locale."""
    period = "PM" if now.hour >= 12 else "AM"
    hour = now.hour % 12 or 12
    return (
        f"Today is {WEEKDAYS[now.weekday()]}, {MONTHS[now.month - 1]}, {now.day}, {now.year} "
        f"and the current time is {hour}:{now.minute:02d} {period}"
    )


def session_start(data: Mapping[str, Any], deps: Deps | None = None) -> dict[str, Any]:
    """The SessionStart hook's JSON output; the project dir resolves as in every other hook (`project_dir`)."""
    d = deps or Deps()
    directory = project_dir(data, env=d.env, cwd=d.cwd, realpath=d.realpath)
    lines = [line for line in (date_line(d.now()), instructions_line(directory, d.exists)) if line]
    return context_output("SessionStart", "\n".join(lines))
