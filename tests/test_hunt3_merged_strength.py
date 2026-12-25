"""Two codes become one. Rejecting one of them takes nothing away that was given for the other, in any copy; of one person's own words for both the
stronger counts, and what they say on the merged label stands for both, also where it is the weaker."""
from __future__ import annotations

import itertools

import pytest
import test_hunt3_merged_words as merged_words
from test_authorship import _same_as_row
from test_hunt1_merge import abc  # noqa: F401  (fixture)
from test_hunt3_merge_rule import _many, _pages
from test_hunt3_merged_old_labels import TWO, _counts, _forget_names
from test_hunt3_merged_words import _back, _mixed, _reject, _shows, clock  # noqa: F401  (`clock`: a fixture for every test)
from test_hunt3_renames import _book, _change, _label, _made, _passages, give  # noqa: F401
from test_shared_folder import shared_dir  # noqa: F401  (fixture)

from enlens_claims import codebooks, profile

BOTH_WAYS = pytest.mark.parametrize("into", TWO)


def _exchange(give, people) -> None:  # noqa: F811
    """Everybody takes everybody's file, once."""
    merged_words._exchange(give, people, 1)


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
    """Carol agreed with the AI's label of one code. Ben's "reject" of the other comes before the merge, or after it: he said nothing against
    her code, so they do not differ."""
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
    assert [_mixed(p) for p in abc] == [[]] * 3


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
    _exchange(give, abc)
    want = {"K1": first, "K2": second}
    for p in abc:
        assert _shows(p) == {into: (want[counts], f"why {counts}")} and _counts(p) == {into: want[counts]} and _mixed(p) == []
    _back(ben, _other(into))
    _exchange(give, abc)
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
    _exchange(give, abc)
    assert [_counts(p) for p in abc] == [{into: "mentioned"}] * 3 and [_mixed(p) for p in abc] == [[]] * 3
    _back(ben, _other(into))
    _exchange(give, abc)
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
    _exchange(give, abc)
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


# ---- what is pressed on the merged label ---------------------------------------------------------------------------------------------
@BOTH_WAYS
@pytest.mark.parametrize("before", ["agreed with a colleague's", "agreed with the AI's", "changed the AI's", "on another computer", "agreed with their own from before"])
def test_a_weaker_choice_stands_for_whatever_was_said_before(abc, give, into, before):  # noqa: F811
    """Anna said *main topic* of K2, in one way or another. The codes are merged, and she says *mentioned*: at once, after a save that
    changes no label, and after an exchange."""
    anna, ben, carol = abc
    _book(*abc, codes=TWO)
    by = carol if before == "on another computer" else anna
    if by is carol:
        for p in abc:
            _same_as_row(p.ws, carol.id, anna.id)
    if "AI" in before:
        _ais(abc, "K2")
    else:
        _label(by if "their own" in before or by is carol else ben, "K2")
    if "from before" in before:
        _forget_names(anna)
        _say(anna, "K2", "accept")
        with anna, anna.ws.connect() as cx:
            cx.execute("UPDATE reviews SET proposed=json_remove(proposed, '$.about')")
    _exchange(give, abc)
    if before.startswith("agreed with") and "their own" not in before:
        _say(anna, "K2", "accept")
    elif before == "changed the AI's":
        _say(anna, "K2", "change", relevance="main")
    _exchange(give, abc)
    _change(ben, merge=(_other(into), into))
    _exchange(give, abc)
    assert _counts(anna) == {into: "main"}
    if before == "agreed with the AI's":
        _label(anna, into, "by hand", relevance="mentioned")
    else:
        _say(anna, into, "change", relevance="mentioned")
    assert _counts(anna) == {into: "mentioned"}
    with anna:
        st = codebooks.state_of(anna.ws, "cb")
        codebooks.save(anna.ws, "cb", {**st, "codes": [{**c, "keywords": "a word"} for c in st["codes"]]})
    assert _counts(anna) == {into: "mentioned"}
    _exchange(give, abc)
    assert [_counts(p) for p in (anna, by)] == [{into: "mentioned"}] * 2


@BOTH_WAYS
def test_a_change_of_the_ais_merged_label_counts_at_once(abc, give, into):  # noqa: F811
    """Anna changed the AI's K1 and agreed with its K2. Carol changes the merged one."""
    anna, _ben, carol = abc
    _book(*abc, codes=TWO)
    _ais(abc, *TWO)
    _say(anna, "K1", "change", relevance="mentioned")
    _say(anna, "K2", "accept")
    _exchange(give, abc)
    _change(anna, merge=(_other(into), into))
    _exchange(give, abc)
    assert [_counts(p) for p in abc] == [{into: "main"}] * 3
    _say(carol, into, "change", relevance="mentioned")
    assert _counts(carol) == {into: "mentioned"}
    assert _mixed(carol) == [into]


@BOTH_WAYS
@pytest.mark.parametrize("source", ["model", "keywords"])
@pytest.mark.parametrize("who", ["a colleague", "their maker"])
def test_one_reject_takes_the_merged_label_away(abc, give, into, source, who):  # noqa: F811
    """The AI or the keywords gave K1, and Anna K2 by hand. With the merge undone each code has what was given for it."""
    anna, ben, _carol = abc
    _book(*abc, codes=TWO)
    _ais(abc, "K1", source=source)
    _label(anna, "K2")
    _exchange(give, abc)
    _change(anna, merge=(_other(into), into))
    _exchange(give, abc)
    by = anna if who == "their maker" else ben
    _say(by, into, "reject")
    assert _counts(by) == {}
    _exchange(give, abc)
    assert [_counts(p) for p in abc] == [{} if p is by or by is anna or p is not anna else {into: "main"} for p in abc]
    _back(by, _other(into))
    _exchange(give, abc)
    assert _counts(by) == {"K1": "main"}


@BOTH_WAYS
def test_ones_own_labels_of_both_codes_are_taken_back_first(abc, give, into):  # noqa: F811
    """As with one code: where only Anna gave anything, she takes it back, and Ben's later choice counts for her as well."""
    anna, ben, _carol = abc
    _book(*abc, codes=TWO)
    _label(anna, "K1")
    _label(anna, "K2")
    _change(anna, merge=(_other(into), into))
    _exchange(give, abc)
    _say(anna, into, "reject")
    assert _counts(anna) == {}
    _exchange(give, abc)
    _label(ben, into, relevance="mentioned")
    _exchange(give, abc)
    assert [_counts(p) for p in abc] == [{into: "mentioned"}] * 3


@BOTH_WAYS
@pytest.mark.parametrize("what", ["accept", "change"])
def test_a_decision_on_the_ais_label_counts_before_one_nobody_decided_on(abc, give, into, what):  # noqa: F811
    """The AI gave both codes. Anna decided on the one that waits."""
    anna, _ben, _carol = abc
    _book(*abc, codes=TWO)
    _ais(abc, *TWO)
    _say(anna, _other(into), what, **({"relevance": "mentioned"} if what == "change" else {}))
    _exchange(give, abc)
    _change(anna, merge=(_other(into), into))
    _exchange(give, abc)
    assert [_counts(p) for p in abc] == [{into: "mentioned" if what == "change" else "main"}] * 3


@BOTH_WAYS
def test_a_later_reject_of_a_keyword_label_goes_along_with_what_it_was_about(abc, give, into):  # noqa: F811
    """Anna changed the keywords' K2, and Ben rejected it later. K1 has a weak one, which counts for nothing."""
    anna, ben, carol = abc
    _book(*abc, codes=TWO)
    for p in abc:
        for code in TWO:
            _made(p, code, "keywords", 0.1, at="2026-01-01T00:00:00+00:00")
    with anna:
        profile.set_label(anna.ws, profile.label_id("cb", _passages(anna)[0], _other(into), "keywords"), "change", relevance="mentioned")
    _exchange(give, abc)
    _say(ben, _other(into), "reject")
    _exchange(give, abc)
    assert [_counts(p) for p in abc] == [{_other(into): "mentioned"}, {}, {}]
    _change(anna, merge=(_other(into), into))
    _exchange(give, abc)
    assert [_counts(p) for p in abc] == [{into: "mentioned"}, {}, {}]
    _back(ben, _other(into))        # (at once: Anna's copy has not heard of it)
    assert _counts(ben) == {}
    give(ben, carol)
    assert _counts(carol) == {}


def test_who_took_their_own_label_from_before_back_said_nothing(abc, give):  # noqa: F811
    """Without a merge: Anna takes her own label away, and Ben agrees with the AI's, then gives the code by hand."""
    anna, ben, _carol = abc
    _book(*abc, codes=TWO)
    _ais(abc, "K1")
    _label(anna, "K1")
    _forget_names(anna)
    _reject(anna, "K1")
    _exchange(give, abc)
    _say(ben, "K1", "accept")
    _exchange(give, abc)
    assert [(_counts(p), _mixed(p)) for p in abc] == [({"K1": "main"}, [])] * 3
    _label(ben, "K1", relevance="mentioned")
    _exchange(give, abc)
    assert [(_counts(p), _mixed(p)) for p in abc] == [({"K1": "mentioned"}, [])] * 3


# ---- one person, two computers -----------------------------------------------------------------------------------------------------------
@BOTH_WAYS
@pytest.mark.parametrize("weaker", TWO)
def test_the_stronger_word_counts_from_whichever_computer(abc, give, into, weaker):  # noqa: F811
    """Anna gave K1 on one computer and K2 on the other. They are one person's words, so nothing is *Mixed*."""
    anna, _ben, carol = abc
    _book(*abc, codes=TWO)
    for p in abc:
        _same_as_row(p.ws, carol.id, anna.id)
    for p, code in ((anna, "K1"), (carol, "K2")):
        _label(p, code, relevance="mentioned" if code == weaker else "main")
    _exchange(give, abc)
    _change(anna, merge=(_other(into), into))
    _exchange(give, abc)
    assert [(_counts(p), _mixed(p)) for p in abc] == [({into: "main"}, [])] * 3
    _back(anna, _other(into))
    _exchange(give, abc)
    assert [_counts(p) for p in abc] == [{"K1": "main", "K2": "main", weaker: "mentioned"}] * 3


@BOTH_WAYS
@pytest.mark.parametrize("what", ["accept", "reject"])
def test_ones_own_label_from_before_stands_before_what_was_said_of_the_ais(abc, give, into, what):  # noqa: F811
    """Anna's own label of K1 is from before ENLENS kept names. On her other computer she decides on the AI's label of the same code: the merge
    changes nothing about what counts."""
    anna, _ben, carol = abc
    _book(*abc, codes=TWO)
    _ais(abc, "K1")
    for p in abc:
        _same_as_row(p.ws, carol.id, anna.id)
    _label(anna, "K1", relevance="mentioned")
    _forget_names(anna)
    _say(carol, "K1", what)
    _exchange(give, abc)
    assert _counts(anna) == {"K1": "mentioned"}
    _change(anna, merge=(_other(into), into))
    assert _counts(anna) == {into: "mentioned"}
    _back(anna, _other(into))
    assert _counts(anna) == {"K1": "mentioned"}


# ---- labels that nobody can tell whose they are, and what a "reject" of one's own says --------------------------------------------------
@BOTH_WAYS
@pytest.mark.parametrize("when", ["before the exchange", "after it"])
def test_ones_own_label_from_before_taken_back_leaves_a_colleagues(abc, give, into, when):  # noqa: F811
    """Anna and Ben both gave K2 before ENLENS kept names, and Ben takes his back. Anna's counts in every copy, hers too."""
    anna, ben, _carol = abc
    _book(*abc, codes=TWO)
    for p in (ben, anna):
        _label(p, "K2")
        _forget_names(p)
    if when == "after it":
        _exchange(give, abc)
    _say(ben, "K2", "reject")
    _exchange(give, abc)
    assert [(_counts(p), _mixed(p)) for p in abc] == [({"K2": "main"}, [])] * 3
    _change(anna, merge=(_other(into), into))
    _exchange(give, abc)
    assert [(_counts(p), _mixed(p)) for p in abc] == [({into: "main"}, [])] * 3


@BOTH_WAYS
def test_taking_back_the_only_label_one_saw_says_nothing_of_one_that_comes_later(abc, give, into):  # noqa: F811
    """Anna has only her own label from before of K1 when she merges, and rejects it. Ben's K2, which she has not seen, counts."""
    anna, ben, _carol = abc
    _book(*abc, codes=TWO)
    for p, code in ((anna, "K1"), (ben, "K2")):
        _label(p, code)
        _forget_names(p)
    _change(anna, merge=(_other(into), into))
    _say(anna, into, "reject")
    _exchange(give, abc)
    assert [_counts(p) for p in abc] == [{into: "main"}] * 3


@BOTH_WAYS
def test_the_keywords_label_stands_while_the_ai_is_asked_again(abc, give, into):  # noqa: F811
    """The AI and the keywords gave K1, and Anna rejected the AI's. The keywords' counts until the AI has read the passage again: with a merge too."""
    anna, _ben, _carol = abc
    _book(*abc, codes=TWO)
    for p in abc:
        _made(p, "K1", "model", at="2026-01-01T00:00:00+00:00")
        _made(p, "K1", "keywords", at="2026-01-01T00:00:00+00:00")
    _say(anna, "K1", "reject")
    _exchange(give, abc)
    assert [_counts(p) for p in abc] == [{"K1": "main"}] * 3
    _change(anna, merge=(_other(into), into))
    _exchange(give, abc)
    assert [_counts(p) for p in abc] == [{into: "main"}] * 3


@BOTH_WAYS
def test_an_agreement_is_with_the_label_that_shows(abc, give, into):  # noqa: F811
    """Ben rejected the AI's K1. Anna gives K2, and Carol K1 later. The merged label shows Ben Anna's word, so that is what he agrees with: with
    the merge undone he still says no to K1."""
    anna, ben, carol = abc
    _book(*abc, codes=TWO)
    _ais(abc, "K1")
    _say(ben, "K1", "reject")
    _label(anna, "K2")
    _change(anna, merge=(_other(into), into))
    _exchange(give, abc)
    _label(carol, into, relevance="main")
    _exchange(give, abc)
    _say(ben, into, "accept")
    _back(ben, _other(into))
    assert _counts(ben) == {"K2": "main"}


@BOTH_WAYS
def test_a_no_said_against_a_label_by_hand_is_of_the_keywords_too(abc, give, into):  # noqa: F811
    """Anna gave K2 by hand, and Ben rejected the AI's K2 later, so it does not count for Carol: nor does the keywords' label, with a merge as without."""
    anna, ben, carol = abc
    _book(*abc, codes=TWO)
    for source in ("model", "keywords"):
        _ais(abc, "K2", source=source)
    _label(anna, "K2", relevance="mentioned")
    with ben:
        profile.set_label(ben.ws, profile.label_id("cb", _passages(ben)[0], "K2", "model"), "reject")
    _exchange(give, abc)
    assert _counts(carol) == {}
    _change(anna, merge=(_other(into), into))
    _exchange(give, abc)
    assert _counts(carol) == {}


@BOTH_WAYS
def test_an_agreement_with_the_keywords_label_that_was_taken_back_stays_back(abc, give, into):  # noqa: F811
    """Anna agreed with the keywords' K1, the AI gave it too, and Anna rejected the keywords' label: the AI's shows, undecided, with a merge as without."""
    anna, _ben, _carol = abc
    _book(*abc, codes=TWO)
    _ais(abc, "K1", source="keywords")
    _say(anna, "K1", "accept")
    _ais(abc, "K1")
    with anna:
        profile.set_label(anna.ws, profile.label_id("cb", _passages(anna)[0], "K1", "keywords"), "reject")

    def shown(p) -> list[tuple]:
        with p:
            return [(r["source"], r["decision"]) for r in profile.effective(p.ws, "cb")]
    _exchange(give, abc)
    assert [shown(p) for p in abc] == [[("model", None)]] * 3
    _change(anna, merge=(_other(into), into))
    _exchange(give, abc)
    assert [shown(p) for p in abc] == [[("model", None)]] * 3


@BOTH_WAYS
def test_a_merge_changes_nothing_where_the_ai_and_the_keywords_gave_the_same_code(abc, give, into):  # noqa: F811
    """The AI and the keywords gave K1, and nobody K2. Anna decides twice on the two labels, or Anna and Ben once each, in every way. What counts after the
    merge is what counted before it, in every copy: also where the AI's label was rejected and the keywords' agreed with."""
    anna, ben, _carol = abc
    _book(*abc, codes=TWO)
    does = list(itertools.product(("model", "keywords"), ("accept", "change", "reject")))
    said = [((anna, x), (who, y)) for who in (anna, ben) for x in does for y in does]
    for p in abc:
        pages = _pages(p, len(said))
        with _many(p), p.ws.connect() as cx:
            cx.executemany("INSERT INTO labels(label_id, passage_id, doc_id, framework, code, relevance, direction, confidence, source, created_at) VALUES "
                           "(?,?,?,'cb','K1','main','not_stated',0.9,?,'2026-01-01T00:00:00+00:00')",
                           [(profile.label_id("cb", x, "K1", by), x, x.split(":")[0], by) for x in pages for by in ("model", "keywords")])
    for turn in (0, 1):
        for p in (anna, ben):
            with _many(p):
                for page, acts in zip(pages, said):
                    if acts[turn][0] is p:
                        by, what = acts[turn][1]
                        profile.set_label(p.ws, profile.label_id("cb", page, "K1", by), what, **({"relevance": "mentioned"} if what == "change" else {}))

    def shown(p) -> list[dict]:
        with p:
            rows = {r["passage_id"]: (r["source"], r["decision"], r["relevance"]) for r in profile.effective(p.ws, "cb")}
        return [{"said": [(who.name, *x) for who, x in acts], "shows": rows.get(page)} for page, acts in zip(pages, said)]
    _exchange(give, abc)
    before = [shown(p) for p in abc]
    assert before[0][said.index(((anna, ("keywords", "accept")), (anna, ("model", "reject"))))]["shows"] == ("keywords", "accept", "main")
    _change(anna, merge=(_other(into), into))
    _exchange(give, abc)
    for was, p in zip(before, abc):
        assert [x for x, y in zip(shown(p), was) if x != y] == []
