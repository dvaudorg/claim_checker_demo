"""Around the rule of merges (test_hunt3_merge_rule.py): what the report says when two people change one code, a document read again
between a merge and its undoing, and what an older ENLENS makes of the notes a review has of its codes."""
from __future__ import annotations

import json

import pytest
from test_hunt1_merge import abc  # noqa: F401  (fixture)
from test_hunt3_merged_words import THREE, _back, _exchange, _label, _reject, _shows, clock  # noqa: F401  (clock: a fixture)
from test_hunt3_renames import _book, _change, _names, _passages
from test_hunt3_who_chose_where import ANNAS, BENS, _read_again, _team
from test_shared_folder import shared_dir  # noqa: F401  (fixture)

from enlens_claims import choices, codebooks, profile


def _told(p, a) -> str:
    return "\n".join(p.bring_in(a.send())["lines"])


# ---- one removes a code, the other merges it away ----------------------------------------------------------------------------------
@pytest.mark.parametrize("remover_first", [True, False])
def test_a_merge_stands_against_a_removal_at_the_same_time_and_the_remover_is_told(abc, remover_first):  # noqa: F811
    anna, ben, carol = abc
    _book(anna, ben, carol, codes=THREE)
    _label(anna, "K2", "hers", "main")
    _exchange(lambda a, b: b.bring_in(a.send()), abc, 1)
    steps = [lambda: _change(anna, drop=("K2",)), lambda: _change(ben, merge=("K2", "K1"))]
    for step in steps if remover_first else steps[::-1]:
        step()
    assert _shows(anna) == {}
    if remover_first:      # (Ben's copy has nothing to change, and nothing to tell him)
        assert "merge stands" not in _told(ben, anna)
    said = _told(anna, ben)
    assert "You removed the code “K2” while Ben merged it into “K1”: the merge stands, and its labels count for “K1”." in said
    assert "merge stands" not in _told(anna, ben) + _told(ben, anna)     # (said once)
    for p in (carol,):
        p.bring_in(anna.send())
    for p in abc:
        assert _shows(p) == {"K1": ("main", "hers")} and "K2" not in _names(p)
    _back(anna, "K2")
    _change(anna, drop=("K2",))     # (a removal by somebody who knew of the merge, and undid it, stands)
    _exchange(lambda a, b: b.bring_in(a.send()), abc)
    for p in abc:
        assert _shows(p) == {} and "K2" not in _names(p)


def test_the_maker_hears_why_her_code_has_her_name_in_brackets(abc):  # noqa: F811
    """Anna gives K1's name to K3; Ben has labelled K1 and removes it: in his copy her code comes in as "K1 (Anna)", and so it does in hers."""
    anna, ben, _carol = abc
    _book(anna, ben, codes=THREE)
    _change(anna, {"K1": "K3", "K3": "K1"})
    _label(ben, "K1", "his")
    _change(ben, drop=("K1",))
    assert "Anna's code “K1” is called “K1 (Anna)” here: labels of another code wait under its name." in _told(ben, anna)
    said = _told(anna, ben)
    assert "K1 (Anna)" in _names(anna)
    assert "Your code “K1” is called “K1 (Anna)” now: when Ben took it in, its name was another code's in that copy, or labels of " \
           "another code waited under it." in said
    assert "Your code" not in _told(anna, ben)


# ---- one change that undoes a merge and makes another ---------------------------------------------------------------------------------
def test_a_version_restored_gives_a_code_back_and_merges_another_into_it(abc):  # noqa: F811
    """K1 into K2, undone, then K2 into K1: restoring the version of the first merge brings K2 back out of K1 and merges K1 into it at once. K2's
    label is K2's own again, and so is the "reject" that took it back."""
    anna = abc[0]
    _book(anna, codes=THREE)
    _change(anna, merge=("K1", "K2"))
    _back(anna, "K1")
    with anna:
        then = codebooks._versions(anna.ws, "cb")[0]["version_id"]
    _label(anna, "K2", "hers")
    _reject(anna, "K2")
    _change(anna, merge=("K2", "K1"))
    assert _shows(anna) == {}
    with anna:
        codebooks._restore(anna.ws, "cb", then)
    assert "K2" in _names(anna) and "K1" not in _names(anna) and _shows(anna) == {}
    with anna:
        assert [r[0] for r in anna.ws.query("SELECT code FROM labels")] == ["K2"]
        assert list(choices.entries(next(iter(choices.read(anna.ws._conn(), "cb", anna.ws.scalar("SELECT label_id FROM labels")).values())))) == [""]


# ---- a document read again between a merge and its undoing --------------------------------------------------------------------------
@pytest.mark.parametrize("quotes", [(ANNAS, ANNAS), (ANNAS, BENS), (BENS, ANNAS)], ids=["one half", "two halves", "the other way round"])
@pytest.mark.parametrize("merged", ["before the second label", "after"])
def test_reading_a_document_again_keeps_the_quote_and_note_of_each_choice(tmp_path, monkeypatch, quotes, merged, clock):  # noqa: F811
    """Ben gives a passage K1 and K2, with a quote and a note for each, and K1 is merged into K2. The new reading splits the passage: both
    choices count, each where its quote is, and undoing the merge gives each its code, quote and note back."""
    _anna, ben, _carol = _team(tmp_path, monkeypatch)
    _book(ben, codes=THREE)

    def add(code: str, quote: str, relevance: str) -> None:
        with ben:
            profile.add_label(ben.ws, "cb", _passages(ben)[0], code, relevance=relevance, quote=quote, note=f"why {code}")

    def counted() -> set[tuple]:
        with ben:
            at = _passages(ben)
            return {(at.index(r["passage_id"]), r["code"], r["relevance"], r["quote"], r["reason"]) for r in profile.effective(ben.ws, "cb")}

    add("K1", quotes[0], "main")     # (the stronger, but K2 said on the merged label stands for both)
    if merged == "after":
        add("K2", quotes[1], "mentioned")
    _change(ben, merge=("K1", "K2"))
    if merged != "after":
        add("K2", quotes[1], "mentioned")
    _read_again(ben)
    half = {ANNAS: 0, BENS: 1}
    first, second = ((half[q], code, says, q, f"why {code}") for q, code, says in zip(quotes, ("K1", "K2"), ("main", "mentioned")))
    there = (first[0], "K2", *first[2:])
    assert counted() == ({there if merged == "after" else second} if first[0] == second[0] else {there, second})
    _back(ben, "K1")
    assert counted() == {first, second}


# ---- an older ENLENS ----------------------------------------------------------------------------------------------------------------
def test_a_review_without_its_codes_is_of_the_whole_label_and_one_with_them_says_the_rest_as_before(abc):  # noqa: F811
    """What a review says of the codes it is about is one more key beside those an older ENLENS reads; a review of an older one lacks it,
    and is of all that the label holds."""
    anna, ben, _carol = abc
    _book(anna, ben, codes=THREE)
    _label(anna, "K1", "hers", "main")
    ben.bring_in(anna.send())
    _change(ben, merge=("K1", "K2"))
    _reject(ben, "K2")
    with ben:
        cx = ben.ws._conn()
        got = json.loads(cx.execute("SELECT proposed FROM reviews").fetchone()[0])
        ids = codebooks.frameworks.get("cb", ben.ws).meta["ids"]
        assert {k: got[k] for k in ("code", "relevance", "direction", "source")} == {
            "code": "K2", "relevance": "main", "direction": "not_stated", "source": "person"}
        assert len(got["about"]) == 2 and got["about"][1] == ids["K2"]
        with ben.ws.connect() as cx:
            cx.execute("UPDATE reviews SET proposed=?", (json.dumps({k: v for k, v in got.items() if k != "about"}),))
    assert _shows(ben) == {}
    _back(ben, "K1")
    assert _shows(ben) == {}     # (it went with the label)
    assert choices.about_codes(json.dumps({"about": "damaged"}), {"u": ""}) == {"of": None, "about": None}
