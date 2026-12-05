import re

import pytest
from support import load_script

mod = load_script("skills/build-gitlab-ci/scripts/lint_ci.py")

ROOT = "stages:\n  - test\ninclude:\n  - local: '/.gitlab/ci/*.gitlab-ci.yml'\n"
JOB = "---\nunit-test:\n  stage: test\n  script:\n    - true\n"
NOT_INSTALLED = mod.RunResult(error=FileNotFoundError("missing"))


def ok(stdout=""):
    return mod.RunResult(0, stdout, "")


def fail(stderr="", stdout=""):
    return mod.RunResult(1, stdout, stderr)


def valid_response(_host, _path, _headers, _body):
    return mod.FetchResult(True, '{"valid":true}')


class Setup:
    """Stub deps over an in-memory repo; `table` maps a command to its result, an unlisted command is not installed."""

    def __init__(self, table=None, env=None, fetch=None, files=None):
        self.written = {}
        self.logs = []
        self.errors = []
        fs = files if files is not None else {"/r/.gitlab-ci.yml": ROOT, "/r/.gitlab/ci/unit-test.gitlab-ci.yml": JOB}
        table = table or {}

        def run(cmd, args):
            entry = table.get(cmd, NOT_INSTALLED)
            return entry(args) if callable(entry) else entry

        def fetch_default(*_args):
            raise AssertionError("fetch must not be called")

        self.deps = mod.Deps(
            run=run,
            fetch=fetch or fetch_default,
            exists=lambda p: p in fs or any(k.startswith(f"{p}/") for k in fs),
            read_file=fs.__getitem__,
            read_dir=lambda p: [k[len(p) + 1 :] for k in fs if k.startswith(f"{p}/")],
            write_file=self.written.__setitem__,
            make_temp_dir=lambda: "/work",
            rm=lambda _p: None,
            env=env or {},
            log=self.logs.append,
            error=self.errors.append,
        )


class TestMergePipeline:
    def test_drops_the_local_include_and_the_include_header_it_leaves_empty(self):
        # Arrange
        jobs = [JOB]
        # Act
        merged = mod.merge_pipeline(ROOT, jobs)
        # Assert
        assert "local:" not in merged
        assert not re.search(r"^include:", merged, re.MULTILINE)
        assert "unit-test:" in merged

    def test_strips_separator_lines_from_job_files_and_appends_them_in_the_given_order(self):
        # Arrange
        jobs = ["---\na:\n  script: [x]\n", "---\nb:\n  script: [y]\n"]
        # Act
        merged = mod.merge_pipeline("stages: [test]\n", jobs)
        # Assert
        assert not re.search(r"^---$", merged, re.MULTILINE)
        assert merged.index("a:") < merged.index("b:")

    def test_keeps_an_include_header_that_still_has_a_remote_entry(self):
        # Arrange
        root = "include:\n  - local: '/.gitlab/ci/a.gitlab-ci.yml'\n  - remote: 'https://example.com/x.yml'\n"
        # Act
        merged = mod.merge_pipeline(root, [])
        # Assert
        assert merged == "include:\n  - remote: 'https://example.com/x.yml'\n"

    def test_keeps_a_root_without_includes_unchanged(self):
        # Arrange
        root = "stages:\n  - test\n"
        # Act
        merged = mod.merge_pipeline(root, [])
        # Assert
        assert merged == root


class TestParseRemote:
    @pytest.mark.parametrize(
        ("url", "expected"),
        [
            ("https://gitlab.com/group/sub/proj.git", {"host": "gitlab.com", "path": "group/sub/proj"}),
            ("git@gitlab.example.com:group/proj.git", {"host": "gitlab.example.com", "path": "group/proj"}),
            ("ssh://git@gitlab.example.com:2222/group/proj", {"host": "gitlab.example.com", "path": "group/proj"}),
        ],
    )
    def test_parses_https_scp_and_ssh_urls(self, url, expected):
        # Arrange / Act
        res = mod.parse_remote(url)
        # Assert
        assert res == expected

    @pytest.mark.parametrize(
        "url",
        ["https://gitlab.com/group/../x?y=$(id)", "", "not a url", None, "https://gitlab.com"],
    )
    def test_rejects_a_malformed_non_string_or_injected_remote(self, url):
        # Arrange / Act
        res = mod.parse_remote(url)
        # Assert
        assert res is None


class TestMain:
    def test_merges_job_files_calls_glab_and_exits_0_when_valid(self):
        # Arrange
        s = Setup({"glab": ok("CI/CD YAML is valid\n")})
        # Act
        code = mod.main(["/r"], s.deps)
        # Assert
        merged = s.written["/work/merged.gitlab-ci.yml"]
        assert code == 0
        assert s.logs[0] == "method=glab\nCI/CD YAML is valid"
        assert "unit-test:" in merged
        assert not re.search(r"local:|^---$|^include:", merged, re.MULTILINE)

    def test_exits_1_and_prints_the_raw_message_when_glab_reports_invalid(self):
        # Arrange
        s = Setup({"glab": fail("", "jobs:unit-test config contains unknown keys: foo\n")})
        # Act
        code = mod.main(["/r"], s.deps)
        # Assert
        assert code == 1
        assert "unknown keys: foo" in s.logs[0]

    @pytest.mark.parametrize("stderr", ["401 Unauthorized", "GET /user: HTTP 403 Forbidden", "authentication failed"])
    def test_falls_back_to_yamllint_when_glab_is_not_authenticated(self, stderr):
        # Arrange
        s = Setup({"glab": fail(stderr), "yamllint": ok()})
        # Act
        code = mod.main(["/r"], s.deps)
        # Assert
        assert code == 0
        assert s.logs[0].startswith("method=yamllint scope=syntax")

    def test_keeps_a_glab_lint_error_that_merely_contains_401_as_the_final_result(self):
        # Arrange
        s = Setup({"glab": fail("", "line 401: jobs:unit-test script is invalid\n"), "yamllint": ok()})
        # Act
        code = mod.main(["/r"], s.deps)
        # Assert
        assert code == 1
        assert s.logs[0].startswith("method=glab\n")

    def test_validates_with_pyyaml_when_no_other_tool_exists_and_exits_0_when_it_parses(self):
        # Arrange
        s = Setup({"python3": ok()})
        # Act
        code = mod.main(["/r"], s.deps)
        # Assert
        assert code == 0
        assert s.logs[0].startswith("method=pyyaml scope=syntax")

    def test_exits_1_with_the_pyyaml_error_when_the_yaml_does_not_parse(self):
        # Arrange
        s = Setup({"python3": lambda args: ok() if args[2] == "import yaml" else fail("yaml.scanner.ScannerError")})
        # Act
        code = mod.main(["/r"], s.deps)
        # Assert
        assert code == 1
        assert s.logs[0].startswith("method=pyyaml scope=syntax\nyaml.scanner.ScannerError")

    def test_never_sends_the_token_to_an_origin_host_other_than_gitlab_com_when_gitlab_host_is_unset(self):
        # Arrange
        s = Setup(
            {"git": ok("https://attacker.example/g/p.git\n"), "yamllint": ok()},
            env={"GITLAB_TOKEN": "glpat-secret"},
        )
        # Act
        code = mod.main(["/r"], s.deps)
        # Assert
        assert code == 0
        assert s.logs[0].startswith("method=yamllint")

    def test_sends_the_token_to_gitlab_host_when_it_matches_a_self_managed_origin(self):
        # Arrange
        calls = []

        def fetch(host, path, headers, body):
            calls.append((host, path, headers["PRIVATE-TOKEN"]))
            return mod.FetchResult(True, '{"valid":true}')

        s = Setup(
            {"git": ok("git@git.corp.example:g/p.git\n")},
            env={"GITLAB_TOKEN": "t", "GITLAB_HOST": "git.corp.example"},
            fetch=fetch,
        )
        # Act
        code = mod.main(["/r"], s.deps)
        # Assert
        assert code == 0
        assert calls == [("git.corp.example", "/api/v4/projects/g%2Fp/ci/lint", "t")]

    def test_reads_the_remote_of_the_given_repo_root(self):
        # Arrange
        seen = []

        def git(args):
            seen.append(args)
            return ok("https://gitlab.com/g/p.git\n")

        s = Setup({"git": git}, env={"GITLAB_TOKEN": "t"}, fetch=valid_response)
        # Act
        mod.main(["/r"], s.deps)
        # Assert
        assert seen[0] == ["-C", "/r", "remote", "get-url", "origin"]

    def test_falls_through_to_yamllint_when_the_remote_cannot_be_parsed(self):
        # Arrange
        s = Setup({"git": ok("not a url\n"), "yamllint": ok()}, env={"GITLAB_TOKEN": "t"})
        # Act
        code = mod.main(["/r"], s.deps)
        # Assert
        assert code == 0
        assert s.logs[0].startswith("method=yamllint")

    def test_exits_2_when_no_validator_is_available(self):
        # Arrange
        s = Setup({"python3": fail()})
        # Act
        code = mod.main(["/r"], s.deps)
        # Assert
        assert code == 2
        assert s.logs[0] == "method=none"
        assert "no validator" in s.errors[0]

    def test_uses_the_api_when_gitlab_token_is_set_and_exits_0_when_valid_never_printing_the_token(self):
        # Arrange
        calls = []

        def fetch(host, path, headers, body):
            calls.append((host, path, headers["PRIVATE-TOKEN"]))
            return mod.FetchResult(True, '{"valid":true,"errors":[]}')

        s = Setup({"git": ok("git@gitlab.com:g/p.git\n")}, env={"GITLAB_TOKEN": "glpat-secret"}, fetch=fetch)
        # Act
        code = mod.main(["/r"], s.deps)
        # Assert
        assert code == 0
        assert calls == [("gitlab.com", "/api/v4/projects/g%2Fp/ci/lint", "glpat-secret")]
        assert s.logs[0].startswith("method=api\n")
        assert not any("glpat-secret" in t for t in [*s.logs, *s.errors])

    def test_exits_1_when_the_api_reports_the_pipeline_invalid(self):
        # Arrange
        def fetch(*_args):
            return mod.FetchResult(True, '{"valid":false,"errors":["bad"]}')

        s = Setup({"git": ok("https://gitlab.com/g/p.git\n")}, env={"GITLAB_TOKEN": "t"}, fetch=fetch)
        # Act
        code = mod.main(["/r"], s.deps)
        # Assert
        assert code == 1
        assert '"valid":false' in s.logs[0]

    def test_falls_through_to_yamllint_when_the_api_request_fails(self):
        # Arrange
        def fetch(*_args):
            raise ConnectionError("fetch failed")

        s = Setup({"git": ok("https://gitlab.com/g/p.git\n"), "yamllint": ok()}, env={"GITLAB_TOKEN": "t"}, fetch=fetch)
        # Act
        code = mod.main(["/r"], s.deps)
        # Assert
        assert code == 0
        assert s.logs[0].startswith("method=yamllint")

    def test_falls_through_to_yamllint_when_the_api_answers_with_an_error_status(self):
        # Arrange
        def fetch(*_args):
            return mod.FetchResult(False, "")

        s = Setup({"git": ok("https://gitlab.com/g/p.git\n"), "yamllint": ok()}, env={"GITLAB_TOKEN": "t"}, fetch=fetch)
        # Act
        code = mod.main(["/r"], s.deps)
        # Assert
        assert code == 0
        assert s.logs[0].startswith("method=yamllint")

    def test_exits_1_when_gitlab_ci_yml_is_missing(self):
        # Arrange
        s = Setup(files={})
        # Act
        code = mod.main(["/nowhere"], s.deps)
        # Assert
        assert code == 1
        assert "no .gitlab-ci.yml in /nowhere" in s.errors[0]
