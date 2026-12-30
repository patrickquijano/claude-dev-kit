#!/usr/bin/env python3
"""Paths of this repository that linters and formatters should ignore, each with its evidence.

Every path comes from the repository itself: its `.gitignore` files, `.gitattributes`, installed packages, lock files,
minified files, "generated" header comments, and other repositories inside it. Private excludes (`.git/info/exclude`,
`core.excludesFile`) never change the result. Read-only; `.env*` and key files are never opened or listed.

CLI: `ignore_paths.py --root <abs git root>`, JSON on stdout. `paths` are to be ignored; `review` needs a look first,
because the directory has only an output name or holds many single git-ignored files next to kept ones.
Exit 0 = listed; 1 = git failed; 2 = bad arguments.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

LABEL = "ignore-paths"
GIT_TIMEOUT = 60  # seconds; listing is local, so a longer run means a hung git
HEAD_BYTES = 4000  # a "generated" notice stands at the top of a file
HEAD_LINES = 40  # a licence comment may stand before the notice
MAX_SINGLES = 10  # more git-ignored files than this in one directory would flood an ignore list
SECRET = re.compile(r"(^|/)(\.env[^/]*|[^/]+\.(pem|key|p12|pfx))$", re.IGNORECASE)  # never opened or listed
RECORD = re.compile(r"(^|/)\.claude/open/")  # this plugin's own open-items record, written after a run
LOCKFILE = re.compile(
    r"(package-lock|npm-shrinkwrap|packages\.lock)\.json|pnpm-lock\.yaml|\.terraform\.lock\.hcl|bun\.lockb?"
    r"|(yarn|composer|Cargo|Gemfile|uv|poetry|pdm|Pipfile|deno|flake|mix|pubspec|Podfile)\.lock|(go|go\.work)\.sum",
    re.IGNORECASE,
)
MINIFIED = re.compile(r"\.min\.(js|mjs|cjs|css|html)$|\.(js|mjs|cjs|css)\.map$", re.IGNORECASE)
COMMENT_STARTS = ("//", "#", "/*", "*", "<!--", "--", ";", "%", '"""', "'''")
MARKDOWN = {"md", "markdown", "mdx"}  # `#` and `*` are headings and lists there
NOTICE = re.compile(  # matched at the start of a comment line only, so prose about generated files does not count
    r"code generated\b.{0,200}?do not edit"
    r"|this (?:file|code) (?:was|is|has been) (?:auto(?:matically )?[- ]?)?@?generated\b"
    r"|(?:auto(?:matically )?[- ]?)?generated\b.{0,200}?do not (?:edit|modify|change|make)"
    r"|@generated\b|<auto-?generated ?/?>",
    re.IGNORECASE,
)
PACKAGES = {"node_modules", "bower_components", "Pods"}  # directories only a package manager fills
# What Go, Composer, and Bundler leave in `vendor/`; without it, the directory may hold the repo's own files.
VENDOR_PROOF = ("modules.txt", "autoload.php", "composer/", "bundle/")
PLACEHOLDERS = {".gitkeep", ".keep", ".gitignore"}  # files that only keep an output directory in git
SUFFIX_PATTERN = re.compile(r"\*(\.[\w.-]+)")  # a `.gitignore` line such as `*.min.js`
OUTPUT_NAMES = {"dist", "build", "out", "coverage", "generated", "__generated__", "third_party", "vendor"}
MARKS = ("linguist-generated", "linguist-vendored")
SUBMODULE = "160000 "  # index mode of a commit of another repository


def _run(root: str, args: Sequence[str], stdin: bytes | None = None, env: dict[str, str] | None = None) -> bytes:
    result = subprocess.run(
        ["git", "-C", root, *args],
        input=stdin,
        capture_output=True,
        timeout=GIT_TIMEOUT,
        check=False,
        env={**os.environ, **(env or {})},
    )
    # `check-ignore` exits 1 when no path is ignored, which is an answer and not a failure.
    if result.returncode != 0 and not ("check-ignore" in args and result.returncode == 1):
        raise RuntimeError(result.stderr.decode("utf-8", "replace").strip() or f"git {args[0]} failed")
    return result.stdout


def _git(root: str, args: Sequence[str], stdin: bytes | None = None) -> bytes:
    if args[0] != "check-ignore":
        return _run(root, args, stdin, {"GIT_LITERAL_PATHSPECS": "1"})  # a directory may be named `:!odd`
    # `check-ignore` has no option to leave out `.git/info/exclude`, which hides the `.gitignore` match of every path
    # below a directory it names. An empty git directory has no such file; only the case setting is carried over.
    case = _run(root, ["config", "--type=bool", "--default=false", "--get", "core.ignoreCase"]).decode().strip()
    with tempfile.TemporaryDirectory() as empty:
        for name in ("objects", "refs"):
            (Path(empty) / name).mkdir()
        (Path(empty) / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8", newline="\n")
        options = ["-c", "core.excludesFile=", "-c", f"core.ignoreCase={case}"]
        return _run(
            root, [*options, *args], stdin, {"GIT_DIR": empty, "GIT_WORK_TREE": root, "GIT_LITERAL_PATHSPECS": "0"}
        )


def _read_head(path: str) -> bytes:
    """First bytes of a regular file; empty for a symlink, a submodule directory, or a deleted path."""
    target = Path(path)
    if target.is_symlink() or not target.is_file():
        return b""
    with target.open("rb") as handle:
        return handle.read(HEAD_BYTES)


def _walk(path: str) -> Iterable[str]:
    """File names below a directory or a link to one, without a `.git` folder and the open-items record."""
    for folder, folders, names in os.walk(path):
        in_claude = os.path.basename(folder.rstrip("/")) == ".claude"
        folders[:] = [name for name in folders if name != ".git" and not (in_claude and name == "open")]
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


def is_generated(head: bytes, name: str = "") -> bool:
    """Whether a comment line in the first lines starts a notice that a tool wrote the file."""
    if b"\0" in head or b"generated" not in head.lower():
        return False
    starts = "<!--" if file_type(name) in MARKDOWN else COMMENT_STARTS
    block: list[str] = []
    blocks = [block]
    for line in head.decode("utf-8-sig", "replace").splitlines()[:HEAD_LINES]:
        text = line.strip()
        if text.startswith(starts):
            block.append(text.removeprefix("<!--").lstrip("/#*!-;%\"' \t"))
        elif text:  # code ends a notice, a blank line does not
            block = []
            blocks.append(block)
    # A notice may continue on the next comment lines, so each line is matched together with the rest of its block.
    return any(NOTICE.match(" ".join(block[index:])) for block in blocks for index in range(len(block)))


def vendor_dirs(files: Iterable[str]) -> set[str]:
    """Each `vendor/` directory that holds what a package manager leaves there."""
    found = set()
    for path in files:
        for parent in _parents(path):
            if f"/{parent}".endswith("/vendor/") and path.startswith(VENDOR_PROOF, len(parent)):
                found.add(parent)
    return found


def package_dir(path: str, vendors: set[str]) -> str | None:
    """The installed-package directory that holds the path, or None; `vendors` comes from `vendor_dirs`."""
    for parent in _parents(path):
        if parent in vendors or parent.rstrip("/").rsplit("/", 1)[-1] in PACKAGES:
            return parent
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


def _listing(root: str, deps: Deps) -> tuple[list[str], list[str]]:
    """Files that are tracked or not git-ignored, and the other repositories inside this one, each with a slash."""
    missing = set(_split(deps.git(root, ["ls-files", "-z", "--deleted"])))
    files: set[str] = set()
    repos: set[str] = set()
    for item in _split(deps.git(root, ["ls-files", "-z", "--stage"])):
        fields, _, path = item.partition("\t")
        if path in missing:
            continue
        if fields.startswith(SUBMODULE):
            repos.add(f"{path}/")
        else:
            files.add(path)
    for path in _split(deps.git(root, ["ls-files", "-z", "--others", "--exclude-per-directory=.gitignore"])):
        (repos if path.endswith("/") else files).add(path)
    return sorted(path for path in files if not _hidden(path)), sorted(path for path in repos if not _hidden(path))


def _hidden(path: str) -> bool:
    return bool(SECRET.search(path) or RECORD.search(path))


def _ignore_rules(root: str, paths: Iterable[str], deps: Deps) -> dict[str, tuple[str, str]]:
    """The `.gitignore` file and pattern that ignore each path; a path that no `.gitignore` ignores is left out."""
    # `check-ignore` rejects literal pathspecs, so `./` keeps a name such as `:!odd/` from being read as magic.
    asked = _join(f"./{path}" for path in paths)
    if not asked:
        return {}
    fields = _split(deps.git(root, ["check-ignore", "-v", "-z", "--stdin"], asked))
    return {
        path.removeprefix("./"): (source, pattern)
        for source, _, pattern, path in zip(*[iter(fields)] * 4, strict=True)
        if source.rsplit("/", 1)[-1] == ".gitignore" and not os.path.isabs(source) and not pattern.startswith("!")
    }


def _on_disk(root: str, deps: Deps) -> list[str]:
    """Topmost paths on disk that the repository's own `.gitignore` files match; private excludes do not count."""
    listing = ["ls-files", "-z", "--others", "--ignored", "--exclude-per-directory=.gitignore"]
    found = _split(deps.git(root, [*listing, "--directory"]))
    folders = [path for path in found if path.endswith("/")]
    matched = _ignore_rules(root, folders, deps)
    result = [path for path in found if not path.endswith("/") or path in matched]
    # Git also names a folder that only holds ignored paths, such as `web/` for `web/node_modules/`: look inside it.
    for folder in (path for path in folders if path not in matched):
        inside = _split(deps.git(root, [*listing, "--", folder]))
        # Only the folder and what is below it: a directory above may hold tracked files.
        parents = sorted({parent for path in inside for parent in _parents(path) if parent.startswith(folder)})
        ignored = set(_ignore_rules(root, parents, deps))
        # A directory whose own `.gitignore` ignores that file too, such as `.venv/`, leaves itself out as a whole.
        ignored |= {path.removesuffix(".gitignore") for path in inside if path.endswith("/.gitignore")}
        result.extend(next((parent for parent in _parents(path) if parent in ignored), path) for path in inside)
    listed = {path for path in result if not _hidden(path)}
    return sorted(path for path in listed if listed.isdisjoint(_parents(path)))


def _suffixes(root: str, paths: list[str], files: set[str], deps: Deps) -> dict[str, str]:
    """Paths that a root `.gitignore` line such as `*.min.js` matches, when no file of the repo has that ending."""
    rules = _ignore_rules(root, paths, deps)
    patterns = {pattern for source, pattern in rules.values() if source == ".gitignore"}
    endings = {pattern: match[1] for pattern in patterns if (match := SUFFIX_PATTERN.fullmatch(pattern))}
    free = {pattern for pattern, ending in endings.items() if not any(file.endswith(ending) for file in files)}
    return {path: pattern for path, (source, pattern) in rules.items() if source == ".gitignore" and pattern in free}


def _git_ignored(root: str, files: set[str], deps: Deps) -> tuple[list[dict[str, Any]], dict[str, set[str]]]:
    """Group the git-ignored paths, a name found in several places as one entry for any depth.

    Also return the directories that hold too many single ones next to kept files, with the types of those.
    """
    own = {parent for path in files if path.rsplit("/", 1)[-1] not in PLACEHOLDERS for parent in _parents(path)}
    kept = {parent for path in files for parent in _parents(path)} - own  # tracked only through a placeholder file
    on_disk = _on_disk(root, deps)
    found = sorted({next((parent for parent in _parents(path) if parent in kept), path) for path in on_disk})
    kept_names = {part for path in files for part in path.split("/")[:-1]}
    names = Counter(path.rstrip("/").rsplit("/", 1)[-1] for path in found if path.endswith("/"))
    suffixes = _suffixes(root, [path for path in found if not path.endswith("/")], files, deps)
    groups: dict[tuple[str, bool], set[str]] = {}
    places: dict[str, list[str]] = {}
    singles: dict[str, list[str]] = {}
    for path in found:
        name = path.rstrip("/").rsplit("/", 1)[-1]
        types = extensions(deps.walk(f"{root}/{path}"))  # a link to a directory has types too, a file has none
        if path.endswith("/"):
            anywhere = names[name] > 1 and name not in kept_names
            entry = f"{name}/" if anywhere else path
        else:
            anywhere = path in suffixes
            entry = suffixes.get(path, path)
            if not types:
                types = {file_type(name)}
                if not anywhere:
                    singles.setdefault((_parents(path) or ["./"])[-1], []).append(path)
        if anywhere:
            places.setdefault(entry, []).append(path)
        groups.setdefault((entry, anywhere), set()).update(types)
    partly: dict[str, set[str]] = {}
    for folder, members in singles.items():
        if len(members) > MAX_SINGLES and (folder in own or (folder == "./" and files)):
            partly[folder] = set().union(*(groups.pop((path, False)) for path in members))
    entries = [
        {"path": path, "anywhere": anywhere, "reason": "git-ignored", "types": sorted(types)}
        | ({"found": places[path]} if anywhere else {})
        for (path, anywhere), types in groups.items()
        if types
    ]
    return entries, partly


def _entry(path: str, reason: str, types: Iterable[str]) -> dict[str, Any]:
    return {"path": path, "anywhere": False, "reason": reason, "types": sorted(types)}


def find(root: str, deps: Deps) -> dict[str, Any]:
    """Collect the paths to ignore and those that need a look."""
    files, repos = _listing(root, deps)
    known = {*files, *repos}
    vendors = vendor_dirs(known)
    marked, own = _marked(root, files, deps)
    packages: dict[str, set[str]] = {}
    reasons: dict[str, set[str]] = {}
    for path in files:
        name = path.rsplit("/", 1)[-1]
        if package := package_dir(path, vendors):
            packages.setdefault(package, set()).add(file_type(name))
            continue
        if LOCKFILE.fullmatch(name) and path not in own:
            reason = "lock file"
        elif path in marked:
            reason = "marked in .gitattributes"
        elif path in own:
            continue
        elif MINIFIED.search(name):
            reason = "minified or source map"
        elif is_generated(deps.read_head(f"{root}/{path}"), name):
            reason = "generated header"
        else:
            continue
        reasons.setdefault(reason, set()).add(path)
    paths, partly = _git_ignored(root, known, deps)
    for path in repos:
        types = extensions(deps.walk(f"{root}/{path}"))
        if package := package_dir(path, vendors):  # a package installed as a clone
            packages.setdefault(package, set()).update(types)
        else:
            paths.append(_entry(path, "other repository", types))
    paths.extend(_entry(path, "installed packages", types) for path, types in packages.items())
    for reason, chosen in reasons.items():
        for path, members in collapse(chosen, known).items():
            paths.append(_entry(path, reason, {file_type(member.rsplit("/", 1)[-1]) for member in members}))
    decided = set().union(*reasons.values())
    review: dict[str, set[str]] = {}
    for path in files:
        *parts, name = path.split("/")
        index = next((i for i, part in enumerate(parts) if part in OUTPUT_NAMES), None)
        if index is None or path in decided or name in PLACEHOLDERS or package_dir(path, vendors):
            continue
        review.setdefault("/".join(parts[: index + 1]) + "/", set()).add(file_type(name))
    for path, types in partly.items():
        review.setdefault(path, set()).update(types)
    listed = {item["path"] for item in paths}
    return {
        "paths": sorted(paths, key=lambda item: item["path"]),
        "review": [
            {"path": path, "reason": "partly git-ignored" if path in partly else "output name", "types": sorted(types)}
            for path, types in sorted(review.items())
            if path not in listed
        ],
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
