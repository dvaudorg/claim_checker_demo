"""Two codes are merged and the AI or the keywords gave a passage both: one label has the place, the other waits. When the place comes
free the waiting label takes it at once if a person said yes to it, and a label nobody said yes to never comes back over a newer reading. So a
save of the codebook that changes no code changes no count."""
from __future__ import annotations

import json

import pytest
from test_authorship import _same_as_row
from test_hunt1_merge import abc  # noqa: F401  (fixture)
from test_hunt3_merge_rule import CODES, Clock, Copy, Op, _pages
from test_hunt3_renames import _book

from enlens_claims import codebooks, profile, tasks


@pytest.fixture
def anna(abc, monkeypatch):  # noqa: F811
    """Anna's copy with three passages of its own, and Ben's."""
    clock, (a, b, _c) = Clock(monkeypatch), abc
    clock.n = 1
    _book(a, codes=CODES[:2])
    with a:
        uids = [c["uid"] for c in sorted(codebooks.state_of(a.ws, "cb")["codes"], key=lambda c: c["code"])]
    copy = Copy(a, uids, _pages(a, 3))
    with a, a.ws.connect() as cx:
        cx.executemany("UPDATE passages SET text=? WHERE passage_id=?", [(f"page {i} of the net", x) for i, x in enumerate(copy.pages)])
        a.ws.bump_corpus(cx)
    copy.clock, copy.ben, copy.mp = clock, b, monkeypatch
    return copy


def _read(copy, by: str, *gives) -> None:
    copy.clock.n += 1
    copy.read(by, [set(x) for x in gives], copy.mp)
    copy.clock.n += 1


def _say(copy, by: str, page: int, code: str, what: str) -> None:
    copy.clock.n += 1
    with copy.p:
        copy.act(f"{what} {by}", page, code, "mentioned", "")


def _counts(copy) -> dict:
    """{page: the codes that count}, the same before and after a save that changes no code."""
    assert copy.saved() == {} and copy.readers(True) == {}
    out: dict = {}
    for page, x in copy.look()[0]:
        out.setdefault(page, set()).add(CODES[x])
    return out


BOTH = [{0, 1}] * 3


@pytest.mark.parametrize("by", ["model", "keywords"])
def test_a_new_reading_frees_the_place(anna, by):
    """Of three passages Anna agreed with K1 on the first and changed it on the second."""
    _read(anna, by, *BOTH)
    _say(anna, by, 0, "K1", "accept")
    _say(anna, by, 1, "K1", "change")
    anna.change(Op("merge", 0, 1))
    assert _counts(anna) == {i: {"K2"} for i in range(3)}
    _read(anna, by, (), (), ())
    assert _counts(anna) == {0: {"K2"}, 1: {"K2"}}
    anna.clock.n += 1
    anna.change(Op("back", 0))
    assert _counts(anna).keys() >= {0, 1, 2}     # (the third passage has its K1 back)
    assert all("K1" in codes for codes in _counts(anna).values())


def test_a_label_that_waits_takes_the_place_of_one_whose_decision_is_taken_back(anna):
    _read(anna, "model", *BOTH)
    for page in (0, 1):
        _say(anna, "model", page, "K2", "accept")
    _say(anna, "model", 0, "K1", "accept")
    anna.change(Op("merge", 0, 1))
    _read(anna, "model", (), (), ())
    assert _counts(anna) == {0: {"K2"}, 1: {"K2"}}      # (kept by her word on K2)
    for page in (0, 1):
        _say(anna, "model", page, "K2", "clear")
    assert _counts(anna) == {0: {"K2"}}
    _say(anna, "model", 0, "K2", "clear")               # (and that was her word on K1)
    assert _counts(anna) == {}
    anna.clock.n += 1
    anna.change(Op("back", 0))
    assert _counts(anna) == {i: {"K1"} for i in range(3)}


def _answers(copy, says: str, quote: str) -> None:
    """The AI reads the first passage (again) and gives it K2."""
    copy.clock.n += 1
    with copy.p:
        ws, tid = copy.p.ws, f"label:cb:{copy.pages[0]}"
        with ws.connect() as cx:
            cx.execute("UPDATE tasks SET again=1 WHERE task_id=?", (tid,))
        done = tasks.ingest_result(ws, tid, json.dumps({"labels": [{"code": "K2", "relevance": says, "direction": "not_stated", "confidence": 0.9,
                                                                   "quote": quote, "reason": f"it says {quote}"}]}))
        assert done[0], done
    copy.clock.n += 1


@pytest.mark.parametrize("beside", [False, True], ids=["", "her own label taken back"])
@pytest.mark.parametrize("who, decision", [("Anna", "accept"), ("Anna", "change"), ("Ben", "accept"), ("Ben", "change")])
@pytest.mark.parametrize("merged", [False, True], ids=["no merge", "K1 merged into K2"])
def test_a_label_agreed_with_shows_the_quote_of_a_newer_reading_also_after_a_merge(anna, merged, who, decision, beside):
    """The AI gives K2, Anna or Ben agrees or changes how it applies, and the passage is read again in Anna's copy with another answer: the
    label there has the new reading's quote and reason, and the decision on it. It stood there without any after a merge, and
    beside a label of her own that she had rejected. How it applies: what the reading says now if she agreed herself, what he
    agreed with if Ben did, and a correction stays."""
    with anna.p, anna.p.ws.connect() as cx:
        cx.execute("UPDATE passages SET text=? WHERE passage_id=?",
                   ("The harbour was empty on Sunday while the ferry carried many people home, page 0 of the net", anna.pages[0]))
        anna.p.ws.bump_corpus(cx)
    _read(anna, "model", {1}, {1}, {1})
    if merged:
        anna.change(Op("merge", 0, 1))
    _answers(anna, "mentioned", "The harbour was empty")
    with anna.p:
        if beside:
            mine = profile.add_label(anna.p.ws, "cb", anna.pages[0], "K2", relevance="mentioned")
            anna.clock.n += 1
            profile.set_label(anna.p.ws, mine, "reject")
            anna.clock.n += 1
    lid = profile.label_id("cb", anna.pages[0], "K2", "model")
    if who == "Ben":
        anna.ben.bring_in(anna.p.send())
    with (p := anna.p if who == "Anna" else anna.ben):
        profile.set_label(p.ws, lid, decision, *(["main", None, "my note"] if decision == "change" else []))
    if who == "Ben":
        anna.p.bring_in(anna.ben.send())
    now = "mentioned" if decision == "change" else "main"      # (never what the label says at that moment)
    _answers(anna, now, "the ferry carried many people")
    with anna.p:
        [r] = [r for r in profile.effective(anna.p.ws, "cb") if r["passage_id"] == anna.pages[0]]
    assert (r["code"], r["decision"], r["relevance"]) == ("K2", decision, "mentioned" if (who, decision) == ("Ben", "accept") else "main")
    assert (r["quote"], r["reason"]) == ("the ferry carried many people", "it says the ferry carried many people")


@pytest.mark.parametrize("light", [False, True], ids=["", "light"])
@pytest.mark.parametrize("merged", [False, True], ids=["no merge", "K1 merged into K2"])
def test_a_label_agreed_with_on_ones_other_computer_says_what_the_ai_says_here(anna, merged, light):
    """The AI read the passage on each of Anna's two computers, with other answers, and she agreed on the second, after both. On the first
    the label says what the AI says there, with its quote. After a merge it said what she had agreed with, beside the quote of the other."""
    first, second = anna.p, anna.ben
    with first, first.ws.connect() as cx:
        cx.execute("UPDATE passages SET text=? WHERE passage_id=?",
                   ("The harbour was empty on Sunday while the ferry carried many people home, page 0 of the net", anna.pages[0]))
        first.ws.bump_corpus(cx)
    _read(anna, "model", {1}, {1}, {1})
    if merged:
        anna.change(Op("merge", 0, 1))
    second.bring_in(first.send())
    for p in (first, second):
        with p:
            _same_as_row(p.ws, second.id, first.id)
    _answers(anna, "mentioned", "The harbour was empty")
    anna.p = second
    _answers(anna, "main", "the ferry carried many people")
    with second:
        profile.set_label(second.ws, profile.label_id("cb", anna.pages[0], "K2", "model"), "accept")
    first.bring_in(second.send())
    with first:
        [r] = [r for r in profile.effective(first.ws, "cb", light=light) if r["passage_id"] == anna.pages[0]]
    assert (r["code"], r["decision"], r["relevance"]) == ("K2", "accept", "mentioned")
    assert light or (r["quote"], r["reason"]) == ("The harbour was empty", "it says The harbour was empty")


@pytest.mark.parametrize("agreed", ["before the merge", "after the merge"])
def test_a_label_agreed_with_as_the_code_merged_away_follows_the_new_reading(anna, agreed):
    """The AI gave K1 only, which is merged into K2 before or after Anna agrees. Read again, the passage gets K2 itself, with another answer."""
    with anna.p, anna.p.ws.connect() as cx:
        cx.execute("UPDATE passages SET text=? WHERE passage_id=?", ("The ferry carried many people home, page 0 of the net", anna.pages[0]))
        anna.p.ws.bump_corpus(cx)
    _read(anna, "model", {0}, {0}, {0})
    if agreed == "before the merge":
        _say(anna, "model", 0, "K1", "accept")
    anna.change(Op("merge", 0, 1))
    if agreed == "after the merge":
        with anna.p:
            [r] = [r for r in profile.effective(anna.p.ws, "cb") if r["passage_id"] == anna.pages[0]]
            assert (r["code"], r["relevance"]) == ("K2", "main")
            profile.set_label(anna.p.ws, r["label_id"], "accept")
    _answers(anna, "mentioned", "ferry carried many people")
    with anna.p:
        [r] = [r for r in profile.effective(anna.p.ws, "cb") if r["passage_id"] == anna.pages[0]]
    assert (r["code"], r["decision"], r["relevance"], r["quote"]) == ("K2", "accept", "mentioned", "ferry carried many people")


def test_new_documents_are_no_new_reading_of_the_others(anna):
    """The keyword pass over a new document alone: a label that waits on another one is as recent as it was."""
    _read(anna, "keywords", *BOTH)
    doc = anna.pages[0].split(":")[0]
    with anna.p:
        ws = anna.p.ws
        other = ws.scalar("SELECT doc_id FROM documents WHERE doc_id<>?", (doc,))
        at = profile.label_id("cb", anna.pages[0], "K1", "keywords")
        made = ws.scalar("SELECT created_at FROM labels WHERE label_id=?", (at,))
        anna.clock.n += 1
        profile.keyword_pass(ws, "cb", doc_ids=[other])
        with ws.connect() as cx:
            assert not codebooks._read_since(cx, "cb", anna.pages[0], "keywords", made)
        anna.clock.n += 1
        profile.keyword_pass(ws, "cb")
        with ws.connect() as cx:
            assert codebooks._read_since(cx, "cb", anna.pages[0], "keywords", made)


def test_the_stronger_model_reads_again_in_the_same_task(anna):
    """A second answer to one task is a newer reading too, also at a later save."""
    _read(anna, "model", *BOTH)
    _say(anna, "model", 1, "K1", "accept")
    anna.change(Op("merge", 0, 1))
    with anna.p:
        ws = anna.p.ws
        for page in (0, 1):
            anna.clock.n += 1
            tid = f"label:cb:{anna.pages[page]}"
            with ws.connect() as cx:
                cx.execute("UPDATE tasks SET again=1 WHERE task_id=?", (tid,))
            assert tasks.ingest_result(ws, tid, '{"labels": []}')[0]
    assert _counts(anna) == {1: {"K2"}, 2: {"K2"}}


def test_a_colleague_takes_the_decision_back_that_kept_the_place(anna):
    """Ben agreed with K2, which no reading gives any more; when he takes that back, Anna's K1 has its place in her copy."""
    a, b = anna.p, anna.ben
    _read(anna, "model", *BOTH)
    b.bring_in(a.send())
    lid = profile.label_id("cb", anna.pages[0], "K2", "model")
    with b:
        profile.set_label(b.ws, lid, "accept")
    a.bring_in(b.send())
    _say(anna, "model", 0, "K1", "accept")
    anna.change(Op("merge", 0, 1))
    _read(anna, "model", (), (), ())
    with b:
        profile.set_label(b.ws, lid, "clear")
    a.bring_in(b.send())
    assert _counts(anna) == {0: {"K2"}}


@pytest.mark.parametrize("cleared", [False, True], ids=["rejected", "taken back"])
@pytest.mark.parametrize("by", ["model", "keywords"])
def test_a_reading_before_the_merge_was_made_again_says_nothing_of_the_label(anna, by, cleared):
    """Undoing the merge gave K1 its label back; a second merge takes it from nobody, with the "reject" of K2 or without it."""
    _read(anna, by, *BOTH)
    _say(anna, by, 0, "K2", "reject")
    anna.change(Op("merge", 0, 1))
    _read(anna, by, (), (), ())
    anna.clock.n += 1
    anna.change(Op("back", 0))
    assert _counts(anna)[0] == {"K1"}
    anna.clock.n += 1
    anna.change(Op("merge", 0, 1))
    if cleared:
        anna.clock.n += 1
        with anna.p:
            profile.set_label(anna.p.ws, profile.label_id("cb", anna.pages[0], "K2", by), "clear")
    assert _counts(anna)[0] == {"K2"}
