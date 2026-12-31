"""Policy: the posting skills write scratch files only in a folder made by the current run."""

from __future__ import annotations

import re

import pytest
from support import ROOT, eval_case

COMMAND = (
    "`mktemp -d '<scratchpad>/cdk.XXXXXX'`, or `mktemp -d` when the session has no scratchpad "
    "or its path holds `'` or a newline"
)
GRANTS = ["Bash(mktemp -d)", "Bash(mktemp -d '*/cdk.XXXXXX')", 'Bash(mktemp -d "*/cdk.XXXXXX")']
MAKE = (
    "Run `scratch-dir` once per run, before the first scratch file, and wait for its output. "
    "Run the command alone, exactly as written, with no `mkdir` or `&&` joined to it."
)
USE = "Write every scratch file of the run in that folder, never in a folder or file of an earlier run."
WAIT = (
    "Send a command that reads a scratch file only after its Write succeeded, "
    "never in the same response as a Write call, even when asked to."
)
FULL = (MAKE, USE, WAIT)


def step(number: int) -> str:
    return rf"^{number}\. \*\*[\s\S]*?(?=^\d+\. |^## )"


def heading(title: str) -> str:
    return rf"^## {title}\n[\s\S]*?(?=^## |\Z)"


ISSUE = [
    ("SKILL.md", step(6), (MAKE,)),
    ("SKILL.md", step(7), (USE, WAIT, "`Stopped: 7: scratch file not written`")),
]
OPEN = [
    ("SKILL.md", step(4), (MAKE,)),
    ("SKILL.md", step(5), (USE, WAIT, "`Stopped: 5: scratch file not written`")),
    ("SKILL.md", step(7), (USE, WAIT, "`Stopped: 7: scratch file not written`")),
]
MERGE = [("references/gates.md", heading("Emergency merge"), (*FULL, "A failed Write → do not post"))]
ADDRESS = [
    ("references/flow.md", heading("Spec"), (*FULL, "`Stopped: 3: scratch file not written`")),
    ("references/flow.md", heading("Reply"), (*FULL, "A failed Write → do not post")),
]
REVIEW = [
    ("references/resolve.md", heading("Pre-flight"), (MAKE, USE, "`Stopped: <step>: scratch file not written`")),
    ("references/threads.md", heading("[^\n]*"), ("`scratch-dir`",)),
    ("references/analyze.md", heading("Scratch"), ("`scratch-dir`", "scratch file not written")),
    ("references/post.md", heading("Summary comment"), (WAIT, "scratch file not written")),
]
ITEMS = [
    ("SKILL.md", step(8), (MAKE,)),
    ("SKILL.md", step(9), (USE, WAIT, "`Stopped: 9: scratch file not written`")),
]
SKILLS = {
    "create-github-issue": ISSUE,
    "create-gitlab-issue": ISSUE,
    "open-github-pull-request": OPEN,
    "open-gitlab-merge-request": OPEN,
    "merge-github-pull-request": MERGE,
    "merge-gitlab-merge-request": MERGE,
    "address-github-pull-request-review": ADDRESS,
    "address-gitlab-merge-request-review": ADDRESS,
    "review-github-pull-request": REVIEW,
    "review-gitlab-merge-request": REVIEW,
    "manage-github-project-items": ITEMS,
}
COMMAND_FILES = {"manage-github-project-items": "references/command-cookbook.md"}
WRITING_SECTIONS = [(skill, *section) for skill, sections in SKILLS.items() for section in sections]


def read(skill: str, path: str) -> str:
    return (ROOT / "skills" / skill / path).read_text(encoding="utf-8")


@pytest.mark.parametrize("skill", SKILLS)
def test_commands_define_scratch_dir(skill: str) -> None:
    # Arrange
    text = read(skill, COMMAND_FILES.get(skill, "references/commands.md"))

    # Act
    rows = [line for line in text.splitlines() if line.startswith("| `scratch-dir` ")]

    # Assert
    assert len(rows) == 1
    assert COMMAND in rows[0]


@pytest.mark.parametrize("skill", SKILLS)
def test_allowed_tools_grant_only_the_three_mktemp_forms(skill: str) -> None:
    # Arrange
    line = next(line for line in read(skill, "SKILL.md").splitlines() if line.startswith("allowed-tools:"))
    value = line.removeprefix("allowed-tools:").strip()
    if value.startswith("'"):
        value = value[1:-1].replace("''", "'")

    # Act
    grants = re.findall(r"Bash\(mktemp[^)]*\)", value)

    # Assert
    assert grants == GRANTS


@pytest.mark.parametrize(("skill", "path", "pattern", "expected"), WRITING_SECTIONS)
def test_writing_step_states_the_rules(skill: str, path: str, pattern: str, expected: tuple[str, ...]) -> None:
    # Arrange
    text = read(skill, path)

    # Act
    sections = "\n".join(re.findall(pattern, text, re.MULTILINE))

    # Assert
    assert [phrase for phrase in expected if phrase not in sections] == []


@pytest.mark.parametrize("skill", SKILLS)
def test_no_fixed_scratch_folder(skill: str) -> None:
    # Arrange
    paths = sorted((ROOT / "skills" / skill).rglob("*.md"))

    # Act
    found = [p.name for p in paths if re.search(r"review-<(n|iid)>", p.read_text(encoding="utf-8"))]

    # Assert
    assert found == []


@pytest.mark.parametrize("skill", SKILLS)
def test_evals_hold_the_stale_scratch_file_case(skill: str) -> None:
    # Arrange
    skill_dir = f"skills/{skill}"

    # Act
    case = eval_case(skill_dir, "stale-scratch-file")

    # Assert
    assert "old file is unchanged" in case
    assert "same response" in case
