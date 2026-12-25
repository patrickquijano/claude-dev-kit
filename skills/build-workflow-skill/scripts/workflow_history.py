#!/usr/bin/env python3
"""Find repeated step sequences in the Claude Code transcripts of the working directory.

CLI, run in the project directory, JSON on stdout:
  `scan [--min-sessions N] [--contains STEP] [--exclude-session ID]` lists sequences of 2 to 5 steps and never prints
  message text.
  `show --steps a,b,c [--sessions id,id] [--max 3]` prints redacted excerpts of the first occurrence per session.
Exit 0 = ok; 1 = no transcript folder, unrecognized format, unknown step or session, or an unexpected error;
2 = bad arguments. Read-only, with no network and no subprocess.

A step is a skill or slash command name (plugin namespace kept, leading slash dropped), a tool name, or `$` plus the
program name of a Bash call, with `:<subcommand>` for a known runner such as `$git:commit` or `$npm:run:build`.
Parts of one Bash call joined by `&&`, `;`, or a newline are separate steps, `||` and pipes stay one step, and a
heredoc body is never read as a command. Records whose `cwd` is outside the project directory are skipped.
A call copied into a resumed transcript is counted once. While a skill runs, only
another skill that its recorded instructions do not name counts as a step. `skipped_lines` counts non-blank lines
that are not a JSON object.
The transcript format is internal to Claude Code and may change, so every field is treated as optional.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import sys
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, NamedTuple

LABEL = "workflow-history"
# Claude Code cuts a longer project folder name at this length and appends a hash.
MAX_FOLDER_NAME = 200
MAX_STEP_NAME = 64
# A sequence shorter than 2 is one call; past 5 the repeats are too rare to matter.
MIN_LENGTH = 2
MAX_LENGTH = 5
MAX_CANDIDATES = 20
MAX_SESSION_IDS = 10
MAX_SHOWN = 3
MAX_EXCERPT = 300
REDACTED = "<redacted>"
BUILTIN_COMMANDS = frozenset(
    {
        "add-dir", "agents", "bug", "clear", "compact", "config", "context", "cost", "doctor", "effort", "exit",
        "export", "fast", "feedback", "help", "hooks", "ide", "insights", "login", "logout", "mcp", "memory",
        "model", "permissions", "plan", "plugin", "release-notes", "reload-plugins", "reload-skills", "rename",
        "resume", "rewind", "skills", "status", "statusline", "tasks", "terminal-setup", "theme", "upgrade",
        "usage", "vim",
    }
)  # fmt: skip
# Shell builtins that set up or steer a command line and are not the program it runs.
SETUP_BUILTINS = frozenset(
    {
        ".", ":", "[", "[[", "break", "cd", "continue", "declare", "exit", "export", "false", "for", "local", "read",
        "readonly", "return", "set", "shift", "source", "trap", "true", "unset", "wait",
    }
)  # fmt: skip
# Shell keywords after which the program, if any, comes next.
KEYWORDS = frozenset({"!", "do", "done", "elif", "else", "fi", "if", "then", "time", "until", "while"})
# A heredoc opener; the word may be quoted, and `<<-` also strips leading tabs from the closing line.
HEREDOC = re.compile(r"""<<(-?)[ \t]*(?:'([^'\n]*)'|"([^"\n]*)"|\\?([^\s;&|<>()'"`\\]+))""")
# `case` in command position, whose patterns would read as programs.
CASE = re.compile(r"(?:[\s({!]|(?:do|then|else|elif|if|while|until|time)\s)*case\s")
# A shell function header; its name is not a program.
FUNCTION = re.compile(r"\s*(?:function\s+([\w-]+)(?:\s*\(\s*\))?|([\w-]+)\s*\(\s*\))\s*")
# Openers whose contents are never split into parts, each with its closer.
BLOCKS = (("=(", ")"), ("$((", "))"), ("$(", ")"), ("<(", ")"), (">(", ")"), ("((", "))"), ("[[", "]]"))
# Programs whose first word names the action, so their repeats can be told apart.
RUNNERS = frozenset({"cargo", "docker", "gh", "git", "make", "npm", "pnpm", "yarn"})
# First words that need one more word to name the action.
NESTED = {
    "docker": {"compose"},
    "gh": {"issue", "pr", "release", "repo", "run", "workflow"},
    "npm": {"run"},
    "pnpm": {"run"},
    "yarn": {"run"},
}
# Options before the subcommand that take the next word as their value, which is never kept.
VALUE_OPTIONS = {
    "cargo": {"--color", "--config", "-C", "-Z"},
    "docker": {
        "--config",
        "--context",
        "--env-file",
        "--file",
        "--host",
        "--log-level",
        "--profile",
        "--project-name",
        "-H",
        "-c",
        "-f",
        "-l",
        "-p",
    },
    "gh": {"--repo", "-R"},
    "git": {"--git-dir", "--namespace", "--work-tree", "-C", "-c"},
    "make": {"--directory", "--file", "--makefile", "-C", "-f"},
    "npm": {"--prefix", "--workspace", "-C", "-w"},
    "pnpm": {"--dir", "--filter", "-C", "-F"},
    "yarn": {"--cwd"},
}
# Options before the subcommand that stand alone; any other one leaves the runner unnamed past the program.
FLAG_OPTIONS = frozenset(
    {
        "--bare", "--literal-pathspecs", "--no-optional-locks", "--no-pager", "--no-print-directory",
        "--paginate", "--quiet", "--recursive", "--silent", "-r", "-s",
    }
)  # fmt: skip
# Lowercase only and short, so a path, a value, or a generated id is never part of a step name.
SUBCOMMAND = re.compile(r"[a-z][a-z0-9_.:-]{0,31}")
# Calls that only look, like the utilities below.
LOOK_ONLY = frozenset({"$git:diff", "$git:log", "$git:show", "$git:status"})
# File and text utilities that stand in for the ubiquitous read tools.
UBIQUITOUS_PROGRAMS = frozenset(
    {
        "awk", "basename", "cat", "command", "cut", "date", "diff", "dirname", "echo", "find", "grep", "head", "jq",
        "ls", "mkdir", "printf", "pwd", "rg", "sed", "sleep", "sort", "tail", "test", "tr", "uniq", "wc", "which",
        "xargs",
    }
)  # fmt: skip
# Tools nearly every session uses, so they say nothing about a workflow.
UBIQUITOUS_TOOLS = frozenset(
    {
        "AskUserQuestion", "EnterPlanMode", "ExitPlanMode", "Glob", "Grep", "Read", "SendMessage", "TaskCreate",
        "TaskGet", "TaskList", "TaskUpdate", "TodoWrite", "ToolSearch", "advisor",
    }
)  # fmt: skip

FOLDER_OVERRIDE = re.compile(r"[A-Za-z0-9_-]{1,64}")
STEP_NAME = re.compile(r"\$?[A-Za-z0-9_][A-Za-z0-9_.:/+-]*")
ASSIGNMENT = re.compile(r"[A-Za-z_]\w*\+?=")
TIMESTAMP = re.compile(r"\d{4}-\d\d-\d\dT[\d:.]+(?:Z|[+-]\d\d:?\d\d)?")
COMMAND_NAME = re.compile(r"<command-name>\s*/?([^<]*?)\s*</command-name>")
COMMAND_ARGS = re.compile(r"<command-args>(.*?)</command-args>", re.DOTALL)

# Each pattern starts at a literal or behind a lookbehind, so a long unbroken run stays linear.
_PEM = re.compile(
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----.*?(?:-----END [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----|\Z)",
    re.DOTALL,
)
_BEARER = re.compile(r"(\bbearer\s+)[A-Za-z0-9._~+/=-]{8,}", re.IGNORECASE)
_JWT = re.compile(r"(?<![\w-])eyJ[\w-]{4,}\.[\w-]{4,}\.[\w-]*")
_PREFIXED = re.compile(
    r"(?<![A-Za-z0-9])(?:sk-|[sr]k_(?:live|test)_|gh[pousr]_|github_pat_|glpat-|AKIA|ASIA(?=[0-9A-Z]{16})|xox)[A-Za-z0-9_-]{6,}"
)
_URL_LOGIN = re.compile(r"(://)[^\s/\"'<>]+@")
_AUTHORIZATION = re.compile(
    r"(\bauthorization[\"']?\s*[:=]\s*[\"']?(?:basic|token|apikey|bot)\s+)[A-Za-z0-9._~+/=-]{8,}", re.IGNORECASE
)
_COOKIE = re.compile(r"(\b(?:set-)?cookie[ \t]*:[ \t]*)[^\r\n\"']+", re.IGNORECASE)
# A password as written: quoted, quoted inside JSON text, or bare.
_QUOTED = r"""\\+"[^"\r\n]*"|"(?:[^"\\\r\n]|\\.)*"|'[^'\r\n]*'"""
_AS_WRITTEN = rf"""(?:{_QUOTED}|[^\s"';&|]+)"""
# After `user:` the shell characters belong to the password, so the bare form runs to a space or quote.
_AFTER_USER = rf"""(?:{_QUOTED}|[^\s"']+)"""
# `-p` or `-a` means a password only for these clients; the bounded gap keeps a long line linear.
_CLIENT_PASSWORD = re.compile(
    r"((?<![\w-])(?:(?:docker|podman)[ \t]+login\b[^\n;&|]{0,200}?[ \t]-p(?:[ \t]+|=)?"
    r"|(?:mysql|mysqldump|mariadb)\b[^\n;&|]{0,200}?[ \t]-p(?=[^\s=])"
    r"|sshpass(?:[ \t]+-v)*[ \t]+-p[ \t]*"
    r"|redis-cli\b[^\n;&|]{0,200}?[ \t]-a[ \t]+))" + _AS_WRITTEN
)
# `user:password` after `-u`, which may be attached; a numeric `uid:gid` is not a password.
_USER_FLAG = r"(?<![\w-])(?:-u(?:[ \t]+|=)?|--user(?:[ \t]+|=))"
# A quoted `user:password` pair, redacted up to its closing quote so a space keeps nothing.
_QUOTED_USER_PASSWORD = re.compile(r"(" + _USER_FLAG + r"""(\\*["'])[^\s:"']+:)(?!\d+\2)(?:(?!\2)[^\r\n])+(?=\2)""")
_USER_PASSWORD = re.compile(r"(" + _USER_FLAG + r"""[\"']?[^\s:\"']{1,256}:)(?!\d+(?![^\s\"']))""" + _AFTER_USER)
_WORDS = r"(?:key|token|secret|password|passwd|passphrase|credential|[_-](?:pass|pwd)(?![A-Za-z]))"
_VALUE = r"(?:\\+\"[^\"\r\n]*\"|\"(?:[^\"\\\r\n]|\\.)*\"|'[^'\r\n]*'|\\*[\"'][^\r\n]*|[^\s\"',;&}]+)"
# A type annotation and a comparison count as the separator, so the value after them is the part replaced.
_ANNOTATION = r":[ \t]*[A-Za-z_][\w.]*(?:\[[\w\[\]., ]*\])?(?:[ \t]*\|[ \t]*\w+)*[ \t]+=(?!=)"
_SEPARATOR = r"(?:" + _ANNOTATION + r"|[=!]==?|:=|=>|[:=])"
_ASSIGNED = re.compile(
    r"((?<![\w.-])(?=[\w.-]*?" + _WORDS + r")[\w.-]+(?:\\*[\"'])?[ \t]*" + _SEPARATOR + r"[ \t]*)" + _VALUE,
    re.IGNORECASE,
)
# A key that is only `pass` or `pwd` also names a working directory, so a path value is kept.
_BARE_PASSWORD = re.compile(
    r"((?<![\w.-])(?:pass|pwd)(?:\\*[\"'])?[ \t]*(?>" + _SEPARATOR + r"[ \t]*))(?!\\*[\"']?[/~])" + _VALUE,
    re.IGNORECASE,
)
_FLAG = re.compile(
    r"((?<![\w-])--?(?=[\w-]*?" + _WORDS + r")[\w-]+[ \t]+)(?!-)" + _VALUE,
    re.IGNORECASE,
)
# On a line that starts with the key (`.env` or file content), `& ; , }` belong to the value. It only extends what
# the patterns above hid (or takes a value that opens with one of those), so nothing is ever redacted less.
_LINE_VALUE_TAIL = re.compile(
    r"(^[ \t]*(?:export[ \t]+)?(?=[\w.-]*?" + _WORDS + r"|(?:pass|pwd)(?![\w.-]))[\w.-]+[ \t]*"
    + _SEPARATOR + r"[ \t]*)(?:" + REDACTED + r"|(?=[,;&}]))[^\s\"']+",
    re.IGNORECASE | re.MULTILINE,
)  # fmt: skip
_HEX = re.compile(r"(?<![0-9A-Fa-f])[0-9A-Fa-f]{32,}")
_LONG_RUN = re.compile(r"(?<![A-Za-z0-9+/_-])[A-Za-z0-9+/_-]{32,}={0,2}")
_EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


class HistoryError(Exception):
    """An expected failure: one line for the user, exit 1."""


class Call(NamedTuple):
    """One step found in a transcript entry; `payload` is the raw call input."""

    name: str
    is_skill: bool
    payload: Any
    key: str | None = None


class Step(NamedTuple):
    """A run of equal consecutive calls, with the first and last line numbers and the first call's key."""

    name: str
    is_skill: bool
    first: int
    last: int
    key: str | None = None


class Session(NamedTuple):
    """What one transcript file holds; no message text is kept."""

    sid: str
    steps: list[Step]
    skipped: int
    recognized: bool
    first: str | None
    last: str | None
    foreign: bool = False


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    env: Mapping[str, str]
    cwd: Callable[[], str]
    home: Callable[[], str]
    exists: Callable[[str], bool]
    list_dir: Callable[[str], list[str]]
    realpath: Callable[[str], str]
    read_lines: Callable[[str], Iterable[str]]
    log: Callable[[str], None]
    error: Callable[[str], None]
    samefile: Callable[[str, str], bool] = os.path.samefile


def _read_lines(path: str) -> Iterator[str]:
    with Path(path).open(encoding="utf-8", errors="replace") as handle:
        yield from handle


def _error_line(line: str) -> None:
    print(line, file=sys.stderr)


def real_deps() -> Deps:
    return Deps(
        env=os.environ,
        cwd=os.getcwd,
        home=lambda: str(Path.home()),
        exists=os.path.exists,
        list_dir=os.listdir,
        realpath=os.path.realpath,
        samefile=os.path.samefile,
        read_lines=_read_lines,
        log=print,
        error=_error_line,
    )


def folder_name(cwd: str) -> str:
    """Return the project folder name: every character outside ASCII letters and digits becomes `-`."""
    return re.sub(r"[^A-Za-z0-9]", "-", cwd)


def override_name(env: Mapping[str, str]) -> str | None:
    """Return the folder name set in the environment; it counts only beside a custom config directory."""
    name = env.get("CLAUDE_CODE_PROJECT_DIR_NAME", "")
    if env.get("CLAUDE_CONFIG_DIR") and FOLDER_OVERRIDE.fullmatch(name):
        return name
    return None


def search_dirs(cwd: str, exists: Callable[[str], bool]) -> list[str]:
    """Return `cwd` and its parents up to the git root; only `cwd` when there is no git root."""
    found = [cwd]
    current = cwd
    while not exists(os.path.join(current, ".git")):
        parent = os.path.dirname(current)
        if parent == current:
            return [cwd]
        current = parent
        found.append(current)
    return found


def parse_line(line: str) -> dict[str, Any] | None:
    """Return the JSON object on `line`, or None for anything else."""
    try:
        value = json.loads(line)
    except (ValueError, RecursionError):
        return None
    return value if isinstance(value, dict) else None


def outside_of(
    root: str, realpath: Callable[[str], str], samefile: Callable[[str, str], bool] = os.path.samefile
) -> Callable[[Mapping[str, Any]], bool]:
    """Return a test for a record whose `cwd` is outside `root`; a record without a `cwd` is inside.

    Two directories can share one transcript folder name, such as `foo.bar` and `foo-bar`.
    """
    base = os.path.normcase(realpath(root))
    seen: dict[str, bool] = {}

    def differs_in_case_only(path: str) -> bool:
        head, tail = path[: len(base)], path[len(base) :]
        if head.lower() != base.lower() or (tail and not tail.startswith(os.sep) and not base.endswith(os.sep)):
            return False
        try:
            return samefile(head, base)
        except OSError:
            return False

    def outside(record: Mapping[str, Any]) -> bool:
        cwd = record.get("cwd")
        if not isinstance(cwd, str):
            return False
        if cwd not in seen:
            path = os.path.normcase(realpath(cwd))
            inside = path == base or path.startswith(base.rstrip(os.sep) + os.sep) or differs_in_case_only(path)
            seen[cwd] = not inside
        return seen[cwd]

    return outside


def _anywhere(record: Mapping[str, Any]) -> bool:
    return False


def _message(record: Mapping[str, Any]) -> Mapping[str, Any]:
    message = record.get("message")
    return message if isinstance(message, dict) else {}


def is_recognized(record: Mapping[str, Any]) -> bool:
    """Tell whether the entry has the shape of a user or assistant message."""
    return record.get("type") in ("user", "assistant") and isinstance(record.get("message"), dict)


def _typed_by_human(record: Mapping[str, Any]) -> bool:
    if record.get("type") != "user":
        return False
    if record.get("isMeta") or record.get("isSidechain") or record.get("isCompactSummary"):
        return False
    origin = record.get("origin")
    return origin is None or (isinstance(origin, dict) and origin.get("kind") == "human")


def command_of(record: Mapping[str, Any]) -> tuple[str, str] | None:
    """Return `(name, arguments)` for a slash command the user typed, else None."""
    content = _message(record).get("content")
    if not _typed_by_human(record) or not isinstance(content, str):
        return None
    if not content.lstrip().startswith(("<command-name>", "<command-message>")):
        return None
    name = COMMAND_NAME.search(content)
    if not name:
        return None
    args = COMMAND_ARGS.search(content)
    return name.group(1), args.group(1) if args else ""


def _safe_word(word: str) -> bool:
    return SUBCOMMAND.fullmatch(word) is not None and redact(word) == word


def _next_word(program: str, words: Iterator[str]) -> str:
    """Return the next word that is not one of `program`'s options or an option's value."""
    word = next(words, "")
    while word.startswith("-"):
        name, separator, _ = word.partition("=")
        if name in VALUE_OPTIONS.get(program, ()):
            value = "" if separator else next(words, "")
            # A separator ends the command, so nothing past it is a value or a subcommand.
            if value and set(value) <= set(";&|()<>\n"):
                return ""
        elif name not in FLAG_OPTIONS and not (program == "make" and name.startswith("-j")):
            break
        word = next(words, "")
    return word


def subcommand_of(program: str, words: Iterator[str]) -> str:
    """Return `:<word>` for a known runner's subcommand, two words for a nested one, else an empty string."""
    if program not in RUNNERS:
        return ""
    word = _next_word(program, words)
    if not _safe_word(word):
        return ""
    if word not in NESTED.get(program, ()):
        return f":{word}"
    second = _next_word(program, words)
    return f":{word}:{second}" if _safe_word(second) else f":{word}"


def _skip_bodies(text: str, start: int, pending: list[tuple[str, bool]]) -> int:
    """Return where the command goes on after the heredoc bodies that begin at `start`."""
    at = start
    while pending and at < len(text):
        end = text.find("\n", at)
        end = len(text) if end < 0 else end
        line = text[at:end]
        word, tabs = pending[0]
        if (line.lstrip("\t") if tabs else line) == word:
            pending.pop(0)
        at = end + 1
    pending.clear()
    return at


def split_commands(command: str) -> list[str] | None:
    """Return the parts of a command line joined by `&&`, `;`, or a newline; None when quoting is unbalanced.

    Comments and heredoc bodies are dropped, and a quoted string, substitution, or test is never split.
    A `[[ ]]` or `(( ))` block becomes `true`, so its operands are never read as programs.
    """
    text = command.replace("\\\n", " ")
    parts: list[str] = []
    part: list[str] = []
    # The closers still expected, innermost last: a quote, a substitution, or a test.
    open_: list[str] = []
    pending: list[tuple[str, bool]] = []
    # The outermost test block: how deep `open_` was when it opened, and where its text starts in `part`.
    test: tuple[int, int] | None = None
    # What a depth of `open_` is when it matters: a substitution, where shell text resumes, or arithmetic.
    marks: dict[int, str] = {}
    at = 0

    def push(closer: str, mark: str = "") -> None:
        marks[len(open_)] = mark
        open_.append(closer)

    def heredoc_here() -> bool:
        """Tell whether `<<` opens a heredoc here, rather than shifting inside a test or arithmetic."""
        for depth in range(len(open_) - 1, -1, -1):
            if open_[depth] in ("))", "]]") or marks[depth] == "math":
                return False
            if open_[depth] == "`" or marks[depth] == "sub":
                return True
        return True

    def cut() -> None:
        word = "".join(part).strip()
        if word:
            parts.append(word)
        part.clear()

    while at < len(text):
        char = text[at]
        inside = open_[-1] if open_ else ""
        if inside == "'":
            if char == "'":
                open_.pop()
        elif char == "\\":
            part.append(text[at : at + 2])
            at += 2
            continue
        elif inside and text.startswith(inside, at):
            open_.pop()
            part.append(inside)
            at += len(inside)
            if test and len(open_) == test[0]:
                part[test[1] :] = ["true"]
                test = None
            continue
        elif char == "`":
            push("`")
        elif inside == '"':
            if text.startswith("$((", at):
                # Two plain levels, so `$((cmd) | x)` still closes; the inner one blocks heredocs.
                push(")", "sub")
                push(")", "math")
                part.append("$((")
                at += 3
                continue
            if text.startswith("$(", at):
                push(")", "sub")
                part.append("$(")
                at += 2
                continue
        elif char in "\"'":
            push(char)
        elif char == "#" and (at == 0 or text[at - 1] in " \t\n;&|("):
            end = text.find("\n", at)
            at = len(text) if end < 0 else end
            continue
        elif text.startswith("<<<", at):
            part.append("<<<")
            at += 3
            continue
        elif text.startswith("<<", at) and heredoc_here() and (heredoc := HEREDOC.match(text, at)):
            word = next(group for group in heredoc.groups()[1:] if group is not None)
            pending.append((word, heredoc.group(1) == "-"))
            part.append(heredoc.group(0))
            at = heredoc.end()
            continue
        elif opener := next((pair for pair in BLOCKS if text.startswith(pair[0], at)), None):
            if test is None and opener[0] in ("((", "[["):
                test = (len(open_), len(part))
            push(opener[1], "sub" if opener[0] in ("$(", "<(", ">(") else "")
            part.append(opener[0])
            at += len(opener[0])
            continue
        elif char == "(" and inside:
            push(")")
        elif char == "\n" and pending:
            if not inside and not "".join(part).rstrip().endswith(("|", "&&")):
                cut()
            else:
                part.append(char)
            at = _skip_bodies(text, at + 1, pending)
            continue
        elif not inside and (char == ";" or text.startswith("&&", at)):
            cut()
            at += 1 if char == ";" else 2
            continue
        elif not inside and char == "\n" and not "".join(part).rstrip().endswith("|"):
            cut()
            at += 1
            continue
        part.append(char)
        at += 1
    if open_:
        return None
    cut()
    return parts


def programs_of(command: str) -> list[str]:
    """Return the step name of each part of a command line that has one.

    A command with `case` or unbalanced quoting names nothing, because its words cannot be told from programs.
    """
    parts = split_commands(command)
    if parts is None or any(CASE.match(part) for part in parts):
        return []
    functions: set[str] = set()
    found: list[str] = []
    for part in parts:
        if header := FUNCTION.match(part):
            functions.add(f"${header.group(1) or header.group(2)}")
            part = part[header.end() :]
        name = _program(part)
        if name and name not in functions:
            found.append(name)
    return found


def _program(command: str) -> str | None:
    """Return `$<program>[:<subcommand>]` for the first program of text that `split_commands` cleaned, else None.

    No other argument is kept. Leading `VAR=value` assignments and setup segments such as `cd ...` or
    `export ...` are skipped.
    """
    lexer = shlex.shlex(command, posix=True, punctuation_chars="();<>|&\n")
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    in_setup = assigned = False
    try:
        for word in lexer:
            # An empty quoted word is an argument, never a separator.
            if in_setup:
                in_setup = not (word and set(word) <= set(";&\n"))
                continue
            # `name=(...)` is an array, so its elements are values.
            if assigned and word.startswith("("):
                return None
            assigned = False
            if (word and set(word) <= set(";\n({")) or word in KEYWORDS:
                continue
            if word == "case":
                return None
            if ASSIGNMENT.match(word):
                # An unquoted substitution splits into words that belong to the value, so give up.
                if "`" in word or word.endswith("$"):
                    return None
                assigned = word.endswith("=")
                continue
            if word in SETUP_BUILTINS:
                in_setup = True
                continue
            base = word.replace("\\", "/").rsplit("/", 1)[-1]
            # A number here is the descriptor of a redirect, as in `done 2>&1`.
            if base.isdigit() or not (valid_step(f"${base}") and redact(base) == base):
                return None
            named = f"${base}{subcommand_of(base, lexer)}"
            return named if valid_step(named) else f"${base}"
    except ValueError:
        return None
    return None


def valid_step(name: str) -> bool:
    """Tell whether `name` is a safe step name: a strict charset, no spaces, at most 64 characters."""
    return len(name) <= MAX_STEP_NAME and STEP_NAME.fullmatch(name) is not None


def _tool_calls(name: str, payload: Mapping[str, Any]) -> list[Call]:
    if name == "Skill":
        skill = payload.get("skill")
        step = skill.lstrip("/") if isinstance(skill, str) else ""
        return [Call(step, True, payload)] if valid_step(step) else []
    if name == "Bash":
        command = payload.get("command")
        return [
            Call(program, False, payload)
            for program in (programs_of(command) if isinstance(command, str) else [])
            if program not in LOOK_ONLY and program.removeprefix("$") not in UBIQUITOUS_PROGRAMS
        ]
    if name in UBIQUITOUS_TOOLS or not valid_step(name):
        return []
    return [Call(name, False, payload)]


def entry_calls(record: Mapping[str, Any]) -> list[Call]:
    """Return the steps one transcript entry holds, before any nesting rule."""
    if record.get("isSidechain"):
        return []
    command = command_of(record)
    if command:
        name = command[0]
        if name in BUILTIN_COMMANDS or not valid_step(name):
            return []
        uuid = record.get("uuid")
        return [Call(name, True, command[1], uuid if isinstance(uuid, str) else None)]
    content = _message(record).get("content")
    if record.get("type") != "assistant" or not isinstance(content, list):
        return []
    calls: list[Call] = []
    for block in content:
        if not isinstance(block, dict) or block.get("type") != "tool_use" or not isinstance(block.get("name"), str):
            continue
        payload = block.get("input")
        key = block.get("id")
        for number, call in enumerate(_tool_calls(block["name"], payload if isinstance(payload, dict) else {})):
            # The later steps of one call need their own key, or two windows of that call would look like copies.
            own = f"{key}#{number}" if number else key
            calls.append(call._replace(key=own if isinstance(key, str) else None))
    return calls


def skill_instructions(record: Mapping[str, Any]) -> str:
    """Return the instructions of a skill that was just loaded, else an empty string."""
    if record.get("type") != "user" or not record.get("isMeta") or record.get("isSidechain"):
        return ""
    text = _text_of(record)
    return text if text.startswith("Base directory for this skill:") else ""


def names_skill(instructions: str, name: str) -> bool:
    """Tell whether the instructions name the skill, not a longer name that starts or ends with it."""
    return re.search(rf"(?<![\w:-]){re.escape(name)}(?![\w-])", instructions) is not None


def is_counted(call: Call, busy: bool, instructions: str) -> bool:
    """Tell whether a call is a step of its own.

    While a skill runs, only a skill that its recorded instructions do not name is one.
    """
    if not busy:
        return True
    return call.is_skill and bool(instructions) and not names_skill(instructions, call.name)


def collapse(calls: Iterable[tuple[int, Call]]) -> list[Step]:
    """Merge consecutive calls of the same name into one step."""
    steps: list[Step] = []
    for line, call in calls:
        if steps and steps[-1].name == call.name:
            steps[-1] = steps[-1]._replace(is_skill=steps[-1].is_skill or call.is_skill, last=line)
        else:
            steps.append(Step(call.name, call.is_skill, line, line, call.key))
    return steps


def parse_session(sid: str, lines: Iterable[str], outside: Callable[[Mapping[str, Any]], bool] = _anywhere) -> Session:
    """Stream one transcript into its steps, bad line count, and timestamp range."""
    calls: list[tuple[int, Call]] = []
    skipped = 0
    recognized = False
    dropped = False
    first: str | None = None
    last: str | None = None
    # Claude Code drops `attributionSkill` when a subagent or task hand-back restarts the turn, so it is
    # carried until the next prompt a person types or an auto-continuation.
    inside = False
    # The text of every skill loaded since the running one started.
    instructions = ""
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        record = parse_line(line)
        if record is None:
            skipped += 1
            continue
        if outside(record):
            dropped = True
            continue
        recognized = recognized or is_recognized(record)
        stamp = record.get("timestamp")
        if isinstance(stamp, str) and TIMESTAMP.fullmatch(stamp):
            first = stamp if first is None or stamp < first else first
            last = stamp if last is None or stamp > last else last
        command = command_of(record)
        if command or ends_skill(record):
            inside = False
            instructions = ""
        instructions += skill_instructions(record)
        busy = inside or (record.get("type") == "assistant" and bool(record.get("attributionSkill")))
        for call in entry_calls(record):
            if not is_counted(call, busy, instructions):
                continue
            if call.is_skill and not command:
                instructions = ""
            # The payload is dropped here so memory does not grow with the transcript size.
            calls.append((number, call._replace(payload=None)))
        if command:
            inside = command[0] not in BUILTIN_COMMANDS
        elif record.get("type") == "assistant" and record.get("attributionSkill") and not record.get("isSidechain"):
            inside = True
    return Session(sid, collapse(calls), skipped, recognized, first, last, dropped and not recognized)


def occurrence_key(keys: Sequence[str | None]) -> tuple[str, ...] | None:
    """Identify one occurrence by its call keys; None when a call has no key, so it is never a copy."""
    known = tuple(key for key in keys if key is not None)
    return known if len(known) == len(keys) else None


def find_sequences(
    sessions: Mapping[str, Sequence[str]],
    min_sessions: int,
    keys: Mapping[str, Sequence[str | None]] | None = None,
) -> dict[tuple[str, ...], set[str]]:
    """Map each sequence of 2 to 5 steps to its sessions.

    An occurrence copied into a resumed transcript counts only for the first session in `sessions`. A sequence
    inside a longer one with the same session set is dropped.
    """
    found: dict[tuple[str, ...], set[str]] = {}
    owners: dict[tuple[str, ...], str] = {}
    for sid, names in sessions.items():
        own = keys[sid] if keys else ()
        for size in range(MIN_LENGTH, MAX_LENGTH + 1):
            for start in range(len(names) - size + 1):
                ident = occurrence_key(own[start : start + size]) if own else None
                if ident is None or owners.setdefault(ident, sid) == sid:
                    found.setdefault(tuple(names[start : start + size]), set()).add(sid)
    kept = {sequence: ids for sequence, ids in found.items() if len(ids) >= min_sessions}
    # Every shorter part is compared, because a part in between can have more sessions once copies are deduplicated.
    covered = {
        sequence[start : start + size]
        for sequence, ids in kept.items()
        for size in range(MIN_LENGTH, len(sequence))
        for start in range(len(sequence) - size + 1)
        if kept.get(sequence[start : start + size]) == ids
    }
    return {sequence: ids for sequence, ids in kept.items() if sequence not in covered}


def has_step(sequence: Sequence[str], step: str) -> bool:
    """Tell whether the sequence holds `step`, also without a program's `$`, subcommand, or plugin namespace."""
    step = step.lstrip("/")
    program = f"${step.removeprefix('$')}:"
    return any(
        name in (step, f"${step}") or name.rsplit(":", 1)[-1] == step or name.startswith(program) for name in sequence
    )


def rank(sequences: Mapping[tuple[str, ...], set[str]], skills: set[str]) -> list[tuple[tuple[str, ...], set[str]]]:
    """Order by skill or command steps, then session count, then length, and keep the top 20."""

    def key(item: tuple[tuple[str, ...], set[str]]) -> tuple[int, int, int, tuple[str, ...]]:
        sequence, ids = item
        return (-sum(name in skills for name in sequence), -len(ids), -len(sequence), sequence)

    return sorted(sequences.items(), key=key)[:MAX_CANDIDATES]


def redact(text: str) -> str:
    """Replace secret-shaped values and email addresses."""
    text = _PEM.sub(REDACTED, text)
    text = _BEARER.sub(rf"\1{REDACTED}", text)
    text = _JWT.sub(REDACTED, text)
    text = _PREFIXED.sub(REDACTED, text)
    text = _AUTHORIZATION.sub(rf"\1{REDACTED}", text)
    text = _COOKIE.sub(rf"\1{REDACTED}", text)
    text = _CLIENT_PASSWORD.sub(rf"\1{REDACTED}", text)
    text = _QUOTED_USER_PASSWORD.sub(rf"\1{REDACTED}", text)
    text = _USER_PASSWORD.sub(rf"\1{REDACTED}", text)
    text = _URL_LOGIN.sub(rf"\1{REDACTED}@", text)
    text = _ASSIGNED.sub(rf"\1{REDACTED}", text)
    text = _BARE_PASSWORD.sub(rf"\1{REDACTED}", text)
    text = _FLAG.sub(rf"\1{REDACTED}", text)
    text = _LINE_VALUE_TAIL.sub(rf"\1{REDACTED}", text)
    text = _HEX.sub(REDACTED, text)

    def long_run(match: re.Match[str]) -> str:
        run = match.group(0)
        mixed = all(re.search(kind, run) for kind in ("[a-z]", "[A-Z]", "[0-9]"))
        return REDACTED if mixed else run

    text = _LONG_RUN.sub(long_run, text)
    return _EMAIL.sub(REDACTED, text)


def _hide_home(text: str, home: str) -> str:
    if len(home) > 1:
        for form in (home.replace("\\", "\\\\"), home, home.replace("\\", "/")):
            # The lookahead keeps a longer sibling name, such as `/home/devops` for `/home/dev`, intact.
            text = re.sub(re.escape(form) + r"(?![A-Za-z0-9_-])", "~", text)
    return text


def excerpt(text: str, home: str) -> str:
    """Hide the home directory and secrets in the full text, then cut to 300 characters."""
    clean = " ".join(redact(_hide_home(text, home)).split())
    return clean if len(clean) <= MAX_EXCERPT else clean[: MAX_EXCERPT - 3] + "..."


def _text_of(record: Mapping[str, Any]) -> str:
    content = _message(record).get("content")
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    texts = [b.get("text") for b in content if isinstance(b, dict) and b.get("type") == "text"]
    return "\n".join(t for t in texts if isinstance(t, str))


def prompt_of(record: Mapping[str, Any]) -> str | None:
    """Return the text of a prompt the user typed, slash commands included, else None."""
    if not _typed_by_human(record):
        return None
    text = _text_of(record).strip()
    if not text or text.startswith(("<local-command-", "<task-notification", "[Request interrupted")):
        return None
    return text


def ends_skill(record: Mapping[str, Any]) -> bool:
    """Tell whether this entry ends any running skill: a typed prompt or an auto-continuation."""
    origin = record.get("origin")
    if record.get("type") == "user" and isinstance(origin, dict) and origin.get("kind") == "auto-continuation":
        return not record.get("isSidechain")
    return prompt_of(record) is not None


def handoff_of(record: Mapping[str, Any]) -> str | None:
    """Return the text an auto-continuation starts with, such as an approved plan, else None."""
    origin = record.get("origin")
    if record.get("type") != "user" or record.get("isSidechain") or not isinstance(origin, dict):
        return None
    return (_text_of(record).strip() or None) if origin.get("kind") == "auto-continuation" else None


def _clean_values(value: Any, home: str) -> Any:
    """Clean each string before serializing, because an escaped `\\n` or `\\t` would hide where a secret starts."""
    if isinstance(value, str):
        return redact(_hide_home(value, home))
    if isinstance(value, dict):
        return {key: _clean_values(item, home) for key, item in value.items()}
    if isinstance(value, list):
        return [_clean_values(item, home) for item in value]
    return value


def call_summary(call: Call, home: str = "") -> str:
    """Return the text that describes a call input; `excerpt` must clean it before it is printed.

    A command or argument string is returned raw. Any other input is serialized after the home directory and
    secrets are hidden in each of its string values.
    """
    payload = call.payload
    if isinstance(payload, str):
        return payload
    for key in ("command", "args"):
        value = payload.get(key)
        if isinstance(value, str):
            return value
    return json.dumps(_clean_values(payload, home), ensure_ascii=False)


def find_occurrence(
    steps: Sequence[Step], wanted: Sequence[str], claimed: set[tuple[str, ...]] | None = None
) -> list[Step] | None:
    """Return the first contiguous run of steps named `wanted` that is not in `claimed`, else None.

    Every matching run is added to `claimed`, so a later session skips its copies.
    """
    size = len(wanted)
    found: list[Step] | None = None
    for start in range(len(steps) - size + 1):
        window = list(steps[start : start + size])
        if [step.name for step in window] != list(wanted):
            continue
        ident = occurrence_key([step.key for step in window])
        fresh = claimed is None or ident is None or ident not in claimed
        if claimed is not None and ident is not None:
            claimed.add(ident)
        if fresh and found is None:
            found = window
    return found


def oldest_first(sessions: Sequence[Session]) -> list[Session]:
    """Order sessions by last activity, so an original transcript comes before the ones that copied it."""
    return sorted(sessions, key=lambda session: (session.last or "", session.sid))


def show_session(
    sid: str,
    lines: Iterable[str],
    window: Sequence[Step],
    home: str,
    outside: Callable[[Mapping[str, Any]], bool] = _anywhere,
) -> dict[str, Any]:
    """Build the redacted trigger, step inputs, and output of one occurrence."""
    start, end = window[0].first, window[-1].last
    trigger = ""
    inputs: dict[tuple[int, str], str] = {}
    output = ""
    output_line: int | None = None
    for number, line in enumerate(lines, 1):
        record = parse_line(line)
        if record is None or record.get("isSidechain") or outside(record):
            continue
        prompt = prompt_of(record) or handoff_of(record)
        if prompt is not None:
            if number > end:
                break
            if number <= start:
                trigger = prompt
        for step in window:
            if step.first == number:
                call = next((c for c in entry_calls(record) if c.name == step.name), None)
                inputs[number, step.name] = call_summary(call, home) if call else ""
        if number >= end and record.get("type") == "assistant":
            text = _text_of(record).strip()
            if text:
                output, output_line = text, number
    steps = [
        {"step": step.name, "line": step.first, "input": excerpt(inputs.get((step.first, step.name), ""), home)}
        for step in window
    ]
    return {
        "session": sid,
        "trigger": excerpt(trigger, home),
        "steps": steps,
        "output": excerpt(output, home),
        "output_line": output_line,
    }


def _records_cwd(folder: str, cwd: str, deps: Deps) -> bool:
    for _, path in transcripts(folder, deps):
        for line in deps.read_lines(path):
            if '"cwd"' in line and (parse_line(line) or {}).get("cwd") == cwd:
                return True
    return False


def find_project(deps: Deps) -> tuple[str, str]:
    """Return `(transcript folder, project directory)` of the working directory; raise HistoryError when none."""
    base = deps.env.get("CLAUDE_CONFIG_DIR") or os.path.join(deps.home(), ".claude")
    projects = os.path.join(base, "projects")
    missing = "no transcript folder for this directory"
    override = override_name(deps.env)
    if override:
        folder = os.path.join(projects, override)
        if deps.exists(folder):
            return folder, search_dirs(deps.cwd(), deps.exists)[-1]
        raise HistoryError(missing)
    for directory in search_dirs(deps.cwd(), deps.exists):
        name = folder_name(directory)
        if len(name) <= MAX_FOLDER_NAME:
            folder = os.path.join(projects, name)
            if deps.exists(folder):
                return folder, directory
            continue
        prefix = name[:MAX_FOLDER_NAME] + "-"
        for entry_name in sorted(deps.list_dir(projects)) if deps.exists(projects) else []:
            folder = os.path.join(projects, entry_name)
            if entry_name.startswith(prefix) and _records_cwd(folder, directory, deps):
                return folder, directory
    raise HistoryError(missing)


def transcripts(folder: str, deps: Deps) -> list[tuple[str, str]]:
    """List `(session id, resolved path)` for each `*.jsonl` file that stays directly inside `folder`."""
    root = os.path.normcase(deps.realpath(folder))
    found: list[tuple[str, str]] = []
    for name in sorted(deps.list_dir(folder)):
        if not name.endswith(".jsonl"):
            continue
        path = deps.realpath(os.path.join(folder, name))
        if os.path.normcase(os.path.dirname(path)) == root:
            found.append((name.removesuffix(".jsonl"), path))
    return found


def load_sessions(
    files: Sequence[tuple[str, str]], deps: Deps, outside: Callable[[Mapping[str, Any]], bool] = _anywhere
) -> list[Session]:
    """Parse each file; raise HistoryError when files exist and none holds a recognized entry."""
    sessions: list[Session] = []
    for sid, path in files:
        try:
            sessions.append(parse_session(sid, deps.read_lines(path), outside))
        except (FileNotFoundError, IsADirectoryError):
            continue
    sessions = [session for session in sessions if not session.foreign]
    if sessions and not any(session.recognized for session in sessions):
        raise HistoryError("unrecognized transcript format")
    return sessions


def scan(sessions: Sequence[Session], min_sessions: int, contains: str | None) -> dict[str, Any]:
    """Build the `scan` result; it holds step names, counts, IDs, and timestamps only."""
    ordered = oldest_first(sessions)
    names = {session.sid: [step.name for step in session.steps] for session in ordered}
    keys = {session.sid: [step.key for step in session.steps] for session in ordered}
    skills = {step.name for session in sessions for step in session.steps if step.is_skill}
    sequences = find_sequences(names, min_sessions, keys)
    if contains:
        sequences = {sequence: ids for sequence, ids in sequences.items() if has_step(sequence, contains)}
    recent = {session.sid: (session.last or "", session.sid) for session in sessions}
    candidates = [
        {
            "steps": list(sequence),
            "sessions": len(ids),
            "session_ids": sorted(ids, key=recent.__getitem__, reverse=True)[:MAX_SESSION_IDS],
        }
        for sequence, ids in rank(sequences, skills)
    ]
    return {
        "sessions_scanned": len(sessions),
        "skipped_lines": sum(session.skipped for session in sessions),
        "date_range": {
            "first": min((s.first for s in sessions if s.first), default=None),
            "last": max((s.last for s in sessions if s.last), default=None),
        },
        "candidates": candidates,
    }


def show(
    files: Sequence[tuple[str, str]],
    wanted: Sequence[str],
    chosen: Sequence[str],
    limit: int,
    deps: Deps,
    outside: Callable[[Mapping[str, Any]], bool] = _anywhere,
) -> dict[str, Any]:
    """Build the `show` result for at most 3 sessions, newest first."""
    paths = dict(files)
    unknown = next((sid for sid in chosen if sid not in paths), None)
    if unknown is not None:
        raise HistoryError(f"unknown session: {unknown}")
    sessions = load_sessions([(sid, paths[sid]) for sid in chosen] if chosen else files, deps, outside)
    seen = {step.name for session in sessions for step in session.steps}
    absent = next((name for name in wanted if name not in seen), None)
    if absent is not None or not wanted:
        raise HistoryError(f"unknown step: {absent or '(none given)'}")
    hits = []
    claimed: set[tuple[str, ...]] = set()
    for session in oldest_first(sessions):
        window = find_occurrence(session.steps, wanted, claimed)
        if window:
            hits.append((session.sid, window))
    hits.reverse()
    if not hits:
        raise HistoryError("unknown step sequence: no session holds these steps in this order")
    count = max(1, min(limit, MAX_SHOWN))
    home = deps.home()
    return {"sessions": [show_session(sid, deps.read_lines(paths[sid]), w, home, outside) for sid, w in hits[:count]]}


def _split(value: str) -> list[str]:
    return [part.strip() for part in value.split(",") if part.strip()]


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or real_deps()
    parser = argparse.ArgumentParser(prog=LABEL, description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    scanning = commands.add_parser("scan")
    scanning.add_argument("--min-sessions", type=int, default=3)
    scanning.add_argument("--contains")
    scanning.add_argument("--exclude-session", default="")
    showing = commands.add_parser("show")
    showing.add_argument("--steps", required=True)
    showing.add_argument("--sessions", default="")
    showing.add_argument("--max", type=int, default=MAX_SHOWN, dest="limit")
    args = parser.parse_args(argv)

    try:
        folder, directory = find_project(d)
        files = transcripts(folder, d)
        outside = outside_of(directory, d.realpath, d.samefile)
        if args.command == "scan":
            past = [item for item in files if item[0] != args.exclude_session]
            result = scan(load_sessions(past, d, outside), args.min_sessions, args.contains)
        else:
            result = show(files, _split(args.steps), _split(args.sessions), args.limit, d, outside)
    except HistoryError as err:
        d.error(f"{LABEL}: {str(err).splitlines()[0][:MAX_EXCERPT]}")
        return 1
    d.log(json.dumps(result))
    return 0


def entry() -> int:
    """Error boundary: an unexpected error prints one stderr line and exits 1."""
    deps = real_deps()
    try:
        return main(sys.argv[1:], deps)
    except Exception as err:
        deps.error(f"{LABEL}: {str(err).splitlines()[0][:MAX_EXCERPT] if str(err) else type(err).__name__}")
        return 1


if __name__ == "__main__":
    sys.exit(entry())
