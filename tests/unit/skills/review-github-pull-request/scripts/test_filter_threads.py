import json

import pytest
from support import load_script

mod = load_script("skills/review-github-pull-request/scripts/filter_threads.py")

HEAD = "a" * 40
OLD = "b" * 40
MARKER = "<!-- cdk-review -->"
BODY = f"[major] bug\n\n{MARKER}"


def thread(thread_id="t1", opener="me", last="me", oid=HEAD, body=BODY, middle=None, **rest):
    return {
        "id": thread_id,
        "isResolved": False,
        "isOutdated": False,
        "viewerCanResolve": True,
        "path": "a.js",
        "line": 3,
        "comments": {"nodes": [{"author": {"login": opener}, "body": body}, *(middle or [])]},
        "lastComment": {"nodes": [{"author": {"login": last}, "originalCommit": {"oid": oid}}]},
        **rest,
    }


def classify(nodes, author="dev", self_login="me", head=HEAD, marker=MARKER):
    return mod.classify_threads(nodes, author, self_login, head, marker)


def ids(items):
    return [t["id"] for t in items]


class TestThreadNodes:
    def test_reads_the_graphql_response_shape(self):
        # Arrange
        data = {"data": {"repository": {"pullRequest": {"reviewThreads": {"nodes": [{"id": "x"}]}}}}}
        # Act
        nodes = mod.thread_nodes(data)
        # Assert
        assert nodes == [{"id": "x"}]

    @pytest.mark.parametrize(
        ("data", "expected"), [([{"id": "y"}], [{"id": "y"}]), ({"nodes": [{"id": "z"}]}, [{"id": "z"}])]
    )
    def test_accepts_a_bare_array_and_a_bare_nodes_object(self, data, expected):
        # Arrange / Act
        nodes = mod.thread_nodes(data)
        # Assert
        assert nodes == expected

    @pytest.mark.parametrize("data", [{"data": {}}, None, {"nodes": "x"}])
    def test_raises_when_no_nodes_exist(self, data):
        # Arrange / Act / Assert
        with pytest.raises(ValueError, match="no reviewThreads nodes"):
            mod.thread_nodes(data)


class TestParseSeverity:
    @pytest.mark.parametrize(
        ("body", "expected"),
        [
            ("[critical] x", "critical"),
            (" [question] y", "question"),
            ("[blocker] z", None),
            ("issue (blocking, critical): x", "critical"),
            ("issue (blocking, minor): x", "minor"),
            ("question: x", "question"),
            ("nitpick (non-blocking): x", "nit"),
            ("issue (blocking): x", None),
            ("issue (non-blocking, major): x", None),
            ("questionable: x", None),
            ("plain", None),
            (None, None),
        ],
    )
    def test_reads_the_bracketed_severity_prefix(self, body, expected):
        # Arrange / Act
        found = mod.parse_severity(body)
        # Assert
        assert found == expected


class TestToLogin:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [("app/dependabot", "dependabot[bot]"), ("dev", "dev"), ("dependabot[bot]", "dependabot[bot]")],
    )
    def test_maps_an_app_name_to_the_bot_form(self, value, expected):
        # Arrange / Act
        result = mod.to_login(value)
        # Assert
        assert result == expected


class TestClassifyThreads:
    def test_judges_an_own_gating_thread_whose_last_comment_is_by_the_pr_author(self):
        # Arrange
        nodes = [thread(last="Dev")]
        # Act
        res = classify(nodes)
        # Assert
        assert res["judged"] == [{"id": "t1", "path": "a.js", "line": 3, "severity": "major", "authorLast": True}]

    def test_judges_an_outdated_thread_and_a_thread_from_an_older_commit(self):
        # Arrange
        nodes = [thread(thread_id="o", isOutdated=True), thread(thread_id="c", oid=OLD)]
        # Act
        res = classify(nodes)
        # Assert
        assert ids(res["judged"]) == ["o", "c"]

    def test_ignores_threads_not_opened_by_self_or_without_the_marker(self):
        # Arrange
        nodes = [
            thread(thread_id="other", opener="rev", last="dev"),
            thread(thread_id="nomarker", body="[major] bug", last="dev"),
            thread(thread_id="noprefix", body=f"bug\n{MARKER}", last="dev"),
        ]
        # Act
        res = classify(nodes)
        # Assert
        assert (res["judged"], res["unjudged"], res["ignored"]) == ([], [], 3)

    def test_judges_an_own_minor_thread_as_gating_not_non_gating(self):
        # Arrange
        nodes = [thread(thread_id="m", body=f"[minor] x\n{MARKER}", last="dev")]
        # Act
        res = classify(nodes)
        # Assert
        assert (res["nongating"], [(t["id"], t["severity"]) for t in res["judged"]]) == ([], [("m", "minor")])

    @pytest.mark.parametrize("label", ["[nit]", "nitpick (non-blocking):"])
    def test_lists_an_own_nit_as_non_gating(self, label):
        # Arrange
        nodes = [thread(thread_id="n", body=f"{label} x\n{MARKER}", last="dev")]
        # Act
        res = classify(nodes)
        # Assert
        assert (res["nongating"], res["judged"]) == (["n"], [])

    def test_judges_an_answered_question_and_lists_one_with_no_reply_as_unanswered(self):
        # Arrange
        body = f"question: is it idempotent?\n{MARKER}"
        nodes = [thread(thread_id="a", body=body, last="dev"), thread(thread_id="u", body=body)]
        # Act
        res = classify(nodes)
        # Assert
        assert (ids(res["judged"]), res["unanswered"], res["unjudged"]) == (["a"], ["u"], [])

    def test_judges_a_question_answered_by_self_on_an_own_pr(self):
        # Arrange
        nodes = [thread(body=f"question: why?\n{MARKER}", middle=[{"author": {"login": "me"}, "body": "Answer: yes"}])]
        # Act
        res = classify(nodes, author="me")
        # Assert
        assert ids(res["judged"]) == ["t1"]

    def test_skips_a_question_resolved_by_the_author(self):
        # Arrange
        by = {"isResolved": True, "resolvedBy": {"login": "dev"}}
        nodes = [thread(body=f"question: why?\n{MARKER}", **by)]
        # Act
        res = classify(nodes)
        # Assert
        assert (res["judged"], res["unanswered"], res["nongating"]) == ([], [], [])

    def test_leaves_an_own_gating_thread_with_no_change_since_the_last_comment_unjudged(self):
        # Arrange
        nodes = [thread()]
        # Act
        res = classify(nodes)
        # Assert
        assert res["unjudged"] == ["t1"]

    def test_skips_threads_resolved_by_self_and_lists_own_unresolvable_ones(self):
        # Arrange
        nodes = [
            thread(thread_id="r", isResolved=True, resolvedBy={"login": "Me"}),
            thread(thread_id="u", viewerCanResolve=False),
        ]
        # Act
        res = classify(nodes)
        # Assert
        assert (res["judged"], res["unjudged"], res["unresolvable"]) == ([], [], ["u"])

    def test_skips_a_thread_resolved_by_self_while_judging_an_unresolved_control_thread(self):
        # Arrange
        nodes = [thread(thread_id="r", isResolved=True, resolvedBy={"login": "me"}), thread(thread_id="j", last="dev")]
        # Act
        res = classify(nodes)
        # Assert
        assert ids(res["judged"]) == ["j"]

    def test_judges_an_own_gating_thread_resolved_by_the_pr_author_or_another_user(self):
        # Arrange
        nodes = [
            thread(thread_id="a", isResolved=True, resolvedBy={"login": "dev"}),
            thread(thread_id="x", isResolved=True, resolvedBy={"login": "other"}, viewerCanResolve=False),
        ]
        # Act
        res = classify(nodes)
        # Assert
        assert (ids(res["judged"]), res["unjudged"], res["unresolvable"]) == (["a", "x"], [], [])

    def test_judges_a_resolved_own_gating_thread_with_no_resolved_by(self):
        # Arrange
        nodes = [thread(thread_id="n", isResolved=True)]
        # Act
        res = classify(nodes)
        # Assert
        assert ids(res["judged"]) == ["n"]

    def test_skips_resolved_nit_and_not_own_threads_whoever_resolved_them(self):
        # Arrange
        nodes = [
            thread(thread_id="n", body=f"[nit] x\n{MARKER}", isResolved=True, resolvedBy={"login": "dev"}),
            thread(thread_id="o", opener="rev", isResolved=True, resolvedBy={"login": "dev"}),
        ]
        # Act
        res = classify(nodes)
        # Assert
        assert (res["judged"], res["nongating"], res["ignored"]) == ([], [], 0)

    def test_judges_a_thread_whose_self_opener_answered_an_author_reply(self):
        # Arrange
        middle = [{"author": {"login": "dev"}, "body": "why"}, {"author": {"login": "me"}, "body": "because"}]
        nodes = [thread(middle=middle)]
        # Act
        res = classify(nodes)
        # Assert
        assert [(t["id"], t["authorLast"]) for t in res["judged"]] == [("t1", False)]

    def test_does_not_dispute_an_open_thread_when_self_is_the_pr_author(self):
        # Arrange
        nodes = [thread()]
        # Act
        res = classify(nodes, author="me")
        # Assert
        assert (res["judged"], res["unjudged"]) == ([], ["t1"])

    def test_judges_an_answered_thread_without_author_last_when_self_is_the_pr_author(self):
        # Arrange
        middle = [{"author": {"login": "me"}, "body": "fixed"}, {"author": {"login": "me"}, "body": "done"}]
        nodes = [thread(middle=middle)]
        # Act
        res = classify(nodes, author="me")
        # Assert
        assert [(t["id"], t["authorLast"]) for t in res["judged"]] == [("t1", False)]

    @pytest.mark.parametrize(("count", "expected"), [(100, True), (99, False)])
    def test_flags_a_full_page_as_truncated(self, count, expected):
        # Arrange
        nodes = [thread(thread_id=f"t{i}") for i in range(count)]
        # Act
        res = classify(nodes)
        # Assert
        assert res["truncated"] is expected


def run(argv, data):
    out, err = [], []
    code = mod.main(argv, mod.Deps(lambda _path: json.dumps(data), out.append, err.append))
    return code, out, err


def argv_for(author="dev", self_login="me", marker=MARKER):
    return ["filter", "--file", "f.json", "--author", author, "--self", self_login, "--head", HEAD, "--marker", marker]


class TestMain:
    def test_prints_the_classification_and_exits_0(self):
        # Arrange
        argv = argv_for()
        # Act
        code, out, _err = run(argv, [thread(last="dev")])
        # Assert
        assert (code, len(json.loads(out[0])["judged"]), json.loads(out[0])["ok"]) == (0, 1, True)

    def test_reports_usage_and_exits_2_on_a_missing_flag(self):
        # Arrange
        argv = ["filter", "--file", "f.json"]
        # Act
        code, _out, err = run(argv, [])
        # Assert
        assert (code, len(err)) == (2, 1)

    @pytest.mark.parametrize("login", ["dependabot[bot]", "jane_acme", "a_" + "b" * 37])
    def test_accepts_a_bot_an_emu_and_a_39_character_login(self, login):
        # Arrange
        argv = argv_for(author=login)
        # Act
        code, _out, _err = run(argv, [])
        # Assert
        assert code == 0

    @pytest.mark.parametrize("login", ["dev; rm -rf x", "a" * 40, "de v'", "-me"])
    @pytest.mark.parametrize("flag", ["author", "self_login"])
    def test_rejects_a_login_with_metacharacters_a_leading_hyphen_or_40_characters(self, login, flag):
        # Arrange
        argv = argv_for(**{flag: login})
        # Act
        code, out, err = run(argv, [])
        # Assert
        assert (code, out, len(err)) == (2, [], 1)

    def test_rejects_an_app_value_that_maps_to_an_invalid_login(self):
        # Arrange
        argv = argv_for(self_login="app/-bad")
        # Act
        code, _out, err = run(argv, [])
        # Assert
        assert (code, len(err)) == (2, 1)

    def test_maps_an_app_name_author_to_the_bot_form_for_the_author_comparison(self):
        # Arrange
        argv = argv_for(author="app/dependabot")
        # Act
        code, out, _err = run(argv, [thread(last="dependabot[bot]")])
        # Assert
        assert (code, [t["authorLast"] for t in json.loads(out[0])["judged"]]) == (0, [True])

    @pytest.mark.parametrize("last", ["dependabot", "dependabot[bot]"])
    def test_matches_a_bare_or_bot_last_commenter_against_an_app_name_author(self, last):
        # Arrange
        argv = argv_for(author="app/dependabot")
        # Act
        code, out, _err = run(argv, [thread(last=last)])
        # Assert
        assert (code, [t["authorLast"] for t in json.loads(out[0])["judged"]]) == (0, [True])

    def test_does_not_match_a_different_bot_name_against_an_app_name_author(self):
        # Arrange
        argv = argv_for(author="app/dependabot")
        # Act
        code, out, _err = run(argv, [thread(last="renovate[bot]")])
        # Assert
        assert (code, json.loads(out[0])["judged"]) == (0, [])

    def test_does_not_match_a_plain_self_login_against_a_bot_thread_opener(self):
        # Arrange
        argv = argv_for(self_login="dependabot")
        # Act
        code, out, _err = run(argv, [thread(opener="dependabot[bot]", last="dev")])
        # Assert
        result = json.loads(out[0])
        assert (code, result["judged"], result["ignored"]) == (0, [], 1)

    @pytest.mark.parametrize("argv", [["nope"], []])
    def test_reports_usage_and_exits_2_on_an_unknown_or_missing_command(self, argv):
        # Arrange / Act
        code, _out, err = run(argv, [])
        # Assert
        assert (code, len(err)) == (2, 1)

    @pytest.mark.parametrize(
        "node",
        [
            None,
            "t1",
            {"id": "t1"},
            {"id": "t1", "comments": {"nodes": []}},
            {"id": "t1", "isResolved": False},
            {"id": "t1", "isResolved": False, "comments": {"nodes": None}},
            {"id": "t1", "isResolved": True, "resolvedBy": {"login": "me"}, "comments": {}},
        ],
    )
    def test_raises_on_a_thread_of_an_unknown_shape_and_prints_no_result(self, node):
        # Arrange
        out = []
        deps = mod.Deps(lambda _path: json.dumps([thread(), node]), out.append, out.append)
        # Act / Assert
        with pytest.raises(ValueError, match="unknown review thread shape"):
            mod.main(argv_for(), deps)
        assert out == []

    @pytest.mark.parametrize(
        ("data", "ignored"),
        [([], 0), ([{"isResolved": False, "comments": {"nodes": []}}], 1)],
    )
    def test_accepts_no_threads_and_a_thread_with_no_comments(self, data, ignored):
        # Arrange
        argv = argv_for()
        # Act
        code, out, _err = run(argv, data)
        # Assert
        assert (code, json.loads(out[0])["ignored"]) == (0, ignored)

    def test_raises_on_a_file_that_is_not_a_threads_response(self):
        # Arrange
        argv = argv_for()
        # Act / Assert
        with pytest.raises(ValueError, match="no reviewThreads nodes"):
            run(argv, {"data": {}})
