"""I/O helpers shared by every hook entry script: error boundary, stdin, project directory, output objects, subprocess.

Not a CLI; imported by the hook entry scripts, `.claude/hooks/*.py`, and the release scripts.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# Cap for text a hook sends back to Claude.
MAX = 8000


def dumps(value: Any) -> str:
    """Compact JSON that keeps non-ASCII characters, like `JSON.stringify`."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def one_line(err: BaseException) -> str:
    """First line of the error message, capped at 300 characters; the exception type name when the message is empty."""
    text = str(err) or type(err).__name__
    lines = text.splitlines()
    return (lines[0][:300] if lines else "") or type(err).__name__


def write_stdout(text: str) -> None:
    """Write UTF-8 text to stdout whatever the console encoding."""
    sys.stdout.buffer.write(text.encode("utf-8"))
    sys.stdout.buffer.flush()


def _write_stderr(text: str) -> None:
    sys.stderr.buffer.write(text.encode("utf-8"))
    sys.stderr.buffer.flush()


@dataclass
class Io:
    """Output channels of the error boundary, replaced by stubs in tests."""

    stdout: Callable[[str], None] = write_stdout
    stderr: Callable[[str], None] = _write_stderr


def run_main(fn: Callable[[], int | None], label: str = "hook", fail_code: int = 1, io: Io | None = None) -> int:
    """Entry-script error boundary: run `fn` and return the exit code (its int result, else 0).

    On an error it prints `cdk <label>: <message>` to stderr and returns `fail_code`; `fail_code=0` is not a silent
    exit: the message goes to stdout as a `systemMessage` JSON instead (Stop hooks).
    """
    channels = io or Io()
    try:
        code = fn()
    except Exception as err:
        message = f"cdk {label}: {one_line(err)}"
        if fail_code == 0:
            channels.stdout(dumps({"systemMessage": message}) + "\n")
            return 0
        channels.stderr(message + "\n")
        return fail_code
    return code if isinstance(code, int) and not isinstance(code, bool) else 0


def read_stdin(stream: Any = None) -> str:
    """All of stdin as UTF-8 text (or of `stream`, a text stream)."""
    if stream is not None:
        return stream.read()
    return sys.stdin.buffer.read().decode("utf-8")


def read_json_stdin(read: Callable[[], str] = read_stdin) -> dict[str, Any]:
    """Parsed stdin object; raises when it is empty, invalid, or not an object (the harness always sends an object)."""
    parsed = json.loads(read())
    if not isinstance(parsed, dict):
        raise TypeError("hook input is not a JSON object")
    return parsed


def _strict_realpath(path: str) -> str:
    return str(Path(path).resolve(strict=True))


def project_dir(
    data: Mapping[str, Any] | None,
    *,
    env: Mapping[str, str] | None = None,
    cwd: Callable[[], str] = os.getcwd,
    realpath: Callable[[str], str] = _strict_realpath,
    prefer: str | None = None,
) -> str:
    """Real project directory: CLAUDE_PROJECT_DIR, event cwd, process cwd; `prefer="cwd"` puts the event cwd first.

    Raises FileNotFoundError when the directory does not exist.
    """
    environment = os.environ if env is None else env
    value = (data or {}).get("cwd")
    from_input = value if isinstance(value, str) else ""
    from_env = environment.get("CLAUDE_PROJECT_DIR", "")
    first = [from_input, from_env] if prefer == "cwd" else [from_env, from_input]
    return realpath(next((p for p in first if p), "") or cwd())


def context_output(event: str, text: str, extra: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Hook output that adds context for Claude, capped at MAX characters; extra top-level fields go in `extra`."""
    return {**(extra or {}), "hookSpecificOutput": {"hookEventName": event, "additionalContext": text[:MAX]}}


def stop_output(system_message: str, reason: str) -> dict[str, Any]:
    """Stop hook output that continues Claude with `reason` as context; the transcript shows no hook error."""
    return context_output("Stop", reason, {"systemMessage": system_message})


@dataclass
class Result:
    """Outcome of a spawned process; `error` is set when it could not run or timed out (status is then None)."""

    status: int | None
    stdout: bytes = b""
    stderr: bytes = b""
    error: BaseException | None = field(default=None)

    @property
    def out(self) -> str:
        return self.stdout.decode("utf-8", errors="replace")

    @property
    def err(self) -> str:
        return self.stderr.decode("utf-8", errors="replace")

    @property
    def ok(self) -> bool:
        return self.error is None and self.status == 0


def spawn(
    cmd: str,
    args: list[str],
    cwd: str,
    timeout: float,
    env: Mapping[str, str] | None = None,
) -> Result:
    """Run `[cmd, *args]` in `cwd` with raw byte output (no newline translation).

    A missing command is reported as an `error`, a timeout as a `TimeoutError`.
    """
    try:
        done = subprocess.run(
            [cmd, *args], cwd=cwd, capture_output=True, timeout=timeout, env=dict(env) if env else None, check=False
        )
    except subprocess.TimeoutExpired as err:
        return Result(None, err.stdout or b"", err.stderr or b"", TimeoutError(f"timed out after {timeout}s"))
    except OSError as err:
        return Result(None, error=err)
    return Result(done.returncode, done.stdout, done.stderr)
