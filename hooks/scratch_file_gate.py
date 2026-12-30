#!/usr/bin/env python3
"""PreToolUse hook: block a `gh` or `glab` post that reads its text from a file outside a new mktemp folder.

The posting skills register it in their frontmatter. It reads the hook event JSON object on stdin: a blocked command
exits 2 with one stderr line; an allowed command or unreadable input exits 0. An unexpected error exits 2 only when
the command names `gh` or `glab` and a file flag, else 0.
"""

from __future__ import annotations

import contextlib
import json
import posixpath
import re
import sys
import unicodedata
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING

PREFIX = "cdk scratch-file-gate:"
RECOVERY = "Run scratch-dir (mktemp -d), Write the file there, then post in a later response."
# `mktemp -d` templates of the skills (`cdk.XXXXXX`) and its default name (`tmp.` plus 10 characters).
NEW_FOLDER = re.compile(r"cdk\.[A-Za-z0-9]{6}|tmp\.[A-Za-z0-9]{10}")
TOOL_NAME = re.compile(r"\b(?:gh|glab)\b")
FILE_FLAG = re.compile(r"(?<![^\s'\"])(?:--body-file|--description-file|--input|--field|-F)")
WINDOWS_PATH = re.compile(r"[A-Za-z]:\\")
ASSIGNMENT = re.compile(r"[A-Za-z_]\w*(?:\[[^\]]*\])?\+?=")
REDIRECT = re.compile(r"<>|<&|>&|>>|>\||<|>")
RELEASES = re.compile(r"(?:https?://[^/]+/(?:api/v\d/)?)?(?:repos/[^/]+/[^/]+|projects/[^/]+)/releases(?:[/?]|$)")
THREAD_MUTATION = "addPullRequestReviewThread"
WORD_BREAKS = " \t\r\n;&|()<>"
MAX_DEPTH = 50
# The words that open and close a compound command whose output or input covers the commands between them.
COMPOUNDS = {"}": ("{",), "done": ("for", "while", "until"), "fi": ("if",), "esac": ("case",)}
STDIN = frozenset({"-", "/dev/stdin"})
KEYWORDS = frozenset({"if", "then", "elif", "else", "while", "until", "do", "!", "{", "}", "coproc"})
# Commands that run the command after them: the options that take a value, and the arguments before that command.
PREFIX_COMMANDS: dict[str, tuple[frozenset[str], int]] = {
    "env": (frozenset({"-u", "--unset", "-C", "--chdir"}), 0),
    "timeout": (frozenset({"-s", "--signal", "-k", "--kill-after"}), 1),
    "gtimeout": (frozenset({"-s", "--signal", "-k", "--kill-after"}), 1),
    "xargs": (frozenset({"-I", "-n", "-P", "-L", "-E", "-d", "-a", "-s"}), 0),
    "nice": (frozenset({"-n", "--adjustment"}), 0),
    "time": (frozenset({"-o", "-f"}), 0),
    "sudo": (frozenset({"-u", "-g"}), 0),
    "exec": (frozenset({"-a"}), 0),
    "command": (frozenset(), 0),
    "builtin": (frozenset(), 0),
    "nohup": (frozenset(), 0),
}
REPO_FLAGS = frozenset({"-R", "--repo", "--hostname"})
GH_ACTIONS = frozenset({"create", "new", "edit", "comment", "review", "merge"})
GH_FILE_FLAGS = frozenset({"--body-file", "-F"})
GH_TEXT_FLAGS = frozenset({"--body", "-b", "--title", "-t", "--subject"})
GH_COMMENT_FLAGS = frozenset({"-c", "--comment"})
GLAB_ACTIONS = frozenset({"create", "new", "update", "note", "comment", "merge", "accept"})
GLAB_FILE_FLAGS = frozenset({"--description-file"})
GLAB_TEXT_FLAGS = frozenset({"--description", "-d", "--title", "-t", "--message", "-m"})
FIELD_FLAGS = frozenset({"-F", "--field"})
RAW_FIELD_FLAGS = frozenset({"-f", "--raw-field"})
API_FLAGS = (
    REPO_FLAGS
    | FIELD_FLAGS
    | RAW_FIELD_FLAGS
    | frozenset({"-X", "--method", "--input", "-H", "--header", "-q", "--jq", "-t", "--template"})
    | frozenset({"-p", "--preview", "--cache"})
)


@dataclass
class Word:
    """One shell word without its quotes, plus the scripts of the substitutions inside it."""

    text: str
    subs: list[list[Node]] = field(default_factory=list)


@dataclass
class Command:
    """One simple command: its words, its standard input, and the node piped into it."""

    words: list[Word] = field(default_factory=list)
    stdin: list[Word] = field(default_factory=list)
    here: list[Word] = field(default_factory=list)
    heredoc: bool = False
    source: Node | None = None


@dataclass
class Group:
    """A subshell or compound command, the node piped into it, and its own input redirects."""

    script: list[Node]
    source: Node | None = None
    stdin: list[Word] = field(default_factory=list)
    here: list[Word] = field(default_factory=list)
    heredoc: bool = False


if TYPE_CHECKING:
    # Only annotations use it: evaluated at run time, `|` between classes fails before Python 3.10.
    Node = Command | Group


def _leading_words(node: Node) -> Iterator[str]:
    """The keywords and command name a command starts with."""
    if isinstance(node, Command):
        for word in node.words:
            yield word.text
            if word.text not in KEYWORDS:
                return


def _compound_start(nodes: list[Node]) -> int | None:
    """Index of the command that opens the compound command the last node closes, or None."""
    closer = nodes[-1].words[0].text if isinstance(nodes[-1], Command) and nodes[-1].words else ""
    if closer not in COMPOUNDS:
        return None
    depth = 0
    for index in range(len(nodes) - 1, -1, -1):
        words = list(_leading_words(nodes[index]))
        depth += words.count(closer)
        depth -= sum(words.count(opener) for opener in COMPOUNDS[closer])
        if depth <= 0:
            return index
    return 0


def _closing_paren(text: str, start: int) -> int:
    """Index after the parenthesis that closes the one at `start`, or the end of the text."""
    depth = 0
    for index in range(start, len(text)):
        if text[index] == "(":
            depth += 1
        elif text[index] == ")":
            depth -= 1
            if depth == 0:
                return index + 1
    return len(text)


class _Parser:
    """Quote-aware scanner that splits a shell command into simple commands; heredoc bodies are skipped."""

    def __init__(self, text: str, depth: int = 0) -> None:
        self.text = text
        self.pos = 0
        self.depth = depth
        self.pending: list[tuple[str, bool, list[Word] | None]] = []

    def script(self, closer: str = "") -> list[Node]:
        """Read commands up to the end of the text, or up to an unmatched `closer`."""
        nodes: list[Node] = []
        command = Command()
        source: Node | None = None
        last: Node | None = None

        def finish(operator: str) -> None:
            nonlocal command, source, last
            filled = bool(command.words or command.stdin or command.here or command.heredoc)
            if filled:
                command.source = source
                nodes.append(command)
                last = command
                command = Command()
                start = _compound_start(nodes)
                if start is not None:
                    closing = nodes[-1]
                    if closing.stdin or closing.here or closing.heredoc:
                        for node in nodes[start:-1]:
                            node.source = node.source or closing
                    if operator == "|":
                        last = Group(nodes[start:])
            if operator == "|":
                source = last or source
            elif operator == ";" or filled:
                source = last = None

        text = self.text
        while self.pos < len(text):
            char = text[self.pos]
            pair = text[self.pos : self.pos + 2]
            if char in " \t\r":
                self.pos += 1
            elif pair == "\\\n":
                self.pos += 2
            elif char == "#":
                end = text.find("\n", self.pos)
                self.pos = len(text) if end == -1 else end
            elif char == "\n":
                self.pos += 1
                finish("\n")
                self._skip_heredocs(closer)
            elif pair in ("||", "|&"):
                finish(";" if pair == "||" else "|")
                self.pos += 2
            elif char == "|":
                finish("|")
                self.pos += 1
            elif char == ";" or (char == "&" and pair != "&>"):
                finish(";")
                self.pos += 1
            elif char == "&":
                self.pos += 1
            elif pair == "((" and text.endswith("))", self.pos, _closing_paren(text, self.pos)):
                self.pos = _closing_paren(text, self.pos)
            elif char == "(":
                if command.words:
                    finish(";")
                self.pos += 1
                last = Group(self._nested(), source)
                nodes.append(last)
                source = None
                self._group_redirects(last)
            elif char == ")":
                self.pos += 1
                finish(";")
                if closer:
                    return nodes
            elif char in "<>":
                self._redirect(command)
            else:
                word = self._word()
                # Digits right before a redirect name a file descriptor, not an argument.
                if not (word.text.isdigit() and text[self.pos : self.pos + 1] in ("<", ">")):
                    command.words.append(word)
        finish(";")
        return nodes

    def _nested(self) -> list[Node]:
        self.depth += 1
        if self.depth > MAX_DEPTH:
            raise ValueError("command is nested too deeply")
        outer, self.pending = self.pending, []
        nodes = self.script(")")
        self.pending = outer
        self.depth -= 1
        return nodes

    def _group_redirects(self, group: Group) -> None:
        text = self.text
        while self.pos < len(text):
            if text[self.pos] in " \t\r":
                self.pos += 1
                continue
            digits = self.pos
            while digits < len(text) and text[digits].isdigit():
                digits += 1
            if text[digits : digits + 1] not in ("<", ">") or text.startswith(("<(", ">("), digits):
                return
            self.pos = digits
            self._redirect(group)

    def _skip_heredocs(self, closer: str) -> None:
        text = self.text
        for delimiter, strip_tabs, expands in self.pending:
            start = self.pos
            while self.pos < len(text):
                end = text.find("\n", self.pos)
                end = len(text) if end == -1 else end
                line = text[self.pos : end]
                body = line.lstrip("\t") if strip_tabs else line
                if body == delimiter:
                    self._expansions(text[start : self.pos], expands)
                    self.pos = end + 1
                    break
                if closer and body.startswith(delimiter) and body[len(delimiter) :].lstrip().startswith(")"):
                    self._expansions(text[start : self.pos], expands)
                    self.pos = end - len(body) + len(delimiter)
                    break
                self.pos = end + 1
        self.pending = []

    def _expansions(self, body: str, here: list[Word] | None) -> None:
        """Parse the substitutions of a heredoc body whose delimiter is unquoted."""
        if here is None:
            return
        scanner = _Parser(body, self.depth)
        parts: list[str] = []
        subs: list[list[Node]] = []
        while scanner.pos < len(body):
            if body[scanner.pos] == "\\":
                scanner.pos += 2
            elif body[scanner.pos] == "$":
                scanner._dollar(parts, subs)
            elif body[scanner.pos] == "`":
                scanner._backtick(parts, subs)
            else:
                scanner.pos += 1
        if subs:
            here.append(Word("", subs))

    def _process_substitution(self) -> Word:
        start = self.pos
        self.pos += 2
        script = self._nested()
        return Word(self.text[start : self.pos], [script])

    def _redirect(self, command: Command | Group) -> None:
        text = self.text
        start = self.pos
        if text.startswith(("<(", ">("), start) and isinstance(command, Command):
            command.words.append(self._process_substitution())
        elif text.startswith("<<<", start):
            self.pos += 3
            command.here.append(self._target())
        elif text.startswith("<<", start):
            strip_tabs = text.startswith("<<-", start)
            self.pos += 3 if strip_tabs else 2
            raw_start = self.pos
            delimiter = self._target().text
            quoted = any(mark in text[raw_start : self.pos] for mark in "'\"\\")
            self.pending.append((delimiter, strip_tabs, None if quoted else command.here))
            command.heredoc = True
        else:
            operator = REDIRECT.match(text, start).group()
            self.pos += len(operator)
            target = self._target()
            if operator in ("<", "<>"):
                command.stdin.append(target)

    def _target(self) -> Word:
        while self.text.startswith((" ", "\t", "\\\n"), self.pos):
            self.pos += 2 if self.text[self.pos] == "\\" else 1
        if self.text.startswith(("<(", ">("), self.pos):
            return self._process_substitution()
        return self._word()

    def _word(self) -> Word:
        text = self.text
        parts: list[str] = []
        subs: list[list[Node]] = []
        while self.pos < len(text) and text[self.pos] not in WORD_BREAKS:
            char = text[self.pos]
            if char == "\\":
                escaped = text[self.pos + 1 : self.pos + 2]
                parts.append("" if escaped == "\n" else escaped)
                self.pos += 2
            elif char == "'":
                end = text.find("'", self.pos + 1)
                end = len(text) if end == -1 else end
                parts.append(text[self.pos + 1 : end])
                self.pos = end + 1
            elif char == '"':
                self._double_quoted(parts, subs)
            elif text.startswith("$'", self.pos):
                self._ansi_quoted(parts)
            elif char == "$":
                self._dollar(parts, subs)
            elif char == "`":
                self._backtick(parts, subs)
            else:
                parts.append(char)
                self.pos += 1
        return Word("".join(parts), subs)

    def _double_quoted(self, parts: list[str], subs: list[list[Node]]) -> None:
        text = self.text
        self.pos += 1
        while self.pos < len(text) and text[self.pos] != '"':
            char = text[self.pos]
            escaped = text[self.pos + 1 : self.pos + 2]
            if char == "\\" and escaped and escaped in '$`"\\\n':
                parts.append("" if escaped == "\n" else escaped)
                self.pos += 2
            elif char == "$":
                self._dollar(parts, subs)
            elif char == "`":
                self._backtick(parts, subs)
            else:
                parts.append(char)
                self.pos += 1
        self.pos += 1

    def _ansi_quoted(self, parts: list[str]) -> None:
        text = self.text
        end = self.pos + 2
        while end < len(text) and text[end] != "'":
            end += 2 if text[end] == "\\" else 1
        parts.append(text[self.pos + 2 : end])
        self.pos = end + 1

    def _dollar(self, parts: list[str], subs: list[list[Node]]) -> None:
        """Keep a variable or substitution as written, and parse the commands a `$(...)` runs."""
        text = self.text
        start = self.pos
        if text.startswith("$((", start):
            self.pos = _closing_paren(text, start + 1)
        elif text.startswith("$(", start):
            self.pos += 2
            subs.append(self._nested())
        elif text.startswith("${", start):
            end = text.find("}", start)
            self.pos = len(text) if end == -1 else end + 1
        else:
            self.pos += 1
        parts.append(text[start : self.pos])

    def _backtick(self, parts: list[str], subs: list[list[Node]]) -> None:
        text = self.text
        start = self.pos
        end = start + 1
        while end < len(text) and text[end] != "`":
            end += 2 if text[end] == "\\" else 1
        if self.depth >= MAX_DEPTH:
            raise ValueError("command is nested too deeply")
        subs.append(_Parser(text[start + 1 : end].replace("\\`", "`"), self.depth + 1).script())
        self.pos = end + 1
        parts.append(text[start : self.pos])


def _name(text: str) -> str:
    return text.rsplit("/", 1)[-1].removesuffix(".exe")


def _argv(words: list[Word]) -> list[Word]:
    """Words from the command name on, after assignments, keywords, and prefix commands."""
    index = 0
    while index < len(words):
        text = words[index].text
        if ASSIGNMENT.match(text) or text in KEYWORDS:
            index += 1
            continue
        name = _name(text)
        if name not in PREFIX_COMMANDS:
            break
        if name == "command" and index + 1 < len(words) and words[index + 1].text in ("-v", "-V"):
            return []
        value_options, arguments = PREFIX_COMMANDS[name]
        index += 1
        while index < len(words) and words[index].text.startswith("-"):
            index += 2 if words[index].text in value_options else 1
        index += arguments
    return words[index:]


def _options(args: list[Word], value_flags: frozenset[str], switches: str = "") -> Iterator[tuple[str | None, Word]]:
    """Yield `(flag, value)` for each option, and `(None, word)` for each other argument."""
    index = 0
    while index < len(args):
        word = args[index]
        text = word.text
        index += 1
        if len(text) < 2 or not text.startswith("-"):
            yield None, word
            continue
        if text.startswith("--"):
            flag, equals, attached = text.partition("=")
            has_value = bool(equals)
        else:
            letter = 1
            while letter < len(text) - 1 and text[letter] in switches:
                letter += 1
            flag = f"-{text[letter]}"
            has_value = len(text) > letter + 1
            attached = text[letter + 1 :].removeprefix("=")
        if flag not in value_flags:
            yield flag, Word("")
        elif has_value:
            yield flag, Word(attached, word.subs)
        elif index < len(args):
            yield flag, args[index]
            index += 1


def _api_arguments(args: list[Word]) -> Iterator[tuple[bool, Word]]:
    """File and text arguments of a `gh api` or `glab api` call that writes."""
    options = list(_options(args, API_FLAGS, "i"))
    positionals = [word.text for flag, word in options if flag is None]
    endpoint = positionals[1].strip("/") if len(positionals) > 1 else ""
    methods = [word.text.upper() for flag, word in options if flag in ("-X", "--method")]
    sends = any(flag in FIELD_FLAGS | RAW_FIELD_FLAGS or flag == "--input" for flag, _ in options)
    method = methods[-1] if methods else ("POST" if sends else "GET")
    if method in ("GET", "HEAD") or RELEASES.match(endpoint):
        return
    if endpoint.rsplit("/", 1)[-1] == "graphql" and not any(THREAD_MUTATION in word.text for word in args):
        return
    for flag, word in options:
        if flag == "--input":
            yield True, word
        elif flag in FIELD_FLAGS | RAW_FIELD_FLAGS:
            value = word.text.partition("=")[2]
            if flag in FIELD_FLAGS and value.startswith("@"):
                yield True, Word(value[1:], word.subs)
            else:
                yield False, word


def _posted_arguments(tool: str, args: list[Word]) -> Iterator[tuple[bool, Word]]:
    """Yield `(is_file, word)` for each argument of a `gh` or `glab` write that can carry posted text."""
    positionals = [word.text for flag, word in _options(args, REPO_FLAGS) if flag is None]
    if positionals[:1] == ["api"]:
        yield from _api_arguments(args)
        return
    if len(positionals) < 2:
        return
    group, action = positionals[:2]
    if tool == "gh":
        if group in ("issue", "pr") and action in ("close", "reopen"):
            # Only here does `-c` take a value: the closing comment.
            for flag, word in _options(args, GH_COMMENT_FLAGS | REPO_FLAGS):
                if flag in GH_COMMENT_FLAGS:
                    yield False, word
            return
        if group not in ("issue", "pr") or action not in GH_ACTIONS:
            return
        file_flags, text_flags, switches = GH_FILE_FLAGS, GH_TEXT_FLAGS, "dfweacrms"
    else:
        if group not in ("issue", "mr") or action not in GLAB_ACTIONS:
            return
        file_flags, text_flags, switches = GLAB_FILE_FLAGS, GLAB_TEXT_FLAGS, "y"
        if action in ("merge", "accept"):
            # Here `-d` removes the source branch and takes no value.
            text_flags = text_flags - {"-d"}
    for flag, word in _options(args, file_flags | text_flags | REPO_FLAGS, switches):
        if flag in file_flags:
            yield True, word
        elif flag in text_flags:
            yield False, word


def _paths(words: list[Word]) -> Iterator[str]:
    """Redirect targets that name a file; a process substitution is read through its own commands."""
    return (word.text for word in words if not word.text.startswith("<("))


def _cat_sources(script: list[Node]) -> Iterator[str]:
    """Files that `cat` or `$(< file)` read anywhere in a script."""
    for node in script:
        if isinstance(node, Group):
            yield from _cat_sources(node.script)
            continue
        argv = _argv(node.words)
        is_cat = bool(argv) and _name(argv[0].text) == "cat"
        if is_cat:
            yield from (word.text for word in argv[1:] if not word.text.startswith(("-", "<(")))
        if is_cat or not argv:
            yield from _paths(node.stdin)
        for word in (*node.words, *node.stdin, *node.here):
            for sub in word.subs:
                yield from _cat_sources(sub)


def _stdin_sources(command: Command, inherited: Node | None) -> Iterator[str]:
    """Files whose text reaches the standard input of a command; a heredoc names none."""
    if command.stdin or command.here or command.heredoc:
        yield from _paths(command.stdin)
        for word in (*command.stdin, *command.here):
            for sub in word.subs:
                yield from _cat_sources(sub)
        return
    node = command.source or inherited
    while node is not None:
        yield from _cat_sources([node])
        yield from _paths(node.stdin)
        for word in (*node.stdin, *node.here):
            for sub in word.subs:
                yield from _cat_sources(sub)
        node = node.source


def _sources(is_file: bool, word: Word, command: Command, inherited: Node | None) -> Iterator[str]:
    if is_file and word.text in STDIN:
        yield from _stdin_sources(command, inherited)
    elif is_file and not word.text.startswith("<("):
        yield word.text
    else:
        for sub in word.subs:
            yield from _cat_sources(sub)


def _resolve(path: str, cwd: str) -> str:
    """Normalize a path; one that starts with a variable or `~` is never joined to `cwd`."""
    if WINDOWS_PATH.match(path) or WINDOWS_PATH.match(cwd):
        path, cwd = path.replace("\\", "/"), cwd.replace("\\", "/")
    if cwd and not path.startswith(("/", "$", "~", "`")) and not re.match(r"[A-Za-z]:/", path):
        path = posixpath.join(cwd, path)
    return posixpath.normpath(path)


def in_new_folder(path: str, cwd: str) -> bool:
    """True when a parent folder of the path has the name of a `mktemp -d` folder."""
    return any(NEW_FOLDER.fullmatch(part) for part in _resolve(path, cwd).split("/")[:-1])


def _changed_directory(args: list[Word], cwd: str) -> str:
    targets = [word.text for word in args if word.text not in ("-L", "-P", "-e", "-@", "--")]
    if not targets:
        return "~"
    return "$OLDPWD" if targets[0] == "-" else _resolve(targets[0], cwd)


def _shell_script(args: list[Word]) -> str | None:
    """The script of `bash -c`, `sh -c`, or `zsh -c`; None when there is none."""
    has_command_flag = False
    index = 0
    while index < len(args):
        text = args[index].text
        if len(text) < 2 or not text.startswith(("-", "+")):
            return text if has_command_flag else None
        if not text.startswith("--"):
            has_command_flag = has_command_flag or "c" in text
            if text[-1] in "oO":
                index += 1
        index += 1
    return None


def _outside_path(script: list[Node], cwd: str, inherited: Node | None = None) -> tuple[str, str] | None:
    """First posted file outside a new folder, as `(written path, resolved path)`."""
    for node in script:
        found = None
        if isinstance(node, Group):
            for word in (*node.stdin, *node.here):
                for sub in word.subs:
                    found = found or _outside_path(sub, cwd)
            source = node.source or inherited
            if node.stdin or node.here or node.heredoc:
                source = Command(stdin=node.stdin, here=node.here, heredoc=node.heredoc, source=source)
            found = found or _outside_path(node.script, cwd, source)
        else:
            for word in (*node.words, *node.stdin, *node.here):
                for sub in word.subs:
                    found = found or _outside_path(sub, cwd)
            argv = _argv(node.words)
            name = _name(argv[0].text) if argv else ""
            if found:
                return found
            if name in ("cd", "pushd"):
                cwd = _changed_directory(argv[1:], cwd)
            elif name == "popd":
                cwd = "$OLDPWD"
            elif name in ("bash", "sh", "zsh", "eval"):
                inner = " ".join(word.text for word in argv[1:]) if name == "eval" else _shell_script(argv[1:])
                if inner is not None:
                    found = _outside_path(_Parser(inner).script(), cwd, node.source or inherited)
            elif name in ("gh", "glab"):
                for is_file, word in _posted_arguments(name, argv[1:]):
                    for path in _sources(is_file, word, node, inherited):
                        if not in_new_folder(path, cwd):
                            return path, _resolve(path, cwd)
        if found:
            return found
    return None


def _message(path: str, resolved: str) -> str:
    base = path.rstrip("/").rsplit("/", 1)[-1]
    # Control, surrogate, and line separator characters would break the one-line message.
    name = "".join(c for c in base if unicodedata.category(c)[0] != "C" and c not in "\u2028\u2029")[:100]
    hint = " Use the literal path, not a variable." if any(c in path + resolved for c in "$`") else ""
    return (
        f"{PREFIX} {name or 'the file'} is not in a new mktemp folder, so it may hold text from an earlier run. "
        f"{RECOVERY}{hint}"
    )


def violation(command: str, cwd: str) -> str | None:
    """Return the block message for a Bash command, or None when it may run."""
    found = _outside_path(_Parser(command).script(), cwd)
    return _message(*found) if found else None


def may_post_a_file(command: str) -> bool:
    """True when the raw text names `gh` or `glab` and a flag that reads a file."""
    return TOOL_NAME.search(command) is not None and FILE_FLAG.search(command) is not None


def _event(text: str) -> tuple[str, str] | None:
    """`(command, cwd)` of a Bash hook event; None when the input is unreadable or not a Bash command."""
    try:
        event = json.loads(text)
    except (ValueError, RecursionError):
        return None
    if not isinstance(event, dict) or event.get("tool_name", "Bash") != "Bash":
        return None
    tool_input = event.get("tool_input")
    command = tool_input.get("command") if isinstance(tool_input, dict) else None
    cwd = event.get("cwd")
    return (command, cwd if isinstance(cwd, str) else "") if isinstance(command, str) else None


def _read_stdin() -> str:
    return sys.stdin.buffer.read().decode("utf-8")


def _stderr(text: str) -> None:
    sys.stderr.write(text)


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    read_stdin: Callable[[], str] = _read_stdin
    stderr: Callable[[str], None] = _stderr


def _block(deps: Deps, message: str) -> int:
    # The exit code alone blocks the command, so a failed write must not change it.
    with contextlib.suppress(OSError, ValueError):
        deps.stderr(f"{message}\n")
    return 2


def main(deps: Deps | None = None) -> int:
    """Return the exit code: 2 when the command must not run, else 0."""
    d = deps or Deps()
    event = _event(d.read_stdin())
    message = violation(*event) if event else None
    return _block(d, message) if message else 0


def entry(deps: Deps | None = None) -> int:
    """Error boundary: after an unexpected error, block only a command that may post a file."""
    d = deps or Deps()
    read: list[str] = []

    def read_stdin() -> str:
        read.append(d.read_stdin())
        return read[-1]

    try:
        return main(replace(d, read_stdin=read_stdin))
    except Exception as error:
        event = _event(read[-1]) if read else None
        if not event or not may_post_a_file(event[0]):
            return 0
        reason = f"the command could not be checked ({type(error).__name__}), so its file may be from an earlier run"
        return _block(d, f"{PREFIX} {reason}. {RECOVERY}")


if __name__ == "__main__":
    sys.exit(entry())
