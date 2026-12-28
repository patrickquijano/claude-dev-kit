#!/usr/bin/env python3
"""State checks and line-based ignore appends for setup-graphify; `state` is read-only, `append` writes missing lines.

CLI: `graphify_state.py state --root <dir>` or `graphify_state.py append --root <dir> [--create-gitignore]`.
JSON on stdout.
Exit 0 = ok; 1 = failed (relative root, unexpected error); 2 = usage error.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, NoReturn

LABEL = "graphify-state"
GITIGNORE_BLOCK = ["graphify-out/*", "!graphify-out/graph.json", "!graphify-out/GRAPH_REPORT.md"]
CONFLICTS = {"graphify-out/", "/graphify-out", "graphify-out", "/graphify-out/"}
IGNORE_FILES = [".prettierignore", ".markdownlintignore", ".stylelintignore", ".eslintignore", ".dockerignore"]
GRAPH_FILES = ["GRAPH_REPORT.md", "graph.json"]
INSTRUCTION_FILES = ["CLAUDE.md", ".claude/CLAUDE.md", "AGENTS.md", ".claude/AGENTS.md"]
SKILL_MARKER = Path(".claude") / "skills" / "graphify" / ".graphify_version"
PLACEHOLDER = re.compile(r'^### Community \d+ - "Community \d+"')
USAGE = "usage: graphify_state.py state --root <dir> | append --root <dir> [--create-gitignore]"
ASSET_PATH = Path(__file__).resolve().parent.parent / "assets" / "graphify-rules.md"


def _read(path: str) -> str:
    return Path(path).read_bytes().decode("utf-8")


def _write(path: str, text: str) -> None:
    Path(path).write_bytes(text.encode("utf-8"))


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    exists: Callable[[str], bool] = lambda p: Path(p).exists()
    read: Callable[[str], str] = _read
    write: Callable[[str, str], None] = _write
    listdir: Callable[[str], list[str]] = os.listdir
    home: str = field(default_factory=lambda: str(Path.home()))
    log: Callable[[str], None] = print
    error: Callable[[str], None] = lambda text: print(text, file=sys.stderr)
    asset_path: str = str(ASSET_PATH)


def line_set(text: str) -> list[str]:
    """Split on LF or CRLF and trim every line."""
    return [line.strip() for line in re.split(r"\r?\n", text)]


def missing_lines(text: str, want: Sequence[str]) -> list[str]:
    """Return the lines of `want` the text lacks, in order."""
    have = set(line_set(text))
    return [line for line in want if line not in have]


def gitignore_missing(text: str) -> list[str]:
    """Return the block lines to append: all of them without `graphify-out/*`, else the negations not after it.

    A later `graphify-out/*` re-ignores an earlier negation, so only lines after the last one count.
    """
    lines = line_set(text)
    anchor = GITIGNORE_BLOCK[0]
    if anchor not in lines:
        return list(GITIGNORE_BLOCK)
    after = lines[len(lines) - lines[::-1].index(anchor) :]
    return [line for line in GITIGNORE_BLOCK[1:] if line not in after]


def _valid_root(root: Any) -> bool:
    return isinstance(root, str) and os.path.isabs(root)


def _join(*parts: str) -> str:
    return str(Path(*parts))


def gitignore_state(root: str, d: Deps) -> dict[str, Any]:
    """Report whether `.gitignore` exists, a line that blocks the block, and the block lines it lacks."""
    file = _join(root, ".gitignore")
    if not d.exists(file):
        return {"exists": False, "conflict": None, "missing": list(GITIGNORE_BLOCK)}
    text = d.read(file)
    conflict = next((line for line in line_set(text) if line in CONFLICTS), None)
    return {"exists": True, "conflict": conflict, "missing": gitignore_missing(text)}


def ignore_files_state(root: str, d: Deps) -> list[dict[str, Any]]:
    """List the line-based ignore files present under `root` and whether each lacks `graphify-out/`."""
    flat = any(name.startswith("eslint.config.") for name in d.listdir(root))
    return [
        {"file": f, "missing": len(missing_lines(d.read(_join(root, f)), ["graphify-out/"])) > 0}
        for f in IGNORE_FILES
        if d.exists(_join(root, f)) and not (f == ".eslintignore" and flat)
    ]


def read_state(root: Any, deps: Deps | None = None) -> dict[str, Any]:
    """Report steps 3-9 state under `root`: skill, hooks, graph files, placeholders, ignores, rules, and section.

    `claudeMdSection` is named for CLAUDE.md but is true when any `INSTRUCTION_FILES` entry has `## graphify`.
    """
    d = deps or Deps()
    if not _valid_root(root):
        return {"ok": False, "error": "root must be an absolute path"}

    def at(*p: str) -> str:
        return _join(root, *p)

    out = at("graphify-out")
    settings = at(".claude", "settings.json")
    report = at("graphify-out", "GRAPH_REPORT.md")
    rules = at(".claude", "rules", "graphify.md")
    skill = "none"
    if d.exists(at(str(SKILL_MARKER))):
        skill = "project"
    elif d.exists(_join(d.home, str(SKILL_MARKER))):
        skill = "user"
    missing_graph = [f for f in GRAPH_FILES if not d.exists(_join(out, f))]
    rules_state = "absent"
    if d.exists(rules):
        rules_state = "identical" if d.read(rules) == d.read(d.asset_path) else "differs"
    return {
        "ok": True,
        "skill": skill,
        "claudeHooks": d.exists(settings) and "hook-guard" in d.read(settings),
        "graph": {"present": not missing_graph, "missing": missing_graph},
        "placeholders": (
            len([line for line in line_set(d.read(report)) if PLACEHOLDER.search(line)]) if d.exists(report) else 0
        ),
        "gitignore": gitignore_state(root, d),
        "ignoreFiles": ignore_files_state(root, d),
        "rules": rules_state,
        "claudeMdSection": any(d.exists(at(f)) and "## graphify" in line_set(d.read(at(f))) for f in INSTRUCTION_FILES),
    }


def _appended(text: str, lines: Sequence[str]) -> str:
    head = f"{text}\n" if text and not text.endswith("\n") else text
    return head + "\n".join(lines) + "\n"


def apply_appends(root: Any, create_gitignore: bool = False, deps: Deps | None = None) -> dict[str, Any]:
    """Append the missing `.gitignore` block lines and `graphify-out/` to existing line-based ignore files.

    A conflicting `graphify-out/` line, or a missing `.gitignore` without `create_gitignore`, is skipped.
    """
    d = deps or Deps()
    if not _valid_root(root):
        return {"ok": False, "error": "root must be an absolute path"}
    changes: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    gi = gitignore_state(root, d)
    gi_file = _join(root, ".gitignore")
    if gi["conflict"]:
        skipped.append({"file": ".gitignore", "reason": f"existing line {gi['conflict']}"})
    elif gi["missing"] and not gi["exists"] and not create_gitignore:
        skipped.append({"file": ".gitignore", "reason": "absent"})
    elif gi["missing"]:
        d.write(gi_file, _appended(d.read(gi_file) if gi["exists"] else "", gi["missing"]))
        changes.append({"file": ".gitignore", "added": gi["missing"]})
    for entry_state in ignore_files_state(root, d):
        if not entry_state["missing"]:
            continue
        target = _join(root, entry_state["file"])
        d.write(target, _appended(d.read(target), ["graphify-out/"]))
        changes.append({"file": entry_state["file"], "added": ["graphify-out/"]})
    return {"ok": True, "changes": changes, "skipped": skipped}


class _UsageError(Exception):
    """Raised by the parser for any usage problem; main prints USAGE and exits 2."""


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise _UsageError(message)


def _parse(argv: Sequence[str]) -> argparse.Namespace:
    parser = _Parser(prog=LABEL, allow_abbrev=False, add_help=False)
    sub = parser.add_subparsers(dest="cmd", required=True, parser_class=_Parser)
    state = sub.add_parser("state", allow_abbrev=False, add_help=False)
    state.add_argument("--root", required=True)
    append = sub.add_parser("append", allow_abbrev=False, add_help=False)
    append.add_argument("--root", required=True)
    append.add_argument("--create-gitignore", action="store_true")
    args = parser.parse_args(argv)
    if not args.root:
        raise _UsageError("root")
    return args


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or Deps()
    try:
        args = _parse(argv)
    except _UsageError:
        d.error(USAGE)
        return 2
    result = read_state(args.root, d) if args.cmd == "state" else apply_appends(args.root, args.create_gitignore, d)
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
