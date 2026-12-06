import re
import subprocess
from pathlib import Path

import pytest
from support import ROOT


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


# Placeholders and names the rules mention on purpose without shipping them.
ALLOWED = {"MEMORY.md", "husky.sh", "AGENTS.md"}
SKIP_PREFIXES = ["-", "http", "~", "@", "origin/"]
FILE_LIKE = re.compile(r"\.(?:md|mjs|py|json|ya?ml|sh|js|toml)\Z|/\Z|^\.?[\w-]+/[\w./-]+\Z", re.ASCII)

FILES = [
    line
    for line in subprocess.run(
        ["git", "ls-files", "-co", "--exclude-standard"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=10,
        check=True,
    ).stdout.split("\n")
    if line
]
KNOWN = set(FILES)
for _file in FILES:
    _parts = _file.split("/")
    for _i in range(1, len(_parts)):
        KNOWN.add("/".join(_parts[:_i]) + "/")
IGNORED = [
    line
    for line in read(".gitignore").split("\n")
    if line and not line.startswith("#") and not re.search(r"[*!]", line)
]
KNOWN_PATHS = list(KNOWN)


def exists(ref):
    """Only a bare name (a file or a lone directory such as `lib/`) may match by suffix; a slashed path is exact."""
    bare = "/" not in (ref[:-1] if ref.endswith("/") else ref)
    return (
        ref in ALLOWED
        or Path(f"{ROOT}/{ref}").exists()
        or any(path == ref or (bare and path.endswith(f"/{ref}")) for path in KNOWN_PATHS)
        or any(ref == rule or (rule.endswith("/") and ref.startswith(rule)) for rule in IGNORED)
    )


def references(text):
    found = []
    for match in re.finditer(r"`([^`\s]+)`", text):
        ref = re.sub(r"[:#]\d[\d-]*\Z", "", match.group(1))
        placeholder = re.search(r"[<>*${}|\\=]", ref) is not None
        non_file = any(ref.startswith(prefix) for prefix in SKIP_PREFIXES) or re.match(r"^\.[a-z]+\Z", ref) is not None
        skipped = placeholder or non_file
        if not skipped and FILE_LIKE.search(ref):
            found.append(ref)
    return found


SOURCES = [
    ".claude/CLAUDE.md",
    *[f".claude/rules/{p.name}" for p in sorted((ROOT / ".claude" / "rules").iterdir()) if p.name.endswith(".md")],
    *[
        rel
        for rel in (
            f".claude/skills/{p.name}/references/evals.md" for p in sorted((ROOT / ".claude" / "skills").iterdir())
        )
        if (ROOT / rel).exists()
    ],
]


class TestProjectRulesAndRepoSkillEvalsReferenceRealFiles:
    @pytest.mark.parametrize("source", SOURCES)
    def test_names_only_existing_files_directories_or_ignored_paths(self, source):
        # Arrange
        refs = references(read(source))
        # Act
        missing = list(dict.fromkeys(ref for ref in refs if not exists(ref)))
        # Assert
        assert missing == []

    def test_the_reference_extractor_finds_a_file_name_and_skips_a_placeholder(self):
        # Arrange
        text = "See `lib/hook_io.py`, `<name>.md`, and `npm test`."
        # Act
        found = references(text)
        # Assert
        assert found == ["lib/hook_io.py"]

    def test_a_stale_path_is_reported_as_missing(self):
        # Arrange
        ref = "scripts/no-such-script.py"
        # Act
        found = exists(ref)
        # Assert
        assert found is False

    def test_an_allowed_placeholder_name_counts_as_existing(self):
        # Arrange
        ref = "MEMORY.md"
        # Act
        found = exists(ref)
        # Assert
        assert found is True

    def test_a_path_under_an_ignored_directory_counts_as_existing(self):
        # Arrange
        ref = ".release/state.json"
        # Act
        found = exists(ref)
        # Assert
        assert found is True

    def test_a_bare_file_name_matches_a_nested_file_by_suffix(self):
        # Arrange
        ref = "hook_io.py"
        # Act
        found = exists(ref)
        # Assert
        assert found is True

    def test_a_bare_directory_name_matches_a_nested_directory_by_suffix(self):
        # Arrange
        ref = "lib/"
        # Act
        found = exists(ref)
        # Assert
        assert found is True

    def test_a_slashed_suffix_of_a_real_path_is_reported_as_missing(self):
        # Arrange
        ref = "lib/hook_io.py"
        # Act
        found = exists(ref)
        # Assert
        assert found is False
