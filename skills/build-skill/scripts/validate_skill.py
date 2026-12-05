#!/usr/bin/env python3
"""Mechanical checks for one skill directory; prints JSON.

Covers frontmatter, size, layout, links, self-containment, skill references, and Output.
Self-contained on purpose: plugin installs have no extra packages, and no skill may link another skill's files.

CLI: `validate_skill.py <skill-dir> [--kind task|reference|background-only]`.
Exit 0 = no errors, 1 = errors found, 2 = bad arguments or a missing directory.
"""

from __future__ import annotations

import argparse
import json
import os
import posixpath
import re
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, NamedTuple, NoReturn

LABEL = "validate-skill"
USAGE = "usage: validate_skill.py <skill-dir> [--kind task|reference|background-only]"
KINDS = ["task", "reference", "background-only"]
# Copied from the Fields table in references/rules.md.
KNOWN_FIELDS = {
    "name",
    "description",
    "when_to_use",
    "argument-hint",
    "arguments",
    "allowed-tools",
    "disallowed-tools",
    "disable-model-invocation",
    "user-invocable",
    "context",
    "agent",
    "background",
    "model",
    "effort",
    "paths",
    "hooks",
    "shell",
    "license",
    "compatibility",
    "metadata",
}
# Portable fields; any other known field is Claude Code-only.
PORTABLE_FIELDS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
RESERVED_DIRS = {"synced", "anthropic-skills"}
ALLOWED_TOP = {"SKILL.md", "references", "assets", "scripts"}
ACTOR_SUFFIX = re.compile(r"(er|or|ist|ant)\Z")
# Names that say nothing about the job: a whole name or one part of it.
VAGUE_PARTS = {"helper", "helpers", "util", "utils", "misc"}
MAX_LISTING = 400  # house limit for description, and for description + when_to_use
# A verb-first name (`setup-devcontainer`) names an action, so its object may end like an actor.
LEADING_VERB = {
    "add",
    "address",
    "assess",
    "build",
    "bump",
    "check",
    "commit",
    "create",
    "debug",
    "deploy",
    "draft",
    "fix",
    "format",
    "generate",
    "implement",
    "lint",
    "make",
    "prepare",
    "publish",
    "rebase",
    "review",
    "run",
    "scan",
    "set",
    "setup",
    "switch",
    "test",
    "update",
    "upgrade",
    "write",
}
A = re.ASCII
AI = re.ASCII | re.IGNORECASE
FENCE = re.compile(r"^\s*```", A)
FENCE_RUN = re.compile(r"^\s*(`{3,})", A)
TOP_KEY = re.compile(r"([A-Za-z_][\w-]*):([^\r\n]*)\Z", A)
# First or second person in a description ("I help", "you can", "we").
PERSON = re.compile(r"(?:^|[.!?]\s+)I\s|\bI'[a-z]+|\b(?:you|your|yours|we|our|my)\b", AI)
# A plugin-qualified skill or agent name, or a spawned-by phrase; bare names stay a rubric judgment.
REFERENCE = re.compile(r"\b[a-z0-9-]+:[a-z0-9]+-[a-z0-9-]+\b|\bspawned by\b", AI)
SPAWN_BUILTIN = re.compile(
    r"\b(?:[Ss]pawn(?:s|ed|ing)?|[Dd]elegat(?:e|es|ed|ing))\b[^\n]*(\bExplore\b|general-purpose)", A
)
SKILL_DIR_PATH = re.compile(r"\$\{CLAUDE_SKILL_DIR\}/([^\s`)'\"\]]+)", A)
SCRIPT = re.compile(r"\.(mjs|js|cjs)\Z")
IMPORT_PATH = re.compile(r"(?:\bfrom\s*|\bimport\s*\(?\s*|\brequire\s*\(\s*)['\"](\.[^'\"]*)['\"]", A)
MONTH = "(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
TIME_SENSITIVE = re.compile(
    r"\bcurrently\b|\bas of\s+(?:"
    + MONTH
    + r"|\d{4})|\b(?:before|after|until|since)\s+(?:"
    + MONTH
    + r"\s+)?(?:19|20)\d\d\b",
    AI,
)
ISO_DATE = re.compile(r"\b(?:19|20)\d\d-[01]\d-[0-3]\d\b", A)
# A `${CLAUDE_SKILL_DIR}/..` link is reported by check_standalone, so it is removed before the path scan.
SKILL_DIR_LINK = re.compile(r"\$\{CLAUDE_SKILL_DIR\}/\S*", A)
PARENT_PATH = re.compile(r"(?:^|[\s`([=\"'/])\.\./", A)
ABSOLUTE_PATH = re.compile(r"(?:^|[\s`([=\"'])(?:/Users/|/home/|~/(?!\.claude/)|[A-Za-z]:\\)", A)
BACKSLASH_PATH = re.compile(r"\b(?:references|assets|scripts)\\\S", A)
BUNDLED_MD = re.compile(
    r"(?:\]\(\.?/?|\b(?:\$\{CLAUDE_SKILL_DIR\}/)?(?=(?:references|assets)/))((?:references|assets)/[\w.-]+\.md|[\w.-]+\.md)",
    A,
)
PLUGIN_ROOT = re.compile(r"\$\{CLAUDE_PLUGIN_ROOT\}")
QUALIFIED_SLASH = re.compile(r"(?<![\w/:.-])/([a-z0-9-]+):([a-z0-9-]+)\b", A)

Finding = dict[str, Any]


class FrontmatterError(Exception):
    """The frontmatter cannot be parsed."""


class Frontmatter(NamedTuple):
    """Parsed frontmatter: the fields, each key's 1-based line, and the closing `---` line."""

    fields: dict[str, Any]
    line_of: dict[str, int]
    end_line: int


def _list_files(directory: str, prefix: str = "") -> list[str]:
    """Recursive file listing as POSIX paths relative to `directory`."""
    out: list[str] = []
    for entry in sorted(os.scandir(os.path.join(directory, prefix)), key=lambda e: e.name):
        rel = f"{prefix}/{entry.name}" if prefix else entry.name
        if entry.name == ".DS_Store" or entry.name == "__pycache__":
            # macOS metadata and Python bytecode; any other dotfile is listed and flagged by check_layout
            continue
        if entry.is_dir():
            out.extend(_list_files(directory, rel))
        elif entry.is_file():
            out.append(rel)
    return sorted(out)


def _read(path: str) -> str:
    return Path(path).read_bytes().decode("utf-8", errors="replace")


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    list: Callable[[str], list[str]] = _list_files
    read: Callable[[str], str] = _read
    log: Callable[[str], None] = print
    error: Callable[[str], None] = field(default=lambda line: print(line, file=sys.stderr))


def _error(id_: str, rule: str, file: str, line: int, message: str) -> Finding:
    return {"level": "error", "id": id_, "rule": rule, "file": file, "line": line, "message": message}


def _warning(id_: str, rule: str, file: str, line: int, message: str) -> Finding:
    return {"level": "warning", "id": id_, "rule": rule, "file": file, "line": line, "message": message}


def _js_len(value: str) -> int:
    """Length in UTF-16 code units, as the former script counted."""
    return len(value.encode("utf-16-le")) // 2


def _text(value: Any) -> str:
    if isinstance(value, list):
        return " ".join(value)
    return "" if value is None else str(value)


def _unquote(value: str) -> str:
    """Strip surrounding quotes from a scalar."""
    v = value.strip()
    quoted = len(v) >= 2 and v[0] in "\"'" and v[-1] == v[0]
    return v[1:-1] if quoted else v


def _next_fence(open_run: int, line: str) -> int:
    """Fence state after `line`: the opening run length (0 = outside a fence); a shorter inner run is content."""
    match = FENCE_RUN.match(line)
    if not match:
        return open_run
    run = len(match.group(1))
    if not open_run:
        return run
    return 0 if run >= open_run else open_run


def parse_frontmatter(text: str) -> Frontmatter:
    """Parse the frontmatter subset this script needs.

    Top-level `key: value`, quoted strings, `- item` block lists, and indented continuation lines.
    """
    lines = text.split("\n")
    if lines[0].rstrip() != "---":
        raise FrontmatterError("missing opening --- on line 1")
    end = next((i for i, line in enumerate(lines) if i > 0 and line.rstrip() == "---"), -1)
    if end == -1:
        raise FrontmatterError("missing closing ---")
    fields: dict[str, Any] = {}
    line_of: dict[str, int] = {}
    key: str | None = None
    for i in range(1, end):
        line = lines[i]
        top = TOP_KEY.match(line)
        if top:
            key = top.group(1)
            line_of[key] = i + 1
            raw = top.group(2).strip()
            quoted = raw[:1] in ('"', "'")
            value = raw if quoted else re.sub(r"\s+#.*\Z", "", raw)
            # YAML 1.2.2 section 7.3.3: a plain scalar cannot hold ": ".
            if not quoted and ": " in value:
                raise FrontmatterError(f'line {i + 1}: plain value holds ": "; quote it')
            fields[key] = "" if re.fullmatch(r"[>|][+-]?", value) else _unquote(value)
        elif key and re.match(r"\s+-\s", line):
            if not isinstance(fields[key], list):
                fields[key] = []
            fields[key].append(_unquote(re.sub(r"^\s+-\s+", "", line)))
        elif key and re.match(r"\s+\S", line) and isinstance(fields[key], str):
            fields[key] = f"{fields[key]} {line.strip()}".strip()
    return Frontmatter(fields, line_of, end + 1)


def check_frontmatter(fields: dict[str, Any], dir_name: str, line_of: dict[str, int] | None = None) -> list[Finding]:
    """F1, F3, F6, F8 to F12 on the parsed fields; `line_of` maps a field to its line."""
    found: list[Finding] = []
    lines = line_of or {}

    def at(key: str) -> int:
        return lines.get(key, 1)

    for key in fields:
        if key not in KNOWN_FIELDS:
            found.append(_error("unknown-field", "F6", "SKILL.md", at(key), f'unknown frontmatter field "{key}"'))
    name = _text(fields.get("name"))
    if not name:
        found.append(_error("name-missing", "F1", "SKILL.md", 1, "name is missing"))
    else:
        line = at("name")
        if not all(re.fullmatch(r"[a-z0-9]+", part) for part in name.split("-")):
            message = f'name "{name}" must be kebab-case a-z0-9 with no edge or double hyphens'
            found.append(_error("name-format", "F1", "SKILL.md", line, message))
        if _js_len(name) > 64:
            found.append(_error("name-length", "F1", "SKILL.md", line, f"name is {_js_len(name)} chars, max 64"))
        if name != dir_name:
            found.append(_error("name-dir", "F1", "SKILL.md", line, f'name "{name}" must equal directory "{dir_name}"'))
        if re.search(r"anthropic|claude", name):
            found.append(_error("name-reserved", "F1", "SKILL.md", line, "name contains a reserved word"))
        parts = name.split("-")
        last = parts[-1]
        vague = next((part for part in parts if part in VAGUE_PARTS), None)
        if vague:
            found.append(_warning("name-vague", "F1", "SKILL.md", line, f'name part "{vague}" is vague: name the job'))
        # A gerund first part (-ing) is a leading verb: `processing-pdfs` names the action.
        leading_verb = parts[0] in LEADING_VERB or re.fullmatch(r"[a-z0-9]{2,}ing", parts[0]) is not None
        if not leading_verb and ACTOR_SUFFIX.search(last):
            message = f'name ends in "{last}": name the action (verb-first), not the actor'
            found.append(_warning("name-actor", "F8", "SKILL.md", line, message))
    description = _text(fields.get("description"))
    line = at("description")
    if not description:
        found.append(_error("description-missing", "F3", "SKILL.md", 1, "description is missing"))
    else:
        if _js_len(description) > MAX_LISTING:
            message = f"description is {_js_len(description)} chars, max {MAX_LISTING}"
            found.append(_error("description-length", "F3", "SKILL.md", line, message))
        if REFERENCE.search(description):
            message = "description names a skill, subagent, or spawner"
            found.append(_error("description-reference", "F3", "SKILL.md", line, message))
        if re.search(r"<[a-zA-Z/][^>]*>", description):
            found.append(_error("description-xml", "F3", "SKILL.md", line, "description contains an XML tag"))
    if description and PERSON.search(description):
        message = "description uses first or second person: write third person"
        found.append(_error("description-person", "F9", "SKILL.md", line, message))
    combined = _js_len(description) + _js_len(_text(fields.get("when_to_use")))
    if combined > MAX_LISTING:
        message = f"description + when_to_use is {combined} chars, max {MAX_LISTING}"
        found.append(_error("listing-length", "F3", "SKILL.md", line, message))
    cc_keys = [k for k in fields if k in KNOWN_FIELDS and k not in PORTABLE_FIELDS]
    if cc_keys and not re.search(r"claude code", _text(fields.get("compatibility")), re.IGNORECASE):
        message = (
            f'Claude Code-only key "{cc_keys[0]}" needs a compatibility field that says "Claude Code only" '
            "and warns that claude.ai and API uploads reject unknown keys"
        )
        found.append(_error("compat-missing", "F10", "SKILL.md", at(cc_keys[0]), message))
    if fields.get("context") == "fork" and "background" not in fields:
        message = "context: fork without background; set background: false when the result is needed this turn"
        found.append(_warning("fork-background", "F11", "SKILL.md", at("context"), message))
    if "agent" in fields and fields.get("context") != "fork":
        found.append(
            _error("agent-without-fork", "F12", "SKILL.md", at("agent"), "agent only applies with context: fork")
        )
    return found


def _strip_spans(line: str) -> str:
    """Remove double-backtick code spans, where a skill may quote the injection syntax in prose."""
    return re.sub(r"``.+?``", "", line)


def _bare_injections(lines: Sequence[str], start: int, any_injection: bool = False) -> list[dict[str, Any]]:
    """Find `!` injections from line index `start`; only those without an `||` fallback unless `any_injection`."""
    found: list[dict[str, Any]] = []
    fence: dict[str, Any] | None = None
    open_run = 0
    for i in range(start, len(lines)):
        line = lines[i]
        was = open_run
        open_run = _next_fence(open_run, line)
        if was != open_run:
            if fence and fence["injection"] and (any_injection or "||" not in fence["body"]):
                found.append({"line": fence["start"], "what": "a ```! block"})
            fence = {"start": i + 1, "injection": bool(re.match(r"^\s*`{3,}!", line)), "body": ""} if open_run else None
        elif fence:
            fence["body"] += f"{line}\n"
        else:
            m = re.search(r"(?:^|\s)!`([^`]+)`", _strip_spans(line))
            if m and (any_injection or "||" not in m.group(1)):
                found.append({"line": i + 1, "what": f'injection "{m.group(1)[:40]}"'})
    return found


def check_body(content: str, kind: str | None = None, has_bundled: bool = False, body_start: int = 0) -> list[Finding]:
    """B1, B6, B8, B9, Q1, Q4 on SKILL.md; `body_start` is the number of frontmatter lines to skip."""
    lines = content.split("\n")
    found: list[Finding] = []
    total = len(lines) - 1 if content.endswith("\n") else len(lines)
    if total >= 500:
        message = f"SKILL.md has {total} lines, limit is under 500"
        found.append(_error("skill-too-long", "B1", "SKILL.md", total, message))

    for item in _bare_injections(lines, body_start):
        found.append(_error("injection-fallback", "B6", "SKILL.md", item["line"], f"{item['what']} has no || fallback"))

    for i, line in enumerate(lines):
        if i >= body_start and not re.search(r"\bnever\b", line, AI) and SPAWN_BUILTIN.search(line):
            message = "spawns Explore or general-purpose: name a plugin agent first with a plain-words fallback"
            found.append(_warning("spawn-builtin", "B8", "SKILL.md", i + 1, message))

    if has_bundled and not any(re.match(r"^##\s+(Files|Navigation)\b", line, AI) for line in lines[body_start:]):
        message = 'bundled files exist but SKILL.md has no "## Files" navigation section'
        found.append(_error("navigation-missing", "B9", "SKILL.md", 1, message))
    if kind == "task":
        start = next(
            (i for i, line in enumerate(lines) if i >= body_start and re.match(r"^##\s+Output\b", line, AI)), -1
        )
        if start == -1:
            found.append(_error("output-missing", "Q1", "SKILL.md", 1, 'Task skill has no "## Output" section'))
        else:
            end = next((i for i, line in enumerate(lines) if i > start and re.match(r"^##\s", line, A)), len(lines))
            output = lines[start:end]
            if not any(line.startswith("Result:") for line in output):
                found.append(_error("output-result", "Q1", "SKILL.md", start + 1, 'Output has no "Result:" line'))
            if not any(line.startswith("Next:") for line in output):
                found.append(
                    _warning("output-next", "Q4", "SKILL.md", start + 1, 'Output has no "Next:" follow-up line')
                )
            # Open: comes before Next: (the template order); Next: then Open: before the next Result: is out of order.
            next_seen = False
            misordered = False
            for line in output:
                if line.startswith("Result:"):
                    next_seen = False
                elif line.startswith("Next:"):
                    next_seen = True
                elif line.startswith("Open:") and next_seen:
                    misordered = True
                    break
            if misordered:
                message = 'Output lists "Next:" before "Open:"; put "Open:" first'
                found.append(_warning("output-order", "Q4", "SKILL.md", start + 1, message))
            # An `Example:` line must be followed, past blank lines, by the opening fence of a filled example.
            labelled = False
            for i, line in enumerate(output):
                if re.match(r"^Example\b[^:\n]*:", line, A):
                    following = next((n for n in output[i + 1 :] if n.strip() != ""), None)
                    if following is not None and FENCE.match(following):
                        labelled = True
                        break
            if not labelled:
                message = 'Output has no fenced block labelled "Example:"'
                found.append(_warning("output-example", "Q1", "SKILL.md", start + 1, message))
    return found


def check_layout(files: Sequence[str]) -> list[Finding]:
    """L2: only SKILL.md, references/, assets/, scripts/ beside the skill, and no dotfile or dot-directory."""
    found: list[Finding] = []
    if "SKILL.md" not in files:
        found.append(_error("skill-missing", "L2", "SKILL.md", 1, "SKILL.md not found"))
    for file in files:
        if any(part.startswith(".") for part in file.split("/")):
            message = f'"{file}" is a dotfile; a skill ships none (only .DS_Store is ignored)'
            found.append(_error("dotfile", "L2", file, 1, message))
            continue
        top = file.split("/")[0]
        nested = "/" in file
        if top not in ALLOWED_TOP or (not nested and top != "SKILL.md"):
            found.append(
                _error("layout", "L2", file, 1, f'"{file}" is outside SKILL.md, references/, assets/, scripts/')
            )
    return found


def check_links(skill_md: str, files: Sequence[str]) -> list[Finding]:
    """L3 and L2: each ${CLAUDE_SKILL_DIR}/ path must exist, and each bundled file must be linked from SKILL.md."""
    found: list[Finding] = []
    linked: set[str] = set()
    for i, line in enumerate(skill_md.split("\n")):
        for m in SKILL_DIR_PATH.finditer(line):
            target = re.sub(r"[.,;:*]+\Z", "", m.group(1))
            clean = posixpath.normpath(target)
            if clean.startswith(".."):
                continue  # reported by check_standalone
            directory = clean if clean.endswith("/") else f"{clean}/"
            hits = [f for f in files if f == clean or f.startswith(directory)]
            if not hits:
                found.append(_error("link-broken", "L3", "SKILL.md", i + 1, f'link "{target}" does not exist'))
            linked.update(hits)
    for file in files:
        if file != "SKILL.md" and file not in linked:
            found.append(_error("orphan", "L2", file, 1, f'"{file}" is never linked from SKILL.md'))
    return found


def _leaves(file: str, target: str) -> bool:
    return posixpath.normpath(posixpath.join(posixpath.dirname(file), target)).startswith("..")


def check_standalone(files: Sequence[str], directory: str, deps: Deps | None = None) -> list[Finding]:
    """L3: nothing in the skill may reference a path outside its own directory (another skill, plugin root, ../..)."""
    d = deps or Deps()
    found: list[Finding] = []

    def outside(file: str, line: int, what: str) -> None:
        found.append(_error("link-outside", "L3", file, line, f"{what} leaves the skill directory"))

    for file in files:
        is_md = file.endswith(".md")
        is_script = file.startswith("scripts/") and SCRIPT.search(file) is not None
        if not is_md and not is_script:
            continue
        nested = file.startswith(("references/", "assets/"))
        for i, line in enumerate(d.read(os.path.join(directory, file)).split("\n")):
            at = i + 1
            if is_script:
                for m in IMPORT_PATH.finditer(line):
                    if _leaves(file, m.group(1)):
                        outside(file, at, f'import "{m.group(1)}"')
                continue
            for m in SKILL_DIR_PATH.finditer(line):
                if _leaves("SKILL.md", m.group(1)):
                    outside(file, at, f'link "{m.group(1)}"')
            if re.search(r"\$\{CLAUDE_PLUGIN_ROOT\}/skills/", line):
                outside(file, at, "a ${CLAUDE_PLUGIN_ROOT}/skills/ path")
            if not nested:
                continue
            targets = [m.group(1) for m in re.finditer(r"\]\(([^)\s#]+)", line, A)]
            targets = [t for t in targets if not re.match(r"([a-z]+:|/)", t, AI)]
            targets.extend(m.group(1) for m in re.finditer(r"`(\.\./[^`\s]*)`", line))
            for t in targets:
                if _leaves(file, t):
                    outside(file, at, f'link "{t}"')
    return found


def check_references(files: Sequence[str], directory: str, deps: Deps | None = None) -> list[Finding]:
    """B4 and B6 on references/: a long file opens with a contents list, and none carries a `!` injection."""
    d = deps or Deps()
    found: list[Finding] = []
    for file in (f for f in files if f.startswith("references/") and f.endswith(".md")):
        lines = d.read(os.path.join(directory, file)).split("\n")
        total = len(lines) - 1 if lines[-1] == "" else len(lines)
        if total > 100 and not any(re.match(r"^##\s+Contents\b", line, AI) for line in lines[:20]):
            found.append(
                _error("contents-missing", "B4", file, 1, f'{total} lines but no "## Contents" list near the top')
            )
        for item in _bare_injections(lines, 0, True):
            message = "! injection inside references/ is not applied"
            found.append(_error("injection-in-reference", "B6", file, item["line"], message))
    return found


def check_self_contained(files: Sequence[str], directory: str, deps: Deps | None = None) -> list[Finding]:
    """L4, L5, B10, B11 across the skill's Markdown files: reserved folders, paths, nested references, stale text."""
    d = deps or Deps()
    found: list[Finding] = []
    for file in files:
        if any(part.lower() in RESERVED_DIRS for part in file.split("/")):
            message = f'"{file}" sits in a reserved folder name (synced, anthropic-skills)'
            found.append(_error("reserved-folder", "L4", file, 1, message))
    for file in (f for f in files if f.endswith(".md")):
        is_ref = file.startswith("references/")
        open_run = 0
        for i, raw in enumerate(d.read(os.path.join(directory, file)).split("\n")):
            at = i + 1
            open_run = _next_fence(open_run, raw)
            line = SKILL_DIR_LINK.sub("", raw)
            if PARENT_PATH.search(line):
                message = "parent-directory path: keep every path inside the skill folder"
                found.append(_error("path-parent", "L5", file, at, message))
            if ABSOLUTE_PATH.search(line):
                message = "absolute or home path: use a path relative to the skill, or CLAUDE_SKILL_DIR"
                found.append(_error("path-absolute", "L5", file, at, message))
            if BACKSLASH_PATH.search(line):
                found.append(_error("path-backslash", "L5", file, at, "backslash path: use forward slashes"))
            if TIME_SENSITIVE.search(line) or (
                ISO_DATE.search(line) and not open_run and not line.startswith("Fetched:")
            ):
                message = 'time-sensitive text (dated or "currently"): it will go stale'
                found.append(_warning("time-sensitive", "B11", file, at, message))
            if is_ref:
                for m in BUNDLED_MD.finditer(raw):
                    target = m.group(1) if "/" in m.group(1) else posixpath.join("references", m.group(1))
                    if target != file and target in files:
                        message = f'links to "{target}": a reference must not link another bundled file'
                        found.append(_error("nested-reference", "B10", file, at, message))
    return found


def check_skill_references(files: Sequence[str], directory: str, name: str, deps: Deps | None = None) -> list[Finding]:
    """S1: SKILL.md and references/*.md never use `${CLAUDE_PLUGIN_ROOT}` outside code fences.

    A `Next:` line, inside a fence or not, never holds another skill's qualified command.
    A line with "never" is exempt.
    """
    d = deps or Deps()
    found: list[Finding] = []
    targets = [f for f in files if f == "SKILL.md" or (f.startswith("references/") and f.endswith(".md"))]
    for file in targets:
        open_run = 0
        for i, line in enumerate(d.read(os.path.join(directory, file)).split("\n")):
            was = open_run
            open_run = _next_fence(open_run, line)
            if was != open_run or re.search(r"\bnever\b", line, AI):
                continue
            hits: list[str] = []
            if re.match(r"^\s*Next:", line, A):
                hits.extend(f"/{m.group(1)}:{m.group(2)}" for m in QUALIFIED_SLASH.finditer(line) if m.group(2) != name)
            if not open_run and PLUGIN_ROOT.search(line):
                hits.append("${CLAUDE_PLUGIN_ROOT}")
            for what in hits:
                message = f"{what} reaches another skill by path or on a Next: line"
                found.append(_error("skill-reference", "S1", file, i + 1, message))
    return found


def check_skill(directory: str, kind: str | None = None, deps: Deps | None = None) -> dict[str, Any]:
    """Run every check on one skill directory."""
    d = deps or Deps()
    files = d.list(directory)
    name = os.path.basename(os.path.abspath(directory))
    found = list(check_layout(files))
    if "SKILL.md" in files:
        content = d.read(os.path.join(directory, "SKILL.md"))
        try:
            fm = parse_frontmatter(content)
            found.extend(check_frontmatter(fm.fields, name, fm.line_of))
            found.extend(check_body(content, kind, len(files) > 1, fm.end_line))
        except FrontmatterError as err:
            found.append(_error("frontmatter-malformed", "F6", "SKILL.md", 1, str(err)))
        found.extend(check_links(content, files))
        found.extend(check_references(files, directory, d))
    found.extend(check_self_contained(files, directory, d))
    found.extend(check_standalone(files, directory, d))
    found.extend(check_skill_references(files, directory, name, d))

    def strip(f: Finding) -> Finding:
        return {k: f[k] for k in ("id", "rule", "file", "line", "message")}

    errors = [strip(f) for f in found if f["level"] == "error"]
    warnings = [strip(f) for f in found if f["level"] == "warning"]
    return {"ok": not errors, "errors": errors, "warnings": warnings}


class UsageError(Exception):
    """Raised by the parser instead of exiting, so `main` owns the output and exit code."""


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise UsageError(message)


def parse_args(argv: Sequence[str]) -> argparse.Namespace | None:
    """Parse argv into a namespace with `dir` and `kind`; None on bad input."""
    parser = _Parser(prog=LABEL, allow_abbrev=False, add_help=False)
    parser.add_argument("--kind", choices=KINDS, default=None)
    parser.add_argument("dir")
    try:
        return parser.parse_args(argv)
    except UsageError:
        return None


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code: 0 ok, 1 errors, 2 bad usage."""
    d = deps or Deps()
    args = parse_args(argv)
    if args is None:
        d.error(USAGE)
        return 2
    try:
        result = check_skill(args.dir, args.kind, d)
    except FileNotFoundError:
        d.error(f"{LABEL}: {args.dir} not found")
        return 2
    d.log(json.dumps(result, indent=2, ensure_ascii=False))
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
