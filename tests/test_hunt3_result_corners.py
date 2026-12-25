"""What a check's result says in its corners, each written into the project as it is kept there: who marked which sentence, an earlier
reading, an excerpt with no paragraphs, and documents that count by exception."""
from __future__ import annotations

import json

import pytest
from test_hunt15_checks import _checked

from enlens_claims import docrole, nonscientific, people
from enlens_claims.check_results import hypothesis_result, locate


@pytest.fixture
def one(loaded):
    """A checked hypothesis, and a way to write one excerpt's row and to read it back: `see(**what)`."""
    hid, cid, pid = _checked(loaded)
    text = loaded.scalar("SELECT text FROM passages WHERE passage_id=?", (pid,))

    def see(**what):
        with loaded.connect() as cx:
            if what:
                cx.execute(f"UPDATE verifications SET {', '.join(f'{k}=?' for k in what)} WHERE subject_id=? AND passage_id=?", (*what.values(), cid, pid))
        return next(x for p in hypothesis_result(loaded, hid)["parts"] for x in p["passages"] if x["passage_id"] == pid)
    see.hid, see.cid, see.pid, see.text, see.ws = hid, cid, pid, text, loaded
    see.some, see.other = text[4:24], text[30:50]
    return see


def test_the_sentence_a_local_model_marked_is_shown_where_it_stands(one):
    x = one(suggestion_json=json.dumps({"form": "point"}), quote=one.some, start=None, end=None)
    assert (x["quote"], x["quote_by"]) == (one.some, "the local model")
    assert one.text[x["quote_start"]:x["quote_end"]] == one.some


def test_your_own_sentence_stands_before_the_one_a_local_model_marked(one):
    x = one(suggestion_json=json.dumps({"form": "point"}), quote=one.some, start=None, end=None, user_verdict="supports", user_quote=one.other,
            user_by=people.me(), user_start=None, user_end=None)
    assert (x["quote"], x["quote_by"], x["quote_by_name"]) == (one.other, "you", None)
    assert one.text[x["quote_start"]:x["quote_end"]] == one.other


def test_a_sentence_of_somebody_whose_name_is_not_known_is_a_colleagues(one):
    x = one(user_verdict="supports", user_quote=one.other, user_by="p0000000000zz", user_start=None, user_end=None)
    assert (x["quote_by"], x["quote_by_name"]) == ("colleague", "a colleague")
    assert one.text[x["quote_start"]:x["quote_end"]] == one.other


def test_an_earlier_reading_keeps_its_quote_and_its_reservation(one):
    x = one(ai_history_json=json.dumps([{"verdict": "refutes", "confidence": 0.9, "quote": one.some, "scope_note": "only here", "model": "first"}]))
    assert x["reread"] and [(h["verdict"], h["quote"], h["scope_note"], h["model"]) for h in x["ai_history"]] == [("refutes", one.some, "only here", "first")]


def test_an_excerpt_on_a_page_without_paragraphs_is_on_that_page(one):
    doc = one.ws.scalar("SELECT doc_id FROM passages WHERE passage_id=?", (one.pid,))
    with one.ws.connect() as cx:
        cx.execute("UPDATE passages SET page=3 WHERE passage_id=?", (one.pid,))
        for table in ("paragraphs", "pages"):
            if cx.execute("SELECT 1 FROM sqlite_master WHERE name=?", (table,)).fetchone():
                cx.execute(f"DELETE FROM {table} WHERE doc_id=?", (doc,))
    got = locate(one.ws, [("x", one.pid, None)])["x"]
    assert (got["location"], got["span"]) == ("page 3", "page 3")


def test_a_hypothesis_that_waits_for_its_parts_is_waiting(loaded):
    hid, cid, _pid = _checked(loaded)
    with loaded.connect() as cx:
        cx.execute("DELETE FROM user_claims WHERE hyp_id=?", (hid,))
        cx.execute("UPDATE hypotheses SET queue='waiting' WHERE hyp_id=?", (hid,))
    r = hypothesis_result(loaded, hid)
    assert {r[k] for k in ("status", "status_any", "status_all_sources", "status_without_nonscientific")} == {"waiting"}


def test_the_answer_without_non_scientific_documents_is_said_only_where_one_was_read(one):
    ws, hid = one.ws, one.hid
    one(verdict="supports", confidence=0.95)
    doc = ws.scalar("SELECT doc_id FROM passages WHERE passage_id=?", (one.pid,))
    with ws.connect() as cx:     # (nothing else was read)
        cx.execute("DELETE FROM verifications WHERE subject_id=? AND passage_id<>?", (one.cid, one.pid))
    nonscientific.set_counting(ws, hid, True, why="The press is what the study is about.")
    r = hypothesis_result(ws, hid)
    assert r["status"] == r["status_without_nonscientific"] == "supported"
    docrole.set_nonscientific(ws, doc, True)
    r = hypothesis_result(ws, hid)
    assert (r["status"], r["status_without_nonscientific"]) == ("supported", "unsupported")
