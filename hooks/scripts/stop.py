#!/usr/bin/env python3
"""Stop hook: format and lint the whole repository per changed file-type group (lib/format_lint_repo.py).

Reads the hook event JSON object on stdin; prints the result object, or nothing when no group changed.
Always exits 0: an error is printed as a `systemMessage` JSON on stdout (`cdk stop: ...`), never stderr.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))

from format_lint_repo import format_lint_repo
from hook_io import dumps, read_json_stdin, read_stdin, run_main, write_stdout


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    read_stdin: Callable[[], str] = read_stdin
    write: Callable[[str], None] = write_stdout
    format_lint_repo: Callable[[dict[str, Any]], dict[str, Any] | None] = format_lint_repo


def main(deps: Deps | None = None) -> int:
    """Print the hook result object when there is one; return 0."""
    d = deps or Deps()
    result = d.format_lint_repo(read_json_stdin(d.read_stdin))
    if result:
        d.write(dumps(result))
    return 0


def entry() -> int:
    """Error boundary: an unexpected error prints a `systemMessage` JSON to stdout and exits 0."""
    return run_main(main, label="stop", fail_code=0)


if __name__ == "__main__":
    sys.exit(entry())
