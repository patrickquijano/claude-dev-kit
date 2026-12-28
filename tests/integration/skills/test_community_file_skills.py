"""Policy tests for the license, contributing, and code of conduct skills."""

import hashlib
import re

import pytest
from support import ROOT

# SPDX license-list-data v3.29.0, and Contributor Covenant 3.0 without its site front matter.
BUNDLED_TEXTS = {
    "skills/update-license/assets/licenses/AGPL-3.0-only.txt": (
        "d8a6cc31abc16b6748c7a21f21611f5a1ec33f67d22ca23d7da1c19b95496bee"
    ),
    "skills/update-license/assets/licenses/Apache-2.0.txt": (
        "074e6e32c86a4c0ef8b3ed25b721ca23aca83df277cd88106ef7177c354615ff"
    ),
    "skills/update-license/assets/licenses/BSD-2-Clause.txt": (
        "f32fb3b417a194167cfad068223fc975ba96c5960513a10f66a3c28720aec1df"
    ),
    "skills/update-license/assets/licenses/BSD-3-Clause.txt": (
        "5a93d5831e1297ab10fe643e1a631e83be392896da14ee2951285a79012df69d"
    ),
    "skills/update-license/assets/licenses/GPL-3.0-only.txt": (
        "fb981668c18a279e285fc4d83fba1e836cc84dd4daa73c9697d3cfd2d8aca6e0"
    ),
    "skills/update-license/assets/licenses/LGPL-3.0-only.txt": (
        "996af0513df21f7496288951c41428a03c174e9e4a9d63665c57d670f845ccb1"
    ),
    "skills/update-license/assets/licenses/MIT.txt": (
        "b05785f9f18e6716bab63424b11454513b9943a222595b70411009202fc592b5"
    ),
    "skills/update-license/assets/licenses/MPL-2.0.txt": (
        "66a3107d5ad6a058aab753eaac2047ccb2ed0e39465dd0fe5844da3e300d5172"
    ),
    "skills/update-license/assets/licenses/Unlicense.txt": (
        "0bdebfeda07d45dada625ae1317c6f833186e798b171d0db640bcf32e92a8240"
    ),
    "skills/update-code-of-conduct/assets/contributor-covenant-3.0.txt": (
        "b4ff6f0e661daef2337fd390a633837dd50b30f5a2846367244a08cbb8c6f8c2"
    ),
}
SKILLS = ["update-license", "update-contributing", "update-code-of-conduct"]
RECOVERY_STOPS = [
    ("update-license", "5", "license file"),
    ("update-contributing", "5", "contributing file"),
    ("update-code-of-conduct", "4", "conduct file"),
]


def skill_text(name):
    return (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")


def has_line(name, pattern):
    return re.search(pattern, skill_text(name), re.MULTILINE) is not None


class TestBundledLegalTextsStayVerbatim:
    @pytest.mark.parametrize("path", list(BUNDLED_TEXTS))
    def test_matches_the_published_text(self, path):
        # Arrange
        data = (ROOT / path).read_bytes()
        # Act
        digest = hashlib.sha256(data).hexdigest()
        # Assert
        assert digest == BUNDLED_TEXTS[path]


class TestCommunityFileSkills:
    @pytest.mark.parametrize("name", SKILLS)
    def test_a_workflow_step_links_the_file_through_update_readme(self, name):
        # Arrange
        pattern = (
            r"^\d\. \*\*Link from the README\.\*\* Invoke the `cdk:update-readme` skill "
            r".*only when a Grep of the README finds no link to .*passing `--yes` only if the user passed it\."
            r" Then Grep the README for that link\.\n"
            r"   - A link here is a Markdown link whose target resolves from the README's folder to the file; "
            r"a plain path mention is not one\.$"
        )
        # Act
        found = has_line(name, pattern)
        # Assert
        assert found

    @pytest.mark.parametrize("name", SKILLS)
    def test_a_rule_never_overwrites_an_unrecoverable_file(self, name):
        # Arrange
        pattern = (
            r"^- Safety stop: never overwrite.* untracked, has uncommitted changes, "
            r"or sits outside a git repository.*`--yes` never skips this stop\.$"
        )
        # Act
        found = has_line(name, pattern)
        # Assert
        assert found

    @pytest.mark.parametrize(("name", "step", "noun"), RECOVERY_STOPS)
    def test_checks_recoverability_before_changing(self, name, step, noun):
        # Arrange
        pattern = (
            rf"^{step}\. \*\*Check before changing\.\*\* .*run `tracked` and `dirty`.*"
            rf"Untracked, dirty, or no git repository → `Result: stopped`, `Stopped: {step}: {noun} not recoverable`"
        )
        # Act
        found = has_line(name, pattern)
        # Assert
        assert found

    @pytest.mark.parametrize("name", ["update-license", "update-code-of-conduct"])
    def test_checks_an_existing_target_before_copy(self, name):
        # Arrange
        pattern = r"^   - Before `copy`, a target that already exists .*`tracked` and `dirty`.*same stop"
        # Act
        found = has_line(name, pattern)
        # Assert
        assert found

    @pytest.mark.parametrize(("name", "step", "noun"), RECOVERY_STOPS)
    def test_stops_on_a_symlink_before_reading(self, name, step, noun):
        # Arrange
        pattern = (
            r"^1\. \*\*Find the .*\n(?:   - .*\n)*?"
            r"   - Before any Read, run `mode` and `link` .*Mode `120000` or `link` exit 0 → write nothing, "
            rf"`Result: stopped`, `Stopped: 1: {noun} not recoverable`"
        )
        # Act
        found = has_line(name, pattern)
        # Assert
        assert found

    @pytest.mark.parametrize("name", SKILLS)
    def test_the_symlink_rows_are_defined(self, name):
        # Arrange
        commands = (ROOT / "skills" / name / "references" / "commands.md").read_text(encoding="utf-8")
        rows = (r"\| `mode` +\| `git ls-files -s -- '<path>'`", r"\| `link` +\| `test -L '<path>'`")
        # Act
        missing = [row for row in rows if not re.search(row, commands)]
        # Assert
        assert missing == []

    @pytest.mark.parametrize("name", SKILLS)
    def test_the_symlink_rows_are_permitted(self, name):
        # Arrange
        pattern = r"^allowed-tools: .*Bash\(git ls-files \*\).*Bash\(test -L \*\)"
        # Act
        permitted = has_line(name, pattern)
        # Assert
        assert permitted

    @pytest.mark.parametrize("name", SKILLS)
    def test_commands_quote_every_path_placeholder(self, name):
        # Arrange
        commands = (ROOT / "skills" / name / "references" / "commands.md").read_text(encoding="utf-8")
        # Act
        unquoted = re.findall(r"(?<!')<(?:path|target|folder)>", commands)
        # Assert
        assert unquoted == []

    @pytest.mark.parametrize("name", SKILLS)
    def test_stops_on_a_path_that_cannot_be_quoted(self, name):
        # Arrange
        pattern = r"holding `'` or any character outside `\[A-Za-z0-9\._/ -\]` → .*`Stopped: 1: unsupported file path`"
        # Act
        found = has_line(name, pattern)
        # Assert
        assert found

    @pytest.mark.parametrize(
        ("name", "globs"),
        [
            (
                "update-license",
                [
                    "[Ll][Ii][Cc][Ee][Nn][CcSs][Ee]*",
                    "[Uu][Nn][Ll][Ii][Cc][Ee][Nn][CcSs][Ee]*",
                    "[Cc][Oo][Pp][Yy][Ii][Nn][Gg]*",
                ],
            ),
            ("update-code-of-conduct", ["[Cc][Oo][Dd][Ee]_[Oo][Ff]_[Cc][Oo][Nn][Dd][Uu][Cc][Tt]*"]),
            ("update-contributing", ["[Cc][Oo][Nn][Tt][Rr][Ii][Bb][Uu][Tt][Ii][Nn][Gg]*"]),
        ],
    )
    def test_finds_the_file_in_any_letter_case(self, name, globs):
        # Arrange
        text = skill_text(name)
        # Act
        missing = [glob for glob in globs if f"`{glob}`" not in text]
        # Assert
        assert missing == []

    @pytest.mark.parametrize(
        "line",
        [
            "skills/update-license/assets/licenses/* text eol=lf",
            "skills/update-code-of-conduct/assets/* text eol=lf",
        ],
    )
    def test_bundled_texts_check_out_with_lf(self, line):
        # Arrange
        path = ROOT / ".gitattributes"
        # Act
        lines = path.read_text(encoding="utf-8").splitlines()
        # Assert
        assert line in lines

    @pytest.mark.parametrize(
        ("name", "pattern"),
        [
            ("update-license", r"^- License text comes only from the bundled files, copied with `cp`\. Never type"),
            ("update-code-of-conduct", r"^- The text comes from the bundled file, copied with `cp`\. Never type"),
            (
                "update-code-of-conduct",
                r"^- The reporting contact .*Never take it from `git config` or a commit author",
            ),
            ("update-contributing", r"^2\. \*\*Collect facts\.\*\*.*`cdk:repo-analyzer` subagent with `kind: readme`"),
            ("update-readme", r"^   - An existing license.*untracked files count.*no README link to its current path"),
            ("update-readme", r"^   - Glob the root.*`License:` and `Community files:`.*`Gaps:` .*before step 6\."),
        ],
    )
    def test_keeps_the_rule(self, name, pattern):
        # Arrange: the parameters name the skill and the pinned line.
        # Act
        found = has_line(name, pattern)
        # Assert
        assert found

    def test_license_ids_match_the_bundled_files(self):
        # Arrange
        table = skill_text("update-license").split("\n## Licenses\n")[1].split("\n## ")[0]
        stems = {path.stem for path in (ROOT / "skills/update-license/assets/licenses").glob("*.txt")}
        # Act
        ids = set(re.findall(r"^\| `([^`]+)` +\|", table, re.MULTILINE))
        # Assert
        assert ids == stems
