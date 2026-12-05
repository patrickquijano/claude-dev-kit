#!/usr/bin/env python3
"""Checks for build-github-workflow: actionlint, a YAML parse, and policy findings over workflow files.

CLI: workflow paths as args; JSON `{ok, verified, actionlint, yaml, findings}` on stdout.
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

LABEL = "check-workflows"
USAGE = "usage: check_workflows.py <workflow file…>"
TIMEOUT = 30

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
RUN_KEY = re.compile(r"(\s*)(- )?run:\s*(.*)")
BLOCK_SCALAR = re.compile(r"[|>][+-]?[0-9]?")
USES = re.compile(r"\s*(?:- )?uses:\s*(\S+)(.*)")
TAG_COMMENT = re.compile(r"#\s*(\S+)")
SHA = re.compile(r"[0-9a-f]{40}")
EXACT_TAG = re.compile(r"v[0-9]+\.[0-9]+\.[0-9]+")
FLOATING_RUNNER = re.compile(r"\b(?:ubuntu|windows|macos)-latest\b")
UNTRUSTED = re.compile(r"\$\{\{[^}]*\b(?:github\.event\.|github\.head_ref|inputs\.)")


@dataclass
class RunResult:
    """Outcome of a command; `error` is set when it could not start or timed out."""

    status: int = 0
    stdout: str = ""
    stderr: str = ""
    error: Exception | None = None


def _finding(check: str, path: str, line: int, message: str, fix: str) -> dict[str, Any]:
    return {"check": check, "path": path, "line": line, "message": message, "fix": fix}


def _run(cmd: str, args: Sequence[str], text: str | None, timeout: int) -> RunResult:
    try:
        res = subprocess.run([cmd, *args], input=text, capture_output=True, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired) as err:
        return RunResult(error=err)
    return RunResult(res.returncode, res.stdout, res.stderr)


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    read_file: Callable[[str], str]
    cwd: Callable[[], str]
    run: Callable[[str, Sequence[str], str | None, int], RunResult]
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


def run_lines(text: str) -> list[tuple[int, str]]:
    """Lines inside `run:` blocks as `(line, text)`; a block scalar ends at a line indented at or below its key."""
    lines = text.split("\n")
    out: list[tuple[int, str]] = []
    for i, line in enumerate(lines):
        m = RUN_KEY.fullmatch(line)
        if not m:
            continue
        if not BLOCK_SCALAR.fullmatch(m.group(3).strip()):
            out.append((i + 1, m.group(3)))
            continue
        key_indent = len(m.group(1)) + len(m.group(2) or "")
        for j in range(i + 1, len(lines)):
            indent = len(lines[j]) - len(lines[j].lstrip())
            if lines[j].strip() and indent <= key_indent:
                break
            out.append((j + 1, lines[j]))
    return out


def _unquote(s: str) -> str:
    return re.sub(r"^['\"]|['\"]$", "", s)


def check_pins(path: str, text: str) -> list[dict[str, Any]]:
    """`pins`: remote `uses:` is a full SHA with a `# vX.Y.Z` comment; local and `docker://` references are skipped."""
    findings = []
    for i, raw in enumerate(text.split("\n")):
        m = USES.fullmatch(raw)
        if not m:
            continue
        ref = _unquote(m.group(1))
        if ref.startswith(("./", "docker://")):
            continue
        pin = ref[ref.index("@") + 1 :] if "@" in ref else ""
        if not SHA.fullmatch(pin):
            msg = f"`{ref}` is not pinned to a commit SHA"
            findings.append(_finding("pins", path, i + 1, msg, "use `@<40-hex> # vX.Y.Z`"))
        else:
            comment = TAG_COMMENT.search(m.group(2))
            if not EXACT_TAG.fullmatch(comment.group(1) if comment else ""):
                msg = f"`{ref}` has no exact `# vX.Y.Z` comment"
                findings.append(_finding("pins", path, i + 1, msg, "add the tag comment"))
    return findings


def check_runners(path: str, text: str) -> list[dict[str, Any]]:
    """`runners`: no `*-latest` runner label."""
    findings = []
    for i, raw in enumerate(text.split("\n")):
        if raw.strip().startswith("#"):
            continue
        m = FLOATING_RUNNER.search(raw)
        if m:
            findings.append(_finding("runners", path, i + 1, f"`{m.group(0)}` floats", "use a resolved runner label"))
    return findings


def check_injection(path: str, text: str) -> list[dict[str, Any]]:
    """`injection`: event data, a head ref, or a workflow input interpolated inside a `run:` script."""
    return [
        _finding("injection", path, line, "untrusted value inside `run:`", "pass it through step `env:`")
        for line, code in run_lines(text)
        if UNTRUSTED.search(code)
    ]


def check_structure(path: str, text: str, data: Any) -> list[dict[str, Any]]:
    """`permissions` and `timeouts`: a top-level `permissions` block; `timeout-minutes` on every job that runs steps."""
    findings: list[dict[str, Any]] = []
    if not isinstance(data, dict):
        return findings
    if "permissions" not in data:
        findings.append(
            _finding("permissions", path, 1, "no top-level `permissions`", "add least-privilege permissions")
        )
    jobs = data.get("jobs")
    for ident, job in (jobs if isinstance(jobs, dict) else {}).items():
        if not isinstance(job, dict) or "uses" in job or "timeout-minutes" in job:
            continue
        lines = text.split("\n")
        at = next((n for n, line in enumerate(lines) if line.startswith(f"  {ident}:")), -1)
        msg = f"job `{ident}` has no `timeout-minutes`"
        findings.append(_finding("timeouts", path, at + 1 or 1, msg, "add a timeout"))
    return findings


def run_actionlint(paths: Sequence[str], deps: Deps) -> dict[str, Any]:
    """Run actionlint once over every path; `{status: not installed | pass | fail, findings}`."""
    res = deps.run("actionlint", ["-format", "{{json .}}", *paths], None, TIMEOUT)
    if isinstance(res.error, FileNotFoundError):
        return {"status": "not installed", "findings": []}
    if res.error:
        raise res.error
    if not res.stdout and res.status not in (0, 1):
        reason = (res.stderr or "").split("\n")[0] or f"exit {res.status}"
        return {"status": "fail", "findings": [_finding("actionlint", "", 0, reason, "")]}
    try:
        items = json.loads(res.stdout or "null") or []
    except json.JSONDecodeError:
        return {"status": "fail", "findings": [_finding("actionlint", "", 0, res.stderr.split("\n")[0], "")]}
    findings = [_finding("actionlint", i.get("filepath"), i.get("line"), i.get("message"), "") for i in items]
    return {"status": "fail" if findings else "pass", "findings": findings}


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or real_deps()
    if not argv:
        d.error(USAGE)
        return 2
    root = d.cwd()
    findings: list[dict[str, Any]] = []
    parses: list[str] = []
    for path in argv:
        absolute = os.path.normpath(os.path.join(root, path))
        if not absolute.startswith(root + os.sep):
            raise ValueError(f"path outside the working directory: {path}")
        text = d.read_file(absolute)
        parsed = parse_yaml(text, d)
        parses.append(parsed["status"])
        if parsed["status"] == "fail":
            findings.append(_finding("yaml", path, 1, parsed["error"], "fix the syntax"))
        findings.extend(check_pins(path, text))
        findings.extend(check_runners(path, text))
        findings.extend(check_injection(path, text))
        findings.extend(check_structure(path, text, parsed.get("data")))
    lint = run_actionlint(argv, d)
    findings.extend(lint["findings"])
    yaml = "fail" if "fail" in parses else "unverified" if "unverified" in parses else "pass"
    verified = lint["status"] != "not installed" and yaml != "unverified"
    ok = not findings
    result = {"ok": ok, "verified": verified, "actionlint": lint["status"], "yaml": yaml, "findings": findings}
    d.log(json.dumps(result, separators=(",", ":"), ensure_ascii=False))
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
