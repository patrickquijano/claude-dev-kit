#!/usr/bin/env python3
"""Check that git commit signing is configured.

Checks a key, the SSH allowed signers file with that key, and gpgsign when `.husky/` exists.
In a Claude cloud session (`CLAUDE_CODE_REMOTE=true`, which has no signing key) a failed check is a warning, not a stop.

CLI: `--root <dir>` (default the current directory), JSON on stdout.
Exit 0 = ok or cloud warning; 1 = a check failed. Reads git config, the environment, and files only.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

LABEL = "check-signing"
SSH_KEY = re.compile(r"^(ssh-|ecdsa-|sk-)")


def _fail(code: str, message: str, fix: str) -> dict[str, str]:
    return {"code": code, "message": message, "fix": fix}


def _first_two(text: str) -> str:
    return " ".join(text.split()[:2])


def _expand(path: str, home: str) -> str:
    if path == "~" or path.startswith("~/"):
        return os.path.normpath(os.path.join(home, path[1:].lstrip("/")))
    return path


def _git(root: str, key: str) -> str:
    """Return the trimmed config value, `""` when the key is unset (exit 1); any other failure raises."""
    try:
        result = subprocess.run(
            ["git", "-C", root, "config", "--get", key],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as err:
        raise RuntimeError(f"git config --get {key} failed") from err
    if result.returncode not in (0, 1):
        raise RuntimeError(f"git config --get {key} failed")
    return result.stdout.strip() if result.returncode == 0 else ""


def _read_file(path: str) -> str | None:
    """Return the file text, or None when the file is missing."""
    try:
        return Path(path).read_text(encoding="utf-8")
    except FileNotFoundError:
        return None


def _exists(path: str) -> bool:
    return Path(path).exists()


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests. `git` returns `""` for an unset key."""

    git: Callable[[str, str], str] = _git
    read_file: Callable[[str], str | None] = _read_file
    exists: Callable[[str], bool] = _exists
    home: str = field(default_factory=lambda: str(Path.home()))
    log: Callable[[str], None] = print
    cloud: Callable[[], bool] = lambda: os.environ.get("CLAUDE_CODE_REMOTE") == "true"


def signing_public_key(key: str, deps: Deps) -> str | None:
    """Return the public key to find in the signers file; None when unreadable.

    An inline key is used as is, else the first two fields of its `.pub` file.
    """
    k = re.sub(r"^key::", "", key)
    if SSH_KEY.match(k):
        return _first_two(k)
    pub = _expand(k if k.endswith(".pub") else f"{k}.pub", deps.home)
    text = deps.read_file(pub)
    return None if text is None else _first_two(text)


def check_signing(
    deps: Deps,
    *,
    key: str = "",
    fmt: str = "",
    signers_file: str = "",
    gpgsign: str = "",
    husky: bool = False,
) -> dict[str, Any]:
    """Return `{ok, errors}` from the `git config --get` values (empty = unset).

    `husky` is true when `.husky/` exists. In a cloud session the errors come back as `warnings` with `ok` true.
    """
    errors: list[dict[str, str]] = []
    if not key:
        errors.append(_fail("no-signing-key", "user.signingkey is not set", "set user.signingkey"))
    elif fmt == "ssh":
        signers = deps.read_file(_expand(signers_file, deps.home)) if signers_file else None
        if not signers_file:
            errors.append(
                _fail("no-signers-file", "gpg.ssh.allowedSignersFile is not set", "set gpg.ssh.allowedSignersFile")
            )
        elif signers is None:
            errors.append(
                _fail("signers-file-missing", f"{signers_file} does not exist", "create the allowed signers file")
            )
        else:
            pub = signing_public_key(key, deps)
            if not pub or pub not in signers:
                message = f"the signing public key is not in {signers_file}"
                errors.append(_fail("key-not-in-signers", message, "add the key to the file"))
    if husky and gpgsign != "true":
        message = ".husky/ exists but commit.gpgsign is not true"
        errors.append(_fail("gpgsign-off", message, "set commit.gpgsign to true"))
    if errors and deps.cloud():
        return {"ok": True, "cloud": True, "errors": [], "warnings": errors}
    return {"ok": not errors, "errors": errors}


def main(argv: Sequence[str], deps: Deps | None = None) -> int:
    """CLI body; return the exit code."""
    d = deps or Deps()
    parser = argparse.ArgumentParser(prog=LABEL, description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.add_argument("--root", default=".")
    args, _ = parser.parse_known_args(argv)
    root = os.path.abspath(args.root)
    result = check_signing(
        d,
        key=d.git(root, "user.signingkey"),
        fmt=d.git(root, "gpg.format"),
        signers_file=d.git(root, "gpg.ssh.allowedSignersFile"),
        gpgsign=d.git(root, "commit.gpgsign"),
        husky=d.exists(os.path.join(root, ".husky")),
    )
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
