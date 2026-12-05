#!/usr/bin/env python3
"""Deterministic records for audit-code-security: `init` scope, `ledger` check, and `findings` check.

CLI: `init --root <abs> [--profile <p>] [--range <a>..<b>] [path ...]`, `ledger --run <abs>`, `findings --run <abs>`.
JSON on stdout. Exit 0 = ok; 1 = bad records or a runtime error; 2 = usage error.
"""

from __future__ import annotations

import errno
import json
import os
import re
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from stat import S_ISLNK, S_ISREG
from typing import Any, NoReturn

LABEL = "audit-records"
SCRIPT = "audit_records.py"
USAGE_TAIL = "ledger --run <abs> | findings --run <abs>"
GIT_TIMEOUT = 60
MAX_UNITS = 40
MAX_EVIDENCE_LINES = 3
RUN_BASE = ".cdk-security-audit"
HIDING_ERRNOS = (errno.ENOENT, errno.ELOOP, errno.ENOTDIR, errno.EACCES)
SCHEMA_PATH = str(Path(__file__).resolve().parent.parent / "assets" / "report-schema.json")
INIT_FLAGS = ("--root", "--profile", "--range")
_MISSING: Any = object()

SENSITIVE_PATTERNS = [
    re.compile(p, re.IGNORECASE | re.ASCII)
    for p in (
        r"\.env",
        r".*\.(pem|key|p8|p12|pfx|jks|keystore|kdbx|gpg|tfvars(\.json)?|tfstate(\.backup)?)\Z",
        r"id_(rsa|dsa|ecdsa|ed25519)",
        r"credentials",
        r"(application_default_credentials|service[-_]account.*)\.json\Z",
        r"secrets\.",
        r"\.(netrc|npmrc|pgpass|pypirc|git-credentials|htpasswd|dockercfg|vault_pass)\Z",
    )
]
RUN_NAME = re.compile(r"run-([0-9]{1,9})\Z")
RUN_DIR_NAME = re.compile(r"run-[0-9]+\Z")


class UsageError(Exception):
    """A usage problem; `main` prints it after the usage prefix and exits 2."""


@dataclass
class GitResult:
    """Exit status and decoded streams of one git call."""

    status: int
    stdout: str
    stderr: str


@dataclass
class Stat:
    """What the scope check needs from an `lstat`."""

    is_file: bool
    is_symlink: bool


def _run_git(args: Sequence[str], cwd: str) -> GitResult:
    result = subprocess.run(["git", *args], cwd=cwd, capture_output=True, timeout=GIT_TIMEOUT, check=False)
    return GitResult(
        result.returncode,
        result.stdout.decode("utf-8", errors="replace"),
        result.stderr.decode("utf-8", errors="replace"),
    )


def _lstat(path: str) -> Stat | None:
    try:
        st = os.lstat(path)
    except (FileNotFoundError, NotADirectoryError):
        return None
    return Stat(S_ISREG(st.st_mode), S_ISLNK(st.st_mode))


def _realpath(path: str) -> str:
    try:
        return str(Path(path).resolve(strict=True))
    except RuntimeError as err:
        raise OSError(errno.ELOOP, str(err), path) from err


def _mkdir(path: str, parents: bool) -> None:
    Path(path).mkdir(parents=parents, exist_ok=parents)


def _read_file(path: str) -> str:
    return Path(path).read_bytes().decode("utf-8", errors="replace")


def _write_file(path: str, text: str) -> None:
    Path(path).write_bytes(text.encode("utf-8"))


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    run_git: Callable[[Sequence[str], str], GitResult] = _run_git
    lstat: Callable[[str], Stat | None] = _lstat
    mkdir: Callable[[str, bool], None] = _mkdir
    readdir: Callable[[str], list[str]] = os.listdir
    read_file: Callable[[str], str] = _read_file
    realpath: Callable[[str], str] = _realpath
    rmdir: Callable[[str], None] = os.rmdir
    rm_file: Callable[[str], None] = os.remove
    write_file: Callable[[str, str], None] = _write_file
    schema_path: str = SCHEMA_PATH
    log: Callable[[str], None] = print
    error: Callable[[str], None] = lambda text: print(text, file=sys.stderr)


def _by_code_point(values: Sequence[str]) -> list[str]:
    return sorted(values)


def _is_strings(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(s, str) for s in value)


def _str_or_none(value: Any) -> str | None:
    return value if isinstance(value, str) else None


def _coverage_id(unit: Any) -> str | None:
    return _str_or_none(unit.get("coverage_id")) if isinstance(unit, dict) else None


def _under(f: str, p: str) -> bool:
    return f == p or f.startswith(f"{p}/")


def _js_string(value: Any) -> str:
    """The text JavaScript's `String(value)` gives for a JSON value (`undefined` for a missing one)."""
    if value is _MISSING:
        return "undefined"
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        return ",".join("" if v is None else _js_string(v) for v in value)
    if isinstance(value, dict):
        return "[object Object]"
    return str(value)


def is_sensitive(path: str) -> bool:
    """True for a secret-shaped file name: env, key, cert, keystore, Terraform state and vars, `id_<algo>`, and more.

    It extends `isSensitive` in review-code-changes/scripts/diff-manifest; over-hiding is the safe failure.
    """
    name = os.path.basename(path)
    return any(p.match(name) for p in SENSITIVE_PATTERNS)


def type_of(value: Any) -> str:
    """The JSON type name of `value`, as JavaScript's `typeof` plus `null` and `array`."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    if isinstance(value, (int, float)):
        return "number"
    return "string"


def _is_integer(value: Any) -> bool:
    return (isinstance(value, int) and not isinstance(value, bool)) or (isinstance(value, float) and value.is_integer())


def _matches_type(value: Any, expected: str) -> bool:
    return _is_integer(value) if expected == "integer" else type_of(value) == expected


def _same(a: Any, b: Any) -> bool:
    return type_of(a) == type_of(b) and a == b


def validate_schema(
    value: Any, schema: Mapping[str, Any], path: str, out: list[dict[str, str]]
) -> list[dict[str, str]]:
    """Check the schema keywords the report schema uses; append `{path, message}` entries and never echo a value."""
    if "type" in schema:
        raw = schema["type"]
        types = raw if isinstance(raw, list) else [raw]
        if not any(_matches_type(value, t) for t in types):
            out.append({"path": path, "message": f"{path}: expected {' or '.join(types)}"})
            return out
    if "enum" in schema and not any(_same(value, e) for e in schema["enum"]):
        out.append({"path": path, "message": f"{path}: not an allowed value"})
    pattern = schema.get("pattern")
    if isinstance(value, str) and pattern:
        # The pattern comes from the bundled schema file, never from audited input; `$` must not match before a newline.
        source = pattern[:-1] + r"\Z" if pattern.endswith("$") and not pattern.endswith("\\$") else pattern
        if not re.search(source, value, re.ASCII):
            out.append({"path": path, "message": f"{path}: does not match pattern {pattern}"})
    minimum = schema.get("minimum")
    if type_of(value) == "number" and minimum is not None and value < minimum:
        out.append({"path": path, "message": f"{path}: below minimum {minimum}"})
    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                out.append({"path": path, "message": f"{path}: missing {key}"})
        properties = schema.get("properties")
        for key, item in value.items():
            if properties and key in properties:
                validate_schema(item, properties[key], f"{path}.{key}", out)
            elif schema.get("additionalProperties") is False:
                out.append({"path": path, "message": f"{path}: unexpected property {key[:80]}"})
    if isinstance(value, list) and "items" in schema:
        for i, item in enumerate(value):
            validate_schema(item, schema["items"], f"{path}[{i}]", out)
    return out


def _make_git(d: Deps, root: str) -> Callable[..., GitResult]:
    def git(args: Sequence[str], ok_statuses: Sequence[int] = (0,)) -> GitResult:
        try:
            result = d.run_git(args, root)
        except (OSError, subprocess.SubprocessError) as err:
            raise RuntimeError(f"git {args[0]} failed: {err}") from err
        if result.status not in ok_statuses:
            first = (result.stderr or "").split("\n")[0]
            raise RuntimeError(f"git {args[0]} exited {result.status}: {first}")
        return result

    return git


def parse_flags(
    argv: Sequence[str], names: Sequence[str], positional: bool = False
) -> tuple[dict[str, str], list[str]]:
    """Parse `--flag value` pairs; an unknown flag, a missing value, or a stray positional is a UsageError."""
    flags: dict[str, str] = {}
    rest: list[str] = []
    i = 0
    while i < len(argv):
        token = argv[i]
        if token.startswith("--"):
            if token not in names:
                raise UsageError(f"unknown flag {token[:40]}")
            i += 1
            value = argv[i] if i < len(argv) else None
            if value is None or value.startswith("--"):
                raise UsageError(f"{token} needs a value")
            flags[token] = value
        elif positional:
            rest.append(token)
        else:
            raise UsageError(f"unexpected argument {token[:40]}")
        i += 1
    return flags, rest


def safe_rel_path(path: str) -> bool:
    """True for a non-empty repo-relative path with no drive prefix, leading dash, or `..` segment."""
    return (
        path != ""
        and not os.path.isabs(path)
        and not re.match(r"[A-Za-z]:", path)
        and not path.startswith("-")
        and ".." not in path.split("/")
    )


def _verify_ref(git: Callable[..., GitResult], ref: str) -> None:
    if ref.startswith("-"):
        raise UsageError("a ref must not start with -")
    if git(["rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"], (0, 1)).status != 0:
        raise RuntimeError(f"unknown ref: {ref[:80]}")


def _load_schema(d: Deps) -> dict[str, Any]:
    """The bundled schema is the single source of truth for the enums and the findings validation."""
    return json.loads(d.read_file(d.schema_path))


def _read_if_present(d: Deps, file: str) -> str | None:
    try:
        return d.read_file(file)
    except FileNotFoundError:
        return None


def _reject_constant(name: str) -> NoReturn:
    raise json.JSONDecodeError(f"{name} is not valid JSON", name, 0)


def _read_json(d: Deps, file: str, label: str) -> Any:
    try:
        text = d.read_file(file)
    except FileNotFoundError as err:
        raise RuntimeError(f"{label} not found in the run dir") from err
    try:
        return json.loads(text, parse_constant=_reject_constant)
    except json.JSONDecodeError as err:
        raise RuntimeError(f"{label} is not valid JSON") from err


def compute_scope(
    d: Deps,
    git: Callable[..., GitResult],
    root: str,
    listed: list[str],
    refs: list[str] | None,
    paths: list[str],
    named: list[str],
) -> tuple[list[str], list[str], list[str]]:
    """Split the tracked paths into (files, out_of_scope, sensitive).

    `out_of_scope` also holds tracked paths the audit cannot read (run dir files, gitlinks, missing files).
    """

    def is_hidden_link(f: str) -> bool:
        """A symlink that leaves the repo, enters `.git`, or points at a secret-named file is hidden."""
        try:
            target = d.realpath(os.path.join(root, f))
        except OSError as err:
            if err.errno not in HIDING_ERRNOS:
                raise
            return True
        # Lowercased for the `.git` check, since a case-insensitive filesystem resolves `.GIT` to it.
        git_dir = os.path.join(root, ".git").lower()
        if not _under(target, root) or _under(target.lower(), git_dir) or is_sensitive(target):
            return True
        stat = d.lstat(target)
        return not (stat and stat.is_file)

    entries = []
    for f in listed:
        if _under(f, RUN_BASE):
            continue
        stat = d.lstat(os.path.join(root, f))
        if stat and (stat.is_file or stat.is_symlink):
            entries.append((f, stat))
    hidden = {f for f, stat in entries if stat.is_symlink and is_hidden_link(f)}
    tracked = _by_code_point([f for f, _stat in entries])
    for p in named:
        if not any(_under(f, p) for f in tracked):
            raise UsageError(f"path matches no tracked file: {p[:80]}")

    def in_paths(f: str) -> bool:
        return not paths or any(_under(f, p) for p in paths)

    matched = [f for f in tracked if in_paths(f)]
    # Secret-named files are listed apart from the scope, so no hunt reads them and the report still names them.
    sensitive = [f for f in matched if is_sensitive(f) or f in hidden]
    candidates = [f for f in matched if not (is_sensitive(f) or f in hidden)]
    files = candidates
    out_of_scope: list[str] = []
    if refs:
        diff = git(["diff", "--name-only", "-z", f"{refs[0]}...{refs[1]}", "--"]).stdout
        changed = set(diff.split("\0"))
        files = [f for f in candidates if f in changed]
        out_of_scope = [f for f in candidates if f not in changed]
    kept = set(tracked)
    skipped = [f for f in listed if f not in kept and in_paths(f)]
    return files, _by_code_point([*out_of_scope, *skipped]), sensitive


def create_run_dir(d: Deps, git: Callable[..., GitResult], root: str) -> str:
    """Create the next `run-<n>` dir under a self-ignoring run base and return its path.

    It refuses a base git does not ignore and a `.gitignore` that is not a regular file.
    """
    run_base = os.path.join(root, RUN_BASE)
    base_existed = d.lstat(run_base) is not None
    d.mkdir(run_base, True)
    if d.realpath(run_base) != run_base:
        raise RuntimeError("unsafe run dir: it resolves outside the repo root")
    ignore_file = os.path.join(run_base, ".gitignore")
    stat = d.lstat(ignore_file)
    if stat and not stat.is_file:
        raise RuntimeError("unsafe run dir: .gitignore is not a regular file")
    prior = _read_if_present(d, ignore_file) if stat else None
    d.write_file(ignore_file, "*\n")

    def undo() -> None:
        """Undo what this call created so a refused or failed run leaves the repo as it was."""
        if prior is not None:
            d.write_file(ignore_file, prior)
        else:
            d.rm_file(ignore_file)
            if not base_existed:
                d.rmdir(run_base)

    def fail_after_undo(err: Exception) -> RuntimeError:
        """Keep the original message first and name a failed cleanup after it, so the stop text stays intact."""
        message = str(err)
        try:
            undo()
        except Exception as undo_err:
            message += f" (undo also failed: {str(undo_err).split(chr(10))[0]})"
        return RuntimeError(message)

    try:
        ignored = git(["check-ignore", "-q", "--", f"{RUN_BASE}/"], (0, 1)).status == 0
    except Exception as err:
        raise fail_after_undo(err) from err
    if not ignored:
        raise fail_after_undo(RuntimeError("run dir is not ignored by git"))
    numbers = [int(m.group(1)) for m in (RUN_NAME.match(n) for n in d.readdir(run_base)) if m]
    run = os.path.join(run_base, f"run-{max([0, *numbers]) + 1}")
    d.mkdir(run, False)
    return run


def init(argv: Sequence[str], d: Deps) -> dict[str, Any]:
    """Create the next run dir `<root>/.cdk-security-audit/run-<n>`, git-ignored, and write `scope.json`.

    It refuses a run dir git does not ignore and a tracked or non-regular `.gitignore`;
    `out_of_scope` also lists tracked paths the audit cannot read.
    """
    flags, rest = parse_flags(argv, INIT_FLAGS, True)
    root_arg = flags.get("--root")
    if not root_arg or not os.path.isabs(root_arg):
        raise UsageError("init needs --root <abs>")
    profiles = _load_schema(d)["properties"]["profile"]["enum"]
    profile = flags.get("--profile", "standard")
    if profile not in profiles:
        raise UsageError(f"--profile must be {'|'.join(profiles)}")
    range_arg = flags.get("--range")
    refs = None if range_arg is None else range_arg.split("..")
    if refs is not None and (range_arg is None or "..." in range_arg or len(refs) != 2 or not refs[0] or not refs[1]):
        raise UsageError("--range must be <a>..<b>")
    normal = [re.sub(r"\A(?:\./)+", "", re.sub(r"/+\Z", "", p)) for p in rest]
    if not all(p == "." or safe_rel_path(p) for p in normal):
        raise UsageError("a path must be repo-relative with no .. segment")
    named = [p for p in normal if p != "."]
    paths: list[str] = [] if "." in normal else normal
    git = _make_git(d, root_arg)
    root = d.realpath(root_arg)
    if d.realpath(git(["rev-parse", "--show-toplevel"]).stdout.strip()) != root:
        raise RuntimeError("--root is not the repository top level")
    if refs:
        for ref in refs:
            _verify_ref(git, ref)
    head = git(["rev-parse", "HEAD"]).stdout.strip()
    if refs and git(["rev-parse", f"{refs[1]}^{{commit}}"]).stdout.strip() != head:
        raise UsageError(f"--range {refs[1][:80]} must resolve to HEAD")
    listed = list(dict.fromkeys(f for f in git(["ls-files", "-z"]).stdout.split("\0") if f))
    if f"{RUN_BASE}/.gitignore" in listed:
        raise RuntimeError(f"unsafe run dir: {RUN_BASE}/.gitignore is tracked by git")
    files, out_of_scope, sensitive = compute_scope(d, git, root, listed, refs, paths, named)
    run = create_run_dir(d, git, root)
    scope = {
        "root": root,
        "head": head,
        "profile": profile,
        "range": range_arg,
        "paths": paths,
        "files": files,
        "out_of_scope": out_of_scope,
        "sensitive": sensitive,
    }
    d.write_file(os.path.join(run, "scope.json"), json.dumps(scope, indent=2, ensure_ascii=False) + "\n")
    return {
        "ok": True,
        "run": run,
        "head": head,
        "profile": profile,
        "range": range_arg,
        "files": len(files),
        "out_of_scope": len(out_of_scope),
        "sensitive": len(sensitive),
    }


def _resolve_run(d: Deps, flags: Mapping[str, str]) -> str:
    """The real path of `--run`, which must be a `<root>/.cdk-security-audit/run-<n>` dir."""
    run_arg = flags.get("--run")
    if not run_arg or not os.path.isabs(run_arg):
        raise UsageError("needs --run <abs>")
    run = d.realpath(run_arg)
    if os.path.basename(os.path.dirname(run)) != RUN_BASE or not RUN_DIR_NAME.match(os.path.basename(run)):
        raise RuntimeError(f"--run is not a <root>/{RUN_BASE}/run-<n> dir")
    return run


def _read_scope(d: Deps, run: str) -> dict[str, Any]:
    """Read `scope.json` and check it names the repo that holds the run dir."""
    scope = _read_json(d, os.path.join(run, "scope.json"), "scope.json")
    root = scope.get("root") if isinstance(scope, dict) else None
    if root != os.path.dirname(os.path.dirname(run)):
        raise RuntimeError("scope.json root does not match the run dir")
    return scope


def _unit_errors(index: int, unit: Any) -> list[dict[str, Any]]:
    uid = _coverage_id(unit)

    def fail(message: str) -> dict[str, Any]:
        return {"rule": "L0", "id": uid, "message": f"unit {index}: {message}"}

    if not isinstance(unit, dict):
        return [fail("not an object")]
    errors = []
    if not uid:
        errors.append(fail("coverage_id must be a non-empty string"))
    for key in ("paths", "entry_points", "sinks"):
        if not _is_strings(unit.get(key)):
            errors.append(fail(f"{key} must be an array of strings"))
    wave = unit.get("wave", _MISSING)
    if wave is not None and not _is_integer(wave):
        errors.append(fail("wave must be an integer or null"))
    return errors


def _read_ledger(d: Deps, run: str) -> list[Any]:
    """Read `ledger.json` and return its units list."""
    doc = _read_json(d, os.path.join(run, "ledger.json"), "ledger.json")
    units = doc.get("units") if isinstance(doc, dict) else None
    if not isinstance(units, list):
        raise RuntimeError("ledger.json needs a units array")
    return units


def _unit_paths(unit: Any) -> list[str]:
    paths = unit.get("paths") if isinstance(unit, dict) else None
    return paths if _is_strings(paths) else []


def ledger(argv: Sequence[str], d: Deps) -> dict[str, Any]:
    """Check `ledger.json` against `scope.json`.

    L0 malformed unit, L1 duplicate id, L2 coverage enum, L3 file not in exactly one unit, L4 covered/deferred unit cap,
    L5 path outside scope, L6 out-of-scope path in no out_of_scope unit.
    """
    run = _resolve_run(d, parse_flags(argv, ["--run"])[0])
    coverage = _load_schema(d)["$defs"]["coverage"]["enum"]
    scope = _read_scope(d, run)
    units = _read_ledger(d, run)
    errors: list[dict[str, Any]] = [e for i, u in enumerate(units) for e in _unit_errors(i, u)]
    seen: set[str] = set()
    for unit in units:
        if not isinstance(unit, dict):
            continue
        cid = unit.get("coverage_id")
        if isinstance(cid, str) and cid:
            if cid in seen:
                errors.append({"rule": "L1", "id": cid, "message": f"duplicate coverage_id {cid}"})
            seen.add(cid)
        if not any(_same(unit.get("coverage", _MISSING), c) for c in coverage):
            errors.append(
                {
                    "rule": "L2",
                    "id": _str_or_none(cid),
                    "message": f"coverage must be {'|'.join(coverage)}",
                }
            )
    owners: dict[str, int] = {}
    for u in units:
        for p in set(_unit_paths(u)):
            owners[p] = owners.get(p, 0) + 1
    for file in scope.get("files", []):
        n = owners.get(file, 0)
        if n == 0:
            errors.append({"rule": "L3", "id": file, "message": f"{file} is in no unit's paths"})
        elif n > 1:
            errors.append(
                {"rule": "L3", "id": file, "message": f"{file} is in {n} units' paths; it belongs to exactly one"}
            )
    in_scope = set(scope.get("files", []))
    outside = set(scope.get("out_of_scope") or [])
    for unit in units:
        if not isinstance(unit, dict) or not _is_strings(unit.get("paths")):
            continue
        for path in unit["paths"]:
            if path not in in_scope and not (unit.get("coverage") == "out_of_scope" and path in outside):
                covered = _js_string(unit.get("coverage", _MISSING))
                message = f"{path} is outside the scope for coverage {covered}"
                errors.append({"rule": "L5", "id": _coverage_id(unit), "message": message})
    held_out = {p for u in units if isinstance(u, dict) and u.get("coverage") == "out_of_scope" for p in _unit_paths(u)}
    for path in dict.fromkeys(scope.get("out_of_scope") or []):
        if path not in held_out:
            errors.append({"rule": "L6", "id": path, "message": f"{path} is in no out_of_scope unit's paths"})
    counted = len([u for u in units if not (isinstance(u, dict) and u.get("coverage") == "out_of_scope")])
    if counted > MAX_UNITS:
        message = f"{counted} covered or deferred units; the cap is {MAX_UNITS}"
        errors.append({"rule": "L4", "id": None, "message": message})
    return {"ok": False, "errors": errors} if errors else {"ok": True, "units": len(units)}


def _record_errors(record: dict[str, Any], ids: set[str], units: set[Any], files: set[str]) -> list[dict[str, Any]]:
    rid = _str_or_none(record.get("id"))

    def fail(rule: str, message: str) -> dict[str, Any]:
        return {"rule": rule, "id": rid, "message": message}

    errors = []
    if rid is not None:
        if rid in ids:
            errors.append(fail("F2", f"duplicate id {rid}"))
        ids.add(rid)
    confirmed = record.get("verdict") == "confirmed"
    if confirmed != (record.get("severity") is not None):
        errors.append(fail("F3", "severity must be set exactly when the verdict is confirmed"))
    allowed = ["fixed", "open"] if confirmed else ["not_applicable"]
    if record.get("fix_status") not in allowed:
        errors.append(fail("F4", "fix_status must be fixed or open when confirmed, else not_applicable"))
    if _str_or_none(record.get("coverage_id")) not in units:
        errors.append(fail("F5", "coverage_id is not in ledger.json"))
    # A rejected record may name a file outside the scope (SKILL.md step 4b).
    file = record.get("file")
    if isinstance(file, str) and record.get("verdict") != "rejected":
        if not safe_rel_path(file):
            errors.append(fail("F6", "file must be repo-relative with no .. segment"))
        elif file not in files:
            errors.append(fail("F6", "file is not in scope.json files"))
    has_fix = _js_string(record.get("fix") or "").strip() != ""
    has_test = _js_string(record.get("regression_test") or "").strip() != ""
    if confirmed and not (has_fix and has_test):
        errors.append(fail("F7", "a confirmed finding needs a fix and a regression_test"))
    elif not confirmed and (has_fix or has_test):
        errors.append(fail("F7", "fix and regression_test must be empty unless confirmed"))
    evidence = record.get("evidence")
    if isinstance(evidence, str) and len(evidence.rstrip().split("\n")) > MAX_EVIDENCE_LINES:
        errors.append(fail("F8", f"evidence is longer than {MAX_EVIDENCE_LINES} lines"))
    return errors


def findings(argv: Sequence[str], d: Deps) -> dict[str, Any]:
    """Check `findings.json` against the schema (F1) and the cross-field rules F2 to F9."""
    run = _resolve_run(d, parse_flags(argv, ["--run"])[0])
    schema = _load_schema(d)
    scope = _read_scope(d, run)
    units = _read_ledger(d, run)
    doc = _read_json(d, os.path.join(run, "findings.json"), "findings.json")
    items = doc.get("findings") if isinstance(doc, dict) else None
    errors: list[dict[str, Any]] = []
    for e in validate_schema(doc, schema, "$", []):
        m = re.match(r"\$\.findings\[([0-9]+)\]", e["path"])
        item = items[int(m.group(1))] if m and isinstance(items, list) and int(m.group(1)) < len(items) else None
        rid = _str_or_none(item.get("id")) if isinstance(item, dict) else None
        errors.append({"rule": "F1", "id": rid, "message": e["message"]})
    unit_ids = {
        u.get("coverage_id") if isinstance(u, dict) and isinstance(u.get("coverage_id"), str) else None for u in units
    }
    ids: set[str] = set()
    files = set(scope.get("files", []))
    if isinstance(doc, dict):
        for key in ("root", "head", "profile", "range"):
            if key in doc and doc[key] != scope.get(key, _MISSING):
                errors.append({"rule": "F9", "id": None, "message": f"{key} does not match scope.json"})
    records = [r for r in items if isinstance(r, dict)] if isinstance(items, list) else []
    for record in records:
        errors.extend(_record_errors(record, ids, unit_ids, files))
    return {"ok": False, "errors": errors} if errors else {"ok": True, "findings": len(records)}


COMMANDS: dict[str, Callable[[Sequence[str], Deps], dict[str, Any]]] = {
    "init": init,
    "ledger": ledger,
    "findings": findings,
}


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code (0 ok, 1 bad records, 2 usage)."""
    d = deps or Deps()
    if not argv or argv[0] not in COMMANDS:
        d.error(f"usage: {SCRIPT} init --root <abs> [--profile p] [--range a..b] [path ...] | {USAGE_TAIL}")
        return 2
    try:
        result = COMMANDS[argv[0]](argv[1:], d)
    except UsageError as err:
        d.error(f"usage: {SCRIPT} {argv[0]}: {err}")
        return 2
    d.log(json.dumps(result, separators=(",", ":"), ensure_ascii=False))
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
