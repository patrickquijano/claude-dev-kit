#!/usr/bin/env python3
"""Plan printer for the format and lint setup skills.

Checks the planned installs, files, and tool configurations, then prints them as one text block. Writes no file and
runs no command.

CLI: `plan.py`, reads `{install, create, tools, off?}` JSON on stdin; text on stdout.
Exit 0 = printed; 2 = bad input or arguments, one stderr line per input problem and nothing on stdout.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

LABEL = "plan"
CONFIG_STATES = ("new", "changed", "kept", "none")
# Unicode categories that can break or reorder a line, or cannot be printed.
UNSAFE_CATEGORIES = ("Cc", "Cf", "Cs", "Zl", "Zp")
URL = re.compile(r"https?://[^\s/]\S*", re.IGNORECASE)

# Field kinds: text, texts (list of text), texts+ (non-empty list of text), text? (text or null), url? (URL or null),
# bool, state.
INSTALL_FIELDS = {"tool": "text", "version": "text", "command": "text"}
TOOL_FIELDS = {
    "tool": "text",
    "types": "texts+",
    "keys": "texts",
    "ignores": "texts",
    "aligned": "text?",
    "config": "state",
    "source": "url?",
    "read": "bool",
}
OFF_FIELDS = {"rule": "text", "reason": "text"}
TOP_KEYS = ("install", "create", "tools", "off")


def clean(value: str) -> str:
    """The value on one line: each line break or other control character becomes a space, the ends are trimmed."""
    return "".join(" " if unicodedata.category(char) in UNSAFE_CATEGORIES else char for char in value).strip()


def _text_problems(value: Any, where: str) -> list[str]:
    if not isinstance(value, str):
        return [f"{where}: must be a string"]
    return [] if clean(value) else [f"{where}: must not be empty"]


def _texts_problems(value: Any, where: str) -> list[str]:
    if not isinstance(value, list):
        return [f"{where}: must be a list of strings"]
    return [problem for i, item in enumerate(value) for problem in _text_problems(item, f"{where}[{i}]")]


def _field_problems(value: Any, kind: str, where: str) -> list[str]:
    if kind == "text":
        return _text_problems(value, where)
    if kind == "texts+" and value == []:
        return [f"{where}: must not be empty"]
    if kind in ("texts", "texts+"):
        return _texts_problems(value, where)
    if kind == "bool":
        return [] if isinstance(value, bool) else [f"{where}: must be true or false"]
    if kind == "state":
        return [] if value in CONFIG_STATES else [f"{where}: must be one of {', '.join(CONFIG_STATES)}"]
    if value is None:
        return []
    if kind == "url?":
        valid = isinstance(value, str) and URL.fullmatch(clean(value))
        return [] if valid else [f"{where}: must be an http(s) URL or null"]
    return _text_problems(value, where)


def _record_problems(value: Any, fields: dict[str, str], where: str) -> list[str]:
    """Problems of one object: unknown keys, missing keys, then the value of each field."""
    if not isinstance(value, dict):
        return [f"{where}: must be an object"]
    problems = [f"{where}: unknown key {clean(key)!r}" for key in value if key not in fields]
    for name, kind in fields.items():
        if name in value:
            problems += _field_problems(value[name], kind, f"{where}.{name}")
        else:
            problems.append(f"{where}.{name}: missing")
    return problems


def _records_problems(value: Any, fields: dict[str, str], where: str) -> list[str]:
    if not isinstance(value, list):
        return [f"{where}: must be a list of objects"]
    return [problem for i, item in enumerate(value) for problem in _record_problems(item, fields, f"{where}[{i}]")]


def _tools_problems(tools: Any) -> list[str]:
    """Problems across the fields of a tool and across the tools."""
    if not isinstance(tools, list):
        return []
    if not tools:
        return ["tools: must not be empty"]
    problems: list[str] = []
    seen: set[str] = set()
    for i, tool in enumerate(tools):
        if not isinstance(tool, dict):
            continue
        if tool.get("config") == "new" and "source" in tool and tool["source"] is None:
            problems.append(f'tools[{i}].source: config "new" needs an http(s) URL')
        name = clean(tool["tool"]) if isinstance(tool.get("tool"), str) else ""
        if name and name in seen:
            problems.append(f"tools[{i}].tool: duplicate tool {name!r}")
        seen.add(name)
    return problems


def find_problems(data: Any) -> list[str]:
    """Every problem of the input, one line each; empty when the plan can be printed."""
    if not isinstance(data, dict):
        return ["input: must be a JSON object"]
    problems = [f"input: unknown key {clean(key)!r}" for key in data if key not in TOP_KEYS]
    problems += [f"{key}: missing" for key in TOP_KEYS if key != "off" and key not in data]
    if "install" in data:
        problems += _records_problems(data["install"], INSTALL_FIELDS, "install")
    if "create" in data:
        problems += _texts_problems(data["create"], "create")
    if "tools" in data:
        problems += _records_problems(data["tools"], TOOL_FIELDS, "tools") + _tools_problems(data["tools"])
    if "off" in data:
        problems += _records_problems(data["off"], OFF_FIELDS, "off")
    return problems


def _join(values: Sequence[str], empty: str, separator: str = ", ") -> str:
    return separator.join(clean(value) for value in values) or empty


def _source(tool: dict[str, Any]) -> str:
    if tool["source"] is None:
        return "none"
    return f"{clean(tool['source'])} ({'read' if tool['read'] else 'catalog'})"


def _install_line(install: list[dict[str, str]]) -> str:
    if not install:
        return "- Install: none"
    packages = _join([f"{item['tool']} {item['version']}" for item in install], "none")
    commands = _join(list(dict.fromkeys(item["command"] for item in install)), "none", "; ")
    return f"- Install: {packages}; {commands}"


def _tool_line(tool: dict[str, Any]) -> str:
    parts = [
        f"- {clean(tool['tool'])} ({_join(tool['types'], 'none')}): {_join(tool['keys'], 'tool defaults')}",
        f"ignore paths: {_join(tool['ignores'], 'none needed')}",
        f"aligned with: {_join([tool['aligned']] if tool['aligned'] else [], 'none')}",
        f"source: {_source(tool)}",
    ]
    return " | ".join(parts)


def render_plan(data: dict[str, Any]) -> str:
    """The plan text of an input with no problems; the last line is the `Config sources:` line of the report."""
    lines = ["Plan:", _install_line(data["install"]), f"- Create: {_join(data['create'], 'none')}"]
    lines += [_tool_line(tool) for tool in data["tools"]]
    if "off" in data:
        turned_off = [f"{item['rule']}, {item['reason']}" for item in data["off"]]
        lines.append(f"- Turned off: {_join(turned_off, 'none', '; ')}")
    sources = [f"{tool['tool']}: {_source(tool)}" for tool in data["tools"] if tool["config"] == "new"]
    lines.append(f"Config sources: {_join(sources, 'none')}")
    return "\n".join(lines)


def _read_stdin() -> str:
    return sys.stdin.buffer.read().decode("utf-8")


def _error(text: str) -> None:
    print(text, file=sys.stderr)


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    read_stdin: Callable[[], str] = _read_stdin
    log: Callable[[str], None] = print
    error: Callable[[str], None] = _error


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or Deps()
    parser = argparse.ArgumentParser(prog=LABEL, description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.parse_args(argv)
    try:
        data = json.loads(d.read_stdin())
    except (json.JSONDecodeError, UnicodeDecodeError) as err:
        d.error(f"{LABEL}: input: not valid JSON: {err}")
        return 2
    problems = find_problems(data)
    for problem in problems:
        d.error(f"{LABEL}: {problem}")
    if problems:
        return 2
    d.log(render_plan(data))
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
