"""Parse a `cdk:plan-implementer` Return report and find why it cannot be accepted (missing or failing proof).

A format check on the report text only: the parent re-runs the proof commands and treats `Proof:` as a claim. Not a CLI.
"""

from __future__ import annotations

import re
from typing import Any

STATUS = re.compile(r"^Status:\s*(done|partial|blocked)\b", re.MULTILINE)
PROOF_START = re.compile(r"^Proof:\s*$", re.MULTILINE)
SECTION_END = re.compile(r"^(?:Pinned|REQUIRES_REVIEW|Deviations|Self-check|Question):", re.MULTILINE)
PROOF_LINE = re.compile(r"^\s*-\s*(tests|lint):\s*(.+?)\s*$", re.MULTILINE)
EXIT = re.compile(r"exit\s+([0-9]+)")
SKIPPED = re.compile(r"skipped\s*\(.+\)")


def parse_report(text: str) -> dict[str, Any]:
    """Return `{"status", "proof"}`: the Status word (or None) and the `Proof:` entries (name, exit, skipped, raw)."""
    found = STATUS.search(text)
    start = PROOF_START.search(text)
    proof: list[dict[str, Any]] = []
    if start:
        tail = text[start.start() :]
        end = SECTION_END.search(tail)
        section = tail[: end.start()] if end else tail
        for match in PROOF_LINE.finditer(section):
            name, raw = match.group(1), match.group(2)
            code = EXIT.fullmatch(raw)
            skipped = bool(SKIPPED.fullmatch(raw))
            proof.append({"name": name, "exit": int(code.group(1)) if code else None, "skipped": skipped, "raw": raw})
    return {"status": found.group(1) if found else None, "proof": proof}


def problems(text: str) -> list[str]:
    """Return the reasons a report is rejected.

    Empty for a blocked report, a `Question:`-only stop (nothing was edited), or one whose `tests` and `lint` proof
    all passed or was skipped with a reason.
    """
    parsed = parse_report(text)
    status, proof = parsed["status"], parsed["proof"]
    if status == "blocked":
        return []
    if (
        status is None
        and re.search(r"^Question:", text, re.MULTILINE)
        and not re.search(r"^Changed:", text, re.MULTILINE)
    ):
        return []
    if not proof:
        return ["the report has no `Proof:` entries (`- tests: exit <n>`, `- lint: exit <n>`)"]
    missing = [
        f"the `Proof:` section has no `{name}` entry"
        for name in ("tests", "lint")
        if not any(entry["name"] == name for entry in proof)
    ]
    found: list[str] = []
    for entry in proof:
        if entry["skipped"] or entry["exit"] == 0:
            continue
        if entry["exit"] is None:
            found.append(f'`Proof:` {entry["name"]} entry "{entry["raw"]}" is not `exit <n>` or `skipped (<reason>)`')
        else:
            found.append(f"`Proof:` {entry['name']} exited {entry['exit']}")
    return [*missing, *found]
