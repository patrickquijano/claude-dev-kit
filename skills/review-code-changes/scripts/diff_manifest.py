#!/usr/bin/env python3
"""Deterministic diff manifest for review-code-changes: scope, snapshot, delta, and verify over local git changes.

CLI: `scope --root <dir> [--scratch <dir>] [--since <sha>]`, `snapshot --root <dir> --scratch <dir> --paths <file>`,
`delta --root <dir> --scratch <dir> --paths <file> --round <n>`, `verify --root <dir> --scratch <dir> --paths <file>`.
JSON on stdout. Exit 0 = ok, 1 = error (one stderr line), 2 = unknown command.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, NamedTuple

LABEL = "diff-manifest"
GIT_TIMEOUT = 60
MAX_FILE_BYTES = 1_000_000
BATCH_FILES = 60
BATCH_LINES = 3000
SAFE_PATH = re.compile(r"[A-Za-z0-9._/@+-]+")
DIFF_FLAGS = ["--no-color", "--no-ext-diff", "--diff-algorithm=histogram", "-U3", "--src-prefix=a/", "--dst-prefix=b/"]
SECTION_SPLIT = re.compile(r"^(?=diff --git )", re.MULTILINE)
SENSITIVE = [
    re.compile(r"\.env", re.IGNORECASE | re.ASCII),
    re.compile(r".*\.(pem|key|p12|pfx|jks|keystore|tfvars)\Z", re.IGNORECASE | re.ASCII),
    re.compile(r"id_(rsa|dsa|ecdsa|ed25519)", re.IGNORECASE | re.ASCII),
    re.compile(r"credentials", re.IGNORECASE | re.ASCII),
    re.compile(r"secrets\.", re.IGNORECASE | re.ASCII),
    re.compile(r"\.(netrc|npmrc|pgpass|pypirc|git-credentials)\Z", re.IGNORECASE | re.ASCII),
]


class GitResult(NamedTuple):
    """Exit status and decoded output of one git call."""

    status: int
    stdout: str
    stderr: str


class FileStat(NamedTuple):
    """The parts of `lstat` the script reads."""

    is_file: bool
    size: int


def _sha256(data: str | bytes) -> str:
    return hashlib.sha256(data.encode("utf-8") if isinstance(data, str) else data).hexdigest()


def is_safe_path(path: object) -> bool:
    """A path safe as a git argument and scratch path: allowed characters, no `..` segment, no leading `/` or `-`."""
    return (
        isinstance(path, str)
        and SAFE_PATH.fullmatch(path) is not None
        and not path.startswith(("/", "-"))
        and ".." not in path.split("/")
    )


def _is_sensitive(path: str) -> bool:
    """A secret-shaped file name: `.env*`, key, cert, keystore, `.tfvars`, `id_<algo>`, `credentials*`, `secrets.*`."""
    name = path.split("/")[-1]
    return any(p.match(name) for p in SENSITIVE)


def parse_diff(text: str) -> list[dict[str, Any]]:
    """Parse unified diff text into files with new-side hunks; binary, unsafe, and too-large ones carry a `skip`.

    A deleted file carries `deleted` and is reviewed from its removed lines; a rename carries `oldPath`.
    """
    files = []
    for section in (s for s in SECTION_SPLIT.split(text) if s.startswith("diff --git ")):
        lines = section.split("\n")
        if lines[-1] == "":
            lines.pop()
        header = re.fullmatch(r"diff --git a/(.+) b/(.+)", lines[0])
        plus = re.search(r"^\+\+\+ (?:b/)?(.+?)\t?$", section, re.MULTILINE)
        minus = re.search(r"^--- (?:a/)?(.+?)\t?$", section, re.MULTILINE)
        renamed = re.search(r"^rename to (.+)$", section, re.MULTILINE)
        renamed_from = re.search(r"^rename from (.+)$", section, re.MULTILINE)
        binary = re.search(
            r"^Binary files (?:/dev/null|a/(.+?)) and (?:/dev/null|b/(.+?)) differ$", section, re.MULTILINE
        )
        deleted = re.search(r"^deleted file mode ", section, re.MULTILINE) is not None
        path: str | None
        if binary:
            path = binary.group(2) if binary.group(2) is not None else binary.group(1)
        elif deleted:
            path = minus.group(1) if minus else (header.group(1) if header else None)
        else:
            path = plus.group(1) if plus and plus.group(1) != "/dev/null" else None
            if path is None:
                path = renamed.group(1) if renamed else (header.group(2) if header else None)
        if not path:
            raise ValueError(f"cannot read the path of a diff section: {lines[0][:80]}")
        hunks = []
        for line in lines:
            m = re.match(r"@@ -[\d,]+ \+(\d+),?(\d*) @@", line)
            if m:
                new_lines = 1 if m.group(2) == "" else int(m.group(2))
                hunks.append({"id": f"{path}:{m.group(1)}", "newStart": int(m.group(1)), "newLines": new_lines})
        old_path = renamed_from.group(1) if renamed_from else None
        skip = None
        if binary:
            skip = "binary"
        elif not is_safe_path(path) or (old_path is not None and not is_safe_path(old_path)):
            skip = "unsafe path"
        elif deleted and len(section) > MAX_FILE_BYTES:
            skip = "oversized"
        file = {"path": path, "hunks": hunks, "lines": len(lines), "skip": skip}
        if deleted:
            file["deleted"] = True
        if old_path is not None:
            file["oldPath"] = old_path
        files.append(file)
    return files


def _manifest_entry(file: dict[str, Any]) -> dict[str, Any]:
    return {key: file[key] for key in ("path", "hunks", "deleted", "oldPath") if key in file}


def make_batches(files: Sequence[dict[str, Any]]) -> list[list[str]]:
    """Split sorted paths into batches of at most 60 files or 3,000 diff lines; a larger file is its own batch."""
    batches: list[list[dict[str, Any]]] = []
    current: list[dict[str, Any]] = []
    lines = 0
    for f in files:
        if current and (len(current) >= BATCH_FILES or lines + f["lines"] > BATCH_LINES):
            batches.append(current)
            current = []
            lines = 0
        current.append(f)
        lines += f["lines"]
    if current:
        batches.append(current)
    return [[f["path"] for f in b] for b in batches]


def _spawn(args: Sequence[str], cwd: str) -> GitResult:
    """Run git with bytes capture, so CRLF content reaches the diff untranslated."""
    result = subprocess.run(["git", *args], cwd=cwd, capture_output=True, timeout=GIT_TIMEOUT, check=False)
    return GitResult(
        result.returncode,
        result.stdout.decode("utf-8", errors="replace"),
        result.stderr.decode("utf-8", errors="replace"),
    )


def _lstat(path: str) -> FileStat:
    st = os.lstat(path)
    return FileStat(stat.S_ISREG(st.st_mode), st.st_size)


def _read_text(path: str) -> str:
    with open(path, encoding="utf-8", newline="") as handle:
        return handle.read()


def _write_text(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)


def _rm(path: str) -> None:
    target = Path(path)
    if target.is_symlink() or target.is_file():
        target.unlink(missing_ok=True)
    elif target.is_dir():
        shutil.rmtree(target)


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    spawn: Callable[[Sequence[str], str], GitResult]
    copy_file: Callable[[str, str], None]
    lstat: Callable[[str], FileStat]
    mkdir: Callable[[str], None]
    read_dir: Callable[[str], list[str]]
    read_bytes: Callable[[str], bytes]
    read_text: Callable[[str], str]
    realpath: Callable[[str], str]
    rm: Callable[[str], None]
    write_text: Callable[[str, str], None]
    make_scratch: Callable[[], str]
    log: Callable[[str], None]
    error: Callable[[str], None]


def real_deps() -> Deps:
    return Deps(
        _spawn,
        shutil.copyfile,
        _lstat,
        lambda path: Path(path).mkdir(parents=True, exist_ok=True),
        os.listdir,
        lambda path: Path(path).read_bytes(),
        _read_text,
        lambda path: str(Path(path).resolve(strict=True)),
        _rm,
        _write_text,
        lambda: tempfile.mkdtemp(prefix="cdk-rcc-scratch-"),
        print,
        lambda text: print(text, file=sys.stderr),
    )


Git = Callable[..., GitResult]


def _make_git(d: Deps, root: str) -> Git:
    def git(args: Sequence[str], ok_statuses: Sequence[int] = (0,)) -> GitResult:
        try:
            result = d.spawn(args, root)
        except (OSError, subprocess.TimeoutExpired) as err:
            raise RuntimeError(f"git {args[0]} failed: {err}") from err
        if result.status not in ok_statuses:
            first = (result.stderr or "").split("\n")[0]
            raise RuntimeError(f"git {args[0]} exited {result.status}: {first}")
        return result

    return git


def _default_ref(git: Git) -> str | None:
    """The default branch ref (`origin/HEAD`, else `main` or `master`), or None when none exists."""
    sym = git(["symbolic-ref", "--short", "refs/remotes/origin/HEAD"], (0, 128))
    if sym.status == 0 and sym.stdout.strip():
        return sym.stdout.strip()
    for name in ("main", "master"):
        if git(["rev-parse", "--verify", "--quiet", f"refs/heads/{name}"], (0, 1)).status == 0:
            return name
    return None


def resolve_base(git: Git) -> dict[str, Any]:
    """Return the base commit: the merge base of HEAD and the default branch.

    On the default branch it is the merge base with its `origin/` ref when one exists, else HEAD.
    """
    head = git(["rev-parse", "HEAD"]).stdout.strip()
    ref = _default_ref(git)
    current = git(["branch", "--show-current"]).stdout.strip()
    if not ref:
        return {"head": head, "base": head, "defaultBranch": ref}
    if current == ref.removeprefix("origin/"):
        remote = f"refs/remotes/origin/{current}"
        if git(["rev-parse", "--verify", "--quiet", remote], (0, 1)).status != 0:
            return {"head": head, "base": head, "defaultBranch": ref}
        on_default = git(["merge-base", "HEAD", remote], (0, 1))
        if on_default.status != 0:
            raise RuntimeError(f"no merge base between HEAD and {remote}")
        return {"head": head, "base": on_default.stdout.strip(), "defaultBranch": ref}
    merge_base = git(["merge-base", "HEAD", ref], (0, 1))
    if merge_base.status != 0:
        raise RuntimeError(f"no merge base between HEAD and {ref}")
    return {"head": head, "base": merge_base.stdout.strip(), "defaultBranch": ref}


def _inside(root: str, path: str) -> str | None:
    absolute = os.path.abspath(os.path.join(root, path))
    return absolute if absolute == root or absolute.startswith(root + os.sep) else None


def _real_inside(d: Deps, root: str, src: str) -> bool:
    """True when the real path of `src` (symlinks resolved) stays under the real root."""
    return d.realpath(src).startswith(d.realpath(root) + os.sep)


def _copy_files(d: Deps, root: str, dest_dir: str, files: list[dict[str, Any]]) -> None:
    """Copy each non-skipped, non-deleted file from the working tree into `<dest_dir>/<path>`.

    A symlink or oversized file becomes skipped; the sensitive check is defence in depth (callers filter first).
    """
    for f in files:
        if f["skip"] or f.get("deleted"):
            continue
        if _is_sensitive(f["path"]):
            f["skip"] = "sensitive"
            continue
        src = _inside(root, f["path"])
        if not src:
            f["skip"] = "outside root"
            continue
        try:
            st = d.lstat(src)
        except (FileNotFoundError, NotADirectoryError):
            f["skip"] = "deleted"
            continue
        if not st.is_file:
            f["skip"] = "not a regular file"
        elif st.size > MAX_FILE_BYTES:
            f["skip"] = "oversized"
        elif not _real_inside(d, root, src):
            f["skip"] = "outside root"
        else:
            dest = os.path.join(dest_dir, f["path"])
            d.mkdir(os.path.dirname(dest))
            d.copy_file(src, dest)


def _write_batches(d: Deps, scratch: str, prefix: str, files: list[dict[str, Any]]) -> list[list[str]]:
    batches = make_batches(files)
    for i, paths in enumerate(batches):
        d.write_text(os.path.join(scratch, f"{prefix}{i + 1}.txt"), "\n".join(paths) + "\n")
    return batches


def assert_scratch(root: str, scratch: str) -> None:
    """Raise when the scratch path is the root, a filesystem root, or an ancestor of the root."""
    if scratch == root or scratch == Path(scratch).anchor or root.startswith(scratch + os.sep):
        raise ValueError(f"unsafe --scratch: {scratch} is the root, a filesystem root, or contains the root")


def _reset_scratch(d: Deps, scratch: str, names: Sequence[str]) -> None:
    for name in names:
        d.rm(os.path.join(scratch, name))


def _remove_matching(d: Deps, scratch: str, matches: Callable[[str], bool]) -> None:
    for name in d.read_dir(scratch):
        if matches(name):
            d.rm(os.path.join(scratch, name))


def _clear_previous(d: Deps, scratch: str) -> None:
    """Remove the files a previous scope run left in a reused scratch directory, delta files included."""
    previous: dict[str, Any] = {}
    with contextlib.suppress(FileNotFoundError):
        previous = json.loads(d.read_text(os.path.join(scratch, "manifest.json")))
    for i in range(len(previous.get("batches") or [])):
        d.rm(os.path.join(scratch, f"batch-{i + 1}.txt"))
    _remove_matching(d, scratch, lambda n: re.match(r"delta-\d+", n, re.ASCII) is not None)
    _reset_scratch(d, scratch, ["head", "snap", "snap.json", "diff.patch", "manifest.json"])


def _read_paths(d: Deps, file: str) -> list[str]:
    return sorted(p for p in (line.strip() for line in d.read_text(file).split("\n")) if p)


class _UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message: str):
        raise _UsageError(message)


def _parse(argv: Sequence[str], usage: str, flags: Sequence[str]) -> dict[str, str | None]:
    """Read the named `--flag value` options; an unparsable command line raises the command's usage error."""
    parser = _Parser(prog=LABEL, allow_abbrev=False)
    for flag in flags:
        parser.add_argument(flag)
    try:
        args, _extra = parser.parse_known_args(argv)
    except _UsageError as err:
        raise ValueError(usage) from err
    return {flag: getattr(args, flag.lstrip("-")) for flag in flags}


def _untracked_skip(d: Deps, root: str, path: str) -> str | None:
    """The skip reason for an untracked file that is not a small regular file, or None (missing: left to git)."""
    try:
        st = d.lstat(os.path.join(root, path))
    except FileNotFoundError:
        return None
    if not st.is_file:
        return "not a regular file"
    return "oversized" if st.size > MAX_FILE_BYTES else None


def resolve_since(git: Git, since: str | None, resolved: dict[str, Any] | None = None) -> dict[str, Any]:
    """Return a previous review commit usable as the diff base, or the reason it is ignored.

    Usable: a full sha that exists, is an ancestor of HEAD, and shares HEAD's merge base with the default branch
    (else a default-branch merge would put upstream commits in the delta).
    """
    resolved = resolved or {}
    if since is None:
        return {"since": None, "sinceStatus": "none"}
    if not re.fullmatch(r"[0-9a-f]{40}", since):
        return {"since": None, "sinceStatus": "ignored: not a full sha"}
    if git(["cat-file", "-e", f"{since}^{{commit}}"], (0, 1, 128)).status != 0:
        return {"since": None, "sinceStatus": "ignored: unknown commit"}
    if git(["merge-base", "--is-ancestor", since, "HEAD"], (0, 1)).status != 0:
        return {"since": None, "sinceStatus": "ignored: not an ancestor of HEAD"}
    if resolved.get("defaultBranch") and resolved.get("base") != resolved.get("head"):
        merge_base = git(["merge-base", since, resolved["defaultBranch"]], (0, 1))
        if merge_base.status != 0 or merge_base.stdout.strip() != resolved.get("base"):
            return {"since": None, "sinceStatus": "ignored: default branch merged since"}
    return {"since": since, "sinceStatus": "used"}


def _skipped(excluded: list[dict[str, str]], files: list[dict[str, Any]]) -> list[dict[str, str]]:
    extra = [{"path": f["path"], "reason": f["skip"]} for f in files if f["skip"]]
    return sorted([*excluded, *extra], key=lambda e: e["path"])


def scope(argv: Sequence[str], d: Deps) -> dict[str, Any]:
    """The round-1 manifest of everything since the base (or a usable `--since`) plus uncommitted files."""
    usage = "usage: scope --root <dir> [--scratch <dir>] [--since <sha>]"
    opts = _parse(argv, usage, ["--root", "--scratch", "--since"])
    if not opts["--root"]:
        raise ValueError(usage)
    root = os.path.abspath(opts["--root"])
    git = _make_git(d, root)
    resolved = resolve_base(git)
    head, default_branch = resolved["head"], resolved["defaultBranch"]
    used = resolve_since(git, opts["--since"], resolved)
    since, since_status = used["since"], used["sinceStatus"]
    base = since or resolved["base"]
    scratch_arg = opts["--scratch"]
    scratch = os.path.abspath(scratch_arg or d.make_scratch())
    if scratch_arg:
        assert_scratch(root, scratch)
    d.mkdir(scratch)
    _clear_previous(d, scratch)
    patch = git(["-c", "core.quotepath=off", "diff", *DIFF_FLAGS, "--find-renames", base]).stdout
    untracked = sorted(f for f in git(["ls-files", "--others", "--exclude-standard", "-z"]).stdout.split("\0") if f)
    excluded: list[dict[str, str]] = []
    for f in untracked:
        if f.endswith("/"):
            excluded.append({"path": f, "reason": "directory"})
            continue
        if not is_safe_path(f):
            excluded.append({"path": json.dumps(f, ensure_ascii=False), "reason": "unsafe path"})
            continue
        if _is_sensitive(f):
            excluded.append({"path": f, "reason": "sensitive"})
            continue
        skip = _untracked_skip(d, root, f)
        if skip:
            excluded.append({"path": f, "reason": skip})
            continue
        no_index = ["-c", "core.quotepath=off", "diff", *DIFF_FLAGS, "--no-index", "/dev/null", f]
        patch += git(no_index, (0, 1)).stdout
    kept: list[str] = []
    parsed: list[dict[str, Any]] = []
    for section in (s for s in SECTION_SPLIT.split(patch) if s.startswith("diff --git ")):
        header = section.split("\n")[0]
        if header.startswith('diff --git "'):
            excluded.append({"path": header[len("diff --git ") :], "reason": "unsafe path"})
            continue
        file = parse_diff(section)[0]
        sides = re.fullmatch(r"diff --git a/(.+) b/(.+)", header)
        side_a = sides.group(1) if sides else file["path"]
        side_b = sides.group(2) if sides else file["path"]
        if _is_sensitive(file["path"]) or _is_sensitive(side_a) or _is_sensitive(side_b):
            excluded.append({"path": file["path"], "reason": "sensitive"})
        else:
            kept.append(section)
            parsed.append(file)
    patch = "".join(kept)
    # A path can be both deleted and present (`git rm --cached` keeping the file, or a type change); keep the latter.
    present = {f["path"] for f in parsed if not f.get("deleted")}
    parsed = [f for f in parsed if not (f.get("deleted") and f["path"] in present)]
    parsed.sort(key=lambda f: f["path"])
    _copy_files(d, root, os.path.join(scratch, "head"), parsed)
    files = [f for f in parsed if not f["skip"]]
    skipped = _skipped(excluded, parsed)
    batches = _write_batches(d, scratch, "batch-", files)
    d.write_text(os.path.join(scratch, "diff.patch"), patch)
    out = {
        "root": root,
        "head": head,
        "base": base,
        "defaultBranch": default_branch,
        "mode": "delta" if since else "full",
        "sinceStatus": since_status,
        "scratch": scratch,
        "sha256": _sha256(patch),
        "files": [_manifest_entry(f) for f in files],
        "presentDeletions": [
            f["path"] for f in files if f.get("deleted") and _exists(d, os.path.join(root, f["path"]))
        ],
        "batches": batches,
        "skipped": skipped,
    }
    d.write_text(os.path.join(scratch, "manifest.json"), json.dumps(out, indent=2, ensure_ascii=False) + "\n")
    return out


def snapshot(argv: Sequence[str], d: Deps) -> dict[str, Any]:
    """Copy the planned files into `<scratch>/snap` before a fix; a missing file is recorded as absent."""
    usage = "usage: snapshot --root <dir> --scratch <dir> --paths <file>"
    opts = _parse(argv, usage, ["--root", "--scratch", "--paths"])
    if not all(opts.values()):
        raise ValueError(usage)
    root = os.path.abspath(opts["--root"])
    scratch = os.path.abspath(opts["--scratch"])
    assert_scratch(root, scratch)
    files = []
    for path in _read_paths(d, opts["--paths"]):
        skip = "unsafe path" if not is_safe_path(path) else ("sensitive" if _is_sensitive(path) else None)
        files.append({"path": path, "skip": skip})
    _reset_scratch(d, scratch, ["snap"])
    _copy_files(d, root, os.path.join(scratch, "snap"), files)
    out = {
        "snapshot": [f["path"] for f in files if not f["skip"]],
        "absent": [f["path"] for f in files if f["skip"] == "deleted"],
    }
    d.write_text(os.path.join(scratch, "snap.json"), json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n")
    return {
        "snapshot": out["snapshot"],
        "skipped": [{"path": f["path"], "reason": f["skip"]} for f in files if f["skip"]],
    }


def _exists(d: Deps, path: str) -> bool:
    try:
        d.lstat(path)
    except (FileNotFoundError, NotADirectoryError):
        return False
    return True


def delta(argv: Sequence[str], d: Deps) -> dict[str, Any]:
    """Diff the snapshot against the working tree, refresh `head/`, and write the delta hunks for round `n`."""
    usage = "usage: delta --root <dir> --scratch <dir> --paths <file> --round <n>"
    opts = _parse(argv, usage, ["--root", "--scratch", "--paths", "--round"])
    round_arg = opts["--round"]
    if not all(opts.values()) or not re.fullmatch(r"\d+", round_arg or "", re.ASCII):
        raise ValueError(usage)
    root = os.path.abspath(opts["--root"])
    scratch = os.path.abspath(opts["--scratch"])
    assert_scratch(root, scratch)
    git = _make_git(d, root)
    paths = _read_paths(d, opts["--paths"])
    absent: list[str] = []
    with contextlib.suppress(FileNotFoundError):
        absent = json.loads(d.read_text(os.path.join(scratch, "snap.json"))).get("absent") or []
    patch = ""
    parsed: list[dict[str, Any]] = []
    excluded: list[dict[str, str]] = []
    for p in paths:
        if not is_safe_path(p):
            excluded.append({"path": p, "reason": "unsafe path"})
            continue
        if _is_sensitive(p):
            excluded.append({"path": p, "reason": "sensitive"})
            continue
        before = os.path.join(scratch, "snap", p)
        had_before = _exists(d, before)
        has_after = _exists(d, os.path.join(root, p))
        if not had_before and not has_after:
            excluded.append({"path": p, "reason": "absent"})
            continue
        contained = True
        if has_after:
            try:
                contained = _real_inside(d, root, os.path.join(root, p))
            except FileNotFoundError:
                excluded.append({"path": p, "reason": "not a regular file"})
                continue
        if not contained:
            excluded.append({"path": p, "reason": "outside root"})
            continue
        if has_after and not d.lstat(os.path.join(root, p)).is_file:
            excluded.append({"path": p, "reason": "not a regular file"})
            continue
        if not had_before and p not in absent:
            excluded.append({"path": p, "reason": "not snapshotted"})
            continue
        args = [
            "-c",
            "core.quotepath=off",
            "diff",
            *DIFF_FLAGS,
            "--no-index",
            before if had_before else "/dev/null",
            p if has_after else "/dev/null",
        ]
        text = git(args, (0, 1)).stdout
        patch += text
        if has_after:
            parsed.extend(parse_diff(text))
        else:
            excluded.append({"path": p, "reason": "deleted"})
    parsed.sort(key=lambda f: f["path"])
    _copy_files(d, root, os.path.join(scratch, "head"), parsed)
    files = [f for f in parsed if not f["skip"]]
    _remove_matching(d, scratch, lambda n: n.startswith(f"delta-{round_arg}-batch-"))
    batches = _write_batches(d, scratch, f"delta-{round_arg}-batch-", files)
    d.write_text(os.path.join(scratch, f"delta-{round_arg}.patch"), patch)
    out = {
        "round": int(round_arg),
        "sha256": _sha256(patch),
        "files": [_manifest_entry(f) for f in files],
        "batches": batches,
        "skipped": _skipped(excluded, parsed),
    }
    d.write_text(os.path.join(scratch, f"delta-{round_arg}.json"), json.dumps(out, indent=2, ensure_ascii=False) + "\n")
    return out


def verify(argv: Sequence[str], d: Deps) -> dict[str, Any]:
    """The edit-scope safety check: HEAD must equal round 1 and each reviewed path must still match its `head/` copy."""
    usage = "usage: verify --root <dir> --scratch <dir> --paths <file>"
    opts = _parse(argv, usage, ["--root", "--scratch", "--paths"])
    if not all(opts.values()):
        raise ValueError(usage)
    root = os.path.abspath(opts["--root"])
    scratch = os.path.abspath(opts["--scratch"])
    assert_scratch(root, scratch)
    git = _make_git(d, root)
    manifest = json.loads(d.read_text(os.path.join(scratch, "manifest.json")))
    head = git(["rev-parse", "HEAD"]).stdout.strip()
    reviewed = {f["path"]: f for f in manifest["files"]}
    drifted: list[dict[str, str]] = []
    for p in _read_paths(d, opts["--paths"]):
        if not is_safe_path(p):
            drifted.append({"path": p, "reason": "unsafe path"})
            continue
        before: bytes | None = None
        with contextlib.suppress(FileNotFoundError, IsADirectoryError, NotADirectoryError):
            before = d.read_bytes(os.path.join(scratch, "head", p))
        if before is None and p not in reviewed:
            continue
        if before is None and reviewed[p].get("deleted"):
            if p not in manifest.get("presentDeletions", []) and _exists(d, os.path.join(root, p)):
                drifted.append({"path": p, "reason": "recreated since review"})
            continue
        src = _inside(root, p)
        try:
            if not src or not _real_inside(d, root, src):
                drifted.append({"path": p, "reason": "outside root"})
                continue
            now = _sha256(d.read_bytes(src))
        except FileNotFoundError:
            drifted.append({"path": p, "reason": "deleted"})
            continue
        if before is None:
            drifted.append({"path": p, "reason": "review copy missing"})
        elif now != _sha256(before):
            drifted.append({"path": p, "reason": "changed since review"})
    head_moved = head != manifest["head"]
    return {"ok": not head_moved and not drifted, "head": head, "headMoved": head_moved, "drifted": drifted}


COMMANDS: dict[str, Callable[[Sequence[str], Deps], dict[str, Any]]] = {
    "scope": scope,
    "snapshot": snapshot,
    "delta": delta,
    "verify": verify,
}


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or real_deps()
    run = COMMANDS.get(argv[0]) if argv else None
    if run is None:
        d.error("usage: diff_manifest.py scope|snapshot|delta|verify --root <dir> [options]")
        return 2
    d.log(json.dumps({"ok": True, **run(argv[1:], d)}, ensure_ascii=False, separators=(",", ":")))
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
