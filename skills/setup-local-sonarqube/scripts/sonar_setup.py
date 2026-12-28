#!/usr/bin/env python3
"""Setup helper for setup-local-sonarqube.

Stack detection, image tag lookup with a daily cache, compose.sonar.yaml rendering, and server configuration into
.env.sonar.

CLI: `detect`, `tags`, `compose`, and `configure` (see `USAGE`); JSON on stdout.
Exit 0 = ok, 1 = an error (one stderr line), 2 = bad arguments.
"""

from __future__ import annotations

import argparse
import base64
import datetime
import http.client
import json
import os
import posixpath
import re
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, NoReturn

LABEL = "sonar-setup"
USAGE = (
    "usage: sonar_setup.py detect --root <dir> [--stack <maven|gradle>] | tags [--stack <cli|maven|gradle>] "
    "[--jdk <n>] | compose --root <dir> [--stack <maven|gradle>] [--force] | "
    "configure --root <dir> [--stack <maven|gradle>]"
)
# An LTS the scanner runs on that compiles older releases via --release.
DEFAULT_JDK = 21
MIN_JDK = 17
NETWORK_TIMEOUT_S = 15
HUB_API = "https://hub.docker.com/v2"
MAX_TAG_PAGES = 10
GIT_TIMEOUT_S = 30
DOCKER_TIMEOUT_S = 30
REQUEST_TIMEOUT_S = 10

A = re.ASCII
CLI_MARKERS = {"package.json", "composer.json", "go.mod", "pyproject.toml", "requirements.txt", "Gemfile"}

# Generated or third-party directories per stack (`cli` covers every language list).
STACK_DIRS = {
    "maven": ["target"],
    "gradle": ["build", ".gradle", "out"],
    "cli": [
        *["node_modules", "dist", "build", "coverage", ".next", ".nuxt", ".angular", ".turbo", "out"],
        "storybook-static",
        *["vendor", "storage", "bootstrap/cache", "public/build", "public/hot", "var/cache", "var/log"],
        *[".venv", "venv", "env", "__pycache__", ".tox", ".mypy_cache", ".pytest_cache", ".ruff_cache"],
        *["site-packages", "staticfiles", "tmp", "log", "public/assets", "public/packs"],
    ],
}
# Wrapper script and properties that must both be tracked for the build to use the wrapper.
WRAPPER_FILES = {
    "maven": ["mvnw", ".mvn/wrapper/maven-wrapper.properties"],
    "gradle": ["gradlew", "gradle/wrapper/gradle-wrapper.properties"],
}
SCANNERS = {"maven": "maven", "gradle": "gradle", "cli": "scanner-cli"}
MAVEN_JDK = [
    re.compile(r"<maven\.compiler\.release>\s*([\d._]+)\s*<", A),
    re.compile(r"<maven\.compiler\.source>\s*([\d._]+)\s*<", A),
    re.compile(r"<java\.version>\s*([\d._]+)\s*<", A),
    re.compile(r"<release>\s*([\d._]+)\s*<", A),
]
GRADLE_JDK = [
    re.compile(r"JavaLanguageVersion\.of\(\s*(\d+)\s*\)", A),
    re.compile(r"sourceCompatibility\s*=?\s*(?:JavaVersion\.VERSION_)?['\"]?([\d._]+)", A),
    re.compile(r"jvmToolchain\(\s*(\d+)\s*\)", A),
]
MAX_KEY_LENGTH = 400
SAFE_EXCLUSION = re.compile(r"[A-Za-z0-9_./*?{}-]+")
SAFE_TAG = re.compile(r"[A-Za-z0-9._-]+")
SAFE_IMAGE = re.compile(r"[a-z0-9._/-]+")
SAFE_KEY = re.compile(r"[A-Za-z0-9_.:-]+")
SAFE_WORKDIR = re.compile(r"[A-Za-z0-9_./-]+")

COMPOSE_FILE = "compose.sonar.yaml"
TASKS_FILE = os.path.join(".vscode", "tasks.json")
SCANNER_IMAGES = {"cli": "sonarsource/sonar-scanner-cli", "maven": "maven", "gradle": "gradle"}
SCAN_BODY = {
    "cli": "sonar-scanner -Dsonar.working.directory=/tmp/.scannerwork",
    "maven": "mvn -B clean verify org.sonarsource.scanner.maven:sonar-maven-plugin:sonar",
    "gradle": "gradle sonar",
}
WRAPPER_BODY = {
    "maven": "sh ./mvnw -B clean verify org.sonarsource.scanner.maven:sonar-maven-plugin:sonar",
    "gradle": "sh ./gradlew sonar",
}
HEALTH_CHECK = 'curl -fsS http://localhost:9000/api/system/status | grep -q \'"status":"UP"\''
SCAN_CACHE = {"maven": ("maven-cache", "/root/.m2"), "gradle": ("gradle-cache", "/root/.gradle")}
TASK_LABELS = {"start": "sonar: start", "stop": "sonar: stop", "scan": "sonar: scan"}

ENV_FILE = ".env.sonar"
# The text a skill-written `.env.sonar` starts with; any other first line means a foreign file.
ENV_MARKER = "# Written by setup-local-sonarqube"
GITIGNORE_FILE = ".gitignore"
CREDENTIAL_LABEL = "cdk-setup-local-sonarqube"
STATUS_ATTEMPTS = 30
STATUS_WAIT_S = 5
PASSWORD_LENGTH = 24
PASSWORD_CLASSES = ["ABCDEFGHJKLMNPQRSTUVWXYZ", "abcdefghijkmnopqrstuvwxyz", "23456789", "-_.+@"]

Result = dict[str, Any]


class NetworkError(Exception):
    """A request got no answer (connection failed or timed out)."""


class CommandError(Exception):
    """A spawned command exited non-zero; `returncode` holds its status."""

    def __init__(self, message: str, returncode: int) -> None:
        super().__init__(message)
        self.returncode = returncode


@dataclass
class Response:
    """The parts of an HTTP response this script reads."""

    status: int
    body: str = ""

    @property
    def ok(self) -> bool:
        return 200 <= self.status < 300

    def json(self) -> Any:
        return json.loads(self.body)

    def text(self) -> str:
        return self.body


def _run(command: str, args: Sequence[str], cwd: str, timeout: int) -> str:
    done = subprocess.run([command, *args], cwd=cwd, capture_output=True, text=True, timeout=timeout, check=False)
    if done.returncode != 0:
        raise CommandError(f"Command failed: {command} {' '.join(args)}", done.returncode)
    return done.stdout


def _git(args: Sequence[str], cwd: str) -> str:
    return _run("git", args, cwd, GIT_TIMEOUT_S)


def _docker(args: Sequence[str], cwd: str) -> str:
    return _run("docker", args, cwd, DOCKER_TIMEOUT_S)


def _read_text(file: str) -> str | None:
    try:
        return Path(file).read_bytes().decode("utf-8", errors="replace")
    except FileNotFoundError:
        return None


def _write_text(file: str, text: str, mode: int | None = None) -> None:
    Path(file).parent.mkdir(parents=True, exist_ok=True)
    data = text.encode("utf-8")
    if mode is None:
        Path(file).write_bytes(data)
        return
    fd = os.open(file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)
    os.chmod(file, mode)


def _fetch(url: str, method: str, headers: Mapping[str, str], body: str | None) -> Response:
    """One request to the local server, never through a proxy; an HTTP error status is a Response."""
    parts = urllib.parse.urlsplit(url)
    target = parts.path + (f"?{parts.query}" if parts.query else "")
    connection = http.client.HTTPConnection(parts.hostname or "127.0.0.1", parts.port, timeout=REQUEST_TIMEOUT_S)
    try:
        connection.request(method, target, body=None if body is None else body.encode("utf-8"), headers=dict(headers))
        res = connection.getresponse()
        return Response(res.status, res.read().decode("utf-8", errors="replace"))
    except (OSError, http.client.HTTPException) as err:
        raise NetworkError(str(err) or type(err).__name__) from err
    finally:
        connection.close()


def _fetch_text(url: str) -> str:
    """GET one Docker Hub API page (`url` starts with HUB_API); a non-2xx status is an error."""
    request = urllib.request.Request(
        f"https://hub.docker.com/v2{url[len(HUB_API) :]}", headers={"User-Agent": "cdk-setup-local-sonarqube"}
    )
    try:
        with urllib.request.build_opener().open(request, timeout=NETWORK_TIMEOUT_S) as res:
            return res.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as err:
        raise RuntimeError(f"Docker Hub request failed: HTTP {err.code}") from err
    except (TimeoutError, urllib.error.URLError, ConnectionError) as err:
        raise NetworkError(str(err)) from err


def _realpath(path: str) -> str | None:
    try:
        return str(Path(path).resolve(strict=True))
    except (FileNotFoundError, NotADirectoryError):
        return None


def _is_symlink(path: str) -> bool:
    return Path(path).is_symlink()


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    git: Callable[[Sequence[str], str], str] = _git
    docker: Callable[[Sequence[str], str], str] = _docker
    read_text: Callable[[str], str | None] = _read_text
    write_text: Callable[..., None] = _write_text
    fetch: Callable[[str, str, Mapping[str, str], str | None], Response] = _fetch
    sleep: Callable[[float], None] = time.sleep
    random_bytes: Callable[[int], bytes] = secrets.token_bytes
    realpath: Callable[[str], str | None] = _realpath
    is_symlink: Callable[[str], bool] = _is_symlink
    exists: Callable[[str], bool] = os.path.exists
    homedir: Callable[[], str] = lambda: str(Path.home())
    env: Mapping[str, str] = field(default_factory=lambda: os.environ)
    today: Callable[[], str] = lambda: datetime.date.today().isoformat()
    fetch_text: Callable[[str], str] = _fetch_text
    log: Callable[[str], None] = print
    error: Callable[[str], None] = field(default=lambda text: print(text, file=sys.stderr))


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def parse_properties(text: str | None) -> dict[str, str]:
    """Parse `key=value` lines of a .properties file, with comments and trailing-backslash continuations."""
    props: dict[str, str] = {}
    lines = (text or "").replace("\r\n", "\n").split("\n")
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        i += 1
        if not line or line[0] in "#!":
            continue
        while line.endswith("\\"):
            line = line[:-1]
            if i < len(lines):
                line += lines[i].strip()
                i += 1
        m = re.match(r"([^=:\s]+)\s*[=:]?\s*(.*)\Z", line)
        if m:
            props[m.group(1)] = m.group(2).strip()
    return props


def java_version(value: str | None) -> int | None:
    """Major Java version of a value such as `17`, `1.8`, or `1_8`; None when it is not a version number."""
    parts = (value or "").strip().replace("_", ".").split(".")
    if not all(re.fullmatch(r"[0-9]+", p) for p in parts):
        return None
    major = int(parts[1]) if parts[0] == "1" and len(parts) > 1 else int(parts[0])
    return major if major > 0 else None


def _detect_jdk(texts: Sequence[str], patterns: Sequence[re.Pattern[str]]) -> int | None:
    """First Java version found in the build files, in pattern order; None when none."""
    for pattern in patterns:
        for text in texts:
            m = pattern.search(text)
            version = java_version(m.group(1) if m else None)
            if version:
                return version
    return None


def _dirname(file: str) -> str:
    return posixpath.dirname(file) or "."


def _classify(file: str) -> str | None:
    base = posixpath.basename(file)
    if base == "pom.xml":
        return "maven"
    if base.startswith("build.gradle"):
        return "gradle"
    if base in CLI_MARKERS:
        return "cli"
    if base.endswith((".sln", ".csproj")):
        return "dotnet"
    return None


def _pick_stack(files: Sequence[str], only: str | None) -> dict[str, Any]:
    """Root markers win, then the shallowest; a build tool wins over the other markers; `only` keeps one build tool."""
    found = [(f, _classify(f), len(f.split("/")) - 1) for f in files]
    found = [m for m in found if m[1]]

    def shallowest(items: list[tuple[str, str | None, int]]) -> list[tuple[str, str | None, int]]:
        least = min(m[2] for m in items)
        return [m for m in items if m[2] == least]

    build = [m for m in found if (m[1] == only if only else m[1] in ("maven", "gradle"))]
    if only and not build:
        return {"stop": f"no {only} build found"}
    if build:
        top = shallowest(build)
        kinds = list(dict.fromkeys(m[1] for m in top))
        if len(kinds) > 1:
            return {"ask": ["maven", "gradle"]}
        return {"stack": kinds[0], "marker": top[0][0]}
    if any(f.endswith(".java") for f in files):
        return {"stop": "Java without Maven or Gradle needs sonar.java.binaries"}
    cli = [m for m in found if m[1] == "cli"]
    if cli:
        return {"stack": "cli", "marker": shallowest(cli)[0][0]}
    if found:
        return {"stop": "unsupported stack: .NET needs the .NET scanner"}
    return {"stop": "no supported stack detected"}


def _generated_paths(text: str | None) -> list[str]:
    """Paths marked linguist-generated or linguist-vendored in .gitattributes, as exclusion globs."""
    out: list[str] = []
    for raw in re.split(r"\r?\n", text or ""):
        line = raw.strip()
        if not line or line[0] == "#":
            continue
        pattern, *attrs = line.split()
        marked = False
        for attr in attrs:
            m = re.fullmatch(r"linguist-(?:generated|vendored)(?:=(\S+))?", attr)
            if m and m.group(1) != "false":
                marked = True
                break
        if not marked:
            continue
        p = pattern.removeprefix("/")
        if "/" not in pattern:
            p = f"**/{p}"
        if p.endswith("/"):
            p += "**"
        out.append(p)
    return out


def _split_list(value: str | None) -> list[str]:
    return [s for s in (part.strip() for part in (value or "").split(",")) if s]


def _key_problem(key: str, from_props: bool) -> str | None:
    """Why `key` cannot be used in a Sonar project key or a shell command; None when it is valid."""
    if not re.fullmatch(r"[A-Za-z0-9_.:-]+", key):
        return "unsafe or empty characters"
    if len(key) > MAX_KEY_LENGTH:
        return f"longer than {MAX_KEY_LENGTH} characters"
    if not re.search(r"\D", key, A):
        return "all digits" if from_props else "directory name is all digits, set sonar.projectKey"
    return None


def detect(root: str | None = None, stack: str | None = None, deps: Deps | None = None) -> Result:
    """Detect key, stack, scanner, JDK, wrapper, and exclusions from the tracked files of `root`; no network call."""
    if not root:
        raise ValueError("--root is required")
    if stack is not None and stack not in ("maven", "gradle"):
        raise ValueError("--stack must be maven or gradle")
    d = deps or Deps()
    directory = os.path.abspath(root)
    files = [f for f in d.git(["ls-files", "-z"], directory).split("\0") if f]
    props = parse_properties(d.read_text(os.path.join(directory, "sonar-project.properties")))
    prop_key = props.get("sonar.projectKey")
    raw_key = prop_key or re.sub(r"[^a-z0-9_-]", "-", os.path.basename(directory).lower())
    problem = _key_problem(raw_key, bool(prop_key))
    key = None if problem else raw_key
    name = f"cdk-sonar-{re.sub(r'[^A-Za-z0-9_.-]', '-', key)}" if key else None
    pick = _pick_stack(files, stack)

    def read(file: str) -> str | None:
        return d.read_text(os.path.join(directory, file))

    stop = f"invalid sonar.projectKey: {problem}" if problem else pick.get("stop")
    if not stop and pick.get("stack") == "gradle":
        carriers = [
            f for f in files if re.match(r"(?:build|settings)\.gradle", posixpath.basename(f)) or f.endswith(".toml")
        ]
        if not any("org.sonarqube" in (read(f) or "") for f in carriers):
            stop = "build does not apply org.sonarqube"
    found_stack = None if stop else pick.get("stack")
    marker = pick.get("marker")
    where = _dirname(marker) if marker else "."
    jdk: int | None = None
    if found_stack == "maven":
        jdk = _detect_jdk([read(marker) or ""], MAVEN_JDK)
    if found_stack == "gradle":
        builds = [f for f in files if _dirname(f) == where and posixpath.basename(f).startswith("build.gradle")]
        jdk = _detect_jdk([read(f) or "" for f in builds], GRADLE_JDK)
    if found_stack in ("maven", "gradle"):
        jdk = jdk if jdk is not None and jdk >= MIN_JDK else DEFAULT_JDK
    excluded = list(STACK_DIRS[found_stack]) if found_stack else []
    tracked = set(files)
    wrapper = False
    if found_stack in WRAPPER_FILES:
        wrapper = all((f if where == "." else f"{where}/{f}") in tracked for f in WRAPPER_FILES[found_stack])
    patterns = list(
        dict.fromkeys(
            [
                *_split_list(props.get("sonar.exclusions")),
                "**/.scannerwork/**",
                "**/.git/**",
                *[f"**/{n}/**" for n in excluded],
                *_generated_paths(read(".gitattributes")),
            ]
        )
    )
    result: Result = {
        "key": key,
        "name": name,
        "stack": found_stack,
        "workdir": where if found_stack else None,
        "scanner": SCANNERS[found_stack] if found_stack else None,
        "jdk": jdk,
        "wrapper": wrapper,
        "exclusions": ",".join(p for p in patterns if SAFE_EXCLUSION.fullmatch(p)),
        "excluded": excluded,
        "dropped": [p for p in patterns if not SAFE_EXCLUSION.fullmatch(p)],
    }
    if stop:
        result["stop"] = stop
    if pick.get("ask"):
        result["ask"] = pick["ask"]
    return result


def _tag_source(stack: str, jdk: int | None = None) -> dict[str, Any]:
    """Where an image tag comes from: the Docker Hub listing, the shape of the tag part, and the suffix after it."""

    def hub(repo: str) -> str:
        namespace, name = repo.split("/")
        return f"{HUB_API}/namespaces/{namespace}/repositories/{name}/tags?page_size=100"

    if stack == "maven":
        return {
            "url": hub("library/maven"),
            "core": re.compile(r"[0-9]+(\.[0-9]+){2}"),
            "suffix": f"-eclipse-temurin-{jdk}",
        }
    if stack == "gradle":
        return {"url": hub("library/gradle"), "core": re.compile(r"[0-9]+(\.[0-9]+){1,2}"), "suffix": f"-jdk{jdk}"}
    if stack == "server":
        return {"url": hub("library/sonarqube"), "core": re.compile(r"[0-9]+(\.[0-9]+){3}"), "suffix": "-community"}
    return {
        "url": hub("sonarsource/sonar-scanner-cli"),
        "core": re.compile(r"[0-9]+(\.[0-9]+){3}_[0-9]+(\.[0-9]+){2}"),
        "suffix": "",
    }


def _compare_numeric(a: Sequence[int], b: Sequence[int]) -> int:
    for i in range(max(len(a), len(b))):
        diff = (a[i] if i < len(a) else 0) - (b[i] if i < len(b) else 0)
        if diff:
            return diff
    return 0


def _latest_tag(names: Sequence[str], source: Mapping[str, Any]) -> str:
    """Highest tag of `names` that matches the source shape; an empty string when none."""
    best = ""
    best_nums: list[int] = []
    suffix = source["suffix"]
    for name in names:
        if not name.endswith(suffix):
            continue
        head = name[: len(name) - len(suffix)]
        if not source["core"].fullmatch(head):
            continue
        nums = [int(n) for n in re.split(r"[._]", head)]
        if not best or _compare_numeric(nums, best_nums) > 0:
            best, best_nums = name, nums
    return best


def _read_cache(d: Deps, file: str) -> dict[str, Any]:
    text = d.read_text(file)
    if text is None:
        return {}
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _parse_listing(text: str) -> tuple[list[str], str | None]:
    """Tag names and the next page URL (only on Docker Hub's API host) of one listing page."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return [], None
    if not isinstance(data, dict):
        return [], None
    results = data.get("results")
    names = (
        [r["name"] for r in results if isinstance(r, dict) and isinstance(r.get("name"), str)]
        if isinstance(results, list)
        else []
    )
    nxt = data.get("next")
    return names, nxt if isinstance(nxt, str) and nxt.startswith(f"{HUB_API}/") else None


def _resolve_tag(d: Deps, name: str, source: Mapping[str, Any]) -> dict[str, str]:
    """Today's cached tag for `name`, else a Docker Hub lookup that is cached when non-empty."""
    cache_home = d.env.get("XDG_CACHE_HOME") or os.path.join(d.homedir(), ".cache")
    file = os.path.join(cache_home, "cdk", "setup-local-sonarqube-tags.json")
    cache = _read_cache(d, file)
    today = d.today()
    hit = cache.get(name)
    if isinstance(hit, dict) and hit.get("date") == today and isinstance(hit.get("tag"), str) and hit["tag"]:
        return {"tag": hit["tag"], "source": "cached"}
    names: list[str] = []
    url: str | None = source["url"]
    page = 0
    while url and page < MAX_TAG_PAGES:
        found, url = _parse_listing(d.fetch_text(url))
        names.extend(found)
        page += 1
    tag = _latest_tag(names, source)
    if not tag:
        raise RuntimeError("image tag unresolved")
    cache[name] = {"date": today, "tag": tag}
    d.write_text(file, _json(cache))
    return {"tag": tag, "source": "looked-up"}


def _to_number(value: Any) -> float:
    """A JavaScript-style `Number(value)`: blank is 0, junk is NaN."""
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    if not text:
        return 0.0
    try:
        return float(text)
    except ValueError:
        return float("nan")


def tags(stack: str | None = None, jdk: Any = None, deps: Deps | None = None) -> Result:
    """Latest server and scanner tags for the stack (today's cache or Docker Hub); no stack gives the server only."""
    if stack is not None and stack not in SCANNER_IMAGES:
        raise ValueError("--stack must be cli, maven, or gradle")
    number = DEFAULT_JDK if jdk is None else _to_number(jdk)
    if number != number or number in (float("inf"), float("-inf")) or number != int(number) or number <= 0:
        raise ValueError("--jdk must be a positive whole number")
    n = int(number)
    d = deps or Deps()
    server = _resolve_tag(d, "server", _tag_source("server"))
    if stack is None:
        return {
            "server": server["tag"],
            "scanner": None,
            "scannerImage": None,
            "source": {"server": server["source"], "scanner": None},
        }
    scanner = _resolve_tag(d, "scanner-cli" if stack == "cli" else f"{stack}-{n}", _tag_source(stack, n))
    return {
        "server": server["tag"],
        "scanner": scanner["tag"],
        "scannerImage": SCANNER_IMAGES[stack],
        "source": {"server": server["source"], "scanner": scanner["source"]},
    }


def _check_tag(label: str, tag: Any) -> None:
    if not isinstance(tag, str) or not SAFE_TAG.fullmatch(tag) or tag == "latest":
        raise ValueError(f"{label} tag is unsafe or missing")


def _volume_lines(source: str, target: str, read_only: bool = False) -> list[str]:
    return [
        "      - type: volume",
        f"        source: {source}",
        f"        target: {target}",
        *(["        read_only: true"] if read_only else []),
    ]


def render_compose(
    name: str | None = None,
    key: str | None = None,
    stack: str | None = None,
    workdir: str | None = None,
    wrapper: bool | None = None,
    server: str | None = None,
    scanner_image: str | None = None,
    scanner: str | None = None,
    exclusions: str | None = None,
) -> str:
    """Render compose.sonar.yaml text: the pinned server, plus a `scan`-profile scanner when `stack` is set."""
    _check_tag("server", server)
    if stack is not None and stack not in SCAN_BODY:
        raise ValueError("stack must be cli, maven, or gradle")
    project = re.sub(r"[^a-z0-9_-]", "-", str(name).lower()) if name else None
    volumes = ["sonarqube-data", "sonarqube-extensions", "sonarqube-logs"]
    lines = [
        *([f"name: {project}"] if project else []),
        "services:",
        "  sonarqube:",
        f"    image: sonarqube:{server}",
        "    ports:",
        "      - target: 9000",
        '        published: "${SONAR_PORT:-9000}"',
        "        host_ip: 127.0.0.1",
        "    environment:",
        '      SONAR_ES_BOOTSTRAP_CHECKS_DISABLE: "true"',
        "    healthcheck:",
        f"      test: {_json(['CMD-SHELL', HEALTH_CHECK])}",
        "      interval: 10s",
        "      timeout: 5s",
        "      retries: 30",
        "      start_period: 60s",
        "    volumes:",
        *_volume_lines("sonarqube-data", "/opt/sonarqube/data"),
        *_volume_lines("sonarqube-extensions", "/opt/sonarqube/extensions"),
        *_volume_lines("sonarqube-logs", "/opt/sonarqube/logs"),
    ]
    if stack:
        _check_tag("scanner", scanner)
        if not isinstance(scanner_image, str) or not SAFE_IMAGE.fullmatch(scanner_image):
            raise ValueError("scanner image is unsafe or missing")
        if not isinstance(key, str) or not SAFE_KEY.fullmatch(key) or len(key) > MAX_KEY_LENGTH:
            raise ValueError("key is unsafe or missing")
        excl = exclusions or ""
        if excl and not all(SAFE_EXCLUSION.fullmatch(p) for p in excl.split(",")):
            raise ValueError("exclusions have unsafe characters")
        sub = workdir if workdir and workdir != "." else None
        if sub is not None and (not SAFE_WORKDIR.fullmatch(sub) or ".." in sub.split("/")):
            raise ValueError("workdir is unsafe")
        if wrapper is not None and not isinstance(wrapper, bool):
            raise ValueError("wrapper must be a boolean")
        body = WRAPPER_BODY[stack] if wrapper and stack in WRAPPER_BODY else SCAN_BODY[stack]
        where = f"/{'src' if stack == 'cli' else 'tmp/work'}{f'/{sub}' if sub else ''}"
        copy = "" if stack == "cli" else "cp -a /src/. /tmp/work && "
        command = (
            f'{copy}cd {where} && {body} -Dsonar.projectKey={key} -Dsonar.host.url="$$SONAR_HOST_URL" '
            f'-Dsonar.qualitygate.wait=true -Dsonar.exclusions="$$SONAR_EXCLUSIONS"'
        )
        cache = SCAN_CACHE.get(stack)
        lines.extend(
            [
                "  scanner:",
                "    profiles:",
                "      - scan",
                f"    image: {scanner_image}:{scanner}",
                "    depends_on:",
                "      sonarqube:",
                "        condition: service_healthy",
                "    env_file:",
                "      - path: .env.sonar",
                "        required: false",
                "    environment:",
                "      - SONAR_HOST_URL=http://sonarqube:9000",
                f"      - {json.dumps(f'SONAR_EXCLUSIONS={excl}', ensure_ascii=False)}",
                "    volumes:",
                "      - type: bind",
                "        source: .",
                "        target: /src",
                "        read_only: true",
                *(_volume_lines(cache[0], cache[1]) if cache else []),
                "    entrypoint:",
                "      - sh",
                "      - -c",
                "    command:",
                f"      - {json.dumps(command, ensure_ascii=False)}",
            ]
        )
        if cache:
            volumes.append(cache[0])
    lines.extend(["volumes:", *[f"  {v}: {{}}" for v in volumes]])
    return "\n".join(lines) + "\n"


def _compose_args(*rest: str) -> list[str]:
    return ["compose", "-f", COMPOSE_FILE, *rest]


def render_tasks(existing: Any, scanner: bool = False) -> dict[str, Any]:
    """`.vscode/tasks.json` content with the sonar tasks added or replaced by label; other tasks and inputs stay."""
    if existing is not None and not isinstance(existing, dict):
        raise ValueError("tasks.json must be a JSON object")
    out: dict[str, Any] = dict(existing or {})
    out.setdefault("version", "2.0.0")
    if "tasks" in out and not isinstance(out["tasks"], list):
        raise ValueError("tasks must be an array")
    if "inputs" in out and not isinstance(out["inputs"], list):
        raise ValueError("inputs must be an array")

    def proc(label: str, args: list[str]) -> dict[str, Any]:
        return {"label": label, "type": "process", "command": "docker", "args": args, "problemMatcher": []}

    mine = [
        proc(TASK_LABELS["start"], _compose_args("up", "-d", "--wait", "sonarqube")),
        proc(TASK_LABELS["stop"], _compose_args("down")),
        *([proc(TASK_LABELS["scan"], _compose_args("run", "--rm", "scanner"))] if scanner else []),
    ]
    labels = set(TASK_LABELS.values())
    replaced: set[str] = set()
    tasks: list[Any] = []
    for task in out.get("tasks", []):
        label = task.get("label") if isinstance(task, dict) else None
        nxt = next((m for m in mine if m["label"] == label), None)
        if nxt:
            if nxt["label"] not in replaced:
                replaced.add(nxt["label"])
                tasks.append(nxt)
        elif label not in labels:
            tasks.append(task)
    out["tasks"] = [*tasks, *[m for m in mine if m["label"] not in replaced]]
    inputs = [i for i in out.get("inputs", []) if not (isinstance(i, dict) and i.get("id") == "sonarToken")]
    if inputs:
        out["inputs"] = inputs
    else:
        out.pop("inputs", None)
    return out


def _contained(d: Deps, directory: str, file: str) -> bool:
    """True when `file` (or its nearest existing ancestor) resolves to a place inside the real `directory`."""
    base = d.realpath(directory)
    if not base:
        return False
    at = file
    real = d.realpath(at)
    while not real:
        parent = os.path.dirname(at)
        if parent == at:
            return False
        at = parent
        real = d.realpath(at)
    rel = os.path.relpath(real, base)
    return rel in ("", ".") or (rel != ".." and not rel.startswith(f"..{os.sep}") and not os.path.isabs(rel))


def _line_diff(existing: str, rendered: str) -> list[str]:
    """Order-aware line diff (LCS): `-` for existing lines missing from the render, `+` for the reverse."""
    a = existing.split("\n")
    b = rendered.split("\n")
    lcs = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a) - 1, -1, -1):
        for j in range(len(b) - 1, -1, -1):
            lcs[i][j] = lcs[i + 1][j + 1] + 1 if a[i] == b[j] else max(lcs[i + 1][j], lcs[i][j + 1])
    out: list[str] = []
    i = j = 0
    while i < len(a) or j < len(b):
        if i < len(a) and j < len(b) and a[i] == b[j]:
            i += 1
            j += 1
        elif j >= len(b) or (i < len(a) and lcs[i + 1][j] >= lcs[i][j + 1]):
            out.append(f"-{a[i]}")
            i += 1
        else:
            out.append(f"+{b[j]}")
            j += 1
    return out


def compose(root: str | None = None, stack: str | None = None, force: bool = False, deps: Deps | None = None) -> Result:
    """Write compose.sonar.yaml and .vscode/tasks.json under `root`; an existing compose file is kept unless `force`."""
    if not root:
        raise ValueError("--root is required")
    d = deps or Deps()
    directory = os.path.abspath(root)
    det = detect(directory, stack, d)
    result: Result = {
        "path": None,
        "stack": det["stack"],
        "services": [],
        "server": None,
        "scanner": None,
        "tasks": None,
        "taskLabels": [],
        "dropped": det["dropped"],
    }
    if det.get("ask"):
        return {**result, "ask": det["ask"]}
    file = os.path.join(directory, COMPOSE_FILE)
    keep = d.exists(file) and not force
    tasks_file = os.path.join(directory, TASKS_FILE)
    if (
        not _contained(d, directory, file)
        or not _contained(d, directory, tasks_file)
        or d.is_symlink(file)
        or d.is_symlink(tasks_file)
    ):
        raise RuntimeError("target path is a symlink or resolves outside the repo root")
    t = tags(det["stack"], det["jdk"], d)
    with_scanner = bool(det["stack"])
    yaml = render_compose(
        name=det["name"],
        key=det["key"],
        stack=det["stack"],
        workdir=det["workdir"],
        wrapper=det["wrapper"],
        server=t["server"],
        scanner_image=t["scannerImage"],
        scanner=t["scanner"],
        exclusions=det["exclusions"],
    )
    # Parse and render the tasks before the first write, so a failure leaves nothing half-written.
    text = d.read_text(tasks_file)
    existing = None
    plain = True
    if text is not None:
        try:
            existing = json.loads(text)
        except json.JSONDecodeError:
            plain = False
    merged = render_tasks(existing, with_scanner) if plain else None
    if keep:
        current = d.read_text(file) or ""
        result["existing"] = "identical" if current == yaml else "differs"
        result["diff"] = [] if result["existing"] == "identical" else _line_diff(current, yaml)
        if result["existing"] == "differs":
            # A kept file this skill did not write is never validated, started, or configured; the caller stops.
            return {**result, "path": file, "stop": f"{COMPOSE_FILE} not created by this skill"}
    else:
        d.write_text(file, yaml)
    result.update(
        {
            "path": file,
            "services": ["sonarqube", "scanner"] if with_scanner else ["sonarqube"],
            "server": f"sonarqube:{t['server']}",
            "scanner": f"{t['scannerImage']}:{t['scanner']}" if with_scanner else None,
        }
    )
    if det.get("stop"):
        result["stop"] = det["stop"]
    if merged is None:
        return {**result, "tasksStop": ".vscode/tasks.json is not plain JSON"}
    d.write_text(tasks_file, json.dumps(merged, indent=2, ensure_ascii=False) + "\n")
    labels = [x.get("label") for x in merged["tasks"] if isinstance(x, dict)]
    return {
        **result,
        "tasks": tasks_file,
        "taskLabels": [label for label in labels if isinstance(label, str) and label.startswith("sonar: ")],
    }


def _parse_env(text: str | None) -> dict[str, str]:
    """Plain `KEY=VALUE` lines of an env file; comments and blank lines are skipped."""
    env: dict[str, str] = {}
    for raw in re.split(r"\r?\n", text or ""):
        line = raw.strip()
        if not line or line[0] == "#":
            continue
        i = line.find("=")
        if i > 0:
            env[line[:i].strip()] = line[i + 1 :].strip()
    return env


def _generate_password(d: Deps) -> str:
    """A 24-character password with at least one upper, lower, digit, and special character from `d.random_bytes`."""
    everything = "".join(PASSWORD_CLASSES)
    data = d.random_bytes(PASSWORD_LENGTH * 2)
    chars = [cls[data[i] % len(cls)] for i, cls in enumerate(PASSWORD_CLASSES)]
    chars += [everything[data[i + 4] % len(everything)] for i in range(PASSWORD_LENGTH - len(PASSWORD_CLASSES))]
    for i in range(len(chars) - 1, 0, -1):
        j = data[PASSWORD_LENGTH + i] % (i + 1)
        chars[i], chars[j] = chars[j], chars[i]
    return "".join(chars)


def _basic(login: str, password: str) -> str:
    return "Basic " + base64.b64encode(f"{login}:{password}".encode()).decode("ascii")


def _call(d: Deps, base: str, auth: str, method: str, endpoint: str, form: Mapping[str, str] | None = None) -> Response:
    """One SonarQube API call; form bodies are URL-encoded and the response is returned unread."""
    headers = {"Authorization": auth}
    body = None
    if form:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        body = urllib.parse.urlencode(form)
    return d.fetch(f"{base}/{endpoint}", method, headers, body)


def _call_json(d: Deps, base: str, auth: str, method: str, endpoint: str, form: Mapping[str, str] | None = None) -> Any:
    """The response JSON of a call that must answer 2xx; the error names the endpoint and status, never the body."""
    res = _call(d, base, auth, method, endpoint, form)
    if not res.ok:
        raise RuntimeError(f"{endpoint.split('?')[0]} failed ({res.status})")
    return {} if res.status == 204 else res.json()


def _js_string(data: Any, key: str) -> str:
    if not isinstance(data, dict) or key not in data:
        return "undefined"
    value = data[key]
    return "null" if value is None else str(value)


def _wait_up(d: Deps, base: str) -> str:
    """Poll api/system/status until `UP`; returns the last status seen (`unreachable` when no answer)."""
    status = "unreachable"
    for i in range(STATUS_ATTEMPTS):
        try:
            res = _call(d, base, _basic("", ""), "GET", "api/system/status")
            status = _js_string(res.json(), "status") if res.ok else f"HTTP {res.status}"
        except NetworkError:
            status = "unreachable"
        if status == "UP":
            return status
        if i < STATUS_ATTEMPTS - 1:
            d.sleep(STATUS_WAIT_S)
    return status


def _valid_login(d: Deps, base: str, login: str, password: str) -> bool:
    res = _call(d, base, _basic(login, password), "GET", "api/authentication/validate")
    if not res.ok:
        return False
    data = res.json()
    return isinstance(data, dict) and data.get("valid") is True


def _ensure_ignored(d: Deps, directory: str) -> str:
    """Append `.env.sonar` to .gitignore unless git already ignores it; returns `added` or `present`."""
    try:
        d.git(["check-ignore", "-q", ENV_FILE], directory)
        return "present"
    except CommandError as err:
        if err.returncode != 1:
            raise
    file = os.path.join(directory, GITIGNORE_FILE)
    if not _contained(d, directory, file) or d.is_symlink(file):
        raise RuntimeError(".gitignore is a symlink or resolves outside the repo root")
    text = d.read_text(file) or ""
    d.write_text(file, f"{text}{chr(10) if text and not text.endswith(chr(10)) else ''}{ENV_FILE}\n")
    return "added"


def _published_port(d: Deps, directory: str) -> int:
    """The host port Docker published for the sonarqube container (`127.0.0.1:9001`, `[::]:9001`)."""
    out = str(d.docker(_compose_args("port", "sonarqube", "9000"), directory))
    line = next((raw for raw in re.split(r"\r?\n", out) if raw.strip()), "")
    m = re.search(r":([0-9]+)\Z", line.strip())
    if not m or not 1 <= int(m.group(1)) <= 65535:
        raise RuntimeError("sonarqube port not published")
    return int(m.group(1))


def _empty_result() -> Result:
    """The all-null `configure` result; callers fill in what they reached."""
    return {
        "env": None,
        "url": None,
        "password": None,
        "project": None,
        "token": None,
        "tokenType": None,
        "gitignore": None,
    }


def configure(root: str | None = None, deps: Deps | None = None, *, stack: str | None = None) -> Result:
    """Configure the running server (admin password, project, analysis token) and write `.env.sonar`; no secrets."""
    if not root:
        raise ValueError("--root is required")
    d = deps or Deps()
    directory = os.path.abspath(root)
    file = os.path.join(directory, ENV_FILE)
    if not _contained(d, directory, file) or d.is_symlink(file):
        raise RuntimeError(f"{ENV_FILE} is a symlink or resolves outside the repo root")
    existing = d.read_text(file)
    if isinstance(existing, str) and not existing.startswith(ENV_MARKER):
        return {**_empty_result(), "stop": f"{ENV_FILE} not created by this skill"}
    env = _parse_env(existing)
    port = _published_port(d, directory)
    det = detect(directory, stack, d)
    result = {**_empty_result(), "url": f"http://localhost:{port}"}
    base = f"http://127.0.0.1:{port}"

    def persist(values: Mapping[str, str]) -> None:
        # Ignores the file first, then writes it, so a secret is never on disk unignored; called again as values arrive.
        if result["gitignore"] is None:
            result["gitignore"] = _ensure_ignored(d, directory)
        env.update(values)
        body = "\n".join(f"{k}={v}" for k, v in env.items())
        header = f"{ENV_MARKER}. Docker Compose interpolation reads the shell or .env, not this file.\n"
        d.write_text(file, f"{header}{body}\n", 0o600)
        result["env"] = file

    status = _wait_up(d, base)
    if status != "UP":
        return {**result, "stop": f"server not UP ({status})"}

    password = env.get("SONAR_ADMIN_PASSWORD")
    if password and _valid_login(d, base, "admin", password):
        outcome = "reused"
        result["password"] = outcome
    elif _valid_login(d, base, "admin", "admin"):
        password = _generate_password(d)
        form = {"login": "admin", "previousPassword": "admin", "password": password}
        res = _call(d, base, _basic("admin", "admin"), "POST", "api/users/change_password", form)
        if not res.ok:
            raise RuntimeError(f"api/users/change_password failed ({res.status})")
        persist({"SONAR_ADMIN_PASSWORD": password})
        outcome = "set"
        result["password"] = outcome
    else:
        return {**result, "stop": "admin password unknown"}

    auth = _basic("admin", password)
    project_key = det["key"] if det["stack"] and det["key"] else None
    if project_key:
        quoted = urllib.parse.quote(project_key, safe="-_.!~*'()")
        found = _call_json(d, base, auth, "GET", f"api/projects/search?projects={quoted}")
        components = found.get("components") if isinstance(found, dict) else None
        exists = isinstance(components, list) and any(
            isinstance(c, dict) and c.get("key") == project_key for c in components
        )
        if not exists:
            _call_json(
                d,
                base,
                auth,
                "POST",
                "api/projects/create",
                {"project": project_key, "name": det["name"] or project_key},
            )
        result["project"] = "exists" if exists else "created"
    listed = _call_json(d, base, auth, "GET", "api/user_tokens/search")
    user_tokens = listed.get("userTokens") if isinstance(listed, dict) else None
    rotated = isinstance(user_tokens, list) and any(
        isinstance(t, dict) and t.get("name") == CREDENTIAL_LABEL for t in user_tokens
    )
    revoked = _call(d, base, auth, "POST", "api/user_tokens/revoke", {"name": CREDENTIAL_LABEL})
    if not revoked.ok:
        missing = revoked.status == 404 or (
            revoked.status == 400 and re.search("not found", revoked.text(), re.IGNORECASE) is not None
        )
        if not missing:
            raise RuntimeError(f"api/user_tokens/revoke failed ({revoked.status})")
    result["tokenType"] = "PROJECT_ANALYSIS_TOKEN" if project_key else "GLOBAL_ANALYSIS_TOKEN"
    mint_form = {
        "name": CREDENTIAL_LABEL,
        "type": result["tokenType"],
        **({"projectKey": project_key} if project_key else {}),
    }
    minted = _call_json(d, base, auth, "POST", "api/user_tokens/generate", mint_form)
    token = minted.get("token") if isinstance(minted, dict) else None
    if not isinstance(token, str) or not token:
        raise RuntimeError("api/user_tokens/generate failed (no token)")
    result["token"] = "rotated" if rotated else "created"

    persist({"SONAR_HOST_URL": result["url"], "SONAR_TOKEN": token, "SONAR_ADMIN_PASSWORD": password})
    return result


class UsageError(Exception):
    """Raised by the parser instead of exiting, so `main` owns the output and exit code."""


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise UsageError(message)


def _build_parser() -> argparse.ArgumentParser:
    parser = _Parser(prog=LABEL, allow_abbrev=False, add_help=False)
    subs = parser.add_subparsers(dest="sub")
    for name, flags in {
        "detect": ["--root", "--stack"],
        "tags": ["--stack", "--jdk"],
        "compose": ["--root", "--stack"],
        "configure": ["--root", "--stack"],
    }.items():
        sub = subs.add_parser(name, allow_abbrev=False, add_help=False)
        for flag in flags:
            sub.add_argument(flag, default=None)
        if name == "compose":
            sub.add_argument("--force", action="store_true")
    return parser


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or Deps()
    try:
        args = _build_parser().parse_args(argv)
    except UsageError:
        args = None
    if args is None or args.sub is None:
        d.error(USAGE)
        return 2
    if args.sub == "detect":
        d.log(_json(detect(args.root, args.stack, d)))
    elif args.sub == "tags":
        d.log(_json(tags(args.stack, args.jdk, d)))
    elif args.sub == "compose":
        d.log(_json(compose(args.root, args.stack, args.force, d)))
    else:
        d.log(_json(configure(args.root, d, stack=args.stack)))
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
