"""How much of a document Claude may read (its cap) between copies: a smaller cap holds in every copy at once, a larger one
the owner or a Co-owner sets is offered (*Allow here* / *Keep it stricter here*), as who may read it with AI is."""
from __future__ import annotations

import json
import sqlite3

import pytest

from enlens_claims import access, ownership
from owner_helpers import add_doc, allow, level, set_level, sync, view
from test_hunt1_merge import _first_doc, _rezip, abc  # noqa: F401  (fixture)
from test_sync_defects_fixed import trio  # noqa: F401  (fixture)


def _cap(p, doc, *new):
    with p:
        if new:
            access.set_documents(p.ws, [doc], budget=new[0])
        return p.ws.scalar("SELECT ai_budget FROM documents WHERE doc_id=?", (doc,))


def _offered(p):
    return [(o["what"], o["doc"], o["from"], o["to"]) for o in view(p)["offers"]]


def _answer(p, doc, yes, what=None):
    with p:
        ownership.answer_loosening(p.ws, [doc], yes, what)


@pytest.fixture(params=["zip", "folder"])
def team(request, tmp_path):
    """(Anna the owner, Ben, Carol, a document all have, to exchange: Anna's work reaches the others, theirs reach her)."""
    if request.param == "zip":
        anna, ben, carol = request.getfixturevalue("abc")

        def exchange():
            for a, b in ((anna, ben), (anna, carol), (ben, anna), (carol, anna), (ben, carol), (carol, ben)):
                b.bring_in(a.send())
        exchange()
        return anna, ben, carol, _first_doc(anna), exchange
    anna, ben, carol = request.getfixturevalue("trio")
    doc = add_doc(anna, tmp_path, "interview")

    def exchange():
        sync(anna, ben, carol)
    exchange()
    return anna, ben, carol, doc, exchange


def test_a_smaller_cap_holds_everywhere_and_a_raise_is_offered(team):
    anna, ben, carol, doc, exchange = team
    _cap(anna, doc, 20)
    exchange()
    assert [_cap(p, doc) for p in (anna, ben, carol)] == [20, 20, 20]
    _cap(anna, doc, 50)
    exchange()
    assert [_cap(p, doc) for p in (anna, ben, carol)] == [50, 20, 20]
    assert _offered(ben) == _offered(carol) == [("cap", doc, 20, 50)] and not _offered(anna)
    _answer(ben, doc, True)
    _answer(carol, doc, False)
    exchange()
    assert [_cap(p, doc) for p in (anna, ben, carol)] == [50, 50, 20]     # (Carol's 20 is the old one: it takes nothing back)
    assert not _offered(ben) and not _offered(carol)
    _cap(anna, doc, 60)                                                    # a further raise is a new question
    exchange()
    assert _offered(ben) == [("cap", doc, 50, 60)] and _offered(carol) == [("cap", doc, 20, 60)]


def test_no_cap_is_the_largest_raise(team):
    anna, ben, carol, doc, exchange = team
    _cap(anna, doc, 20)
    exchange()
    _cap(anna, doc, None)
    exchange()
    assert [_cap(p, doc) for p in (anna, ben, carol)] == [None, 20, 20]
    assert _offered(ben) == [("cap", doc, 20, None)]
    _answer(ben, doc, True)
    exchange()
    assert [_cap(p, doc) for p in (anna, ben, carol)] == [None, None, 20]
    _cap(anna, doc, 30)
    exchange()
    assert [_cap(p, doc) for p in (anna, ben, carol)] == [30, 30, 20]


def test_a_smaller_cap_of_ones_own_stays_and_one_set_after_the_raise_counts_everywhere(team):
    anna, ben, carol, doc, exchange = team
    _cap(anna, doc, 40)
    exchange()
    _cap(anna, doc, 50)
    exchange()
    allow(ben, doc)
    exchange()
    _cap(ben, doc, 10)       # Ben had followed the raise: his smaller cap is a decision, and holds in every copy
    exchange()
    exchange()
    assert [_cap(p, doc) for p in (anna, ben, carol)] == [10, 10, 10] and not _offered(ben)


def test_a_members_raise_stays_in_their_copy(team):
    anna, ben, carol, doc, exchange = team
    _cap(anna, doc, 20)
    exchange()
    _cap(ben, doc, 80)
    with ben:
        ownership.settle(ben.ws, apply=False)
    anna.bring_in(ben.send())
    assert (_cap(ben, doc), _cap(anna, doc)) == (80, 20) and not _offered(anna)


def test_a_cap_set_before_this_was_noted_is_known_as_the_old_one(team):
    """Anna's cap is from an ENLENS that noted no cap; the first change she makes now says what it was."""
    anna, ben, carol, doc, exchange = team
    for p in (anna, ben, carol):
        with p, p.ws.connect() as cx:
            cx.execute("UPDATE documents SET ai_budget=20")
    _cap(anna, doc, 50)
    exchange()
    assert [_cap(p, doc) for p in (anna, ben, carol)] == [50, 20, 20]
    assert _offered(ben) == [("cap", doc, 20, 50)]


def test_level_and_cap_can_both_be_open_and_are_answered_apart(team):
    anna, ben, carol, doc, exchange = team
    set_level(anna, doc, "local")
    _cap(anna, doc, 20)
    exchange()
    set_level(anna, doc, "cloud")
    _cap(anna, doc, 50)
    exchange()
    assert _offered(ben) == [("level", doc, "local", "cloud"), ("cap", doc, 20, 50)]
    _answer(ben, doc, True, "cap")
    assert _offered(ben) == [("level", doc, "local", "cloud")] and _cap(ben, doc) == 50 and level(ben, doc) == "local"
    _answer(carol, doc, True, "level")
    assert _offered(carol) == [("cap", doc, 20, 50)] and _cap(carol, doc) == 20


def _older(path, out):
    """The file as an ENLENS that knows no such part writes it: Anna's rows without it."""
    def change(_folder, cx: sqlite3.Connection, _meta):
        cx.execute("UPDATE canon SET budget=NULL, budget_n=NULL, budget_by=NULL")
        cx.execute("UPDATE canon_seen SET budget_n=NULL, budget_by=NULL, budget_seen=NULL, budget_offer=NULL")
        for doc, by, h in cx.execute("SELECT doc, by, hist_json FROM canon").fetchall():
            h = {k: v for k, v in json.loads(h or "{}").items() if k != "budget"}
            cx.execute("UPDATE canon SET hist_json=? WHERE doc=? AND by=?", (json.dumps(h, sort_keys=True), doc, by))
    return _rezip(path, out, change)


@pytest.mark.parametrize("relay_first", [True, False])
def test_a_row_passed_on_by_an_older_version_does_not_take_the_cap_away(abc, tmp_path, relay_first):  # noqa: F811
    """Carol's older ENLENS passes Anna's row on without the cap, under the same number: the row that says it stays, in
    either order. And a row that says nothing of a cap is not "no cap"."""
    anna, ben, carol = abc
    doc = _first_doc(anna)
    _cap(anna, doc, 20)
    first = anna.send()
    ben.bring_in(first)
    carol.bring_in(first)
    _cap(anna, doc, 50)
    hers = anna.send()
    carol.bring_in(hers)
    relayed = _older(carol.send(), tmp_path / "older.zip")
    for f in ((relayed, hers) if relay_first else (hers, relayed)):
        ben.bring_in(f)
    assert _cap(ben, doc) == 20 and _offered(ben) == [("cap", doc, 20, 50)]
    anna.bring_in(relayed)                     # Carol's 20 is the project's old one: Anna's raise stays
    assert _cap(anna, doc) == 50


def test_without_an_owner_the_smaller_cap_holds(abc):  # noqa: F811
    anna, ben, _carol = abc
    doc = _first_doc(anna)
    for p in (anna, ben):
        with p, p.ws.connect() as cx:
            for t in ("ownership", "owner_pins", "canon", "canon_seen"):
                cx.execute(f"DELETE FROM {t}")
            cx.execute("UPDATE documents SET ai_budget=20")
    _cap(anna, doc, 50)
    ben.bring_in(anna.send())
    assert _cap(ben, doc) == 20
