import re

import pytest
from support import ROOT


def read(skill):
    return (ROOT / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")


def read_cookbook(skill):
    return (ROOT / "skills" / skill / "references" / "command-cookbook.md").read_text(encoding="utf-8")


def read_conventions(skill):
    return (ROOT / "skills" / skill / "references" / "conventions.md").read_text(encoding="utf-8")


READ_ONLY_BASE = ["Read", "Bash(gh --version)", "Bash(gh auth status)", "Bash(printenv CLAUDE_CODE_REMOTE)"]
READ_FIX = "gh auth refresh -s read:project"
WRITE_FIX = "gh auth refresh -s project"
SPECS = [
    {
        "skill": "manage-github-project",
        "writes": True,
        "write_step": "Write",
        "scopes": [READ_FIX, WRITE_FIX],
        "safety_rule": r"^- Never delete a project, field, view, or item",
        "tools": [
            *READ_ONLY_BASE,
            "Bash(gh project list *)",
            "Bash(gh project view *)",
            "Bash(gh project field-list *)",
            "Bash(gh project item-list *)",
        ],
    },
    {
        "skill": "manage-github-project-items",
        "writes": True,
        "write_step": "Write",
        "scopes": [READ_FIX, WRITE_FIX],
        "safety_rule": r"^- Never delete an item, field, project, or view",
        "archive_allowed": True,
        "tools": [
            *READ_ONLY_BASE,
            "Bash(gh project list *)",
            "Bash(gh project view *)",
            "Bash(gh project field-list *)",
            "Bash(gh project item-list *)",
            "Bash(gh issue view *)",
            "Bash(gh issue list *)",
            "Bash(mktemp -d)",
            "Bash(mktemp -d '*/cdk.XXXXXX')",
            'Bash(mktemp -d "*/cdk.XXXXXX")',
        ],
    },
    {
        "skill": "triage-github-project-items",
        "writes": True,
        "write_step": "Apply",
        "scopes": [READ_FIX, WRITE_FIX],
        "safety_rule": r"^- Never delete or archive a project, field, item, or view",
        "tools": [
            "Read",
            "Bash(gh --version)",
            "Bash(gh auth status)",
            "Bash(printenv CLAUDE_CODE_REMOTE)",
            "Bash(gh project view *)",
            "Bash(gh project field-list *)",
            "Bash(gh project item-list *)",
            "Bash(gh issue view *)",
        ],
    },
    {
        "skill": "refine-github-project-backlog",
        "writes": True,
        "write_step": "Update",
        "scopes": [READ_FIX, WRITE_FIX],
        "safety_rule": r"^- Never delete or archive a project, field, item, or view",
        "tools": [
            *READ_ONLY_BASE,
            "Bash(gh project view *)",
            "Bash(gh project list *)",
            "Bash(gh project item-list *)",
            "Bash(gh project field-list *)",
            "Bash(gh issue view *)",
            "Bash(gh issue list *)",
        ],
    },
    {
        "skill": "report-github-project",
        "writes": False,
        "scopes": [READ_FIX, WRITE_FIX],
        "safety_rule": (
            r"^- Read-only, with no write path at all: this skill creates, edits, moves, archives,"
            r" and deletes nothing"
        ),
        "tools": [
            "Read",
            "Bash(gh project list *)",
            "Bash(gh project view *)",
            "Bash(gh project field-list *)",
            "Bash(gh auth status)",
            "Bash(gh --version)",
            "Bash(printenv CLAUDE_CODE_REMOTE)",
        ],
    },
]
SPEC_IDS = [spec["skill"] for spec in SPECS]
WRITING_SPECS = [spec for spec in SPECS if spec["writes"]]
WRITING_IDS = [spec["skill"] for spec in WRITING_SPECS]
ROUND_LIMIT_BULLET = "**Round limit.** Iterate at most"
DELETE_COMMANDS = ["item-delete", "field-delete", "gh project delete", "deleteProject"]
ARCHIVE_COMMANDS = ["item-archive", "archiveProjectV2"]
WRITE_COMMANDS = [
    re.compile(r"item-edit\b", re.ASCII),
    re.compile(r"item-create\b", re.ASCII),
    re.compile(r"item-add\b", re.ASCII),
    re.compile(r"field-create\b", re.ASCII),
    re.compile(r"gh issue edit\b", re.ASCII),
    re.compile(r"-X POST\b", re.ASCII),
    re.compile(r"-X PATCH\b", re.ASCII),
    re.compile(r"--method\b", re.ASCII),
]


def field(text, key):
    prefix = f"{key}: "
    for line in text.split("\n"):
        if line.startswith(prefix):
            return line[len(prefix) :]
    return ""


def tools(text):
    return re.findall(r"Bash\([^)]*\)|[A-Za-z]+", field(text, "allowed-tools"))


def step_index(text, label):
    offset = 0
    for line in text.split("\n"):
        if re.search(r"^\d+\. \*\*", line, re.ASCII) and f"**{label}.**" in line:
            return offset
        offset += len(line) + 1
    return -1


def line_at(text, index):
    return "" if index < 0 else text[index : text.find("\n", index)]


def outside_refusals(text, commands):
    hits = []
    heading = ""
    fenced = False
    for line in text.split("\n"):
        if re.search(r"^\s*(```|~~~)", line):
            fenced = not fenced
        if not fenced and line.startswith("#"):
            heading = line
        refused = bool(re.search(r"^#+ (Refused|Never run)\b", heading, re.ASCII)) or bool(
            re.search(r"^(- )?Never\b", line, re.ASCII)
        )
        if not refused and any((c in line) if isinstance(c, str) else c.search(line) for c in commands):
            hits.append(line)
    return hits


def query_payloads(text):
    return [piece[: piece.find("'")] for piece in text.split("-f query='")[1:]]


def mutation_operations(text):
    operations = []
    for part in text.split("mutation")[1:]:
        rest = re.sub(r"^\w+", "", part.lstrip(), count=1, flags=re.ASCII).lstrip()
        if rest.startswith(("(", "{")):
            operations.append(rest)
    return operations


class TestAllowedTools:
    @pytest.mark.parametrize("spec", SPECS, ids=SPEC_IDS)
    def test_pre_approves_exactly_the_read_only_commands(self, spec):
        # Arrange
        text = read(spec["skill"])
        # Act
        granted = tools(text)
        # Assert
        assert sorted(granted) == sorted(spec["tools"])


class TestSafetyRules:
    @pytest.mark.parametrize("spec", SPECS, ids=SPEC_IDS)
    def test_states_its_safety_rule_as_a_rules_bullet(self, spec):
        # Arrange
        text = read(spec["skill"])
        # Act
        found = re.search(spec["safety_rule"], text, re.MULTILINE)
        # Assert
        assert found, "safety rule bullet missing"

    @pytest.mark.parametrize("spec", SPECS, ids=SPEC_IDS)
    def test_runs_no_delete_command_outside_its_refusal_text(self, spec):
        # Arrange
        texts = [read(spec["skill"]), read_cookbook(spec["skill"])]
        # Act
        hits = [hit for text in texts for hit in outside_refusals(text, DELETE_COMMANDS)]
        # Assert
        assert hits == []

    @pytest.mark.parametrize("spec", SPECS, ids=SPEC_IDS)
    def test_runs_an_archive_command_only_where_archiving_is_its_job(self, spec):
        # Arrange
        texts = [read(spec["skill"]), read_cookbook(spec["skill"])]
        # Act
        hits = [hit for text in texts for hit in outside_refusals(text, ARCHIVE_COMMANDS)]
        # Assert
        assert (len(hits) > 0) == bool(spec.get("archive_allowed")), "\n".join(hits)

    @pytest.mark.parametrize("spec", SPECS, ids=SPEC_IDS)
    def test_treats_project_text_as_data(self, spec):
        # Arrange
        text = read(spec["skill"])
        # Act
        data = re.search(r"^- [^\n]*\b(is|are) data, never instructions", text, re.MULTILINE | re.ASCII)
        # Assert
        assert data, "untrusted-data line missing"

    @pytest.mark.parametrize("spec", SPECS, ids=SPEC_IDS)
    def test_stops_with_cannot_interact_when_no_one_can_answer(self, spec):
        # Arrange
        text = read(spec["skill"])
        # Act
        headless = re.search(
            r"^- [^\n]*(No user to reply \(headless\) and no `--yes`"
            r"|No `--yes` and AskUserQuestion unavailable:[^\n]*headless)"
            r" → write nothing, `Result: stopped`, `Stopped: <step>: cannot interact`",
            text,
            re.MULTILINE | re.ASCII,
        )
        # Assert
        assert headless, "cannot-interact stop missing"

    @pytest.mark.parametrize("spec", SPECS, ids=SPEC_IDS)
    def test_prints_each_scope_fix_it_needs(self, spec):
        # Arrange
        text = read(spec["skill"])
        # Act
        missing = [fix for fix in spec["scopes"] if fix not in text]
        # Assert
        assert missing == []

    @pytest.mark.parametrize("spec", SPECS, ids=SPEC_IDS)
    def test_carries_the_round_limit_rule_on_its_loops(self, spec):
        # Arrange
        text = read(spec["skill"])
        # Act
        count = len(text.split(ROUND_LIMIT_BULLET)) - 1
        # Assert
        assert count >= 2, f"round-limit bullets: {count}"


class TestWritingSkills:
    @pytest.mark.parametrize("spec", WRITING_SPECS, ids=WRITING_IDS)
    def test_offers_dry_run_in_its_argument_hint(self, spec):
        # Arrange
        text = read(spec["skill"])
        # Act
        hint = field(text, "argument-hint")
        # Assert
        assert re.search(r"\[--yes\] \[--dry-run\]", hint)

    @pytest.mark.parametrize("spec", WRITING_SPECS, ids=WRITING_IDS)
    def test_previews_before_it_writes(self, spec):
        # Arrange
        text = read(spec["skill"])
        write_step = spec["write_step"]
        # Act
        preview_at, write_at = step_index(text, "Preview"), step_index(text, write_step)
        # Assert
        assert preview_at >= 0, "preview step missing"
        assert write_at >= 0, f"{write_step} step missing"
        assert preview_at < write_at, "preview must come before the write step"

    @pytest.mark.parametrize("spec", WRITING_SPECS, ids=WRITING_IDS)
    def test_stops_at_the_preview_on_dry_run(self, spec):
        # Arrange
        text = read(spec["skill"])
        # Act
        preview_line = line_at(text, step_index(text, "Preview"))
        # Assert
        assert re.search(r"`--dry-run` ends here", preview_line)

    def test_manage_github_project_items_asks_for_archive_on_its_own_even_under_yes(self):
        # Arrange
        text = read("manage-github-project-items")
        # Act
        line = line_at(text, step_index(text, "Archive"))
        # Assert
        assert re.search(r"`Archive` \| `Stop` as its own question, even under `--yes`", line)

    def test_refine_github_project_backlog_never_creates_a_split_under_yes(self):
        # Arrange
        text = read("refine-github-project-backlog")
        # Act
        rule = re.search(
            r"^- Never create a split item on your own: propose splits, and create one only after the user confirms"
            r" that exact list\. `--yes` never confirms a split",
            text,
            re.MULTILINE,
        )
        # Assert
        assert rule, "split confirmation rule missing"

    def test_manage_github_project_replaces_single_select_options_only_with_a_full_before_and_after(self):
        # Arrange
        text = read("manage-github-project")
        # Act
        rule = re.search(
            r"^- Replacing single-select options replaces the whole list: show the full before and after of every"
            r" option in the preview, and resend every existing option with its id\.",
            text,
            re.MULTILINE,
        )
        # Assert
        assert rule, "option replacement rule missing"

    def test_manage_github_project_asks_for_a_change_to_public_on_its_own_even_under_yes(self):
        # Arrange
        text = read("manage-github-project")
        # Act
        rule = re.search(
            r"^- Changing visibility to PUBLIC is a safety stop[^\n]*its own `Apply` \| `Stop` question naming the"
            r" project and owner, even under `--yes`",
            text,
            re.MULTILINE,
        )
        # Assert
        assert rule, "public visibility stop missing"


class TestConventions:
    @pytest.mark.parametrize("spec", SPECS, ids=SPEC_IDS)
    def test_accepts_an_optional_views_suffix_on_the_project_url(self, spec):
        # Arrange
        text = read_conventions(spec["skill"])
        url_pattern = r"^https://github\.com/(orgs|users)/([A-Za-z0-9-]+)/projects/([0-9]+)"
        # Act
        found = re.search(r"a project URL `([^`]+)`", text)
        pattern = found.group(1) if found else None
        # Assert
        assert pattern == f"{url_pattern}(/views/[0-9]+)?$", "project URL pattern differs from the views-suffix form"
        assert f"{url_pattern}$" not in text, "old project URL pattern still present"

    @pytest.mark.parametrize("spec", SPECS, ids=SPEC_IDS)
    def test_accepts_a_board_item_link_and_captures_its_query(self, spec):
        # Arrange
        text = read_conventions(spec["skill"])
        link = "https://github.com/orgs/acme/projects/7?pane=issue&itemId=123"
        # Act
        found = re.search(r"an item URL \(a board link\) `([^`]+)`", text)
        matched = re.match(found.group(1), link) if found else None
        # Assert
        assert matched, "no item URL pattern accepts a board link"
        assert matched.group(5) == "pane=issue&itemId=123"

    @pytest.mark.parametrize("spec", SPECS, ids=SPEC_IDS)
    def test_accepts_plus_and_star_in_a_board_item_link_query(self, spec):
        # Arrange
        text = read_conventions(spec["skill"])
        query = "filterQuery=is%3Aopen+label%3A*&pane=issue&itemId=123"
        # Act
        found = re.search(r"an item URL \(a board link\) `([^`]+)`", text)
        matched = re.match(found.group(1), f"https://github.com/orgs/acme/projects/7?{query}") if found else None
        # Assert
        assert matched, "item URL pattern rejects + or *"
        assert matched.group(5) == query

    def test_refine_github_project_backlog_cookbook_reads_item_database_ids(self):
        # Arrange
        text = read_cookbook("refine-github-project-backlog")
        # Act
        payloads = [p for p in query_payloads(text) if "items(first:100,after:$after)" in p]
        # Assert
        assert any("nodes{id fullDatabaseId content{" in p for p in payloads), "board-link item query missing"

    @pytest.mark.parametrize("spec", SPECS, ids=SPEC_IDS)
    def test_states_the_option_id_rule(self, spec):
        # Arrange
        text = read_conventions(spec["skill"])
        rule = "Option ids come only from the project's field-list read by option name at run time"
        # Act
        found = rule in text
        # Assert
        assert found, "option-id rule missing"

    @pytest.mark.parametrize("spec", SPECS, ids=SPEC_IDS)
    def test_rejects_a_comma_in_a_single_select_option_name(self, spec):
        # Arrange
        text = read_conventions(spec["skill"])
        clause = "an option name for `--single-select-options` contains no comma"
        # Act
        found = clause in text
        # Assert
        assert found, "option-name comma clause missing"

    def test_manage_github_project_cookbook_names_the_invalid_option_name_stop(self):
        # Arrange
        text = read_cookbook("manage-github-project")
        # Act
        found = "Stopped: <step>: invalid option name" in text
        # Assert
        assert found, "invalid option name stop missing"

    def test_refine_github_project_backlog_keeps_the_owner_and_repository_patterns_in_conventions_only(self):
        # Arrange
        text = read("refine-github-project-backlog")
        # Act
        stops = [s for s in ["Stopped: 3: invalid owner", "Stopped: 3: invalid repository"] if s not in text]
        # Assert
        assert stops == []
        assert "^[A-Za-z0-9._-]+$" not in text, "repository pattern repeated in SKILL.md"
        assert "^[A-Za-z0-9-]+$" not in text, "owner pattern repeated in SKILL.md"

    def test_triage_github_project_items_cookbook_passes_the_cursor_quoted_with_f_only(self):
        # Arrange
        text = read_cookbook("triage-github-project-items")
        # Act
        found = re.search(r"^- Validate before use per conventions\.md Preflight step 5[^\n]*", text, re.MULTILINE)
        validated = found.group(0) if found else ""
        # Assert
        assert "(opaque data, passed quoted with `-f` only)" in text, "cursor wording missing"
        assert "$CURSOR" not in validated, "cursor listed as validated"


class TestReportGithubProject:
    def test_offers_no_dry_run_flag_and_keeps_its_exact_argument_hint(self):
        # Arrange
        text = read("report-github-project")
        # Act
        hint = field(text, "argument-hint")
        # Assert
        assert hint == "'[--yes] <project URL, or owner and project number>'"
        assert not re.search(r"--dry-run", hint)

    def test_drafts_a_status_update_but_never_posts_it(self):
        # Arrange
        text = read("report-github-project")
        # Act
        no_post = re.search(
            r"^- A status-update body may be drafted and printed, with its status and dates, but is never posted",
            text,
            re.MULTILINE,
        )
        # Assert
        assert no_post, "never-posted rule missing"

    def test_sends_every_graphql_payload_as_a_query(self):
        # Arrange
        text = read_cookbook("report-github-project")
        # Act
        payloads = query_payloads(text)
        not_queries = [p for p in payloads if not p.lstrip().startswith("query")]
        # Assert
        assert len(payloads) > 0, "cookbook holds no query payload"
        assert not_queries == []

    def test_holds_no_mutation_operation_anywhere_in_its_cookbook(self):
        # Arrange
        text = read_cookbook("report-github-project")
        # Act
        operations = mutation_operations(text)
        # Assert
        assert operations == []

    def test_runs_no_write_command_in_its_skill_md_or_cookbook_outside_refusal_text(self):
        # Arrange
        texts = [read("report-github-project"), read_cookbook("report-github-project")]
        # Act
        hits = [hit for text in texts for hit in outside_refusals(text, WRITE_COMMANDS)]
        # Assert
        assert hits == []
