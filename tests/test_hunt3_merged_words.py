"""Whose word a label shows, and whose count it is in, when codes are merged, given back, removed and renamed while several people
chose for them. What a person chose for the code merged away goes along to the other one, also where the passage has both; it is said
of the code it was chosen for again once the merge is undone. A name that labels of a removed code wait under is no other code's."""
from __future__ import annotations

import datetime as dt
import itertools

import pytest
from test_hunt1_merge import abc  # noqa: F401  (fixture)
from test_hunt3_renames import _answer, _book, _change, _code, _counted, _label, _names, _offered, _passages, _rows, give  # noqa: F401
from test_shared_folder import shared_dir  # noqa: F401  (fixture)

from enlens_claims import choices, codebooks, frameworks, mixed, onecode, profile, sharing

THREE = ("K1", "K2", "K3")
ORDERS = ["".join(x) for x in itertools.permutations("abc")]


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    """Every time read is a second after the one before: of two words of a person's one is the later."""
    t = itertools.count()

    def now(*_a) -> str:
        return (dt.datetime(2026, 3, 1, tzinfo=dt.timezone.utc) + dt.timedelta(seconds=next(t))).isoformat()

    for mod, name in ((profile, "now"), (codebooks, "now"), (sharing, "_at")):
        monkeypatch.setattr(mod, name, now)


def _back(p, name: str) -> None:
    """The code removed or merged away under this name is a code again."""
    with p:
        removed = codebooks.frameworks.get("cb", p.ws).meta["removed"]
        st = codebooks.state_of(p.ws, "cb")
        uid = next(u for u, v in removed.items() if v["code"] == name)
        codebooks.save(p.ws, "cb", {**st, "codes": [*st["codes"], {**_code(name), "uid": uid}]})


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


def _mixed(p) -> list[str]:
    with p:
        return sorted(code for _passage, code in mixed.places(p.ws, "cb"))


def _said(p, code: str) -> dict[str, tuple]:
    """{person's id: (relevance, the code it was chosen for)} of the choices that stand for `code`, with those for codes merged into it."""
    with p:
        cx, one = p.ws._conn(), onecode.one_of(frameworks.get("cb", p.ws))
        lid = p.ws.scalar("SELECT label_id FROM labels WHERE code=? AND source='person'", (code,))
        at = onecode.gather(cx, one, "cb").get(lid)
        cs = at.choices if at else choices.read(cx, "cb", lid)
        said = at.reviews if at else onecode.reviews_of(cx, lid, p.id, one.keys(code))
        return {who: (c["v"][0], c.get("from") or code) for who, c in cs.items() if choices.stands(cs, said, who, lambda x: x)}


# ---- a merge meets a passage that has both codes ---------------------------------------------------------------------------------
@pytest.mark.parametrize("order", ORDERS)
@pytest.mark.parametrize("known", [False, True], ids=["merged unseen", "merged with both labels there"])
def test_each_persons_choice_counts_for_the_code_merged_into(abc, give, order, known):  # noqa: F811
    """Anna gave the passage K3, Ben gave it K1, and Carol merges K3 into K1: each has their own word in their own copy, and all see
    that the two differ, whatever the order of the files. Undoing the merge gives each code its own label back."""
    anna, ben, carol = abc
    _book(anna, ben, carol, codes=THREE)
    _label(anna, "K3", "hers", "main")
    _label(ben, "K1", "his", "mentioned")
    if known:
        _exchange(give, abc, 2)
    _change(carol, merge=("K3", "K1"))
    _exchange(give, [dict(zip("abc", abc))[x] for x in order])
    assert _shows(anna) == {"K1": ("main", "hers")}
    assert _shows(ben) == {"K1": ("mentioned", "his")}
    assert _shows(carol) == _shows(ben)     # (she said nothing herself: the later of the two)
    assert [_mixed(p) for p in abc] == [["K1"]] * 3
    assert [_said(p, "K1") for p in abc] == [{anna.id: ("main", "K3"), ben.id: ("mentioned", "K1")}] * 3
    _back(carol, "K3")
    _exchange(give, abc)
    for p in abc:
        assert _shows(p) == {"K3": ("main", "hers"), "K1": ("mentioned", "his")} and _mixed(p) == []
        assert _said(p, "K3") == {anna.id: ("main", "K3")} and _said(p, "K1") == {ben.id: ("mentioned", "K1")}


def test_of_ones_own_two_choices_the_later_stands_and_the_other_is_kept(abc, give):  # noqa: F811
    anna, ben, _carol = abc
    _book(anna, ben, codes=THREE)
    _label(anna, "K3", "the first", "main")
    _label(anna, "K1", "the second", "mentioned")
    _exchange(give, (anna, ben), 1)
    _change(ben, merge=("K3", "K1"))
    _exchange(give, (anna, ben))
    for p in (anna, ben):
        assert _shows(p) == {"K1": ("mentioned", "the second")} and _mixed(p) == []
    _back(ben, "K3")
    _exchange(give, (anna, ben))
    for p in (anna, ben):
        assert _shows(p) == {"K3": ("main", "the first"), "K1": ("mentioned", "the second")}


def test_a_label_taken_back_after_the_merge_takes_its_word_from_the_other_code(abc, give):  # noqa: F811
    """Carol, who has not heard of the merge, takes back her K3: her word goes from K1 too, where a copy had it by the merge."""
    anna, ben, carol = abc
    _book(anna, ben, carol, codes=THREE)
    _label(carol, "K3", "hers", "main")
    _label(ben, "K1", "his", "mentioned")
    _exchange(give, abc, 2)
    _change(anna, merge=("K3", "K1"))
    with carol:
        profile.set_label(carol.ws, carol.ws.scalar("SELECT label_id FROM labels WHERE code='K3'"), "reject")
    _exchange(give, abc)
    for p in abc:
        assert _shows(p) == {"K1": ("mentioned", "his")} and _mixed(p) == [] and _said(p, "K1") == {ben.id: ("mentioned", "K1")}


# ---- a person's older word -------------------------------------------------------------------------------------------------------
def test_ones_own_older_word_does_not_come_back_without_a_name(abc, give):  # noqa: F811
    """Anna merges K2 with what Carol said of it first; Carol has said something else since. In Carol's copy the older word is
    nobody's nameless one, and in the others it does not stand for her."""
    anna, ben, carol = abc
    _book(anna, ben, carol, codes=THREE)
    _label(carol, "K2", "at first", "mentioned")
    _label(ben, "K3", "his", "main")
    give(carol, anna)
    _label(carol, "K2", "now", "main")
    _change(anna, merge=("K2", "K3"))
    give(ben, carol)
    _exchange(give, abc)
    assert _shows(carol) == {"K3": ("main", "now")}
    assert _shows(ben) == {"K3": ("main", "his")}
    for p in abc:
        assert _said(p, "K3") == {carol.id: ("main", "K2"), ben.id: ("main", "K3")} and _mixed(p) == []


@pytest.mark.parametrize("ben_had_the_merge", [False, True])
def test_a_word_said_while_two_codes_were_one_stays_with_the_code_it_was_said_of(abc, give, ben_had_the_merge):  # noqa: F811
    """Anna gives K3, merges it into K2, gives K2 and undoes the merge: K3 has her first word again and K2 her second, in both copies."""
    anna, ben, _carol = abc
    _book(anna, ben, codes=THREE)
    _label(anna, "K3", "of K3", "mentioned")
    give(anna, ben)
    _change(anna, merge=("K3", "K2"))
    _label(anna, "K2", "of K2", "main")
    if ben_had_the_merge:
        give(anna, ben)
    _back(anna, "K3")
    _exchange(give, (anna, ben))
    for p in (anna, ben):
        assert _shows(p) == {"K3": ("mentioned", "of K3"), "K2": ("main", "of K2")} and _mixed(p) == []
        assert _said(p, "K3") == {anna.id: ("mentioned", "K3")} and _said(p, "K2") == {anna.id: ("main", "K2")}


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


def test_ones_own_word_under_a_new_name_is_nobody_elses_while_the_change_waits(abc, give):  # noqa: F811
    """Ben has K3 as K4, and Anna's label in it. His file brings her word under K4 while it stands under K3 in her copy, where the
    change waits for her answer: it is hers there too, and merging K4 into K1 gives K1 no word without a name."""
    anna, ben, _carol = abc
    _book(anna, ben, codes=THREE)
    _label(anna, "K3", "hers", "mentioned")
    give(anna, ben)
    _change(ben, {"K3": "K4"})
    _label(ben, "K1", "his", "main")
    give(ben, anna)
    assert _offered(anna) == [1] and _rows(anna) == [("K1", "his"), ("K3", "hers"), ("K4", "hers")]
    _change(anna, merge=("K4", "K1"))
    assert _said(anna, "K1") == {ben.id: ("main", "K1")}     # (hers follows with her answer)
    _exchange(give, (anna, ben))
    for p in (anna, ben):
        assert _said(p, "K1") == {anna.id: ("mentioned", "K4"), ben.id: ("main", "K1")} and _mixed(p) == ["K1"]
    assert _shows(anna) == {"K1": ("mentioned", "hers")} and _shows(ben) == {"K1": ("main", "his")}


def _reject(p, code: str) -> None:
    with p:
        profile.set_label(p.ws, p.ws.scalar("SELECT label_id FROM labels WHERE code=? AND source='person'", (code,)), "reject")


def test_a_word_said_again_after_taking_it_back_goes_along(abc, give):  # noqa: F811
    """Anna has Carol's label of K3 and that Carol took it back. Carol chose K3 again before it was merged into K1: that word is
    hers in Anna's copy too, whatever she took back before."""
    anna, ben, carol = abc
    _book(anna, ben, carol, codes=THREE)
    _label(carol, "K3", "the first", "mentioned")
    _reject(carol, "K3")
    give(carol, anna)
    _label(ben, "K3", "his K3", "mentioned")
    _label(ben, "K1", "his K1", "mentioned")
    give(ben, anna)
    _change(ben, merge=("K3", "K1"))
    give(ben, anna)
    if _offered(anna):
        _answer(anna, True)
    _label(carol, "K3", "again", "main")
    give(ben, carol)
    if _offered(carol):
        _answer(carol, True)
    _exchange(give, abc)
    assert [_said(p, "K1").get(carol.id) for p in abc] == [("main", "K3")] * 3
    assert _shows(carol) == {"K1": ("main", "again")}


def test_not_this_code_said_twice_reads_the_same_in_every_copy(abc, give):  # noqa: F811
    """Ben chose K2, merged into K3 since. Anna chose K3 too and rejected it twice, her own choice and then his, and then K3 goes into
    K1: she says "not this code", whether a copy still has the choice she took back or not, and it is Mixed in every copy."""
    anna, ben, carol = abc
    _book(anna, ben, carol, codes=THREE)
    _label(ben, "K2", "his", "main")
    _change(ben, merge=("K2", "K3"))
    _exchange(give, abc, 1)
    _label(anna, "K3", "hers", "main")
    _reject(anna, "K3")
    _reject(anna, "K3")
    _change(anna, merge=("K3", "K1"))
    _exchange(give, abc)
    assert [_mixed(p) for p in abc] == [["K1"]] * 3
    for p in abc:
        with p:
            lid = p.ws.scalar("SELECT label_id FROM labels WHERE code='K1' AND source='person'")
            cx = p.ws._conn()
            keys = onecode.one_of(frameworks.get("cb", p.ws)).keys("K1")
            cs, said = choices.read(cx, "cb", lid), onecode.reviews_of(cx, lid, p.id, keys)
        for have in (cs, {who: c for who, c in cs.items() if who != anna.id}):   # (with the choice she took back, and without)
            assert choices.word(have, said, {anna.id})["says"] is None


def test_labels_that_wait_leave_with_their_code_whatever_was_merged_into_it(abc, give):  # noqa: F811
    """In Carol's copy K1 went into K3, and Ben's label of K1 waits there with what he chose for K2, merged into K1 before. In
    Anna's copy, which has neither merge and other names for the two codes, each word stands once, at its own code."""
    anna, ben, carol = abc
    _book(anna, ben, carol, codes=THREE)
    _label(ben, "K3", "of K3", "main")
    _change(carol, merge=("K1", "K3"))
    _label(ben, "K2", "of K2", "mentioned")
    _change(ben, merge=("K2", "K1"))
    _label(ben, "K1", "of K1", "main")
    _change(anna, {"K1": "K2", "K2": "K1"})
    give(ben, carol)
    if _offered(carol):
        _answer(carol, True)
    give(carol, anna)
    names = _names(anna)
    with anna:
        stands = [(c["at"], r["code"]) for r in anna.ws.query("SELECT label_id, code FROM labels WHERE source='person'")
                  if r["code"] in names for c in choices.entries(choices.read(anna.ws._conn(), "cb", r["label_id"]).get(ben.id)).values()]
    assert len({at for at, _code_ in stands}) == len(stands) == 3


def test_what_was_said_of_a_code_goes_back_with_it_when_merges_followed_each_other(abc, give):  # noqa: F811
    """Anna's K3 went into K2, where Ben says "not this code"; K2 goes into K1, which Ben chooses himself. With K2 given back his
    "not this code" is said of K2 again in every copy, his own included."""
    anna, ben, carol = abc
    _book(anna, ben, carol, codes=THREE)
    _label(anna, "K3", "hers", "main")
    _change(anna, merge=("K3", "K2"))
    _exchange(give, abc, 1)
    _reject(ben, "K2")
    _change(ben, merge=("K2", "K1"))
    _exchange(give, abc, 1)
    _label(ben, "K1", "his", "main")
    _back(anna, "K2")
    _exchange(give, abc)
    for p in abc:
        with p:
            said = [(r[0], r[1]) for r in p.ws.query("SELECT l.code, r.person_id FROM reviews r JOIN labels l ON l.label_id=r.item_id "
                                                     "WHERE r.item_kind='label'")]
        assert said == [("K2", ben.id)] and _mixed(p) == ["K2"]


def test_a_label_that_waits_brings_no_second_voice_of_its_maker(abc, give):  # noqa: F811
    """Carol merged K3 into K1, and Ben, who removed K3, has her label waiting under K3. It comes back to her and goes on to Anna:
    in both copies each of the two has one word, in their own name, and none stands "in Carol's copy". (By the folder Anna can hear
    of Ben's change first, and Carol's word waits under K3 there.)"""
    anna, ben, carol = abc
    _book(anna, ben, carol, codes=THREE)
    _label(carol, "K3", "hers", "main")
    _label(anna, "K1", "Anna's", "mentioned")
    _change(carol, merge=("K3", "K1"))
    give(anna, carol)
    _change(ben, drop=("K3",))
    give(carol, ben)
    give(ben, carol)
    give(carol, anna)
    for p in (carol, anna):
        with p:
            held = choices.raw(p.ws._conn(), "cb")
        assert {(who, c["how"], c["v"][0]) for cs in held.values() for who, c in choices.cleaned(cs).items()} == {
            (anna.id, "own", "mentioned"), (carol.id, "own", "main")}
    assert _said(carol, "K1") == {anna.id: ("mentioned", "K1"), carol.id: ("main", "K3")}


def test_a_code_does_not_come_back_under_a_name_that_another_removed_codes_labels_wait_under(abc):  # noqa: F811
    """K3 was merged away, K1 was called K3 since and removed: its label waits under K3. The first K3 comes back under another name."""
    anna, _ben, _carol = abc
    _book(anna, codes=THREE)
    _change(anna, merge=("K3", "K2"))
    _label(anna, "K1", "of K1")
    _change(anna, {"K1": "K3"})
    _change(anna, drop=("K3",))
    with anna:
        st = codebooks.state_of(anna.ws, "cb")
        removed = codebooks.frameworks.get("cb", anna.ws).meta["removed"]
        merged = next(u for u, v in removed.items() if v.get("merged_into"))
        other = next(u for u in removed if u != merged)
        with pytest.raises(ValueError, match="labels wait under Removed codes"):
            codebooks.save(anna.ws, "cb", {**st, "codes": [*st["codes"], {**_code("K3"), "uid": merged}]})
        codebooks.save(anna.ws, "cb", {**st, "codes": [*st["codes"], {**_code("K4"), "uid": merged}]})
    assert _counted(anna) == []
    with anna:      # (the code the label is of can have the name)
        st = codebooks.state_of(anna.ws, "cb")
        codebooks.save(anna.ws, "cb", {**st, "codes": [*st["codes"], {**_code("K3"), "uid": other}]})
    assert _shows(anna) == {"K3": ("main", "of K1")}


def test_a_reject_that_comes_twice_is_said_once(abc, give):  # noqa: F811
    """Anna takes back her K2; in Ben's copy her word went along to K3, in hers it waits beside his K1 there. Her file brings the label that
    waits to his copy too: her "reject" took back her choice, and is no word on his."""
    anna, ben, _carol = abc
    _book(anna, ben, codes=THREE)
    _change(anna, merge=("K1", "K2"))
    _change(ben, merge=("K2", "K3"))
    _label(anna, "K2", "hers")
    _reject(anna, "K2")
    _label(ben, "K1", "his", "mentioned")
    for a, b in ((anna, ben), (ben, anna), (anna, ben)):
        give(a, b)
        if _offered(b):
            _answer(b, True)
    for p in (anna, ben):
        assert _shows(p) == {"K3": ("mentioned", "his")} and _mixed(p) == [], p.name


@pytest.mark.parametrize("both", [False, True], ids=["one word", "a word on each code"])
def test_a_merge_undone_while_a_label_waits_for_an_answer(abc, give, both):  # noqa: F811
    """Anna's label came to K2 with a merge, and waits there under Ben's change of K2's name. She undoes the merge before she answers: with
    her answer each word goes to its own code."""
    anna, ben, _carol = abc
    _book(anna, ben, codes=THREE)
    _label(anna, "K1", "on K1")
    _change(anna, merge=("K1", "K2"))
    if both:
        _label(anna, "K2", "on K2", "mentioned")
    give(anna, ben)
    _change(ben, {"K2": "K4"})
    give(ben, anna)
    assert _offered(anna)
    _back(anna, "K1")
    _answer(anna, True)
    want = {"K1": ("main", "on K1"), **({"K4": ("mentioned", "on K2")} if both else {})}
    assert _shows(anna) == want
    _exchange(give, (anna, ben))
    assert _shows(anna) == _shows(ben) == want


def test_a_code_brought_back_has_the_words_of_the_code_merged_into_it(abc, give):  # noqa: F811
    """K1 is merged into K2, which Ben removes; his word on K1 waits under K1 then. When Anna brings K2 back it counts there at once."""
    anna, ben, _carol = abc
    _book(anna, ben, codes=THREE)
    _label(ben, "K1", "his")
    _exchange(give, (anna, ben), 1)
    _change(anna, merge=("K1", "K2"))
    _exchange(give, (anna, ben), 1)
    _change(ben, drop=("K2",))
    _exchange(give, (anna, ben), 1)
    assert _shows(anna) == _shows(ben) == {}
    _back(anna, "K2")
    assert _shows(anna) == {"K2": ("main", "his")}
    _exchange(give, (anna, ben), 1)
    assert _shows(ben) == {"K2": ("main", "his")}


@pytest.mark.parametrize("takes", [True, False], ids=["takes the new name", "keeps the old one"])
def test_a_word_under_the_new_name_is_later_than_the_one_that_waits(abc, give, monkeypatch, takes):  # noqa: F811
    """Anna's label, which Ben has not seen, waits under his change of its code's name, and she labels the passage again
    under the new name while her clock stands still: the word she said last is the later one in every copy, whatever she answers."""
    anna, ben, _carol = abc
    _book(anna, ben, codes=THREE)
    monkeypatch.setattr(profile, "now", lambda: "2026-03-01T01:00:00+00:00")
    _label(anna, "K1", "first", "mentioned")
    _change(ben, {"K1": "K4"})
    give(ben, anna)
    assert _offered(anna)
    _label(anna, "K4", "last", "main")
    with anna:
        cx = anna.ws._conn()
        at = [max(t for c in choices.read(cx, "cb", lid).values() for t in choices.times(c))
              for name in ("K1", "K4") for (lid,) in cx.execute("SELECT label_id FROM labels WHERE code=? AND source='person'", (name,))]
    assert len(at) == 2 and at[0] < at[1]
    _answer(anna, takes)
    _exchange(give, (anna, ben))
    if takes:
        assert _shows(anna) == _shows(ben) == {"K4": ("main", "last")}
