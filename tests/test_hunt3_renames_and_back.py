"""What a rename, a merge or its undoing leaves in every copy, each copy held against what must be there and not only against the
others: the codes of the codebook, what counts, and nothing under a code nobody gave. The random programs are in
test_hunt3_renames_random.py."""
from __future__ import annotations

import json

import pytest
from owner_more_helpers import join_zip
from test_hunt1_merge import abc  # noqa: F401  (fixture)
from test_hunt3_renames import (_answer, _book, _change, _code, _counted, _decide, _label, _names, _offered, _passages, _reviews,
                                _rows, give)  # noqa: F401  (`give`: a fixture)
from test_shared_folder import shared_dir  # noqa: F401  (fixture)

from enlens_claims import bundle, claimcheck, codebooks, history, profile
from enlens_claims.llm import BaselineBackend

THREE = ("K1", "K2", "K3")


def _back(p, name: str, reworded: bool = False) -> None:
    """*Bring it back*, of a code merged away."""
    with p:
        uid = next(u for u, v in codebooks.frameworks.get("cb", p.ws).meta["removed"].items() if v["code"] == name)
        st = codebooks.state_of(p.ws, "cb")
        c = {**_code(name), "uid": uid, **({"description": "in other words"} if reworded else {})}
        codebooks.save(p.ws, "cb", {**st, "codes": st["codes"] + [c]})


def _restore_with(p, name: str) -> None:
    """The latest version of the codebook that had the code `name`, restored."""
    with p:
        v = next(v["version_id"] for v in codebooks._versions(p.ws, "cb")
                 if name in {c["code"] for c in codebooks._load_version(p.ws, "cb", v["version_id"])[1]["codes"]})
        history.restore(p.ws, "codebook", "cb", v)


def _at(p, i: int) -> str:
    return _passages(p)[i]


def _question(p) -> list[tuple]:
    with p:
        return [(o["labels"], [(e["op"], e["from"], e["to"]) for e in o["events"]]) for o in codebooks.offers(p.ws)]


# ---- a merge that is undone ------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("how", ["restored", "brought back", "reworded"])
@pytest.mark.parametrize("maker_merges", [True])
def test_an_undone_merge_gives_the_code_and_its_labels_back_in_every_copy(abc, give, maker_merges, how):  # noqa: F811
    """Anna made the codebook. She, or Ben, merges K2 into K3; the other has a label of K2 and takes the merge, then its undoing."""
    anna, ben, _carol = abc
    _book(anna, ben, codes=THREE)
    one, other = (anna, ben) if maker_merges else (ben, anna)
    _label(other, "K2")
    give(other, one)
    _change(one, merge=("K2", "K3"))
    give(one, other)
    if _offered(other):
        _answer(other, True)
    assert _counted(other) == _counted(one) == [(_at(one, 0), "K3")]
    if how == "restored":
        _restore_with(one, "K2")
    else:
        _back(one, "K2", reworded=how == "reworded")
    for a, b in ((one, other), (other, one), (one, other)):
        give(a, b)
        assert _offered(b) == []
        for p in (one, other):
            assert _names(p) == set(THREE)
            assert (_rows(p), _counted(p)) == ([("K2", "x")], [(_at(p, 0), "K2")])


def test_two_codes_of_one_name_merged_into_the_same_one_each_get_their_label_back(abc):  # noqa: F811
    """K2 is merged into K3; a new K2 is made, given on the same passage, and merged into K3 as well: two labels, not one that met
    itself. The later code comes back with its own."""
    anna, _ben, _carol = abc
    _book(anna, codes=THREE)
    _label(anna, "K2", "first")
    _change(anna, merge=("K2", "K3"))
    _change(anna, new=["K2"])
    _label(anna, "K2", "second")
    _change(anna, merge=("K2", "K3"))
    assert _rows(anna) == [("K2", "second"), ("K3", "first")]
    _restore_with(anna, "K2")
    assert [c for _p, c in _counted(anna)] == ["K2", "K3"]


# ---- only the labels a change is about -------------------------------------------------------------------------------------------
def test_following_takes_no_label_along_that_was_right_already(abc):  # noqa: F811
    """Ben turns three names round, then renames K1. Carol's label has come in under its new name when Anna follows: it stays where it
    is, and no code gets a passage nobody gave it."""
    anna, ben, carol = abc
    _book(anna, ben, carol, codes=THREE)
    _label(anna, "K2", "Anna's")
    _label(carol, "K3", "Carol's")
    _change(ben, {"K1": "K2", "K2": "K3", "K3": "K1"})
    anna.bring_in(ben.send())
    ben.bring_in(carol.send())
    anna.bring_in(ben.send())
    _change(ben, {"K1": "K5"})
    anna.bring_in(ben.send())
    if _offered(anna):
        _answer(anna, True)
    ben.bring_in(anna.send())
    for p in (anna, ben):
        assert _rows(p) == [("K3", "Anna's"), ("K5", "Carol's")]
        assert _counted(p) == [(_at(p, 0), "K3"), (_at(p, 0), "K5")]


def test_a_code_swapped_and_then_merged_leaves_no_label_under_a_made_up_name(abc):  # noqa: F811
    anna, ben, carol = abc
    _book(anna, ben, carol, codes=THREE)
    _label(anna, "K1", "Anna's")
    _label(carol, "K2", "Carol's")
    carol.bring_in(anna.send())
    _change(ben, {"K1": "K3", "K3": "K1"})
    carol.bring_in(ben.send())
    if _offered(carol):
        _answer(carol, True)
    _change(ben, merge=("K3", "K2"))
    carol.bring_in(ben.send())
    if _offered(carol):
        _answer(carol, True)
    anna.bring_in(carol.send())
    if _offered(anna):
        _answer(anna, True)
    with anna:
        waiting = [x["code"] for x in codebooks.removed_codes(anna.ws, "cb")]
    assert set(waiting) <= {"K3"} and not [c for c, _n in _rows(anna) if c.startswith("~")]
    assert _counted(anna) == [(_at(anna, 0), "K2")]


def test_a_merge_that_follows_a_blocked_swap_sends_the_label_to_the_merged_codes_own_name(abc):  # noqa: F811
    """One list followed at once: a swap whose second half finds its place taken, then a merge that finds its place taken too."""
    anna, _ben, _carol = abc
    _book(anna, codes=THREE)
    first = _label(anna, "K1", "waits")
    _label(anna, "K2", "stays")
    events = [{"op": "rename", "id": "e1", "at": "2030-01-01", "from": "K1", "to": "~a", "uid": "a"},
              {"op": "rename", "id": "e2", "at": "2030-01-01", "from": "~a", "to": "K3", "uid": "a"},
              {"op": "merge", "id": "e3", "at": "2030-01-02", "from": "K3", "to": "K2", "uid": "a", "into_uid": "b"}]
    with anna, anna.ws.connect() as cx:
        cx.execute("INSERT INTO labels(label_id, passage_id, doc_id, framework, code, relevance, source, reason, created_at, merged_from) "
                   "SELECT ?, passage_id, doc_id, framework, 'K3', relevance, source, reason, created_at, 'K3' FROM labels WHERE label_id=?",
                   (profile.label_id("cb", _at(anna, 0), "K3", "person"), first))
        codebooks._go(cx, "cb", events, set(), {"K2": "b", "K3": "a", "K1": "c"}, moving=False, starts={first: "e1"})
    assert _rows(anna) == [("K2", "stays"), ("K3", "waits")]
