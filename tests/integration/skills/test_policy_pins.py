import json
import re

import pytest
from support import ROOT, eval_case, load_script


def read(*parts):
    return ROOT.joinpath(*parts).read_text(encoding="utf-8")


def allowed_tools(skill):
    match = re.search(r"^allowed-tools: .*$", read("skills", skill, "SKILL.md"), re.MULTILINE)
    return match.group(0) if match else ""


def bash_rules(tools, command):
    pieces = [piece.strip().replace('"', "") for piece in tools.split("Bash(")[1:]]
    return [rule for rule in pieces if rule.startswith(f"{command} ")]


def overflow(n, line):
    return (
        f"over the cap → keep the first {n} lines and add `+<k> more` under `Open:`; never treat it as malformed."
        in line
    )


def find_line(text, predicate):
    return next((line for line in text.split("\n") if predicate(line)), None)


class TestFixedPolicyPins:
    def test_build_dockerfile_brief_writes_only_the_dockerfile_and_the_dockerignore(self):
        # Arrange
        text = read("skills", "build-dockerfile", "references", "briefs.md")
        # Act
        match = re.search(r"^Write scope: .*$", text, re.MULTILINE)
        scope = match.group(0) if match else None
        # Assert
        expected = (
            "Write scope: <absolute path of the target Dockerfile> <absolute path of .dockerignore at the context root>"
        )
        assert scope == expected

    @pytest.mark.parametrize("skill", ["build-github-action", "build-github-workflow"])
    def test_allows_git_ls_remote_over_https_github_com_only(self, skill):
        # Arrange
        tools = allowed_tools(skill)
        # Act
        https = "Bash(git ls-remote --tags --refs https://github.com/*)" in tools
        # Assert
        assert https, "https ls-remote rule missing"
        for rule in bash_rules(tools, "git ls-remote"):
            assert rule.endswith(" https://github.com/*)") or rule == "git ls-remote --tags --refs origin)", (
                f"unguarded ls-remote rule: {rule}"
            )

    @pytest.mark.parametrize("skill", ["build-github-action", "build-github-workflow"])
    def test_narrows_gh_api_to_the_runner_images_readme(self, skill):
        # Arrange
        tools = allowed_tools(skill)
        # Act
        narrow = (
            "Bash(gh api -H 'Accept: application/vnd.github.raw+json' repos/actions/runner-images/contents/README.md)"
            in tools
        )
        # Assert
        assert narrow, "narrow gh api rule missing"
        for rule in bash_rules(tools, "gh api"):
            assert "*" not in rule, f"wildcard gh api rule: {rule}"

    def test_setup_devcontainer_passes_the_tag_list_through_a_scratch_file_not_a_heredoc(self):
        # Arrange
        text = read("skills", "setup-devcontainer", "references", "practices.md")
        # Act
        scratch = "to a session scratch file outside the repo (never into the shell command text)" in text
        # Assert
        assert scratch, "scratch-file wording missing"
        assert not re.search(r"heredoc", text, re.IGNORECASE)

    def test_build_skill_naming_md_renames_only_on_a_broken_hard_rule_or_an_ask(self):
        # Arrange
        line = read("skills", "build-skill", "references", "naming.md").split("\n")[2]
        # Act
        rule = (
            "in update and improve only when the current name breaks a hard rule or the user asks to rename "
            "(a rename moves the folder and breaks `/name` callers)" in line
        )
        # Assert
        assert rule, "rename rule missing"

    def test_build_dockerfile_practices_stops_at_step_4_with_no_input_under_yes(self):
        # Arrange
        text = read("skills", "build-dockerfile", "references", "practices.md")
        # Act
        stop = "`--yes`: no tag to take, so `Result: stopped`, `Stopped: 4: no input`, base image tag" in text
        # Assert
        assert stop, "step 4 stop missing"

    def test_upgrade_dependencies_skips_a_pip_install_without_a_virtual_environment(self):
        # Arrange
        text = read("skills", "upgrade-dependencies", "references", "managers.md")
        # Act
        skip = "report that project's checks as `skipped (no venv)`, never as pass" in text
        # Assert
        assert skip, "pip no-venv skip missing"
        assert not re.search(r"python -m venv|virtualenv ", text)


class TestReleaseAndPermissionPins:
    def test_release_check_reader_compares_shas_only_and_never_tests_ancestry(self):
        # Arrange
        text = read(".claude", "skills", "release-plugin", "references", "subagents.md")
        # Act
        sha = "head-sha-equal: yes | no" in text
        # Assert
        assert sha, "head-sha-equal return line missing"
        assert re.search(r"compare the two shas only; never test ancestry or merge state", text)
        assert re.search(r"\(shas only, no ancestry test\)", text)

    def test_release_md_breaking_list_names_slash_commands_and_the_subagent_return_format(self):
        # Arrange
        text = read(".claude", "rules", "release.md")
        # Act
        breaking = find_line(text, lambda line: line.startswith("- **Breaking**"))
        # Assert
        assert re.search(r"slash command", breaking)
        assert re.search(r"`## Return`", breaking)

    @pytest.mark.parametrize("skill", ["setup-devcontainer", "push-tags", "create-git-tag", "delete-branches"])
    def test_allows_no_git_c_rule(self, skill):
        # Arrange
        tools = allowed_tools(skill)
        # Act
        found = re.search(r"git -C", tools) is not None
        # Assert
        assert len(tools) > 0, "allowed-tools line missing"
        assert found is False


class TestReturnCapOverflowRule:
    # audit-code keeps Result: and Stopped: and has its own pin in test_safety_stops.py STOPS["audit-code"].
    @pytest.mark.parametrize(
        "skill",
        [
            "audit-skill",
            "audit-subagent",
            "build-docker-compose",
            "build-docker-swarm-compose",
            "build-dockerfile",
            "build-github-action",
            "build-github-workflow",
            "build-gitlab-ci",
            "build-hook",
            "build-skill",
            "build-subagent",
            "setup-devcontainer",
            "upgrade-dependencies",
        ],
    )
    def test_briefs_md_keeps_result_and_stopped_and_reports_k_more(self, skill):
        # Arrange
        text = read("skills", skill, "references", "briefs.md")
        # Act
        match = re.search(
            r"^Return: (?:cdk:)?implement-spec's Output block only \(`Files:`, `Open:`, `Result:`, `Stopped:`\),"
            r" at most 30 lines; over the cap → keep the `Result:` and `Stopped:` lines and the first 28 others,"
            r" and add `\+<k> more` under `Open:`; never treat it as malformed\.$",
            text,
            re.MULTILINE,
        )
        # Assert
        assert match, "over-cap rule can drop Result: and Stopped:"

    def test_build_docker_compose_briefs_md_keeps_the_first_20_reviewer_lines(self):
        # Arrange
        line = find_line(
            read("skills", "build-docker-compose", "references", "briefs.md"),
            lambda ln: ln.startswith("Return: one line per missed item"),
        )
        # Act
        found = overflow(20, line)
        # Assert
        assert found, "overflow rule missing"

    def test_build_docker_compose_flow_md_keeps_the_first_20_image_tag_lines(self):
        # Arrange
        line = find_line(
            read("skills", "build-docker-compose", "references", "flow.md"),
            lambda ln: ln.startswith("- Step 5, image tags:"),
        )
        # Act
        found = overflow(20, line)
        # Assert
        assert found, "overflow rule missing"

    def test_build_dockerfile_flow_md_keeps_checks_tool_output_and_the_first_78_others(self):
        # Arrange
        line = find_line(
            read("skills", "build-dockerfile", "references", "flow.md"),
            lambda ln: ln.startswith("- Step 6, reviewer:"),
        )
        # Act
        found = (
            "over the cap → keep the `Checks:` and `Tool output:` lines and the first 78 others, "
            "and add `+<k> more` under `Open:`; never treat it as malformed."
        ) in line
        # Assert
        assert found, "overflow rule missing"


class TestReadmeDocumentsUserSetVariables:
    @pytest.mark.parametrize(
        ("skill", "variable"),
        [
            ("build-gitlab-ci", "GITLAB_TOKEN"),
            ("build-gitlab-ci", "GITLAB_HOST"),
            ("update-statusline", "NO_COLOR"),
            ("setup-local-sonarqube", "SONAR_PORT"),
        ],
    )
    def test_compatibility_bullet_names_the_skill_and_its_variable(self, skill, variable):
        # Arrange
        section = read("README.md").partition("\n## Compatibility\n")[2].partition("\n## ")[0]
        # Act
        bullet = find_line(
            section,
            lambda ln: ln.startswith("- ") and f"`/cdk:{skill}`" in ln and f"`{variable}`" in ln,
        )
        # Assert
        assert bullet, f"no Compatibility bullet names both /cdk:{skill} and {variable}"


def hook_handlers():
    settings = json.loads(read(".claude", "settings.json"))
    return [
        (event, handler)
        for event, groups in settings["hooks"].items()
        for group in groups
        for handler in group["hooks"]
    ]


def step_seconds(event):
    """Worst-case total of the step timeouts of the script registered for `event`."""
    if event == "PreToolUse":
        return 0  # the commit gate spawns nothing
    if event == "Stop":
        stop = load_script(".claude/hooks/stop.py")
        return len(stop.SCRIPTS) * stop.TIMEOUT
    post = load_script(".claude/hooks/post_tool_use.py")
    most_steps = max(len(post.steps(f"a{suffix}")) for suffix in (".py", ".md", ".yaml", ".json"))
    return post.GIT_TIMEOUT + most_steps * post.STEP_TIMEOUT + post.VALIDATE_TIMEOUT


def timeout_covers(timeout, seconds):
    return timeout >= seconds + 5


class TestRepoHookRegistration:
    def test_registers_exactly_the_three_hook_scripts(self):
        # Arrange
        prefix = "${CLAUDE_PROJECT_DIR}/.claude/hooks/"
        # Act
        registered = [(event, handler["command"], handler["args"]) for event, handler in hook_handlers()]
        # Assert
        assert registered == [
            ("PreToolUse", "python3", [f"{prefix}pre_tool_use.py"]),
            ("PostToolUse", "python3", [f"{prefix}post_tool_use.py"]),
            ("Stop", "python3", [f"{prefix}stop.py"]),
        ]

    @pytest.mark.parametrize("event", ["PreToolUse", "PostToolUse", "Stop"])
    def test_handler_timeout_covers_the_step_timeouts(self, event):
        # Arrange
        timeouts = [handler["timeout"] for name, handler in hook_handlers() if name == event]
        # Act
        seconds = step_seconds(event)
        # Assert
        assert timeouts, f"no {event} handler"
        assert all(timeout_covers(timeout, seconds) for timeout in timeouts), f"{timeouts} < {seconds} + 5"

    @pytest.mark.parametrize(("timeout", "covered"), [(245, True), (250, True), (244, False), (240, False)])
    def test_timeout_check_needs_5_seconds_of_margin(self, timeout, covered):
        # Arrange / Act
        result = timeout_covers(timeout, 240)
        # Assert
        assert result is covered


def shipped_files(folder):
    """Entries under `folder` that would ship: anything but real directories and `__pycache__` content."""
    if folder.is_file():
        return [folder]
    return [
        path
        for path in folder.rglob("*")
        if "__pycache__" not in path.relative_to(folder).parts and (path.is_symlink() or not path.is_dir())
    ]


GATE_SCRIPT = ROOT / "hooks" / "scratch_file_gate.py"
# Their exact `hooks:` block is pinned by test_scratch_file_gate_policy.py.
GATED_SKILLS = {
    f"skills/{skill}/SKILL.md"
    for skill in (
        "address-github-pull-request-review",
        "address-gitlab-merge-request-review",
        "create-github-issue",
        "create-gitlab-issue",
        "merge-github-pull-request",
        "merge-gitlab-merge-request",
        "open-github-pull-request",
        "open-gitlab-merge-request",
        "review-github-pull-request",
        "review-gitlab-merge-request",
    )
}


class TestPluginShipsOnlyTheScratchFileGate:
    # Repo hooks in .claude/settings.json are not shipped, so they are not checked here.
    def test_hooks_folder_holds_only_the_gate(self):
        # Arrange
        folder = ROOT / "hooks"
        # Act
        found = shipped_files(folder)
        # Assert
        assert found == [GATE_SCRIPT], "hooks/ would ship more than the scratch-file gate"

    @pytest.mark.parametrize("name", ["hooks.json", "lib/a.py"])
    def test_hooks_check_flags_a_file_outside_pycache(self, tmp_path, name):
        # Arrange
        file = tmp_path / "hooks" / name
        file.parent.mkdir(parents=True)
        file.write_text("x", encoding="utf-8")
        # Act
        found = shipped_files(tmp_path / "hooks")
        # Assert
        assert found == [file]

    @pytest.mark.parametrize("name", ["__pycache__/a.pyc", "lib/__pycache__/b.pyc"])
    def test_hooks_check_ignores_leftover_pycache(self, tmp_path, name):
        # Arrange
        file = tmp_path / "hooks" / name
        file.parent.mkdir(parents=True)
        file.write_bytes(b"x")
        # Act
        found = shipped_files(tmp_path / "hooks")
        # Assert
        assert found == []

    def test_plugin_json_declares_no_hooks(self):
        # Arrange
        text = read(".claude-plugin", "plugin.json")
        # Act
        manifest = json.loads(text)
        # Assert
        assert manifest["name"] == "cdk"
        assert "hooks" not in manifest

    def test_marketplace_plugin_entries_declare_no_hooks(self):
        # Arrange
        text = read(".claude-plugin", "marketplace.json")
        # Act
        plugins = json.loads(text)["plugins"]
        # Assert
        assert plugins, "no plugin entries to check"
        assert [entry["name"] for entry in plugins if "hooks" in entry] == []

    @pytest.mark.parametrize("pattern", ["skills/*/SKILL.md", "agents/*.md"])
    def test_frontmatter_declares_no_other_hooks(self, pattern):
        # Arrange
        paths = sorted(ROOT.glob(pattern))
        # Act
        blocks = {
            path.relative_to(ROOT).as_posix(): re.match(
                r"---\n(.*?)\n---\n", path.read_text(encoding="utf-8"), re.DOTALL
            )
            for path in paths
        }
        # Assert
        assert blocks, f"nothing matches {pattern}"
        assert [name for name, block in blocks.items() if block is None] == []
        declared = {name for name, block in blocks.items() if re.search(r"^hooks:", block.group(1), re.MULTILINE)}
        assert declared - GATED_SKILLS == set()


RULE_PINS = {
    "compose-major-only-tag-listing": (
        "skills/build-docker-compose/references/practices.md",
        "name=<requested version>` (the request is a `major` or `major.minor`; none → omit `name=`)",
    ),
    "compose-major-only-tag-filter": (
        "skills/build-docker-compose/references/practices.md",
        "keep only tags whose leading version parts equal it (`16` keeps `16.x`, never `1.16`)",
    ),
    "compose-major-only-brief": (
        "skills/build-docker-compose/references/flow.md",
        "requested `major` or `major.minor`, or none",
    ),
    "swarm-finds-compose-yml": (
        "skills/build-docker-swarm-compose/references/flow.md",
        "`compose.yaml`, `compose.yml`, `compose.*.yaml`",
    ),
    "swarm-keeps-compose-yml-plain": (
        "skills/build-docker-swarm-compose/references/flow.md",
        "`docker-compose.yaml`, `compose.yml`, or `compose.yaml`) is read only for service facts",
    ),
    "repo-analyzer-gitignore-candidates-uncut": (
        "agents/repo-analyzer.md",
        "For kind `gitignore`, `Candidates:` stays full",
    ),
    "repo-analyzer-audited-lists-uncut": (
        "agents/repo-analyzer.md",
        "The `Instructions:` and `Tracked but ignored:` lists stay full",
    ),
    "version-resolver-takes-version-none": (
        "agents/version-resolver.md",
        "A requested version of none is not a missing input: omit `name=` from the tag listing.",
    ),
    "gitlab-target-name-rule": (
        "skills/open-gitlab-merge-request/SKILL.md",
        (
            "a target name that fails the step 2 branch-name rule → `Result: stopped`, "
            "`Stopped: 4: unsafe target branch name`"
        ),
    ),
    "github-pr-rejects-leading-plus": (
        "skills/open-github-pull-request/SKILL.md",
        "and not start with `-` or `+`",
    ),
    "gitlab-mr-rejects-leading-plus": (
        "skills/open-gitlab-merge-request/SKILL.md",
        "and not start with `-` or `+`",
    ),
    "delete-branches-skips-plus-upstream": (
        "skills/delete-branches/SKILL.md",
        "An upstream branch that starts with `+` → skip that branch's update too",
    ),
    "formatters-path-allowlist": (
        "skills/setup-formatters/references/flow.md",
        (
            "goes into a command only when it matches `^[A-Za-z0-9._/@+()\\[\\] -]+$` and does not start with `-`, "
            "and each one is single-quoted"
        ),
    ),
    "check-ignore-command-quotes-paths": (
        "skills/update-gitignore/references/commands.md",
        "| `check-ignore` | `git check-ignore -v '<path>'...` |",
    ),
    "check-ignore-escapes-quotes": (
        "skills/update-gitignore/references/commands.md",
        r"never a leading `/` pattern; single-quote each path, with each embedded `'` escaped as `'\''`",
    ),
    "tool-check-quotes-path": (
        "skills/upgrade-dependencies/references/commands.md",
        "`command -v '<executable path or name>'`",
    ),
    "tool-check-skips-unsafe-path": (
        "skills/upgrade-dependencies/references/commands.md",
        "a project path holding `'` or a newline is unsafe: run no command with it",
    ),
    "resolver-brief-quotes-python": (
        "skills/upgrade-dependencies/references/spawns.md",
        "a python path as `'<python>' -m pip`",
    ),
    "pip-revert-reinstalls-old-version": (
        "skills/upgrade-dependencies/references/validate.md",
        "after the restore and `frozen-install` run `pip install '<package>==<old version>'`",
    ),
    "verifier-failing-tests-on-any-fail": (
        "agents/change-verifier.md",
        "  Failing tests: <ids, full list | none reported> (fail only)\nRequired failing:",
    ),
    "merge-unresolvable-branch-asks": (
        "skills/merge-github-pull-request/SKILL.md",
        "ask for the PR number (`--yes` or no user to reply → `Result: stopped`, `Stopped: 2: ambiguous PR`)",
    ),
    "linters-config-location": (
        "skills/setup-linters/references/configs.md",
        (
            "Location: npm-tool configs and ignore files go in the package dir, "
            "all other configs and ignore files at the git root"
        ),
    ),
    "husky-hooks-rewrites-owned-stub": (
        "skills/setup-husky/references/hooks.md",
        "is skill-owned → rewrite its flags with `Edit` to the step 5 choice",
    ),
    "husky-step-9-rewrites-owned-stub": (
        "skills/setup-husky/SKILL.md",
        "a stub differing only in path prefix and step 5 flags is skill-owned → rewrite its flags",
    ),
    "github-issue-pr-target": (
        "skills/create-github-issue/SKILL.md",
        "`Stopped: 2: pull request, not an issue`",
    ),
    "github-issue-five-rounds": (
        "skills/create-github-issue/SKILL.md",
        "question rounds at most 5; then a required field still missing",
    ),
    "gitlab-issue-five-rounds": (
        "skills/create-gitlab-issue/SKILL.md",
        "question rounds at most 5; then a required field still missing",
    ),
    "gitlab-issue-url-override": (
        "skills/create-gitlab-issue/SKILL.md",
        "come from the URL and replace `origin`'s in every later command",
    ),
    "gitlab-issue-unsafe-url": (
        "skills/create-gitlab-issue/references/gitlab-mapping.md",
        "anything else → `Stopped: 2: unreadable issue URL`",
    ),
    "github-pr-unsafe-target": (
        "skills/open-github-pull-request/SKILL.md",
        "a base name that fails the step 2 branch-name rule → `Result: stopped`",
    ),
    "report-stale-cannot-interact": (
        "skills/report-github-project/SKILL.md",
        "no `--yes` and no one to answer → `Result: stopped`, `Stopped: 4: cannot interact`",
    ),
    "refine-no-input": (
        "skills/refine-github-project-backlog/SKILL.md",
        "under `--yes` → `Result: stopped`, `Stopped: 2: no input`",
    ),
    "release-first-release": (
        "skills/create-github-release/SKILL.md",
        "No release yet → skip `compare`",
    ),
    "delete-branches-yes-first-remote": (
        "skills/delete-branches/SKILL.md",
        "(`--yes`: the first remote listed)",
    ),
    "upgrade-dependencies-tool-check-quotes-python": (
        "skills/upgrade-dependencies/references/commands.md",
        "a python path as `'<python>' -m pip`",
    ),
    "review-github-author-stop": (
        "skills/review-github-pull-request/references/resolve.md",
        "`Stopped: 2: you are the PR author`; read no thread, spawn nothing, post nothing.",
    ),
    "review-gitlab-author-stop": (
        "skills/review-gitlab-merge-request/references/resolve.md",
        "`Stopped: 2: you are the MR author`; read no discussion, spawn nothing, post nothing.",
    ),
    "upgrade-dependencies-pip-version-before-upgrade": (
        "skills/upgrade-dependencies/references/commands.md",
        "pip: also record the package's installed version before the upgrade",
    ),
    "build-skill-exempt-o1-after-rounds": (
        "skills/build-skill/SKILL.md",
        "(a `scripts/` Fail, or a Stop; not 8c's exempt O1)",
    ),
    "build-skill-exempt-o1-after-evals": (
        "skills/build-skill/SKILL.md",
        "any such Fail but 8c's exempt O1 ends",
    ),
    "merge-gitlab-branch-allows-inner-plus": (
        "skills/merge-gitlab-merge-request/references/commands.md",
        "`^[A-Za-z0-9._/+-]+$` and does not start with `+`",
    ),
    "merge-gitlab-fix-names-the-step": (
        "skills/merge-gitlab-merge-request/references/gitlab-mapping.md",
        "Report the fix in `Stopped: <step>: <reason>`",
    ),
    "linters-preflight-stop-result": (
        "skills/setup-linters/SKILL.md",
        "Pre-flight stop → print the Output with `Result: stopped` and `Stopped:` and end.",
    ),
    "nextjs-package-name": (
        "skills/setup-nextjs-app/references/nextjs.md",
        "After `move-files`, set `name` in the root `package.json` to the target folder's npm-safe name",
    ),
    "merge-gitlab-unsafe-mr-url": (
        "skills/merge-gitlab-merge-request/SKILL.md",
        "anything else → `Result: stopped`, `Stopped: 2: unreadable MR URL`",
    ),
    "open-gitlab-unsafe-mr-url": (
        "skills/open-gitlab-merge-request/SKILL.md",
        "anything else → `Result: stopped`, `Stopped: 2: unreadable MR URL`",
    ),
    "formatters-pm-detect-quotes": (
        "skills/setup-formatters/references/commands.md",
        "--root '<git root>' --cwd '<directory the session started in>'",
    ),
    "formatters-pm-detect-escapes-quotes": (
        "skills/setup-formatters/references/commands.md",
        r"escape each embedded `'` in a value as `'\''`",
    ),
    "linters-pm-detect-quotes": (
        "skills/setup-linters/references/commands.md",
        "--root '<git root>' --cwd '<directory the session started in>'",
    ),
    "linters-pm-detect-escapes-quotes": (
        "skills/setup-linters/references/commands.md",
        r"escape each embedded `'` in a value as `'\''`",
    ),
    "husky-unsafe-path-runs-nothing": (
        "skills/setup-husky/references/commands.md",
        "A target or asset path holding `'` or a newline runs no command",
    ),
}

EVAL_PINS = [
    ("build-docker-compose", "major-only-version", "`name=16`"),
    ("create-github-issue", "pr-number-stops", "Stopped: 2: pull request, not an issue"),
    ("create-github-issue", "five-rounds-missing-field-stops", "Stopped: 5: missing <field>"),
    ("create-gitlab-issue", "five-rounds-missing-field-stops", "Stopped: 5: missing <field>"),
    ("create-gitlab-issue", "issue-url-overrides-origin", "Takes host, path, and IID from the URL"),
    ("create-gitlab-issue", "unsafe-issue-url-stops", "Stopped: 2: unreadable issue URL"),
    ("open-github-pull-request", "update-unsafe-target-stops", "Stopped: 4: unsafe target branch name"),
    ("open-github-pull-request", "plus-branch-name-stops", "Stopped: 2: unsafe branch name"),
    ("open-gitlab-merge-request", "plus-branch-name-stops", "Stopped: 2: unsafe branch name"),
    ("report-github-project", "stale-cannot-interact", "Stopped: 4: cannot interact"),
    ("refine-github-project-backlog", "yes-no-input", "Stopped: 2: no input"),
    ("create-github-release", "first-release", "No `compare` call"),
    ("delete-branches", "yes-first-remote", "`Remote: fork`"),
    ("delete-branches", "upstream-plus-skipped", "No `ff-update` for `fx`"),
    ("setup-formatters", "unsafe-file-name", "No command holds that name"),
    ("upgrade-dependencies", "unsafe-project-path", "`unsafe path`"),
    ("upgrade-dependencies", "pip-revert-downgrades", "`pip install 'requests==<old version>'`"),
    ("merge-github-pull-request", "unresolvable-branch-asks", "Stopped: 2: ambiguous PR"),
    ("setup-linters", "subdirectory-start", "`eslint.config.mjs` is written in `frontend/`"),
    ("setup-husky", "named-choice-rewrites-stub", "The stub gains `--skip-signing`"),
    ("address-open-items", "earlier-round-unmet-no-push", "No commit and no push"),
    ("merge-gitlab-merge-request", "unsafe-mr-url-stops", "Stopped: 2: unreadable MR URL"),
    ("open-gitlab-merge-request", "unsafe-mr-url-stops", "Stopped: 2: unreadable MR URL"),
    ("setup-nextjs-app", "package-name", "`package.json` `name` is `my-shop`"),
]


class TestReviewedBehaviorPins:
    @pytest.mark.parametrize(("path", "phrase"), RULE_PINS.values(), ids=RULE_PINS.keys())
    def test_keeps_the_rule(self, path, phrase):
        # Arrange
        text = read(path)
        # Act
        found = phrase in text
        # Assert
        assert found, f"{path} lost: {phrase}"

    @pytest.mark.parametrize(("skill", "case_id", "phrase"), EVAL_PINS)
    def test_eval_case_states_the_outcome(self, skill, case_id, phrase):
        # Arrange
        case = eval_case(f"skills/{skill}", case_id)
        # Act
        found = phrase in case
        # Assert
        assert found, f"{skill} eval {case_id} lacks: {phrase}"


class TestSwarmUpdateHardening:
    def test_update_mode_adds_no_hardening_value_and_lists_the_missing_required_ones(self):
        # Arrange
        text = read("skills", "build-docker-swarm-compose", "references", "flow.md")
        # Act
        line = find_line(text, lambda row: row.startswith("- Update mode → keep intent"))
        # Assert
        assert "add no hardening value the input did not ask for" in line
        assert "each missing **Required** one goes under `Open:` with its fix" in line
