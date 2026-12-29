#!/usr/bin/env python3
"""Saved open items: list, add, and close checklist items in `<root>/.claude/open/*.md`.

CLI: `open_items.py list <root>` | `add <root> --items <file>` | `close <root> <key>...`. JSON on stdout.
`--items` is a JSON list of `{title, where, impact, fix}` in a file inside the OS temp directory.
Exit 0 = done, 1 = refused (`unsafe-path`, `bad-root`, `bad-items`) or an unexpected error, 2 = bad arguments.
An item's key is 12 hex chars of SHA-256 over its normalized title and paths, so one item is never saved twice.
"""

from __future__ import annotations

import argparse
import contextlib
import errno
import hashlib
import json
import os
import re
import sys
import tempfile
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import PurePath
from typing import Any, NoReturn

LABEL = "open-items"
USAGE = "usage: open_items.py list <root> | add <root> --items <file> | close <root> <key>..."
# The folder below the root, as the `/`-separated prefix of every reported file.
FOLDER = ".claude/open"
ITEM = re.compile(r"- \[([ xX])\] (.*)")
FIELD = re.compile(r"\s+[-*] (Where|Impact|Fix):(.*)")
# A bullet or numbered marker, which covers a nested checkbox.
LIST_ITEM = re.compile(r"(?:[-*+]|\d+[.)])(?:\s|\Z)")
OPEN_BOX = re.compile(r"^[ \t]*- \[ \]", re.MULTILINE)
# `:12`, `:12:3`, or `:12-20` at the end of a path.
LINE_SUFFIX = re.compile(r":\d+(?:[:-]\d+)?\Z")
KEY = re.compile(r"[0-9a-f]{12}")
UNKNOWN = "unknown"


class RefusalError(Exception):
    """An expected refusal; `main` reports it as JSON and returns 1."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _error(line: str) -> None:
    print(line, file=sys.stderr)


def _realpath(path: str) -> str:
    # Unlike `Path.resolve` on 3.12, this raises OSError (ELOOP) for a symlink loop.
    return os.path.realpath(path, strict=True)


def _makedirs(path: str) -> None:
    os.makedirs(path, exist_ok=True)


# `surrogateescape` and `newline=""` keep every byte of a file that is edited in place.
def _read_file(path: str) -> str:
    with open(path, encoding="utf-8", errors="surrogateescape", newline="") as handle:
        return handle.read()


def _write_file(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8", errors="surrogateescape", newline="") as handle:
        handle.write(text)


def _create_file(path: str, text: str) -> None:
    with open(path, "x", encoding="utf-8", newline="") as handle:
        handle.write(text)


def _tmpdirs() -> list[str]:
    return [tempfile.gettempdir(), os.path.join(os.sep, "tmp")]


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests. `realpath` raises FileNotFoundError for a missing path."""

    log: Callable[[str], None] = print
    error: Callable[[str], None] = _error
    realpath: Callable[[str], str] = _realpath
    is_symlink: Callable[[str], bool] = os.path.islink
    lexists: Callable[[str], bool] = os.path.lexists
    is_dir: Callable[[str], bool] = os.path.isdir
    is_file: Callable[[str], bool] = os.path.isfile
    listdir: Callable[[str], list[str]] = os.listdir
    makedirs: Callable[[str], None] = _makedirs
    read_file: Callable[[str], str] = _read_file
    write_file: Callable[[str, str], None] = _write_file
    create_file: Callable[[str, str], None] = _create_file
    remove: Callable[[str], None] = os.remove
    now: Callable[[], datetime] = datetime.now
    tmpdirs: Callable[[], list[str]] = _tmpdirs


def normalize_title(title: str) -> str:
    """The comparison form of a title: NFKC, casefold, no `**` or backticks, one space, no end punctuation."""
    text = unicodedata.normalize("NFKC", title).casefold().replace("**", "").replace("`", "")
    return " ".join(text.split()).rstrip(".!?:; ")


def normalize_path(path: str) -> str:
    """A path without a leading `./` or a trailing line or range suffix."""
    return LINE_SUFFIX.sub("", path.strip().removeprefix("./"))


def item_key(title: str, where: Sequence[str]) -> str:
    """The identity of an item: its normalized title plus its sorted, de-duplicated paths."""
    paths = sorted({normalize_path(path) for path in where} - {""})
    text = "\n".join([normalize_title(title), *paths])
    return hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()[:12]


def _parse_where(value: str) -> list[str]:
    if value.casefold().startswith(UNKNOWN):
        return []
    spans = re.findall(r"`([^`]*)`", value) or value.split(",")
    return [span.strip() for span in spans if span.strip()]


def _unbold(title: str) -> str:
    """The title without a `**` pair around all of it, only when no bold marker is inside."""
    # A title that starts and ends with a `**/…/**` glob is not a bold pair.
    glob = title.startswith("**/") and title.endswith("/**")
    wrapped = len(title) >= 4 and title.startswith("**") and title.endswith("**")
    # A `**` that touches a `/` is part of a glob; any other one is a bold marker.
    bold_inside = re.search(r"(?<!/)\*\*(?!/)", title[2:-2])
    return title[2:-2] if wrapped and not glob and not bold_inside else title


def parse_items(text: str) -> list[dict[str, Any]]:
    """Items of one file: a top-level checkbox line plus the indented lines that follow it.

    A plain indented line continues the field above it; a list item or a blank line ends that field.
    """
    items: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    name, value = "", ""
    for number, raw in enumerate(text.removeprefix("\ufeff").split("\n"), start=1):
        line = raw.rstrip("\r")
        stripped = line.strip()
        start = ITEM.fullmatch(line)
        if start:
            text_part = start[2].strip()
            # `render_file` writes `**{title}.**`, so exactly that pair and period go, whatever is inside.
            if text_part.startswith("**") and text_part.endswith(".**"):
                title = text_part[2:-3].strip()
            else:
                title = _unbold(text_part.removesuffix(".")).strip().removesuffix(".")
            current = {"line": number, "ticked": start[1] != " ", "title": title, "where": [], "impact": "", "fix": ""}
            items.append(current)
            name = ""
            continue
        if not line.startswith((" ", "\t")):
            current = None
        if current is None:
            continue
        if field := FIELD.fullmatch(line):
            name, value = field[1].lower(), field[2].strip()
        elif not stripped or LIST_ITEM.match(stripped):
            name = ""
        elif name:
            value = f"{value} {stripped}".lstrip()
        if name:
            current[name] = _parse_where(value) if name == "where" else value
    return items


def _one_line(value: str) -> str:
    # A lone surrogate cannot be written as UTF-8, and a newline could add a checkbox line.
    return " ".join(value.encode("utf-8", "replace").decode("utf-8").split())


def clean_items(data: object) -> list[dict[str, Any]]:
    """Validate the input list and make each field one line; any bad item rejects the whole list."""
    if not isinstance(data, list):
        raise RefusalError("bad-items", "the items file must hold a JSON list")
    cleaned = []
    for number, entry in enumerate(data, start=1):
        fields = entry if isinstance(entry, dict) else {}
        title, where, impact, fix = (fields.get(name) for name in ("title", "where", "impact", "fix"))
        if not (
            all(isinstance(value, str) for value in (title, impact, fix))
            and isinstance(where, list)
            and all(isinstance(value, str) for value in where)
        ):
            raise RefusalError("bad-items", f"item {number} needs title, impact, fix strings and a where string list")
        title = _unbold(_one_line(title).rstrip(". ")).strip().rstrip(". ")
        if not normalize_title(title):
            raise RefusalError("bad-items", f"item {number} has an empty title")
        paths = [_one_line(path.replace("`", "")) for path in where]
        cleaned.append(
            {
                "title": title,
                "where": [path for path in paths if path and path.casefold() != UNKNOWN],
                "impact": _one_line(impact) or UNKNOWN,
                "fix": _one_line(fix) or UNKNOWN,
            }
        )
    return cleaned


def render_file(items: Sequence[dict[str, Any]]) -> str:
    """The text of a new checklist file, every item unticked."""
    blocks = []
    for item in items:
        where = ", ".join(f"`{path}`" for path in item["where"]) or UNKNOWN
        blocks.append(
            f"- [ ] **{item['title']}.**\n  - Where: {where}\n  - Impact: {item['impact']}\n  - Fix: {item['fix']}\n"
        )
    # The folder's `.gitignore` does not stop markdownlint or Prettier, so the file opts out of both.
    return (
        "# Open items\n\n<!-- markdownlint-disable-file -->\n<!-- prettier-ignore-start -->\n\n"
        + "".join(blocks)
        + "\n<!-- prettier-ignore-end -->\n"
    )


def set_mark(text: str, line: int, mark: str) -> str:
    """Replace the checkbox character of the item on the 1-based `line`; every other character stays."""
    lines = text.split("\n")
    target = lines[line - 1] if 0 < line <= len(lines) else ""
    bom = "\ufeff" if line == 1 and target.startswith("\ufeff") else ""
    rest = target.removeprefix(bom)
    if not ITEM.match(rest):
        raise ValueError(f"no item on line {line}")
    lines[line - 1] = f"{bom}{rest[:3]}{mark}{rest[4:]}"
    return "\n".join(lines)


def _inside(path: str, base: str) -> bool:
    """True when `path` sits below `base`; both are already resolved."""
    try:
        relative = PurePath(path).relative_to(base)
    except ValueError:
        return False
    return str(relative) != "."


def _resolve(d: Deps, path: str) -> str | None:
    try:
        return d.realpath(path)
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError as err:
        if err.errno != errno.ELOOP:
            raise
        return None


def _open_folder(d: Deps, root: str) -> str:
    """The folder path; it may be missing, but it never leads outside the resolved root."""
    base = _resolve(d, root)
    if base is None or not d.is_dir(base):
        raise RefusalError("bad-root", "the root is not a directory")
    claude = os.path.join(root, ".claude")
    folder = os.path.join(claude, "open")
    if d.is_symlink(folder):
        raise RefusalError("unsafe-path", f"{FOLDER} is a symlink")
    for path, name in ((claude, ".claude"), (folder, FOLDER)):
        if not d.lexists(path):
            break
        real = _resolve(d, path)
        if real is None or not _inside(real, base):
            raise RefusalError("unsafe-path", f"{name} resolves outside the root")
        if not d.is_dir(path):
            raise RefusalError("unsafe-path", f"{name} is not a directory")
    return folder


def _load(d: Deps, folder: str) -> list[tuple[str, str, list[dict[str, Any]]]]:
    """`(file name, text, items)` of each regular, non-symlinked `*.md` file, by name."""
    if not d.is_dir(folder):
        return []
    loaded = []
    for name in sorted(d.listdir(folder)):
        path = os.path.join(folder, name)
        if not name.endswith(".md") or d.is_symlink(path) or not d.is_file(path):
            continue
        text = d.read_file(path)
        items = parse_items(text)
        for item in items:
            item["key"] = item_key(item["title"], item["where"])
        loaded.append((name, text, items))
    return loaded


def _list(d: Deps, root: str) -> dict[str, Any]:
    order = ("key", "file", "line", "ticked", "title", "where", "impact", "fix")
    found = [
        {field: f"{FOLDER}/{name}" if field == "file" else item[field] for field in order}
        for name, _text, items in _load(d, _open_folder(d, root))
        for item in items
    ]
    return {"ok": True, "items": found}


def _read_items(d: Deps, path: str) -> list[dict[str, Any]]:
    real = _resolve(d, path)
    bases = [base for base in (_resolve(d, directory) for directory in d.tmpdirs()) if base is not None]
    if real is None or not any(_inside(real, base) for base in bases) or not d.is_file(real):
        raise RefusalError("bad-items", "--items must be a file inside the temp directory")
    try:
        data = json.loads(d.read_file(real))
    except json.JSONDecodeError as err:
        raise RefusalError("bad-items", "the items file is not valid JSON") from err
    return clean_items(data)


def _write_new(d: Deps, folder: str, items: Sequence[dict[str, Any]]) -> str:
    """Create the next free timestamped file and the folder's `.gitignore`; return the file's relative path."""
    d.makedirs(folder)
    with contextlib.suppress(FileExistsError):
        d.create_file(os.path.join(folder, ".gitignore"), "*\n")
    moment = d.now()
    while True:
        name = f"{moment:%Y%m%d%H%M%S}.md"
        try:
            d.create_file(os.path.join(folder, name), render_file(items))
        except FileExistsError:
            moment += timedelta(seconds=1)
            continue
        return f"{FOLDER}/{name}"


def _add(d: Deps, root: str, items_path: str) -> dict[str, Any]:
    incoming = _read_items(d, items_path)
    folder = _open_folder(d, root)
    saved: dict[str, list[tuple[str, dict[str, Any]]]] = {}
    texts: dict[str, str] = {}
    for name, text, items in _load(d, folder):
        texts[name] = text
        for item in items:
            saved.setdefault(item["key"], []).append((name, item))

    new: dict[str, dict[str, Any]] = {}
    skipped: list[dict[str, str]] = []
    reopened: list[dict[str, str]] = []
    edited: set[str] = set()
    seen: set[str] = set()
    for item in incoming:
        key = item_key(item["title"], item["where"])
        if key in seen:
            # A new item also keeps the lines that a later item with the same key names.
            if key in new:
                new[key]["where"] = list(dict.fromkeys([*new[key]["where"], *item["where"]]))
            continue
        seen.add(key)
        if key not in saved:
            new[key] = item
            continue
        unticked = next((hit for hit in saved[key] if not hit[1]["ticked"]), None)
        name, hit = unticked or saved[key][0]
        entry = {"key": key, "title": item["title"], "file": f"{FOLDER}/{name}"}
        if unticked:
            skipped.append(entry)
        else:
            texts[name] = set_mark(texts[name], hit["line"], " ")
            edited.add(name)
            reopened.append(entry)

    for name in sorted(edited):
        d.write_file(os.path.join(folder, name), texts[name])
    return {
        "ok": True,
        "file": _write_new(d, folder, list(new.values())) if new else None,
        "added": [{"key": key, "title": item["title"]} for key, item in new.items()],
        "skipped": skipped,
        "reopened": reopened,
    }


def _close(d: Deps, root: str, keys: Sequence[str]) -> dict[str, Any]:
    wanted = dict.fromkeys(keys)
    folder = _open_folder(d, root)
    found: set[str] = set()
    ticked: list[dict[str, str]] = []
    deleted: list[str] = []
    for name, text, items in _load(d, folder):
        hits = [item for item in items if item["key"] in wanted]
        if not hits:
            continue
        found.update(item["key"] for item in hits)
        changed = text
        for item in hits:
            if not item["ticked"]:
                changed = set_mark(changed, item["line"], "x")
                ticked.append({"key": item["key"], "file": f"{FOLDER}/{name}"})
        path = os.path.join(folder, name)
        if not OPEN_BOX.search(changed.removeprefix("\ufeff")):
            d.remove(path)
            deleted.append(f"{FOLDER}/{name}")
        elif changed != text:
            d.write_file(path, changed)
    return {"ok": True, "ticked": ticked, "deleted": deleted, "missing": [key for key in wanted if key not in found]}


class _UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise _UsageError(message)


def _key(value: str) -> str:
    if not KEY.fullmatch(value):
        raise argparse.ArgumentTypeError("a key is 12 hex characters")
    return value


def _root(value: str) -> str:
    if not value:
        raise argparse.ArgumentTypeError("the root is empty")
    return value


def _parser() -> argparse.ArgumentParser:
    parser = _Parser(prog=LABEL, add_help=False, allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("list", "add", "close"):
        command = commands.add_parser(name, add_help=False, allow_abbrev=False)
        command.add_argument("root", type=_root)
        if name == "add":
            command.add_argument("--items", required=True)
        if name == "close":
            command.add_argument("keys", nargs="+", type=_key)
    return parser


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or Deps()
    try:
        args = _parser().parse_args(argv)
    except _UsageError:
        d.error(USAGE)
        return 2
    code = 0
    try:
        if args.command == "list":
            result = _list(d, args.root)
        elif args.command == "add":
            result = _add(d, args.root, args.items)
        else:
            result = _close(d, args.root, args.keys)
    except RefusalError as err:
        result, code = {"ok": False, "code": err.code, "message": str(err)}, 1
    d.log(json.dumps(result, separators=(",", ":")))
    return code


def entry() -> int:
    """Error boundary: an unexpected error prints one stderr line and exits 1."""
    try:
        return main(sys.argv[1:])
    except Exception as err:
        print(f"{LABEL}: {str(err).splitlines()[0][:300] if str(err) else type(err).__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(entry())
