import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]

TRIAGE = "skills/triage-github-project-items"
REFINE = "skills/refine-github-project-backlog"
LINTERS_GRILL = "skills/setup-linters/references/grill.md"
SPEC_KIT = "skills/setup-spec-kit/SKILL.md"
SWARM_FLOW = "skills/build-docker-swarm-compose/references/flow.md"

RULE_PINS = {
    "draft-assignee-node-id": (
        f"{TRIAGE}/references/command-cookbook.md",
        '`gh api "users/$LOGIN" --jq .node_id` before the mutation; no named login → leave it blank',
    ),
    "draft-assignee-candidate": (
        f"{TRIAGE}/references/triage-rules.md",
        "its only candidate is a login the user names",
    ),
    "ask-score-band": (
        f"{TRIAGE}/references/triage-rules.md",
        "- Ask when the top option scores 40 to 59, or 40 or more with two options within twenty points",
    ),
    "truncated-example-cap": (f"{TRIAGE}/SKILL.md", "Truncated: yes (500 read)"),
    "issue-project-item-id": (
        f"{REFINE}/references/command-cookbook.md",
        "projectItems(first:20){nodes{id project{",
    ),
    "no-github-origin": (
        f"{REFINE}/SKILL.md",
        "for a new story offer only `Create as draft` | `Keep as text` at step 7",
    ),
    "type-question-not-counted": (f"{REFINE}/SKILL.md", "The type question does not count."),
    "yes-no-project-step": (f"{REFINE}/SKILL.md", "because choosing one would be a guess. A failed check"),
    "linters-fixed-recommended": (
        LINTERS_GRILL,
        "- A Recommended option fixed by SKILL.md or a reference overrides this section.",
    ),
    "linters-no-extra-goal-ask": (
        LINTERS_GRILL,
        "- No stated goals → take the criteria from the repo facts; ask nothing extra.",
    ),
    "failed-plan-not-nothing-to-do": (SPEC_KIT, "A failed extension plan (`ok: false`) is never `nothing-to-do`"),
    "swarm-existing-network-unchanged": (
        SWARM_FLOW,
        "Hardening an added service never changes an existing network or volume",
    ),
}

EVAL_PINS = [
    (TRIAGE, "draft-assignee", "--jq .node_id` runs before the mutation"),
    (TRIAGE, "draft-assignee-no-login", "no draft assignee mutation"),
    (TRIAGE, "low-score-left-blank", "no Priority write for #9"),
    (REFINE, "issue-project-field-item-id", "query selects `id`"),
    (REFINE, "new-story-no-github-origin", "only `Create as draft` and `Keep as text` are offered"),
    (REFINE, "type-question-not-counted", "not counted in the 3 rounds"),
    ("skills/setup-linters", "keep-stays-recommended", "`Keep` is marked Recommended"),
    ("skills/setup-spec-kit", "plan-extensions-fails", "`Result: done`, never `nothing-to-do`"),
    ("skills/build-docker-swarm-compose", "update-hardens-added-service", "No existing network or volume changes"),
]


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def eval_case(skill, case_id):
    name = re.escape(case_id)
    pattern = rf"^(?:\| {name} \|.*|id: {name}\n(?:.+\n)+)"
    match = re.search(pattern, read(f"{skill}/references/evals.md"), re.MULTILINE)
    return match.group(0) if match else ""


class TestAuditFailFixes:
    @pytest.mark.parametrize(("path", "phrase"), RULE_PINS.values(), ids=RULE_PINS.keys())
    def test_keeps_the_rule(self, path, phrase):
        # Arrange
        text = read(path)
        # Act
        found = phrase in text
        # Assert
        assert found, f"{path} lost: {phrase}"

    @pytest.mark.parametrize(("skill", "case_id", "phrase"), EVAL_PINS)
    def test_eval_case_states_the_outcome(self, skill, case_id, phrase):
        # Arrange
        case = eval_case(skill, case_id)
        # Act
        found = phrase in case
        # Assert
        assert found, f"{skill} eval {case_id} lacks: {phrase}"
