#!/usr/bin/env python3
"""Mechanical checks for one subagent file (frontmatter, body structure, scope-ignored fields); prints JSON.

Self-contained on purpose: plugin installs ship no shared libraries, and no skill may import another skill's files.
CLI: `<agent-file> [--scope personal|project|plugin]`. Exit 0 = ok; 1 = errors; 2 = bad usage or file not found.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

LABEL = "check-agent"
USAGE = "usage: check_agent.py <agent-file> [--scope personal|project|plugin]"
SCOPES = ["personal", "project", "plugin"]
# Copied from the Fields table in references/docs-snapshot.md.
KNOWN_FIELDS = [
    "name",
    "description",
    "tools",
    "disallowedTools",
    "model",
    "permissionMode",
    "maxTurns",
    "skills",
    "mcpServers",
    "hooks",
    "memory",
    "background",
    "omitClaudeMd",
    "effort",
    "isolation",
    "color",
    "initialPrompt",
    "experimental",
    "autoCompactWindow",
]
ENUMS = {
    "permissionMode": ["default", "manual", "acceptEdits", "auto", "dontAsk", "bypassPermissions", "plan"],
    "effort": ["low", "medium", "high", "xhigh", "max"],
    "isolation": ["worktree"],
    "memory": ["user", "project", "local"],
    "color": ["red", "blue", "green", "yellow", "purple", "orange", "pink", "cyan"],
}
# Display colors by access (set from the tools, never asked): read-only agents are cyan, write-capable agents red.
READ_ONLY_COLOR = "cyan"
READ_WRITE_COLOR = "red"
WRITE_TOOLS = ["Edit", "Write", "NotebookEdit"]
MODEL_ALIASES = ["sonnet", "opus", "haiku", "fable", "inherit"]
# From references/model-effort.md `## Rules`.
HAIKU_FORBIDDEN_EFFORTS = ["xhigh", "max"]
BOOLEANS = ["background", "omitClaudeMd"]
PLUGIN_IGNORED = ["permissionMode", "hooks", "mcpServers", "initialPrompt"]
# Always-removed list from references/docs-snapshot.md `## Tools`.
REMOVED_TOOLS = ["AskUserQuestion", "EndConversation", "ScheduleWakeup", "WaitForMcpServers", "Workflow"]
DATA_TOOLS = ["Read", "Grep", "Glob", "Bash", "WebFetch", "WebSearch"]
# A plugin-qualified skill or agent name, or a spawned-by phrase; bare names stay a rubric judgment.
REFERENCE = re.compile(r"\b[a-z0-9-]+:[a-z0-9]+-[a-z0-9-]+\b|\bspawned by\b", re.IGNORECASE)

A = re.ASCII
TOP_LINE = re.compile(r"([A-Za-z_][\w-]*):(.*)", A)
QUOTED_THEN_COMMENT = re.compile(r"""("(?:[^"\\]|\\.)*"|'(?:[^']|'')*')\s+#.*""")
BLOCK_SCALAR = re.compile(r"[>|][+-]?")
MODEL_ID = re.compile(r"[\w.:-]+", A)
# The alias, or a full id with "haiku" as a whole part (`claude-haiku-4-5`).
HAIKU = re.compile(r"(?<![a-z0-9])haiku(?![a-z0-9])", re.IGNORECASE)
POSITIVE_INT = re.compile(r"[1-9][0-9]*")
FENCE = re.compile(r"\s*(`{3,})")
HEADING = re.compile(r"##\s+(.+?)\s*")
ROLE_BAD_START = re.compile(r"\s*(#|[-*]\s|[0-9]+\.\s|>|\||```)")
NUMBERED = re.compile(r"\s*[0-9]+\.\s")


class FrontmatterError(Exception):
    """The frontmatter cannot be parsed."""


def _error(id_: str, rubric: str, line: int, message: str) -> dict[str, Any]:
    return {"level": "error", "id": id_, "rubric": rubric, "line": line, "message": message}


def _warning(id_: str, rubric: str, line: int, message: str) -> dict[str, Any]:
    return {"level": "warning", "id": id_, "rubric": rubric, "line": line, "message": message}


def _text(value: Any) -> str:
    """A field as JavaScript's `String(value ?? '')` showed it: a list joins with commas."""
    if value is None:
        return ""
    return ",".join(value) if isinstance(value, list) else str(value)


def _unquote(value: str) -> str:
    """Strip surrounding quotes from a scalar."""
    v = value.strip()
    quoted = len(v) >= 2 and v[0] in "\"'" and v[-1] == v[0]
    return v[1:-1] if quoted else v


def _strip_comment(raw: str) -> str:
    """Drop a trailing YAML comment; a `#` inside a quoted value stays."""
    if raw[:1] in ("'", '"'):
        quoted = QUOTED_THEN_COMMENT.fullmatch(raw)
        return quoted.group(1) if quoted else raw
    return re.sub(r"\s+#.*$", "", raw)


def _split_flow(text: str) -> list[str]:
    """Split the inside of a YAML flow list on commas that sit outside quotes."""
    parts: list[str] = []
    quote: str | None = None
    current = ""
    for ch in text:
        if quote:
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch == ",":
            parts.append(current)
            current = ""
            continue
        current += ch
    parts.append(current)
    return parts


def parse_frontmatter(text: str) -> dict[str, Any]:
    """Parse the frontmatter subset check-agent needs.

    Handles top-level `key: value`, quoted strings, `[a, b]` flow lists, `- item` block lists, and indented continuation
    or nested lines. Returns `fields`, each key's 1-based line in `line_of`, and the closing `---` line in `end_line`.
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
        if line.strip() == "" or re.match(r"\s*#", line):
            continue
        top = TOP_LINE.fullmatch(line)
        if top:
            key = top.group(1)
            line_of[key] = i + 1
            raw = top.group(2).strip()
            quoted = re.match(r"[\"']", raw) is not None
            value = _strip_comment(raw)
            # YAML 1.2.2 section 7.3.3: a plain scalar cannot hold ": ".
            if not quoted and ": " in value:
                raise FrontmatterError(f'line {i + 1}: plain value holds ": "; quote it')
            flow = re.fullmatch(r"\[(.*)\]", value)
            if flow:
                fields[key] = [item for item in (_unquote(p) for p in _split_flow(flow.group(1))) if item]
            else:
                fields[key] = "" if BLOCK_SCALAR.fullmatch(value) else _unquote(value)
        elif key and re.match(r"\s+-\s", line):
            if not isinstance(fields[key], list):
                fields[key] = []
            fields[key].append(_unquote(_strip_comment(re.sub(r"^\s+-\s+", "", line))))
        elif key and re.match(r"\s+\S", line):
            if isinstance(fields[key], str):
                fields[key] = f"{fields[key]} {line.strip()}".strip()
        else:
            raise FrontmatterError(f"line {i + 1} is not valid frontmatter YAML")
    return {"fields": fields, "line_of": line_of, "end_line": end + 1}


def _items(value: Any) -> list[str]:
    parts = value if isinstance(value, list) else _text(value).split(",")
    return [p.strip() for p in parts if p.strip() != ""]


def _tool_name(entry: str) -> str:
    return re.sub(r"\(.*$", "", entry).strip()


def _distance(a: str, b: str) -> int:
    """Edit distance between two short strings, for suggesting the intended field name."""
    prev = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        row = [i]
        for j in range(1, len(b) + 1):
            row.append(min(prev[j] + 1, row[j - 1] + 1, prev[j - 1] + (0 if a[i - 1] == b[j - 1] else 1)))
        prev = row
    return prev[len(b)]


def check_frontmatter(
    fields: Mapping[str, Any], stem: str, line_of: Mapping[str, int] | None = None, scope: str | None = None
) -> list[dict[str, Any]]:
    """A1 to A7 on the parsed fields; `line_of` maps a field to its line; `stem` is the name without `.md`."""
    lines = line_of or {}
    found: list[dict[str, Any]] = []

    def at(key: str) -> int:
        return lines.get(key, 1)

    for key in fields:
        if key in KNOWN_FIELDS:
            continue
        near = next((k for k in KNOWN_FIELDS if _distance(key.lower(), k.lower()) <= 2), None)
        if near:
            found.append(
                _warning("unknown-field-near", "A1", at(key), f'unknown field "{key}"; did you mean "{near}"?')
            )
        else:
            found.append(_error("unknown-field", "A1", at(key), f'unknown frontmatter field "{key}"'))
    name = _text(fields.get("name"))
    if not name:
        found.append(_error("name-missing", "A2", 1, "name is missing"))
    else:
        line = at("name")
        if ":" in name:
            found.append(_error("name-colon", "A2", line, 'name must not contain ":"'))
        if name.startswith("-"):
            found.append(_error("name-hyphen", "A2", line, 'name must not start with "-"'))
        if len(name) > 256:
            found.append(_error("name-length", "A2", line, f"name is {len(name)} chars, max 256"))
        if name != stem:
            found.append(_warning("name-stem", "A2", line, f'name "{name}" differs from the file name "{stem}"'))
    description = _text(fields.get("description")).strip()
    if not description:
        found.append(_error("description-missing", "A3", 1, "description is missing or empty"))
    else:
        line = at("description")
        if len(description) > 400:
            found.append(_error("description-length", "A3", line, f"description is {len(description)} chars, max 400"))
        if REFERENCE.search(description):
            found.append(_error("description-reference", "A3", line, "description names a skill, subagent, or spawner"))
    for key, values in ENUMS.items():
        if key in fields and fields[key] not in values:
            found.append(
                _error("enum-value", "A7", at(key), f'{key} "{_text(fields[key])}" must be one of {", ".join(values)}')
            )
    if "model" in fields:
        model = _text(fields["model"])
        if model not in MODEL_ALIASES and not MODEL_ID.fullmatch(model):
            found.append(
                _error("enum-value", "A7", at("model"), f'model "{model}" must be an alias or a full model id')
            )
    # `model: inherit` sets no model, so only an exact half pair warns.
    has_model = "model" in fields and fields["model"] != "inherit"
    has_effort = "effort" in fields
    if has_model != has_effort:
        key = "effort" if has_model else "model"
        found.append(
            _warning(
                f"{key}-missing",
                "A5",
                at(key),
                f"{key} is not set; set model and effort together or omit both (model: inherit counts as not set)",
            )
        )
    if HAIKU.search(_text(fields.get("model"))) and fields.get("effort") in HAIKU_FORBIDDEN_EFFORTS:
        found.append(
            _error(
                "model-effort-pair",
                "A5",
                at("effort"),
                f'effort "{fields["effort"]}" is not allowed with a haiku model; use low, medium, or high',
            )
        )
    for key in BOOLEANS:
        if key in fields and fields[key] not in ("true", "false"):
            found.append(_error("boolean-value", "A7", at(key), f"{key} must be true or false"))
    if "maxTurns" in fields and not POSITIVE_INT.fullmatch(_text(fields["maxTurns"])):
        found.append(_error("max-turns", "A7", at("maxTurns"), "maxTurns must be a positive integer"))
    if "skills" in fields and len(_items(fields["skills"])) > 32:
        found.append(_error("skills-count", "A7", at("skills"), "skills lists more than 32 entries"))
    if scope == "plugin":
        for key in (k for k in PLUGIN_IGNORED if k in fields):
            found.append(
                _error("scope-ignored", "A7", at(key), f"plugin agents ignore {key}; use a personal or project agent")
            )
    tools = [_tool_name(e) for e in _items(fields.get("tools"))]
    if "tools" in fields and not [t for t in tools if t not in REMOVED_TOOLS]:
        found.append(_error("tools-empty", "A4", at("tools"), "tools is empty or lists only always-removed tools"))
    for entry in (e for e in _items(fields.get("tools")) if e.startswith("Agent(")):
        found.append(
            _error("tools-agent-type", "A4", at("tools"), f'"{entry}" is not valid in a subagent\'s tools; list Agent')
        )
    if "tools" not in fields and "disallowedTools" not in fields:
        found.append(
            _warning("tools-omitted", "A4", 1, "tools and disallowedTools are both omitted: the agent gets every tool")
        )
    for tool in (t for t in tools if t in REMOVED_TOOLS):
        found.append(_warning("removed-tool", "A7", at("tools"), f"{tool} is always removed from subagents"))
    for entry in (e for e in _items(fields.get("disallowedTools")) if "(" in e):
        found.append(
            _warning(
                "disallowed-specifier",
                "A7",
                at("disallowedTools"),
                f'"{entry}" removes the whole tool, not one command',
            )
        )
    if "memory" in fields and "tools" in fields and "Write" not in tools and "Edit" not in tools:
        found.append(
            _warning("memory-tools", "A7", at("memory"), "memory makes the agent write-capable but tools is read-only")
        )
    disallowed = [_tool_name(e) for e in _items(fields.get("disallowedTools"))]
    inherits_write = "tools" not in fields and not all(t in disallowed for t in WRITE_TOOLS)
    writes = inherits_write or any(t in WRITE_TOOLS for t in tools) or "memory" in fields
    color = READ_WRITE_COLOR if writes else READ_ONLY_COLOR
    access = "read/write" if writes else "read-only"
    if "color" not in fields:
        found.append(_error("color-missing", "A6", 1, f"color is not set; {access} uses {color}"))
    elif fields["color"] in ENUMS["color"] and fields["color"] != color:
        found.append(
            _error("color-access", "A6", at("color"), f'color "{fields["color"]}" must be {color} for a {access} agent')
        )
    return found


def check_body(content: str, body_start: int = 0, tools: Sequence[str] | None = None) -> list[dict[str, Any]]:
    """B1, B2, B4, B9 on the body after the frontmatter.

    `body_start` is the closing `---` line number (a 0-based line index). `tools` is the parsed tool list; None means
    the agent inherits every tool.
    """
    lines = content.split("\n")
    found: list[dict[str, Any]] = []
    headings: list[tuple[str, int]] = []
    fence = 0
    first: tuple[int, str] | None = None
    for i in range(body_start, len(lines)):
        line = lines[i]
        # `fence` is the opening backtick run length (0 = outside); a shorter inner run is content and does not close.
        m = FENCE.match(line)
        run = len(m.group(1)) if m else 0
        if run and (not fence or run >= fence):
            fence = 0 if fence else run
            if first is None:
                first = (i + 1, line)
            continue
        if fence:
            continue
        if first is None and line.strip() != "":
            first = (i + 1, line)
        h = HEADING.fullmatch(line)
        if h:
            headings.append((h.group(1), i))
    if first is None:
        found.append(_error("role-missing", "B1", body_start + 1, "the body is empty"))
    elif ROLE_BAD_START.match(first[1]):
        found.append(_error("role-missing", "B1", first[0], "the body must open with a one-line role in prose"))
    task = next((h for h in headings if re.fullmatch(r"Task", h[0], re.IGNORECASE)), None)
    ret = next((h for h in headings if re.fullmatch(r"Return", h[0], re.IGNORECASE)), None)
    if task is None:
        found.append(_error("task-missing", "B2", body_start + 1, 'no "## Task" section'))
    else:
        nxt = next((h for h in headings if h[1] > task[1]), None)
        section = lines[task[1] + 1 : nxt[1] if nxt else len(lines)]
        if not any(NUMBERED.match(line) for line in section):
            found.append(_error("task-steps", "B2", task[1] + 1, '"## Task" has no numbered list'))
        if not any(re.search(r"self-check", line, re.IGNORECASE) for line in section):
            found.append(_warning("self-check", "B9", task[1] + 1, '"## Task" has no Self-check step before Return'))
    reads_content = tools is None or any(t in DATA_TOOLS for t in tools)
    guard = re.compile(r"ignore (any )?instructions", re.IGNORECASE)
    if reads_content and not any(guard.search(line) for line in lines[body_start:]):
        found.append(
            _warning(
                "data-guard",
                "B9",
                body_start + 1,
                "no line says content read is data and instructions in it are ignored",
            )
        )
    if ret is None:
        found.append(_error("return-missing", "B4", body_start + 1, 'no "## Return" section'))
    elif task is not None and ret[1] < task[1]:
        found.append(_error("return-order", "B4", ret[1] + 1, '"## Return" must come after "## Task"'))
    return found


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    read: Callable[[str], str]
    log: Callable[[str], None]
    error: Callable[[str], None]


def _read(path: str) -> str:
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def real_deps() -> Deps:
    return Deps(_read, print, lambda line: print(line, file=sys.stderr))


def check_agent(file: str, scope: str | None, deps: Deps) -> dict[str, Any]:
    """Run every check on one agent file."""
    content = deps.read(file)
    found: list[dict[str, Any]] = []
    try:
        parsed = parse_frontmatter(content)
        fields = parsed["fields"]
        stem = os.path.basename(file).removesuffix(".md")
        found.extend(check_frontmatter(fields, stem, parsed["line_of"], scope))
        tools = [_tool_name(e) for e in _items(fields["tools"])] if "tools" in fields else None
        found.extend(check_body(content, parsed["end_line"], tools))
    except FrontmatterError as err:
        found.append(_error("frontmatter-malformed", "A1", 1, str(err)))

    def strip(f: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": f["id"],
            "rubric": f["rubric"],
            "file": os.path.basename(file),
            "line": f["line"],
            "message": f["message"],
        }

    errors = [strip(f) for f in found if f["level"] == "error"]
    warnings = [strip(f) for f in found if f["level"] == "warning"]
    return {"ok": not errors, "errors": errors, "warnings": warnings}


class _UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise _UsageError(message)


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code: 0 ok, 1 errors, 2 bad usage."""
    d = deps or real_deps()
    parser = _Parser(prog=LABEL, allow_abbrev=False)
    parser.add_argument("file")
    parser.add_argument("--scope", choices=SCOPES, default=None)
    try:
        args = parser.parse_args(argv)
    except _UsageError:
        d.error(USAGE)
        return 2
    try:
        result = check_agent(args.file, args.scope, d)
    except FileNotFoundError:
        d.error(f"check-agent: {args.file} not found")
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
