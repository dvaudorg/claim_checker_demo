"""Who linked two terms (linkchoices.py): each person's link of a pair is theirs and follows them in every copy, whoever's file
brings it; your own is never replaced."""
from __future__ import annotations

import datetime as dt
import itertools
import json
import sqlite3
import zipfile

import pytest
from owner_more_helpers import join_zip, send as send_shared
from test_authorship import _same_as_row
from test_hunt1_merge import abc  # noqa: F401  (a fixture)
from test_shared_folder import shared_dir  # noqa: F401  (a fixture)
from test_shared_projects import Person

from enlens_claims import linkchoices, sharing, terms
from enlens_claims.sync import folder

START = dt.datetime(2026, 3, 1, tzinfo=dt.timezone.utc)


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    """Any two acts are ten seconds apart; `clock[0]` sets the present computer's clock off by so many minutes."""
    n, off = itertools.count(), [0]
    monkeypatch.setattr(sharing, "_at", lambda *_a: (START + dt.timedelta(seconds=10 * next(n), minutes=off[0])).isoformat())
    return off


@pytest.fixture
def team(abc):  # noqa: F811
    for p in abc:
        with p:
            terms.build(p.ws)
            p.pair = tuple(r[0] for r in p.ws.query("SELECT term_id FROM terms ORDER BY term_id LIMIT 2"))
    assert len({p.pair for p in abc}) == 1
    return abc


def _link(p, relation, share=True) -> None:
    with p:
        terms.set_link(p.ws, *p.pair, "add", relation)
        if share:
            sharing.share(p.ws, [{"kind": "link", "key": "|".join(p.pair)}])


def _row(p) -> str | None:
    with p:
        return p.ws.scalar("SELECT relation FROM concept_links WHERE a=? AND b=? AND source='person'", p.pair)


def _rows(*people) -> list:
    return [_row(p) for p in people]


def _older(p) -> None:
    """What an older ENLENS leaves of this copy's link: the row alone."""
    with p, p.ws.connect() as cx:
        cx.execute("DELETE FROM meta WHERE key LIKE 'choice:link:%'")


def _whose(p) -> dict:
    with p:
        return {who: c["v"][0] for who, c in linkchoices.held(p.ws._conn()).get("|".join(p.pair), {}).items()}


def test_a_newer_link_comes_through_a_third_person_and_an_older_file_puts_nothing_back(team):
    anna, ben, carol = team
    _link(anna, "same")
    first = send_shared(anna)
    for p in (ben, carol):
        p.bring_in(first)
    bens_older = send_shared(ben)
    _link(anna, "related")
    ben.bring_in(send_shared(anna))
    assert carol.bring_in(send_shared(ben))["links"] == 1 and _rows(ben, carol) == ["related"] * 2
    for f in (bens_older, first, send_shared(anna)):
        assert carol.bring_in(f)["links"] == 0 and _row(carol) == "related"


def test_a_newer_link_goes_on_through_the_shared_folder(team, shared_dir):  # noqa: F811
    """Anna and Ben have a folder; Carol, who has Anna's first link, gets the newer one in Ben's zip, then all three share one."""
    anna, ben, carol = team

    def rounds(*people):
        for p in people * 2:
            with p:
                folder.sync_now(p.ws)

    for p in (anna, ben):
        with p:
            folder.set_folder(p.ws, str(shared_dir))
    _link(anna, "same")
    rounds(anna, ben)
    carol.bring_in(send_shared(ben))
    assert _rows(ben, carol) == ["same"] * 2
    _link(anna, "related")
    rounds(anna, ben)
    carol.bring_in(send_shared(ben))
    assert _rows(ben, carol) == ["related"] * 2
    assert list(_whose(carol)) == [anna.id]
    with carol:
        folder.set_folder(carol.ws, str(shared_dir))
    _link(anna, "broader")
    rounds(anna, carol, ben)
    assert _rows(anna, ben, carol) == ["broader"] * 3


@pytest.mark.parametrize("minutes", [0, 30, -30])
def test_your_own_link_is_never_replaced_and_others_see_the_latest(team, clock, minutes):
    anna, ben, carol = team
    clock[0] = minutes
    _link(anna, "same")
    clock[0] = 0
    _link(ben, "broader")
    clock[0] = minutes
    _link(anna, "related")
    clock[0] = 0
    for _ in range(2):
        for p, q in itertools.permutations(team, 2):
            q.bring_in(send_shared(p))
    assert _rows(anna, ben) == ["related", "broader"]
    assert _whose(carol) == {anna.id: "related", ben.id: "broader"}
    assert _row(carol) == ("broader" if minutes < 0 else "related")


def test_the_two_accounts_of_one_person_have_one_link(team, tmp_path, monkeypatch):
    anna, ben, carol = team
    laptop = Person(tmp_path, "Ben's laptop", monkeypatch)
    join_zip(laptop, anna, tmp_path / "laptop-project")
    laptop.pair = anna.pair
    for p in (anna, ben, carol, laptop):
        _same_as_row(p.ws, laptop.id, ben.id)
    _link(ben, "same")
    _link(anna, "broader")
    ben.bring_in(send_shared(anna))
    laptop.bring_in(send_shared(ben))
    assert _row(laptop) == "same"                       # his own, though Anna's is later
    _link(laptop, "related", share=False)
    anna.bring_in(send_shared(laptop))
    carol.bring_in(send_shared(anna))
    ben.bring_in(send_shared(carol))
    assert _rows(anna, ben, carol) == ["broader", "related", "related"]


def test_accounts_that_become_one_person_have_their_own_link_at_the_next_file(team):
    anna, ben, carol = team
    _link(ben, "same")
    _link(anna, "broader")
    for p in (ben, anna):
        carol.bring_in(send_shared(p))
    assert _row(carol) == "broader"
    _same_as_row(carol.ws, carol.id, ben.id)
    with anna, anna.ws.connect() as cx:                 # (a file that says nothing of the link)
        cx.execute("DELETE FROM concept_links WHERE source='person'")
        cx.execute("DELETE FROM shares WHERE kind='link'")
    carol.bring_in(send_shared(anna))
    assert _row(carol) == "same"


def test_a_link_without_a_known_maker_stays_as_it_is(team):
    """Made with an older ENLENS, which wrote no name: it counts here before a colleague's, until you link the two again."""
    anna, ben, _carol = team
    _link(ben, "same")
    _older(ben)
    _link(anna, "related")
    for _ in range(2):
        ben.bring_in(send_shared(anna))
        assert _row(ben) == "same"
        anna.bring_in(send_shared(ben))
        assert _row(anna) == "related"
    _link(ben, "broader")
    ben.bring_in(send_shared(anna))
    assert _row(ben) == "broader" and _whose(ben) == {anna.id: "related", ben.id: "broader"}


def test_what_an_earlier_version_noted_of_whom_a_link_came_from_still_follows(team):
    """Carol took Anna's link through Ben's file, with a version that noted Ben. A newer one of Anna's reaches her by either."""
    anna, ben, carol = team
    _link(anna, "same")
    ben.bring_in(send_shared(anna))
    carol.bring_in(send_shared(ben))
    _older(carol)
    with carol, carol.ws.connect() as cx:
        at, = cx.execute("SELECT created_at FROM concept_links WHERE source='person'").fetchone()
        cx.execute("INSERT INTO sync_from(kind, key, fp, person, at) VALUES ('row:link', ?, ?, ?, ?)",
                   ("|".join(carol.pair), linkchoices.choices.said("same"), ben.id, at))
    _link(anna, "related")
    ben.bring_in(send_shared(anna))
    carol.bring_in(send_shared(ben))
    assert _row(carol) == "related" and _whose(carol) == {anna.id: "related"}
    with carol:
        assert not carol.ws.query("SELECT 1 FROM sync_from WHERE kind='row:link'")


def test_a_file_of_an_older_enlens_brings_a_newer_link_and_its_makers_own_word_ends_it(team):
    anna, ben, carol = team
    _link(anna, "same")
    for p in (ben, carol):
        p.bring_in(send_shared(anna))
    _link(anna, "related")
    ben.bring_in(send_shared(anna))
    _older(ben)
    carol.bring_in(send_shared(ben))
    assert _row(carol) == "related"
    _link(anna, "broader")
    carol.bring_in(send_shared(anna))
    carol.bring_in(send_shared(ben))
    assert _row(carol) == "broader" and _whose(carol) == {anna.id: "broader"}


def _in_the_file(f, tmp_path) -> list[str]:
    with zipfile.ZipFile(f) as z:
        name = next(n for n in z.namelist() if n.endswith(".sqlite"))
        (tmp_path / "looked.sqlite").write_bytes(z.read(name))
    cx = sqlite3.connect(tmp_path / "looked.sqlite")
    try:
        return [r[0] for r in cx.execute("SELECT key FROM meta WHERE key LIKE 'choice:link:%'")]
    finally:
        cx.close()


def test_a_private_link_leaves_nothing_of_itself_in_a_file(team, tmp_path):
    anna, _ben, _carol = team
    _link(anna, "same", share=False)
    assert _whose(anna) == {anna.id: "same"}
    assert _in_the_file(send_shared(anna), tmp_path) == []
    _link(anna, "same")
    assert _in_the_file(send_shared(anna), tmp_path) == [linkchoices.key("|".join(anna.pair), anna.id)]


def test_a_pair_is_told_from_one_whose_term_holds_the_separator(team):
    anna, _ben, _carol = team
    c = json.dumps({"v": ["same", None], "at": "2026-03-01", "how": "own"})
    with anna, anna.ws.connect() as cx:
        for pair in ("a|b", "a|b|c"):
            cx.execute("INSERT INTO meta(key, value) VALUES (?, ?)", (linkchoices.key(pair, anna.id), c))
        assert list(linkchoices.held(cx, "a|b")) == ["a|b"] and sorted(linkchoices.held(cx)) == ["a|b", "a|b|c"]
        assert [r["key"] for r in sharing.rows_of(cx, "link", "a|b")["meta"]] == [linkchoices.key("a|b", anna.id)]


def test_the_makers_stay_when_the_projects_documents_are_cleared(team):
    anna, ben, _carol = team
    _link(anna, "same")
    ben.bring_in(send_shared(anna))
    with ben:
        ben.ws.reset_corpus()
    assert _row(ben) == "same" and _whose(ben) == {anna.id: "same"}
