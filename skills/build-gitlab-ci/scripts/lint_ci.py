#!/usr/bin/env python3
"""Validate a GitLab pipeline; prints a `method=` line plus raw messages, never the token.

CLI: `[repo root]` (default `.`). Exit 0 = valid; 1 = invalid; 2 = no validator available.
"""

from __future__ import annotations

import argparse
import contextlib
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

LABEL = "lint-ci"
TIMEOUT = 30
AUTH_FAILURE = re.compile(
    r"\bHTTP[ /]?(?:401|403)\b|\b(?:401|403)\s+(?:unauthori[sz]ed|forbidden)|unauthori[sz]ed"
    r"|authentication (?:failed|required)|not logged|no token|could not resolve|connection refused"
    r"|no such host|not a git|no git remote",
    re.IGNORECASE,
)
HOST = re.compile(r"[A-Za-z0-9.-]+")
SEGMENT = re.compile(r"[A-Za-z0-9._-]+")
YAMLLINT_CONFIG = "{extends: relaxed, rules: {line-length: disable}}"
PYYAML_SNIPPET = """
import sys, yaml
yaml.SafeLoader.add_constructor("!reference", lambda loader, node: loader.construct_sequence(node))
yaml.safe_load(open(sys.argv[1]))
"""


@dataclass
class RunResult:
    """Outcome of a command; `error` is set when it could not start or timed out."""

    status: int = 0
    stdout: str = ""
    stderr: str = ""
    error: Exception | None = None


@dataclass
class FetchResult:
    """An HTTP response reduced to what the caller reads."""

    ok: bool
    text: str


def merge_pipeline(root_text: str, job_texts: Sequence[str]) -> str:
    """Inline the job files: CI Lint resolves include:local from the remote ref, so drop the local include first."""
    lines = root_text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    out: list[str] = []
    held: str | None = None
    for line in lines:
        if re.search(r"local:.*\.gitlab/ci/", line):
            continue
        if re.fullmatch(r"include:\s*", line):
            if held is not None:
                out.append(held)
            held = line
            continue
        if held is not None:
            if re.match(r"\s+-", line):
                out.append(held)
            held = None
        out.append(line)
    for text in job_texts:
        out.append("")
        out.extend(line for line in text.split("\n") if not re.fullmatch(r"---\s*", line))
    return re.sub(r"\n+$", "", "\n".join(out)) + "\n"


def parse_remote(url: Any) -> dict[str, str] | None:
    """Split an origin URL (https, ssh://, or scp syntax) into a validated `{host, path}`, or None."""
    if not isinstance(url, str):
        return None
    text = url.strip()
    if re.match(r"[a-z+]+://", text):
        rest = re.sub(r"^[a-z+]+://", "", text)
        slash = rest.find("/")
        if slash < 0:
            return None
        host = rest[:slash].split("@")[-1].split(":")[0]
        path = rest[slash + 1 :]
    else:
        scp = re.fullmatch(r"[^@/:]+@([^:/]+):(.+)", text)
        if not scp:
            return None
        host, path = scp.group(1), scp.group(2)
    path = re.sub(r"\.git$", "", re.sub(r"/+$", "", path))
    if not HOST.fullmatch(host):
        return None
    if not all(s not in (".", "..") and SEGMENT.fullmatch(s) for s in path.split("/")):
        return None
    return {"host": host, "path": path}


def _run(cmd: str, args: Sequence[str]) -> RunResult:
    try:
        res = subprocess.run([cmd, *args], capture_output=True, text=True, timeout=TIMEOUT, check=False)
    except (OSError, subprocess.TimeoutExpired) as err:
        return RunResult(error=err)
    return RunResult(res.returncode, res.stdout, res.stderr)


def _fetch(host: str, path: str, headers: Mapping[str, str], body: str) -> FetchResult:
    """POST over https without following redirects; a non-2xx status is `ok=False`."""
    conn = http.client.HTTPSConnection(host, timeout=TIMEOUT)
    try:
        conn.request("POST", path, body=body.encode("utf-8"), headers=dict(headers))
        res = conn.getresponse()
        return FetchResult(200 <= res.status < 300, res.read().decode("utf-8", errors="replace"))
    finally:
        conn.close()


def _read_file(path: str) -> str:
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def _write_file(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def _rm(path: str) -> None:
    with contextlib.suppress(FileNotFoundError):
        shutil.rmtree(path)


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    run: Callable[[str, Sequence[str]], RunResult]
    fetch: Callable[[str, str, Mapping[str, str], str], FetchResult]
    exists: Callable[[str], bool]
    read_file: Callable[[str], str]
    read_dir: Callable[[str], list[str]]
    write_file: Callable[[str, str], None]
    make_temp_dir: Callable[[], str]
    rm: Callable[[str], None]
    env: Mapping[str, str]
    log: Callable[[str], None]
    error: Callable[[str], None]


def real_deps() -> Deps:
    return Deps(
        _run,
        _fetch,
        os.path.exists,
        _read_file,
        os.listdir,
        _write_file,
        lambda: tempfile.mkdtemp(prefix="lint-ci-"),
        _rm,
        os.environ,
        print,
        lambda text: print(text, file=sys.stderr),
    )


def _tool(d: Deps, cmd: str, args: Sequence[str]) -> RunResult | None:
    """Run a tool; None when it is not installed, any other spawn error is raised."""
    res = d.run(cmd, args)
    if isinstance(res.error, FileNotFoundError):
        return None
    if res.error:
        raise res.error
    return res


def _output(res: RunResult) -> str:
    return f"{res.stdout or ''}{res.stderr or ''}"


def _chomp(text: str) -> str:
    return text[:-1] if text.endswith("\n") else text


def _lint_via_api(d: Deps, root: str, content: str) -> dict[str, Any] | None:
    """Send the token only to GITLAB_HOST, or to gitlab.com when origin is gitlab.com; never to the origin's host."""
    token = d.env.get("GITLAB_TOKEN")
    if not token:
        return None
    remote = d.run("git", ["-C", root, "remote", "get-url", "origin"])
    parsed = parse_remote(remote.stdout) if remote.status == 0 and not remote.error else None
    host = d.env.get("GITLAB_HOST") or ("gitlab.com" if parsed and parsed["host"] == "gitlab.com" else None)
    if not host or not HOST.fullmatch(host) or not parsed:
        return None
    path = f"/api/v4/projects/{urllib.parse.quote(parsed['path'], safe='')}/ci/lint"
    headers = {"PRIVATE-TOKEN": token, "Content-Type": "application/json"}
    try:
        res = d.fetch(host, path, headers, json.dumps({"content": content}))
    except (OSError, http.client.HTTPException):
        return None
    if not res.ok:
        return None
    try:
        data = json.loads(res.text)
    except json.JSONDecodeError:
        data = None
    return {"body": res.text, "valid": isinstance(data, dict) and data.get("valid") is True}


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or real_deps()
    parser = argparse.ArgumentParser(prog=LABEL, description="Validate a GitLab pipeline.")
    parser.add_argument("root", nargs="?", default=".")
    args, _extra = parser.parse_known_args(argv)
    root = args.root
    root_file = os.path.join(root, ".gitlab-ci.yml")
    if not d.exists(root_file):
        d.error(f"no .gitlab-ci.yml in {root}")
        return 1
    job_dir = os.path.join(root, ".gitlab/ci")
    job_files = sorted(f for f in d.read_dir(job_dir) if f.endswith(".gitlab-ci.yml")) if d.exists(job_dir) else []
    content = merge_pipeline(d.read_file(root_file), [d.read_file(os.path.join(job_dir, f)) for f in job_files])
    work = d.make_temp_dir()
    try:
        merged = os.path.join(work, "merged.gitlab-ci.yml")
        d.write_file(merged, content)

        glab = _tool(d, "glab", ["ci", "lint", merged])
        if glab:
            text = _output(glab)
            if glab.status == 0 or not AUTH_FAILURE.search(text):
                d.log(f"method=glab\n{_chomp(text)}")
                return 0 if glab.status == 0 else 1

        api = _lint_via_api(d, root, content)
        if api:
            d.log(f"method=api\n{api['body']}")
            return 0 if api["valid"] else 1

        yamllint = _tool(d, "yamllint", ["-d", YAMLLINT_CONFIG, merged])
        if yamllint:
            d.log(f"method=yamllint scope=syntax\n{_chomp(_output(yamllint))}".rstrip())
            return 0 if yamllint.status == 0 else 1

        has_yaml = _tool(d, "python3", ["-I", "-c", "import yaml"])
        if has_yaml and has_yaml.status == 0:
            py = _tool(d, "python3", ["-I", "-c", PYYAML_SNIPPET, merged])
            if py is None:
                raise FileNotFoundError("python3 disappeared")
            d.log(f"method=pyyaml scope=syntax\n{_chomp(_output(py))}".rstrip())
            return 0 if py.status == 0 else 1

        d.log("method=none")
        d.error("no validator available (glab, GITLAB_TOKEN, yamllint, python3 yaml)")
        return 2
    finally:
        d.rm(work)


def entry() -> int:
    """Error boundary: an unexpected error prints one stderr line and exits 1."""
    try:
        return main(sys.argv[1:])
    except Exception as err:
        print(f"{LABEL}: {str(err).splitlines()[0][:300] if str(err) else type(err).__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(entry())
