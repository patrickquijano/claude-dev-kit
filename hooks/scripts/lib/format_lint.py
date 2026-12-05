"""PostToolUse hook logic: format and lint the file Claude just wrote or edited. Not a CLI.

`hooks/scripts/post_tool_use.py` prints the returned object as JSON; failures return the tool output as
`additionalContext` so Claude can fix them.
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from typing import Any

from hook_io import context_output, project_dir
from tools import (
    TABLE,
    WIN_UNSAFE,
    Deps,
    failure_text,
    key_of,
    resolve_step,
    step_command,
    write_stdout,
)


def format_lint(data: Mapping[str, Any], deps: Deps | None = None) -> dict[str, Any] | None:
    """Return the hook result object, or None when there is nothing to report. `deps` overrides side effects."""
    d = deps or Deps()
    tool_input = data.get("tool_input")
    file = tool_input.get("file_path") if isinstance(tool_input, dict) else None
    if not isinstance(file, str) or not d.is_file(file) or (d.win and WIN_UNSAFE.search(file)):
        return None
    root = project_dir(data, env=d.env, cwd=d.cwd, realpath=d.realpath)
    abs_path = d.realpath(file)
    try:
        rel = os.path.relpath(abs_path, root)
    except ValueError:
        return None  # a different drive on Windows: outside the project
    segments = re.split(r"[\\/]", rel)
    if rel == "." or os.path.isabs(rel) or segments[0] == "..":
        return None
    if any(s in ("node_modules", ".git") for s in segments):
        return None

    key = key_of(abs_path)
    target = rel.replace(os.sep, "/")
    lines: list[str] = []
    failures: list[str] = []
    for entry in TABLE.get(key, ()):
        step = resolve_step(entry, root, d)
        if not step or (step.skip and step.skip(d.read_bytes(abs_path).decode("utf-8", errors="replace"))):
            continue
        cmd, argv = step_command(step, [target])
        before = d.read_bytes(abs_path)
        result = d.run(cmd, argv, root)
        if result.ok and step.stdout:
            write_stdout(abs_path, result.stdout, d)
        # Report only a failure or a step that changed the file.
        if not result.ok or d.read_bytes(abs_path) != before:
            lines.append(f"{'✅' if result.ok else '❌'} {entry.kind}: {target}")
        if not result.ok:
            failures.append(failure_text(cmd, argv, result, step))
        # A failed formatter leaves stale content, so its linter would report on the wrong text.
        if not result.ok and entry.kind == "Format":
            break
    if not lines:
        return None
    message = " | ".join(lines)
    if failures:
        text = f"Format/lint issues in {target}; fix these issues:\n" + "\n\n".join(failures)
        return context_output("PostToolUse", text, {"systemMessage": message})
    return {"systemMessage": message}
