#!/usr/bin/env python3
"""Paths of this repository that linters and formatters should ignore, each with its evidence.

Every path comes from the repository itself: its `.gitignore` files, `.gitattributes`, installed packages, lock files,
minified files, and "generated" header comments. Read-only; `.env*` and key files are never opened or listed.

CLI: `ignore_paths.py --root <abs git root>`, JSON on stdout. `paths` are to be ignored; `review` needs a look first.
Exit 0 = listed; 1 = git failed; 2 = bad arguments.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

LABEL = "ignore-paths"
GIT_TIMEOUT = 60  # seconds; listing is local, so a longer run means a hung git
HEAD_BYTES = 4000  # a "generated" notice stands at the top of a file
HEAD_LINES = 10
SECRET = re.compile(r"(^|/)(\.env[^/]*|[^/]+\.(pem|key|p12|pfx))$", re.IGNORECASE)  # never opened or listed
LOCKFILE = re.compile(
    r"(package-lock|npm-shrinkwrap|packages\.lock)\.json|pnpm-lock\.yaml|\.terraform\.lock\.hcl|bun\.lockb?"
    r"|(yarn|composer|Cargo|Gemfile|uv|poetry|pdm|Pipfile|deno|flake|mix|pubspec|Podfile)\.lock|(go|go\.work)\.sum",
    re.IGNORECASE,
)
MINIFIED = re.compile(r"\.min\.(js|mjs|cjs|css|html)$|\.(js|mjs|cjs|css)\.map$", re.IGNORECASE)
COMMENT_STARTS = ("//", "#", "/*", "*", "<!--", "--", ";", "%")
MARKER = re.compile(r"(?:this (?:file|code) is )?@generated\b|auto-?generated>", re.IGNORECASE)  # starts a comment line
NOTICE = re.compile(
    r"code generated .{0,200}do not edit|this file (?:was|is|has been) auto(?:matically |-)?generated"
    r"|(?:auto-?generated|generated (?:by|from|automatically))\b.{0,200}do not (?:edit|modify|change|make)",
    re.IGNORECASE,
)
PACKAGES = {"node_modules", "bower_components", "Pods"}  # directories only a package manager fills
# What Go, Composer, and Bundler leave in `vendor/`; without it, the directory may hold the repo's own files.
VENDOR_PROOF = ("modules.txt", "autoload.php", "composer/", "bundle/")
PLACEHOLDERS = {".gitkeep", ".keep", ".gitignore"}  # files that only keep an output directory in git
SUFFIX_PATTERN = re.compile(r"\*(\.[\w.-]+)")  # a `.gitignore` line such as `*.min.js`
OUTPUT_NAMES = {"dist", "build", "out", "coverage", "generated", "__generated__", "third_party", "vendor"}
MARKS = ("linguist-generated", "linguist-vendored")


def _git(root: str, args: Sequence[str], stdin: bytes | None = None) -> bytes:
    command = ["git", "-C", root, *args]
    result = subprocess.run(command, input=stdin, capture_output=True, timeout=GIT_TIMEOUT, check=False)
    # `check-ignore` exits 1 when no path is ignored, which is an answer and not a failure.
    if result.returncode != 0 and not (args[0] == "check-ignore" and result.returncode == 1):
        raise RuntimeError(result.stderr.decode("utf-8", "replace").strip() or f"git {args[0]} failed")
    return result.stdout


def _read_head(path: str) -> bytes:
    """First bytes of a regular file; empty for a symlink, a submodule directory, or a deleted path."""
    target = Path(path)
    if target.is_symlink() or not target.is_file():
        return b""
    with target.open("rb") as handle:
        return handle.read(HEAD_BYTES)


def _walk(path: str) -> Iterable[str]:
    for _, _, names in os.walk(path):
        yield from names


def _error(text: str) -> None:
    print(text, file=sys.stderr)


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    git: Callable[..., bytes] = _git
    read_head: Callable[[str], bytes] = _read_head
    walk: Callable[[str], Iterable[str]] = _walk
    log: Callable[[str], None] = print
    error: Callable[[str], None] = _error


def file_type(name: str) -> str:
    """Lowercase extension of a file name, or the name itself when it has none."""
    stem, dot, extension = name.rpartition(".")
    return extension.lower() if stem and dot and extension else name


def is_generated(head: bytes) -> bool:
    """Whether a comment in the first lines says that a tool wrote the file."""
    if b"\0" in head:
        return False
    lines = head.decode("utf-8-sig", "replace").splitlines()[:HEAD_LINES]
    comments = [line.strip().lstrip("/#*<!-;% ") for line in lines if line.strip().startswith(COMMENT_STARTS)]
    # A notice may span lines, so the sentence is searched in the joined comment text.
    return any(MARKER.match(text) for text in comments) or bool(NOTICE.search(" ".join(comments)))


def package_dir(path: str, files: set[str]) -> str | None:
    """The installed-package directory that holds the path, or None."""
    parts = path.split("/")[:-1]
    for index, part in enumerate(parts):
        prefix = "/".join(parts[: index + 1]) + "/"
        if part in PACKAGES:
            return prefix
        if part == "vendor" and any(file.startswith(prefix + proof) for file in files for proof in VENDOR_PROOF):
            return prefix
    return None


def extensions(names: Iterable[str]) -> set[str]:
    """Extensions in a directory; a file with none is left out, because no tool finds it there."""
    return {file_type(name) for name in names if "." in name[1:]}


def _parents(path: str) -> list[str]:
    """Directories that hold the path, topmost first, each with a trailing slash."""
    inner = path.rstrip("/")
    return [inner[: index + 1] for index, char in enumerate(inner) if char == "/"]


def collapse(chosen: set[str], files: set[str]) -> dict[str, list[str]]:
    """Replace files by their directory when everything in it is chosen, it directly holds one, and it has two."""
    mixed = {parent for path in files - chosen for parent in _parents(path)}
    direct = {_parents(path)[-1] for path in chosen if "/" in path}
    groups: dict[str, list[str]] = {}
    for path in sorted(chosen):
        entry = next((parent for parent in _parents(path) if parent in direct and parent not in mixed), path)
        groups.setdefault(entry, []).append(path)
    return {(entry if len(members) > 1 else members[0]): members for entry, members in groups.items()}


def _split(raw: bytes) -> list[str]:
    return [os.fsdecode(item) for item in raw.split(b"\0") if item]


def _join(paths: Iterable[str]) -> bytes:
    return b"".join(os.fsencode(path) + b"\0" for path in paths)


def _marked(root: str, files: list[str], deps: Deps) -> tuple[set[str], set[str]]:
    """Files that `.gitattributes` marks as generated or vendored, and those it marks as not generated."""
    if not files:
        return set(), set()
    fields = _split(deps.git(root, ["check-attr", "-z", "--stdin", *MARKS], _join(files)))
    rows = list(zip(*[iter(fields)] * 3, strict=True))
    marked = {path for path, _, value in rows if value in ("set", "true")}
    return marked, {path for path, mark, value in rows if mark == MARKS[0] and value in ("unset", "false")}


def _on_disk(root: str, deps: Deps) -> list[str]:
    """Topmost paths on disk that the repository's own `.gitignore` files match; private excludes do not count."""
    listing = ["ls-files", "-z", "--others", "--ignored", "--exclude-per-directory=.gitignore"]
    found = _split(deps.git(root, [*listing, "--directory"]))
    folders = [path for path in found if path.endswith("/")]
    if not folders:
        return found
    matched = set(_split(deps.git(root, ["check-ignore", "-z", "--stdin"], _join(folders))))
    result = [path for path in found if not path.endswith("/") or path in matched]
    # Git also names a folder that only holds ignored paths, such as `web/` for `web/node_modules/`: look inside it.
    for folder in (path for path in folders if path not in matched):
        inside = _split(deps.git(root, [*listing, "--", f":(literal){folder}"]))
        parents = sorted({parent for path in inside for parent in _parents(path)})
        ignored = set(_split(deps.git(root, ["check-ignore", "-z", "--stdin"], _join(parents)))) if parents else set()
        # A directory whose own `.gitignore` ignores that file too, such as `.venv/`, leaves itself out as a whole.
        ignored |= {path.removesuffix(".gitignore") for path in inside if path.endswith("/.gitignore")}
        result.extend(next((parent for parent in _parents(path) if parent in ignored), path) for path in inside)
    listed = set(result)
    return sorted(path for path in listed if listed.isdisjoint(_parents(path)))


def _suffixes(root: str, paths: list[str], files: set[str], deps: Deps) -> dict[str, str]:
    """Paths that a root `.gitignore` line such as `*.min.js` matches, when no file of the repo has that ending."""
    if not paths:
        return {}
    fields = _split(deps.git(root, ["check-ignore", "-v", "-z", "--stdin"], _join(paths)))
    result = {}
    for source, _, pattern, path in zip(*[iter(fields)] * 4, strict=True):
        suffix = SUFFIX_PATTERN.fullmatch(pattern)
        if source == ".gitignore" and suffix and not any(file.endswith(suffix[1]) for file in files):
            result[path] = pattern
    return result


def _git_ignored(root: str, files: set[str], deps: Deps) -> list[dict[str, Any]]:
    """Group the git-ignored paths; a name found in several places becomes one entry for any depth."""
    own = {parent for path in files if path.rsplit("/", 1)[-1] not in PLACEHOLDERS for parent in _parents(path)}
    kept = {parent for path in files for parent in _parents(path)} - own  # tracked only through a placeholder file
    found = sorted(
        {
            next((parent for parent in _parents(path) if parent in kept), path)
            for path in _on_disk(root, deps)
            if not SECRET.search(path)
        }
    )
    kept_names = {part for path in files for part in path.split("/")[:-1]}
    names = [path.rstrip("/").rsplit("/", 1)[-1] for path in found if path.endswith("/")]
    suffixes = _suffixes(root, [path for path in found if not path.endswith("/")], files, deps)
    groups: dict[tuple[str, bool], set[str]] = {}
    places: dict[str, list[str]] = {}
    for path in found:
        name = path.rstrip("/").rsplit("/", 1)[-1]
        if path.endswith("/"):
            anywhere = names.count(name) > 1 and name not in kept_names
            entry, types = (f"{name}/" if anywhere else path, extensions(deps.walk(f"{root}/{path}")))
            if anywhere:
                places.setdefault(entry, []).append(path)
        else:
            anywhere = path in suffixes
            entry, types = (suffixes.get(path, path), {file_type(name)})
        groups.setdefault((entry, anywhere), set()).update(types)
    return [
        {"path": path, "anywhere": anywhere, "reason": "git-ignored", "types": sorted(types)}
        | ({"found": places[path]} if anywhere and path in places else {})
        for (path, anywhere), types in groups.items()
        if types
    ]


def find(root: str, deps: Deps) -> dict[str, Any]:
    """Collect the paths to ignore and those that need a look."""
    files = sorted(set(_split(deps.git(root, ["ls-files", "-z", "--cached", "--others", "--exclude-standard"]))))
    readable = [path for path in files if not SECRET.search(path)]
    known = set(readable)
    marked, own = _marked(root, readable, deps)
    reasons: dict[str, set[str]] = {}
    for path in readable:
        name = path.rsplit("/", 1)[-1]
        if package_dir(path, known):
            reason = "installed packages"
        elif LOCKFILE.fullmatch(name):
            reason = "lock file"
        elif path in marked:
            reason = "marked in .gitattributes"
        elif path in own:
            continue
        elif MINIFIED.search(name):
            reason = "minified or source map"
        elif is_generated(deps.read_head(f"{root}/{path}")):
            reason = "generated header"
        else:
            continue
        reasons.setdefault(reason, set()).add(path)
    paths = _git_ignored(root, known, deps)
    for reason, chosen in reasons.items():
        if reason == "installed packages":
            groups: dict[str, list[str]] = {}
            for path in sorted(chosen):
                groups.setdefault(str(package_dir(path, known)), []).append(path)
        else:
            groups = collapse(chosen, known)
        for path, members in groups.items():
            types = sorted({file_type(member.rsplit("/", 1)[-1]) for member in members})
            paths.append({"path": path, "anywhere": False, "reason": reason, "types": types})
    decided = set().union(*reasons.values()) if reasons else set()
    review: dict[str, set[str]] = {}
    for path in readable:
        parts = path.split("/")[:-1]
        index = next((i for i, part in enumerate(parts) if part in OUTPUT_NAMES), None)
        if path not in decided and index is not None:
            name = file_type(path.rsplit("/", 1)[-1])
            review.setdefault("/".join(parts[: index + 1]) + "/", set()).add(name)
    return {
        "paths": sorted(paths, key=lambda item: item["path"]),
        "review": [{"path": path, "types": sorted(types)} for path, types in sorted(review.items())],
    }


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or Deps()
    parser = argparse.ArgumentParser(prog=LABEL, description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.add_argument("--root")
    args, _ = parser.parse_known_args(argv)
    if not args.root or not os.path.isabs(args.root):
        d.error("usage: ignore_paths.py --root <absolute git root>")
        return 2
    d.log(json.dumps({"ok": True, "errors": [], **find(args.root, d)}, separators=(",", ":")))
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
