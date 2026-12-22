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
