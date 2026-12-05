import json

import pytest
from support import load_script

mod = load_script("skills/build-dockerfile/scripts/resolve_tag.py")


def page(names, nxt=None):
    return {"results": [{"name": name} for name in names], "next": nxt}


def pager(pages):
    urls = []

    def fetch_json(url):
        urls.append(url)
        return pages[len(urls) - 1]

    return fetch_json, urls


class TestPickTag:
    def test_takes_the_highest_numeric_version_for_the_variant(self):
        # Arrange
        names = ["22.4.0-bookworm-slim", "22.10.1-bookworm-slim", "22.9.9-bookworm-slim"]
        # Act
        result = mod.pick_tag(names, "22", "bookworm-slim")
        # Assert
        assert result == {"ok": True, "tag": "22.10.1-bookworm-slim"}

    def test_ignores_pre_release_floating_and_other_variant_tags(self):
        # Arrange
        names = ["22.5.0-rc1-bookworm-slim", "22-bookworm-slim", "22.4.0-alpine", "latest", "22.3.0-bookworm-slim"]
        # Act
        result = mod.pick_tag(names, "22", "bookworm-slim")
        # Assert
        assert result == {"ok": True, "tag": "22.3.0-bookworm-slim"}

    def test_matches_ubuntu_release_tags_only(self):
        # Arrange
        names = ["24.04", "22.04", "24.10-rc", "noble"]
        # Act
        result = mod.pick_tag(names, None, "ubuntu")
        # Assert
        assert result == {"ok": True, "tag": "24.04"}

    def test_takes_the_highest_lts_ubuntu_release_and_skips_interim_releases(self):
        # Arrange
        names = ["25.10", "25.04", "24.10", "24.04", "22.04"]
        # Act
        result = mod.pick_tag(names, None, "ubuntu")
        # Assert
        assert result == {"ok": True, "tag": "24.04"}

    def test_reports_no_match_when_ubuntu_has_only_interim_and_point_releases(self):
        # Arrange
        names = ["25.04", "25.10", "23.10", "24.04.1"]
        # Act
        result = mod.pick_tag(names, None, "ubuntu")
        # Assert
        assert result["ok"] is False

    def test_requires_the_runtime_major_minor_prefix(self):
        # Arrange
        names = ["3.13.2-slim-bookworm", "3.12.9-slim-bookworm"]
        # Act
        result = mod.pick_tag(names, "3.12", "slim-bookworm")
        # Assert
        assert result == {"ok": True, "tag": "3.12.9-slim-bookworm"}

    def test_reports_no_match(self):
        # Arrange
        names = ["1.0.0-alpine"]
        # Act
        result = mod.pick_tag(names, "2", "alpine")
        # Assert
        assert result["ok"] is False

    @pytest.mark.parametrize(
        ("names", "variant"),
        [("x", "alpine"), ([], "../x"), ([], None)],
    )
    def test_rejects_a_non_array_list_and_an_unsafe_variant(self, names, variant):
        # Arrange / Act
        result = mod.pick_tag(names, None, variant)
        # Assert
        assert result["ok"] is False

    def test_rejects_a_malformed_runtime(self):
        # Arrange / Act
        result = mod.pick_tag(["1.0.0-alpine"], "1.2.3", "alpine")
        # Assert
        assert result == {"ok": False, "error": "invalid runtime"}


class TestResolveTag:
    def test_queries_the_official_namespace_and_returns_the_tag(self):
        # Arrange
        fetch_json, urls = pager([page(["22.4.0-bookworm-slim", "22.5.1-bookworm-slim"])])
        # Act
        result = mod.resolve_tag("node", "22", "bookworm-slim", fetch_json)
        # Assert
        assert result == {"ok": True, "tag": "22.5.1-bookworm-slim"}
        assert urls[0] == "https://hub.docker.com/v2/namespaces/library/repositories/node/tags?page_size=100&name=22"

    def test_follows_next_links_and_keeps_the_highest_across_pages(self):
        # Arrange
        nxt = "https://hub.docker.com/v2/namespaces/library/repositories/node/tags?page=2"
        fetch_json, urls = pager([page(["22.1.0-alpine3.20"], nxt), page(["22.9.0-alpine3.20"])])
        # Act
        result = mod.resolve_tag("node", "22", "alpine3.20", fetch_json)
        # Assert
        assert result["tag"] == "22.9.0-alpine3.20"
        assert urls[1] == nxt

    def test_stops_at_the_page_cap(self):
        # Arrange
        nxt = "https://hub.docker.com/v2/x?page=n"
        # Act
        result = mod.resolve_tag("node", "22", "alpine", lambda _url: page(["1.0.0-other"], nxt))
        # Assert
        assert result["ok"] is False
        assert str(mod.MAX_PAGES) in result["error"]

    def test_returns_the_best_tag_found_when_the_page_cap_is_reached(self):
        # Arrange
        nxt = "https://hub.docker.com/v2/x?page=n"
        # Act
        result = mod.resolve_tag("node", "22", "alpine", lambda _url: page(["22.1.0-alpine"], nxt))
        # Assert
        assert result == {"ok": True, "tag": "22.1.0-alpine", "truncated": True}

    def test_sets_no_truncated_flag_when_the_pages_end_before_the_cap(self):
        # Arrange
        fetch_json, _urls = pager([page(["22.1.0-alpine"])])
        # Act
        result = mod.resolve_tag("node", "22", "alpine", fetch_json)
        # Assert
        assert result["ok"] is True
        assert "truncated" not in result

    def test_fetches_no_more_than_the_page_cap(self):
        # Arrange
        calls = []

        def fetch_json(url):
            calls.append(url)
            return page(["22.1.0-alpine"], "https://hub.docker.com/v2/x?page=n")

        # Act
        mod.resolve_tag("node", "22", "alpine", fetch_json)
        # Assert
        assert len(calls) == mod.MAX_PAGES

    def test_refuses_a_next_link_off_docker_hub(self):
        # Arrange
        fetch_json, urls = pager([page(["22.1.0-alpine"], "https://evil.example/tags")])
        # Act
        result = mod.resolve_tag("node", "22", "alpine", fetch_json)
        # Assert
        assert len(urls) == 1
        assert result["tag"] == "22.1.0-alpine"

    def test_rejects_an_invalid_image(self):
        # Arrange
        fetch_json, _urls = pager([])
        # Act
        result = mod.resolve_tag("a b", None, "alpine", fetch_json)
        # Assert
        assert result == {"ok": False, "error": "invalid image"}

    def test_rejects_a_malformed_response(self):
        # Arrange
        fetch_json, _urls = pager([{"nope": True}])
        # Act
        result = mod.resolve_tag("node", None, "alpine", fetch_json)
        # Assert
        assert result["error"] == "unexpected tags response"

    def test_rejects_an_invalid_variant_and_runtime(self):
        # Arrange
        fetch_json, urls = pager([])
        # Act
        results = [
            mod.resolve_tag("node", None, "../x", fetch_json),
            mod.resolve_tag("node", "1.2.3", "alpine", fetch_json),
        ]
        # Assert
        assert ([r["error"] for r in results], urls) == (["invalid variant", "invalid runtime"], [])


class TestMain:
    @staticmethod
    def stubs(pages=()):
        out = {"logs": [], "errors": []}
        fetch_json, _urls = pager(list(pages))
        return out, mod.Deps(fetch_json, out["logs"].append, out["errors"].append)

    def test_prints_the_resolved_tag_exit_0(self):
        # Arrange
        out, deps = self.stubs([page(["1.2.3-slim"])])
        # Act
        code = mod.main(["--image", "tool", "--variant", "slim"], deps)
        # Assert
        assert code == 0
        assert json.loads(out["logs"][0]) == {"ok": True, "tag": "1.2.3-slim"}

    def test_exits_1_when_nothing_matches(self):
        # Arrange
        out, deps = self.stubs([page(["latest"])])
        # Act
        code = mod.main(["--image", "tool", "--variant", "slim"], deps)
        # Assert
        assert code == 1
        assert json.loads(out["logs"][0])["ok"] is False

    def test_exits_2_with_usage_when_variant_is_missing(self):
        # Arrange
        out, deps = self.stubs()
        # Act
        code = mod.main(["--image", "tool"], deps)
        # Assert
        assert code == 2
        assert out["errors"][0].startswith("usage:")

    def test_exits_2_on_an_unknown_flag(self):
        # Arrange
        out, deps = self.stubs()
        # Act
        code = mod.main(["--image", "tool", "--variant", "slim", "--bogus", "1"], deps)
        # Assert
        assert code == 2
        assert out["logs"] == []

    def test_passes_the_runtime_to_the_filter(self):
        # Arrange
        urls = []

        def fetch_json(url):
            urls.append(url)
            return page(["22.1.0-slim"])

        deps = mod.Deps(fetch_json, lambda _t: None, lambda _t: None)
        # Act
        code = mod.main(["--image", "node", "--runtime", "22", "--variant", "slim"], deps)
        # Assert
        assert (code, urls[0].endswith("&name=22")) == (0, True)
