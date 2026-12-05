#!/usr/bin/env python3
"""Tag diff for push-tags: local tags vs a remote's tags, by the commit each points to.

CLI: `tag_diff.py <root> <remote>` prints JSON.
Exit 0 = diff, 1 = remote-error, 2 = bad arguments. Reads refs only; the remote is contacted by `git ls-remote`.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, NoReturn

LABEL = "tag-diff"
USAGE = "usage: tag_diff.py <root> <remote>"
REF = re.compile(r"([0-9a-f]{40,64})\s+refs/tags/(.+?)(\^\{\})?", re.ASCII)
NEWLINE = re.compile(r"\r?\n")


def _fail(code: str, message: str) -> dict[str, Any]:
    return {"ok": False, "code": code, "message": message}


def parse_refs(text: object) -> dict[str, str]:
    """Map of tag name to commit sha from `<sha> refs/tags/<name>[^{}]` lines; a peeled `^{}` sha wins."""
    tags: dict[str, str] = {}
    for line in NEWLINE.split("" if text is None else str(text)):
        m = REF.fullmatch(line.strip())
        if not m:
            continue
        if m[3] or m[2] not in tags:
            tags[m[2]] = m[1]
    return tags


def diff_tags(local: dict[str, str], remote: dict[str, str]) -> dict[str, Any]:
    """`unpushed` (absent on the remote, sorted), `mismatches` (same name, different commit), and the remote tags."""
    unpushed = []
    mismatches = []
    for tag, commit in local.items():
        if tag not in remote:
            unpushed.append({"tag": tag, "commit": commit})
        elif remote[tag] != commit:
            mismatches.append({"tag": tag, "local": commit, "remote": remote[tag]})
    return {
        "unpushed": sorted(unpushed, key=lambda item: item["tag"]),
        "mismatches": sorted(mismatches, key=lambda item: item["tag"]),
        "remoteTags": sorted(remote),
    }


@dataclass
class Result:
    """Outcome of one `git` run."""

    status: int
    stdout: str
    stderr: str


def _run(args: Sequence[str]) -> Result:
    exe = shutil.which("git") or "git"
    res = subprocess.run([exe, *args], capture_output=True, text=True, encoding="utf-8", timeout=30, check=False)
    return Result(res.returncode, res.stdout or "", res.stderr or "")


def _error(text: str) -> None:
    print(text, file=sys.stderr)


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    run: Callable[[Sequence[str]], Result] = _run
    log: Callable[[str], None] = print
    error: Callable[[str], None] = _error


class _UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise _UsageError(message)


def _parser() -> argparse.ArgumentParser:
    parser = _Parser(prog=LABEL, add_help=False, allow_abbrev=False)
    parser.add_argument("root")
    parser.add_argument("remote")
    return parser


def _dumps(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or Deps()
    try:
        args = _parser().parse_args(argv)
    except _UsageError:
        d.error(USAGE)
        return 2
    if not args.root or not args.remote:
        d.error(USAGE)
        return 2

    def git_fail(res: Result) -> None:
        first = next((line for line in res.stderr.split("\n") if line.strip()), f"git exited {res.status}")
        d.log(_dumps(_fail("remote-error", first.strip())))

    local_res = d.run(["-C", args.root, "show-ref", "--tags", "--dereference"])
    # Exit 1 with no output means the repository has no tags.
    if local_res.status != 0 and not (local_res.status == 1 and not local_res.stdout.strip()):
        git_fail(local_res)
        return 1
    remote_res = d.run(["-C", args.root, "ls-remote", "--tags", args.remote])
    if remote_res.status != 0:
        git_fail(remote_res)
        return 1
    result = diff_tags(parse_refs(local_res.stdout), parse_refs(remote_res.stdout))
    d.log(_dumps({"ok": True, **result}))
    return 0


def entry() -> int:
    """Error boundary: an unexpected error prints one stderr line and exits 1."""
    try:
        return main(sys.argv[1:])
    except Exception as err:
        print(f"{LABEL}: {str(err).splitlines()[0][:300] if str(err) else type(err).__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(entry())
