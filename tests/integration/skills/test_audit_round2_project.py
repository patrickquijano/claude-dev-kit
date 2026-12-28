import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]

MANAGE = "skills/manage-github-project-items"
TRIAGE = "skills/triage-github-project-items"
REFINE = "skills/refine-github-project-backlog"

RULE_PINS = {
    "triage-empty-fields-only": (
        f"{TRIAGE}/SKILL.md",
        (
            "Propose only fields that are empty on the item; never change or add to a value already set, "
            "assignees included."
        ),
    ),
    "triage-read-issue-field-priority": (
        f"{TRIAGE}/SKILL.md",
        (
            "A Priority that is an issue field may be absent from the list output, so read it per issue "
            "(cookbook, List untriaged items) before treating it as empty."
        ),
    ),
    "triage-rules-keep-values": (
        f"{TRIAGE}/references/triage-rules.md",
        (
            "\n- A listed item keeps every value it already holds, assignees included, because someone chose it: "
            "only its empty fields get a proposal.\n"
        ),
    ),
    "manage-example-optional-section": (f"{MANAGE}/SKILL.md", "\nOpen: Acceptance criteria: None, not given\n"),
    "manage-headless-no-project": (
        f"{MANAGE}/SKILL.md",
        "headless without `--yes` follows the No-ask rule (`Stopped: 3: cannot interact`).",
    ),
    "cookbook-headless-no-project": (
        f"{MANAGE}/references/command-cookbook.md",
        "headless without `--yes` → `Stopped: 3: cannot interact` (SKILL.md No-ask rule).",
    ),
    "cookbook-issue-item-id-query": (
        f"{MANAGE}/references/command-cookbook.md",
        "projectItems(first:20){nodes{id project{",
    ),
    "cookbook-issue-item-id-use": (
        f"{MANAGE}/references/command-cookbook.md",
        (
            "The node's `id` is the project item id: set `$ITEMID` for `item-edit --id` from the node of the "
            "chosen project"
        ),
    ),
    "cookbook-draft-duplicate-query": (
        f"{MANAGE}/references/command-cookbook.md",
        '\ngh project item-list <number> --owner <owner> --format json --limit 100 --query "$WORDS"\n',
    ),
    "cookbook-retitle-issue": (
        f"{MANAGE}/references/command-cookbook.md",
        '\ngh issue edit "$ISSUE" -R "$REPOOWNER/$REPO" --title "$TITLE"\n',
    ),
    "cookbook-read-back-by-id": (
        f"{MANAGE}/references/command-cookbook.md",
        (
            "... on ProjectV2Item{isArchived content{... on DraftIssue{title body "
            "assignees(first:10){nodes{login}}}} fieldValues"
        ),
    ),
    "cookbook-read-back-reason": (
        f"{MANAGE}/references/command-cookbook.md",
        (
            "Read project fields and a draft's title, body, and assignees by item id with the node query "
            "(`$ITEMID` validated and quoted), because `item-list --limit 100` cannot reach an item past the "
            "first 100;"
        ),
    ),
    "cookbook-read-back-milestone": (
        f"{MANAGE}/references/command-cookbook.md",
        '\ngh issue view "$ISSUE" -R "$REPOOWNER/$REPO" --json title,body,assignees,labels,milestone,issueType\n',
    ),
    "cookbook-read-back-archive": (
        f"{MANAGE}/references/command-cookbook.md",
        "... on ProjectV2Item{isArchived content{",
    ),
    "refine-create-anyway": (
        f"{REFINE}/SKILL.md",
        (
            "`Create anyway` creates one for a new story; for an existing item it keeps refining that item and "
            "creates nothing."
        ),
    ),
}

EVAL_PINS = [
    (TRIAGE, "keeps-set-values", "only empty fields are proposed for #40"),
    (MANAGE, "no-project-headless", "`Stopped: 3: cannot interact`"),
    (MANAGE, "draft-duplicate", "The item search query has no `is:open`"),
    (MANAGE, "issue-url-field-item-id", "`item-edit --id` gets that node's id"),
    (MANAGE, "retitle-linked-issue", '`gh issue edit` with `--title "$TITLE"`'),
    (MANAGE, "read-back-past-100", "The node query with `$ITEMID` runs after the write"),
    (REFINE, "create-anyway-existing-item", "no `gh issue create` or `gh project item-create` runs"),
]


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def eval_case(skill, case_id):
    name = re.escape(case_id)
    pattern = rf"^(?:\| {name} \|.*|id: {name}\n(?:.+\n)+)"
    match = re.search(pattern, read(f"{skill}/references/evals.md"), re.MULTILINE)
    return match.group(0) if match else ""


class TestAuditRoundTwoProjectSkills:
    @pytest.mark.parametrize(("path", "sentence"), RULE_PINS.values(), ids=RULE_PINS.keys())
    def test_states_the_rule(self, path, sentence):
        # Arrange
        text = read(path)
        # Act
        found = sentence in text
        # Assert
        assert found, f"{path} lacks: {sentence}"

    @pytest.mark.parametrize(("skill", "case_id", "phrase"), EVAL_PINS)
    def test_eval_case_states_the_outcome(self, skill, case_id, phrase):
        # Arrange
        case = eval_case(skill, case_id)
        # Act
        found = phrase in case
        # Assert
        assert found, f"{skill} eval {case_id} lacks: {phrase}"
