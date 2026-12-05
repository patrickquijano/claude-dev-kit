import json

import pytest
from support import load_script

mod = load_script("skills/setup-devcontainer/scripts/pick_tag.py")

TAGS = [
    "1-3.12-bookworm",
    "2-3.12-bullseye",
    "2-3.12-bookworm",
    "2-3.13-bookworm",
    "2-3.12-noble",
    "2.1.0-3.12-bookworm",
    "2.1.5-3.12-bookworm",
    "2.1.10-3.12-trixie",
    "2.1.10-3.12-bookworm",
    "dev-3.12-bookworm",
    "2-3.12-bookworm-rc1",
]
SOURCE = "https://mcr.microsoft.com/v2/devcontainers/python/tags/list"


class TestPickTag:
    def test_image_mode_takes_the_highest_major_and_the_newest_codename(self):
        # Arrange / Act
        result = mod.pick_tag(TAGS, "3.12", "image")
        # Assert
        assert result == {"ok": True, "tag": "2-3.12-bookworm"}

    def test_dockerfile_mode_compares_the_version_numerically_not_as_text(self):
        # Arrange / Act
        result = mod.pick_tag(TAGS, "3.12", "dockerfile")
        # Assert
        assert result == {"ok": True, "tag": "2.1.10-3.12-trixie"}

    def test_no_runtime_matches_the_two_part_form(self):
        # Arrange / Act
        result = mod.pick_tag(["1-bullseye", "1-bookworm", "2-bookworm"], None, "image")
        # Assert
        assert result == {"ok": True, "tag": "2-bookworm"}

    def test_no_tag_for_the_runtime_is_an_error(self):
        # Arrange / Act
        result = mod.pick_tag(TAGS, "9.9", "image")
        # Assert
        assert result["ok"] is False

    def test_a_non_debian_or_pre_release_only_list_is_an_error(self):
        # Arrange
        tags = ["2-3.12-noble", "dev-3.12-bookworm", "2-3.12-bookworm-rc1"]
        # Act
        result = mod.pick_tag(tags, "3.12", "image")
        # Assert
        assert result["ok"] is False

    @pytest.mark.parametrize(("tags", "mode"), [(TAGS, "latest"), ("x", "image"), (None, "image")])
    def test_a_bad_mode_or_non_array_tags_is_an_error(self, tags, mode):
        # Arrange / Act
        result = mod.pick_tag(tags, None, mode)
        # Assert
        assert result["ok"] is False

    def test_ignores_non_string_entries(self):
        # Arrange / Act
        result = mod.pick_tag([None, 3, "1-bookworm"], None, "image")
        # Assert
        assert result == {"ok": True, "tag": "1-bookworm"}


class StubIo:
    def __init__(self, status=200, body=None, text=None, error=None, stdin=""):
        self.logs = []
        self.errors = []
        self.images = []
        self.status = status
        self.text = json.dumps({"tags": body}) if text is None else text
        self.exc = error
        self.stdin = stdin

    def fetch(self, image):
        self.images.append(image)
        if self.exc:
            raise self.exc
        return self.status, self.text

    def deps(self):
        return mod.Deps(fetch=self.fetch, read_stdin=lambda: self.stdin, log=self.logs.append, error=self.errors.append)


MCR_ARGV = ["--image", "python", "--runtime", "3.12", "--mode", "image"]


class TestMain:
    def test_prints_the_picked_tag_and_exits_0(self):
        # Arrange
        io = StubIo(body=TAGS)
        # Act
        code = mod.main(MCR_ARGV, io.deps())
        # Assert
        assert (code, json.loads(io.logs[0])) == (0, {"ok": True, "tag": "2-3.12-bookworm", "source": SOURCE})

    def test_requests_the_list_of_the_named_image_only(self):
        # Arrange
        io = StubIo(body=["1-bookworm"])
        # Act
        code = mod.main(["--image", "base", "--mode", "dockerfile"], io.deps())
        # Assert
        assert (io.images, code) == (["base"], 1)

    @pytest.mark.parametrize(
        "argv",
        [
            ["--image", "../x y", "--mode", "image"],
            ["--image", "python", "--mode", "x"],
            ["--mode", "image"],
            ["--image", "python", "--runtime", "3 12", "--mode", "image"],
            ["--image", "python"],
        ],
    )
    def test_rejects_bad_arguments_and_exits_2_without_a_request(self, argv):
        # Arrange
        io = StubIo(body=TAGS)
        # Act
        code = mod.main(argv, io.deps())
        # Assert
        assert (code, io.images, io.errors) == (2, [], [mod.USAGE])

    def test_a_failed_request_exits_1_with_the_status(self):
        # Arrange
        io = StubIo(status=503, body=[])
        # Act
        code = mod.main(MCR_ARGV, io.deps())
        # Assert
        assert (code, "503" in json.loads(io.logs[0])["error"]) == (1, True)

    @pytest.mark.parametrize(
        ("kwargs", "message"),
        [
            ({"error": OSError("fetch failed")}, "fetch failed"),
            ({"error": TimeoutError("The operation timed out")}, "timed out"),
            ({"text": "<html>"}, "Expecting value"),
        ],
    )
    def test_a_network_or_parse_failure_exits_1_with_ok_false_on_stdout(self, kwargs, message):
        # Arrange
        io = StubIo(**kwargs)
        # Act
        code = mod.main(MCR_ARGV, io.deps())
        # Assert
        result = json.loads(io.logs[0])
        assert (code, result["ok"], message in result["error"]) == (1, False, True)

    def test_rethrows_an_unexpected_fetch_error(self):
        # Arrange
        io = StubIo(error=RuntimeError("boom"))
        # Act / Assert
        with pytest.raises(RuntimeError, match="boom"):
            mod.main(MCR_ARGV, io.deps())

    def test_a_body_without_a_tags_array_exits_1(self):
        # Arrange
        io = StubIo(text="[]")
        # Act
        code = mod.main(MCR_ARGV, io.deps())
        # Assert
        assert (code, json.loads(io.logs[0])["error"]) == (1, "tags must be an array")


class TestPickHubTag:
    def test_picks_the_highest_plain_semver_from_the_api_shape_numerically(self):
        # Arrange
        listing = {"results": [{"name": "1.9.0"}, {"name": "1.10.2"}, {"name": "latest"}, {"name": "1.10.2-rc1"}]}
        # Act
        result = mod.pick_hub_tag(listing)
        # Assert
        assert result == {"ok": True, "tag": "1.10.2"}

    def test_accepts_a_plain_array_and_prefers_a_plain_tag_over_a_higher_variant(self):
        # Arrange / Act
        result = mod.pick_hub_tag(["3.0.0-alpine", "2.5.1", "2.5.0"])
        # Assert
        assert result == {"ok": True, "tag": "2.5.1"}

    def test_falls_back_to_the_highest_non_prerelease_variant_when_no_plain_tag_exists(self):
        # Arrange
        listing = ["1.2.0-alpine", "1.3.0-alpine", "1.4.0-rc1", "1.5.0-beta.1", "latest"]
        # Act
        result = mod.pick_hub_tag(listing)
        # Assert
        assert result == {"ok": True, "tag": "1.3.0-alpine"}

    def test_only_latest_prerelease_or_non_semver_tags_is_an_error(self):
        # Arrange
        listing = ["latest", "1.0.0-rc1", "stable", "1.2", "2.0.0-nightly"]
        # Act
        result = mod.pick_hub_tag(listing)
        # Assert
        assert result["ok"] is False

    @pytest.mark.parametrize("listing", [None, "x", {"results": "x"}, 3])
    def test_a_non_list_input_is_an_error(self, listing):
        # Arrange / Act
        result = mod.pick_hub_tag(listing)
        # Assert
        assert result["ok"] is False


class TestMainHubMode:
    def test_reads_stdin_json_prints_the_tag_and_exits_0(self):
        # Arrange
        io = StubIo(stdin=json.dumps({"results": [{"name": "8.0.1"}, {"name": "8.0.10"}]}))
        # Act
        code = mod.main(["--mode", "hub"], io.deps())
        # Assert
        assert (code, json.loads(io.logs[0])) == (0, {"ok": True, "tag": "8.0.10"})

    def test_a_plain_array_on_stdin_works_and_makes_no_request(self):
        # Arrange
        io = StubIo(stdin='["1.0.0","1.1.0"]')
        # Act
        code = mod.main(["--mode", "hub"], io.deps())
        # Assert
        assert (code, io.images) == (0, [])

    def test_invalid_json_on_stdin_exits_2(self):
        # Arrange
        io = StubIo(stdin="nope")
        # Act
        code = mod.main(["--mode", "hub"], io.deps())
        # Assert
        assert (code, len(io.errors)) == (2, 1)

    def test_no_stable_tag_exits_1(self):
        # Arrange
        io = StubIo(stdin='["latest"]')
        # Act
        code = mod.main(["--mode", "hub"], io.deps())
        # Assert
        assert (code, json.loads(io.logs[0])["ok"]) == (1, False)
