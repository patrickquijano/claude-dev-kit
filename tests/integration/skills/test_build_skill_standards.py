import re

from support import ROOT

ROOT_DIR = ROOT / "skills" / "build-skill"


def read(rel):
    return (ROOT_DIR / rel).read_text(encoding="utf-8")


def has_line(text, pattern):
    return any(pattern.search(line) for line in text.split("\n"))


RULES = read("references/rules.md")
SKILL = read("SKILL.md")
EVALS = read("references/evals.md")
TEMPLATE = read("assets/SKILL.template.md")


class TestBuildSkillStandards:
    def test_rules_md_limits_description_to_400_chars_and_the_listing_to_400(self):
        # Arrange
        description = re.compile(r"^- `description`: ≤400 chars \(count it;")
        when_to_use = re.compile(r"^- `when_to_use`: best omitted; description plus `when_to_use` stays ≤400 chars\.$")
        # Act
        found = [has_line(RULES, description), has_line(RULES, when_to_use)]
        # Assert
        assert found == [True, True]

    def test_rules_md_no_longer_allows_200_or_1536_chars(self):
        # Arrange
        stale = re.compile(r"^- Descriptions over 200 chars|≤1,536")
        # Act
        found = has_line(RULES, stale)
        # Assert
        assert found is False

    def test_the_template_comment_says_400_chars_and_keeps_the_side_effect_clause(self):
        # Arrange
        limit = re.compile(
            r"# ≤400 chars, no skill names; side effects that must never auto-load → add "
            r"Use only when the user explicitly asks to <action>\. just before Not for$"
        )
        # Act
        found = has_line(TEMPLATE, limit)
        # Assert
        assert found is True

    def test_skill_md_stops_with_no_scope_even_under_yes(self):
        # Arrange
        scope = re.compile(
            r"^- Create: ask the scope \(user, project, plugin\) when the input does not name it; "
            r"never guess it, even under `--yes`: no answer → `Result: stopped`, `Stopped: 1: no scope`"
        )
        # Act
        found = has_line(SKILL, scope)
        # Assert
        assert found is True

    def test_skill_md_asks_apply_keep_for_an_over_400_description_and_keeps_it_under_yes(self):
        # Arrange
        ask = re.compile(
            r"^- Update and improve: an existing description plus `when_to_use` over 400 chars → "
            r"show the before/after rewrite and ask `Apply \| Keep` before building the spec; "
            r"`--yes` keeps it unchanged and lists it under `Open:`;"
        )
        # Act
        found = has_line(SKILL, ask)
        # Assert
        assert found is True

    def test_skill_md_runs_skills_ref_only_when_present_and_never_blocks(self):
        # Arrange
        step = re.compile(
            r"^ {3}d\. When `skills-ref` is on PATH, also run `skills-ref validate <skill-dir>` "
            r"and add its errors to the fix list; absent → record `skills-ref: skipped`, never block\.$"
        )
        tool = re.compile(r"^allowed-tools: .*Bash\(skills-ref validate \*\)$")
        # Act
        found = [has_line(SKILL, step), has_line(SKILL, tool)]
        # Assert
        assert found == [True, True]

    def test_skill_md_stays_under_500_lines(self):
        # Arrange
        lines = len(SKILL.split("\n"))
        # Act
        under = lines < 500
        # Assert
        assert under, f"{lines} lines"

    def test_evals_md_runs_a_no_skill_baseline_first_and_lists_the_new_cases(self):
        # Arrange
        baseline = re.compile(
            r"^0\. Run one model without the skill as a baseline, then write minimal instructions, then iterate\.$"
        )
        ids = [
            "scope-asked",
            "scope-unknown-yes-stops",
            "long-description-rewrite-ask",
            "long-description-yes-keeps",
            "skills-ref-optional",
            "gerund-name-ok",
            "synced-folder-rejected",
        ]
        # Act
        found = [
            has_line(EVALS, baseline),
            *(any(line.startswith(f"| {skill_id} |") for line in EVALS.split("\n")) for skill_id in ids),
        ]
        # Assert
        assert found == [True] * 8
