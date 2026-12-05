import json

import pytest
from support import load_script

mod = load_script("skills/build-gitlab-ci/scripts/resolve_image_tag.py")

NOT_INSTALLED = mod.RunResult(error=FileNotFoundError("missing"))
FAIL = mod.RunResult(1, "", "")
CHALLENGED = mod.Response(
    401,
    "",
    {"www-authenticate": 'Bearer realm="https://ghcr.io/token",service="ghcr.io",scope="repository:org/app:pull"'},
)
NEXT_LINK = {"link": '</v2/org/app/tags/list?n=1000&last=1.0.0>; rel="next"'}


def ok(stdout):
    return mod.RunResult(0, stdout, "")


def json_response(body, headers=None):
    return mod.Response(200, json.dumps(body), headers or {})


def text_response(text):
    return mod.Response(200, text)


def no_network(_url, _headers):
    raise ConnectionError("fetch failed")


class Setup:
    """Stub deps; `table` maps a command to its result, an unlisted command is not installed."""

    def __init__(self, table=None, fetch=None):
        self.logs = []
        self.errors = []
        self.urls = []
        table = table or {}

        def recorded_fetch(url, headers):
            self.urls.append(url)
            return fetch(url, headers)

        self.deps = mod.Deps(
            run=lambda cmd, _args: table.get(cmd, NOT_INSTALLED),
            fetch=recorded_fetch if fetch else no_network,
            log=self.logs.append,
            error=self.errors.append,
        )

    def result(self):
        return json.loads(self.logs[0])


class TestPickTag:
    def test_picks_the_highest_by_numeric_order(self):
        # Arrange
        tags = ["1.2.3", "1.10.0", "1.9.9", "latest"]
        # Act
        tag = mod.pick_tag(tags, "")
        # Assert
        assert tag == "1.10.0"

    def test_keeps_only_the_variant_when_one_is_given(self):
        # Arrange
        tags = ["2.0.0", "1.5.0-alpine", "1.4.0-alpine", "1.6.0-slim"]
        # Act
        tag = mod.pick_tag(tags, "alpine")
        # Assert
        assert tag == "1.5.0-alpine"

    def test_skips_pre_releases(self):
        # Arrange
        tags = ["3.0.0-rc1", "3.0.0-beta", "3.0.0-nightly", "2.9.0"]
        # Act
        tag = mod.pick_tag(tags, "")
        # Assert
        assert tag == "2.9.0"

    def test_keeps_a_variant_that_merely_contains_a_pre_release_word(self):
        # Arrange
        tags = ["1.0.0-windowsservercore-ltsc2022", "1.0.0-rc1", "0.9.0-windowsservercore-ltsc2022"]
        # Act
        tag = mod.pick_tag(tags, "windowsservercore-ltsc2022")
        # Assert
        assert tag == "1.0.0-windowsservercore-ltsc2022"

    def test_returns_none_when_nothing_matches(self):
        # Arrange
        tags = ["latest", "1.2", "1.2.3-alpine"]
        # Act
        tag = mod.pick_tag(tags, "")
        # Assert
        assert tag is None

    @pytest.mark.parametrize(("tags", "variant"), [([], ""), (["1.0.0"], "slim"), ([None, 7], "")])
    def test_returns_none_for_an_empty_list_a_variant_with_no_match_or_non_strings(self, tags, variant):
        # Arrange / Act
        tag = mod.pick_tag(tags, variant)
        # Assert
        assert tag is None


class TestParseImage:
    def test_puts_an_official_image_on_docker_hub_under_library(self):
        # Arrange
        image = "nginx"
        # Act
        parsed = mod.parse_image(image)
        # Assert
        assert parsed == {"registry": "docker.io", "repo": "library/nginx"}

    @pytest.mark.parametrize(
        ("image", "expected"),
        [
            ("docker.io/x/y", {"registry": "docker.io", "repo": "x/y"}),
            ("ghcr.io/org/app", {"registry": "ghcr.io", "repo": "org/app"}),
            ("org/app", {"registry": "docker.io", "repo": "org/app"}),
            ("example.com/a/b/c", {"registry": "example.com", "repo": "a/b/c"}),
        ],
    )
    def test_normalizes_hub_aliases_and_splits_other_hosts(self, image, expected):
        # Arrange / Act
        parsed = mod.parse_image(image)
        # Assert
        assert parsed == expected


class TestIsAllowedRegistry:
    @pytest.mark.parametrize(
        "host", ["ghcr.io", "mcr.microsoft.com", "registry.k8s.io", "us-docker.pkg.dev", "eu.gcr.io"]
    )
    def test_accepts_listed_regional_gcr_and_artifact_registry_hosts(self, host):
        # Arrange / Act
        result = mod.is_allowed_registry(host)
        # Assert
        assert result is True

    @pytest.mark.parametrize("host", ["example.com", "evil.gcr.io.example.com", "ghcr.io.evil.com", "x.docker.pkg.dev"])
    def test_rejects_unlisted_and_look_alike_hosts(self, host):
        # Arrange / Act
        result = mod.is_allowed_registry(host)
        # Assert
        assert result is False


class TestParseChallenge:
    def test_parses_a_ghcr_style_header(self):
        # Arrange
        header = 'Bearer realm="https://ghcr.io/token",service="ghcr.io",scope="repository:org/app:pull"'
        # Act
        challenge = mod.parse_challenge(header)
        # Assert
        assert challenge == {"realm": "https://ghcr.io/token", "service": "ghcr.io", "scope": "repository:org/app:pull"}

    def test_parses_a_quay_style_header_without_scope(self):
        # Arrange
        header = 'Bearer realm="https://quay.io/v2/auth",service="quay.io"'
        # Act
        challenge = mod.parse_challenge(header)
        # Assert
        assert challenge == {"realm": "https://quay.io/v2/auth", "service": "quay.io", "scope": None}

    @pytest.mark.parametrize(
        "header",
        [
            'Basic realm="https://ghcr.io/token"',
            None,
            'Bearer realm="http://ghcr.io/token",service="ghcr.io"',
            'Bearer service="ghcr.io"',
        ],
    )
    def test_returns_none_for_a_non_bearer_scheme_a_missing_header_or_a_bad_realm(self, header):
        # Arrange / Act
        challenge = mod.parse_challenge(header)
        # Assert
        assert challenge is None


class TestTagLines:
    @pytest.mark.parametrize(
        ("method", "out"),
        [
            ("registry-api", '{"name":"x","tags":["1.0.0","latest"]}'),
            ("skopeo", '{"Repository":"x","Tags":["1.0.0","latest"]}'),
        ],
    )
    def test_reads_registry_and_skopeo_json(self, method, out):
        # Arrange / Act
        tags = mod.tag_lines(method, out)
        # Assert
        assert tags == ["1.0.0", "latest"]

    def test_splits_line_based_tools(self):
        # Arrange
        out = "1.0.0\n\n 2.0.0 \n"
        # Act
        tags = mod.tag_lines("crane", out)
        # Assert
        assert tags == ["1.0.0", "2.0.0"]

    def test_reads_docker_hub_results(self):
        # Arrange
        out = '{"results":[{"name":"1.0.0"},{"name":"2.0.0"}]}'
        # Act
        tags = mod.tag_lines("docker-hub-api", out)
        # Assert
        assert tags == ["1.0.0", "2.0.0"]

    @pytest.mark.parametrize("method", ["registry-api", "skopeo", "docker-hub-api"])
    @pytest.mark.parametrize("out", ["not json", '{"other":1}', "[]"])
    def test_returns_an_empty_list_for_invalid_json_or_a_missing_key(self, method, out):
        # Arrange / Act
        tags = mod.tag_lines(method, out)
        # Assert
        assert tags == []


class TestMain:
    def test_resolves_with_crane_and_records_the_tools_tried(self):
        # Arrange
        s = Setup({"crane": ok("1.2.3\n1.10.0\nlatest\n")})
        # Act
        code = mod.main(["example/app"], s.deps)
        # Assert
        assert code == 0
        assert s.result() == {"image": "example/app", "tag": "1.10.0", "method": "crane", "tried": ["crane"]}

    def test_falls_through_a_failing_tool_to_the_next(self):
        # Arrange
        s = Setup({"crane": FAIL, "regctl": ok("4.1.0\n4.0.0\n")})
        # Act
        code = mod.main(["example/app"], s.deps)
        # Assert
        assert code == 0
        assert (s.result()["method"], s.result()["tried"]) == ("regctl", ["crane", "regctl"])

    def test_raises_on_a_spawn_error_other_than_not_installed(self):
        # Arrange
        s = Setup({"crane": mod.RunResult(error=PermissionError("denied"))})
        # Act / Assert
        with pytest.raises(PermissionError, match="denied"):
            mod.main(["example/app"], s.deps)

    def test_falls_back_to_docker_hub_with_the_library_path_for_an_official_image(self):
        # Arrange
        s = Setup(fetch=lambda _u, _h: text_response('{"results":[{"name":"1.1.0"},{"name":"1.0.0"}]}'))
        # Act
        code = mod.main(["nginx", "alpine"], s.deps)
        # Assert
        assert code == 2
        assert s.urls[0] == "https://hub.docker.com/v2/repositories/library/nginx/tags?page_size=100&name=alpine"

    def test_resolves_from_docker_hub_when_it_has_a_stable_tag(self):
        # Arrange
        s = Setup(fetch=lambda _u, _h: text_response('{"results":[{"name":"1.1.0"},{"name":"1.0.0"}]}'))
        # Act
        code = mod.main(["nginx"], s.deps)
        # Assert
        assert code == 0
        assert s.result() == {"image": "nginx", "tag": "1.1.0", "method": "docker-hub-api", "tried": ["docker-hub-api"]}

    def test_exits_2_with_a_null_tag_when_every_tool_fails(self):
        # Arrange
        s = Setup({"crane": FAIL})
        # Act
        code = mod.main(["example/app"], s.deps)
        # Assert
        assert code == 2
        assert s.result() == {"image": "example/app", "tag": None, "method": None, "tried": ["crane", "docker-hub-api"]}

    def test_queries_docker_hub_as_library_nginx_for_docker_io_library_nginx(self):
        # Arrange
        s = Setup(fetch=lambda _u, _h: text_response('{"results":[{"name":"1.0.0"}]}'))
        # Act
        code = mod.main(["docker.io/library/nginx"], s.deps)
        # Assert
        assert code == 0
        assert s.urls[0] == "https://hub.docker.com/v2/repositories/library/nginx/tags?page_size=100&name=."

    def test_skips_docker_hub_for_a_deep_docker_hub_path(self):
        # Arrange
        s = Setup()
        # Act
        code = mod.main(["a/b/c"], s.deps)
        # Assert
        assert code == 2
        assert s.result()["tried"] == []

    def test_resolves_from_ghcr_io_through_an_anonymous_bearer_token(self):
        # Arrange
        def fetch(url, headers):
            if url.startswith("https://ghcr.io/token"):
                return json_response({"token": "t0k"})
            if headers.get("Authorization") == "Bearer t0k":
                return json_response({"tags": ["1.0.0", "1.2.0", "latest"]})
            return CHALLENGED

        s = Setup(fetch=fetch)
        # Act
        code = mod.main(["ghcr.io/org/app"], s.deps)
        # Assert
        assert code == 0
        assert s.result() == {
            "image": "ghcr.io/org/app",
            "tag": "1.2.0",
            "method": "registry-api",
            "tried": ["registry-api"],
        }
        assert s.urls[0] == "https://ghcr.io/v2/org/app/tags/list?n=1000"
        assert s.urls[1] == "https://ghcr.io/token?service=ghcr.io&scope=repository%3Aorg%2Fapp%3Apull"

    def test_resolves_from_mcr_microsoft_com_without_a_token(self):
        # Arrange
        s = Setup(fetch=lambda _u, _h: json_response({"tags": ["8.0.100", "9.0.100"]}))
        # Act
        code = mod.main(["mcr.microsoft.com/dotnet/sdk"], s.deps)
        # Assert
        assert code == 0
        assert s.result()["tag"] == "9.0.100"
        assert s.urls == ["https://mcr.microsoft.com/v2/dotnet/sdk/tags/list?n=1000"]

    def test_collects_tags_across_link_pages(self):
        # Arrange
        def fetch(url, _headers):
            if "last=" in url:
                return json_response({"tags": ["3.0.0"]})
            return json_response({"tags": ["1.0.0"]}, NEXT_LINK)

        s = Setup(fetch=fetch)
        # Act
        code = mod.main(["quay.io/org/app"], s.deps)
        # Assert
        assert code == 0
        assert s.result()["tag"] == "3.0.0"
        assert len(s.urls) == 2

    def test_marks_the_pick_partial_when_the_registry_page_cap_stops_with_a_link_left(self):
        # Arrange
        s = Setup(fetch=lambda _u, _h: json_response({"tags": ["1.0.0"]}, NEXT_LINK))
        # Act
        code = mod.main(["quay.io/org/app"], s.deps)
        # Assert
        assert code == 0
        assert len(s.urls) == 10
        assert s.result()["partial"] is True

    def test_does_not_mark_a_registry_pick_partial_when_the_last_page_has_no_link(self):
        # Arrange
        s = Setup(fetch=lambda _u, _h: json_response({"tags": ["1.0.0"]}))
        # Act
        code = mod.main(["quay.io/org/app"], s.deps)
        # Assert
        assert code == 0
        assert "partial" not in s.result()

    def test_does_not_follow_a_link_to_another_host(self):
        # Arrange
        link = {"link": '<https://evil.example/v2/x/tags/list>; rel="next"'}
        s = Setup(fetch=lambda _u, _h: json_response({"tags": ["1.0.0"]}, link))
        # Act
        code = mod.main(["quay.io/org/app"], s.deps)
        # Assert
        assert code == 0
        assert s.urls == ["https://quay.io/v2/org/app/tags/list?n=1000"]

    def test_exits_2_when_the_token_endpoint_fails(self):
        # Arrange
        def fetch(url, _headers):
            return mod.Response(500, "") if url.startswith("https://ghcr.io/token") else CHALLENGED

        s = Setup(fetch=fetch)
        # Act
        code = mod.main(["ghcr.io/org/app"], s.deps)
        # Assert
        assert code == 2
        assert s.result()["tried"] == ["registry-api"]

    def test_makes_no_request_for_an_unknown_host(self):
        # Arrange
        s = Setup()
        # Act
        code = mod.main(["example.com/a/b"], s.deps)
        # Assert
        assert code == 2
        assert s.urls == []
        assert s.result()["tried"] == []

    def test_rejects_a_bad_image_name_with_exit_1_and_no_stdout(self):
        # Arrange
        s = Setup({"crane": ok("1.0.0")})
        # Act
        code = mod.main(["bad name; rm -rf /"], s.deps)
        # Assert
        assert code == 1
        assert s.logs == []

    @pytest.mark.parametrize("image", ["--insecure", "org/../app"])
    def test_rejects_an_image_name_that_starts_with_a_dash_or_has_a_dotdot_segment(self, image):
        # Arrange
        s = Setup({"crane": ok("1.0.0")})
        # Act
        code = mod.main([image], s.deps)
        # Assert
        assert code == 1
        assert s.logs == []

    def test_follows_the_docker_hub_next_page_to_find_the_highest_stable_tag(self):
        # Arrange
        nxt = "https://hub.docker.com/v2/repositories/library/nginx/tags?page=2&page_size=100&name=."

        def fetch(url, _headers):
            if "page=2" in url:
                return text_response('{"results":[{"name":"2.0.0"}],"next":null}')
            return text_response(json.dumps({"results": [{"name": "1.0.0"}], "next": nxt}))

        s = Setup(fetch=fetch)
        # Act
        code = mod.main(["nginx"], s.deps)
        # Assert
        assert code == 0
        assert s.result()["tag"] == "2.0.0"
        assert s.urls[1] == nxt

    def test_does_not_follow_a_docker_hub_next_link_to_another_host(self):
        # Arrange
        body = '{"results":[{"name":"1.0.0"}],"next":"https://evil.example/v2/x"}'
        s = Setup(fetch=lambda _u, _h: text_response(body))
        # Act
        code = mod.main(["nginx"], s.deps)
        # Assert
        assert code == 0
        assert len(s.urls) == 1

    def test_marks_the_pick_partial_when_the_docker_hub_page_cap_stops_with_a_next_url_left(self):
        # Arrange
        nxt = "https://hub.docker.com/v2/repositories/library/nginx/tags?page=2"
        s = Setup(fetch=lambda _u, _h: text_response(json.dumps({"results": [{"name": "1.0.0"}], "next": nxt})))
        # Act
        code = mod.main(["nginx"], s.deps)
        # Assert
        assert code == 0
        assert len(s.urls) == 10
        assert s.result()["partial"] is True

    def test_does_not_mark_the_pick_partial_when_docker_hub_has_no_next_page(self):
        # Arrange
        s = Setup(fetch=lambda _u, _h: text_response('{"results":[{"name":"1.0.0"}],"next":null}'))
        # Act
        code = mod.main(["nginx"], s.deps)
        # Assert
        assert code == 0
        assert "partial" not in s.result()

    def test_exits_2_when_a_later_docker_hub_page_fails_rather_than_answering_from_a_partial_list(self):
        # Arrange
        nxt = "https://hub.docker.com/v2/repositories/library/nginx/tags?page=2"

        def fetch(url, _headers):
            if "page=2" in url:
                return mod.Response(500, "")
            return text_response(json.dumps({"results": [{"name": "1.0.0"}], "next": nxt}))

        s = Setup(fetch=fetch)
        # Act
        code = mod.main(["nginx"], s.deps)
        # Assert
        assert code == 2

    @pytest.mark.parametrize("argv", [["a", "Bad Variant"], [], ["a", "b", "c"]])
    def test_rejects_a_bad_variant_and_a_wrong_argument_count(self, argv):
        # Arrange
        s = Setup()
        # Act
        code = mod.main(argv, s.deps)
        # Assert
        assert code == 1
        assert s.logs == []
