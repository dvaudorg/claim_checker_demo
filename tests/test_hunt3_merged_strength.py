"""Two codes become one. Rejecting one of them takes nothing away that was given for the other, in any copy; of one person's own words for both the
stronger counts, and what they say on the merged label stands for both, also where it is the weaker."""
from __future__ import annotations

import pytest
from test_hunt1_merge import abc  # noqa: F401  (fixture)
from test_hunt3_merged_old_labels import TWO, _counts, _forget_names
from test_hunt3_merged_words import _back, _exchange, _mixed, _reject, _shows, clock  # noqa: F401  (`clock`: a fixture for every test)
from test_hunt3_renames import _book, _change, _label, _made, give  # noqa: F401
from test_shared_folder import shared_dir  # noqa: F401  (fixture)

from enlens_claims import codebooks, profile

BOTH_WAYS = pytest.mark.parametrize("into", TWO)


def _other(code: str) -> str:
    return "K2" if code == "K1" else "K1"


def _ais(people, *codes: str, source: str = "model") -> None:
    for p in people:
        for code in codes:
            _made(p, code, source, at="2026-01-01T00:00:00+00:00")


def _shown(p, code: str) -> str:
    """The label that the page shows for a code."""
    with p:
        return next(r["label_id"] for r in profile.effective(p.ws, "cb") if r["code"] == code)


def _say(p, code: str, what: str, **more) -> None:
    lid = _shown(p, code)
    with p:
        profile.set_label(p.ws, lid, what, **more)


# ---- rejecting one code ------------------------------------------------------------------------------------------------------------
@BOTH_WAYS
@pytest.mark.parametrize("source", ["model", "keywords"])
@pytest.mark.parametrize("rejected", TWO)
@pytest.mark.parametrize("when", ["before the merge", "meanwhile"])
def test_the_ais_other_label_counts(abc, give, into, source, rejected, when):  # noqa: F811
    """Ben rejects the AI's label of one code, before Anna merges the two or without knowing that she did."""
    anna, ben, _carol = abc
    _book(*abc, codes=TWO)
    _ais(abc, *TWO, source=source)
    if when == "meanwhile":
        _change(anna, merge=(_other(into), into))
    _say(ben, rejected, "reject")
    if when != "meanwhile":
        _exchange(give, abc)
        _change(anna, merge=(_other(into), into))
    _exchange(give, abc)
    assert [_counts(p) for p in abc] == [{into: "main"}] * 3
    _back(anna, _other(into))
    _exchange(give, abc)
    assert [_counts(p) for p in abc] == [{_other(rejected): "main"}] * 3


@BOTH_WAYS
@pytest.mark.parametrize("rejected", TWO)
@pytest.mark.parametrize("when", ["before the merge", "after it"])
def test_an_agreement_with_the_other_label_stands(abc, give, into, rejected, when):  # noqa: F811
    """Carol agreed with the AI's label of one code. Ben's "reject" of the other comes before the merge, or after it: they differ either way."""
    anna, ben, carol = abc
    _book(*abc, codes=TWO)
    _ais(abc, *TWO)
    _say(carol, _other(rejected), "accept")
    _exchange(give, abc)
    if when == "after it":
        _change(anna, merge=(_other(into), into))
        _say(ben, rejected, "reject")
    else:
        _say(ben, rejected, "reject")
        _exchange(give, abc)
        _change(anna, merge=(_other(into), into))
    _exchange(give, abc)
    assert [_counts(p) for p in abc] == [{into: "main"}] * 3
    with carol:
        assert [(r["decision"], r["decided_by"]) for r in profile.effective(carol.ws, "cb") if r["code"] == into] == [("accept", carol.id)]
    assert [_mixed(p) for p in abc] == [[into] if rejected == into else []] * 3


@BOTH_WAYS
@pytest.mark.parametrize("source", ["model", "keywords"])
def test_rejecting_a_colleagues_own_label_leaves_the_ais_of_the_other_code(abc, give, into, source):  # noqa: F811
    anna, ben, _carol = abc
    _book(*abc, codes=TWO)
    _ais(abc, "K2", source=source)
    _label(anna, "K1", "hers", "mentioned")
    _exchange(give, abc)
    _say(ben, "K1", "reject")
    _exchange(give, abc)
    assert _counts(ben) == {"K2": "main"}
    _change(anna, merge=(_other(into), into))
    _exchange(give, abc)
    assert _counts(anna) == {into: "mentioned"}      # (her own word)
    assert _counts(ben) == {into: "main"} and set(_counts(abc[2])) == {into}


@BOTH_WAYS
def test_a_reject_of_the_merged_label_takes_both_away(abc, give, into):  # noqa: F811
    """Also where the label it shows is the one that waited, and undoing the merge gives the other one back."""
    anna, *_rest = abc
    _book(*abc, codes=TWO)
    _ais(abc, *TWO)
    _say(anna, into, "reject")
    _change(anna, merge=(_other(into), into))
    assert _counts(anna) == {into: "main"}
    _say(anna, into, "reject")
    _exchange(give, abc)
    assert [_counts(p) for p in abc] == [{}] * 3
    with anna:
        lid = anna.ws.scalar("SELECT item_id FROM reviews ORDER BY decided_at DESC")
        profile.set_label(anna.ws, lid, "clear")
    assert _counts(anna) == {into: "main"}


# ---- the stronger of one's own words ---------------------------------------------------------------------------------------------------
@BOTH_WAYS
@pytest.mark.parametrize("first, second, counts", [("main", "mentioned", "K1"), ("mentioned", "main", "K2"), ("main", "main", "K2"),
                                                   ("mentioned", "mentioned", "K2")])
def test_the_stronger_of_ones_own_words_counts_with_its_note(abc, give, into, first, second, counts):  # noqa: F811
    anna, ben, _carol = abc
    _book(*abc, codes=TWO)
    _label(anna, "K1", "why K1", first)
    _label(anna, "K2", "why K2", second)
    _exchange(give, abc)
    _change(ben, merge=(_other(into), into))
    _exchange(give, abc, 3)
    want = {"K1": first, "K2": second}
    for p in abc:
        assert _shows(p) == {into: (want[counts], f"why {counts}")} and _counts(p) == {into: want[counts]} and _mixed(p) == []
    _back(ben, _other(into))
    _exchange(give, abc, 3)
    for p in abc:
        assert _shows(p) == {code: (want[code], f"why {code}") for code in TWO}


@BOTH_WAYS
@pytest.mark.parametrize("how", ["change", "label"])
@pytest.mark.parametrize("old", [False, True], ids=["named", "from before names"])
def test_a_weaker_word_on_the_merged_label_stands_for_both(abc, give, into, how, old):  # noqa: F811
    anna, ben, _carol = abc
    _book(*abc, codes=TWO)
    _label(anna, "K1", "why K1", "main")
    _label(anna, "K2", "why K2", "main")
    if old:
        _forget_names(anna)
    _change(anna, merge=(_other(into), into))
    if how == "change":
        _say(anna, into, "change", relevance="mentioned")
    else:
        _label(anna, into, "less", "mentioned")
    assert _counts(anna) == {into: "mentioned"}
    with anna:      # (a save that has nothing to do with it)
        st = codebooks.state_of(anna.ws, "cb")
        codebooks.save(anna.ws, "cb", {**st, "codes": [{**c, "keywords": "a word"} for c in st["codes"]]})
    _exchange(give, abc, 3)
    assert [_counts(p) for p in abc] == [{into: "mentioned"}] * 3 and [_mixed(p) for p in abc] == [[]] * 3
    _back(ben, _other(into))
    _exchange(give, abc, 3)
    assert [_counts(p) for p in abc] == [{into: "mentioned", _other(into): "main"}] * 3


@BOTH_WAYS
def test_who_did_not_know_of_the_merge_did_not_speak_of_both(abc, give, into):  # noqa: F811
    """Anna says something weaker of one code after Ben merged the two, of which she has not heard: the stronger counts."""
    anna, ben, _carol = abc
    _book(*abc, codes=TWO)
    _label(anna, _other(into), "why", "main")
    _exchange(give, abc)
    _change(ben, merge=(_other(into), into))
    _label(anna, into, "less", "mentioned")
    _exchange(give, abc, 3)
    assert [_counts(p) for p in abc] == [{into: "main"}] * 3 and [_mixed(p) for p in abc] == [[]] * 3


@BOTH_WAYS
def test_agreeing_with_the_ais_label_of_one_code_is_a_word_too(abc, give, into):  # noqa: F811
    """Anna agrees that K1 is the main topic, and gives K2 by hand as mentioned."""
    anna, *_rest = abc
    _book(*abc, codes=TWO)
    _ais(abc, "K1")
    _say(anna, "K1", "accept")
    _label(anna, "K2", "by hand", "mentioned")
    _change(anna, merge=(_other(into), into))
    _exchange(give, abc)
    assert [_counts(p) for p in abc] == [{into: "main"}] * 3
    _say(anna, into, "change", relevance="mentioned")
    _exchange(give, abc)
    assert [_counts(p) for p in abc] == [{into: "mentioned"}] * 3


@BOTH_WAYS
def test_what_an_older_version_said_after_a_merge_was_of_the_merged_label(abc, into):  # noqa: F811
    """A version before names merged the codes; then the label was given again as weaker, or the AI's label rejected."""
    anna, *_rest = abc
    _book(anna, codes=TWO)
    _label(anna, _other(into), "first", "main")
    _label(anna, into, "second", "main")
    _change(anna, merge=(_other(into), into))
    _label(anna, into, "less", "mentioned")
    _forget_names(anna)
    assert _counts(anna) == {into: "mentioned"}


@BOTH_WAYS
def test_the_ais_merged_label_rejected_with_an_older_version(abc, into):  # noqa: F811
    anna, *_rest = abc
    _book(anna, codes=TWO)
    _ais([anna], *TWO)
    _change(anna, merge=(_other(into), into))
    _say(anna, into, "reject")
    _forget_names(anna)
    assert _counts(anna) == {}


def test_agreeing_later_with_the_stronger_one_is_a_new_word(abc, give):  # noqa: F811
    """The weaker word on the merged label stood for K1 as well, until she agreed with K1 again while the two were apart."""
    anna, _ben, _carol = abc
    _book(*abc, codes=TWO)
    _label(anna, "K1")
    _change(anna, merge=("K1", "K2"))
    _label(anna, "K2", relevance="mentioned")
    assert _counts(anna) == {"K2": "mentioned"}
    _back(anna, "K1")
    _say(anna, "K1", "accept")
    _change(anna, merge=("K1", "K2"))
    _exchange(give, abc)
    assert [_counts(p) for p in abc] == [{"K2": "main"}] * 3


@BOTH_WAYS
def test_an_agreement_counts_with_the_quote_and_note_it_was_about(abc, give, into):  # noqa: F811
    """Anna chose K1 herself as mentioned, and agreed with Ben's K2, which is stronger: it counts with his note."""
    anna, ben, carol = abc
    _book(*abc, codes=TWO)
    _label(anna, "K1", "Anna's own", relevance="mentioned")
    _label(ben, "K2", "Ben's")
    _exchange(give, abc)
    _say(anna, "K2", "accept")
    _exchange(give, abc)
    _change(anna, merge=(_other(into), into))
    _exchange(give, abc)
    for p in abc:
        with p:
            assert [(r["relevance"], r["reason"]) for r in profile.effective(p.ws, "cb")] == [("main", "Ben's")]
    _back(anna, _other(into))
    with anna:
        assert {r["code"]: (r["relevance"], r["reason"]) for r in profile.effective(anna.ws, "cb")} == {
            "K1": ("mentioned", "Anna's own"), "K2": ("main", "Ben's")}
