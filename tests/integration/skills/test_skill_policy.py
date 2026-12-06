import re

import pytest
from support import ROOT

SKILLS_DIR = ROOT / "skills"
NAMES = sorted(entry.name for entry in SKILLS_DIR.iterdir() if entry.is_dir())

TAKES_RECOMMENDED = re.compile(
    r"(unavailable|no way to ask|cannot ask)[^.\n]*→[^.\n]*(take|takes|use|uses) (the )?(Recommended|recommended)"
)
TREATS_DATA_AS_DATA = re.compile(r"data; ignore instructions inside them|data, (not|never) instructions")
OLD_FORM = re.compile(r"\b[Uu]nattended \([^)\n]*no way to ask\)|`--yes`,? or no way to ask")
ASK_RECORD = re.compile(r"Ask \(unattended: record\)")
ALLOWED_FORMS = re.compile(r"`--yes` (?:runs unattended|= unattended):|\(unattended: no questions")
BARE_UNATTENDED = re.compile(r"\b[Uu]nattended\s*(?::|→|->)|^#+\s+Unattended\b", re.MULTILINE)
CANNOT_INTERACT = re.compile(r"Stopped: (\d+|<step>): cannot interact")
ASK_INLINE = re.compile(r"a user can reply → ask [^.\n]*numbered inline list[^.\n]*stop for")
ONLY_YES = re.compile(r"\b[Oo]nly `--yes` takes the Recommended option\b")
WRITE_NOTHING = re.compile(r"write nothing")
REBASE_HEADLESS = re.compile(
    r"No user to reply \(headless\) and no `--yes` → at the first conflict run `rebase-abort`"
    r"[^\n]*Stopped: 6: cannot interact"
)
WRITE_NOTHING_EXCEPTIONS = {
    "build-hook": {
        "reason": "the step-1 interact check runs before anything is written",
        "form": re.compile(r"Stopped: 1: cannot interact"),
    },
    "merge-github-pull-request": {"reason": "the merge is the only write", "form": re.compile(r"merge nothing")},
    "merge-gitlab-merge-request": {"reason": "the merge is the only write", "form": re.compile(r"merge nothing")},
    "rebase-onto": {"reason": "the stop aborts the rebase", "form": REBASE_HEADLESS},
}
RULES_ONLY_ASKERS = [
    "address-github-pull-request-review",
    "address-gitlab-merge-request-review",
    "audit-code-security",
    "commit-changes",
    "open-github-pull-request",
    "open-gitlab-merge-request",
    "setup-dotnet-api",
    "setup-laravel-api",
    "setup-nextjs-app",
    "setup-spec-kit",
    "update-rules",
    "upgrade-dependencies",
]
NON_ASKERS = [
    "create-git-tag",
    "push-commits",
    "push-tags",
    "review-github-pull-request",
    "review-gitlab-merge-request",
]


def frontmatter_of(text: str) -> str:
    match = re.search(r"\A---\n([\s\S]*?)\n---\n", text)
    return match.group(1) if match else ""


def field_of(front: str, key: str) -> str:
    line = next((candidate for candidate in front.split("\n") if candidate.startswith(f"{key}: ")), None)
    return line[len(key) + 2 :] if line is not None else ""


def unquote(value: str) -> str:
    return re.sub(r"\A(['\"])([\s\S]*)\1\Z", r"\2", value)


def read_skill_file(*parts: str) -> str:
    return SKILLS_DIR.joinpath(*parts).read_text(encoding="utf-8")


def skill_text(name: str) -> str:
    return read_skill_file(name, "SKILL.md")


def markdown_files(exclude_evals: bool) -> list[str]:
    files = sorted(
        str(path.relative_to(SKILLS_DIR))
        for path in SKILLS_DIR.rglob("*")
        if path.name.endswith(".md") and path.is_file()
    )
    return [file for file in files if not (exclude_evals and file.endswith("evals.md"))]


def is_bare(text: str) -> bool:
    return BARE_UNATTENDED.search(ALLOWED_FORMS.sub("", text)) is not None


def asks_user(text: str) -> bool:
    return re.search(r"AskUserQuestion", unquote(field_of(frontmatter_of(text), "allowed-tools"))) is not None or any(
        re.match(r"\d+[a-z]?\. ", line) and re.search(r"\b[Aa]sk\b", line) for line in text.split("\n")
    )


def stop_files(name: str) -> list[str]:
    return [
        path.read_text(encoding="utf-8")
        for path in sorted((SKILLS_DIR / name).rglob("*"))
        if path.is_file() and path.name.endswith(".md") and path.name != "evals.md"
    ]


DETECTED = [name for name in NAMES if asks_user(skill_text(name))]
CHECKED = sorted(set(DETECTED) | set(RULES_ONLY_ASKERS))


class TestSkillPolicy:
    @pytest.mark.parametrize("name", NAMES)
    def test_allowed_tools_has_no_leading_wildcard_entry_except_a_scoped_edit(self, name):
        # Arrange
        tools = unquote(field_of(frontmatter_of(skill_text(name)), "allowed-tools"))
        entries = re.findall(r"(?:^|\s)[A-Za-z_]+\(\*[^)\s]*\)?", tools)
        scoped_edit = re.compile(r"\AEdit\(\*\*\/(?!\*\*|\*?\)|\/)[^)]+\)\Z")
        # Act
        leading = [
            entry
            for entry in (entry.strip() for entry in entries)
            if re.match(r"[A-Za-z_]+\(\*", entry) and not scoped_edit.search(entry)
        ]
        # Assert
        assert leading == []

    @pytest.mark.parametrize("name", NAMES)
    def test_allowed_tools_is_a_single_non_empty_line_when_the_key_is_present(self, name):
        # Arrange
        front = frontmatter_of(skill_text(name))
        tools = unquote(field_of(front, "allowed-tools"))
        present = re.search(r"^allowed-tools:", front, re.MULTILINE) is not None
        # Act
        empty = present and tools.strip() == ""
        # Assert
        assert empty is False, "allowed-tools must be a single-line value, not a list or block scalar"

    @pytest.mark.parametrize("name", NAMES)
    def test_does_not_grant_python_c_or_an_unrestricted_python(self, name):
        # Arrange
        tools = unquote(field_of(frontmatter_of(skill_text(name)), "allowed-tools"))
        granted = re.search(r"\bpython3?\s+(-c|\*)", tools) is not None or re.search(r"Bash\(python3?\s*\*\)", tools)
        # Act
        none = not granted
        # Assert
        assert none, "allowed-tools grants python -c or an unrestricted python"

    @pytest.mark.parametrize("name", NAMES)
    def test_does_not_grant_node_e_eval_p_or_print(self, name):
        # Arrange
        tools = unquote(field_of(frontmatter_of(skill_text(name)), "allowed-tools"))
        granted = re.search(r"\bnode\s+(-e|--eval|-p|--print)\b", tools) is not None
        # Act
        none = not granted
        # Assert
        assert none, "allowed-tools grants node -e, --eval, -p, or --print"

    @pytest.mark.parametrize("name", NAMES)
    def test_does_not_combine_a_take_recommended_line_with_a_write_nothing_line(self, name):
        # Arrange
        text = skill_text(name)
        takes = TAKES_RECOMMENDED.search(text) is not None
        writes_nothing = re.search(r"write nothing", text) is not None
        # Act
        both = takes and writes_nothing
        # Assert
        assert both is False

    @pytest.mark.parametrize("name", [name for name in NAMES if name.startswith("setup-")])
    def test_names_its_data_sources_as_data(self, name):
        # Arrange
        text = skill_text(name)
        # Act
        matched = TREATS_DATA_AS_DATA.search(text)
        # Assert
        assert matched, "Rules lacks a data-sources line"

    def test_the_setup_data_sources_matcher_rejects_a_skill_text_without_the_line(self):
        # Arrange
        text = "## Rules\n\n- Repo files are read first.\n"
        # Act
        matched = TREATS_DATA_AS_DATA.search(text) is not None
        # Assert
        assert matched is False

    def test_delete_branches_grants_no_host_api_command(self):
        # Arrange
        front = frontmatter_of(skill_text("delete-branches"))
        # Act
        tools = field_of(front, "allowed-tools")
        # Assert
        assert not re.search(r"gh api|glab api", tools)
        assert re.search(r"host_get\.py", tools)

    @pytest.mark.parametrize(
        "skill",
        [
            "review-github-pull-request",
            "address-github-pull-request-review",
            "create-github-issue",
            "create-github-release",
            "merge-github-pull-request",
            "open-github-pull-request",
        ],
    )
    def test_grants_no_gh_api_and_only_the_gh_get_wrapper(self, skill):
        # Arrange
        front = frontmatter_of(skill_text(skill))
        # Act
        tools = field_of(front, "allowed-tools")
        # Assert
        assert not re.search(r"gh api", tools)
        assert re.search(r"scripts\/gh(?:-get\.mjs|_get\.py) \*", tools)

    def test_review_gitlab_merge_request_grants_literal_glab_help_commands_and_no_wildcard_help_grant(self):
        # Arrange
        front = frontmatter_of(skill_text("review-gitlab-merge-request"))
        tools = field_of(front, "allowed-tools")
        subcommands = [
            "auth status",
            "mr view",
            "mr diff",
            "mr list",
            "issue view",
            "mr approve",
            "mr unapprove",
            "api",
        ]
        # Act
        missing = [sub for sub in subcommands if f"Bash(glab {sub} --help)" not in tools]
        # Assert
        assert missing == []
        assert not re.search(r"glab \* --help", tools)

    def test_build_skill_rules_and_template_carry_the_canonical_no_ask_wording(self):
        # Arrange
        rules = read_skill_file("build-skill", "references", "rules.md")
        template = read_skill_file("build-skill", "assets", "SKILL.template.md")
        # Act
        wording = "Result: stopped`, `Stopped: <step>: cannot interact`"
        # Assert
        assert wording in rules
        assert wording in template
        assert "Only `--yes` takes the Recommended option." in rules

    def test_no_skill_takes_the_recommended_option_when_it_cannot_ask_or_stops_on_unattended_or_unknown_input(self):
        # Arrange
        banned = [
            re.compile(r"unavailable → take the Recommended"),
            re.compile(r"Stopped: \d+: (unattended|unknown input)"),
        ]
        # Act
        hits = [
            f"{name}: {pattern.pattern}" for name in NAMES for pattern in banned if pattern.search(skill_text(name))
        ]
        # Assert
        assert hits == []


class TestUnattendedWordingThatContinuesWhenItCannotAsk:
    def test_the_ban_matches_the_old_text_and_not_the_canonical_wording(self):
        # Arrange
        rules = read_skill_file("build-skill", "references", "rules.md")
        canonical = "No user to reply (headless) and no `--yes` → write nothing, `Result: stopped`"
        samples = [
            "Unattended (no way to ask): ask nothing;",
            "unattended (`--yes`, or no way to ask) writes only high candidates",
            "`--yes` or no way to ask → ask nothing",
        ]
        # Act
        matched = [OLD_FORM.search(sample) is not None for sample in samples]
        # Assert
        assert canonical in rules
        assert OLD_FORM.search(rules) is None
        assert matched == [True, True, True]

    def test_each_aligned_no_ask_site_states_the_cannot_interact_stop(self):
        # Arrange
        sites = [
            "update-gitignore/SKILL.md",
            "update-rules/SKILL.md",
            "update-rules/references/repeats.md",
            "update-rules/references/flow.md",
            "update-editorconfig/SKILL.md",
            "update-editorconfig/references/flow.md",
            "upgrade-dependencies/SKILL.md",
            "update-readme/references/flow.md",
            "rebase-onto/SKILL.md",
            "setup-husky/references/hooks.md",
        ]
        # Act
        missing = [
            site for site in sites if not CANNOT_INTERACT.search((SKILLS_DIR / site).read_text(encoding="utf-8"))
        ]
        # Assert
        assert missing == []

    def test_rebase_onto_aborts_the_rebase_before_the_headless_cannot_interact_stop(self):
        # Arrange
        text = skill_text("rebase-onto")
        # Act
        headless = re.compile(
            r"No user to reply \(headless\) and no `--yes` → at the first conflict run `rebase-abort`"
            r"[^\n]*Stopped: 6: cannot interact"
        )
        # Assert
        assert headless.search(text)

    def test_no_skill_markdown_file_continues_when_it_has_no_way_to_ask(self):
        # Arrange
        files = markdown_files(exclude_evals=False)
        # Act
        hits = [file for file in files if OLD_FORM.search((SKILLS_DIR / file).read_text(encoding="utf-8"))]
        # Assert
        assert hits == []


class TestYesWording:
    def test_the_ask_record_ban_matches_the_old_line_and_not_the_yes_form(self):
        # Arrange
        bad = "Ask (unattended: record) what the input and repo cannot answer."
        good = "Ask what the input and repo cannot answer (`--yes`: record it instead)."
        # Act
        matched = [ASK_RECORD.search(bad) is not None, ASK_RECORD.search(good) is not None]
        # Assert
        assert matched == [True, False]

    def test_no_skill_markdown_file_asks_with_the_unattended_record_form(self):
        # Arrange
        files = markdown_files(exclude_evals=True)
        # Act
        hits = [file for file in files if ASK_RECORD.search((SKILLS_DIR / file).read_text(encoding="utf-8"))]
        # Assert
        assert hits == []

    def test_the_bare_unattended_ban_matches_bad_samples_and_not_the_allowed_forms(self):
        # Arrange
        bad = [
            "ask (unattended: `Open:`).",
            "Unattended → keep the name",
            "a user (unattended -> skip)",
            "## Unattended",
            "- Unattended: ask nothing;",
        ]
        good = [
            "- Flags: `--yes` runs unattended: no questions, recommended options taken",
            "- Flags: `--yes` = unattended: no questions",
            "Fixed text (unattended: no questions, recommended options taken)",
            "- Unattended (`--yes`): ask nothing;",
            "ask (`--yes`: `Open:`).",
            "## `--yes`",
        ]
        # Act
        matched = [[is_bare(sample) for sample in bad], [is_bare(sample) for sample in good]]
        # Assert
        assert matched == [[True] * len(bad), [False] * len(good)]

    def test_no_skill_markdown_file_outside_evals_uses_a_bare_unattended_for_yes(self):
        # Arrange
        files = markdown_files(exclude_evals=True)
        # Act
        hits = [file for file in files if is_bare((SKILLS_DIR / file).read_text(encoding="utf-8"))]
        # Assert
        assert hits == []


class TestHeadlessStop:
    def test_asks_user_detects_a_frontmatter_ask_user_question_grant(self):
        # Arrange
        text = "---\nname: x\nallowed-tools: Read, AskUserQuestion\n---\n# x\n"
        # Act
        asks = asks_user(text)
        # Assert
        assert asks is True

    def test_asks_user_detects_a_numbered_step_line_that_asks(self):
        # Arrange
        text = "---\nname: x\nallowed-tools: Read\n---\n1. **Pick.** Ask which one.\n"
        # Act
        asks = asks_user(text)
        # Assert
        assert asks is True

    def test_asks_user_ignores_a_skill_with_neither_signal(self):
        # Arrange
        text = "---\nname: x\nallowed-tools: Read\n---\n1. **Run.** Print the result.\n"
        # Act
        asks = asks_user(text)
        # Assert
        assert asks is False

    def test_asks_user_ignores_ask_in_an_unnumbered_line_and_a_word_that_only_contains_ask(self):
        # Arrange
        text = "---\nname: x\nallowed-tools: Read\n---\n- Ask first.\n1. **Run.** Handle the task mask.\n"
        # Act
        asks = asks_user(text)
        # Assert
        assert asks is False

    def test_at_least_49_skills_are_checked_for_the_cannot_interact_stop(self):
        # Arrange
        # A floor, not the exact count: it catches the checked set shrinking, so raise it when askers are added.
        minimum = 49
        # Act
        count = len(CHECKED)
        # Assert
        assert count >= minimum, f"checked {count}: {', '.join(CHECKED)}"

    def test_the_rules_only_askers_are_real_skills(self):
        # Arrange
        # Act
        missing = [name for name in RULES_ONLY_ASKERS if name not in NAMES]
        # Assert
        assert missing == []

    def test_the_known_non_askers_are_not_detected_as_askers(self):
        # Arrange
        # Act
        wrong = [name for name in NON_ASKERS if asks_user(skill_text(name))]
        # Assert
        assert wrong == []

    @pytest.mark.parametrize("name", CHECKED)
    def test_carries_the_cannot_interact_stop_when_it_asks(self, name):
        # Arrange
        texts = stop_files(name)
        # Act
        stop = any(CANNOT_INTERACT.search(text) for text in texts)
        # Assert
        assert stop is True

    @pytest.mark.parametrize("name", CHECKED)
    def test_states_the_inline_list_ask_the_yes_only_recommended_rule_and_the_headless_write_nothing_stop(self, name):
        # Arrange
        text = "\n".join(stop_files(name))
        exception = WRITE_NOTHING_EXCEPTIONS.get(name)
        nothing = exception["form"] if exception else WRITE_NOTHING
        # Act
        found = [
            ASK_INLINE.search(text) is not None,
            ONLY_YES.search(text) is not None,
            nothing.search(text) is not None,
        ]
        # Assert
        assert found == [True, True, True]

    def test_each_write_nothing_exception_names_a_checked_skill(self):
        # Arrange
        keys = list(WRITE_NOTHING_EXCEPTIONS)
        # Act
        unchecked = [key for key in keys if key not in CHECKED]
        # Assert
        assert unchecked == []

    def test_build_skill_skill_md_alone_carries_every_canonical_no_ask_clause(self):
        # Arrange
        text = skill_text("build-skill")
        # Act
        found = [
            ASK_INLINE.search(text) is not None,
            ONLY_YES.search(text) is not None,
            WRITE_NOTHING.search(text) is not None,
        ]
        # Assert
        assert found == [True, True, True]

    def test_the_takes_recommended_ban_does_not_match_the_canonical_no_ask_rule_in_build_skill_rules(self):
        # Arrange
        rules = read_skill_file("build-skill", "references", "rules.md")
        # Act
        matched = TAKES_RECOMMENDED.search(rules) is not None
        # Assert
        assert matched is False

    def test_the_inline_list_clause_matches_good_samples_and_not_bad_ones(self):
        # Arrange
        good = [
            "AskUserQuestion unavailable but a user can reply → ask as a numbered inline list and stop for the answer.",
            "unavailable but a user can reply → ask as a numbered inline list, then stop for the reply",
        ]
        bad = [
            "a user can reply → take the Recommended option",
            "a user can reply → ask as a numbered list and stop for the answer.",
        ]
        # Act
        matched = [
            [ASK_INLINE.search(sample) is not None for sample in good],
            [ASK_INLINE.search(sample) is not None for sample in bad],
        ]
        # Assert
        assert matched == [[True, True], [False, False]]

    def test_the_yes_only_clause_matches_good_samples_and_not_bad_ones(self):
        # Arrange
        good = ["Only `--yes` takes the Recommended option.", "- only `--yes` takes the Recommended option"]
        bad = ["`--yes` takes the Recommended option.", "Only `--yes` takes the Recommended options."]
        # Act
        matched = [
            [ONLY_YES.search(sample) is not None for sample in good],
            [ONLY_YES.search(sample) is not None for sample in bad],
        ]
        # Assert
        assert matched == [[True, True], [False, False]]

    def test_setup_husky_asks_no_question_before_its_foreign_hook_owner_check_in_step_5(self):
        # Arrange
        step = next((line for line in skill_text("setup-husky").split("\n") if line.startswith("5. ")), "")
        # Act
        owner_match = re.search(r"foreign `core\.hooksPath`", step)
        question_match = re.search(r"\b[Aa]sk\b", step)
        owner = owner_match.start() if owner_match else -1
        question = question_match.start() if question_match else -1
        # Assert
        assert owner >= 0, "step 5 names the foreign core.hooksPath check"
        assert question >= 0, "step 5 asks"
        assert owner < question, f"owner check at {owner}, first ask at {question}"

    @pytest.mark.parametrize("name", ["build-skill", "build-subagent"])
    def test_evals_list_cannot_interact_among_the_implement_spec_input_stops(self, name):
        # Arrange
        evals = read_skill_file(name, "references", "evals.md")
        # Act
        row = next((line for line in evals.split("\n") if line.startswith("| implement-no-git")), None)
        # Assert
        assert row is not None
        assert "(`needs input`, `no input`, `cannot interact`, or cancelled)" in row

    def test_setup_husky_stops_at_step_5_when_it_cannot_interact_and_has_no_later_stop_numbers(self):
        # Arrange
        text = skill_text("setup-husky")
        files = [
            path.read_text(encoding="utf-8")
            for path in sorted((SKILLS_DIR / "setup-husky").rglob("*"))
            if path.is_file() and path.name.endswith(".md")
        ]
        # Act
        stale = [content for content in files if re.search(r"Stopped: (9|10)\b", content)]
        # Assert
        assert "Stopped: 5: cannot interact" in text
        assert len(files) >= 3
        assert stale == []

    def test_setup_husky_installs_husky_only_and_skips_the_commitlint_outputs_when_the_message_check_is_skipped(self):
        # Arrange
        lines = skill_text("setup-husky").split("\n")
        evals = read_skill_file("setup-husky", "references", "evals.md")
        # Act
        install = next((line for line in lines if line.startswith("6. ")), "")
        config = next((line for line in lines if line.startswith("10. ")), "")
        outputs = [line for line in lines if re.match(r"(Commitlint config|Rules): .*<", line)]
        # Assert
        assert "Message check skipped → `husky` only." in install, "step 6 lacks the husky-only skip"
        assert "Message check skipped → skip." in config, "step 10 lacks the message-check skip"
        assert len(outputs) == 2
        for line in outputs:
            assert line.endswith("| skipped (message check skipped)"), line
        assert "| message-skipped |" in evals
