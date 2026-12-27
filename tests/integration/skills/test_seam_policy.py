import re

import pytest
from support import ROOT

SKILLS_DIR = ROOT / "skills"


def read(*parts: str) -> str:
    return SKILLS_DIR.joinpath(*parts).read_text(encoding="utf-8")


def read_agent(name: str) -> str:
    return (ROOT / "agents" / f"{name}.md").read_text(encoding="utf-8")


class TestCallerAndAgentSeams:
    @pytest.mark.parametrize("name", ["setup-nextjs-app", "setup-dotnet-api", "setup-laravel-api"])
    def test_sends_kind_packages_to_the_version_resolver_and_parses_versions(self, name):
        # Arrange
        text = read(name, "references", "research.md")
        # Act
        sends = "`kind: packages`" in text
        parses = "`Versions: <pkg: version (source)>" in text
        # Assert
        assert sends, f"{name} research.md lacks `kind: packages`"
        assert parses, f"{name} research.md lacks the Versions return line"

    def test_commit_changes_sends_mode_group_to_the_change_analyzer(self):
        # Arrange
        text = read("commit-changes", "references", "flow.md")
        # Act
        found = "`mode=group branch=no`" in text
        # Assert
        assert found, "commit-changes flow.md lacks `mode=group branch=no`"

    def test_switch_branch_sends_mode_branch_name_with_base_and_input_hints(self):
        # Arrange
        text = read("switch-branch", "references", "branch-name.md")
        # Act
        found = re.search(r"`mode=branch-name`, `base=<ref>\|none`, `input=<text>\|none`", text)
        # Assert
        assert found, "switch-branch branch-name.md lacks the mode=branch-name hints"

    @pytest.mark.parametrize("name", ["review-github-pull-request", "review-gitlab-merge-request"])
    def test_treats_an_accepted_thread_as_open(self, name):
        # Arrange
        text = read(name, "references", "threads.md")
        # Act
        found = re.search(r"judged Open or Accepted", text)
        # Assert
        assert found, f'{name} threads.md lacks "judged Open or Accepted"'

    @pytest.mark.parametrize("name", ["review-github-pull-request", "review-gitlab-merge-request"])
    def test_handles_an_accepted_thread_as_still_gating_and_counted_under_left_open(self, name):
        # Arrange
        text = read(name, "references", "threads.md")
        # Act
        found = re.search(
            r"never resolved, no reply, still gating, counted under `left open`, and listed under `Open:`", text
        )
        # Assert
        assert found, f"{name} threads.md lacks the Accepted still-gating line"

    @pytest.mark.parametrize("name", ["review-github-pull-request", "review-gitlab-merge-request"])
    def test_gates_on_a_carried_item_judged_open_or_accepted(self, name):
        # Arrange
        text = read(name, "references", "threads.md")
        # Act
        found = re.search(r"no carried item is judged Open or Accepted", text)
        # Assert
        assert found, f"{name} threads.md lacks the carried-item gating line"

    def test_both_threads_md_twins_and_the_code_reviewer_agent_pin_the_same_thread_return_template(self):
        # Arrange
        template = "<id> | <Fixed | Accepted | Obsolete | Open> | <path:line> | <reason>"
        texts = [
            read("review-github-pull-request", "references", "threads.md"),
            read("review-gitlab-merge-request", "references", "threads.md"),
            (ROOT / "agents" / "code-reviewer.md").read_text(encoding="utf-8"),
        ]
        # Act
        found = [template in text for text in texts]
        # Assert
        assert found == [True, True, True]

    def test_the_version_resolver_agent_accepts_kind_packages_and_returns_versions(self):
        # Arrange
        text = read_agent("version-resolver")
        # Act
        found = [
            re.search(r"`kind` \(`dependencies`, `images`, or `packages`\)", text) is not None,
            "Versions: <pkg: version (source)>" in text,
        ]
        # Assert
        assert found == [True, True]

    def test_the_change_analyzer_agent_takes_split_headers_from_one_diff_against_head(self):
        # Arrange
        text = read_agent("change-analyzer")
        # Act
        found = [
            "`Split` headers come from `git -C <root> diff HEAD -- <file>`" in text,
            "A repo with no commits has no `HEAD`: no `Split`" in text,
        ]
        # Assert
        assert found == [True, True]

    def test_the_change_analyzer_agent_accepts_mode_group_and_branch_name_with_the_hints_callers_send(self):
        # Arrange
        text = read_agent("change-analyzer")
        # Act
        found = [
            "`mode` (`group` | `branch-name`;" in text,
            "`mode=group branch=yes|no`" in text,
            "`base=<ref>|none`" in text,
        ]
        # Assert
        assert found == [True, True, True]
