"""Policy pins for open items in skill text, one project rule, and one project skill."""

import re

import pytest
from support import ROOT


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


PINS = {
    "review-commits-deleted-and-renamed": (
        "skills/review-code-changes/SKILL.md",
        "each tracked file such a run deleted or renamed inside the write scope (both sides of a rename)",
    ),
    "git-verify-prints-g": (".claude/rules/git.md", "`git log -1 --format='%G?'` prints `G` on your own commits"),
    "release-records-branch-at-step-2": (".claude/skills/release-plugin/SKILL.md", "| 2    | `branch`            |"),
    "release-records-branch-after-switch": (
        ".claude/skills/release-plugin/SKILL.md",
        "Record the branch in effect after the switch",
    ),
    "swarm-rules-harden-added-service": (
        "skills/build-docker-swarm-compose/SKILL.md",
        "a service the run adds is hardened as in create mode",
    ),
    "swarm-draft-hardens-added-service": (
        "skills/build-docker-swarm-compose/references/flow.md",
        "a service the run adds (not in the existing stack file) is hardened as in create mode",
    ),
    "swarm-clarify-asks-added-service": (
        "skills/build-docker-swarm-compose/references/flow.md",
        "A service the run adds to the stack file always gets the per-service hardening questions",
    ),
    "swarm-clarify-asks-added-service-resources": (
        "skills/build-docker-swarm-compose/references/flow.md",
        "as in create mode, plus the resources question of group 5 (only resources, not mode, placement, or replicas)",
    ),
    "swarm-draft-asks-added-service-resources": (
        "skills/build-docker-swarm-compose/references/flow.md",
        "per-service hardening questions, the group 5 resources question only, and Required hardening",
    ),
    "swarm-brief-hardens-added-service": (
        "skills/build-docker-swarm-compose/references/briefs.md",
        "update mode: every service the run adds",
    ),
    "nextjs-tooling-only-package-stops": (
        "skills/setup-nextjs-app/references/nextjs.md",
        "with no `next` dependency is such a collision, a tooling-only one included",
    ),
    "triage-item-link-only": (
        "skills/triage-github-project-items/SKILL.md",
        "triage only that item, never the untriaged list",
    ),
    "gitlab-mr-files-overflow": (
        "skills/open-gitlab-merge-request/references/commands.md",
        "The MCP stats list can be truncated: `diffsOverflow` true in the response → run the Command instead",
    ),
    "push-tags-unquoted-script": (
        "skills/push-tags/references/commands.md",
        "`python3 ${CLAUDE_SKILL_DIR}/scripts/tag_diff.py '<root>' '<remote>'`",
    ),
}

STALE = {
    "git-show-signature": (".claude/rules/git.md", "--show-signature"),
    "push-tags-quoted-script": ("skills/push-tags/references/commands.md", '"${CLAUDE_SKILL_DIR}'),
    "release-branch-from-step-1-only": (
        ".claude/skills/release-plugin/SKILL.md",
        "`branch` the branch from step 1 that",
    ),
}


@pytest.mark.parametrize(("path", "phrase"), PINS.values(), ids=PINS.keys())
def test_keeps_the_rule(path, phrase):
    # Arrange
    text = read(path)
    # Act
    found = phrase in text
    # Assert
    assert found, f"{path} lacks: {phrase}"


@pytest.mark.parametrize(("path", "phrase"), STALE.values(), ids=STALE.keys())
def test_drops_the_old_wording(path, phrase):
    # Arrange
    text = read(path)
    # Act
    found = phrase in text
    # Assert
    assert not found, f"{path} still holds: {phrase}"


def test_push_tags_command_matches_its_allowed_tools_pattern():
    # Arrange
    skill = read("skills/push-tags/SKILL.md")
    commands = read("skills/push-tags/references/commands.md")
    # Act
    row = re.search(r"^\| `tag-diff` \| `(python3 \S+) ", commands, re.MULTILINE)
    # Assert
    assert row, "tag-diff row missing"
    assert f"Bash({row.group(1)} *)" in skill
