#!/usr/bin/env python3
"""MR reference parser for address-gitlab-merge-request-review: a GitLab MR URL, `<group/project>!<iid>`, or an IID.

CLI: `parse_mr_ref.py <ref> [--remote <origin url>]`; `!<iid>` and a bare IID need `--remote`.
JSON on stdout: `{host,project,iid}` and exit 0, or `{error}` and exit 1. Exit 2 = bad arguments.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, NoReturn

LABEL = "parse-mr-ref"
USAGE = "usage: parse_mr_ref.py <mr-url | group/project!iid | !iid | iid> [--remote <origin url>]"
HOST = re.compile(r"[A-Za-z0-9.-]{1,253}")
SEGMENT = re.compile(r"[A-Za-z0-9_][A-Za-z0-9._-]{0,254}")
IID = re.compile(r"[1-9][0-9]{0,8}")


def _bad(error: str) -> dict[str, Any]:
    return {"ok": False, "error": error}


def _valid_path(project: str) -> bool:
    """A project path needs a group and a project; every segment is checked so `..` and `-` never pass."""
    segments = project.split("/")
    return len(segments) >= 2 and all(
        SEGMENT.fullmatch(s) and not s.endswith(".git") and not s.endswith(".") for s in segments
    )


def _build(host: str, project: str, iid: str) -> dict[str, Any]:
    if not HOST.fullmatch(host) or host.startswith((".", "-")) or host.endswith(("-", ".")):
        return _bad(f"invalid host: {host}")
    if host.lower() == "github.com":
        return _bad("not a GitLab host: github.com")
    if not _valid_path(project):
        return _bad(f"invalid project path: {project}")
    if not IID.fullmatch(iid):
        return _bad(f"invalid merge request IID: {iid}")
    return {"ok": True, "host": host, "project": project, "iid": int(iid)}


def parse_remote(remote: str | None) -> dict[str, Any]:
    """Host and project path of an origin URL (scp-like, ssh, or https); the port is dropped, github.com is an error."""
    text = (remote or "").strip()
    scheme = text.find("://")
    if scheme > 0:
        if text[:scheme] not in ("ssh", "https"):
            return _bad(f"unparsable remote: {text}")
        rest = text[scheme + 3 :]
        slash = rest.find("/")
        if slash < 0:
            return _bad(f"unparsable remote: {text}")
        host = rest[:slash].split("@")[-1].split(":")[0]
        path = rest[slash + 1 :]
    else:
        colon = text.find(":")
        if colon < 0 or " " in text:
            return _bad(f"unparsable remote: {text}")
        host = text[:colon].split("@")[-1]
        path = text[colon + 1 :]
    path = re.sub(r"\.git\Z", "", re.sub(r"/\Z", "", path))
    res = _build(host, path, "1")
    return {"ok": True, "host": host, "project": path} if res["ok"] else res


def parse_mr_ref(ref: str | None, remote: str | None = None) -> dict[str, Any]:
    """Host, project, and IID of an MR reference; the short forms resolve through `remote`."""
    text = (ref or "").strip()
    if not text:
        return _bad("missing merge request reference")
    if text.startswith("https://"):
        rest = text[8:]
        marker = rest.find("/-/merge_requests/")
        slash = rest.find("/")
        if marker < 0 or slash < 0 or slash > marker:
            return _bad(f"unrecognized merge request reference: {text}")
        iid = re.split(r"[/?#]", rest[marker + 18 :])[0]
        return _build(rest[:slash].split(":")[0], rest[slash + 1 : marker], iid)
    short = re.fullmatch(r"([^!\s]+)!(\S+)", text)
    bang = re.fullmatch(r"!(\S+)", text)
    bare = re.fullmatch(r"[0-9]+", text)
    if not short and not bang and not bare:
        return _bad(f"unrecognized merge request reference: {text}")
    if remote is None:
        return _bad("this reference needs --remote <origin url>")
    parsed = parse_remote(remote)
    if not parsed["ok"]:
        return parsed
    if short:
        return _build(parsed["host"], short.group(1), short.group(2))
    return _build(parsed["host"], parsed["project"], bang.group(1) if bang else text)


def _error(text: str) -> None:
    print(text, file=sys.stderr)


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    log: Callable[[str], None] = print
    error: Callable[[str], None] = _error


class UsageError(Exception):
    """Raised by the argument parser instead of exiting."""


def _usage_error(message: str) -> NoReturn:
    raise UsageError(message)


def _dumps(value: dict[str, Any]) -> str:
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or Deps()
    parser = argparse.ArgumentParser(prog=LABEL, description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.error = _usage_error
    parser.add_argument("ref", nargs="?")
    parser.add_argument("--remote", nargs="?", default=None)
    try:
        args = parser.parse_args(argv)
    except UsageError:
        d.error(USAGE)
        return 2
    if not args.ref:
        d.error(USAGE)
        return 2
    res = parse_mr_ref(args.ref, args.remote)
    if res["ok"]:
        d.log(_dumps({"host": res["host"], "project": res["project"], "iid": res["iid"]}))
        return 0
    d.log(_dumps({"error": res["error"]}))
    return 1


def entry() -> int:
    """Error boundary: an unexpected error prints one stderr line and exits 1."""
    try:
        return main(sys.argv[1:])
    except Exception as err:
        print(f"{LABEL}: {str(err).splitlines()[0][:300] if str(err) else type(err).__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(entry())
