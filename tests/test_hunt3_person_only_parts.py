"""A part whose excerpts only a person judged names no model: on its result, in the Results list, in the exports and to the
connector. The stored row is left as it was, so older rows read the same and a shared copy sees no difference."""
from __future__ import annotations

import json

import pytest

from enlens_claims import access, claimcheck
from test_app import CLAIM, home  # noqa: F401  (a fixture)
from test_hunt3_stopped_checks import PARTS, _answer_one, _queued, ws  # noqa: F401  (a fixture)


def _to_the_person(ws):  # noqa: F811
    access.set_documents(ws, [d for (d,) in ws.query("SELECT doc_id FROM documents")], "none")


def _judge_all(ws, hid):  # noqa: F811
    for p in claimcheck.hypothesis_result(ws, hid)["parts"]:
        for x in p["passages"]:
            if x["read_by"] == "you":
                claimcheck.set_judgement(ws, p["claim_id"], x["passage_id"], "supports")


@pytest.mark.parametrize("before", [True, False])
def test_a_check_only_a_person_judged_names_no_model(ws, before):  # noqa: F811
    if before:
        _to_the_person(ws)
        hid = _queued(ws, parts=None)
    else:   # set while the check waited: the part goes to the person whole
        hid = _queued(ws, parts=None)
        _to_the_person(ws)
    claimcheck.advance_queued(ws)
    _judge_all(ws, hid)
    r = claimcheck.hypothesis_result(ws, hid)
    assert r["status"] == "supported" and r["parts"][0]["model"] is None and r["model"] is None and r["person_only"]
    assert r["models_used"] == [] and claimcheck.models_text(r) == ""
    assert not claimcheck.history(ws)[0]["model"]
    rows = claimcheck.export_rows(ws)
    assert rows and all(x["model"] == "" and x["user_verdict"] == "supports" for x in rows)
    # the stored rows are as an earlier ENLENS wrote them: a shared copy has nothing to compare differently
    stored = ws.query("SELECT model FROM hypotheses UNION ALL SELECT model FROM user_claims")
    assert all(m for (m,) in stored)


def test_a_check_a_model_read_in_part_names_the_model_there_only(ws):  # noqa: F811
    hid = _queued(ws)
    _answer_one(ws)
    _to_the_person(ws)
    claimcheck.advance_queued(ws)
    _judge_all(ws, hid)
    r = claimcheck.hypothesis_result(ws, hid)
    assert [p["model"] for p in r["parts"]] == ["sonnet", None] and r["model"] and not r["person_only"]
    assert claimcheck.history(ws)[0]["model"]
    assert {(x["part"], bool(x["model"])) for x in claimcheck.export_rows(ws)} == {(1, True), (2, False)}


def test_a_check_that_still_waits_names_the_model_chosen_for_it(ws):  # noqa: F811
    hid = _queued(ws)
    r = claimcheck.hypothesis_result(ws, hid)
    assert r["model"] and not r["person_only"] and claimcheck.history(ws)[0]["model"] == r["model"]
    assert json.loads(ws.scalar("SELECT options_json FROM hypotheses WHERE hyp_id=?", (hid,)))["model"] == r["model"]
