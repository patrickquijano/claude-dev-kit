#!/usr/bin/env python3
"""PR reference parser for address-github-pull-request-review: a GitHub PR URL, `owner/repo#N`, or a bare number.

CLI: `parse_pr_ref.py <ref> [--remote <origin url>]`; a bare number needs `--remote`.
JSON on stdout: `{owner,repo,number}` and exit 0, or `{error}` and exit 1. Exit 2 = bad arguments.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, NoReturn

LABEL = "parse-pr-ref"
USAGE = "usage: parse_pr_ref.py <pr-url | owner/repo#N | number> [--remote <origin url>]"
OWNER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,38}")
REPO = re.compile(r"[A-Za-z0-9._-]{1,100}")
NUMBER = re.compile(r"[1-9][0-9]{0,8}")
REMOTE_SCP = re.compile(r"git@github\.com:([^/\s]+)/([^/\s]+?)(?:\.git)?/?")
REMOTE_URL = re.compile(r"(?:ssh://git@|https://)github\.com/([^/\s]+)/([^/\s]+?)(?:\.git)?/?")
PR_URL = re.compile(r"https://github\.com/([^/\s]+)/([^/\s]+)/pull/([^/\s]+)/?")
PR_SHORT = re.compile(r"([^/\s#]+)/([^/\s#]+)#(\S+)")


def _bad(error: str) -> dict[str, Any]:
    return {"ok": False, "error": error}


def _build(owner: str, repo: str, number: str) -> dict[str, Any]:
    if not OWNER.fullmatch(owner) or owner.endswith("-"):
        return _bad(f"invalid owner: {owner}")
    if not REPO.fullmatch(repo) or repo in (".", ".."):
        return _bad(f"invalid repo: {repo}")
    if not NUMBER.fullmatch(number):
        return _bad(f"invalid pull request number: {number}")
    return {"ok": True, "owner": owner, "repo": repo, "number": int(number)}


def parse_remote(remote: str | None) -> dict[str, Any]:
    """Owner and repo of a github.com origin URL (scp-like, ssh, or https); anything else is an error."""
    text = (remote or "").strip()
    match = REMOTE_SCP.fullmatch(text) or REMOTE_URL.fullmatch(text)
    if not match:
        return _bad(f"not a github.com remote: {text}")
    return {"ok": True, "owner": match.group(1), "repo": match.group(2)}


def parse_pr_ref(ref: str | None, remote: str | None = None) -> dict[str, Any]:
    """Owner, repo, and number of a PR reference; a bare number resolves through `remote`."""
    text = (ref or "").strip()
    if not text:
        return _bad("missing pull request reference")
    url = PR_URL.fullmatch(text)
    if url:
        return _build(url.group(1), url.group(2), url.group(3))
    short = PR_SHORT.fullmatch(text)
    if short:
        return _build(short.group(1), short.group(2), short.group(3))
    if re.fullmatch(r"[0-9]+", text):
        if remote is None:
            return _bad("a bare number needs --remote <origin url>")
        parsed = parse_remote(remote)
        return _build(parsed["owner"], parsed["repo"], text) if parsed["ok"] else parsed
    return _bad(f"unrecognized pull request reference: {text}")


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
    res = parse_pr_ref(args.ref, args.remote)
    if res["ok"]:
        d.log(_dumps({"owner": res["owner"], "repo": res["repo"], "number": res["number"]}))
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
