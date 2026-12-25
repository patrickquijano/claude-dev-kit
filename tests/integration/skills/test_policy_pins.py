import json
import re

import pytest
from support import ROOT, load_script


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
            "Write scope: <absolute path of Dockerfile in the app dir> "
            "<absolute path of .dockerignore at the context root>"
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
    def test_briefs_md_keeps_the_first_30_lines_and_reports_k_more(self, skill):
        # Arrange
        line = find_line(
            read("skills", skill, "references", "briefs.md"),
            lambda ln: re.match(r"^Return: (cdk:)?implement-spec's Output block only", ln) is not None,
        )
        # Act
        found = overflow(30, line)
        # Assert
        assert found, "overflow rule missing"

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

    def test_build_dockerfile_flow_md_keeps_the_first_80_reviewer_lines(self):
        # Arrange
        line = find_line(
            read("skills", "build-dockerfile", "references", "flow.md"),
            lambda ln: ln.startswith("- Step 6, reviewer:"),
        )
        # Act
        found = overflow(80, line)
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


class TestPluginShipsNoHooks:
    # Repo hooks in .claude/settings.json are not shipped, so they are not checked here.
    def test_has_no_hooks_folder(self):
        # Arrange
        folder = ROOT / "hooks"
        # Act
        found = shipped_files(folder)
        # Assert
        assert not found, "hooks/ would ship plugin hooks"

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
    def test_frontmatter_declares_no_hooks(self, pattern):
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
        assert [name for name, block in blocks.items() if re.search(r"^hooks:", block.group(1), re.MULTILINE)] == []
