import json

import pytest
from support import load_script

mod = load_script("skills/review-gitlab-merge-request/scripts/filter_threads.py")

HEAD = "a" * 40
OLD = "b" * 40
MARKER = "<!-- cdk-review -->"
BODY = f"[major] bug\n\n{MARKER}"


def note(login, sha=HEAD, **extra):
    return {
        "author": {"username": login},
        "body": "ok",
        "position": {"head_sha": sha, "new_path": "a.js", "new_line": 3},
        **extra,
    }


def thread(thread_id="t1", opener="me", last="me", sha=HEAD, middle=None, body=BODY, **rest):
    middle = middle or []
    tail = [] if last == opener and not middle else [note(last, sha)]
    return {
        "id": thread_id,
        "resolvable": True,
        "resolved": False,
        "notes": [note(opener, sha, body=body), *middle, *tail],
        **rest,
    }


def classify(nodes, author="dev", self_login="me", head=HEAD, marker=MARKER):
    return mod.classify_threads(nodes, author, self_login, head, marker)


def ids(items):
    return [t["id"] for t in items]


class TestDiscussionNodes:
    @pytest.mark.parametrize(
        ("data", "expected"),
        [
            ([{"id": "x"}], [{"id": "x"}]),
            ({"discussions": {"nodes": [{"id": "y"}]}}, [{"id": "y"}]),
            ({"discussions": [{"id": "z"}]}, [{"id": "z"}]),
            ({"nodes": [{"id": "w"}]}, [{"id": "w"}]),
        ],
    )
    def test_reads_a_rest_array_the_mcp_response_and_a_bare_nodes_object(self, data, expected):
        # Arrange / Act
        nodes = mod.discussion_nodes(data)
        # Assert
        assert nodes == expected

    @pytest.mark.parametrize("data", [{"data": {}}, None, {"discussions": "x"}])
    def test_raises_when_no_discussions_exist(self, data):
        # Arrange / Act / Assert
        with pytest.raises(ValueError, match="no discussions"):
            mod.discussion_nodes(data)


class TestParseSeverity:
    @pytest.mark.parametrize(
        ("body", "expected"),
        [
            ("[critical] x", "critical"),
            ("  [Nit] x", None),
            ("[blocker] x", None),
            ("x [major]", None),
            (None, None),
            ("[major] x", "major"),
            ("[minor] x", "minor"),
            ("[nit] x", "nit"),
            ("issue (blocking, critical): x", "critical"),
            ("issue (blocking, minor): x", "minor"),
            ("question: x", "question"),
            ("nitpick (non-blocking): x", "nit"),
            ("issue (blocking): x", None),
            ("issue (non-blocking, major): x", None),
            ("questionable: x", None),
            ("[question] x", "question"),
        ],
    )
    def test_reads_a_leading_severity_label_and_rejects_anything_else(self, body, expected):
        # Arrange / Act
        result = mod.parse_severity(body)
        # Assert
        assert result == expected


class TestNoteHead:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            ({"position": {"head_sha": HEAD}}, HEAD),
            ({"position": {"headSha": HEAD}}, HEAD),
            ({"position": {"diffRefs": {"headSha": OLD}}}, OLD),
            ({"position": {"diff_refs": {"head_sha": OLD}}}, OLD),
        ],
    )
    def test_reads_the_rest_and_the_camel_case_head_sha(self, value, expected):
        # Arrange / Act
        result = mod.note_head(value)
        # Assert
        assert result == expected

    @pytest.mark.parametrize("value", [{}, None])
    def test_returns_none_without_a_position(self, value):
        # Arrange / Act
        result = mod.note_head(value)
        # Assert
        assert result is None


class TestClassifyThreads:
    def test_judges_a_thread_whose_last_note_is_by_the_mr_author(self):
        # Arrange
        nodes = [thread(last="Dev")]
        # Act
        res = classify(nodes)
        # Assert
        assert [(t["id"], t["path"], t["line"]) for t in res["judged"]] == [("t1", "a.js", 3)]

    def test_does_not_dispute_an_open_thread_when_self_is_the_mr_author(self):
        # Arrange
        nodes = [thread()]
        # Act
        res = classify(nodes, author="me")
        # Assert
        assert (res["judged"], res["unjudged"]) == ([], ["t1"])

    def test_judges_an_answered_thread_without_author_last_when_self_is_the_mr_author(self):
        # Arrange
        nodes = [thread(middle=[note("me"), note("me")])]
        # Act
        res = classify(nodes, author="me")
        # Assert
        assert [(t["id"], t["authorLast"]) for t in res["judged"]] == [("t1", False)]

    def test_judges_a_thread_written_against_an_older_head(self):
        # Arrange
        nodes = [thread(thread_id="c", sha=OLD)]
        # Act
        res = classify(nodes)
        # Assert
        assert ids(res["judged"]) == ["c"]

    def test_judges_a_thread_whose_opener_answered_an_author_reply(self):
        # Arrange
        nodes = [thread(middle=[note("dev"), note("me")])]
        # Act
        res = classify(nodes)
        # Assert
        assert len(res["judged"]) == 1

    def test_carries_the_severity_and_whether_the_author_spoke_last(self):
        # Arrange
        nodes = [thread(last="dev", body=f"[major] x\n\n{MARKER}")]
        # Act
        res = classify(nodes)
        # Assert
        assert [(t["severity"], t["authorLast"]) for t in res["judged"]] == [("major", True)]

    def test_judges_an_own_minor_discussion_as_gating_not_non_gating(self):
        # Arrange
        nodes = [thread(thread_id="m", last="dev", body=f"[minor] x\n\n{MARKER}")]
        # Act
        res = classify(nodes)
        # Assert
        assert (res["nongating"], [(t["id"], t["severity"]) for t in res["judged"]]) == ([], [("m", "minor")])

    def test_ignores_threads_that_are_not_own_or_lack_a_valid_severity_prefix(self):
        # Arrange
        nodes = [
            thread(thread_id="foreign", opener="rev", last="dev"),
            thread(thread_id="nomarker", last="dev", body="[major] bug"),
            thread(thread_id="noprefix", last="dev", body=f"bug\n\n{MARKER}"),
        ]
        # Act
        res = classify(nodes)
        # Assert
        assert (res["judged"], res["unjudged"], res["ignored"]) == ([], [], 3)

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

    def test_judges_a_question_answered_by_self_on_an_own_mr(self):
        # Arrange
        nodes = [thread(body=f"question: why?\n{MARKER}", middle=[note("me")])]
        # Act
        res = classify(nodes, author="me")
        # Assert
        assert ids(res["judged"]) == ["t1"]

    def test_skips_a_question_resolved_by_the_author(self):
        # Arrange
        by = {"resolved": True, "resolved_by": {"username": "dev"}}
        nodes = [thread(body=f"question: why?\n{MARKER}", **by)]
        # Act
        res = classify(nodes)
        # Assert
        assert (res["judged"], res["unanswered"], res["nongating"]) == ([], [], [])

    def test_leaves_a_thread_with_no_change_since_the_last_note_unjudged(self):
        # Arrange
        nodes = [thread()]
        # Act
        res = classify(nodes)
        # Assert
        assert res["unjudged"] == ["t1"]

    def test_skips_resolved_non_resolvable_and_system_only_discussions(self):
        # Arrange
        nodes = [
            thread(thread_id="r", resolved=True, resolved_by={"username": "me"}),
            thread(thread_id="g", resolvable=False),
            {"id": "s", "resolvable": True, "resolved": False, "notes": [note("me", HEAD, system=True)]},
        ]
        # Act
        res = classify(nodes)
        # Assert
        assert (res["judged"], res["unjudged"]) == ([], [])

    def test_reads_the_flags_from_the_notes_of_a_rest_discussion(self):
        # Arrange
        def rest(thread_id, **flags):
            return {"id": thread_id, "notes": [note("me", HEAD, **flags, body=BODY), note("dev", HEAD, **flags)]}

        nodes = [
            rest("open", resolvable=True, resolved=False),
            rest("done", resolvable=True, resolved=True, resolved_by={"username": "me"}),
            rest("plain", resolvable=False),
        ]
        # Act
        res = classify(nodes)
        # Assert
        assert (ids(res["judged"]), res["unjudged"]) == (["open"], [])

    def test_judges_an_own_gating_thread_resolved_by_someone_but_self(self):
        # Arrange
        nodes = [
            thread(thread_id="dev", resolved=True, resolved_by={"username": "dev"}),
            thread(thread_id="mcp", resolved=True, resolvedBy={"username": "Dev"}),
        ]
        # Act
        res = classify(nodes)
        # Assert
        assert ids(res["judged"]) == ["dev", "mcp"]

    def test_judges_a_rest_discussion_resolved_by_the_author_or_by_an_unknown_user(self):
        # Arrange
        flags = {"resolvable": True, "resolved": True}
        nodes = [
            {
                "id": "rest",
                "notes": [
                    note("me", HEAD, **flags, body=BODY),
                    note("dev", HEAD, **flags, resolved_by={"username": "dev"}),
                ],
            },
            {"id": "anon", "notes": [note("me", HEAD, **flags, body=BODY), note("me", HEAD, **flags)]},
        ]
        # Act
        res = classify(nodes)
        # Assert
        assert ids(res["judged"]) == ["rest", "anon"]

    def test_skips_an_own_gating_thread_resolved_by_self(self):
        # Arrange
        nodes = [
            thread(thread_id="a", resolved=True, resolved_by={"username": "Me"}),
            thread(thread_id="b", resolved=True, resolvedBy={"username": "me"}),
            thread(thread_id="control", last="dev"),
        ]
        # Act
        res = classify(nodes)
        # Assert
        assert (ids(res["judged"]), res["unjudged"], res["nongating"], res["ignored"]) == (["control"], [], [], 0)

    def test_skips_a_resolved_thread_that_is_not_own_gating_even_when_someone_else_resolved_it(self):
        # Arrange
        by = {"resolved": True, "resolved_by": {"username": "dev"}}
        nodes = [
            thread(thread_id="foreign", opener="rev", last="dev", **by),
            thread(thread_id="nit", last="dev", body=f"[nit] x\n\n{MARKER}", **by),
            thread(thread_id="nomarker", last="dev", body="[major] bug", **by),
            thread(thread_id="control", last="dev"),
        ]
        # Act
        res = classify(nodes)
        # Assert
        assert (ids(res["judged"]), res["unjudged"], res["nongating"], res["ignored"]) == (["control"], [], [], 0)

    @pytest.mark.parametrize(
        "node",
        ["x", None, [], {"id": "t"}, {"id": "t", "notes": "x"}, {"id": "t", "notes": {"nodes": None}}],
    )
    def test_raises_on_a_discussion_of_an_unknown_shape(self, node):
        # Arrange / Act / Assert
        with pytest.raises(ValueError, match="unknown discussion shape"):
            classify([thread(last="dev"), node])

    @pytest.mark.parametrize("wrap", [list, lambda notes: {"nodes": notes}], ids=["list", "nodes"])
    def test_accepts_notes_as_a_list_or_a_nodes_object(self, wrap):
        # Arrange
        node = thread(last="dev")
        node["notes"] = wrap(node["notes"])
        # Act
        res = classify([node])
        # Assert
        assert ids(res["judged"]) == ["t1"]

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


def argv_for(author="dev", self_login="me", marker=MARKER, with_marker=True):
    argv = ["filter", "--file", "f.json", "--author", author, "--self", self_login, "--head", HEAD]
    return [*argv, "--marker", marker] if with_marker else argv


class TestMain:
    def test_prints_the_classification_and_exits_0(self):
        # Arrange
        argv = argv_for()
        # Act
        code, out, _err = run(argv, [thread(last="dev")])
        # Assert
        assert (code, len(json.loads(out[0])["judged"]), json.loads(out[0])["ok"]) == (0, 1, True)

    @pytest.mark.parametrize("argv", [["filter", "--file", "f.json"], argv_for(with_marker=False), ["nope"], []])
    def test_reports_usage_and_exits_2_on_a_missing_flag_the_marker_or_an_unknown_command(self, argv):
        # Arrange / Act
        code, _out, err = run(argv, [])
        # Assert
        assert (code, len(err)) == (2, 1)

    @pytest.mark.parametrize("username", ["_bot", "a.b-c_d", "x" * 255])
    @pytest.mark.parametrize("flag", ["author", "self_login"])
    def test_accepts_a_username_with_dots_dashes_and_a_leading_underscore(self, username, flag):
        # Arrange
        argv = argv_for(**{flag: username})
        # Act
        code, _out, _err = run(argv, [])
        # Assert
        assert code == 0

    @pytest.mark.parametrize("username", ["-x", ".x", "a b", "a;b", "a/b", "$(id)", "x" * 256])
    @pytest.mark.parametrize("flag", ["author", "self_login"])
    def test_exits_2_with_one_stderr_line_and_no_output_for_a_value_that_is_not_a_username(self, username, flag):
        # Arrange
        argv = argv_for(**{flag: username})
        # Act
        code, out, err = run(argv, [])
        # Assert
        assert (code, out, len(err)) == (2, [], 1)

    def test_raises_on_a_file_that_is_not_a_discussions_response(self):
        # Arrange
        argv = argv_for()
        # Act / Assert
        with pytest.raises(ValueError, match="no discussions"):
            run(argv, {"data": {}})
