import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest
from support import ROOT, load_script

mod = load_script("skills/record-open-items/scripts/open_items.py")
SCRIPT = ROOT / "skills" / "record-open-items" / "scripts" / "open_items.py"


@pytest.fixture(autouse=True)
def config(tmp_path, monkeypatch):
    """The Claude config directory of every run, so no test ever touches the real one."""
    folder = tmp_path / "config"
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(folder))
    monkeypatch.delenv("CLAUDE_CODE_PROJECT_DIR_NAME", raising=False)
    return folder


def run(*args, script=SCRIPT):
    return subprocess.run(
        [sys.executable, str(script), *args], capture_output=True, text=True, encoding="utf-8", timeout=15, check=False
    )


def run_with_full_disk(*args, limit):
    """Run the script with a file size limit in bytes, so a longer write fails part way like on a full disk."""
    resource = pytest.importorskip("resource")
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=15,
        check=False,
        preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_FSIZE, (limit, limit)),
    )


def item(title="Retry has no timeout", where=("src/a.py:3",)):
    return {"title": title, "where": list(where), "impact": "requests hang", "fix": "set a timeout"}


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    return root.resolve()


@pytest.fixture
def items_file(tmp_path):
    def write(*items):
        path = tmp_path / "items.json"
        path.write_text(json.dumps(list(items)), encoding="utf-8")
        return str(path)

    return write


def add(project, items):
    res = run("add", str(project), "--items", items)
    assert res.returncode == 0, res.stdout + res.stderr
    return json.loads(res.stdout)


def folder_of(project):
    name = re.sub(r"[^A-Za-z0-9]", "-", str(project.resolve()))
    return Path(os.environ["CLAUDE_CONFIG_DIR"], "projects", name, "open")


def markdown(project):
    return sorted(folder_of(project).glob("*.md"))


def legacy_folder(project):
    folder = project / ".claude" / "open"
    folder.mkdir(parents=True)
    return folder


def git(*args, cwd):
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
    subprocess.run(["git", *identity, *args], cwd=cwd, env=env, capture_output=True, timeout=30, check=True)


def symlink(link, target):
    try:
        link.symlink_to(target, target_is_directory=target.is_dir())
    except OSError:
        pytest.skip("symlinks are not available")


class TestOpenItemsCli:
    def test_first_add_writes_one_timestamped_file_and_nothing_in_the_project(self, project, items_file):
        # Arrange
        items = items_file(item())
        # Act
        out = add(project, items)
        # Assert
        assert re.fullmatch(r"\d{14}\.md", Path(out["file"]).name)
        assert Path(out["file"]).parent == folder_of(project)
        assert Path(out["file"]).read_bytes() == (
            b"<!-- project: " + os.fsencode(project) + b" -->\n\n# Open items\n\n"
            b"- [ ] **Retry has no timeout.**\n  - Where: `src/a.py:3`\n"
            b"  - Impact: requests hang\n  - Fix: set a timeout\n"
        )
        assert [path.name for path in folder_of(project).iterdir()] == [Path(out["file"]).name]
        assert list(project.iterdir()) == []

    def test_a_repeated_list_writes_no_new_file(self, project, items_file):
        # Arrange
        add(project, items_file(item()))
        # Act
        out = add(project, items_file(item(title="retry has NO timeout", where=["./src/a.py:9"])))
        # Assert
        assert (out["file"], len(out["skipped"]), len(markdown(project))) == (None, 1, 1)

    def test_a_ticked_item_reported_again_is_reopened_in_place(self, project, items_file):
        # Arrange
        first = Path(add(project, items_file(item()))["file"])
        original = first.read_bytes()
        first.write_bytes(original.replace(b"- [ ]", b"- [x]"))
        # Act
        out = add(project, items_file(item()))
        # Assert
        assert (out["file"], len(out["reopened"]), first.read_bytes()) == (None, 1, original)

    def test_a_taken_timestamp_moves_to_the_next_second(self, project, items_file):
        # Arrange
        folder = folder_of(project)
        folder.mkdir(parents=True)
        (folder / "20260102030405.md").write_bytes(b"kept\n")
        deps = mod.Deps(log=lambda line: None, now=lambda: datetime(2026, 1, 2, 3, 4, 5))
        items = items_file(item())
        # Act
        code = mod.main(["add", str(project), "--items", items], deps)
        # Assert
        assert code == 0
        assert [path.name for path in markdown(project)] == ["20260102030405.md", "20260102030406.md"]
        assert (folder / "20260102030405.md").read_bytes() == b"kept\n"

    def test_close_ticks_one_item_and_preserves_every_other_byte(self, project, items_file):
        # Arrange
        path = Path(add(project, items_file(item(title="One"), item(title="Two")))["file"])
        before = path.read_bytes().replace(b"\n", b"\r\n") + b"\xff note"
        path.write_bytes(before)
        key = mod.item_key("Two", ["src/a.py"])
        # Act
        res = run("close", str(project), key)
        # Assert
        assert res.returncode == 0, res.stderr
        assert path.read_bytes() == before.replace(b"- [ ] **Two", b"- [x] **Two")

    def test_close_deletes_a_file_once_every_box_is_ticked(self, project, items_file):
        # Arrange
        out = add(project, items_file(item(title="One")))
        # Act
        res = run("close", str(project), out["added"][0]["key"])
        # Assert
        assert json.loads(res.stdout)["deleted"] == [out["file"]]
        assert markdown(project) == []

    def test_list_reads_back_what_add_wrote(self, project, items_file):
        # Arrange
        out = add(project, items_file(item(title="Ünïcode — `x`", where=[])))
        # Act
        res = run("list", str(project))
        # Assert
        listed = json.loads(res.stdout)["items"]
        assert [(i["key"], i["title"], i["where"]) for i in listed] == [(out["added"][0]["key"], "Ünïcode — `x`", [])]

    def test_parses_a_hand_written_checklist(self, project):
        # Arrange
        folder = folder_of(project)
        folder.mkdir(parents=True)
        (folder / "20260101000000.md").write_text(
            "# Heading\n\nSource: a run.\n\n## Open\n\n- [ ] **One.**\n  - Where: `a.py` (body), `b.py:7`\n"
            "  - Impact: x\n  - Fix: y\n- [ ] **`Two` here.**\n  - Where: unknown; not checked `z`.\n",
            encoding="utf-8",
        )
        # Act
        res = run("list", str(project))
        # Assert
        listed = json.loads(res.stdout)["items"]
        assert [(i["title"], i["where"], i["ticked"]) for i in listed] == [
            ("One", ["a.py", "b.py:7"], False),
            ("`Two` here", [], False),
        ]

    def test_refuses_a_symlinked_folder(self, project, items_file, tmp_path):
        # Arrange
        outside = tmp_path / "outside"
        outside.mkdir()
        folder_of(project).parent.mkdir(parents=True)
        symlink(folder_of(project), outside)
        # Act
        res = run("add", str(project), "--items", items_file(item()))
        # Assert
        assert (res.returncode, json.loads(res.stdout)["code"]) == (1, "unsafe-path")
        assert list(outside.iterdir()) == []

    def test_refuses_a_symlink_loop_as_json(self, project):
        # Arrange
        loop = folder_of(project).parent
        loop.parent.mkdir(parents=True)
        try:
            loop.symlink_to(loop.name)
        except OSError:
            pytest.skip("symlinks are not available")
        # Act
        res = run("list", str(project))
        # Assert
        assert (res.returncode, json.loads(res.stdout or "{}").get("code")) == (1, "unsafe-path"), res.stderr

    def test_never_reads_or_writes_a_symlinked_file(self, project, items_file, tmp_path):
        # Arrange
        outside = tmp_path / "outside.md"
        outside.write_text("- [x] **Retry has no timeout.**\n  - Where: `src/a.py`\n", encoding="utf-8")
        before = outside.read_bytes()
        folder = folder_of(project)
        folder.mkdir(parents=True)
        symlink(folder / "20260101000000.md", outside)
        # Act
        out = add(project, items_file(item()))
        # Assert
        assert (len(out["added"]), out["reopened"], outside.read_bytes()) == (1, [], before)

    def test_refuses_an_items_file_outside_the_temp_dir(self, project):
        # Arrange
        deps = mod.Deps()
        outside = Path(os.path.abspath(SCRIPT))
        temp = [os.path.realpath(directory) for directory in deps.tmpdirs()]
        if any(os.path.commonpath([directory, str(outside.resolve())]) == directory for directory in temp):
            pytest.skip("the repository itself is inside the temp directory")
        # Act
        res = run("add", str(project), "--items", str(outside))
        # Assert
        assert (res.returncode, json.loads(res.stdout)["code"]) == (1, "bad-items")
        assert not folder_of(project).exists()

    def test_bad_arguments_exit_2(self):
        # Arrange
        args = ["close", "."]
        # Act
        res = run(*args)
        # Assert
        assert (res.returncode, res.stdout) == (2, "")

    def test_a_copy_of_the_script_runs_from_another_folder(self, project, tmp_path):
        # Arrange
        copy = shutil.copy(SCRIPT, tmp_path / "open_items.py")
        # Act
        res = run("list", str(project), script=copy)
        # Assert
        assert json.loads(res.stdout) == {"ok": True, "items": []}

    def test_a_relative_config_directory_is_refused(self, project, monkeypatch):
        # Arrange
        monkeypatch.setenv("CLAUDE_CONFIG_DIR", "config")
        # Act
        res = run("list", str(project))
        # Assert
        assert (res.returncode, json.loads(res.stdout)["code"]) == (1, "bad-config")

    def test_without_a_config_variable_the_home_folder_is_used(self, project, items_file, tmp_path, monkeypatch):
        # Arrange
        monkeypatch.delenv("CLAUDE_CONFIG_DIR")
        for name in ("HOME", "USERPROFILE"):
            monkeypatch.setenv(name, str(tmp_path / "home"))
        items = items_file(item())
        # Act
        out = add(project, items)
        # Assert
        assert Path(out["file"]).is_relative_to(tmp_path / "home" / ".claude" / "projects")

    def test_two_projects_with_one_fixed_name_stay_apart(self, project, items_file, tmp_path, monkeypatch):
        # Arrange
        monkeypatch.setenv("CLAUDE_CODE_PROJECT_DIR_NAME", "shared")
        other = tmp_path / "other"
        other.mkdir()
        first = add(project, items_file(item()))
        # Act
        second = add(other, items_file(item()))
        # Assert
        assert Path(first["file"]).parent == Path(second["file"]).parent
        assert (len(second["added"]), second["skipped"]) == (1, [])

    def test_a_worktree_shares_the_folder_of_the_main_checkout(self, project, items_file, tmp_path):
        # Arrange
        git("init", "--quiet", cwd=project)
        git("commit", "--quiet", "--allow-empty", "-m", "chore: seed", cwd=project)
        tree = tmp_path / "tree"
        git("worktree", "add", "--quiet", str(tree), cwd=project)
        saved = add(project, items_file(item()))
        # Act
        out = add(tree, items_file(item()))
        # Assert
        assert [entry["file"] for entry in out["skipped"]] == [saved["file"]]
        assert Path(saved["file"]).parent == folder_of(project)

    @pytest.mark.parametrize("plant", ["link", "too-long"])
    def test_a_planted_git_file_never_opens_another_project(self, project, items_file, tmp_path, plant):
        # Arrange
        git("init", "--quiet", cwd=project)
        git("commit", "--quiet", "--allow-empty", "-m", "chore: seed", cwd=project)
        tree, planted = tmp_path / "tree", tmp_path / "planted"
        git("worktree", "add", "--quiet", str(tree), cwd=project)
        add(tree, items_file(item()))
        planted.mkdir()
        if plant == "link":
            symlink(planted / ".git", tree / ".git")
        else:
            (planted / ".git").write_text(f"gitdir: {'x' * 5000}\n", encoding="utf-8")
        # Act
        res = run("list", str(planted))
        # Assert
        assert json.loads(res.stdout or "{}") == {"ok": True, "items": []}, res.stderr

    def test_a_worktree_of_a_bare_repository_uses_its_folder(self, project, items_file, tmp_path):
        # Arrange
        git("init", "--quiet", cwd=project)
        git("commit", "--quiet", "--allow-empty", "-m", "chore: seed", cwd=project)
        bare, tree = tmp_path / "app.git", tmp_path / "tree"
        git("clone", "--quiet", "--bare", str(project), str(bare), cwd=tmp_path)
        git("worktree", "add", "--quiet", str(tree), cwd=bare)
        # Act
        out = add(tree, items_file(item()))
        # Assert
        assert Path(out["file"]).parent == folder_of(bare)

    @pytest.mark.skipif(not hasattr(os, "geteuid") or os.geteuid() == 0, reason="root ignores file modes")
    def test_a_blocked_config_directory_is_reported_as_json(self, project, items_file, config):
        # Arrange
        config.mkdir(mode=0o500)
        # Act
        res = run("add", str(project), "--items", items_file(item()))
        # Assert
        assert (res.returncode, json.loads(res.stdout)["code"], res.stderr) == (1, "no-access", "")


class TestMigrateCli:
    LEGACY = b"\xef\xbb\xbf# Open items\r\n\r\n- [ ] **One.**\r\n  - Where: `a.py`\r\n\xff note"

    def test_moves_every_byte_and_removes_the_legacy_folder(self, project):
        # Arrange
        folder = legacy_folder(project)
        (folder / "20260101000000.md").write_bytes(self.LEGACY)
        (folder / ".gitignore").write_bytes(b"*\n")
        # Act
        res = run("migrate", str(project))
        # Assert
        moved = folder_of(project) / "20260101000000.md"
        assert json.loads(res.stdout) == {"ok": True, "moved": [str(moved)], "left": []}
        marker = b"<!-- project: " + os.fsencode(project) + b" -->\n\n"
        assert moved.read_bytes() == self.LEGACY[:3] + marker + self.LEGACY[3:]
        assert list((project / ".claude").iterdir()) == []

    def test_a_second_run_moves_nothing(self, project):
        # Arrange
        (legacy_folder(project) / "20260101000000.md").write_bytes(self.LEGACY)
        run("migrate", str(project))
        # Act
        res = run("migrate", str(project))
        # Assert
        assert json.loads(res.stdout) == {"ok": True, "moved": [], "left": []}
        assert len(markdown(project)) == 1

    def test_without_a_legacy_folder_writes_nothing(self, project, config):
        # Arrange
        root = str(project)
        # Act
        res = run("migrate", root)
        # Assert
        assert json.loads(res.stdout) == {"ok": True, "moved": [], "left": []}
        assert not config.exists()

    def test_refuses_a_symlinked_legacy_folder(self, project, tmp_path):
        # Arrange
        outside = tmp_path / "outside"
        outside.mkdir()
        (outside / "1.md").write_bytes(self.LEGACY)
        (project / ".claude").mkdir()
        symlink(project / ".claude" / "open", outside)
        # Act
        res = run("migrate", str(project))
        # Assert
        assert (res.returncode, json.loads(res.stdout)["code"]) == (1, "unsafe-path")
        assert (outside / "1.md").read_bytes() == self.LEGACY


class TestSafeWrite:
    def two_items(self, project, items_file):
        out = add(project, items_file(item(), item(title="Second item")))
        return Path(out["file"]), out["added"][0]["key"]

    def test_a_failed_tick_keeps_the_old_checklist_and_leaves_no_other_file(self, project, items_file):
        # Arrange
        path, key = self.two_items(project, items_file)
        before = path.read_bytes()
        # Act
        res = run_with_full_disk("close", str(project), key, limit=len(before) - 20)
        # Assert
        assert (res.returncode, res.stdout) == (1, "")
        assert res.stderr.startswith("open-items: ")
        assert path.read_bytes() == before
        assert list(path.parent.iterdir()) == [path]

    def test_a_failed_reopen_keeps_the_old_checklist_and_leaves_no_other_file(self, project, items_file):
        # Arrange
        path, key = self.two_items(project, items_file)
        run("close", str(project), key)
        before = path.read_bytes()
        items = items_file(item())
        # Act
        res = run_with_full_disk("add", str(project), "--items", items, limit=len(before) - 20)
        # Assert
        assert (res.returncode, res.stdout) == (1, "")
        assert path.read_bytes() == before
        assert list(path.parent.iterdir()) == [path]

    def test_the_temporary_file_is_complete_beside_the_checklist_and_is_no_checklist(self, tmp_path, monkeypatch):
        # Arrange
        path = tmp_path / "20260101000000.md"
        path.write_text("old", encoding="utf-8")
        seen = []

        def refuse(source, target):
            seen.append((Path(source), Path(source).read_text(encoding="utf-8"), Path(target)))
            raise OSError("no replace")

        monkeypatch.setattr(mod.os, "replace", refuse)
        # Act
        with pytest.raises(OSError, match="no replace"):
            mod._write_file(str(path), "new")
        # Assert
        [(temporary, text, target)] = seen
        assert (temporary.parent, text, target) == (tmp_path, "new", path)
        assert temporary.suffix != ".md"
        assert path.read_text(encoding="utf-8") == "old"
        assert list(tmp_path.iterdir()) == [path]

    @pytest.mark.skipif(os.name == "nt", reason="Windows has no POSIX file modes")
    def test_a_tick_keeps_the_file_mode(self, project, items_file):
        # Arrange
        path, key = self.two_items(project, items_file)
        path.chmod(0o640)
        # Act
        res = run("close", str(project), key)
        # Assert
        assert (res.returncode, path.stat().st_mode & 0o777) == (0, 0o640)
        assert "- [x] **Retry has no timeout.**" in path.read_text(encoding="utf-8")

    def test_a_read_only_checklist_is_still_refused(self, project, items_file):
        # Arrange
        path, key = self.two_items(project, items_file)
        before = path.read_bytes()
        path.chmod(0o444)
        if os.access(path, os.W_OK):
            pytest.skip("this user can write read-only files")
        # Act
        res = run("close", str(project), key)
        # Assert
        assert (res.returncode, json.loads(res.stdout)["code"]) == (1, "no-access")
        assert path.read_bytes() == before
