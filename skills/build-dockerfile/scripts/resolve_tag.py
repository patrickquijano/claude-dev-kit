#!/usr/bin/env python3
"""Read-only Docker Hub tag resolver for build-dockerfile: the highest stable tag for an image, runtime, and variant.

CLI: `--image <repo | namespace/repo> [--runtime <major.minor>] --variant <suffix | ubuntu>`.
One GET per page; JSON on stdout.
Exit 0 = a tag; 1 = no tag or an error; 2 = usage.
"""

from __future__ import annotations

import argparse
import http.client
import json
import re
import sys
import urllib.parse
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

LABEL = "resolve-tag"
USAGE = "usage: resolve_tag.py --image <repo | namespace/repo> [--runtime <major.minor>] --variant <suffix | ubuntu>"
MAX_PAGES = 10
NAME_PART = re.compile(r"[a-z0-9][a-z0-9._-]*")
DIGITS = re.compile(r"[0-9]+")
VARIANT = re.compile(r"[a-z0-9][a-z0-9.-]*")
HUB_PREFIX = "https://hub.docker.com/"


def _is_image(s: Any) -> bool:
    return isinstance(s, str) and len(s.split("/")) <= 2 and all(NAME_PART.fullmatch(p) for p in s.split("/"))


def _is_runtime(s: Any) -> bool:
    return isinstance(s, str) and len(s.split(".")) <= 2 and all(DIGITS.fullmatch(p) for p in s.split("."))


def _is_dotted(s: str) -> bool:
    return len(s.split(".")) >= 2 and all(DIGITS.fullmatch(p) for p in s.split("."))


def _is_variant(s: Any) -> bool:
    return isinstance(s, str) and VARIANT.fullmatch(s) is not None


def _to_nums(version: str) -> list[int]:
    return [int(p) for p in version.split(".")]


def _compare(a: list[int], b: list[int]) -> int:
    for i in range(max(len(a), len(b))):
        diff = (a[i] if i < len(a) else 0) - (b[i] if i < len(b) else 0)
        if diff:
            return diff
    return 0


def version_of(name: str, variant: str) -> str | None:
    """Allowlist from the practices pin item: `<digits>(.<digits>)+-<variant>`, or an LTS `<even year>.04` (ubuntu)."""
    if variant == "ubuntu":
        parts = name.split(".")
        is_lts = _is_dotted(name) and len(parts) == 2 and parts[1] == "04" and int(parts[0]) % 2 == 0
        return name if is_lts else None
    suffix = f"-{variant}"
    if not name.endswith(suffix):
        return None
    version = name[: -len(suffix)]
    return version if _is_dotted(version) else None


def pick_tag(names: Any, runtime: str | None, variant: Any) -> dict[str, Any]:
    """Highest tag whose version starts with `runtime` (when given) and matches the allowlist for `variant`."""
    if not isinstance(names, list):
        return {"ok": False, "error": "names must be an array"}
    if not _is_variant(variant):
        return {"ok": False, "error": "invalid variant"}
    if runtime is not None and not _is_runtime(str(runtime)):
        return {"ok": False, "error": "invalid runtime"}
    prefix = [] if runtime is None else _to_nums(str(runtime))
    best: tuple[str, list[int]] | None = None
    for name in names:
        if not isinstance(name, str):
            continue
        version = version_of(name, variant)
        if not version:
            continue
        nums = _to_nums(version)
        if any(i >= len(nums) or nums[i] != n for i, n in enumerate(prefix)):
            continue
        if best is None or _compare(nums, best[1]) > 0:
            best = (name, nums)
    return {"ok": True, "tag": best[0]} if best else {"ok": False, "error": "no matching stable tag"}


def resolve_tag(image: Any, runtime: str | None, variant: Any, fetch_json: Callable[[str], Any]) -> dict[str, Any]:
    """Page through the Docker Hub tags API (`next` links) up to MAX_PAGES; `fetch_json(url)` returns a page."""
    if not _is_image(image):
        return {"ok": False, "error": "invalid image"}
    if not _is_variant(variant):
        return {"ok": False, "error": "invalid variant"}
    if runtime is not None and not _is_runtime(runtime):
        return {"ok": False, "error": "invalid runtime"}
    repo = image if "/" in image else f"library/{image}"
    namespace, name = repo.split("/")
    flt = "" if runtime is None else f"&name={runtime}"
    names: list[Any] = []
    url: str | None = f"https://hub.docker.com/v2/namespaces/{namespace}/repositories/{name}/tags?page_size=100{flt}"
    page = 0
    while url:
        if page >= MAX_PAGES:
            capped = pick_tag(names, runtime, variant)
            if capped["ok"]:
                return {**capped, "truncated": True}
            return {"ok": False, "error": f"page cap of {MAX_PAGES} reached with no match"}
        body = fetch_json(url)
        results = body.get("results") if isinstance(body, dict) else None
        if not isinstance(results, list):
            return {"ok": False, "error": "unexpected tags response"}
        names.extend(r.get("name") if isinstance(r, dict) else None for r in results)
        found = pick_tag(names, runtime, variant)
        nxt = body.get("next")
        if found["ok"] and not nxt:
            return found
        url = nxt if isinstance(nxt, str) and nxt.startswith(HUB_PREFIX) else None
        page += 1
    return pick_tag(names, runtime, variant)


def _fetch_json(url: str) -> Any:
    parts = urllib.parse.urlsplit(url)
    conn = http.client.HTTPSConnection(parts.netloc, timeout=20)
    try:
        conn.request(
            "GET", parts.path + ("?" + parts.query if parts.query else ""), headers={"Accept": "application/json"}
        )
        res = conn.getresponse()
        if res.status != 200:
            raise RuntimeError(f"GET {url} failed: HTTP {res.status}")
        return json.loads(res.read().decode("utf-8"))
    finally:
        conn.close()


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    fetch_json: Callable[[str], Any]
    log: Callable[[str], None]
    error: Callable[[str], None]


def real_deps() -> Deps:
    return Deps(_fetch_json, print, lambda text: print(text, file=sys.stderr))


class _UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise _UsageError(message)


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or real_deps()
    parser = _Parser(prog=LABEL, allow_abbrev=False)
    parser.add_argument("--image", default="")
    parser.add_argument("--runtime", default=None)
    parser.add_argument("--variant", default="")
    try:
        args = parser.parse_args(argv)
    except _UsageError:
        d.error(USAGE)
        return 2
    if not args.image or not args.variant:
        d.error(USAGE)
        return 2
    result = resolve_tag(args.image, args.runtime, args.variant, d.fetch_json)
    d.log(json.dumps(result, separators=(",", ":"), ensure_ascii=False))
    return 0 if result["ok"] else 1


def entry() -> int:
    """Error boundary: an unexpected error prints one stderr line and exits 1."""
    try:
        return main(sys.argv[1:])
    except Exception as err:
        print(f"{LABEL}: {str(err).splitlines()[0][:300] if str(err) else type(err).__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(entry())
