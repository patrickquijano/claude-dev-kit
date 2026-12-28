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


def run(*args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args], capture_output=True, text=True, encoding="utf-8", timeout=15, check=False
    )


def item(title="Retry has no timeout", where=("src/a.py:3",)):
    return {"title": title, "where": list(where), "impact": "requests hang", "fix": "set a timeout"}


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    return root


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


def markdown(project):
    return sorted((project / ".claude" / "open").glob("*.md"))


def symlink(link, target):
    try:
        link.symlink_to(target, target_is_directory=target.is_dir())
    except OSError:
        pytest.skip("symlinks are not available")


class TestOpenItemsCli:
    def test_first_add_writes_one_timestamped_file_and_the_gitignore(self, project, items_file):
        # Arrange
        items = items_file(item())
        # Act
        out = add(project, items)
        # Assert
        assert re.fullmatch(r"\.claude/open/\d{14}\.md", out["file"])
        assert (project / out["file"]).read_bytes() == (
            b"# Open items\n\n<!-- markdownlint-disable-file -->\n<!-- prettier-ignore-start -->\n\n"
            b"- [ ] **Retry has no timeout.**\n  - Where: `src/a.py:3`\n"
            b"  - Impact: requests hang\n  - Fix: set a timeout\n"
            b"\n<!-- prettier-ignore-end -->\n"
        )
        assert (project / ".claude" / "open" / ".gitignore").read_bytes() == b"*\n"

    def test_a_repeated_list_writes_no_new_file(self, project, items_file):
        # Arrange
        add(project, items_file(item()))
        # Act
        out = add(project, items_file(item(title="retry has NO timeout", where=["./src/a.py:9"])))
        # Assert
        assert (out["file"], len(out["skipped"]), len(markdown(project))) == (None, 1, 1)

    def test_a_ticked_item_reported_again_is_reopened_in_place(self, project, items_file):
        # Arrange
        first = project / add(project, items_file(item()))["file"]
        original = first.read_bytes()
        first.write_bytes(original.replace(b"- [ ]", b"- [x]"))
        # Act
        out = add(project, items_file(item()))
        # Assert
        assert (out["file"], len(out["reopened"]), first.read_bytes()) == (None, 1, original)

    def test_a_taken_timestamp_moves_to_the_next_second(self, project, items_file):
        # Arrange
        folder = project / ".claude" / "open"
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
        path = project / add(project, items_file(item(title="One"), item(title="Two")))["file"]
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
        folder = project / ".claude" / "open"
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
        (project / ".claude").mkdir()
        symlink(project / ".claude" / "open", outside)
        # Act
        res = run("add", str(project), "--items", items_file(item()))
        # Assert
        assert (res.returncode, json.loads(res.stdout)["code"]) == (1, "unsafe-path")
        assert list(outside.iterdir()) == []

    def test_refuses_a_symlink_loop_as_json(self, project):
        # Arrange
        try:
            (project / ".claude").symlink_to(".claude")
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
        folder = project / ".claude" / "open"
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
        assert not (project / ".claude").exists()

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
        res = subprocess.run(
            [sys.executable, str(copy), "list", str(project)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=15,
            check=False,
        )
        # Assert
        assert json.loads(res.stdout) == {"ok": True, "items": []}
