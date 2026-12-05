#!/usr/bin/env python3
"""Checks for build-github-action: a YAML parse and metadata findings over one action.yml.

CLI: an action directory or action.yml path; JSON `{ok, yaml, findings}` on stdout.
Exit 0 = ok; 1 = findings; 2 = usage.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

LABEL = "check-action"
USAGE = "usage: check_action.py <action directory | action.yml>"
TIMEOUT = 30
METADATA_NAMES = ["action.yml", "action.yaml"]

# First available YAML-to-JSON converter; each runs with the text on stdin.
PARSERS: list[tuple[str, list[str]]] = [
    ("yq", ["-o=json", "."]),
    ("python3", ["-I", "-c", "import sys,json,yaml;print(json.dumps(yaml.safe_load(sys.stdin)))"]),
    ("ruby", ["-ryaml", "-rjson", "-e", "puts JSON.generate(YAML.safe_load(STDIN.read, aliases: true))"]),
]

# Stderr of a converter that cannot run or serialize (missing module, bad flag, non-JSON type), not a YAML error.
TOOL_ERROR = re.compile(
    r"No module named|cannot load such file|unrecognized arguments|unknown (shorthand )?flag|^usage:|TypeError"
    r"|not JSON serializable",
    re.IGNORECASE | re.MULTILINE,
)
STEP_INPUT = re.compile(r"\$\{\{\s*inputs\.")
KEBAB = re.compile(r"[a-z][a-z0-9-]*")


@dataclass
class RunResult:
    """Outcome of a converter run; `error` is True when the command could not start or timed out."""

    status: int = 0
    stdout: str = ""
    stderr: str = ""
    error: bool = False


def _finding(check: str, message: str, fix: str) -> dict[str, Any]:
    return {"check": check, "line": 1, "message": message, "fix": fix}


def _run(cmd: str, args: Sequence[str], text: str, timeout: int) -> RunResult:
    try:
        res = subprocess.run([cmd, *args], input=text, capture_output=True, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return RunResult(error=True)
    return RunResult(res.returncode, res.stdout, res.stderr)


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    read_file: Callable[[str], str]
    cwd: Callable[[], str]
    run: Callable[[str, Sequence[str], str, int], RunResult]
    log: Callable[[str], None]
    error: Callable[[str], None]


def _read_file(path: str) -> str:
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def real_deps() -> Deps:
    return Deps(_read_file, os.getcwd, _run, print, lambda text: print(text, file=sys.stderr))


def parse_yaml(text: str, deps: Deps) -> dict[str, Any]:
    """Return `{status: pass, data}`, `{status: fail, error}`, or `{status: unverified}` when no converter can run."""
    for cmd, args in PARSERS:
        res = deps.run(cmd, args, text, TIMEOUT)
        if res.error or TOOL_ERROR.search(res.stderr or ""):
            continue
        if res.status != 0:
            return {"status": "fail", "error": (res.stderr or "").split("\n")[0]}
        try:
            return {"status": "pass", "data": json.loads(res.stdout)}
        except json.JSONDecodeError:
            return {"status": "fail", "error": "converter output is not JSON"}
    return {"status": "unverified"}


def _is_kebab(s: str) -> bool:
    return KEBAB.fullmatch(s) is not None and "--" not in s and not s.endswith("-")


def _missing(value: Any) -> bool:
    return value is None or value is False or value == "" or (value == 0 and value is not True)


def _get(obj: Any, key: str) -> Any:
    return obj.get(key) if isinstance(obj, dict) else None


def check_metadata(data: Any) -> list[dict[str, Any]]:
    """Metadata findings: required keys, `runs` shape, and input and output contracts."""
    if not isinstance(data, dict):
        return [_finding("metadata", "action.yml is not a mapping", "write a YAML mapping")]
    findings = [
        _finding("metadata", f"missing `{key}`", f"add `{key}`")
        for key in ("name", "description", "author")
        if _missing(data.get(key))
    ]
    runs = data["runs"] if isinstance(data.get("runs"), dict) else {}
    using = "" if runs.get("using") is None else str(runs["using"])
    if not using:
        findings.append(_finding("runs", "missing `runs.using`", "set composite, node<version>, or docker"))
    if using.startswith("node") and _missing(runs.get("main")):
        findings.append(_finding("runs", "`node` action has no `main`", "add `main`"))
    if using == "docker" and _missing(runs.get("image")):
        findings.append(_finding("runs", "`docker` action has no `image`", "add `image`"))
    inputs = data.get("inputs")
    for ident, spec in (inputs if isinstance(inputs, dict) else {}).items():
        if not _is_kebab(ident):
            findings.append(_finding("inputs", f"input `{ident}` is not kebab-case", "rename it"))
        if _missing(_get(spec, "description")):
            findings.append(_finding("inputs", f"input `{ident}` has no description", "add one"))
        if not isinstance(spec, dict) or "required" not in spec:
            findings.append(_finding("inputs", f"input `{ident}` sets no `required`", "set it"))
        if isinstance(spec, dict) and spec.get("required") is False and "default" not in spec:
            findings.append(_finding("inputs", f"optional input `{ident}` has no `default`", "add a default"))
    outputs = data.get("outputs")
    for ident, spec in (outputs if isinstance(outputs, dict) else {}).items():
        if not _is_kebab(ident):
            findings.append(_finding("outputs", f"output `{ident}` is not kebab-case", "rename it"))
        if _missing(_get(spec, "description")):
            findings.append(_finding("outputs", f"output `{ident}` has no description", "add one"))
    return findings


def check_steps(data: Any) -> list[dict[str, Any]]:
    """Composite steps: every `run:` step has `shell:`, and none interpolates `${{ inputs.* }}` into the script."""
    runs = data.get("runs") if isinstance(data, dict) else None
    steps = runs.get("steps") if isinstance(runs, dict) else None
    findings: list[dict[str, Any]] = []
    for i, step in enumerate(steps if isinstance(steps, list) else []):
        run = _get(step, "run")
        if not isinstance(run, str):
            continue
        label = next((step[k] for k in ("name", "id") if step.get(k) is not None), f"#{i + 1}")
        if _missing(step.get("shell")):
            findings.append(_finding("steps", f"step `{label}` has `run` but no `shell`", "add `shell`"))
        if STEP_INPUT.search(run):
            findings.append(
                _finding("injection", f"step `{label}` interpolates an input in `run`", "pass it through `env:`")
            )
    return findings


def _read_metadata(directory: str, deps: Deps) -> tuple[str, str]:
    """Read `action.yml`, else `action.yaml`, in `directory`; neither existing raises."""
    for name in METADATA_NAMES:
        path = os.path.join(directory, name)
        try:
            return path, deps.read_file(path)
        except FileNotFoundError:
            continue
    raise FileNotFoundError(f"no action.yml or action.yaml in {directory}")


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or real_deps()
    if len(argv) != 1:
        d.error(USAGE)
        return 2
    root = d.cwd()
    given = os.path.normpath(os.path.join(root, argv[0]))
    if given != root and not given.startswith(root + os.sep):
        raise ValueError(f"path outside the working directory: {argv[0]}")
    is_file = given.endswith((".yml", ".yaml"))
    path, text = (given, d.read_file(given)) if is_file else _read_metadata(given, d)
    findings: list[dict[str, Any]] = []
    if is_file and os.path.basename(path) not in METADATA_NAMES:
        findings.append(_finding("file", f"file is `{os.path.basename(path)}`", "name it action.yml"))
    parsed = parse_yaml(text, d)
    if parsed["status"] == "fail":
        findings.append(_finding("yaml", parsed["error"], "fix the syntax"))
    if parsed["status"] == "pass":
        findings.extend(check_metadata(parsed["data"]))
        findings.extend(check_steps(parsed["data"]))
    ok = not findings and parsed["status"] == "pass"
    d.log(
        json.dumps(
            {"ok": ok, "yaml": parsed["status"], "findings": findings}, separators=(",", ":"), ensure_ascii=False
        )
    )
    return 0 if ok else 1


def entry() -> int:
    """Error boundary: an unexpected error prints one stderr line and exits 1."""
    try:
        return main(sys.argv[1:])
    except Exception as err:
        print(f"{LABEL}: {str(err).splitlines()[0][:300] if str(err) else type(err).__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(entry())
