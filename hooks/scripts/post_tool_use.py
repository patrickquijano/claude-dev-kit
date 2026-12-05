#!/usr/bin/env python3
"""PostToolUse hook: format and lint the file Claude just wrote or edited (logic in lib/format_lint.py).

Reads the hook event JSON object on stdin; prints the result object, or nothing when there is nothing to report.
Exit 0; 1 with a `cdk post-tool-use:` stderr line on error.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))

from format_lint import format_lint
from hook_io import dumps, read_json_stdin, read_stdin, run_main, write_stdout


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    read_stdin: Callable[[], str] = read_stdin
    write: Callable[[str], None] = write_stdout
    format_lint: Callable[[dict[str, Any]], dict[str, Any] | None] = format_lint


def main(deps: Deps | None = None) -> int:
    """Print the hook result object when there is one; return 0."""
    d = deps or Deps()
    result = d.format_lint(read_json_stdin(d.read_stdin))
    if result:
        d.write(dumps(result))
    return 0


def entry() -> int:
    """Error boundary: an unexpected error prints one `cdk post-tool-use:` stderr line and exits 1."""
    return run_main(main, label="post-tool-use")


if __name__ == "__main__":
    sys.exit(entry())
