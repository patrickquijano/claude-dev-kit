import re
from pathlib import Path

import pytest
from support import ROOT

SKILLS_DIR = ROOT / "skills"
# The docs snapshot records Claude Code's own tool names, which a subagent never gets.
DOC_FACTS = str(Path("build-subagent") / "references" / "docs-snapshot.md")
REMOVED = [
    re.compile(r"--no-plan", re.IGNORECASE),
    re.compile(r"EnterPlanMode"),
    re.compile(r"ExitPlanMode"),
    re.compile(r"plan mode", re.IGNORECASE),
]
NAMES = sorted(entry.name for entry in SKILLS_DIR.iterdir() if entry.is_dir())


def hint_of(content):
    match = re.search(r"^argument-hint:\s*(.*)$", content, re.MULTILINE)
    return match.group(1) if match else ""


def files_under(directory):
    found = []
    for entry in directory.iterdir():
        if entry.is_dir():
            found.extend(files_under(entry))
        else:
            found.append(entry)
    return found


def body_of(content):
    return re.sub(r"\A---\n.*?\n---\n", "", content, count=1, flags=re.DOTALL)


@pytest.mark.parametrize("name", NAMES)
class TestBypassFlags:
    def test_argument_hint_has_yes(self, name):
        # Arrange
        content = (SKILLS_DIR / name / "SKILL.md").read_text(encoding="utf-8")
        hint = hint_of(content)
        # Act
        has_yes = "--yes" in hint
        # Assert
        assert has_yes, f"argument-hint: {hint}"

    def test_body_implements_yes(self, name):
        # Arrange
        content = (SKILLS_DIR / name / "SKILL.md").read_text(encoding="utf-8")
        text = body_of(content)
        # Act
        mentions_yes = "`--yes`" in text
        # Assert
        assert mentions_yes, "body never mentions `--yes`"

    def test_has_no_plan_mode_or_no_plan_flag(self, name):
        # Arrange
        files = [
            file
            for file in files_under(SKILLS_DIR / name)
            if re.search(r"\.(md|mjs|txt|ya?ml)\Z", file.name) and not str(file).endswith(DOC_FACTS)
        ]
        # Act
        hits = []
        for file in files:
            text = file.read_text(encoding="utf-8")
            hits.extend(f"{file}: {pattern.pattern}" for pattern in REMOVED if pattern.search(text))
        # Assert
        assert hits == []
