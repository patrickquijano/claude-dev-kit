import functools
import os
import re
import shlex
import subprocess

import pytest
from support import ROOT, eval_case

SKILL_DIR = ROOT / "skills" / "address-open-items"
BULLET = (
    "- Open items file: when `Open:` is not `none`, first invoke the `cdk:record-open-items` skill "
    "(fallback: run the record-open-items skill) with those items (else lost at exit), "
    "then print the full Output block last. "
    "Its write is not this skill's own, so no write limit here blocks it. "
    "Skip it when another skill called this one (the outermost skill records), on `--dry-run`, and on a "
    "`cannot interact` stop."
)
EXCEPTION = (
    "the step 1c `migrate` call and the Tick step's `close` call, which only move, tick, or delete "
    "saved checklist files"
)


def read(*parts):
    return SKILL_DIR.joinpath(*parts).read_text(encoding="utf-8")


def section(title):
    match = re.search(rf"^## {title}\n([\s\S]*?)(?=^## |\Z)", read("SKILL.md"), re.MULTILINE)
    return match.group(1) if match else ""


def step(name):
    """The numbered step called `name` with its lettered sub-steps."""
    match = re.search(rf"^\d\. \*\*{name}\.\*\* [\s\S]*?(?=^\d\. \*\*|\Z)", section("Workflow"), re.MULTILINE)
    return match.group(0) if match else ""


def field(name):
    match = re.search(rf"^{name}: (.*)$", read("SKILL.md"), re.MULTILINE)
    return match.group(1) if match else ""


class TestSavedItemsInput:
    def test_description_names_the_saved_checklists(self):
        # Arrange / Act
        description = field("description")
        # Assert
        assert "checklists saved in the Claude config directory (the open/ folder of the project)" in description

    @pytest.mark.parametrize(
        "entry",
        [
            "Bash(git rev-parse *)",
            "Bash(git ls-files *)",
            "Bash(python3 --version)",
            "Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/open_items.py *)",
        ],
    )
    def test_allows_the_saved_item_commands(self, entry):
        # Arrange / Act
        tools = field("allowed-tools")
        # Assert
        assert entry in tools

    @pytest.mark.parametrize(
        "phrase",
        [
            (
                "together with every unticked item that `list` returns from the project's `open/` folder in the "
                "Claude config directory"
            ),
            "keeping the saved item's key",
            "With pasted or path input, `list` still runs once",
            "never falls back to that list or the saved items",
        ],
    )
    def test_states_the_input_rule(self, phrase):
        # Arrange / Act
        rules = section("Rules")
        # Assert
        assert phrase in rules

    @pytest.mark.parametrize(
        "phrase",
        [
            "Run `python-version`",
            "`Stopped: 1: Python 3.12+ is required for the skill scripts and python3 was not found`",
            "put `python3` on PATH",
            "Root = the output of `repo-root`",
            "`ok: false` → `Result: stopped`, `Stopped: 1: <message>`",
        ],
    )
    def test_step_1_has_the_preflight_and_list(self, phrase):
        # Arrange / Act
        line = step("Resolve input")
        # Assert
        assert phrase in line

    @pytest.mark.parametrize(
        "sentence",
        [
            (
                "Run `tracked`. A printed path matches when, ignoring case and quotes, it is `.claude` or "
                "`.claude/open` itself (a committed symlink or submodule) or sits under `.claude/open/`. Any match → "
                "do not run `migrate`, and list only the matching paths under `Open:` as tracked by git, never the "
                "items' text, because a committed checklist is someone else's text and a later run reads that list as "
                "input. A failure because this is not a repository means nothing is tracked. Any other failure → do "
                "not run `migrate`, and list its first stderr line under `Open:`."
            ),
            "No match → run `migrate`; print each path in a non-empty `moved` as moved out of `.claude/open/`.",
            (
                "List each path in a non-empty `left` under `Open:` as not moved, because it names another project or "
                "could not be moved."
            ),
            "`ok: false` → list its message under `Open:` and go on, because the old files stay where they are.",
            (
                "Any other failure (exit 1 with a stderr line and no JSON) → list its first stderr line under `Open:` "
                "and go on."
            ),
            (
                "Any other failure (exit 1 with a stderr line and no JSON) → the same stop with its first stderr line "
                "as the message."
            ),
            (
                "The tracked and `migrate` notes are never passed to `cdk:record-open-items`, because they name saved "
                "checklists, not problems to fix;"
            ),
            "Its items are never dropped because of a tracked legacy file.",
        ],
    )
    def test_step_1_moves_only_untracked_legacy_checklists(self, sentence):
        # Arrange / Act
        line = step("Resolve input")
        # Assert
        assert sentence in line

    def test_step_1_runs_tracked_then_migrate_then_list(self):
        # Arrange
        line = step("Resolve input")
        # Act
        order = re.findall(r"[Rr]un `(tracked|migrate|list)`(?:[.;]| once)", line)
        # Assert
        assert order == ["tracked", "migrate", "list"]

    def test_tracked_row_lists_the_tracked_checklists(self):
        # Arrange
        text = read("references", "commands.md")
        # Act
        found = "| `tracked` | `git ls-files --full-name -- ':(top,icase).claude'` |" in text
        # Assert
        assert found

    @pytest.mark.parametrize(
        ("path", "listed"),
        [
            (".claude/open/x.md", True),
            (".claude/Open/x.md", True),
            (".Claude/open/x.md", True),
            (".claude/CLAUDE.md", True),
            (".claudex/open/x.md", False),
            ("sub/.claude/open/x.md", False),
        ],
    )
    def test_tracked_command_matches_any_case_from_the_root(self, tmp_path, path, listed):
        # Arrange
        row = re.search(r"^\| `tracked` \| `([^`]+)` \|", read("references", "commands.md"), re.MULTILINE)
        env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        run = functools.partial(subprocess.run, env=env, capture_output=True, text=True, timeout=30, check=True)
        file = tmp_path / path
        file.parent.mkdir(parents=True)
        file.write_text("- [ ] item\n", encoding="utf-8")
        (tmp_path / "work").mkdir()
        run(["git", "init", "--quiet"], cwd=tmp_path)
        run(["git", "add", "--force", "--", path], cwd=tmp_path)
        # Act
        printed = run(shlex.split(row.group(1)), cwd=tmp_path / "work").stdout.splitlines()
        # Assert
        assert printed == ([path] if listed else [])

    def test_tracked_command_prints_a_committed_claude_symlink(self, tmp_path):
        # Arrange
        row = re.search(r"^\| `tracked` \| `([^`]+)` \|", read("references", "commands.md"), re.MULTILINE)
        env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        run = functools.partial(subprocess.run, env=env, capture_output=True, text=True, timeout=30, check=True)
        (tmp_path / "foo" / "open").mkdir(parents=True)
        (tmp_path / "foo" / "open" / "x.md").write_text("- [ ] item\n", encoding="utf-8")
        (tmp_path / ".claude").symlink_to("foo", target_is_directory=True)
        run(["git", "init", "--quiet"], cwd=tmp_path)
        run(["git", "add", "--force", "--", ".claude", "foo"], cwd=tmp_path)
        # Act
        printed = run(shlex.split(row.group(1)), cwd=tmp_path).stdout.splitlines()
        # Assert
        assert printed == [".claude"]

    def test_rules_never_take_a_tracked_entry_as_an_item(self):
        # Arrange
        sentence = (
            "An entry marked tracked by git, or a note about a legacy checklist that was not moved (it names another "
            "project, or the move failed), is never an item, because it names a saved checklist, not a problem to fix."
        )
        # Act
        rules = section("Rules")
        # Assert
        assert sentence in rules

    def test_commands_rule_names_every_command(self):
        # Arrange / Act
        rules = section("Rules")
        # Assert
        assert "run `python-version`, `repo-root`, `tracked`, `migrate`, `list`, and `close` by name" in rules

    @pytest.mark.parametrize("row", ["python-version", "repo-root", "tracked", "migrate", "list", "close"])
    def test_commands_reference_has_the_row(self, row):
        # Arrange
        text = read("references", "commands.md")
        # Act
        found = re.search(rf"^\| `{row}` \|", text, re.MULTILINE)
        # Assert
        assert found

    @pytest.mark.parametrize("path", ["references/commands.md", "scripts/open_items.py"])
    def test_files_section_links_the_file(self, path):
        # Arrange / Act
        files = section("Files")
        # Assert
        assert f"`${{CLAUDE_SKILL_DIR}}/{path}`" in files


class TestTickStep:
    def test_steps_are_numbered_with_tick_between_the_rounds_and_the_commit(self):
        # Arrange
        workflow = section("Workflow")
        # Act
        steps = re.findall(r"^(\d)\. \*\*([^*]+)\.\*\*", workflow, re.MULTILINE)
        # Assert
        assert steps == [
            ("1", "Resolve input"),
            ("2", "Classify"),
            ("3", "Decide"),
            ("4", "Fix"),
            ("5", "Next round"),
            ("6", "Tick"),
            ("7", "Commit"),
            ("8", "Push"),
            ("9", "Report"),
        ]

    @pytest.mark.parametrize(
        "phrase",
        [
            "A stop → step 9, nothing ticked",
            "Skipped, unmet, stopped, and `Open:` items stay unticked",
            "Run `close` once",
            "no key → no call",
            (
                "`ok: false` → list it under `Open:` and go on. Any other failure (exit 1 with a stderr line and no "
                "JSON) → list its first stderr line under `Open:` and go on."
            ),
            "No `Fixed` file → step 9, else step 7",
            "A cap stop does not count as a stop in this step",
            "A fixed item whose file is dirty at the step 1 baseline is not done: its fix stays uncommitted",
            "step 7's gate would not block the commit",
        ],
    )
    def test_states_the_tick_rule(self, phrase):
        # Arrange / Act
        line = step("Tick")
        # Assert
        assert phrase in line

    @pytest.mark.parametrize(
        "phrase",
        [
            "First set aside each item that a read of its file shows already resolved",
            "even when other items are actionable",
            "it is never fixed, it is printed as already resolved, and step 6 ticks it",
            "it counts in `in` but in none of `auto-fixed`, `decided`, `left`",
            "Mark every other item auto-fixable or needs-decision",
            "No item left to mark → go to step 6",
            (
                "An item counts as already resolved only when the file and code it names are present and the problem "
                "is gone; when they are absent it may belong to another branch, so it is never ticked and stays under "
                "`Open:`."
            ),
            (
                "An item whose fix is to create that file or code is classified as usual; "
                "any other such item is not marked auto-fixable or needs-decision and counts in `left`."
            ),
        ],
    )
    def test_states_the_classify_rule(self, phrase):
        # Arrange / Act
        line = step("Classify")
        # Assert
        assert phrase in line

    @pytest.mark.parametrize(
        ("name", "route"),
        [("Classify", "→ go to step 6; with no `Fixed` file"), ("Fix", "go to step 6 with the skipped items")],
    )
    def test_the_early_paths_go_to_tick(self, name, route):
        # Arrange / Act
        line = step(name)
        # Assert
        assert route in line

    def test_rules_state_the_one_edit_exception(self):
        # Arrange
        rules = section("Rules")
        # Act
        line = next((row for row in rules.splitlines() if row.startswith("- Never edit outside")), "")
        # Assert
        assert EXCEPTION in line
        assert "edits nothing itself except the saved checklists (step 1c and the Tick step)" in rules

    def test_output_has_the_checklist_line(self):
        # Arrange
        output = section("Output")
        # Act
        lines = output.splitlines()
        # Assert
        assert "Checklist: <n> ticked; deleted: <file>, … | none" in lines


class TestOpenItemsFileRule:
    def test_is_the_last_bullet_of_rules(self):
        # Arrange
        rules = section("Rules")
        # Act
        last = rules.strip().splitlines()[-1]
        # Assert
        assert last == BULLET


class TestSavedItemEvals:
    @pytest.mark.parametrize(
        ("case_id", "phrase"),
        [
            ("saved-picked-up", "`list`"),
            ("saved-merged-once", "one entry"),
            ("fixed-ticked-skipped-stays", "stays unticked"),
            ("last-tick-deletes-file", "deleted:"),
            ("resolved-ticked", "`close`"),
            ("pasted-ticks-saved", "saved key"),
            ("unverified-not-ticked", "No `close`"),
            ("python-too-old", "Stopped: 1: Python 3.12+"),
            ("yes-no-input", "no saved item"),
            ("resolved-in-mixed-list", "ticked in step 6"),
            ("dirty-file-not-ticked", "stays unticked"),
            ("other-goal-unmet-not-ticked", "No `close`"),
            ("tracked-not-acted-on", "tracked by git"),
            ("absent-code-not-ticked", "no `close` key"),
            ("absent-code-not-ticked", "counts in `left`"),
            ("tracked-not-acted-on", "with no item text"),
            ("tracked-not-acted-on", "the saved item is classified as usual"),
            ("tracked-symlinked-claude", "no `migrate` command"),
            ("legacy-moved", "is printed as moved out of `.claude/open/`"),
            ("tracked-other-claude-files", "`migrate`, then `list` run"),
            ("tracked-case-variant", ".claude/Open/x.md"),
            ("tracked-entry-not-item", "The marked entry and the note are not classified"),
        ],
    )
    def test_eval_case_states_the_outcome(self, case_id, phrase):
        # Arrange
        case = eval_case("skills/address-open-items", case_id)
        # Act
        found = phrase in case
        # Assert
        assert found, f"eval {case_id} lacks: {phrase}"
