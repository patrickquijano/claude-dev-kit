"""Policy tests for build-format-lint-hooks: what it may put in a need it hands to build-hook."""

import re

from support import ROOT

SKILL = (ROOT / "skills" / "build-format-lint-hooks" / "SKILL.md").read_text(encoding="utf-8")
UPDATE_STEP = re.search(r"(?m)^ +c\. A hook that exists for that event .*$", SKILL).group(0)


class TestUpdatingAnExistingHook:
    def test_the_need_names_the_script_by_its_path_in_the_repo(self):
        # Arrange / Act
        named = re.search(r"script path relative to the repo root", UPDATE_STEP)
        # Assert
        assert named, "step 3c does not name the script by a repo-relative path"

    def test_the_need_never_holds_the_handler_entry(self):
        # Arrange / Act
        kept_out = re.search(r"never the handler entry", UPDATE_STEP)
        # Assert
        assert kept_out, "step 3c still copies the handler entry into skill arguments"
