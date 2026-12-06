#!/usr/bin/env python3
"""Claude Code status line.

Reads the session JSON from stdin and prints one line:
  dir | git:(branch) x | tokens / window (ctx%) / auto-compact (compact%) | model effort | 5h ... | 7d ...
Segments whose data is unavailable are omitted. Set NO_COLOR to drop the color escapes. Exit 0, or 1 on a crash.
"""

from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path, PurePath
from typing import Any

LABEL = "statusline"
COLOR = {
    "bold": "\x1b[1m",
    "dim": "\x1b[2m",
    "cyan": "\x1b[36m",
    "magenta": "\x1b[35m",
    "blue": "\x1b[34m",
    "green": "\x1b[32m",
    "yellow": "\x1b[33m",
    "orange": "\x1b[38;5;208m",
    "red": "\x1b[31m",
    "branch": "\x1b[38;5;205m",
    "reset": "\x1b[0m",
}
SECONDS_PER_MINUTE = 60
SECONDS_PER_HOUR = 60 * SECONDS_PER_MINUTE
SECONDS_PER_DAY = 24 * SECONDS_PER_HOUR
MIN_COMPACT_WINDOW = 100_000
GRADIENT_STOPS = [
    (64, 192, 87),  # green
    (232, 190, 40),  # yellow
    (240, 130, 40),  # orange
    (225, 70, 60),  # red
]
MODEL_FAMILY_RGB = {
    "opus": (167, 139, 250),  # violet
    "sonnet": (96, 165, 250),  # blue
    "haiku": (45, 212, 191),  # teal
}
EFFORT_GRADIENT_PERCENTAGE = {"low": 0, "medium": 25, "high": 50, "xhigh": 75, "max": 100}
TOKEN_COUNT = re.compile(r"\s*(\d+\.\d+|\d+)\s*([kKmM]?)\s*", re.ASCII)
TOKEN_MULTIPLIER = {"": 1, "k": 1_000, "m": 1_000_000}
BIDI_AND_SEPARATORS = {0x200E, 0x200F, 0x061C, 0x2028, 0x2029}


class GitUnavailableError(Exception):
    """git is missing, timed out, or exited non-zero: there is no branch here."""


def paint(text: str, styles: Sequence[str] = (), env: Mapping[str, str] | None = None) -> str:
    """Wrap `text` in the styles and a reset; plain text when NO_COLOR is set and not empty."""
    if (os.environ if env is None else env).get("NO_COLOR"):
        return text
    return f"{''.join(styles)}{text}{COLOR['reset']}"


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _get(obj: object, key: str) -> Any:
    """`obj[key]` for a dict, else None (the optional-chaining read)."""
    return obj.get(key) if isinstance(obj, dict) else None


def _js_round(value: float) -> int:
    """Round half up, like `Math.round`."""
    return math.floor(value + 0.5)


def _to_fixed(value: float, digits: int) -> Decimal:
    """`value` rounded half up to `digits` decimals, like `Number.prototype.toFixed`."""
    return Decimal(value).quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP)


def _clean(value: object) -> str:
    """Drop control characters, bidi marks and overrides, and line separators so payload text cannot inject escapes."""

    def keep(character: str) -> bool:
        code = ord(character)
        is_control = code <= 31 or 127 <= code <= 159
        is_bidi = 0x202A <= code <= 0x202E or 0x2066 <= code <= 0x2069 or code in BIDI_AND_SEPARATORS
        return not is_control and not is_bidi

    return "".join(c for c in str(value) if keep(c))


def format_tokens(tokens: float) -> str:
    """Format a token count: 999, 1.23k, 12.3k, 123k, 1M, 1.23M, 12.3M, choosing the tier on the rounded value."""
    count = _js_round(tokens)
    if count < 1_000:
        return str(count)
    thousands = count / 1_000
    if _to_fixed(thousands, 2) < 10:
        return f"{_to_fixed(thousands, 2)}k"
    if _to_fixed(thousands, 1) < 100:
        return f"{_to_fixed(thousands, 1)}k"
    if _to_fixed(thousands, 0) < 1_000:
        return f"{_to_fixed(thousands, 0)}k"
    millions = count / 1_000_000
    digits = 2 if _to_fixed(millions, 2) < 10 else 1
    return f"{format(_to_fixed(millions, digits).normalize(), 'f')}M"


def token_color(tokens: float) -> str:
    """Color tier for a token count."""
    if tokens < 50_000:
        return COLOR["green"]
    if tokens < 100_000:
        return COLOR["yellow"]
    if tokens < 150_000:
        return COLOR["orange"]
    return COLOR["red"]


def gradient_color(percentage: float) -> str:
    """Smooth green, yellow, orange, red truecolor escape for 0..100 (input is clamped)."""
    clamped = min(100, max(0, percentage))
    position = (clamped / 100) * (len(GRADIENT_STOPS) - 1)
    index = min(math.floor(position), len(GRADIENT_STOPS) - 2)
    fraction = position - index
    start, end = GRADIENT_STOPS[index], GRADIENT_STOPS[index + 1]
    r, g, b = (_js_round(a + (z - a) * fraction) for a, z in zip(start, end, strict=True))
    return f"\x1b[38;2;{r};{g};{b}m"


def model_color(display_name: object) -> str:
    """Truecolor escape for the model family in the display name; unknown families stay blue."""
    name = str(display_name).lower()
    family = next((candidate for candidate in MODEL_FAMILY_RGB if candidate in name), None)
    if family is None:
        return COLOR["blue"]
    return f"\x1b[38;2;{';'.join(str(c) for c in MODEL_FAMILY_RGB[family])}m"


def effort_color(level: str) -> str:
    """Gradient color for a known effort level; unknown levels fall back to dim."""
    if level not in EFFORT_GRADIENT_PERCENTAGE:
        return COLOR["dim"]
    return gradient_color(EFFORT_GRADIENT_PERCENTAGE[level])


def format_time_left(seconds_left: float, allow_days: bool) -> str:
    """Time left until a reset, floored to whole minutes: `{d}d {h}h {m}m left`, `{h}h {m}m left`, or `{m}m left`.

    Days are used only when `allow_days` is set and at least a day remains.
    """
    total = max(0, math.floor(seconds_left))
    minutes = (total % SECONDS_PER_HOUR) // SECONDS_PER_MINUTE
    if allow_days and total >= SECONDS_PER_DAY:
        days = total // SECONDS_PER_DAY
        hours = (total % SECONDS_PER_DAY) // SECONDS_PER_HOUR
        return f"{days}d {hours}h {minutes}m left"
    if total >= SECONDS_PER_HOUR:
        return f"{total // SECONDS_PER_HOUR}h {minutes}m left"
    return f"{minutes}m left"


def _run_git(args: Sequence[str]) -> str:
    """Stdout of a git run; raises GitUnavailableError for a missing git, a timeout, or a non-zero exit."""
    exe = shutil.which("git") or "git"
    try:
        res = subprocess.run(
            [exe, *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1, check=False
        )
    except (FileNotFoundError, subprocess.TimeoutExpired) as err:
        raise GitUnavailableError(type(err).__name__) from err
    if res.returncode != 0:
        raise GitUnavailableError(f"git exited {res.returncode}")
    return res.stdout.strip()


def git_branch(directory: str | None, run: Callable[[Sequence[str]], str] = _run_git) -> str | None:
    """The current branch, the short hash on a detached HEAD, or None when git or the directory is unavailable."""
    if not directory:
        return None
    base = ["-C", directory, "--no-optional-locks"]
    try:
        return run([*base, "symbolic-ref", "--short", "HEAD"])
    except GitUnavailableError:
        pass
    try:
        return run([*base, "rev-parse", "--short", "HEAD"])
    except GitUnavailableError:
        return None


def git_dirty(directory: str | None, run: Callable[[Sequence[str]], str] = _run_git) -> bool:
    """True when the working tree has uncommitted changes; a missing git or a timeout means clean."""
    if not directory:
        return False
    try:
        return run(["-C", directory, "--no-optional-locks", "status", "--porcelain"]) != ""
    except GitUnavailableError:
        return False


def _parse_token_count(value: Any) -> int | float | None:
    """Parse an integer with an optional k/m suffix (for example 200k, 1M)."""
    if _is_number(value):
        return value
    if not isinstance(value, str):
        return None
    match = TOKEN_COUNT.fullmatch(value)
    if not match:
        return None
    return _js_round(float(match[1]) * TOKEN_MULTIPLIER[match[2].lower()])


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _read_settings(env: Mapping[str, str], read: Callable[[Path], str]) -> dict[str, Any]:
    """Read `~/.claude/settings.json`; a missing or malformed file means no settings."""
    home = env.get("HOME")
    if not home:
        return {}
    try:
        settings = json.loads(read(Path(home) / ".claude" / "settings.json"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}
    return settings if isinstance(settings, dict) else {}


def auto_compact_limit(
    window_size: Any,
    env: Mapping[str, str] | None = None,
    read: Callable[[Path], str] = _read_text,
) -> int | float | None:
    """The token count at which auto-compact triggers, or None when auto-compact is off.

    That is the configured window capped at the context window, or the context window when none is configured.
    """
    env = os.environ if env is None else env
    settings = _read_settings(env, read)
    if settings.get("autoCompactEnabled") is False or env.get("DISABLE_AUTO_COMPACT") == "1":
        return None
    known = window_size if _is_number(window_size) and window_size > 0 else None
    configured = _parse_token_count(env.get("CLAUDE_CODE_AUTO_COMPACT_WINDOW"))
    if configured is None:
        configured = _parse_token_count(settings.get("autoCompactWindow"))
    if configured is None or configured < MIN_COMPACT_WINDOW:
        return known
    return configured if known is None else min(configured, known)


def _context_segment(
    tokens: Any,
    window_size: Any,
    context_percentage: Any,
    compact_limit: Any,
    color: Callable[..., str],
) -> str:
    """The context-usage segment (tokens, window, percentage, auto-compact limit), or '' when nothing is known."""
    if not any(_is_number(v) for v in (tokens, window_size, context_percentage, compact_limit)):
        return ""
    used = tokens if _is_number(tokens) else 0
    context_color = gradient_color(context_percentage) if _is_number(context_percentage) else token_color(used)
    text = format_tokens(used)
    if _is_number(window_size):
        text += f" / {format_tokens(window_size)}"
    if _is_number(context_percentage):
        text += f" ({_js_round(context_percentage)}%)"
    segment = color(text, COLOR["bold"], context_color)
    if _is_number(compact_limit):
        compact_text = format_tokens(compact_limit)
        if compact_limit > 0:
            compact_text += f" ({_js_round(used / compact_limit * 100)}%)"
        compact_color = gradient_color(used / compact_limit * 100) if compact_limit > 0 else context_color
        segment += f" {color('/', COLOR['dim'])} {color(compact_text, COLOR['bold'], compact_color)}"
    return segment


def _rate_limit_segments(
    window: Any, label: str, allow_days: bool, now_seconds: float, window_seconds: float, color: Callable[..., str]
) -> list[str]:
    parts: list[str] = []
    resets_at = _get(window, "resets_at")
    used_percentage = _get(window, "used_percentage")
    # A window past its reset carries a stale percentage, so drop it entirely.
    if _is_number(resets_at) and resets_at <= now_seconds:
        return []
    if _is_number(used_percentage):
        parts.append(color(f"{_js_round(used_percentage)}%", COLOR["bold"], gradient_color(used_percentage)))
    if _is_number(resets_at):
        seconds_left = resets_at - now_seconds
        remaining = min(1, max(0, seconds_left / window_seconds)) * 100
        parts.append(color(format_time_left(seconds_left, allow_days), gradient_color(remaining)))
    return [color(" - ", COLOR["dim"]).join([color(label, COLOR["dim"]), *parts])] if parts else []


def render(
    data: object,
    now_seconds: float | None = None,
    branch: Callable[[str | None], str | None] = git_branch,
    dirty: Callable[[str | None], bool] = git_dirty,
    env: Mapping[str, str] | None = None,
    limit: Callable[[Any], int | float | None] | None = None,
) -> str:
    """The status line for the session payload `data`."""
    env = os.environ if env is None else env
    now = time.time() if now_seconds is None else now_seconds
    limit_of = limit or (lambda size: auto_compact_limit(size, env))
    payload = data if isinstance(data, dict) else {}
    segments: list[str] = []

    def color(text: str, *styles: str) -> str:
        return paint(text, styles, env)

    reported = _get(payload.get("workspace"), "current_dir")
    if reported is None:
        reported = payload.get("cwd")
    directory = reported if isinstance(reported, str) else None

    if directory:
        segments.append(color(_clean(PurePath(directory).name), COLOR["bold"], COLOR["cyan"]))

    branch_name = branch(directory)
    if branch_name:
        dirty_mark = f" {color('✗', COLOR['yellow'])}" if dirty(directory) else ""
        segments.append(
            f"{color('git:(', COLOR['magenta'])}{color(_clean(branch_name), COLOR['bold'], COLOR['branch'])}"
            f"{color(')', COLOR['magenta'])}{dirty_mark}"
        )

    context_window = payload.get("context_window")
    context_window = context_window if isinstance(context_window, dict) else {}
    tokens = context_window.get("total_input_tokens")
    window_size = context_window.get("context_window_size")
    compact_limit = limit_of(window_size)

    context_percentage = context_window.get("used_percentage")
    if not _is_number(context_percentage) and _is_number(tokens) and _is_number(window_size) and window_size > 0:
        context_percentage = tokens / window_size * 100

    context_text = _context_segment(tokens, window_size, context_percentage, compact_limit, color)
    if context_text:
        segments.append(context_text)

    model_parts: list[str] = []
    display_name = _get(payload.get("model"), "display_name")
    if display_name:
        name = _clean(display_name)
        model_parts.append(color(name, COLOR["bold"], model_color(name)))
    effort_level = _get(payload.get("effort"), "level")
    if effort_level:
        level = _clean(effort_level)
        model_parts.append(color(level, effort_color(level)))
    if model_parts:
        segments.append(" ".join(model_parts))

    separator = f" {color('│', COLOR['dim'])} "
    rate_limits = payload.get("rate_limits")
    limits = [
        *_rate_limit_segments(_get(rate_limits, "five_hour"), "5h", False, now, 5 * SECONDS_PER_HOUR, color),
        *_rate_limit_segments(_get(rate_limits, "seven_day"), "7d", True, now, 7 * SECONDS_PER_DAY, color),
    ]
    if limits:
        segments.append(separator.join(limits))

    return separator.join(segments)


def _read_stdin() -> str:
    return sys.stdin.buffer.read().decode("utf-8", errors="replace")


def _write_stdout(text: str) -> None:
    sys.stdout.buffer.write(text.encode("utf-8"))
    sys.stdout.buffer.flush()


@dataclass
class Deps:
    """Side effects, replaced by stubs in tests."""

    read_stdin: Callable[[], str] = _read_stdin
    write: Callable[[str], None] = _write_stdout
    render: Callable[[object], str] = render


def main(deps: Deps | None = None) -> int:
    """Render the status line for the stdin payload; an unparseable payload renders as an empty one."""
    d = deps or Deps()
    try:
        data = json.loads(d.read_stdin() or "{}")
    except json.JSONDecodeError:
        # Render whatever is derivable from an empty payload rather than crash the status line.
        data = {}
    d.write(d.render(data))
    return 0


def entry() -> int:
    """Error boundary: an unexpected error prints one stderr line and exits 1."""
    try:
        return main()
    except Exception as err:
        print(f"{LABEL}: {str(err).splitlines()[0][:300] if str(err) else type(err).__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(entry())
