#!/usr/bin/env python3
"""Saved open items: list, add, close, and migrate checklist items in `<config>/projects/<project>/open/*.md`.

`<config>` is `CLAUDE_CONFIG_DIR`, else `~/.claude`. `<project>` is named after the main checkout of the repository at
`<root>`, so all its worktrees share one folder. Exception: the linked worktrees of a submodule, or of a repository
made with `--separate-git-dir`, share a folder of their own, apart from the main checkout's.
A file whose first line marks another project directory is ignored.

CLI: `open_items.py list <root>` | `add <root> --items <file>` | `close <root> <key>...` | `migrate <root>`.
JSON on stdout; every reported `file` is an absolute path.
`--items` is a JSON list of `{title, where, impact, fix}` in a file inside the OS temp directory.
`migrate` moves the checklists of the legacy folder `<root>/.claude/open/` into the project's folder
and lists the ones that stay, because they name another project or could not be moved, as `left`.
Exit 0 = done, 1 = refused (`unsafe-path`, `bad-root`, `bad-config`, `bad-items`, `no-access`) or an unexpected
error, 2 = bad arguments.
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
import stat
import sys
import tempfile
import unicodedata
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import PurePath
from typing import Any, NoReturn

LABEL = "open-items"
USAGE = "usage: open_items.py list <root> | add <root> --items <file> | close <root> <key>... | migrate <root>"
ITEM = re.compile(r"- \[([ xX])\] (.*)")
FIELD = re.compile(r"\s+[-*] (Where|Impact|Fix):(.*)")
# A bullet or numbered marker, which covers a nested checkbox.
LIST_ITEM = re.compile(r"(?:[-*+]|\d+[.)])(?:\s|\Z)")
OPEN_BOX = re.compile(r"^[ \t]*- \[ \]", re.MULTILINE)
# `:12`, `:12:3`, or `:12-20` at the end of a path.
LINE_SUFFIX = re.compile(r":\d+(?:[:-]\d+)?\Z")
KEY = re.compile(r"[0-9a-f]{12}")
UNKNOWN = "unknown"
# The first line of a new file: two paths can give one `<project>` name, so the file names its own project directory.
MARKER = re.compile(r"<!-- project: (.+) -->")
# The one line of a worktree's `.git` file.
GITDIR = "gitdir: "
# Claude Code's own limits for a folder name: a fixed name from the environment, and the cut of a long path.
NAME_OVERRIDE = re.compile(r"[A-Za-z0-9_-]{1,64}")
MAX_NAME = 200
# A sandbox, a permission rule, or a read-only disk blocks the path.
NO_ACCESS = (errno.EACCES, errno.EPERM, errno.EROFS)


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


# `surrogateescape` and `newline=""` keep every byte of a file that is edited in place or moved.
def _read_file(path: str) -> str:
    with open(path, encoding="utf-8", errors="surrogateescape", newline="") as handle:
        return handle.read()


def _write_file(path: str, text: str) -> None:
    """Replace the content of an existing file in one step, so a failed write leaves the old content."""
    # A replace ignores a read-only file, so this open keeps the refusal of one.
    with open(path, "r+b") as handle:
        mode = stat.S_IMODE(os.fstat(handle.fileno()).st_mode)
    # Same folder, because a replace cannot cross disks; without `.md`, a leftover is never read as a checklist.
    descriptor, temporary = tempfile.mkstemp(prefix=".open-items-", suffix=".tmp", dir=os.path.dirname(path))
    try:
        with open(descriptor, "w", encoding="utf-8", errors="surrogateescape", newline="") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.remove(temporary)


def _create_file(path: str, text: str) -> None:
    with open(path, "x", encoding="utf-8", errors="surrogateescape", newline="") as handle:
        handle.write(text)


def _home() -> str:
    # Unlike `Path.home`, this never raises: an unknown home stays `~`, which `_config_dir` refuses.
    return os.path.expanduser("~")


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
    rmdir: Callable[[str], None] = os.rmdir
    env: Mapping[str, str] = field(default_factory=lambda: os.environ)
    home: Callable[[], str] = _home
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
        if label := FIELD.fullmatch(line):
            name, value = label[1].lower(), label[2].strip()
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


def render_file(items: Sequence[dict[str, Any]], project: str) -> str:
    """The text of a new checklist file of the project directory `project`, every item unticked."""
    blocks = []
    for item in items:
        where = ", ".join(f"`{path}`" for path in item["where"]) or UNKNOWN
        blocks.append(
            f"- [ ] **{item['title']}.**\n  - Where: {where}\n  - Impact: {item['impact']}\n  - Fix: {item['fix']}\n"
        )
    return mark_project("# Open items\n\n" + "".join(blocks), project)


def _marker_of(text: str) -> str | None:
    """The project directory that the first line names, or None without a marker."""
    marker = MARKER.fullmatch(text.removeprefix("\ufeff").split("\n", 1)[0].rstrip("\r"))
    return marker[1] if marker else None


def mark_project(text: str, project: str) -> str:
    """The text with a project marker line in front, after a byte order mark; an existing marker stays."""
    if _marker_of(text) is not None:
        return text
    body = text.removeprefix("\ufeff")
    return f"{text[: len(text) - len(body)]}<!-- project: {project} -->\n\n{body}"


def project_name(project: str, env: Mapping[str, str]) -> str:
    """The folder name of a project directory below `<config>/projects`, as Claude Code builds it."""
    override = env.get("CLAUDE_CODE_PROJECT_DIR_NAME", "")
    if env.get("CLAUDE_CONFIG_DIR") and NAME_OVERRIDE.fullmatch(override):
        return override
    name = re.sub(r"[^A-Za-z0-9]", "-", project)
    if len(name) <= MAX_NAME:
        return name
    # Claude Code appends its own undocumented hash, so for a long path this folder sits beside its folder.
    return f"{name[:MAX_NAME]}-{hashlib.sha256(project.encode('utf-8', 'surrogateescape')).hexdigest()[:12]}"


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


def _root_dir(d: Deps, root: str) -> str:
    base = _resolve(d, root)
    if base is None or not d.is_dir(base):
        raise RefusalError("bad-root", "the root is not a directory")
    return base


def _git_path(d: Deps, folder: str, name: str, prefix: str = "") -> str | None:
    """The resolved path that the one-line git file `name` in `folder` holds, relative to `folder`; else None."""
    path = os.path.join(folder, name)
    if not d.is_file(path):
        return None
    line = d.read_file(path).rstrip("\r\n")
    value = line.removeprefix(prefix)
    if not line.startswith(prefix) or not value or re.search(r"[\0\r\n]", value):
        return None
    try:
        return _resolve(d, os.path.join(folder, value))
    except OSError as err:
        if err.errno != errno.ENAMETOOLONG:
            raise
        return None


def _project_dir(d: Deps, base: str) -> str:
    """The main checkout of the worktree at the resolved root `base`, or `base` itself for anything else."""
    # A link to another worktree's `.git` file would pass the back-link check below.
    if d.is_symlink(os.path.join(base, ".git")):
        return base
    git_dir = _git_path(d, base, ".git", GITDIR)
    if git_dir is None:
        return base
    common = _git_path(d, git_dir, "commondir")
    back = _git_path(d, git_dir, "gitdir")
    link = _resolve(d, os.path.join(base, ".git"))
    if common is None or back is None or link is None or os.path.normcase(back) != os.path.normcase(link):
        return base
    # Git keeps each worktree's directory here, so a planted `.git` cannot name another project's common directory.
    worktrees = os.path.join(common, "worktrees")
    if not d.is_dir(common) or os.path.normcase(os.path.dirname(git_dir)) != os.path.normcase(worktrees):
        return base
    return os.path.dirname(common) if os.path.basename(common) == ".git" else common


def _config_dir(d: Deps) -> str:
    config = d.env.get("CLAUDE_CONFIG_DIR") or os.path.join(d.home(), ".claude")
    if not os.path.isabs(config):
        raise RefusalError("bad-config", "the Claude config directory is not an absolute path")
    # `PurePath` gives the platform separator and, unlike `normpath`, keeps `..` after a symlink.
    return str(PurePath(config))


def _checked_dir(d: Deps, path: str, base: str | None = None) -> str | None:
    """The resolved directory at `path`, or None when missing; refuse a non-directory or one outside `base`."""
    real = _resolve(d, path)
    if real is None and not d.lexists(path):
        return None
    if real is None and not d.is_symlink(path):
        # Another run created it after the first resolve.
        real = _resolve(d, path)
    if real is None or (base is not None and not _inside(real, base)):
        raise RefusalError("unsafe-path", f"{path} resolves outside {base}" if base else f"{path} is a broken link")
    if not d.is_dir(real):
        if not d.lexists(real):
            # Another run removed it after the resolve.
            return None
        raise RefusalError("unsafe-path", f"{path} is not a directory")
    return real


def _checked_open(d: Deps, parent: str, base: str | None) -> str:
    """The `open` folder below `parent`; it may be missing, but it is no symlink and never leads outside `base`."""
    folder = os.path.join(parent, "open")
    if d.is_symlink(folder):
        raise RefusalError("unsafe-path", f"{folder} is a symlink")
    if base is not None and _checked_dir(d, parent, base) is not None:
        _checked_dir(d, folder, base)
    return folder


def _open_folder(d: Deps, root: str) -> tuple[str, str]:
    """`(items folder, project directory)`; the folder may be missing."""
    project = _project_dir(d, _root_dir(d, root))
    if re.search(r"[\r\n]", project):
        raise RefusalError("bad-root", "the project path holds a line break")
    config = _config_dir(d)
    projects = os.path.join(config, "projects")
    # Both may be symlinks, because users keep them in a dotfiles folder.
    base = _checked_dir(d, projects) if _checked_dir(d, config) is not None else None
    return _checked_open(d, os.path.join(projects, project_name(project, d.env)), base), project


def _is_foreign(text: str, project: str) -> bool:
    """True when the marker names another project directory."""
    owner = _marker_of(text)
    return owner is not None and os.path.normcase(owner) != os.path.normcase(project)


def _load(d: Deps, folder: str, project: str | None = None) -> list[tuple[str, str, list[dict[str, Any]]]]:
    """`(path, text, items)` of each regular, non-symlinked `*.md` file, by name.

    With `project`, a file whose marker names another project directory is left out.
    """
    if not d.is_dir(folder):
        return []
    try:
        names = sorted(d.listdir(folder))
    except FileNotFoundError:
        return []
    loaded = []
    for name in names:
        path = os.path.join(folder, name)
        if not name.endswith(".md") or d.is_symlink(path) or not d.is_file(path):
            continue
        try:
            text = d.read_file(path)
        except FileNotFoundError:
            # Another run moved or deleted it after the listing.
            continue
        if project is not None and _is_foreign(text, project):
            continue
        items = parse_items(text)
        for item in items:
            item["key"] = item_key(item["title"], item["where"])
        loaded.append((path, text, items))
    return loaded


def _list(d: Deps, root: str) -> dict[str, Any]:
    order = ("key", "file", "line", "ticked", "title", "where", "impact", "fix")
    found = [
        {name: path if name == "file" else item[name] for name in order}
        for path, _text, items in _load(d, *_open_folder(d, root))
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


def _create_new(d: Deps, folder: str, text: str, name: str | None = None) -> str:
    """Create a file called `name`, else the next free timestamp name; return its path."""
    d.makedirs(folder)
    moment = d.now()
    while True:
        path = os.path.join(folder, name or f"{moment:%Y%m%d%H%M%S}.md")
        try:
            d.create_file(path, text)
        except FileExistsError:
            if name is None:
                moment += timedelta(seconds=1)
            name = None
            continue
        return path


def _add(d: Deps, root: str, items_path: str) -> dict[str, Any]:
    incoming = _read_items(d, items_path)
    folder, project = _open_folder(d, root)
    saved: dict[str, list[tuple[str, dict[str, Any]]]] = {}
    texts: dict[str, str] = {}
    for path, text, items in _load(d, folder, project):
        texts[path] = text
        for item in items:
            saved.setdefault(item["key"], []).append((path, item))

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
        path, hit = unticked or saved[key][0]
        entry = {"key": key, "title": item["title"], "file": path}
        if unticked:
            skipped.append(entry)
        else:
            texts[path] = set_mark(texts[path], hit["line"], " ")
            edited.add(path)
            reopened.append(entry)

    for path in sorted(edited):
        d.write_file(path, texts[path])
    return {
        "ok": True,
        "file": _create_new(d, folder, render_file(list(new.values()), project)) if new else None,
        "added": [{"key": key, "title": item["title"]} for key, item in new.items()],
        "skipped": skipped,
        "reopened": reopened,
    }


def _close(d: Deps, root: str, keys: Sequence[str]) -> dict[str, Any]:
    wanted = dict.fromkeys(keys)
    found: set[str] = set()
    ticked: list[dict[str, str]] = []
    deleted: list[str] = []
    for path, text, items in _load(d, *_open_folder(d, root)):
        hits = [item for item in items if item["key"] in wanted]
        if not hits:
            continue
        found.update(item["key"] for item in hits)
        changed = text
        for item in hits:
            if not item["ticked"]:
                changed = set_mark(changed, item["line"], "x")
                ticked.append({"key": item["key"], "file": path})
        if not OPEN_BOX.search(changed.removeprefix("\ufeff")):
            d.remove(path)
            deleted.append(path)
        elif changed != text:
            d.write_file(path, changed)
    return {"ok": True, "ticked": ticked, "deleted": deleted, "missing": [key for key in wanted if key not in found]}


def _move(d: Deps, path: str, folder: str, text: str) -> str | None:
    """Move a checklist into `folder` with the content `text`; None when another run moved it first."""
    # Create before remove, so a crash can only leave a duplicate.
    new = _create_new(d, folder, text, os.path.basename(path))
    try:
        d.remove(path)
    except OSError as err:
        # Without this, each later run would add one more copy of a file that cannot be removed.
        d.remove(new)
        if isinstance(err, FileNotFoundError):
            return None
        raise
    return new


def _migrate(d: Deps, root: str) -> dict[str, Any]:
    base = _root_dir(d, root)
    legacy = _checked_open(d, os.path.join(base, ".claude"), base)
    if not d.is_dir(legacy):
        return {"ok": True, "moved": [], "left": []}
    folder, project = _open_folder(d, root)
    moved: list[str] = []
    left: list[str] = []
    files = [(path, text) for path, text, items in _load(d, legacy) if items]
    for index, (path, text) in enumerate(files):
        if _is_foreign(text, project):
            # It stays, because `list` would ignore it in the new folder.
            left.append(path)
            continue
        try:
            new = _move(d, path, folder, mark_project(text, project))
        except OSError as err:
            if not moved or err.errno not in NO_ACCESS:
                raise
            # Return instead of raise, so the caller still learns the new paths.
            left.extend(rest for rest, _text in files[index:])
            break
        if new is not None:
            moved.append(new)
    ignore = os.path.join(legacy, ".gitignore")
    try:
        alone = d.listdir(legacy) == [".gitignore"] and not d.is_symlink(ignore) and d.is_file(ignore)
        if alone and d.read_file(ignore) == "*\n":
            d.remove(ignore)
            d.rmdir(legacy)
    except OSError as err:
        # Another run may clean up at the same time, and a blocked cleanup loses no checklist.
        if not isinstance(err, FileNotFoundError) and err.errno not in NO_ACCESS:
            raise
    return {"ok": True, "moved": moved, "left": left}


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
    for name in ("list", "add", "close", "migrate"):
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
        elif args.command == "close":
            result = _close(d, args.root, args.keys)
        else:
            result = _migrate(d, args.root)
    except RefusalError as err:
        result, code = {"ok": False, "code": err.code, "message": str(err)}, 1
    except OSError as err:
        if err.errno not in NO_ACCESS:
            raise
        result, code = {"ok": False, "code": "no-access", "message": f"no access to {err.filename or args.root}"}, 1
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
