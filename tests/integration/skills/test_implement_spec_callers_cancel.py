import re

import pytest
from support import ROOT

TAIL = r"`Stopped: <step>: user cancelled`"
EVERY_WRITE = r"^- Every write.*a cancel keeps implement-spec's reason.*" + TAIL
CALLERS = {
    "audit-skill": r"^- Every fix to a target skill.*a cancel keeps implement-spec's reason.*" + TAIL,
    "audit-subagent": r"^- Every fix to a target subagent.*a cancel keeps implement-spec's reason.*" + TAIL,
    "build-skill": r"^- Before each `cdk:implement-spec` invocation.*a cancel keeps (?:cdk:)?implement-spec's reason.*"
    + TAIL,
    "build-subagent": r"^- Every write, including.*a cancel keeps (?:cdk:)?implement-spec's reason.*" + TAIL,
    "update-readme": r"^- Every write in steps 11.*a cancel keeps implement-spec's reason.*" + TAIL,
    "update-rules": r"^- Every write in step 5 and step 8.*a cancel keeps implement-spec's reason.*" + TAIL,
    "audit-code": EVERY_WRITE,
    "build-hook": EVERY_WRITE,
    "build-format-lint-hooks": EVERY_WRITE,
    "build-github-action": EVERY_WRITE,
    "build-github-workflow": EVERY_WRITE,
    "build-gitlab-ci": EVERY_WRITE,
    "build-dockerfile": EVERY_WRITE,
    "build-docker-compose": EVERY_WRITE,
    "build-docker-swarm-compose": EVERY_WRITE,
    "setup-devcontainer": EVERY_WRITE,
    "upgrade-dependencies": EVERY_WRITE,
}


class TestImplementSpecCallersKeepTheCancelReason:
    @pytest.mark.parametrize("skill", list(CALLERS))
    def test_says_a_cancel_keeps_implement_specs_reason(self, skill):
        # Arrange
        text = (ROOT / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
        # Act
        found = re.search(CALLERS[skill], text, re.MULTILINE)
        # Assert
        assert found, "cancel keeps-reason wording missing"
        assert not re.search(r"cancel carries (no reason|none)", text)
