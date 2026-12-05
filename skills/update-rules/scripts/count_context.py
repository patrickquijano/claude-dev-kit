#!/usr/bin/env python3
"""Context size for update-rules: always-loaded memory file line counts and rule `paths` glob match counts.

Counts non-blank lines of the always-loaded memory files and the tracked-file matches of each rule `paths` glob.
Read-only; outside a git repo the glob counts come from a directory walk.
CLI: `count_context.py <project-dir>`, JSON on stdout. Exit 0 = ok, 1 = directory missing, 2 = bad arguments.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from collections import deque
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, NamedTuple

LABEL = "count-context"
MAX_HOPS = 4
MAX_WALK_ENTRIES = 50000
SKIP_DIRS = {".git", "node_modules", "vendor", "dist", ".venv"}
FRONTMATTER = re.compile(r"^---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", re.DOTALL)
GLOB_ESCAPED = set(".+^$()|[]\\")


class Entry(NamedTuple):
    """One directory entry as the walk sees it."""

    name: str
    is_dir: bool
    is_file: bool


def _unquote(text: str) -> str:
    stripped = text.strip()
    quoted = re.fullmatch(r"(['\"])(.*)\1", stripped)
    return quoted.group(2) if quoted else stripped


def count_non_blank(text: str | None) -> int:
    """Count the lines that are not blank."""
    return sum(1 for line in re.split(r"\r?\n", text or "") if line.strip() != "")


def parse_paths(text: str | None) -> list[str]:
    """Read `paths` globs from the YAML frontmatter: a block list, an inline `[a, b]` list, or one scalar."""
    match = FRONTMATTER.match(text or "")
    if not match:
        return []
    lines = re.split(r"\r?\n", match.group(1))
    at = next((i for i, line in enumerate(lines) if re.match(r"paths\s*:", line)), -1)
    if at < 0:
        return []
    inline = re.sub(r"^paths\s*:", "", lines[at]).strip()
    if inline:
        items = re.split(r",(?![^{]*\})", re.sub(r"^\[|\]$", "", inline))
        return [g for g in map(_unquote, items) if g]
    globs = []
    for line in lines[at + 1 :]:
        item = re.match(r"\s+-\s+(.*)$", line)
        if not item:
            if line.strip() == "" or re.match(r"\s+#", line):
                continue
            break
        globs.append(_unquote(item.group(1)))
    return [g for g in globs if g]


def find_imports(text: str | None) -> list[str]:
    """Find relative `@path` imports outside code fences and code spans; home and absolute paths are skipped."""
    found = []
    fence: str | None = None
    for raw in re.split(r"\r?\n", text or ""):
        marker = re.match(r"\s*(```+|~~~+)", raw)
        if marker:
            if fence is None:
                fence = marker.group(1)
            elif marker.group(1)[0] == fence[0] and len(marker.group(1)) >= len(fence):
                fence = None
            continue
        if fence is not None:
            continue
        for imp in re.finditer(r"(?:^|\s)@(\S+)", re.sub(r"`[^`]*`", "", raw)):
            candidate = re.sub(r"[.,;:)]+$", "", imp.group(1))
            if candidate and not candidate.startswith("~") and not os.path.isabs(candidate):
                found.append(candidate)
    return found


def matches_glob(file: str, glob: str) -> bool:
    """Match a posix path: `**/` spans zero or more dirs, `**` anything, `*` and `?` one segment, `{a,b}` alternates."""
    regex = ""
    depth = 0
    i = 0
    while i < len(glob):
        c = glob[i]
        if c == "*" and glob[i + 1 : i + 2] == "*":
            slash = glob[i + 2 : i + 3] == "/"
            regex += "(?:.*/)?" if slash else ".*"
            i += 2 if slash else 1
        elif c == "*":
            regex += "[^/]*"
        elif c == "?":
            regex += "[^/]"
        elif c == "{":
            depth += 1
            regex += "(?:"
        elif c == "}" and depth:
            depth -= 1
            regex += ")"
        elif c == "," and depth:
            regex += "|"
        else:
            regex += "\\" + c if c in GLOB_ESCAPED else c
        i += 1
    return depth == 0 and re.fullmatch(regex, file) is not None


def _inside(root: str, target: str) -> bool:
    rel = os.path.relpath(target, root)
    return rel not in ("", ".") and not rel.startswith("..") and not os.path.isabs(rel)


def _run_git(args: Sequence[str], env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], capture_output=True, text=True, timeout=30, env=env, check=False)


def git_tracked(
    root: str, run: Callable[[Sequence[str], dict[str, str]], subprocess.CompletedProcess[str]] = _run_git
) -> list[str] | None:
    """List the tracked files of a git work tree; None when `root` is not inside one, any other failure raises."""
    result = run(["-C", root, "ls-files", "-z"], {**os.environ, "LC_ALL": "C"})
    if result.returncode == 0:
        return [name for name in result.stdout.split("\0") if name]
    if result.returncode == 128 and "not a git repository" in (result.stderr or ""):
        return None
    raise RuntimeError(f"git ls-files exited {result.returncode}: {(result.stderr or '').strip()}")


def _read_dir(path: str) -> list[Entry]:
    return [Entry(e.name, e.is_dir(follow_symlinks=False), e.is_file(follow_symlinks=False)) for e in os.scandir(path)]


def walk_files(root: str, read_dir: Callable[[str], list[Entry]] = _read_dir) -> tuple[list[str], bool]:
    """Walk up to MAX_WALK_ENTRIES regular files under `root` as sorted posix paths; the fallback outside a git repo.

    Heavy dirs and unreadable subdirectories are skipped. The second item is True when the cap cut the walk short.
    """
    found: list[str] = []
    capped = False

    def visit(rel: str) -> None:
        nonlocal capped
        try:
            entries = read_dir(os.path.join(root, rel) if rel else root)
        except PermissionError:
            if rel:
                return
            raise
        for entry in entries:
            if capped:
                return
            nxt = f"{rel}/{entry.name}" if rel else entry.name
            if entry.is_dir:
                if entry.name not in SKIP_DIRS:
                    visit(nxt)
            elif entry.is_file:
                if len(found) >= MAX_WALK_ENTRIES:
                    capped = True
                else:
                    found.append(nxt)

    visit("")
    return sorted(found), capped


def _list_rules(rules_dir: str) -> list[str]:
    base = Path(rules_dir)
    return [p.relative_to(base).as_posix() for p in base.rglob("*")]


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    exists: Callable[[str], bool]
    read_file: Callable[[str], str]
    list_rules: Callable[[str], list[str]]
    tracked_files: Callable[[str], list[str] | None]
    walk_files: Callable[[str], tuple[list[str], bool]]
    matches_glob: Callable[[str, str], bool]
    log: Callable[[str], None]
    error: Callable[[str], None]


def real_deps() -> Deps:
    return Deps(
        os.path.exists,
        lambda path: Path(path).read_text(encoding="utf-8"),
        _list_rules,
        git_tracked,
        walk_files,
        matches_glob,
        print,
        lambda text: print(text, file=sys.stderr),
    )


def count_context(root: str, d: Deps) -> dict[str, Any]:
    """Count always-loaded files (project, then ancestors) and each path-scoped rule's glob matches."""
    project: list[dict[str, Any]] = []
    queue: deque[tuple[str, int]] = deque()
    seen: set[str] = set()

    def add(file: str, hop: int) -> None:
        if file in seen:
            return
        seen.add(file)
        rel = os.path.relpath(file, root).replace(os.sep, "/")
        project.append({"path": rel, "lines": count_non_blank(d.read_file(file))})
        queue.append((file, hop))

    for rel in ("CLAUDE.md", ".claude/CLAUDE.md", "CLAUDE.local.md"):
        file = os.path.join(root, rel)
        if d.exists(file):
            add(file, 0)
    rules_dir = os.path.join(root, ".claude", "rules")
    scoped: list[dict[str, Any]] = []
    if d.exists(rules_dir):
        names = sorted(n.replace(os.sep, "/") for n in d.list_rules(rules_dir) if n.endswith(".md"))
        for name in names:
            file = os.path.join(rules_dir, name)
            globs = parse_paths(d.read_file(file))
            if globs:
                scoped.append({"file": f".claude/rules/{name}", "globs": globs})
            else:
                add(file, 0)
    while queue:
        file, hop = queue.popleft()
        if hop >= MAX_HOPS:
            continue
        for imp in find_imports(d.read_file(file)):
            target = os.path.normpath(os.path.join(os.path.dirname(file), imp))
            if _inside(root, target) and d.exists(target):
                add(target, hop + 1)
    # Mirrors Claude Code's ancestor CLAUDE.md loading; only paths and line counts leave the script.
    ancestors: list[dict[str, Any]] = []
    directory = os.path.dirname(root)
    while True:
        file = os.path.join(directory, "CLAUDE.md")
        if d.exists(file):
            ancestors.append({"path": file, "lines": count_non_blank(d.read_file(file))})
        if os.path.dirname(directory) == directory:
            break
        directory = os.path.dirname(directory)
    tracked: list[str] = []
    capped = False
    if scoped:
        listed = d.tracked_files(root)
        tracked, capped = (listed, False) if listed is not None else d.walk_files(root)
    rules = [
        {
            "file": rule["file"],
            "globs": [
                {"glob": glob, "matches": sum(1 for f in tracked if d.matches_glob(f, glob))} for glob in rule["globs"]
            ],
        }
        for rule in scoped
    ]
    total_project = sum(f["lines"] for f in project)
    total_ancestors = sum(f["lines"] for f in ancestors)
    result: dict[str, Any] = {
        "root": root,
        "project": project,
        "ancestors": ancestors,
        "alwaysLoaded": f"{total_project} + {total_ancestors}",
        "rules": rules,
    }
    if capped:
        result["walkCapped"] = MAX_WALK_ENTRIES
    return result


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or real_deps()
    parser = argparse.ArgumentParser(prog=LABEL, description="Count always-loaded context lines and rule glob matches.")
    parser.add_argument("project_dir", nargs="*")
    args = parser.parse_args(argv)
    if len(args.project_dir) != 1:
        d.error("usage: count_context.py <project-dir>")
        return 2
    root = os.path.abspath(args.project_dir[0])
    if not d.exists(root):
        d.error(f"count-context: {root} does not exist")
        return 1
    d.log(json.dumps(count_context(root, d), ensure_ascii=False, separators=(",", ":")))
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
