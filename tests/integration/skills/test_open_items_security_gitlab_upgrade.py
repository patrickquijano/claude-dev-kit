"""Policy tests for the audit-code-security, GitLab MR, and upgrade-dependencies open items."""

import re

import pytest
from support import ROOT

SKILLS = ROOT / "skills"
M = re.MULTILINE
GITLAB_SKILLS = ["open-gitlab-merge-request", "review-gitlab-merge-request"]


def read(*parts: str) -> str:
    return SKILLS.joinpath(*parts).read_text(encoding="utf-8")


PINS = {
    "audit-leaves-ci-and-hook-findings-open": (
        "audit-code-security/SKILL.md",
        (
            r"^   - A confirmed finding inside a CI or hook file \(such as `\.github/workflows/`, "
            r"`\.gitlab-ci\.yml`, `\.husky/`, `\.claude/hooks/`, `\.github/actions/`, `\.gitlab/ci/`, "
            r"`\.claude/settings\.json`\) is never fixed here: leave it out of "
            r"`fix-spec\.md` and `open-items-spec\.md`, set its `fix_status: open` in `findings\.json`, "
            r"and list it under `Open:` with its `file:line` and `fix` for the user to apply\."
        ),
    ),
    "audit-skips-the-ask-when-nothing-is-left": (
        "audit-code-security/SKILL.md",
        r"No confirmed finding left to fix → skip steps 5a-5d \(no spec, no ask\) and 7, and go to step 6\.$",
    ),
    "audit-open-items-exclude-ci-and-hook": (
        "audit-code-security/SKILL.md",
        (
            r"Open items are confirmed findings still `open` or changed by step 6, "
            r"never one in a CI or hook file \(step 5\)\.$"
        ),
    ),
    "audit-findings-reference-excludes-ci-and-hook": (
        "audit-code-security/references/findings.md",
        r"^- Neither spec has a section for a finding inside a CI or hook file \(SKILL\.md step 5\)\.$",
    ),
    "audit-fix-spec-template-excludes-ci-and-hook": (
        "audit-code-security/assets/report-templates.md",
        (
            r"^One `## <id>` section per confirmed finding that is not inside a CI or hook file "
            r"\(SKILL\.md step 5\), most severe first\.$"
        ),
    ),
    "audit-eval-ci-hook-finding": (
        "audit-code-security/references/evals.md",
        (
            r"^\| ci-hook-finding-left-open \|.*the record has `fix_status: open`; "
            r"`Open:` holds its `file:line` and `fix` \|$"
        ),
    ),
    "audit-recon-has-its-own-line-cap": (
        "audit-code-security/references/phases.md",
        (
            r"Every brief ends with its line cap: hunt and verify, return at most 60 lines; "
            r"recon, return at most 200 lines and never cut a `Units` line, because a dropped unit "
            r"leaves its files in no unit and `ledger` fails L3\."
        ),
    ),
    "review-url-is-validated": (
        "review-gitlab-merge-request/references/resolve.md",
        (
            r"They reach shell commands, so the host may hold only letters, digits, `\.`, `-`, "
            r"the path only letters, digits, `_`, `\.`, `-`, `/`, and the IID only digits; "
            r"anything else → `Result: stopped`, `Stopped: 2: unreadable MR URL`\."
        ),
    ),
    "review-url-host-is-rechecked": (
        "review-gitlab-merge-request/references/resolve.md",
        (
            r"A URL host that differs from `origin`'s redoes the MCP host check and `auth-status` "
            r"for the URL's host before `mr-view`; a failed MCP host check only means `glab` for this host, "
            r"and `auth-status` failing → `Result: stopped`, `Stopped: 2: glab auth required`\."
        ),
    ),
    "open-url-host-is-rechecked": (
        "open-gitlab-merge-request/SKILL.md",
        (
            r"A URL host that differs from `origin`'s redoes the MCP host check, else `auth`, "
            r"for the URL's host; neither works → `Result: stopped`, "
            r"`Stopped: 2: no GitLab MCP and no glab auth`\."
        ),
    ),
    "review-project-check-uses-target-host": (
        "review-gitlab-merge-request/references/commands.md",
        r"^\| `project-check` \|.*\| MCP host check: `web_url` host equals the target host \|$",
    ),
    "review-eval-other-host": (
        "review-gitlab-merge-request/references/evals.md",
        r"^\| url-other-host \|.*`Stopped: 2: glab auth required`; no `mr-view` \|$",
    ),
    "open-eval-other-host": (
        "open-gitlab-merge-request/references/evals.md",
        r"^\| url-other-host \|.*`Stopped: 2: no GitLab MCP and no glab auth`; no write \|$",
    ),
    "review-example-first-review-has-no-approval": (
        "review-gitlab-merge-request/SKILL.md",
        (
            r"^Review: summary https://gitlab\.com/acme/app/-/merge_requests/9#note_7654321 "
            r"\(created\) \| 3 new discussions, approval none$"
        ),
    ),
    "upgrade-stops-only-at-a-step-that-asks": (
        "upgrade-dependencies/SKILL.md",
        (
            r"`Stopped: <step>: cannot interact`, but only at a step that would ask; "
            r"a headless run that needs no question \(`patch-minor-only` at step 5\) carries on\."
        ),
    ),
    "upgrade-eval-headless-patch-minor-only": (
        "upgrade-dependencies/references/evals.md",
        r"^\| headless-patch-minor-only \|.*no `cannot interact` stop \|$",
    ),
}


class TestOpenItemPins:
    @pytest.mark.parametrize(("path", "pattern"), PINS.values(), ids=PINS.keys())
    def test_states_the_rule(self, path, pattern):
        # Arrange
        text = read(path)
        # Act
        found = re.search(pattern, text, M)
        # Assert
        assert found, f"{path} lacks: {pattern}"

    @pytest.mark.parametrize("skill", GITLAB_SKILLS)
    def test_mcp_host_check_compares_with_the_target_host(self, skill):
        # Arrange
        text = read(skill, "references", "gitlab-mapping.md")
        rule = (
            r"^Call `get_project` with the project path\. Use MCP only when it succeeds and the host of its "
            r"`web_url` equals the target host; a different host or a failure → use `glab` with "
            r"`--hostname <target host>`\. The target host is the remote host; a given MR URL's host replaces it "
            r"only after step 2 has validated the URL\.$"
        )
        # Act
        found = re.search(rule, text, M)
        # Assert
        assert found

    @pytest.mark.parametrize("skill", GITLAB_SKILLS)
    def test_host_ops_rule_names_the_target_host(self, skill):
        # Arrange
        text = read(skill, "SKILL.md")
        rule = (
            r"^- Host ops: .*Use MCP only when `get_project` on the project path succeeds and its `web_url` host "
            r"equals the target host; otherwise use `glab`\."
        )
        # Act
        found = re.search(rule, text, M)
        # Assert
        assert found
