from pathlib import Path

import pytest
from support import ROOT, load_script

count = load_script("skills/audit-skill/scripts/count.py")
SKILLS = sorted(p.name for p in (ROOT / "skills").iterdir() if p.is_dir())
# 5,000 tokens at about 4 chars per token.
MAX_BODY_CHARS = 20000


@pytest.mark.parametrize("name", SKILLS)
def test_skill_body_stays_within_5000_tokens(name):
    # Arrange
    text = Path(ROOT, "skills", name, "SKILL.md").read_text(encoding="utf-8")
    # Act
    body_chars = count.count_text(text)["bodyChars"]
    # Assert
    assert body_chars <= MAX_BODY_CHARS, f"{name} body is {body_chars} chars"


def test_implement_spec_keeps_headroom_below_the_cap():
    # Arrange
    text = Path(ROOT, "skills", "implement-spec", "SKILL.md").read_text(encoding="utf-8")
    # Act
    body_chars = count.count_text(text)["bodyChars"]
    # Assert
    assert body_chars <= 19000, f"implement-spec body is {body_chars} chars; move detail into references/"
