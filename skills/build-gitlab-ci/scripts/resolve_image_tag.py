#!/usr/bin/env python3
"""Resolve the highest stable tag of a container image through the first source that answers.

CLI: `<image> [variant]`; JSON `{image, tag, method, tried[, partial]}` on stdout. Read-only.
Exit 0 = a tag; 1 = bad usage or input; 2 = no tag resolved.
"""

from __future__ import annotations

import argparse
import http.client
import json
import re
import subprocess
import sys
import urllib.parse
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

LABEL = "resolve-image-tag"
USAGE = "usage: resolve_image_tag.py <image> [variant]"
TIMEOUT = 30
MAX_PAGES = 10
HUB_HOSTS = {"docker.io", "index.docker.io", "registry-1.docker.io"}
REGISTRIES = {
    "ghcr.io",
    "quay.io",
    "gcr.io",
    "registry.gitlab.com",
    "mcr.microsoft.com",
    "public.ecr.aws",
    "registry.k8s.io",
}
IMAGE = re.compile(r"[a-z0-9][a-z0-9./_-]*")
VARIANT = re.compile(r"[a-z0-9._-]+")
PRERELEASE = re.compile(r"(^|[.-])(rc|alpha|beta|nightly|dev|preview)", re.IGNORECASE)
SEMVER = re.compile(r"([0-9]+)\.([0-9]+)\.([0-9]+)")
HUB_PREFIX = "https://hub.docker.com/"


@dataclass
class RunResult:
    """Outcome of a command; `error` is set when it could not start or timed out."""

    status: int = 0
    stdout: str = ""
    stderr: str = ""
    error: Exception | None = None


@dataclass
class Response:
    """An HTTP response; header names are lowercase."""

    status: int
    text: str
    headers: Mapping[str, str] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return 200 <= self.status < 300


def pick_tag(tags: Sequence[Any], variant: str) -> str | None:
    """Highest stable `X.Y.Z` (or `X.Y.Z-<variant>`) by numeric comparison; None when none matches."""
    suffix = f"-{variant}" if variant else ""
    best: tuple[str, tuple[int, ...]] | None = None
    for tag in tags:
        if not isinstance(tag, str) or PRERELEASE.search(tag) or not tag.endswith(suffix):
            continue
        match = SEMVER.fullmatch(tag[: -len(suffix)] if suffix else tag)
        if not match:
            continue
        nums = tuple(int(n) for n in match.groups())
        if best is None or nums > best[1]:
            best = (tag, nums)
    return best[0] if best else None


def tag_lines(method: str, stdout: str | None) -> list[Any]:
    """Parse a tool's stdout into tag names.

    skopeo prints JSON `Tags`, Docker Hub JSON `results[].name`, a registry JSON `tags`, the rest one tag per line.
    """
    text = stdout or ""
    if method in ("skopeo", "docker-hub-api", "registry-api"):
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            return []
        if not isinstance(data, dict):
            return []
        if method == "skopeo":
            found = data.get("Tags")
        elif method == "registry-api":
            found = data.get("tags")
        else:
            results = data.get("results")
            found = (
                [r.get("name") if isinstance(r, dict) else None for r in results] if isinstance(results, list) else None
            )
        return found if isinstance(found, list) else []
    return [line.strip() for line in text.split("\n") if line.strip()]


def parse_image(image: str) -> dict[str, str]:
    """Split an image into registry and repo; a dotted first segment is a host; official Hub names get `library/`."""
    parts = image.split("/")
    registry = "docker.io"
    if len(parts) > 1 and "." in parts[0]:
        registry = "docker.io" if parts[0] in HUB_HOSTS else parts[0]
        parts.pop(0)
    if registry == "docker.io" and len(parts) == 1:
        parts.insert(0, "library")
    return {"registry": registry, "repo": "/".join(parts)}


def is_allowed_registry(host: str) -> bool:
    """True for hosts queried through the OCI API: the fixed set, `<region>.gcr.io`, `<region>-docker.pkg.dev`."""
    return (
        host in REGISTRIES
        or re.fullmatch(r"[a-z0-9-]+\.gcr\.io", host) is not None
        or re.fullmatch(r"[a-z0-9-]+-docker\.pkg\.dev", host) is not None
    )


def parse_challenge(header: Any) -> dict[str, str | None] | None:
    """Parse `WWW-Authenticate: Bearer realm="…",service="…",scope="…"`; None unless Bearer with an https realm."""
    match = re.fullmatch(r"Bearer\s+(.+)", str(header or "").strip(), re.IGNORECASE)
    if not match:
        return None
    params = dict(re.findall(r'(\w+)="([^"]*)"', match.group(1)))
    realm = params.get("realm")
    if not realm:
        return None
    parts = urllib.parse.urlsplit(realm)
    if parts.scheme != "https" or not parts.netloc:
        return None
    return {"realm": realm, "service": params.get("service"), "scope": params.get("scope")}


def _next_page(link: Any, current: str) -> str | None:
    """Same-host `rel="next"` URL from a Link header, or None."""
    match = re.search(r'<([^>]+)>\s*;\s*rel="?next"?', str(link or ""), re.IGNORECASE)
    if not match:
        return None
    nxt = urllib.parse.urljoin(current, match.group(1))
    parts = urllib.parse.urlsplit(nxt)
    return nxt if parts.scheme == "https" and parts.netloc == urllib.parse.urlsplit(current).netloc else None


def _run(cmd: str, args: Sequence[str]) -> RunResult:
    try:
        res = subprocess.run([cmd, *args], capture_output=True, text=True, timeout=TIMEOUT, check=False)
    except (OSError, subprocess.TimeoutExpired) as err:
        return RunResult(error=err)
    return RunResult(res.returncode, res.stdout, res.stderr)


def _fetch(url: str, headers: Mapping[str, str]) -> Response:
    """GET over https without following redirects."""
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https":
        raise OSError(f"refusing non-https URL: {url}")
    conn = http.client.HTTPSConnection(parts.netloc, timeout=TIMEOUT)
    try:
        conn.request("GET", parts.path + (f"?{parts.query}" if parts.query else ""), headers=dict(headers))
        res = conn.getresponse()
        text = res.read().decode("utf-8", errors="replace")
        return Response(res.status, text, {k.lower(): v for k, v in res.getheaders()})
    finally:
        conn.close()


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    run: Callable[[str, Sequence[str]], RunResult]
    fetch: Callable[[str, Mapping[str, str]], Response]
    log: Callable[[str], None]
    error: Callable[[str], None]


def real_deps() -> Deps:
    return Deps(_run, _fetch, print, lambda text: print(text, file=sys.stderr))


_NETWORK_ERRORS = (OSError, http.client.HTTPException, json.JSONDecodeError)


def registry_tags(registry: str, repo: str, d: Deps) -> dict[str, Any] | None:
    """Anonymous OCI `tags/list` for an allowlisted registry, following a bearer challenge and same-host pages."""
    try:
        url: str | None = f"https://{registry}/v2/{repo}/tags/list?n=1000"
        headers: dict[str, str] = {}
        tags: list[Any] = []
        page = 0
        while url and page < MAX_PAGES:
            res = d.fetch(url, headers)
            if res.status == 401 and "Authorization" not in headers:
                challenge = parse_challenge(res.headers.get("www-authenticate"))
                if not challenge:
                    return None
                auth = urllib.parse.urlsplit(str(challenge["realm"]))
                query = [(k, v) for k, v in urllib.parse.parse_qsl(auth.query) if k not in ("service", "scope")]
                if challenge["service"]:
                    query.append(("service", str(challenge["service"])))
                query.append(("scope", str(challenge["scope"] or f"repository:{repo}:pull")))
                token_res = d.fetch(urllib.parse.urlunsplit(auth._replace(query=urllib.parse.urlencode(query))), {})
                if not token_res.ok:
                    return None
                body = json.loads(token_res.text)
                token = None
                if isinstance(body, dict):
                    token = body["token"] if body.get("token") is not None else body.get("access_token")
                if not isinstance(token, str) or not token:
                    return None
                headers = {"Authorization": f"Bearer {token}"}
                res = d.fetch(url, headers)
            if not res.ok:
                return None
            tags.extend(tag_lines("registry-api", res.text))
            url = _next_page(res.headers.get("link"), url)
            page += 1
        return {"tags": tags, "partial": url is not None}
    except _NETWORK_ERRORS:
        return None


def hub_tags(repo: str, variant: str, d: Deps) -> dict[str, Any] | None:
    """Docker Hub `tags` pages, following the `next` URL; `partial` is True when the page cap left a `next` URL."""
    url: str | None = f"https://hub.docker.com/v2/repositories/{repo}/tags?page_size=100&name={variant or '.'}"
    tags: list[Any] = []
    try:
        page = 0
        while url and page < MAX_PAGES:
            res = d.fetch(url, {})
            if not res.ok:
                return None
            tags.extend(tag_lines("docker-hub-api", res.text))
            body = json.loads(res.text)
            nxt = body.get("next") if isinstance(body, dict) else None
            url = nxt if isinstance(nxt, str) and nxt.startswith(HUB_PREFIX) else None
            page += 1
        return {"tags": tags, "partial": url is not None}
    except _NETWORK_ERRORS:
        return None


class _UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise _UsageError(message)


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or real_deps()
    parser = _Parser(prog=LABEL, allow_abbrev=False)
    parser.add_argument("image")
    parser.add_argument("variant", nargs="?", default="")
    try:
        args = parser.parse_args(argv)
    except _UsageError:
        d.error(USAGE)
        return 1
    image, variant = args.image, args.variant
    if not IMAGE.fullmatch(image) or ".." in image:
        d.error("invalid image name")
        return 1
    if variant and not VARIANT.fullmatch(variant):
        d.error("invalid variant")
        return 1

    tried: list[str] = []

    def emit(tag: str | None, method: str | None, partial: bool = False) -> int:
        result: dict[str, Any] = {"image": image, "tag": tag, "method": method, "tried": tried}
        if partial:
            result["partial"] = True
        d.log(json.dumps(result, separators=(",", ":"), ensure_ascii=False))
        return 0 if tag else 2

    cli = [
        ("crane", "crane", ["ls", image]),
        ("skopeo", "skopeo", ["list-tags", f"docker://{image}"]),
        ("regctl", "regctl", ["tag", "ls", image]),
    ]
    for method, cmd, cmd_args in cli:
        res = d.run(cmd, cmd_args)
        if isinstance(res.error, FileNotFoundError):
            continue
        if res.error:
            raise res.error
        tried.append(method)
        if res.status != 0:
            continue
        tag = pick_tag(tag_lines(method, res.stdout), variant)
        if tag:
            return emit(tag, method)

    parsed = parse_image(image)
    registry, repo = parsed["registry"], parsed["repo"]
    if registry == "docker.io":
        if len(repo.split("/")) == 2:
            tried.append("docker-hub-api")
            hub = hub_tags(repo, variant, d)
            tag = pick_tag(hub["tags"] if hub else [], variant)
            if tag and hub:
                return emit(tag, "docker-hub-api", hub["partial"])
    elif is_allowed_registry(registry):
        tried.append("registry-api")
        reg = registry_tags(registry, repo, d)
        tag = pick_tag(reg["tags"] if reg else [], variant)
        if tag and reg:
            return emit(tag, "registry-api", reg["partial"])
    return emit(None, None)


def entry() -> int:
    """Error boundary: an unexpected error prints one stderr line and exits 1."""
    try:
        return main(sys.argv[1:])
    except Exception as err:
        print(f"{LABEL}: {str(err).splitlines()[0][:300] if str(err) else type(err).__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(entry())
