"""Formatters and linters shared by the format-lint hooks, keyed by file extension. Not a CLI."""

from __future__ import annotations

import json
import os
import re
import shutil
import stat
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

from hook_io import Result, spawn

WIN = sys.platform == "win32"
FILE = "{file}"
# Characters cmd.exe treats specially even inside double quotes; Windows shims run through it, so none may reach it.
WIN_UNSAFE = re.compile(r'["%!^\r\n]')
DEFAULT_PATHEXT = ".EXE;.CMD;.BAT"


@dataclass(frozen=True)
class Step:
    """One formatter or linter.

    `alt` runs the first available candidate. `configs` (files in the project root) and `pkg_key` (a package.json key)
    mark a step as configured; `require_config` skips it without one; `skip(text)` skips it by file content. An npx step
    runs only when installed in the project (`node_modules/.bin`) or configured, and never downloads (`--no-install`).
    `strict` args make warnings fail; only the repository-wide Stop hook adds them.
    """

    kind: str = ""
    cmd: str = ""
    args: tuple[str, ...] = ()
    strict: tuple[str, ...] = ()
    npx: bool = False
    probe: tuple[str, ...] = ()
    configs: tuple[str, ...] = ()
    pkg_key: str = ""
    require_config: bool = False
    stdout: bool = False
    skip: Callable[[str], bool] | None = None
    alt: tuple[Step, ...] = ()


def _is_file(path: str) -> bool:
    try:
        return stat.S_ISREG(os.stat(path).st_mode)
    except (FileNotFoundError, NotADirectoryError, PermissionError):
        return False


def _run(cmd: str, args: list[str], cwd: str, timeout: float = 60) -> Result:
    """Run a tool in `cwd` with NO_COLOR set. A Windows shim (`.cmd`) is resolved with `shutil.which`, never a shell."""
    env = {**os.environ, "NO_COLOR": "1"}
    if not WIN:
        return spawn(cmd, args, cwd, timeout, env)
    if any(WIN_UNSAFE.search(a) for a in [cmd, *args]):
        return Result(None, error=ValueError("argument has a cmd.exe metacharacter"))
    candidate = os.path.join(cwd, cmd) if "/" in cmd else cmd
    return spawn(shutil.which(candidate, path=env.get("PATH")) or cmd, args, cwd, timeout, env)


def _write_bytes(path: str, data: bytes) -> None:
    Path(path).write_bytes(data)


def _read_bytes(path: str) -> bytes:
    return Path(path).read_bytes()


@dataclass
class Deps:
    """Side effects of the format-lint hooks, replaced by stubs in tests."""

    is_file: Callable[[str], bool] = _is_file
    which: Callable[[str, str | None], str | None] = lambda cmd, path: shutil.which(cmd, path=path)
    run: Callable[..., Result] = _run
    win: bool = WIN
    env: Mapping[str, str] = field(default_factory=lambda: os.environ)
    read_bytes: Callable[[str], bytes] = _read_bytes
    write_bytes: Callable[[str, bytes], None] = _write_bytes
    rename: Callable[[str, str], None] = os.replace
    realpath: Callable[[str], str] = lambda path: str(Path(path).resolve(strict=True))
    cwd: Callable[[], str] = os.getcwd
    pid: int = field(default_factory=os.getpid)


def _prettier_configs() -> tuple[str, ...]:
    rc = ("", ".json", ".json5", ".yaml", ".yml", ".toml", ".js", ".cjs", ".mjs", ".ts", ".cts", ".mts")
    cfg = ("js", "cjs", "mjs", "ts", "cts", "mts")
    return (*(f".prettierrc{e}" for e in rc), *(f"prettier.config.{e}" for e in cfg))


PRETTIER = Step(
    kind="Format",
    npx=True,
    cmd="prettier",
    args=("-w", "--ignore-unknown"),
    pkg_key="prettier",
    configs=_prettier_configs(),
)
ESLINT = Step(
    kind="Lint",
    npx=True,
    cmd="eslint",
    args=("--fix",),
    require_config=True,
    strict=("--max-warnings", "0", "--no-warn-ignored"),
    configs=tuple(f"eslint.config.{e}" for e in ("js", "mjs", "cjs", "ts", "mts", "cts")),
)
STYLELINT = Step(
    kind="Lint",
    npx=True,
    cmd="stylelint",
    args=("--fix",),
    require_config=True,
    strict=("--max-warnings", "0"),
    configs=(
        *(f".stylelintrc{e}" for e in ("", ".json", ".yaml", ".yml", ".js", ".cjs", ".mjs")),
        *(f"stylelint.config.{e}" for e in ("js", "cjs", "mjs", "ts")),
    ),
)
MARKDOWNLINT = Step(
    kind="Lint",
    npx=True,
    cmd="markdownlint-cli2",
    args=("--fix",),
    configs=(
        *(f".markdownlint{e}" for e in ("", ".json", ".jsonc", ".yaml", ".yml")),
        *(f".markdownlint-cli2.{e}" for e in ("jsonc", "yaml", "cjs", "mjs")),
    ),
)
HEREDOC_RUN = re.compile(r"^\s*(RUN|COPY|ADD)\b.*<<-?[\"']?\w+", re.IGNORECASE | re.MULTILINE)


def csharpier(sub: str, kind: str) -> Step:
    return Step(kind=kind, cmd="dotnet", args=("csharpier", sub), probe=("csharpier", "--version"))


# (extensions, steps) per group; the first extension names the group.
GROUPS: tuple[tuple[tuple[str, ...], tuple[Step, ...]], ...] = (
    (("cs",), (csharpier("format", "Format"), csharpier("check", "Lint"))),
    (("md", "markdown"), (PRETTIER, MARKDOWNLINT)),
    # hadolint cannot parse heredocs (`RUN <<EOF`), so it would block valid Dockerfiles.
    (("dockerfile",), (Step(kind="Lint", cmd="hadolint", skip=lambda text: bool(HEREDOC_RUN.search(text))),)),
    (("js", "mjs", "cjs", "jsx", "ts", "mts", "cts", "tsx", "html", "htm"), (PRETTIER, ESLINT)),
    (("css", "scss", "sass", "less"), (PRETTIER, STYLELINT)),
    (
        ("php",),
        (
            Step(
                kind="Format",
                alt=(Step(cmd="vendor/bin/pint"), Step(cmd="vendor/bin/php-cs-fixer", args=("fix",))),
            ),
        ),
    ),
    (
        ("xml",),
        (
            PRETTIER,
            Step(
                kind="Format",
                alt=(
                    Step(cmd="xmlstarlet", args=("fo",), stdout=True),
                    Step(cmd="xmllint", args=("--format", FILE, "--output", FILE)),
                ),
            ),
            Step(kind="Lint", cmd="xmllint", args=("--noout",)),
        ),
    ),
    (
        ("yaml", "yml"),
        (Step(kind="Format", cmd="yamlfmt"), Step(kind="Lint", cmd="yamllint", strict=("--strict",))),
    ),
)
TABLE: dict[str, tuple[Step, ...]] = {ext: steps for exts, steps in GROUPS for ext in exts}


def key_of(file: str) -> str:
    """Table key of a path: `dockerfile` for Dockerfile and Dockerfile.* (not *.dockerignore), else the extension."""
    base = os.path.basename(file)
    if base == "Dockerfile" or (base.startswith("Dockerfile.") and not base.endswith(".dockerignore")):
        return "dockerfile"
    return os.path.splitext(base)[1][1:].lower()


def _pathexts(deps: Deps) -> list[str]:
    return ["", *(deps.env.get("PATHEXT") or DEFAULT_PATHEXT).split(";")] if deps.win else [""]


def installed(cmd: str, cwd: str, deps: Deps | None = None) -> bool:
    """True when `node_modules/.bin/<cmd>` exists in the project."""
    d = deps or Deps()
    return any(d.is_file(os.path.join(cwd, "node_modules", ".bin", cmd + e)) for e in _pathexts(d))


def has_package_key(key: str, cwd: str, deps: Deps | None = None) -> bool:
    """True when package.json in the project root has the top-level key."""
    d = deps or Deps()
    try:
        pkg = json.loads(d.read_bytes(os.path.join(cwd, "package.json")).decode("utf-8"))
    except (FileNotFoundError, NotADirectoryError, ValueError):
        # No package.json, or one that is not JSON: no such key.
        return False
    return isinstance(pkg, dict) and key in pkg


def available(step: Step, cwd: str, deps: Deps | None = None) -> bool:
    """True when the step can run here.

    Native tools must exist on PATH (or in the project for relative commands); npx tools must be installed in the
    project or configured there, so nothing is downloaded or run in a project that never asked for it.
    """
    d = deps or Deps()
    configured = any(d.is_file(os.path.join(cwd, f)) for f in step.configs) or (
        bool(step.pkg_key) and has_package_key(step.pkg_key, cwd, d)
    )
    if step.require_config and not configured:
        return False
    if step.npx:
        return configured or installed(step.cmd, cwd, d)
    if step.configs and not configured:
        return False
    if "/" in step.cmd:
        found = any(d.is_file(os.path.join(cwd, step.cmd + e)) for e in _pathexts(d))
    else:
        found = d.which(step.cmd, d.env.get("PATH")) is not None
    if not found:
        return False
    if not step.probe:
        return True
    return d.run(step.cmd, list(step.probe), cwd).ok


def resolve_step(entry: Step, cwd: str, deps: Deps | None = None) -> Step | None:
    """First available step of a table entry (its `alt` candidates or itself), or None when none can run."""
    d = deps or Deps()
    step = next((c for c in entry.alt if available(c, cwd, d)), None) if entry.alt else entry
    return step if step and available(step, cwd, d) else None


def step_command(step: Step, targets: list[str], extra: tuple[str, ...] = ()) -> tuple[str, list[str]]:
    """`(command, argv)` for a step over `targets`; `extra` (strict flags) follows the step's own args.

    `{file}` takes the first target.
    """
    base = [*step.args, *extra]
    args = [targets[0] if a == FILE else a for a in base] if FILE in base else [*base, *targets]
    return ("npx", ["--no-install", step.cmd, *args]) if step.npx else (step.cmd, args)


def write_stdout(abs_path: str, stdout: bytes, deps: Deps | None = None) -> None:
    """Write a stdout-formatter's output over `abs_path` atomically (temp file, then rename)."""
    d = deps or Deps()
    tmp = f"{abs_path}.{d.pid}.tmp"
    d.write_bytes(tmp, stdout)
    d.rename(tmp, abs_path)


def failure_text(cmd: str, argv: list[str], result: Result, step: Step) -> str:
    """Failure block for one failed command: the command line, then its output."""
    parts = ["" if step.stdout else result.out, result.err, str(result.error) if result.error else ""]
    output = "\n".join(p for p in parts if p).strip()
    return f"$ {' '.join([cmd, *argv])}\n{output}"
