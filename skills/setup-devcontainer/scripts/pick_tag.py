#!/usr/bin/env python3
"""Tag picker for setup-devcontainer: the newest stable `mcr.microsoft.com/devcontainers/<image>` tag for a runtime.

Also picks the highest stable semver tag of a Docker Hub tag list. Read-only.
CLI: `--image <name> --mode <image|dockerfile> [--runtime <version>]` (one GET of the MCR tag list) or
`--mode hub` (Docker Hub tag JSON on stdin); JSON on stdout.
Exit 0 = a tag was picked; 1 = none or the request failed; 2 = bad arguments or stdin.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, NoReturn

LABEL = "pick-tag"
# Debian codenames, oldest first; any other suffix (Ubuntu, a variant, a pre-release) is never picked.
DEBIAN = ["buster", "bullseye", "bookworm", "trixie", "forky"]
IMAGE_MAJOR = re.compile(r"[0-9]+")
FULL_SEMVER = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+")
PLAIN_SEMVER = FULL_SEMVER
VARIANT_SEMVER = re.compile(r"([0-9]+\.[0-9]+\.[0-9]+)-([a-z][a-z0-9.-]*)")
PRERELEASE = re.compile(r"(^|[.-])(alpha|beta|rc|pre|preview|dev|snapshot|nightly|canary|edge|test)[0-9]*($|[.-])")
IMAGE_NAME = re.compile(r"[a-z0-9-]+")
RUNTIME_NAME = re.compile(r"[0-9A-Za-z.]+")
USAGE = "usage: pick_tag.py --image <name> --mode <image|dockerfile> [--runtime <version>] | --mode hub < tags.json"
TIMEOUT = 20


def _to_nums(version: str) -> list[int]:
    return [int(n) for n in version.split(".")]


def _compare(a: Sequence[int], b: Sequence[int]) -> int:
    for i in range(max(len(a), len(b))):
        diff = (a[i] if i < len(a) else 0) - (b[i] if i < len(b) else 0)
        if diff:
            return diff
    return 0


def pick_tag(tags: Any, runtime: str | None, mode: Any) -> dict[str, Any]:
    """Pick from MCR tags named `<version>-<runtime>-<codename>`.

    `image` mode takes a major as the version, `dockerfile` mode `X.Y.Z`; highest version wins, then newest codename.
    """
    if not isinstance(tags, list):
        return {"ok": False, "error": "tags must be an array"}
    if mode not in ("image", "dockerfile"):
        return {"ok": False, "error": "mode must be image or dockerfile"}
    version_re = IMAGE_MAJOR if mode == "image" else FULL_SEMVER
    best: tuple[str, list[int], int] | None = None
    for tag in tags:
        if not isinstance(tag, str):
            continue
        parts = tag.split("-")
        if len(parts) != (3 if runtime else 2):
            continue
        if runtime and parts[1] != runtime:
            continue
        if parts[-1] not in DEBIAN or not version_re.fullmatch(parts[0]):
            continue
        codename = DEBIAN.index(parts[-1])
        version = _to_nums(parts[0])
        if best is None:
            best = (tag, version, codename)
            continue
        diff = _compare(version, best[1])
        if diff > 0 or (diff == 0 and codename > best[2]):
            best = (tag, version, codename)
    return {"ok": True, "tag": best[0]} if best else {"ok": False, "error": "no matching stable tag"}


def _hub_names(listing: Any) -> list[str] | None:
    items = listing.get("results") if isinstance(listing, dict) else listing
    if not isinstance(items, list):
        return None
    names = [i if isinstance(i, str) else (i.get("name") if isinstance(i, dict) else None) for i in items]
    return [n for n in names if isinstance(n, str)]


def pick_hub_tag(listing: Any) -> dict[str, Any]:
    """Highest plain `X.Y.Z` tag; else the highest non-pre-release `X.Y.Z-<variant>` tag. Never `latest`.

    Accepts the Docker Hub tags API shape `{results:[{name}]}` or a plain list of names.
    """
    names = _hub_names(listing)
    if names is None:
        return {"ok": False, "error": "tag list must be an array or {results:[{name}]}"}

    def highest(cands: list[tuple[str, str]]) -> str | None:
        best: tuple[str, str] | None = None
        for cand in cands:
            if best is None or _compare(_to_nums(cand[1]), _to_nums(best[1])) > 0:
                best = cand
        return best[0] if best else None

    plain = highest([(n, n) for n in names if PLAIN_SEMVER.fullmatch(n)])
    if plain:
        return {"ok": True, "tag": plain}
    variants: list[tuple[str, str]] = []
    for n in names:
        m = VARIANT_SEMVER.fullmatch(n)
        if m and not PRERELEASE.search(m.group(2)):
            variants.append((n, m.group(1)))
    variant = highest(variants)
    return {"ok": True, "tag": variant} if variant else {"ok": False, "error": "no stable semver tag"}


def _fetch(image: str) -> tuple[int, str]:
    """GET the MCR tag list of `image`; return (status, body). A network failure raises OSError."""
    try:
        with urllib.request.urlopen(
            f"https://mcr.microsoft.com/v2/devcontainers/{image}/tags/list", timeout=TIMEOUT
        ) as res:
            return res.status, res.read().decode("utf-8")
    except urllib.error.HTTPError as err:
        return err.code, ""


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    fetch: Callable[[str], tuple[int, str]] = _fetch
    read_stdin: Callable[[], str] = sys.stdin.read
    log: Callable[[str], None] = print
    error: Callable[[str], None] = lambda text: print(text, file=sys.stderr)


class _UsageError(Exception):
    """Raised by the parser for any usage problem; main prints USAGE and exits 2."""


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise _UsageError(message)


def _dumps(value: Any) -> str:
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or Deps()
    parser = _Parser(prog=LABEL, allow_abbrev=False, add_help=False)
    parser.add_argument("--image")
    parser.add_argument("--runtime")
    parser.add_argument("--mode")
    try:
        args, _unknown = parser.parse_known_args(argv)
    except _UsageError:
        d.error(USAGE)
        return 2
    if args.mode == "hub":
        try:
            listing = json.loads(d.read_stdin())
        except json.JSONDecodeError:
            d.error("stdin must be Docker Hub tag list JSON")
            return 2
        picked = pick_hub_tag(listing)
        d.log(_dumps(picked))
        return 0 if picked["ok"] else 1
    bad_runtime = args.runtime is not None and not RUNTIME_NAME.fullmatch(args.runtime)
    if not IMAGE_NAME.fullmatch(args.image or "") or bad_runtime or args.mode not in ("image", "dockerfile"):
        d.error(USAGE)
        return 2
    url = f"https://mcr.microsoft.com/v2/devcontainers/{args.image}/tags/list"
    try:
        status, text = d.fetch(args.image)
        if not 200 <= status < 300:
            d.log(_dumps({"ok": False, "error": f"tag list request failed ({status})", "source": url}))
            return 1
        body = json.loads(text)
    except (OSError, json.JSONDecodeError) as err:
        reason = str(err).splitlines()[0] if str(err) else type(err).__name__
        d.log(_dumps({"ok": False, "error": f"tag list request failed ({reason})", "source": url}))
        return 1
    tags = body.get("tags") if isinstance(body, dict) else None
    picked = pick_tag(tags, args.runtime, args.mode)
    d.log(_dumps({**picked, "source": url}))
    return 0 if picked["ok"] else 1


def entry() -> int:
    """Error boundary: an unexpected error prints one stderr line and exits 1."""
    try:
        return main(sys.argv[1:])
    except Exception as err:
        print(f"{LABEL}: {str(err).splitlines()[0][:300] if str(err) else type(err).__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(entry())
