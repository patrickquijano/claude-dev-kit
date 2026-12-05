import dataclasses
import errno
import json
import re

import pytest
from support import load_script

mod = load_script("skills/audit-code-security/scripts/audit_records.py")

DROP = object()

# Inline copy of the bundled report schema, served through the stubbed fs.
SCHEMA = {
    "type": "object",
    "$defs": {"coverage": {"enum": ["covered", "deferred", "out_of_scope"]}},
    "properties": {
        "root": {"type": "string"},
        "head": {"type": "string"},
        "profile": {"enum": ["quick", "standard", "deep"]},
        "range": {"type": ["string", "null"]},
        "findings": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string", "pattern": r"^SA-\d{3,}$"},
                    "coverage_id": {"type": "string"},
                    "file": {"type": "string"},
                    "line": {"type": "integer", "minimum": 1},
                    "actor": {"type": "string"},
                    "input": {"type": "string"},
                    "boundary": {"type": "string"},
                    "impact": {"type": "string"},
                    "evidence": {"type": "string"},
                    "verdict": {"enum": ["confirmed", "needs_validation", "rejected"]},
                    "severity": {"enum": ["critical", "high", "medium", "low", None]},
                    "refutation": {"type": "string"},
                    "fix": {"type": "string"},
                    "regression_test": {"type": "string"},
                    "fix_status": {"enum": ["fixed", "open", "not_applicable"]},
                },
                "required": [
                    "id",
                    "coverage_id",
                    "file",
                    "line",
                    "actor",
                    "input",
                    "boundary",
                    "impact",
                    "evidence",
                    "verdict",
                    "severity",
                    "refutation",
                    "fix",
                    "regression_test",
                    "fix_status",
                ],
                "additionalProperties": False,
            },
        },
    },
    "required": ["root", "head", "profile", "range", "findings"],
    "additionalProperties": False,
}
SCHEMA_PATH = "/asset/report-schema.json"

BASE = "/repo/.cdk-security-audit"
RUN = f"{BASE}/run-1"


def with_over(base, over):
    merged = {**base, **over}
    return {k: v for k, v in merged.items() if v is not DROP}


def git_stub(
    tracked=(), changed=(), bad=(), revs=None, top="/repo", ignored=True, check_ignore_status=None, calls=None
):
    """Stubbed git: `tracked` is the ls-files list, `changed` the diff list, `bad` the refs that do not resolve."""
    revs = revs or {}
    calls = calls if calls is not None else []

    def run(args, _cwd):
        calls.append(list(args))

        def out(stdout, status=0):
            return mod.GitResult(status, stdout, "")

        if args[0] == "ls-files":
            return out("".join(f"{f}\0" for f in tracked))
        if args[0] == "check-ignore":
            if check_ignore_status is not None:
                return out("", check_ignore_status)
            return out("", 0 if ignored else 1)
        if args[0] == "rev-parse" and len(args) > 1 and args[1] in revs:
            return out(f"{revs[args[1]]}\n")
        if args[0] == "diff":
            return out("".join(f"{f}\0" for f in changed))
        if "--show-toplevel" in args:
            return out(f"{top}\n")
        if "--verify" in args:
            return out("", 1 if any(args[-1].startswith(r) for r in bad) else 0)
        return out("abc\n")

    return run


def stat_of(kind):
    return None if kind == "missing" else mod.Stat(kind == "file", kind == "symlink")


class FsStub:
    """Stubbed fs: `links` maps realpath results, `kinds` maps a path to a kind for lstat."""

    def __init__(self, files=None, existing=(), links=None, kinds=None):
        self.files = files or {}
        self.existing = list(existing)
        self.links = links or {}
        self.kinds = kinds or {}
        self.written = {}
        self.made = []
        self.removed = []

    def rm_file(self, path):
        self.written.pop(path, None)
        self.removed.append(path)

    def rmdir(self, path):
        self.removed.append(path)

    def read_file(self, path):
        if path in self.files:
            return self.files[path]
        if path == SCHEMA_PATH:
            return json.dumps(SCHEMA)
        raise FileNotFoundError(path)

    def write_file(self, path, text):
        self.written[path] = text

    def mkdir(self, path, _parents):
        self.made.append(path)

    def readdir(self, _path):
        return self.existing

    def realpath(self, path):
        value = self.links.get(path)
        if isinstance(value, Exception):
            raise value
        return value or path

    def lstat(self, path):
        if path in self.kinds:
            return stat_of(self.kinds[path])
        return stat_of("file") if path.startswith("/repo/") and not path.startswith(BASE) else None

    def scope(self):
        return json.loads(self.written[f"{RUN}/scope.json"])


def no_git(_args, _cwd):
    raise AssertionError("git must not run")


def make_deps(git, fs, **over):
    deps = mod.Deps(
        run_git=git or no_git,
        lstat=fs.lstat,
        mkdir=fs.mkdir,
        readdir=fs.readdir,
        read_file=fs.read_file,
        realpath=fs.realpath,
        rmdir=fs.rmdir,
        rm_file=fs.rm_file,
        write_file=fs.write_file,
        schema_path=SCHEMA_PATH,
    )
    return dataclasses.replace(deps, **over)


def record(**over):
    return with_over(
        {
            "id": "SA-001",
            "coverage_id": "u1",
            "file": "src/a.js",
            "line": 3,
            "actor": "anonymous user",
            "input": "query string",
            "boundary": "network",
            "impact": "command execution",
            "evidence": "exec(name)",
            "verdict": "confirmed",
            "severity": "high",
            "refutation": "no guard found",
            "fix": "use execFile",
            "regression_test": "request with a;id runs one command",
            "fix_status": "open",
        },
        over,
    )


def doc(records):
    return {"root": "/repo", "head": "abc", "profile": "standard", "range": None, "findings": records}


SCOPE = {
    "root": "/repo",
    "head": "abc",
    "profile": "standard",
    "range": None,
    "files": ["src/a.js", "src/b.js"],
    "out_of_scope": ["docs/x.md"],
}


def unit(**over):
    return with_over(
        {
            "coverage_id": "u1",
            "paths": ["src/a.js", "src/b.js"],
            "entry_points": [],
            "sinks": [],
            "coverage": "covered",
            "wave": 1,
        },
        over,
    )


def run_fs(extra=None):
    return FsStub(
        {
            f"{RUN}/scope.json": json.dumps(SCOPE),
            f"{RUN}/ledger.json": json.dumps({"units": [unit()]}),
            **(extra or {}),
        }
    )


def rules(result):
    return [e["rule"] for e in result["errors"]]


def os_error(code):
    return OSError(code, "x")


TRACKED = ["src/a.js", "src/b.js", "docs/x.md"]


class TestInit:
    def test_writes_scope_json_in_run_1_and_reports_the_counts(self):
        # Arrange
        fs = FsStub()
        # Act
        out = mod.init(["--root", "/repo"], make_deps(git_stub(TRACKED), fs))
        # Assert
        assert out == {
            "ok": True,
            "run": RUN,
            "head": "abc",
            "profile": "standard",
            "range": None,
            "files": 3,
            "out_of_scope": 0,
            "sensitive": 0,
        }
        assert fs.scope()["files"] == ["docs/x.md", "src/a.js", "src/b.js"]

    def test_picks_the_next_run_number(self):
        # Arrange
        fs = FsStub(existing=["run-1", "run-2", "notes"])
        # Act
        out = mod.init(["--root", "/repo"], make_deps(git_stub(TRACKED), fs))
        # Assert
        assert out["run"] == f"{BASE}/run-3"

    def test_filters_files_by_path_prefix(self):
        # Arrange
        fs = FsStub()
        # Act
        out = mod.init(["--root", "/repo", "src"], make_deps(git_stub(TRACKED), fs))
        # Assert
        assert out["files"] == 2

    def test_puts_files_outside_the_range_diff_in_out_of_scope(self):
        # Arrange
        git = git_stub(TRACKED, changed=["src/a.js"])
        # Act
        out = mod.init(["--root", "/repo", "--range", "main..HEAD"], make_deps(git, FsStub()))
        # Assert
        assert [out["files"], out["out_of_scope"], out["range"]] == [1, 2, "main..HEAD"]

    def test_writes_a_self_ignoring_gitignore_in_the_run_base(self):
        # Arrange
        fs = FsStub()
        # Act
        mod.init(["--root", "/repo"], make_deps(git_stub(TRACKED), fs))
        # Assert
        assert fs.written[f"{BASE}/.gitignore"] == "*\n"

    def test_refuses_a_run_base_that_git_does_not_ignore_and_removes_what_it_created(self):
        # Arrange
        fs = FsStub()
        deps = make_deps(git_stub(TRACKED, ignored=False), fs)
        # Act
        with pytest.raises(RuntimeError, match="not ignored by git"):
            mod.init(["--root", "/repo"], deps)
        # Assert
        assert (fs.written, fs.removed) == ({}, [f"{BASE}/.gitignore", BASE])

    def test_keeps_an_existing_run_base_when_it_has_no_gitignore_and_git_does_not_ignore_it(self):
        # Arrange
        fs = FsStub(kinds={BASE: "dir"})
        deps = make_deps(git_stub(TRACKED, ignored=False), fs)
        # Act
        with pytest.raises(RuntimeError, match="not ignored by git"):
            mod.init(["--root", "/repo"], deps)
        # Assert
        assert fs.removed == [f"{BASE}/.gitignore"]

    def test_restores_an_existing_gitignore_when_git_does_not_ignore_the_run_base(self):
        # Arrange
        fs = FsStub({f"{BASE}/.gitignore": "keep\n"}, kinds={f"{BASE}/.gitignore": "file"})
        deps = make_deps(git_stub(TRACKED, ignored=False), fs)
        # Act
        with pytest.raises(RuntimeError, match="not ignored by git"):
            mod.init(["--root", "/repo"], deps)
        # Assert
        assert (fs.written[f"{BASE}/.gitignore"], fs.removed) == ("keep\n", [])

    def test_lists_secret_named_tracked_files_in_sensitive_and_keeps_them_out_of_files(self):
        # Arrange
        fs = FsStub()
        git = git_stub([".env", "src/a.js", "keys/id_rsa"])
        # Act
        out = mod.init(["--root", "/repo"], make_deps(git, fs))
        # Assert
        written = fs.scope()
        assert [written["files"], written["sensitive"], out["sensitive"]] == [["src/a.js"], [".env", "keys/id_rsa"], 2]

    def test_keeps_a_secret_named_file_out_of_files_and_out_of_scope_with_range(self):
        # Arrange
        fs = FsStub()
        git = git_stub([".env", "src/a.js"], changed=[".env"])
        # Act
        mod.init(["--root", "/repo", "--range", "main..HEAD"], make_deps(git, fs))
        # Assert
        written = fs.scope()
        assert [written["files"], written["out_of_scope"], written["sensitive"]] == [[], ["src/a.js"], [".env"]]

    @pytest.mark.parametrize(
        "secrets",
        [
            [".ENV", "server.tfvars", "secrets.yml", ".npmrc", "keys/ID_RSA"],
            ["infra/prod.tfstate", "AuthKey.p8", "web/.htpasswd"],
            [".envrc", ".env-local", ".git-credentials"],
            [
                "a.pem",
                "a.key",
                "a.p12",
                "a.pfx",
                "a.jks",
                "a.keystore",
                "a.kdbx",
                "a.gpg",
                "a.tfvars.json",
                "terraform.tfstate.backup",
                "id_dsa",
                "id_ecdsa",
                "id_ed25519",
                "credentials.json",
                ".netrc",
                ".pgpass",
                ".pypirc",
                ".git-credentials",
                ".dockercfg",
                ".vault_pass",
                "application_default_credentials.json",
                "service-account-prod.json",
            ],
        ],
    )
    def test_hides_secret_shaped_names(self, secrets):
        # Arrange
        fs = FsStub()
        git = git_stub([*secrets, "src/a.js"])
        # Act
        mod.init(["--root", "/repo"], make_deps(git, fs))
        # Assert
        written = fs.scope()
        assert (written["files"], written["sensitive"]) == (["src/a.js"], sorted(secrets))

    def test_hides_secret_shaped_names_by_extension_and_prefix_but_not_look_alikes(self):
        # Arrange
        fs = FsStub()
        secrets = ["Credentials.json", "auth/credentials.service.ts", "certs/server.PEM", "tls/site.key"]
        git = git_stub([*secrets, "src/keyboard.js", "src/mycredentials.js"])
        # Act
        mod.init(["--root", "/repo"], make_deps(git, fs))
        # Assert
        written = fs.scope()
        assert (written["files"], written["sensitive"]) == (["src/keyboard.js", "src/mycredentials.js"], secrets)

    def test_lists_a_path_once_when_ls_files_repeats_it(self):
        # Arrange
        fs = FsStub()
        git = git_stub(["src/a.js", "src/a.js"])
        # Act
        mod.init(["--root", "/repo"], make_deps(git, fs))
        # Assert
        assert fs.scope()["files"] == ["src/a.js"]

    @pytest.mark.parametrize(
        ("target", "kinds"),
        [
            ("/etc/passwd", {}),
            ("/repo/conf/.env", {}),
            ("/repo/.GIT/config", {}),
            ("/repo/.git/config", {}),
            ("/repo/src", {"/repo/src": "dir"}),
            ("/repo-other/x.txt", {}),
        ],
    )
    def test_moves_a_tracked_symlink_to_a_hidden_target_into_sensitive(self, target, kinds):
        # Arrange
        fs = FsStub(links={"/repo/link.txt": target}, kinds={"/repo/link.txt": "symlink", **kinds})
        git = git_stub(["link.txt", "src/a.js"])
        # Act
        mod.init(["--root", "/repo"], make_deps(git, fs))
        # Assert
        written = fs.scope()
        assert [written["files"], written["sensitive"]] == [["src/a.js"], ["link.txt"]]

    @pytest.mark.parametrize("target", ["/repo/src/a.js", "/repo/.github/ci.yml", "/repo/.gitx/d.txt"])
    def test_keeps_a_tracked_symlink_to_a_plain_file_inside_the_repo_in_files(self, target):
        # Arrange
        fs = FsStub(links={"/repo/alias.js": target}, kinds={"/repo/alias.js": "symlink"})
        git = git_stub(["alias.js", "src/a.js"])
        # Act
        mod.init(["--root", "/repo"], make_deps(git, fs))
        # Assert
        written = fs.scope()
        assert [written["files"], written["sensitive"]] == [["alias.js", "src/a.js"], []]

    @pytest.mark.parametrize("code", [errno.ENOENT, errno.ELOOP, errno.ENOTDIR, errno.EACCES])
    def test_hides_a_tracked_symlink_whose_realpath_fails_with_a_hiding_error(self, code):
        # Arrange
        fs = FsStub(links={"/repo/link.txt": os_error(code)}, kinds={"/repo/link.txt": "symlink"})
        git = git_stub(["link.txt", "src/a.js"])
        # Act
        mod.init(["--root", "/repo"], make_deps(git, fs))
        # Assert
        written = fs.scope()
        assert [written["files"], written["sensitive"]] == [["src/a.js"], ["link.txt"]]

    def test_rethrows_an_unexpected_realpath_error_for_a_tracked_symlink(self):
        # Arrange
        fs = FsStub(links={"/repo/link.txt": OSError(errno.EIO, "boom")}, kinds={"/repo/link.txt": "symlink"})
        git = git_stub(["link.txt", "src/a.js"])
        # Act / Assert
        with pytest.raises(OSError, match="boom"):
            mod.init(["--root", "/repo"], make_deps(git, fs))

    def test_drops_a_tracked_file_that_is_deleted_from_the_working_tree(self):
        # Arrange
        fs = FsStub(kinds={"/repo/src/b.js": "missing"})
        git = git_stub(["src/a.js", "src/b.js"])
        # Act
        mod.init(["--root", "/repo"], make_deps(git, fs))
        # Assert
        assert fs.scope()["files"] == ["src/a.js"]

    def test_drops_a_tracked_path_under_the_run_base(self):
        # Arrange
        fs = FsStub(kinds={"/repo/.cdk-security-audit/run-0/scope.json": "file"})
        git = git_stub(["src/a.js", ".cdk-security-audit/run-0/scope.json"])
        # Act
        mod.init(["--root", "/repo"], make_deps(git, fs))
        # Assert
        assert fs.scope()["files"] == ["src/a.js"]

    def test_lists_a_tracked_run_dir_file_in_out_of_scope(self):
        # Arrange
        fs = FsStub()
        git = git_stub(["src/a.js", ".cdk-security-audit/run-0/scope.json"])
        # Act
        out = mod.init(["--root", "/repo"], make_deps(git, fs))
        # Assert
        written = fs.scope()
        assert [written["files"], written["out_of_scope"], out["out_of_scope"]] == [
            ["src/a.js"],
            [".cdk-security-audit/run-0/scope.json"],
            1,
        ]

    def test_lists_a_gitlink_in_out_of_scope(self):
        # Arrange
        fs = FsStub(kinds={"/repo/vendor/lib": "dir"})
        git = git_stub(["src/a.js", "vendor/lib"])
        # Act
        out = mod.init(["--root", "/repo"], make_deps(git, fs))
        # Assert
        written = fs.scope()
        assert [written["files"], written["out_of_scope"], out["out_of_scope"]] == [["src/a.js"], ["vendor/lib"], 1]

    def test_lists_a_tracked_file_missing_from_the_working_tree_in_out_of_scope(self):
        # Arrange
        fs = FsStub(kinds={"/repo/src/b.js": "missing"})
        git = git_stub(["src/a.js", "src/b.js"])
        # Act
        mod.init(["--root", "/repo"], make_deps(git, fs))
        # Assert
        written = fs.scope()
        assert [written["files"], written["out_of_scope"]] == [["src/a.js"], ["src/b.js"]]

    def test_keeps_only_the_skipped_paths_under_the_path_scope_in_out_of_scope(self):
        # Arrange
        kinds = {"/repo/src/gone.js": "missing", "/repo/src/mod": "dir", "/repo/docs/old.md": "missing"}
        fs = FsStub(kinds=kinds)
        git = git_stub(["src/a.js", "src/gone.js", "src/mod", "docs/old.md"])
        # Act
        mod.init(["--root", "/repo", "src"], make_deps(git, fs))
        # Assert
        written = fs.scope()
        assert [written["files"], written["out_of_scope"]] == [["src/a.js"], ["src/gone.js", "src/mod"]]

    def test_refuses_a_tracked_run_base_gitignore_before_writing_anything(self):
        # Arrange
        fs = FsStub()
        git = git_stub(["src/a.js", ".cdk-security-audit/.gitignore"])
        # Act
        with pytest.raises(RuntimeError) as info:
            mod.init(["--root", "/repo"], make_deps(git, fs))
        # Assert
        assert (str(info.value), fs.written, fs.made) == (
            "unsafe run dir: .cdk-security-audit/.gitignore is tracked by git",
            {},
            [],
        )

    def test_does_not_stop_for_a_tracked_file_deeper_in_the_run_base(self):
        # Arrange
        git = git_stub(["src/a.js", ".cdk-security-audit/run-0/x"])
        # Act
        out = mod.init(["--root", "/repo"], make_deps(git, FsStub()))
        # Assert
        assert out["run"] == RUN

    def test_treats_a_path_with_a_trailing_slash_as_a_directory_prefix(self):
        # Arrange
        fs = FsStub()
        # Act
        mod.init(["--root", "/repo", "src/"], make_deps(git_stub(TRACKED), fs))
        # Assert
        written = fs.scope()
        assert [written["files"], written["paths"]] == [["src/a.js", "src/b.js"], ["src"]]

    def test_refuses_a_range_whose_second_side_is_not_head(self):
        # Arrange
        git = git_stub(TRACKED, revs={"other^{commit}": "zzz"})
        # Act / Assert
        with pytest.raises(mod.UsageError, match="--range other must resolve to HEAD"):
            mod.init(["--root", "/repo", "--range", "main..other"], make_deps(git, FsStub()))

    def test_removes_gitignore_and_the_run_base_when_check_ignore_exits_128(self):
        # Arrange
        fs = FsStub()
        deps = make_deps(git_stub(TRACKED, check_ignore_status=128), fs)
        # Act
        with pytest.raises(RuntimeError, match="git check-ignore exited 128"):
            mod.init(["--root", "/repo"], deps)
        # Assert
        assert fs.removed == [f"{BASE}/.gitignore", BASE]

    def test_reports_the_git_error_when_undoing_the_run_base_also_fails(self):
        # Arrange
        def failing_rm(_path):
            raise OSError("rm failed")

        deps = make_deps(git_stub(TRACKED, check_ignore_status=128), FsStub(), rm_file=failing_rm)
        # Act / Assert
        with pytest.raises(RuntimeError, match=r"git check-ignore exited 128.*\(undo also failed: rm failed\)"):
            mod.init(["--root", "/repo"], deps)

    def test_keeps_the_not_ignored_error_first_when_undoing_the_run_base_fails(self):
        # Arrange
        def failing_rm(_path):
            raise OSError("rm failed")

        deps = make_deps(git_stub(TRACKED, ignored=False), FsStub(), rm_file=failing_rm)
        # Act / Assert
        with pytest.raises(RuntimeError, match=r"^run dir is not ignored by git \(undo also failed: rm failed\)"):
            mod.init(["--root", "/repo"], deps)

    def test_refuses_a_run_base_symlinked_outside_the_repo(self):
        # Arrange
        deps = make_deps(git_stub(TRACKED), FsStub(links={BASE: "/elsewhere/audit"}))
        # Act / Assert
        with pytest.raises(RuntimeError, match="unsafe run dir"):
            mod.init(["--root", "/repo"], deps)

    @pytest.mark.parametrize(
        ("argv", "message"),
        [
            (["--root", "/repo", "--range", "--output=x..HEAD"], "needs a value"),
            (["--root", "/repo", "--range", "-x..HEAD"], "must not start with -"),
            (["--root"], "needs a value"),
            (["--root", "/repo", "--range", "--profile"], "needs a value"),
            (["--root", "/repo", "--range", "main"], "--range must be"),
            (["--root", "/repo", "--range", "..HEAD"], "--range must be"),
            (["--root", "/repo", "--range", "a...b"], "--range must be"),
            (["--root", "/repo", "--range", "main..-x"], "must not start with -"),
            (["--root", "/repo", "nope"], "matches no tracked file"),
            (["--root", "/repo", "../etc"], "repo-relative"),
            (["--root", "/repo", "/etc/passwd"], "repo-relative"),
            (["--root", "/repo", "C:x"], "repo-relative"),
        ],
    )
    def test_refuses_bad_arguments_as_a_usage_error(self, argv, message):
        # Arrange
        deps = make_deps(git_stub(TRACKED), FsStub())
        # Act / Assert
        with pytest.raises(mod.UsageError, match=message):
            mod.init(argv, deps)

    def test_refuses_an_unknown_ref(self):
        # Arrange
        deps = make_deps(git_stub(TRACKED, bad=["nope"]), FsStub())
        # Act / Assert
        with pytest.raises(RuntimeError, match="unknown ref"):
            mod.init(["--root", "/repo", "--range", "nope..HEAD"], deps)

    def test_refuses_a_relative_root(self):
        # Arrange
        deps = make_deps(git_stub(TRACKED), FsStub())
        # Act / Assert
        with pytest.raises(mod.UsageError, match=r"^init needs --root <abs>$"):
            mod.init(["--root", "repo"], deps)

    def test_refuses_a_bad_profile(self):
        # Arrange
        deps = make_deps(git_stub(TRACKED), FsStub())
        # Act / Assert
        with pytest.raises(mod.UsageError, match=r"^--profile must be quick\|standard\|deep$"):
            mod.init(["--root", "/repo", "--profile", "fast"], deps)

    def test_takes_the_profile_enum_from_the_schema_read_through_deps(self):
        # Arrange
        stub = json.dumps({"properties": {"profile": {"enum": ["x"]}}})
        deps = make_deps(git_stub(TRACKED), FsStub({SCHEMA_PATH: stub}))
        # Act
        out = mod.init(["--root", "/repo", "--profile", "x"], deps)
        # Assert
        assert out["profile"] == "x"

    def test_refuses_a_symlinked_gitignore_and_writes_nothing(self):
        # Arrange
        fs = FsStub(kinds={f"{BASE}/.gitignore": "symlink"})
        # Act
        with pytest.raises(RuntimeError, match="not a regular file"):
            mod.init(["--root", "/repo"], make_deps(git_stub(TRACKED), fs))
        # Assert
        assert fs.written == {}

    def test_overwrites_an_existing_regular_gitignore(self):
        # Arrange
        fs = FsStub(kinds={f"{BASE}/.gitignore": "file"})
        # Act
        mod.init(["--root", "/repo"], make_deps(git_stub(TRACKED), fs))
        # Assert
        assert fs.written[f"{BASE}/.gitignore"] == "*\n"

    def test_strips_a_leading_dot_slash_from_a_path(self):
        # Arrange
        deps = make_deps(git_stub(TRACKED), FsStub())
        # Act
        out = mod.init(["--root", "/repo", "./src"], deps)
        # Assert
        assert out["files"] == 2

    def test_treats_a_dot_as_the_whole_repo_with_empty_scope_paths(self):
        # Arrange
        fs = FsStub()
        # Act
        out = mod.init(["--root", "/repo", "."], make_deps(git_stub(TRACKED), fs))
        # Assert
        assert [out["files"], fs.scope()["paths"]] == [3, []]

    def test_keeps_a_dot_winning_next_to_a_tracked_path(self):
        # Arrange
        fs = FsStub()
        # Act
        out = mod.init(["--root", "/repo", ".", "src"], make_deps(git_stub(TRACKED), fs))
        # Assert
        assert [out["files"], fs.scope()["paths"]] == [3, []]

    def test_diffs_a_range_from_the_merge_base_with_three_dots(self):
        # Arrange
        calls = []
        deps = make_deps(git_stub(TRACKED, changed=["src/a.js"], calls=calls), FsStub())
        # Act
        mod.init(["--root", "/repo", "--range", "main..HEAD"], deps)
        # Assert
        assert any(args[0] == "diff" and "main...HEAD" in args for args in calls)

    def test_refuses_a_root_that_is_not_the_repository_top_level(self):
        # Arrange
        deps = make_deps(git_stub(TRACKED, top="/other"), FsStub())
        # Act / Assert
        with pytest.raises(RuntimeError, match="top level"):
            mod.init(["--root", "/repo"], deps)

    def test_reports_a_git_that_cannot_run_as_an_error(self):
        # Arrange
        def broken(_args, _cwd):
            raise FileNotFoundError("git")

        deps = make_deps(broken, FsStub())
        # Act / Assert
        with pytest.raises(RuntimeError, match="git rev-parse failed"):
            mod.init(["--root", "/repo"], deps)


BARE = json.dumps({**SCOPE, "out_of_scope": []})
WITH_SCOPE = {f"{RUN}/scope.json": json.dumps(SCOPE)}


class TestLedger:
    def check(self, units, extra=None):
        fs = run_fs({f"{RUN}/scope.json": BARE, f"{RUN}/ledger.json": json.dumps({"units": units}), **(extra or {})})
        return mod.ledger(["--run", RUN], make_deps(None, fs))

    @staticmethod
    def many(n):
        return (
            [f"src/f{i}.js" for i in range(n)],
            [unit(coverage_id=f"u{i}", paths=[f"src/f{i}.js"]) for i in range(n)],
        )

    def test_accepts_a_ledger_that_covers_every_scope_file(self):
        # Arrange / Act
        out = self.check([unit()])
        # Assert
        assert out == {"ok": True, "units": 1}

    def test_accepts_a_deferred_unit(self):
        # Arrange / Act
        out = self.check([unit(coverage="deferred", wave=None)])
        # Assert
        assert out["ok"] is True

    def test_l1_flags_a_duplicate_coverage_id(self):
        # Arrange / Act
        out = self.check([unit(paths=["src/a.js"]), unit(paths=["src/b.js"])])
        # Assert
        assert rules(out) == ["L1"]

    def test_l2_flags_a_coverage_value_outside_the_enum(self):
        # Arrange / Act
        out = self.check([unit(coverage="half")])
        # Assert
        assert rules(out) == ["L2"]

    def test_l3_flags_a_scope_file_in_no_unit(self):
        # Arrange / Act
        out = self.check([unit(paths=["src/a.js"])])
        # Assert
        assert [[e["rule"], e["id"]] for e in out["errors"]] == [["L3", "src/b.js"]]

    def test_l3_flags_a_scope_file_in_more_than_one_unit(self):
        # Arrange
        units = [unit(paths=["src/a.js", "src/b.js"]), unit(coverage_id="u2", paths=["src/a.js"])]
        # Act
        out = self.check(units)
        # Assert
        assert [[e["rule"], e["id"]] for e in out["errors"]] == [["L3", "src/a.js"]]

    def test_l3_passes_when_units_hold_disjoint_paths(self):
        # Arrange
        units = [unit(paths=["src/a.js"]), unit(coverage_id="u2", paths=["src/b.js"])]
        # Act
        out = self.check(units)
        # Assert
        assert out == {"ok": True, "units": 2}

    def test_l3_accepts_a_path_listed_twice_inside_one_unit(self):
        # Arrange / Act
        out = self.check([unit(paths=["src/a.js", "src/a.js", "src/b.js"])])
        # Assert
        assert out == {"ok": True, "units": 1}

    def test_l4_flags_more_than_40_units(self):
        # Arrange
        units = [unit(coverage_id=f"u{i}") for i in range(41)]
        # Act
        out = self.check(units)
        # Assert
        assert "L4" in rules(out)

    def test_l4_ignores_out_of_scope_units_in_the_cap(self):
        # Arrange
        ghosts = [f"docs/g{i}.md" for i in range(45)]
        files, covered = self.many(40)
        oos = unit(coverage_id="U-OOS", paths=ghosts, coverage="out_of_scope", wave=None)
        # Act
        out = self.check(
            [*covered, oos], {f"{RUN}/scope.json": json.dumps({**SCOPE, "files": files, "out_of_scope": ghosts})}
        )
        # Assert
        assert out["ok"] is True

    def test_l4_still_flags_41_covered_units_next_to_a_u_oos_unit(self):
        # Arrange
        files, covered = self.many(41)
        oos = unit(coverage_id="U-OOS", paths=["docs/x.md"], coverage="out_of_scope", wave=None)
        # Act
        out = self.check([*covered, oos], {f"{RUN}/scope.json": json.dumps({**SCOPE, "files": files})})
        # Assert
        assert rules(out) == ["L4"]

    def test_l5_flags_a_covered_unit_holding_an_out_of_scope_path(self):
        # Arrange / Act
        out = self.check([unit(paths=["src/a.js", "src/b.js", "docs/x.md"])], WITH_SCOPE)
        # Assert
        assert rules(out) == ["L5", "L6"]

    def test_l5_flags_an_out_of_scope_unit_holding_a_path_in_neither_list(self):
        # Arrange
        units = [unit(), unit(coverage_id="u2", paths=["ghost.js"], coverage="out_of_scope", wave=None)]
        # Act
        out = self.check(units)
        # Assert
        assert rules(out) == ["L5"]

    def test_accepts_a_u_oos_unit_holding_an_out_of_scope_path(self):
        # Arrange
        units = [unit(), unit(coverage_id="U-OOS", paths=["docs/x.md"], coverage="out_of_scope", wave=None)]
        # Act
        out = self.check(units, WITH_SCOPE)
        # Assert
        assert out == {"ok": True, "units": 2}

    def test_l6_flags_an_out_of_scope_path_held_by_no_unit(self):
        # Arrange / Act
        out = self.check([unit()], WITH_SCOPE)
        # Assert
        assert [[e["rule"], e["id"]] for e in out["errors"]] == [["L6", "docs/x.md"]]

    def test_l6_flags_an_out_of_scope_unit_that_misses_one_of_two_scope_paths(self):
        # Arrange
        two = {f"{RUN}/scope.json": json.dumps({**SCOPE, "out_of_scope": ["docs/x.md", "docs/y.md"]})}
        units = [unit(), unit(coverage_id="U-OOS", paths=["docs/x.md"], coverage="out_of_scope", wave=None)]
        # Act
        out = self.check(units, two)
        # Assert
        assert rules(out) == ["L6"]

    def test_l1_skips_units_whose_coverage_id_is_missing(self):
        # Arrange
        units = [unit(coverage_id=DROP, paths=["src/a.js"]), unit(coverage_id=DROP, paths=["src/b.js"])]
        # Act
        out = self.check(units)
        # Assert
        assert rules(out) == ["L0", "L0"]

    @pytest.mark.parametrize("over", [{"paths": "src/a.js"}, {"wave": "x"}, {"coverage_id": ""}, {"wave": DROP}])
    def test_l0_flags_a_malformed_unit(self, over):
        # Arrange / Act
        out = self.check([unit(**over)])
        # Assert
        assert "L0" in rules(out)

    def test_l0_flags_a_unit_that_is_not_an_object(self):
        # Arrange / Act
        out = self.check([unit(), "text"])
        # Assert
        assert rules(out) == ["L0"]

    def test_raises_when_units_is_not_an_array(self):
        # Arrange / Act / Assert
        with pytest.raises(RuntimeError, match="needs a units array"):
            self.check({})

    def test_raises_when_the_run_dir_is_outside_the_audit_base(self):
        # Arrange
        deps = make_deps(None, run_fs())
        # Act / Assert
        with pytest.raises(RuntimeError, match=r"not a <root>/\.cdk-security-audit/run-<n> dir"):
            mod.ledger(["--run", "/tmp/run-1"], deps)

    def test_raises_when_scope_json_names_another_repo_root(self):
        # Arrange
        deps = make_deps(None, run_fs({f"{RUN}/scope.json": json.dumps({**SCOPE, "root": "/other"})}))
        # Act / Assert
        with pytest.raises(RuntimeError, match="root does not match"):
            mod.ledger(["--run", RUN], deps)

    def test_raises_when_ledger_json_is_missing(self):
        # Arrange
        deps = make_deps(None, FsStub({f"{RUN}/scope.json": json.dumps(SCOPE)}))
        # Act / Assert
        with pytest.raises(RuntimeError, match=r"ledger\.json not found"):
            mod.ledger(["--run", RUN], deps)

    def test_asks_for_a_run_flag(self):
        # Arrange
        deps = make_deps(None, run_fs())
        # Act / Assert
        with pytest.raises(mod.UsageError, match="needs --run <abs>"):
            mod.ledger([], deps)


class TestFindings:
    def check(self, records, top=None):
        fs = run_fs({f"{RUN}/findings.json": json.dumps(top if top is not None else doc(records))})
        return mod.findings(["--run", RUN], make_deps(None, fs))

    def test_raises_when_the_run_dir_is_outside_the_audit_base(self):
        # Arrange
        deps = make_deps(None, run_fs())
        # Act / Assert
        with pytest.raises(RuntimeError, match="not a <root>"):
            mod.findings(["--run", "/repo/run-1"], deps)

    def test_raises_when_scope_json_names_another_repo_root(self):
        # Arrange
        deps = make_deps(None, run_fs({f"{RUN}/scope.json": json.dumps({**SCOPE, "root": "/other"})}))
        # Act / Assert
        with pytest.raises(RuntimeError, match="root does not match"):
            mod.findings(["--run", RUN], deps)

    def test_accepts_a_valid_confirmed_record(self):
        # Arrange / Act
        out = self.check([record()])
        # Assert
        assert out == {"ok": True, "findings": 1}

    def test_accepts_a_rejected_and_a_needs_validation_record(self):
        # Arrange
        base = {"severity": None, "fix_status": "not_applicable", "fix": "", "regression_test": ""}
        records = [
            record(**base, id="SA-001", verdict="rejected"),
            record(**base, id="SA-002", verdict="needs_validation"),
        ]
        # Act
        out = self.check(records)
        # Assert
        assert out["ok"] is True

    def test_f1_flags_a_schema_violation(self):
        # Arrange / Act
        out = self.check([record(line=0)])
        # Assert
        assert rules(out) == ["F1"]

    def test_f1_names_a_missing_required_field(self):
        # Arrange / Act
        out = self.check([record(actor=DROP)])
        # Assert
        assert [[e["rule"], e["message"]] for e in out["errors"]] == [["F1", "$.findings[0]: missing actor"]]

    def test_f1_names_an_id_that_breaks_the_pattern(self):
        # Arrange / Act
        out = self.check([record(id="SA-1")])
        # Assert
        assert [[e["rule"], e["message"]] for e in out["errors"]] == [
            ["F1", r"$.findings[0].id: does not match pattern ^SA-\d{3,}$"]
        ]

    def test_f1_names_a_field_of_the_wrong_type(self):
        # Arrange / Act
        out = self.check([record(actor=7)])
        # Assert
        assert [[e["rule"], e["message"]] for e in out["errors"]] == [["F1", "$.findings[0].actor: expected string"]]

    def test_f1_carries_the_record_id(self):
        # Arrange / Act
        out = self.check([record(line=0)])
        # Assert
        assert out["errors"][0]["id"] == "SA-001"

    def test_f1_flags_a_bad_top_level_field(self):
        # Arrange / Act
        out = self.check(None, {**doc([record()]), "extra": 1})
        # Assert
        assert rules(out) == ["F1"]

    def test_f1_and_f9_flag_a_profile_outside_the_enum(self):
        # Arrange / Act
        out = self.check(None, {**doc([record()]), "profile": "fast"})
        # Assert
        assert rules(out) == ["F1", "F9"]

    @pytest.mark.parametrize("over", [{"root": "/other"}, {"head": "zzz"}, {"range": "a..b"}])
    def test_f9_flags_a_field_that_differs_from_scope_json(self, over):
        # Arrange / Act
        out = self.check(None, {**doc([record()]), **over})
        # Assert
        assert rules(out) == ["F9"]

    def test_accepts_an_id_with_four_digits(self):
        # Arrange / Act
        out = self.check([record(id="SA-1000")])
        # Assert
        assert out["ok"] is True

    def test_rejects_an_id_with_a_trailing_newline(self):
        # Arrange / Act
        out = self.check([record(id="SA-001\n")])
        # Assert
        assert rules(out) == ["F1"]

    def test_raises_when_ledger_json_has_no_units_array(self):
        # Arrange
        deps = make_deps(None, run_fs({f"{RUN}/ledger.json": "{}", f"{RUN}/findings.json": json.dumps(doc([]))}))
        # Act / Assert
        with pytest.raises(RuntimeError, match="needs a units array"):
            mod.findings(["--run", RUN], deps)

    def test_f2_flags_a_duplicate_id(self):
        # Arrange / Act
        out = self.check([record(), record()])
        # Assert
        assert rules(out) == ["F2"]

    def test_f3_flags_severity_on_a_rejected_record(self):
        # Arrange
        records = [record(verdict="rejected", fix_status="not_applicable", fix="", regression_test="")]
        # Act
        out = self.check(records)
        # Assert
        assert rules(out) == ["F3"]

    def test_f3_flags_a_confirmed_record_without_severity(self):
        # Arrange / Act
        out = self.check([record(severity=None)])
        # Assert
        assert rules(out) == ["F3"]

    def test_f4_flags_a_wrong_fix_status(self):
        # Arrange / Act
        out = self.check([record(fix_status="not_applicable")])
        # Assert
        assert rules(out) == ["F4"]

    def test_f5_flags_a_coverage_id_missing_from_the_ledger(self):
        # Arrange / Act
        out = self.check([record(coverage_id="zz")])
        # Assert
        assert rules(out) == ["F5"]

    def test_f6_flags_a_file_outside_the_scope_and_a_dotdot_path(self):
        # Arrange / Act
        out = self.check([record(file="src/c.js"), record(id="SA-002", file="../x.js")])
        # Assert
        assert rules(out) == ["F6", "F6"]

    def test_f6_skips_a_rejected_record_that_names_a_file_outside_the_scope(self):
        # Arrange
        base = {
            "severity": None,
            "fix_status": "not_applicable",
            "fix": "",
            "regression_test": "",
            "verdict": "rejected",
        }
        records = [record(**base, file="src/c.js"), record(**base, id="SA-002", file="../x.js")]
        # Act
        out = self.check(records)
        # Assert
        assert out == {"ok": True, "findings": 2}

    def test_f6_flags_a_needs_validation_record_that_names_a_file_outside_the_scope(self):
        # Arrange
        base = {"severity": None, "fix_status": "not_applicable", "fix": "", "regression_test": ""}
        # Act
        out = self.check([record(**base, verdict="needs_validation", file="src/c.js")])
        # Assert
        assert rules(out) == ["F6"]

    def test_f7_flags_a_confirmed_record_without_a_fix(self):
        # Arrange / Act
        out = self.check([record(fix=" ")])
        # Assert
        assert rules(out) == ["F7"]

    def test_f7_flags_a_rejected_record_that_carries_a_fix(self):
        # Arrange
        base = {"severity": None, "fix_status": "not_applicable", "regression_test": ""}
        # Act
        out = self.check([record(**base, verdict="rejected", fix="use execFile")])
        # Assert
        assert rules(out) == ["F7"]

    def test_f7_flags_a_needs_validation_record_that_carries_a_regression_test(self):
        # Arrange
        base = {"severity": None, "fix_status": "not_applicable", "fix": ""}
        records = [record(**base, verdict="needs_validation", regression_test="request runs one command")]
        # Act
        out = self.check(records)
        # Assert
        assert rules(out) == ["F7"]

    def test_f8_flags_evidence_over_three_lines(self):
        # Arrange / Act
        out = self.check([record(evidence="a\nb\nc\nd")])
        # Assert
        assert rules(out) == ["F8"]

    def test_accepts_evidence_of_exactly_three_lines(self):
        # Arrange / Act
        out = self.check([record(evidence="a\nb\nc\n")])
        # Assert
        assert out["ok"] is True

    def test_raises_when_findings_json_is_not_valid_json(self):
        # Arrange
        deps = make_deps(None, run_fs({f"{RUN}/findings.json": "{"}))
        # Act / Assert
        with pytest.raises(RuntimeError, match="not valid JSON"):
            mod.findings(["--run", RUN], deps)

    def test_raises_when_findings_json_holds_a_non_finite_number(self):
        # Arrange
        deps = make_deps(None, run_fs({f"{RUN}/findings.json": '{"findings": [NaN]}'}))
        # Act / Assert
        with pytest.raises(RuntimeError, match="not valid JSON"):
            mod.findings(["--run", RUN], deps)


class TestIsSensitive:
    @pytest.mark.parametrize("path", [".env", "a/b/.ENV.local", "keys/server.pem", "id_rsa.pub", "Secrets.yml"])
    def test_flags_a_secret_shaped_name(self, path):
        # Arrange / Act
        result = mod.is_sensitive(path)
        # Assert
        assert result is True

    @pytest.mark.parametrize("path", ["src/env.js", "src/keyboard.js", "a.pem.txt", "src/mycredentials.js"])
    def test_passes_a_look_alike(self, path):
        # Arrange / Act
        result = mod.is_sensitive(path)
        # Assert
        assert result is False


class TestSafeRelPath:
    @pytest.mark.parametrize("path", ["src/a.js", "a", "dir/..x/y"])
    def test_accepts_a_repo_relative_path(self, path):
        # Arrange / Act
        result = mod.safe_rel_path(path)
        # Assert
        assert result is True

    @pytest.mark.parametrize("path", ["", "/abs", "C:x", "-x", "a/../b", "../b"])
    def test_rejects_an_unsafe_path(self, path):
        # Arrange / Act
        result = mod.safe_rel_path(path)
        # Assert
        assert result is False


class TestParseFlags:
    def test_collects_flag_values_and_positionals(self):
        # Arrange / Act
        flags, rest = mod.parse_flags(["--root", "/r", "a", "b"], ["--root"], True)
        # Assert
        assert (flags, rest) == ({"--root": "/r"}, ["a", "b"])

    def test_returns_nothing_for_no_arguments(self):
        # Arrange / Act
        result = mod.parse_flags([], ["--run"])
        # Assert
        assert result == ({}, [])

    @pytest.mark.parametrize(
        ("argv", "message"),
        [
            (["--bogus", "x"], "unknown flag --bogus"),
            (["--run"], "--run needs a value"),
            (["--run", "--other"], "--run needs a value"),
            (["extra"], "unexpected argument extra"),
        ],
    )
    def test_rejects_a_bad_flag_list(self, argv, message):
        # Arrange / Act / Assert
        with pytest.raises(mod.UsageError, match=message):
            mod.parse_flags(argv, ["--run"])


class TestValidateSchema:
    def test_accepts_a_matching_value(self):
        # Arrange
        schema = {"type": "object", "required": ["a"], "properties": {"a": {"type": "integer", "minimum": 1}}}
        # Act
        result = mod.validate_schema({"a": 2}, schema, "$", [])
        # Assert
        assert result == []

    def test_accepts_null_for_a_nullable_type_and_an_enum_with_null(self):
        # Arrange
        schema = {"type": "object", "properties": {"a": {"type": ["string", "null"]}, "b": {"enum": ["x", None]}}}
        # Act
        result = mod.validate_schema({"a": None, "b": None}, schema, "$", [])
        # Assert
        assert result == []

    @pytest.mark.parametrize(
        ("value", "schema", "message"),
        [
            (True, {"type": "integer"}, "$: expected integer"),
            ("x", {"enum": ["y"]}, "$: not an allowed value"),
            (0, {"type": "integer", "minimum": 1}, "$: below minimum 1"),
            ({"z": 1}, {"type": "object", "additionalProperties": False}, "$: unexpected property z"),
            ([1, "x"], {"type": "array", "items": {"type": "integer"}}, "$[1]: expected integer"),
        ],
    )
    def test_reports_a_violation_without_echoing_the_value(self, value, schema, message):
        # Arrange / Act
        result = mod.validate_schema(value, schema, "$", [])
        # Assert
        assert [e["message"] for e in result] == [message]

    def test_a_true_value_is_not_an_allowed_value_of_an_enum_holding_one(self):
        # Arrange / Act
        result = mod.validate_schema(True, {"enum": [1]}, "$", [])
        # Assert
        assert len(result) == 1


class TestTypeOf:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            (None, "null"),
            (True, "boolean"),
            ([], "array"),
            ({}, "object"),
            (1, "number"),
            (1.5, "number"),
            ("x", "string"),
        ],
    )
    def test_names_the_json_type(self, value, expected):
        # Arrange / Act
        result = mod.type_of(value)
        # Assert
        assert result == expected


class TestMain:
    @staticmethod
    def capture(deps):
        out = {"logs": [], "errors": []}
        return out, dataclasses.replace(deps, log=out["logs"].append, error=out["errors"].append)

    def test_returns_0_and_prints_the_ok_json(self):
        # Arrange
        out, deps = self.capture(make_deps(None, run_fs({f"{RUN}/findings.json": json.dumps(doc([record()]))})))
        # Act
        code = mod.main(["findings", "--run", RUN], deps)
        # Assert
        assert (code, json.loads(out["logs"][0])) == (0, {"ok": True, "findings": 1})

    def test_prints_compact_json(self):
        # Arrange
        out, deps = self.capture(make_deps(None, run_fs({f"{RUN}/findings.json": json.dumps(doc([record()]))})))
        # Act
        mod.main(["findings", "--run", RUN], deps)
        # Assert
        assert out["logs"][0] == '{"ok":true,"findings":1}'

    def test_returns_1_with_an_errors_json_for_bad_records(self):
        # Arrange
        out, deps = self.capture(make_deps(None, run_fs({f"{RUN}/findings.json": json.dumps(doc([record(fix="")]))})))
        # Act
        code = mod.main(["findings", "--run", RUN], deps)
        # Assert
        assert (code, json.loads(out["logs"][0])["errors"][0]["rule"]) == (1, "F7")

    def test_returns_2_for_a_dot_next_to_a_path_that_matches_no_tracked_file(self):
        # Arrange
        out, deps = self.capture(make_deps(git_stub(["src/a.js"]), FsStub()))
        # Act
        code = mod.main(["init", "--root", "/repo", ".", "nope"], deps)
        # Assert
        assert (code, "matches no tracked file" in out["errors"][0]) == (2, True)

    def test_returns_2_for_an_unknown_flag(self):
        # Arrange
        out, deps = self.capture(make_deps(None, run_fs()))
        # Act
        code = mod.main(["ledger", "--run", RUN, "--bogus", "x"], deps)
        # Assert
        assert (code, "unknown flag" in out["errors"][0]) == (2, True)

    def test_returns_2_for_an_unexpected_positional_argument(self):
        # Arrange
        out, deps = self.capture(make_deps(None, run_fs()))
        # Act
        code = mod.main(["findings", "--run", RUN, "extra"], deps)
        # Assert
        assert (code, "unexpected argument" in out["errors"][0]) == (2, True)

    def test_returns_2_for_a_three_dot_range(self):
        # Arrange
        _out, deps = self.capture(make_deps(git_stub(["src/a.js"]), FsStub()))
        # Act
        code = mod.main(["init", "--root", "/repo", "--range", "a...b"], deps)
        # Assert
        assert code == 2

    @pytest.mark.parametrize("argv", [["nope"], []])
    def test_returns_2_for_an_unknown_or_missing_command(self, argv):
        # Arrange
        out, deps = self.capture(make_deps(None, FsStub()))
        # Act
        code = mod.main(argv, deps)
        # Assert
        assert (code, re.match(r"usage: audit_records\.py init", out["errors"][0]) is not None) == (2, True)

    def test_returns_2_for_a_usage_error_and_prints_nothing_on_stdout(self):
        # Arrange
        out, deps = self.capture(make_deps(None, run_fs()))
        # Act
        code = mod.main(["ledger"], deps)
        # Assert
        assert (code, out["logs"], out["errors"]) == (2, [], ["usage: audit_records.py ledger: needs --run <abs>"])

    def test_rethrows_a_runtime_error(self):
        # Arrange
        _out, deps = self.capture(make_deps(None, FsStub()))
        # Act / Assert
        with pytest.raises(RuntimeError, match=r"scope.json not found"):
            mod.main(["ledger", "--run", RUN], deps)
