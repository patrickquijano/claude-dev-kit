#!/usr/bin/env python3
"""SessionStart hook: inject the date and time (logic in lib/session_start.py).

Reads the hook event JSON object on stdin and prints one JSON object.
Exit 0; 1 with a `cdk session-start:` stderr line on error.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))

from hook_io import dumps, read_json_stdin, read_stdin, run_main, write_stdout
from session_start import session_start


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    read_stdin: Callable[[], str] = read_stdin
    write: Callable[[str], None] = write_stdout
    session_start: Callable[[dict[str, Any]], dict[str, Any]] = session_start


def main(deps: Deps | None = None) -> int:
    """Print one JSON object and return 0."""
    d = deps or Deps()
    d.write(dumps(d.session_start(read_json_stdin(d.read_stdin))))
    return 0


def entry() -> int:
    """Error boundary: an unexpected error prints one `cdk session-start:` stderr line and exits 1."""
    return run_main(main, label="session-start")


if __name__ == "__main__":
    sys.exit(entry())
