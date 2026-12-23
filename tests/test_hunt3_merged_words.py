"""Whose word a label shows, and whose count it is in, when codes are merged, given back, removed and renamed while several people
chose for them. What a person chose for the code merged away goes along to the other one, also where the passage has both; it is said
of the code it was chosen for again once the merge is undone. A name that labels of a removed code wait under is no other code's."""
from __future__ import annotations

import datetime as dt
import itertools

import pytest
from test_hunt1_merge import abc  # noqa: F401  (fixture)
from test_hunt3_renames import _answer, _book, _change, _counted, _label, _names, _offered, _passages, _rows, give  # noqa: F401
from test_shared_folder import shared_dir  # noqa: F401  (fixture)

from enlens_claims import choices, codebooks, profile, sharing

THREE = ("K1", "K2", "K3")


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    """Every time read is a second after the one before: of two words of a person's one is the later."""
    t = itertools.count()

    def now(*_a) -> str:
        return (dt.datetime(2026, 3, 1, tzinfo=dt.timezone.utc) + dt.timedelta(seconds=next(t))).isoformat()

    for mod, name in ((profile, "now"), (codebooks, "now"), (sharing, "_at")):
        monkeypatch.setattr(mod, name, now)


def _exchange(give, people, times: int = 3) -> None:  # noqa: F811
    for _ in range(times):
        for a in people:
            for b in people:
                if a is not b:
                    give(a, b)
                    if _offered(b):
                        _answer(b, True)


def _shows(p) -> dict[str, tuple[str, str]]:
    """{code: (relevance, note)} of what counts on the one passage of these tests."""
    have = _names(p)
    with p:
        return {r["code"]: (r["relevance"], r["reason"]) for r in profile.effective(p.ws, "cb") if r["code"] in have}


def _said(p, code: str) -> dict[str, tuple]:
    """{person's id: (relevance, the code it was chosen for)} of the label of `code`."""
    with p:
        lid = p.ws.scalar("SELECT label_id FROM labels WHERE code=? AND source='person'", (code,))
        return {who: (c["v"][0], c.get("from") or code) for who, c in choices.read(p.ws._conn(), "cb", lid).items()}


# ---- the name of a removed code --------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("maker_removes", [True, False])
@pytest.mark.parametrize("remover_sends_first", [True, False])
@pytest.mark.parametrize("names", [[{"K1": "K3", "K3": "K1"}], [{"K1": "K5"}, {"K3": "K1"}]], ids=["swapped", "given on"])
def test_labels_of_a_removed_code_never_count_for_the_code_that_gets_its_name(abc, give, names, remover_sends_first,  # noqa: F811
                                                                              maker_removes):
    """One removes K1, whose label waits; the other has given the name to K3."""
    anna, ben, _carol = abc
    _book(anna, ben, codes=THREE)
    removes, renames = (anna, ben) if maker_removes else (ben, anna)
    _label(removes, "K1", "waits")
    if maker_removes:     # (else the other never saw the label)
        give(removes, renames)
    for x in names:
        _change(renames, x)
    _change(removes, drop=("K1",))
    pair = (removes, renames) if remover_sends_first else (renames, removes)
    _exchange(give, pair)
    assert ("K1", "waits") in _rows(removes) and _counted(removes) == []
    with renames:   # (there K1 is what K3 was; the code that K1 was may stand under its new name)
        about = {c["code"]: c["description"] for c in codebooks.state_of(renames.ws, "cb")["codes"]}
    assert [code for code, _note in _rows(renames) if about.get(code) == "about K3"] == []
    assert [code for _passage, code in _counted(renames) if about[code] == "about K3"] == []


def test_a_code_removed_under_another_codes_name_leaves_its_labels_their_own(abc, give):  # noqa: F811
    """In Ben's copy K1 is the code that was K3. Anna, who has K2 as K1 by now, removes that one: in Ben's copy its label goes on
    waiting as K2, where it stands, and does not join the one of his K1."""
    anna, ben, _carol = abc
    _book(anna, ben, codes=THREE)
    _change(ben, {"K1": "K3", "K3": "K1"})
    _label(ben, "K2", "of K2", "mentioned")
    _label(ben, "K1", "of K3", "main")
    _change(anna, {"K1": "K2", "K2": "K1"})
    _change(anna, drop=("K1",))
    _exchange(give, (anna, ben))
    assert ("K2", "of K2") in _rows(ben) and _shows(ben) == {"K1": ("main", "of K3")}
    assert _said(ben, "K1") == {ben.id: ("main", "K1")} and _said(ben, "K2") == {ben.id: ("mentioned", "K2")}
