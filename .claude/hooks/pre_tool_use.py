#!/usr/bin/env python3
"""PreToolUse hook: block a Bash git command before git runs when it breaks `.claude/rules/git.md`.

Reads the hook event JSON object on stdin. A `git commit` header over commitlint's limit, a `git commit` hook or
signing bypass, or a `-c` hook or signing bypass on any git subcommand exits 2 with one stderr line; an unparseable
message is allowed through (commitlint still checks it). This gate fails closed: an unexpected error also exits 2.
"""

from __future__ import annotations

import json
import os
import re
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))

from hook_io import project_dir, read_json_stdin, run_main

# A `$(...)` with one level of nesting, whose quoted text may hold spaces or parentheses.
SUBSTITUTION = r"""(?>\$\((?>"(?:\\.|[^"\\\n])*+"|'[^'\n]*+'|\\.|\([^()\n]*+\)|[^()\n"'\\])*+\)|\$\([^()\n]*+\))"""
# One shell word: quoted text, escapes and substitutions may hold spaces.
QUOTED = rf""""(?>\\.|{SUBSTITUTION}|[^"\\])*+"|"(?:\\.|[^"\\])*+"|'[^']*'"""
WORD = rf"""(?>{QUOTED}|\\.|{SUBSTITUTION}|`[^`\n]*`|[^\s;&|"'\\`$]|\$(?!\())++"""
GAP = r"(?:[ \t]|\\\r?\n)+"
VALUE_OPTION = r"""["']?(?:-C|-c|--git-dir|--work-tree|--namespace|--config-env|--attr-source)["']?"""
# Only git's global options may sit between `git` and `commit`, so `commit` must be the subcommand.
GLOBAL_OPTION = rf"""{GAP}(?>{VALUE_OPTION}{GAP}(?!["']?-){WORD}|(?=["']?[-$]){WORD})"""
GIT_COMMIT = rf"""\bgit(?:\.exe)?["']?(?:{GLOBAL_OPTION})*{GAP}["']?commit(?![\w-])"""
COMMIT = re.compile(GIT_COMMIT)
GIT_OPTIONS = re.compile(rf"""\bgit(?:\.exe)?["']?((?:{GLOBAL_OPTION})+)""")
CONFIG_OPTION = re.compile(rf"""{GAP}["']?-c["']?{GAP}({WORD})""")
CONFIG_BYPASS = (
    (re.compile(r"core\.hookspath=", re.IGNORECASE), "core.hooksPath"),
    (re.compile(r"commit\.gpgsign=(?:false|0|no|off)?\Z", re.IGNORECASE), "commit.gpgsign=false"),
)
MESSAGE_FLAG = re.compile(r"(?:^|\s)(?:-[a-zA-Z]*m|--message)(?:\s+|=)")
HEREDOC = re.compile(r"^\$\(cat +<<-?(['\"]?)(\w+)\1 *\n", re.ASCII)
MESSAGE_VALUE = re.compile(r"""((?:^|\s)(?:-[a-zA-Z]*m|--message)(?:\s+|=))("(?:\\[\s\S]|[^"\\])*"|'[^']*')""")
COMMIT_ARGS = re.compile(rf"{GIT_COMMIT}([^;&|\n]*)")
SHORT_NO_VERIFY = re.compile(r"(?:^|\s)-[a-zA-Z]*n[a-zA-Z]*(?=\s|\Z)")
BYPASS = (
    (re.compile(r"(?:^|\s)--no-verify(?:\s|\Z)"), "--no-verify"),
    (re.compile(r"(?:^|\s)--no-gpg-sign(?:\s|\Z)"), "--no-gpg-sign"),
    (re.compile(r"(?:^|[\s;&|])HUSKY=0(?:\s|\Z)"), "HUSKY=0"),
    (re.compile(r"core\.hookspath", re.IGNORECASE), "core.hooksPath"),
    (re.compile(r"commit\.gpgsign\s*=\s*(?:false|0|no|off)\b", re.IGNORECASE), "commit.gpgsign=false"),
)


def _read_text(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


def _stderr(text: str) -> None:
    sys.stderr.write(text)


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    env: Mapping[str, str] = field(default_factory=lambda: os.environ)
    realpath: Callable[[str], str] = lambda path: str(Path(path).resolve(strict=True))
    read_text: Callable[[str], str] = _read_text
    read_json_stdin: Callable[[], dict[str, Any]] = read_json_stdin
    stderr: Callable[[str], None] = _stderr


def header_limit(cwd: str, read_text: Callable[[str], str] = _read_text) -> int | None:
    """Read `header-max-length` from `.commitlintrc.json`; None when the file or rule is absent."""
    try:
        text = read_text(os.path.join(cwd, ".commitlintrc.json"))
    except FileNotFoundError:
        return None
    rules = json.loads(text).get("rules")
    rule = rules.get("header-max-length") if isinstance(rules, dict) else None
    limit = rule[2] if isinstance(rule, list) and len(rule) > 2 else None
    if isinstance(limit, float) and limit.is_integer():
        limit = int(limit)
    return limit if isinstance(limit, int) and not isinstance(limit, bool) and limit > 0 else None


def _quoted(rest: str) -> str | None:
    """Value that follows a quote or heredoc opener, or None when it never closes."""
    quote = rest[:1]
    if quote not in ('"', "'"):
        return re.split(r"\s", rest)[0]
    body = rest[1:]
    heredoc = HEREDOC.match(body)
    if heredoc:
        lines = body[heredoc.end() :].split("\n")
        end = next((i for i, line in enumerate(lines) if line.strip() == heredoc.group(2)), -1)
        return None if end == -1 else "\n".join(lines[:end])
    i = 0
    while i < len(body):
        if quote == '"' and body[i] == "\\":
            i += 1
        elif body[i] == quote:
            return body[:i]
        i += 1
    return None


def commit_header(command: str) -> str | None:
    """First line of the first `-m` or `--message` value of a command; None when absent or unparseable."""
    flag = MESSAGE_FLAG.search(command)
    if not flag:
        return None
    rest = command[flag.end() :]
    value = _quoted(f'"{rest}') if HEREDOC.match(rest) else _quoted(rest)
    if value is None:
        return None
    return next((line.strip() for line in value.split("\n") if line.strip()), None)


def _utf16_length(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def _config_bypasses(command: str) -> set[str]:
    """Names of the bypasses set by a `-c` global option of any `git` subcommand."""
    names: set[str] = set()
    for git in GIT_OPTIONS.finditer(command):
        for option in re.finditer(GLOBAL_OPTION, git.group(1)):
            config = CONFIG_OPTION.fullmatch(option.group())
            if config:
                setting = re.sub(r"""["'\\]""", "", config.group(1))
                names.update(name for pattern, name in CONFIG_BYPASS if pattern.match(setting))
    return names


def violations(command: object, limit: int | None) -> list[str]:
    """Return the reasons a Bash command must not run (empty when it breaks no rule)."""
    if not isinstance(command, str):
        return []
    # A quoted `-m` value is prose, so a message that names `--no-verify` is not a bypass.
    scan = MESSAGE_VALUE.sub(r'\1""', command)
    configured = _config_bypasses(scan)
    is_commit = COMMIT.search(command) is not None
    reasons = [
        f"{name} is forbidden" for pattern, name in BYPASS if name in configured or (is_commit and pattern.search(scan))
    ]
    if not is_commit:
        return reasons
    # The shell drops a backslash-newline pair, so a continued line is still part of the same command.
    joined = re.sub(r"\\\r?\n", "", scan)
    if any(SHORT_NO_VERIFY.search(match.group(1)) for match in COMMIT_ARGS.finditer(joined)):
        reasons.append("-n (--no-verify) is forbidden")
    header = commit_header(command) if limit else None
    if header and _utf16_length(header) > limit:
        reasons.append(f"commit header is {_utf16_length(header)} chars, max {limit}")
    return reasons


def main(deps: Deps | None = None) -> int:
    """Return the exit code: 2 when the command must not run, else 0."""
    d = deps or Deps()
    event = d.read_json_stdin()
    if "tool_name" in event and event["tool_name"] != "Bash":
        return 0
    tool_input = event.get("tool_input")
    command = tool_input.get("command") if isinstance(tool_input, dict) else None
    if not isinstance(command, str):
        return 0
    limit = None
    if COMMIT.search(command):
        limit = header_limit(project_dir(event, env=d.env, realpath=d.realpath), d.read_text)
    reasons = violations(command, limit)
    if not reasons:
        return 0
    d.stderr(f"cdk pre-tool-use: git commit blocked: {'; '.join(reasons)} (.claude/rules/git.md)\n")
    return 2


def entry() -> int:
    """Error boundary: an unexpected error prints one stderr line and also exits 2 (fails closed)."""
    return run_main(main, label="pre-tool-use (commit gate)", fail_code=2)


if __name__ == "__main__":
    sys.exit(entry())
