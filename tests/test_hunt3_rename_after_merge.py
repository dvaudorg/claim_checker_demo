"""A merged code is renamed, and the label of the AI's or the keywords' that has its place waits for a colleague's answer: the place stays its own. No label of
another code takes it meanwhile, so the passage keeps the code in every copy, whatever is answered, and undoing the merge gives each code its own label back."""
from __future__ import annotations

import pytest
from test_hunt1_merge import abc  # noqa: F401  (fixture)
from test_hunt3_merged_words import _back, _exchange, clock  # noqa: F401  (fixture)
from test_hunt3_renames import _answer, _book, _change, _label, _made, _names, _offered, _passages, give  # noqa: F401  (fixture)
from test_shared_folder import shared_dir  # noqa: F401  (fixture)

from enlens_claims import codebooks, profile

READ = "2026-01-01T00:00:00+00:00"


def _rename(p, old: str, new: str) -> None:
    with p:
        st = codebooks.state_of(p.ws, "cb")
        codebooks.save(p.ws, "cb", {**st, "codes": [{**c, "code": new if c["code"] == old else c["code"]} for c in st["codes"]]})


def _say(p, code: str, what: str, source: str) -> None:
    with p:
        profile.set_label(p.ws, profile.label_id("cb", _passages(p)[0], code, source), what, **({"relevance": "mentioned"} if what == "change" else {}))


def _counts(p) -> dict[str, str]:
    """{code: relevance} of the codebook's codes that count on the one passage."""
    have = _names(p)
    with p:
        return {r["code"]: r["relevance"] for r in profile.effective(p.ws, "cb") if r["code"] in have}


def _given(people, source: str, codes=("K1", "K2")) -> None:
    _book(*people, codes=("K1", "K2", "K3"))
    for p in people:
        for code in codes:
            _made(p, code, source, at=READ)


BY = pytest.mark.parametrize("source", ["model", "keywords"])


@BY
@pytest.mark.parametrize("said", [None, "accept", "change"])
@pytest.mark.parametrize("together", [False, True], ids=["after an exchange", "in one go"])
def test_the_renamed_code_stays_on_the_passage(abc, give, source, said, together):  # noqa: F811
    _given(abc, source)
    anna, ben, carol = abc
    if said:
        _say(ben, "K1", said, source)
    _exchange(give, abc, 2)
    _change(anna, merge=("K2", "K1"))
    if not together:
        _exchange(give, abc, 2)
    _rename(anna if together else ben, "K1", "Kx")
    _exchange(give, abc)
    says = "mentioned" if said == "change" else "main"
    assert [_counts(p) for p in abc] == [{"Kx": says}] * 3
    _back(carol, "K2")
    _exchange(give, abc)
    assert [_counts(p) for p in abc] == [{"Kx": says, "K2": "main"}] * 3


@BY
def test_a_merge_made_while_the_rename_waits(abc, give, source):  # noqa: F811
    """Anna is asked about Ben's rename and merges into the code before she answers."""
    anna, ben, _carol = abc
    _given((anna, ben), source)
    _rename(ben, "K1", "Kx")
    give(ben, anna)
    assert _offered(anna)
    _change(anna, merge=("K2", "Kx"))
    _exchange(give, (anna, ben))
    assert [_counts(p) for p in (anna, ben)] == [{"Kx": "main"}] * 2
    _back(ben, "K2")
    _exchange(give, (anna, ben))
    assert [_counts(p) for p in (anna, ben)] == [{"Kx": "main", "K2": "main"}] * 2


@BY
def test_who_keeps_the_old_name_changes_nothing_for_the_others(abc, give, source):  # noqa: F811
    anna, ben, _carol = abc
    _given((anna, ben), source)
    _change(anna, merge=("K2", "K1"))
    _exchange(give, (anna, ben), 2)
    _say(ben, "K1", "change", source)
    _rename(ben, "K1", "Kx")
    give(ben, anna)
    _answer(anna, False)
    for _ in range(2):
        give(anna, ben)
        give(ben, anna)
    assert _counts(ben) == {"Kx": "mentioned"}
    _back(ben, "K2")
    give(anna, ben)
    assert _counts(ben) == {"Kx": "mentioned", "K2": "main"}


@BY
@pytest.mark.parametrize("said", [False, True])
def test_a_merge_undone_while_the_rename_waits(abc, give, source, said):  # noqa: F811
    """The one label of the passage came from the code merged away, which is back before the rename is answered: it goes there, not to the renamed code."""
    anna, ben, _carol = abc
    _given((anna, ben), source, codes=("K1",))
    _exchange(give, (anna, ben), 1)
    _change(anna, merge=("K1", "K2"))
    _exchange(give, (anna, ben), 1)
    if said:
        _say(anna, "K2", "accept", source)
        give(anna, ben)
    _rename(ben, "K2", "Kx")
    give(ben, anna)
    assert _offered(anna)
    _back(ben, "K1")
    _exchange(give, (anna, ben))
    assert [_counts(p) for p in (anna, ben)] == [{"K1": "main"}] * 2


@BY
@pytest.mark.parametrize("codes", [("K3",), ("K1", "K3"), ("K1", "K2", "K3")], ids="+".join)
@pytest.mark.parametrize("first, then", [("K3", "K2"), ("K2", "K3")])
def test_a_code_merged_on_with_another_gets_its_label_back(abc, source, codes, first, then):  # noqa: F811
    """K3 into K2 into K1: whichever is given back first, each code has the label it was given."""
    anna = abc[0]
    _given((anna,), source, codes)
    _change(anna, merge=("K3", "K2"))
    _change(anna, merge=("K2", "K1"))
    _back(anna, first)
    _back(anna, then)
    assert sorted(_counts(anna)) == list(codes)


def test_a_code_merged_anew_does_not_come_back_with_the_one_it_was_in(abc):  # noqa: F811
    anna = abc[0]
    _given((anna,), "model", ("K3",))
    _change(anna, merge=("K3", "K2"))
    _change(anna, merge=("K2", "K1"))
    _back(anna, "K3")
    _change(anna, merge=("K3", "K1"))
    _back(anna, "K2")
    assert _counts(anna) == {"K1": "main"}
    _back(anna, "K3")
    assert _counts(anna) == {"K3": "main"}


@BY
@pytest.mark.parametrize("codes", [("K1", "K3"), ("K1", "K2", "K3")], ids="+".join)
@pytest.mark.parametrize("back", ["K2", "K3"])
def test_a_decision_goes_along_a_chain_of_merges_as_said_of_its_own_code(abc, source, codes, back):  # noqa: F811
    """K3 into K2 into K1. Agreeing with the AI's K3 is of K3, not of K2 on the way: it goes back with K3, and K1 is rejected again."""
    anna = abc[0]
    _given((anna,), source, codes)
    _say(anna, "K1", "reject", source)
    _say(anna, "K3", "accept", source)
    _change(anna, merge=("K3", "K2"))
    _change(anna, merge=("K2", "K1"))
    assert _counts(anna) == {"K1": "main"}
    _back(anna, back)
    assert _counts(anna) == {back: "main", **({"K1": "main"} if back == "K3" and "K2" in codes else {})}     # (then the AI's K2 still counts for K1)


@BY
@pytest.mark.parametrize("codes", [("K1", "K3"), ("K1", "K2", "K3")], ids="+".join)
@pytest.mark.parametrize("by_hand", [False, True])
def test_a_later_word_stands_over_a_decision_that_went_along(abc, source, codes, by_hand):  # noqa: F811
    """What is said of the code in the middle is Anna's word for both, however weak, also after the next merge."""
    anna = abc[0]
    _given((anna,), source, codes)
    _say(anna, "K3", "accept", source)
    _change(anna, merge=("K3", "K2"))
    if by_hand:
        _label(anna, "K2", relevance="mentioned")
    else:
        _say(anna, "K2", "change", source)
    _change(anna, merge=("K2", "K1"))
    assert _counts(anna) == {"K1": "mentioned"}


@BY
def test_of_two_words_in_a_chain_the_stronger_counts(abc, source):  # noqa: F811
    anna = abc[0]
    _given((anna,), source, ("K1", "K3"))
    _say(anna, "K3", "accept", source)
    _label(anna, "K2", relevance="mentioned")
    _change(anna, merge=("K3", "K2"))
    _change(anna, merge=("K2", "K1"))
    assert _counts(anna) == {"K1": "main"}


@BY
def test_a_decision_a_merge_brought_to_a_label_does_not_go_back_with_it(abc, source):  # noqa: F811
    """K2 and K3 into K1, which has no label of its own. Agreeing with K3 is not said of K2, whose label has the place meanwhile."""
    anna = abc[0]
    _given((anna,), source, ("K2", "K3"))
    _say(anna, "K2", "reject", source)
    _say(anna, "K3", "accept", source)
    _change(anna, merge=("K2", "K1"))
    _change(anna, merge=("K3", "K1"))
    assert _counts(anna) == {"K1": "main"}
    _back(anna, "K2")
    assert _counts(anna) == {"K1": "main"}
    _back(anna, "K3")
    assert _counts(anna) == {"K3": "main"}
