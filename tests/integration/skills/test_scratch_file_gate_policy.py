"""Policy: the ten posting skills, and no other skill, register the scratch-file gate hook."""

from __future__ import annotations

import re

import pytest
from support import ROOT, eval_case

SCRIPT = "hooks/scratch_file_gate.py"
BLOCK = f"""hooks:
  PreToolUse:
    - matcher: Bash
      hooks:
        - type: command
          command: python3
          args: ['${{CLAUDE_PLUGIN_ROOT}}/{SCRIPT}']
          timeout: 10
"""
SKILLS = (
    "address-github-pull-request-review",
    "address-gitlab-merge-request-review",
    "create-github-issue",
    "create-gitlab-issue",
    "merge-github-pull-request",
    "merge-gitlab-merge-request",
    "open-github-pull-request",
    "open-gitlab-merge-request",
    "review-github-pull-request",
    "review-gitlab-merge-request",
)


def frontmatter(skill: str) -> str:
    text = (ROOT / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
    return re.match(r"\A---\n(.*?\n)---\n", text, re.DOTALL).group(1)


@pytest.mark.parametrize("skill", SKILLS)
def test_posting_skill_registers_the_gate(skill):
    # Act
    block = re.search(r"^hooks:\n(?: .*\n)+", frontmatter(skill), re.MULTILINE)

    # Assert
    assert block is not None
    assert block.group(0) == BLOCK


def test_no_other_skill_registers_the_gate():
    # Act
    registered = {
        path.parent.name for path in (ROOT / "skills").glob("*/SKILL.md") if SCRIPT in path.read_text("utf-8")
    }

    # Assert
    assert registered == set(SKILLS)


def test_registered_script_exists_and_the_plugin_adds_no_global_hook():
    # Act
    script, plugin_wide = (ROOT / SCRIPT), (ROOT / "hooks" / "hooks.json")

    # Assert
    assert script.is_file()
    assert not plugin_wide.exists()


@pytest.mark.parametrize("skill", SKILLS)
def test_skill_has_a_blocked_post_eval_case(skill):
    # Act
    row = eval_case(f"skills/{skill}", "stale-file-blocked")

    # Assert
    assert "cdk scratch-file-gate:" in row
    assert "new `scratch-dir` folder" in row
