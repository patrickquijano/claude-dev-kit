#!/usr/bin/env python3
"""Release pipeline state in `.release/state.json`: per-step status, inputs, and outputs, so a stopped run resumes.

CLI: `release_state.py <root> show | resume | mark <step> <status> [<outputs-json>] | clear` (absolute root).
Exit 0 = done; 1 = `resume` with no state, or an error; 2 = usage.
"""

from __future__ import annotations

import json
import math
import os
import re
import shutil
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "hooks" / "scripts" / "lib"))

from hook_io import dumps, run_main, write_stdout

STEP_COUNT = 17
STATUSES = ("pending", "running", "done", "failed")
OUTPUT_KEYS = ("version", "branch", "head", "pr", "mergedSha", "tag", "release", "checks")
VALUE = re.compile(r"[^\n\r]{0,200}")
STATE_PATH = os.path.join(".release", "state.json")
LEGACY_PATH = ".release-state.json"
State = dict[str, Any]


def _read_text(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


def _write_text(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def _mkdir(path: str) -> None:
    Path(path).mkdir(parents=True, exist_ok=True)


def _rm(path: str) -> None:
    """Remove a file or directory tree; a missing path is fine."""
    target = Path(path)
    if target.is_dir() and not target.is_symlink():
        shutil.rmtree(target)
    else:
        target.unlink(missing_ok=True)


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    read_text: Callable[[str], str] = _read_text
    write_text: Callable[[str, str], None] = _write_text
    mkdir: Callable[[str], None] = _mkdir
    rm: Callable[[str], None] = _rm
    stdout: Callable[[str], None] = write_stdout


def empty_state() -> State:
    """Fresh state with every step pending; `failures` counts handler attempts per failure class."""
    steps = {str(n): {"status": "pending", "inputs": {}, "outputs": {}} for n in range(1, STEP_COUNT + 1)}
    return {"schema": 1, "steps": steps, "failures": {}}


def clean_values(values: object) -> dict[str, str]:
    """Keep only whitelisted, single-line string values: never a secret, token, or PR text."""
    if not isinstance(values, dict):
        raise TypeError("values must be an object")
    out: dict[str, str] = {}
    for key, value in values.items():
        if key not in OUTPUT_KEYS:
            raise ValueError(f"key not allowed: {key}")
        if not isinstance(value, str) or not VALUE.fullmatch(value):
            raise ValueError(f"value not allowed for {key}")
        out[key] = value
    return out


def mark_step(
    state: State,
    n: int,
    status: str,
    inputs: Mapping[str, Any] | None = None,
    outputs: Mapping[str, Any] | None = None,
) -> State:
    """Return a new state with step `n` set to `status` and its `inputs` or `outputs` merged in."""
    if not isinstance(n, int) or isinstance(n, bool) or n < 1 or n > STEP_COUNT:
        raise ValueError(f"step must be 1-{STEP_COUNT}")
    if status not in STATUSES:
        raise ValueError(f"status must be one of {', '.join(STATUSES)}")
    step = state["steps"][str(n)]
    merged = {
        "status": status,
        "inputs": {**step["inputs"], **clean_values(inputs or {})},
        "outputs": {**step["outputs"], **clean_values(outputs or {})},
    }
    return {**state, "steps": {**state["steps"], str(n): merged}}


def resume_point(state: State) -> int | None:
    """The first step that is not done, or None when the release finished."""
    for n in range(1, STEP_COUNT + 1):
        if state["steps"][str(n)]["status"] != "done":
            return n
    return None


def validate_state(value: object) -> State:
    """Return `value` unchanged, or raise TypeError unless it has the state shape: steps 1-17, known statuses."""
    if not isinstance(value, dict) or value.get("schema") != 1 or isinstance(value.get("schema"), bool):
        raise TypeError("state schema is not 1")
    steps = value.get("steps")
    for n in range(1, STEP_COUNT + 1):
        step = steps.get(str(n)) if isinstance(steps, dict) else None
        if (
            not isinstance(step, dict)
            or step.get("status") not in STATUSES
            or not isinstance(step.get("inputs"), dict)
            or not isinstance(step.get("outputs"), dict)
        ):
            raise TypeError(f"step {n} is malformed")
    if not isinstance(value.get("failures"), dict):
        raise TypeError("failures is not an object")
    return value


def migrate_legacy(legacy: object) -> State:
    """Convert the legacy `.release-state.json` (version, branch, pr, mergedSha, lastStep) into the step-keyed shape."""
    last = legacy.get("lastStep") if isinstance(legacy, dict) else None
    if not isinstance(last, int) or isinstance(last, bool) or last < 0 or last > STEP_COUNT:
        raise TypeError("legacy lastStep is not an integer 0-17")
    values = {k: legacy[k] for k in ("version", "branch", "pr", "mergedSha") if isinstance(legacy.get(k), str)}
    state = empty_state()
    for n in range(1, last + 1):
        state = mark_step(state, n, "done")
    return mark_step(state, max(last, 1), "pending" if last == 0 else "done", outputs=values)


def inside(root: str, file: str) -> str:
    """Absolute path of a file under `root`; raise when `root` is not absolute or the result escapes it."""
    if not os.path.isabs(root):
        raise TypeError("root must be an absolute path")
    full = os.path.abspath(os.path.join(root, file))
    rel = os.path.relpath(full, root)
    if rel.startswith("..") or os.path.isabs(rel):
        raise ValueError("path escapes the root")
    return full


def load_state(root: str, deps: Deps | None = None) -> dict[str, Any]:
    """Read the state: `{"state", "source"}` with source `state`, `legacy` (migrated, not yet written), or `none`."""
    d = deps or Deps()

    def read(file: str) -> Any:
        try:
            return json.loads(d.read_text(inside(root, file)))
        except FileNotFoundError:
            return None

    current = read(STATE_PATH)
    if current:
        return {"state": validate_state(current), "source": "state"}
    legacy = read(LEGACY_PATH)
    if legacy:
        return {"state": migrate_legacy(legacy), "source": "legacy"}
    return {"state": None, "source": "none"}


def save_state(root: str, state: State, deps: Deps | None = None) -> None:
    """Write the state under `root` and remove the legacy file once the new one exists."""
    d = deps or Deps()
    text = json.dumps(validate_state(state), indent=2, ensure_ascii=False) + "\n"
    d.mkdir(inside(root, ".release"))
    d.write_text(inside(root, STATE_PATH), text)
    d.rm(inside(root, LEGACY_PATH))


def _number(text: str) -> float:
    """`Number(text)` of JavaScript for the plain forms used on the command line; NaN when it is not a number."""
    try:
        return float(text)
    except ValueError:
        return float("nan")


def _step_number(text: str) -> int:
    value = _number(text)
    if not math.isfinite(value) or not value.is_integer():
        raise ValueError(f"step must be 1-{STEP_COUNT}")
    return int(value)


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """Run one CLI command and return the exit code."""
    d = deps or Deps()
    root = argv[0] if argv else ""
    cmd = argv[1] if len(argv) > 1 else ""
    rest = list(argv[2:])
    if not root:
        return 2
    if cmd == "clear":
        d.rm(inside(root, ".release"))
        d.rm(inside(root, LEGACY_PATH))
        return 0
    if cmd == "mark":
        if len(rest) < 2:
            return 2
        step, status, outputs = rest[0], rest[1], rest[2] if len(rest) > 2 else None
        try:
            state = load_state(root, d)["state"]
        except (json.JSONDecodeError, TypeError):
            # A corrupt or schema-invalid file is replaced by the new state, so a run can always record its steps.
            state = None
        values = json.loads(outputs) if outputs else {}
        save_state(root, mark_step(state or empty_state(), _step_number(step), status, outputs=values), d)
        return 0
    loaded = load_state(root, d)
    state, source = loaded["state"], loaded["source"]
    if cmd == "show":
        d.stdout(dumps({"source": source, "state": state}) + "\n")
        return 0
    if cmd == "resume":
        if not state:
            d.stdout(dumps({"source": source, "resume": None}) + "\n")
            return 1
        d.stdout(dumps({"source": source, "resume": resume_point(state)}) + "\n")
        return 0
    return 2


def entry() -> int:
    """Error boundary: an unexpected error prints one `cdk release-state:` stderr line and exits 1."""
    return run_main(lambda: main(sys.argv[1:]), label="release-state")


if __name__ == "__main__":
    sys.exit(entry())
