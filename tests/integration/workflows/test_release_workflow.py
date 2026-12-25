import re

import pytest
from support import ROOT

WORKFLOW = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
TAG_RELEASE = (ROOT / ".github" / "workflows" / "tag-release.yml").read_text(encoding="utf-8")
LINT = (ROOT / ".github" / "workflows" / "lint.yml").read_text(encoding="utf-8")
JOBS_TEXT = WORKFLOW[WORKFLOW.find("\njobs:\n") :]
INSTALLS = re.compile(r"\bp?npm (ci|install|i|add|dlx|exec)\b")


def job(name):
    lines = JOBS_TEXT.split("\n")
    if f"  {name}:" not in lines:
        return ""
    start = lines.index(f"  {name}:")
    rest = lines[start + 1 :]
    end = next((i for i, line in enumerate(rest) if re.fullmatch(r" {2}[a-z-]+:", line)), -1)
    return "\n".join(rest if end == -1 else rest[:end]) + "\n"


def permissions_block(text):
    lines = text.split("\n")
    at = next((i for i, line in enumerate(lines) if line.strip() == "permissions:"), -1)
    if at == -1:
        return []
    entries = []
    for line in lines[at + 1 :]:
        if not re.fullmatch(r" {2,}[a-z-]+: \w+", line, re.ASCII):
            break
        entries.append(line.strip())
    return entries


class TestPnpmSetup:
    @pytest.mark.parametrize("text", [WORKFLOW, LINT], ids=["release", "lint"])
    def test_installs_a_sha_pinned_pnpm_before_node(self, text):
        # Arrange
        pnpm = re.search(r"uses: pnpm/action-setup@[0-9a-f]{40} # v\d+\.\d+\.\d+\n", text)
        # Act
        ordered = pnpm is not None and pnpm.start() < text.index("uses: actions/setup-node@")
        # Assert
        assert ordered, "pnpm/action-setup must be pinned by SHA and come before actions/setup-node"

    def test_lint_installs_from_the_frozen_lockfile_and_runs_the_repo_scripts(self):
        # Arrange
        commands = ["pnpm install --frozen-lockfile", "pnpm run lint", "pnpm test", "pnpm run audit"]
        # Act
        missing = [c for c in commands if f"run: {c}\n" not in LINT]
        # Assert
        assert missing == []


class TestReleaseYmlJobSplit:
    def test_has_a_verify_job_and_a_release_job(self):
        # Arrange
        names = re.findall(r"^ {2}([a-z-]+):$", JOBS_TEXT, re.MULTILINE)
        # Act
        found = [n for n in names if n in ("verify", "release")]
        # Assert
        assert found == ["verify", "release"]

    def test_verify_reads_contents_only_and_installs_without_scripts(self):
        # Arrange
        verify = job("verify")
        # Act
        permissions = re.search(r"permissions:\n {6}contents: read\n", verify) is not None
        install = re.search(r"run: pnpm install --frozen-lockfile --ignore-scripts\n", verify) is not None
        # Assert
        assert permissions, "verify must have contents: read"
        assert install, "verify must run pnpm install --frozen-lockfile --ignore-scripts"
        assert (re.search(r"contents: write", verify) is not None) is False

    def test_verify_runs_the_tests_and_the_audit(self):
        # Arrange
        verify = job("verify")
        # Act
        tests = re.search(r"run: pnpm test\n", verify) is not None
        audit = re.search(r"run: pnpm run audit\n", verify) is not None
        # Assert
        assert tests, "verify must run pnpm test"
        assert audit, "verify must run pnpm run audit"

    def test_release_needs_verify_writes_contents_and_installs_nothing(self):
        # Arrange
        release = job("release")
        # Act
        needs = re.search(r"^ {4}needs: verify$", release, re.MULTILINE) is not None
        write = re.search(r"permissions:\n {6}contents: write\n", release) is not None
        installs = INSTALLS.search(release) is not None
        # Assert
        assert needs, "release must need verify"
        assert write, "release must have contents: write"
        assert installs is False

    @pytest.mark.parametrize(
        ("command", "expected"),
        [
            ("npm ci", True),
            ("pnpm install --frozen-lockfile", True),
            ("npm i left-pad", True),
            ("pnpm add left-pad", True),
            ("pnpm dlx cowsay", True),
            ("npm exec cowsay", True),
            ("pnpm test", False),
            ("pnpm run audit", False),
            ("npm info left-pad", False),
        ],
    )
    def test_the_install_pattern_matches_every_command_that_fetches_a_package(self, command, expected):
        # Arrange
        line = f"        run: {command}\n"
        # Act
        matched = INSTALLS.search(line) is not None
        # Assert
        assert matched is expected

    def test_both_jobs_check_out_the_pushed_sha_never_the_tag_ref(self):
        # Arrange
        jobs = [job(name) for name in ["verify", "release"]]
        # Act
        sha = [len([ln for ln in j.split("\n") if ln.strip() == "ref: ${{ inputs.sha || github.sha }}"]) for j in jobs]
        tag_ref = [any(ln.strip().startswith("ref:") and "refs/tags/" in ln for ln in j.split("\n")) for j in jobs]
        # Assert
        assert sha == [1, 1]
        assert tag_ref == [False, False]

    def test_release_asserts_the_tag_commit_equals_the_checked_out_head_before_creating_the_release(self):
        # Arrange
        lines = job("release").split("\n")

        def index(needle):
            return next((i for i, ln in enumerate(lines) if needle in ln), -1)

        # Act
        fetch = index("git fetch --no-tags origin")
        rev_parse = index('git rev-parse "refs/tags/${TAG}^{commit}"')
        compare = index('"$tag_sha" != "$(git rev-parse HEAD)"')
        create = index("gh release create")
        # Assert
        assert fetch != -1, "release must fetch the tag before rev-parse"
        assert fetch < rev_parse, "release must fetch the tag before rev-parse"
        assert rev_parse < compare, "release must compare the rev-parse result"
        assert compare != -1, "release must assert before gh release create"
        assert compare < create, "release must assert before gh release create"

    def test_both_checkouts_pin_persist_credentials_false(self):
        # Arrange
        jobs = [job(name) for name in ["verify", "release"]]
        # Act
        pinned = [len([ln for ln in j.split("\n") if ln.strip() == "persist-credentials: false"]) for j in jobs]
        checkouts = [len([ln for ln in j.split("\n") if "uses: actions/checkout@" in ln]) for j in jobs]
        # Assert
        assert checkouts == [1, 1]
        assert pinned == [1, 1]

    def test_the_workflow_and_each_job_grant_exactly_one_permission(self):
        # Arrange
        top = WORKFLOW[: WORKFLOW.find("\njobs:\n")]
        # Act
        found = [permissions_block(top), permissions_block(job("verify")), permissions_block(job("release"))]
        # Assert
        assert found == [["contents: read"], ["contents: read"], ["contents: write"]]


class TestReleaseYmlReuse:
    def test_is_callable_with_a_tag_and_a_sha_input(self):
        # Arrange
        call = WORKFLOW[WORKFLOW.find("  workflow_call:") : WORKFLOW.find("\npermissions:")]
        # Act
        inputs = re.findall(r"^ {6}([a-z]+):$", call, re.MULTILINE)
        # Assert
        assert inputs == ["tag", "sha"]


class TestTagReleaseYml:
    def test_runs_on_every_push_to_main_and_by_dispatch(self):
        # Arrange
        on = TAG_RELEASE[TAG_RELEASE.find("on:") : TAG_RELEASE.find("\npermissions:")]
        # Act
        checks = [re.search(r, on) is not None for r in [r"branches: \[main\]", r"workflow_dispatch:"]]
        # Assert
        assert checks == [True, True]
        assert (re.search(r"paths:", on) is not None) is False

    def test_grants_write_only_to_the_tag_and_release_jobs(self):
        # Arrange
        top = TAG_RELEASE[: TAG_RELEASE.find("\njobs:\n")]
        # Act
        writes = re.findall(r"contents: write", TAG_RELEASE)
        # Assert
        assert re.search(r"permissions:\n {2}contents: read\n", top)
        assert len(writes) == 2

    def test_checks_the_changelog_section_before_it_creates_the_tag(self):
        # Arrange
        match = re.search(r"release[-_]notes\.(?:mjs|py) section", TAG_RELEASE)
        notes = match.start() if match else -1
        create = TAG_RELEASE.find("git/refs")
        # Act
        ordered = notes != -1 and notes < create
        # Assert
        assert ordered

    def test_calls_release_yml_with_the_tag_and_sha_it_resolved(self):
        # Arrange
        call = TAG_RELEASE[TAG_RELEASE.find("\n  release:\n") :]
        # Act
        checks = [
            re.search(r, call) is not None
            for r in [
                r"needs: tag",
                r"uses: \./\.github/workflows/release\.yml",
                r"tag: \$\{\{ needs\.tag\.outputs\.tag \}\}",
                r"sha: \$\{\{ needs\.tag\.outputs\.sha \}\}",
            ]
        ]
        # Assert
        assert checks == [True, True, True, True]
