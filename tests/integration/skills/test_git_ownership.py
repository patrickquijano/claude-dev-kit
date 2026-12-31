import json
import re

import pytest
from support import ROOT

SKILLS_DIR = ROOT / "skills"
SWITCHER = "switch-branch"
COMMITTER = "commit-changes"
REBASE_EXEMPT = {"rebase-onto"}
CHERRY_PICKER = "cherry-pick-commits"

# A command starts at a backtick, a line start, `&& `, `; `, `$ `, or `Bash(`; "Never `git ...`" or
# "**Never** `git ...`" (any case) is a prohibition.
# Python lookbehind needs one width per assertion, so the two prefixes are two lookbehinds.
# BRANCH_SWITCH: `git switch|checkout` (not --ours, --theirs, the `--` separator), `git branch <name>` (not an option),
# `gh pr checkout`, `glab mr checkout`.
BRANCH_SWITCH = re.compile(
    r"(?<!never )(?<!never\*\* )(?:`|^[ \t]*|&& |; |\$ |Bash\()"
    r"(?:git (?:switch|checkout(?! --ours| --theirs| --(?:\s|`|$))|branch [^-\s`])|gh pr checkout|glab mr checkout)",
    re.IGNORECASE | re.MULTILINE,
)
# COMMIT: `git commit` not followed by `-` (commit-tree).
COMMIT = re.compile(
    r"(?<!never )(?<!never\*\* )(?:`|^[ \t]*|&& |; |\$ |Bash\()git commit(?!-)",
    re.IGNORECASE | re.MULTILINE,
)
# CHERRY_PICK: `git cherry-pick` creates commits, so one skill owns it.
CHERRY_PICK = re.compile(
    r"(?<!never )(?<!never\*\* )(?:`|^[ \t]*|&& |; |\$ |Bash\()git cherry-pick\b",
    re.IGNORECASE | re.MULTILINE,
)
PATTERNS = {"BRANCH_SWITCH": BRANCH_SWITCH, "COMMIT": COMMIT, "CHERRY_PICK": CHERRY_PICK}


def matches(pattern, text):
    """`git -C <path>` and `git -c <key=value>` are dropped, so the command is matched as `git <cmd>`."""
    return pattern.search(re.sub(r" -c \S+", "", re.sub(r" -C \S+", "", text))) is not None


def files_of(name):
    """Scope: markdown only (SKILL.md and references/ recursively); scripts and assets are not scanned."""
    directory = SKILLS_DIR / name
    found = []
    for path in directory.rglob("*"):
        relative = path.relative_to(directory).as_posix()
        if relative.endswith(".md") and (relative == "SKILL.md" or relative.startswith("references/")):
            found.append(path)
    return sorted(found)


VIOLATING = [
    ("BRANCH_SWITCH", "`git switch -c foo`"),
    ("BRANCH_SWITCH", "Run `git checkout main`."),
    ("BRANCH_SWITCH", "Never `git switch` or `git checkout main`"),
    ("BRANCH_SWITCH", "`git -C <root> checkout main`"),
    ("BRANCH_SWITCH", "```\n  git switch -c foo\n```"),
    ("BRANCH_SWITCH", "`git branch feat/x`"),
    ("BRANCH_SWITCH", "`gh pr checkout 5`"),
    ("BRANCH_SWITCH", "`glab mr checkout 5`"),
    ("BRANCH_SWITCH", "`git checkout --detach x`"),
    ("BRANCH_SWITCH", "`git checkout --orphan x`"),
    ("BRANCH_SWITCH", "cd x && git switch y"),
    ("COMMIT", "`git commit -S -F msg`"),
    ("COMMIT", "`git -C <root> commit -m x`"),
    ("COMMIT", "```\ngit commit -S\n```"),
    ("COMMIT", "`git -c k=v commit`"),
    ("COMMIT", "allowed-tools: Bash(git commit *)"),
    ("CHERRY_PICK", "`git cherry-pick -S <sha>`"),
    ("CHERRY_PICK", "`git -c core.editor=true cherry-pick --continue`"),
    ("CHERRY_PICK", "`git -c merge.directoryRenames=false -c core.commentChar='^' cherry-pick -S <sha>`"),
]
ALLOWED = [
    ("BRANCH_SWITCH", "`git checkout --ours -- f`"),
    ("BRANCH_SWITCH", "`git checkout --theirs -- f`"),
    ("BRANCH_SWITCH", "`git checkout -- f`"),
    ("BRANCH_SWITCH", "`git checkout --`"),
    ("BRANCH_SWITCH", "Never `git switch`"),
    ("BRANCH_SWITCH", "NEVER `git checkout`"),
    ("BRANCH_SWITCH", "`git branch -d x`"),
    ("BRANCH_SWITCH", "`git branch -D x`"),
    ("BRANCH_SWITCH", "`git branch --show-current`"),
    ("BRANCH_SWITCH", "`git branch --list`"),
    ("COMMIT", "`git commit-tree -S`"),
    ("COMMIT", "Never `git commit`"),
    ("COMMIT", "never `git commit`"),
    ("COMMIT", "**Never** `git commit`"),
    ("CHERRY_PICK", "Never `git cherry-pick`"),
    ("CHERRY_PICK", "a cherry-pick in progress"),
]

SKILL_NAMES = sorted(entry.name for entry in SKILLS_DIR.iterdir() if entry.is_dir())
CHECKED_NAMES = [name for name in SKILL_NAMES if name not in REBASE_EXEMPT]


class TestGitOwnershipPatterns:
    @pytest.mark.parametrize(
        ("label", "text"), VIOLATING, ids=[f"{label} matches {json.dumps(text)}" for label, text in VIOLATING]
    )
    def test_matches(self, label, text):
        # Arrange
        pattern = PATTERNS[label]
        # Act
        matched = matches(pattern, text)
        # Assert
        assert matched is True

    @pytest.mark.parametrize(
        ("label", "text"), ALLOWED, ids=[f"{label} skips {json.dumps(text)}" for label, text in ALLOWED]
    )
    def test_skips(self, label, text):
        # Arrange
        pattern = PATTERNS[label]
        # Act
        matched = matches(pattern, text)
        # Assert
        assert matched is False


class TestGitOwnership:
    @pytest.mark.parametrize("name", [name for name in CHECKED_NAMES if name != SWITCHER])
    def test_never_switches_a_branch(self, name):
        # Arrange
        pattern = BRANCH_SWITCH
        files = files_of(name)
        # Act
        hits = [str(file) for file in files if matches(pattern, file.read_text(encoding="utf-8"))]
        # Assert
        assert len(files) > 0
        assert hits == []

    @pytest.mark.parametrize("name", [name for name in CHECKED_NAMES if name != COMMITTER])
    def test_never_commits(self, name):
        # Arrange
        pattern = COMMIT
        files = files_of(name)
        # Act
        hits = [str(file) for file in files if matches(pattern, file.read_text(encoding="utf-8"))]
        # Assert
        assert len(files) > 0
        assert hits == []

    @pytest.mark.parametrize("name", [name for name in SKILL_NAMES if name != CHERRY_PICKER])
    def test_never_cherry_picks(self, name):
        # Arrange
        pattern = CHERRY_PICK
        files = files_of(name)
        # Act
        hits = [str(file) for file in files if matches(pattern, file.read_text(encoding="utf-8"))]
        # Assert
        assert len(files) > 0
        assert hits == []

    def test_the_cherry_pick_skill_owns_the_command(self):
        # Arrange
        files = files_of(CHERRY_PICKER)
        # Act
        hits = [file.name for file in files if matches(CHERRY_PICK, file.read_text(encoding="utf-8"))]
        # Assert
        assert "commands.md" in hits
