#!/usr/bin/env python3
"""List a plugin's components in full (no cap) as `name — path — description` lines.

CLI: `components.py <absolute root>` prints `Skills (n):`, `Agents (n):`, `Hooks (n):` sections,
or `Components: none (not a plugin)`. Exit 0 = ok, 1 = read failed, 2 = bad arguments.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

LABEL = "components"
CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f-\x9f]")
FRONTMATTER = re.compile(r"^---\r?\n(.*?)\r?\n---[ \t]*(\r?\n|\Z)", re.DOTALL)
HOOK_SCRIPT = re.compile(r"([A-Za-z0-9._-]+\.(?:mjs|py))")
BLOCK_LINE = re.compile(r"^([ \t]|\s*$)")
# `/dir`, or a Windows drive root with forward slashes only, so a backslash cannot hide a `..` segment.
ABSOLUTE = re.compile(r"/|[A-Za-z]:/[^\\]*\Z")


def is_safe_path(path: str) -> bool:
    """True for a `/dir` or `C:/dir` path without control characters and with no `..` segment."""
    return bool(ABSOLUTE.match(path)) and not CONTROL_CHARS.search(path) and ".." not in path.split("/")


def frontmatter_field(text: str | None, key: str) -> str:
    """Read one frontmatter field; a `>` or `|` block scalar joins its indented lines; absent gives ''."""
    match = FRONTMATTER.match(text or "")
    if not match:
        return ""
    rows = re.split(r"\r?\n", match.group(1))
    at = next((i for i, row in enumerate(rows) if row.startswith(f"{key}:")), -1)
    if at < 0:
        return ""
    value = rows[at][len(key) + 1 :].strip()
    if value[:1] in (">", "|"):
        block = []
        for row in rows[at + 1 :]:
            if not BLOCK_LINE.match(row):
                break
            block.append(row.strip())
        return " ".join(line for line in block if line)
    quoted = re.fullmatch(r"([\"'])(.*)\1", value)
    return quoted.group(2) if quoted else value


def hook_lines(text: str) -> list[str]:
    """One `name — path — description` line per hook event; each entry names its matcher and script."""
    parsed = json.loads(text)
    hooks = parsed.get("hooks") if isinstance(parsed, dict) else None
    if not isinstance(hooks, dict):
        raise ValueError("hooks.json has no hooks object")
    lines = []
    for event, entries in hooks.items():
        scripts = []
        for entry in entries if isinstance(entries, list) else []:
            entry_hooks = entry.get("hooks") if isinstance(entry, dict) else None
            for hook in entry_hooks if isinstance(entry_hooks, list) else []:
                hook = hook if isinstance(hook, dict) else {}
                args = hook.get("args")
                parts = [hook.get("command"), *(args if isinstance(args, list) else [])]
                cmd = " ".join("" if part is None else str(part) for part in parts)
                found = HOOK_SCRIPT.search(cmd)
                script = found.group(1) if found else cmd.strip()
                matcher = entry.get("matcher")
                scripts.append(f"{script} (matcher {matcher})" if matcher else script)
        lines.append(f"{event} — hooks/hooks.json — runs {', '.join(scripts) or 'no command'}")
    return lines


def _read_file(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


def _list_dir(path: str) -> list[tuple[str, bool]]:
    """Return `(name, is_dir)` pairs; a missing directory is empty."""
    try:
        return [(entry.name, entry.is_dir()) for entry in Path(path).iterdir()]
    except FileNotFoundError:
        return []


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    read_file: Callable[[str], str]
    list_dir: Callable[[str], list[tuple[str, bool]]]
    exists: Callable[[str], bool]
    log: Callable[[str], None]
    error: Callable[[str], None]


def real_deps() -> Deps:
    return Deps(
        _read_file,
        _list_dir,
        lambda path: Path(path).exists(),
        print,
        lambda text: print(text, file=sys.stderr),
    )


def _describe(d: Deps, root: str, rel: str, name: str) -> str:
    text = d.read_file(f"{root}/{rel}")
    description = frontmatter_field(text, "description")
    return f"{frontmatter_field(text, 'name') or name} — {rel} — {description or 'no description'}"


def collect(root: str, d: Deps) -> str | None:
    """Return the report text for a plugin root, or None when the root is not a plugin."""
    if not d.exists(f"{root}/.claude-plugin/plugin.json"):
        return None
    skills = sorted(
        _describe(d, root, f"skills/{name}/SKILL.md", name)
        for name, is_dir in d.list_dir(f"{root}/skills")
        if is_dir and d.exists(f"{root}/skills/{name}/SKILL.md")
    )
    agents = sorted(
        _describe(d, root, f"agents/{name}", name.removesuffix(".md"))
        for name, is_dir in d.list_dir(f"{root}/agents")
        if not is_dir and name.endswith(".md")
    )
    hooks = hook_lines(d.read_file(f"{root}/hooks/hooks.json")) if d.exists(f"{root}/hooks/hooks.json") else []

    def section(title: str, lines: list[str]) -> str:
        return f"{title} ({len(lines)}):\n" + "\n".join(lines)

    return "\n".join([section("Skills", skills), section("Agents", agents), section("Hooks", hooks)])


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or real_deps()
    parser = argparse.ArgumentParser(prog=LABEL, description="List a plugin's skills, agents, and hooks.")
    parser.add_argument("root", nargs="*")
    args = parser.parse_args(argv)
    if len(args.root) != 1 or not is_safe_path(args.root[0]):
        d.error("usage: components.py <absolute root: /dir or C:/dir, no control characters or .. segment>")
        return 2
    root = args.root[0].removesuffix("/")
    d.log(collect(root, d) or "Components: none (not a plugin)")
    return 0


def entry() -> int:
    """Error boundary: an unexpected error prints one stderr line and exits 1."""
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    try:
        return main(sys.argv[1:])
    except Exception as err:
        print(f"{LABEL}: {str(err).splitlines()[0][:300] if str(err) else type(err).__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(entry())
