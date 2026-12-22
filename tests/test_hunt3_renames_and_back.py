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

from enlens_claims import bundle, claimcheck, codebooks, history, profile, sync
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
@pytest.mark.parametrize("maker_merges", [True, False])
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


def test_a_label_that_came_back_while_the_merge_waited_leaves_nothing_under_the_other_code(abc, give):  # noqa: F811
    """Ben merges K2 into K3 and sends Anna's label back as K3 while the question waits for her. She follows; the merge is undone:
    nobody ever gave the passage K3."""
    anna, ben, carol = abc
    _book(anna, ben, carol, codes=THREE)
    _label(anna, "K2")
    give(anna, ben)
    _change(ben, merge=("K2", "K3"))
    give(ben, anna)
    assert _offered(anna) == [1] and _rows(anna) == [("K2", "x"), ("K3", "x")]
    _answer(anna, True)
    assert _rows(anna) == [("K3", "x")]
    give(anna, ben)
    _back(ben, "K2")
    for a, b in ((ben, anna), (anna, carol), (carol, ben)):
        give(a, b)
    for p in abc:
        assert (_rows(p), _counted(p)) == ([("K2", "x")], [(_at(p, 0), "K2")])


def test_a_merge_undone_while_its_question_waits_leaves_nothing_to_ask(abc, give):  # noqa: F811
    anna, ben, _carol = abc
    _book(anna, ben, codes=THREE)
    _label(anna, "K2")
    give(anna, ben)
    _change(ben, merge=("K2", "K3"))
    give(ben, anna)
    _back(ben, "K2")
    give(ben, anna)
    assert _offered(anna) == [] and _names(anna) == set(THREE)
    assert (_rows(anna), _counted(anna)) == ([("K2", "x")], [(_at(anna, 0), "K2")])


def test_two_codes_of_one_name_merged_into_the_same_one_each_get_their_label_back(abc):  # noqa: F811
    """K2 is merged into K3; a new K2 is made, given on the same passage, and merged into K3 as well: two labels, not one that met
    itself. The second K2 is merged away as "K2 (2)", so that each label says which it is of. The later code comes back with its own."""
    anna, _ben, _carol = abc
    _book(anna, codes=THREE)
    _label(anna, "K2", "first")
    _change(anna, merge=("K2", "K3"))
    _change(anna, new=["K2"])
    _label(anna, "K2", "second")
    _change(anna, merge=("K2", "K3"))
    assert _rows(anna) == [("K2 (2)", "second"), ("K3", "first")]
    _restore_with(anna, "K2")
    assert [c for _p, c in _counted(anna)] == ["K2", "K3"]


def test_an_undone_merge_and_a_turn_of_three_names_taken_at_once_lead_to_the_codes_name(abc, give):  # noqa: F811
    """Ben merges K3 into K1, undoes it, and turns the three names round: K1 is called K3 by then, the name Carol's label stands
    under. She takes it all at once."""
    anna, ben, carol = abc
    _book(anna, ben, carol, codes=THREE)
    _change(ben, merge=("K3", "K1"))
    _restore_with(ben, "K3")
    _label(carol, "K3")
    _change(ben, {"K1": "K3", "K2": "K1", "K3": "K2"})
    for a, b in ((ben, carol), (carol, anna), (anna, ben)):
        give(a, b)
        assert (_rows(b), _counted(b)) == ([("K2", "x")], [(_at(b, 0), "K2")])


def test_a_version_that_gives_a_merged_code_back_under_a_name_in_use_moves_each_label_to_its_own(abc, give):  # noqa: F811
    """Ben swaps K2 and K3, merges one of them into K1, and restores the first version: the code merged away comes back under the
    name the other has until then. Carol has a label of each on one passage."""
    anna, ben, carol = abc
    _book(anna, ben, carol, codes=THREE)
    _change(ben, {"K2": "K3", "K3": "K2"})
    give(ben, carol)
    _label(carol, "K2", "of the third")
    _label(carol, "K3", "of the second")
    _change(ben, merge=("K2", "K1"))
    with ben:
        first = next(v["version_id"] for v in codebooks._versions(ben.ws, "cb") if ("K3", "about K3") in {
            (c["code"], c["description"]) for c in codebooks._load_version(ben.ws, "cb", v["version_id"])[1]["codes"]})
        history.restore(ben.ws, "codebook", "cb", first)
    for a, b in ((carol, ben), (ben, anna), (anna, carol)):
        give(a, b)
    for p in abc:
        assert _rows(p) == [("K2", "of the second"), ("K3", "of the third")] and len(_counted(p)) == 2


# ---- a code that goes back to an earlier name, or was renamed twice --------------------------------------------------------------
def test_a_rename_taken_back_reaches_a_copy_that_changed_the_codebook_meanwhile(abc, give):  # noqa: F811
    anna, ben, _carol = abc
    _book(anna, ben)
    _label(ben, "K1")
    give(ben, anna)
    _change(anna, {"K1": "K5"})
    give(anna, ben)
    _change(ben, new=["X"])
    _change(anna, {"K5": "K1"})
    give(anna, ben)
    assert _names(ben) == {"K1", "K2", "X"} and _counted(ben) == [(_at(ben, 0), "K1")]
    give(ben, anna)
    if _offered(anna):
        _answer(anna, True)
    assert _names(anna) == {"K1", "K2", "X"} and _counted(anna) == [(_at(anna, 0), "K1")]


def test_two_renames_that_come_through_someone_who_took_both_at_once_are_no_clash(abc):  # noqa: F811
    anna, ben, carol = abc
    _book(anna, ben, carol)
    _change(anna, {"K1": "K5"})
    ben.bring_in(anna.send())
    _change(anna, {"K5": "K6"})
    carol.bring_in(anna.send())
    ben.bring_in(carol.send())
    assert _names(ben) == {"K6", "K2"}
    with ben:
        assert not codebooks.frameworks.get("cb", ben.ws).meta.get("clashes")


def test_two_people_who_rename_one_code_each_keep_their_own_name(abc, give):  # noqa: F811
    """A known limit: the labels of each stand under a name the other's codebook does not have."""
    anna, ben, _carol = abc
    _book(anna, ben)
    _change(anna, {"K1": "A"})
    _change(ben, {"K1": "B"})
    for a, b in ((anna, ben), (ben, anna)) * 2:
        give(a, b)
    assert (_names(anna), _names(ben)) == ({"A", "K2"}, {"B", "K2"})


# ---- labels that cannot wait ------------------------------------------------------------------------------------------------------
def test_a_colleagues_rejection_never_lands_on_a_label_of_another_code(abc, give):  # noqa: F811
    """Anna gave a passage K1 and Ben gave it K2. Carol, who did not make the codebook, swaps the names and rejects Ben's label, K1
    by now. Anna is not asked: her label goes along, and the report says so."""
    anna, ben, carol = abc
    _book(anna, ben, carol)
    _label(anna, "K1", "Anna's")
    _label(ben, "K2", "Ben's")
    give(ben, carol)
    _change(carol, {"K1": "K2", "K2": "K1"})
    _decide(carol, "K1", "reject")
    got = give(carol, anna)
    assert _offered(anna) == []
    if got:
        assert [x for x in got["lines"] if "went along at once: 1 from “K1” to “K2”." in x and x.startswith("Carol ")], got["lines"]
    for a, b in ((anna, carol), (carol, ben), (ben, anna)):
        give(a, b)
    for p in abc:
        assert _rows(p) == [("K1", "Ben's"), ("K2", "Anna's")]
        assert _reviews(p) == [("K1", "reject", carol.id)]
        # (Ben's own label counts for him, whatever Carol says of it)
        assert _counted(p) == [(_at(p, 0), "K1")] * (p is ben) + [(_at(p, 0), "K2")]


def test_the_question_is_about_the_labels_that_wait_alone(abc):  # noqa: F811
    """Ben swaps two names and renames a third code. Anna's labels of the swapped codes go along; the question is about the third."""
    anna, ben, _carol = abc
    _book(anna, ben, codes=THREE)
    for i, code in enumerate(("K1", "K2", "K3", "K3")):
        _label(anna, code, f"of {code}", pas=_at(anna, i % 3))
    _change(ben, {"K1": "K2", "K2": "K1"})
    _change(ben, {"K3": "K9"})
    lines = anna.bring_in(ben.send())["lines"]
    assert _question(anna) == [(2, [("rename", "K3", "K9")])]
    assert any("2 labels of yours stood under a name that is another code's now, so they went along at once: 1 from “K1” to “K2”, "
               "1 from “K2” to “K1”." in x for x in lines), lines
    assert any("until you choose Follow or Keep mine" in x for x in lines)
    assert _rows(anna) == [("K1", "of K2"), ("K2", "of K1"), ("K3", "of K3"), ("K3", "of K3")]
    assert _answer(anna, True) == 2
    assert _rows(anna) == [("K1", "of K2"), ("K2", "of K1"), ("K9", "of K3"), ("K9", "of K3")]


def test_the_question_names_no_step_between_two_names(abc):  # noqa: F811
    """K1 becomes K2 and K2 becomes K9 in one save, which goes through names of the app's own. Anna's K2 label goes along, for K2 is
    another code's name now; that of K1 waits, and *Keep mine* leaves it under a name that is no code's."""
    anna, ben, _carol = abc
    _book(anna, ben)
    _label(anna, "K1", "one")
    _label(anna, "K2", "two")
    _change(ben, {"K1": "K2", "K2": "K9"})
    anna.bring_in(ben.send())
    assert _question(anna) == [(1, [("rename", "K1", "K2")])]
    assert ("K1", "one") in _rows(anna) and ("K9", "two") in _rows(anna)
    _answer(anna, False)
    assert _rows(anna) == [("K1", "one"), ("K9", "two")]


def test_a_new_code_under_the_old_name_ends_the_wait(abc, give):  # noqa: F811
    """Ben renames K1 to K9 and Carol is asked. Then he makes another K1: her label goes to K9, the question goes, and she can give
    the same passage the new K1. She has both."""
    anna, ben, carol = abc
    _book(anna, ben, carol)
    _label(carol, "K1", "of the old K1")
    _change(ben, {"K1": "K9"})
    give(ben, carol)
    assert _offered(carol) == [1]
    _change(ben, new=["K1"])
    give(ben, carol)
    assert _offered(carol) == [] and _rows(carol) == [("K9", "of the old K1")]
    _label(carol, "K1", "of the new K1")
    for a, b in ((carol, ben), (ben, anna), (anna, carol)):
        give(a, b)
        if _offered(b):
            _answer(b, True)
    for p in abc:
        assert _rows(p) == [("K1", "of the new K1"), ("K9", "of the old K1")]
        assert _counted(p) == [(_at(p, 0), "K1"), (_at(p, 0), "K9")]


def test_a_check_tagged_with_a_swapped_code_goes_along_with_the_labels(abc):  # noqa: F811
    anna, ben, _carol = abc
    _book(anna, ben)
    _label(anna, "K1")
    with anna:
        hid = claimcheck.check_hypothesis(anna.ws, "Desalination plants use water.", BaselineBackend(), "baseline", k=2)
        with anna.ws.connect() as cx:
            cx.execute("UPDATE hypotheses SET framework='cb', code='K1'")
    _change(ben, {"K1": "K2", "K2": "K1"})
    anna.bring_in(ben.send())
    with anna:
        assert anna.ws.scalar("SELECT code FROM hypotheses WHERE hyp_id=?", (hid,)) == "K2"


def test_two_labels_of_one_passage_never_become_one_when_only_one_of_them_cannot_wait(abc, give):  # noqa: F811
    """Ben turns three names round and renames a code again. Of Carol's two labels on one passage, one waits under K1, which is no
    code's name now; the other goes from K2 through K1 to K4."""
    anna, ben, carol = abc
    _book(anna, ben, carol, codes=THREE)
    _label(carol, "K1", "first")
    _label(carol, "K2", "second")
    _change(ben, {"K1": "K3", "K2": "K1", "K3": "K2"})
    _change(ben, {"K1": "K4"})
    give(ben, carol)
    assert _question(carol) == [(1, [("rename", "K1", "K3")])]
    assert ("K1", "first") in _rows(carol) and ("K4", "second") in _rows(carol)
    _answer(carol, True)
    give(carol, anna)
    for p in (carol, anna):
        assert _rows(p) == [("K3", "first"), ("K4", "second")]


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


# ---- a new code under the name labels wait under ---------------------------------------------------------------------------------
@pytest.mark.parametrize("gone", ["merged", "removed"])
def test_a_colleagues_new_code_never_takes_the_labels_that_wait_under_its_name(abc, give, gone):  # noqa: F811
    """Carol's label of K3 reaches Anna after K3 is gone, and waits there. Ben, whose copy has none, makes a new K3 and uses it. In
    Anna's copy his code comes in as "K3 (Ben)" with his label, and so it is called in his own once he has her file. Hers waits.
    When K3 was merged away, only a label is left that counts by the other code already: it makes room, and his code keeps its name."""
    anna, ben, carol = abc
    _book(anna, ben, carol, codes=THREE)
    _label(carol, "K3", "waits")
    _label(carol, "K1", "beside it")     # (a merge leaves a label where it is when the passage has the other code as well)
    _change(anna, **({"merge": ("K3", "K1")} if gone == "merged" else {"drop": ["K3"]}))
    give(anna, ben)
    anna.bring_in(carol.send())
    assert ("K3", "waits") in _rows(anna)
    _change(ben, new=["K3"])
    _label(ben, "K3", "Ben's", pas=_at(ben, 1))
    ben.bring_in(anna.send())        # (what waits in Anna's copy does not count for his code either)
    assert _counted(ben) == [(_at(ben, 0), "K1"), (_at(ben, 1), "K3")]
    anna.bring_in(ben.send())
    his, hers = ("K3 (Ben)", "K3") if gone == "removed" else ("K3", next(c for c, n in _rows(anna) if n == "waits"))
    assert gone == "removed" or hers.startswith("K3 (merged, ")
    want = [(_at(anna, 0), "K1"), (_at(anna, 1), his)]
    assert (_counted(anna), _rows(anna)) == (want, sorted([("K1", "beside it"), (hers, "waits"), (his, "Ben's")]))
    _change(anna, {his: "K7"})
    for a, b in ((anna, ben), (ben, carol), (carol, anna), (anna, ben)):
        b.bring_in(a.send())
        if _offered(b):
            _answer(b, True)
    for p in abc:
        assert _names(p) == {"K1", "K2", "K7"}
        assert _counted(p) == [(_at(p, 0), "K1"), (_at(p, 1), "K7")]
        assert _rows(p) == [("K1", "beside it"), ("K3", "waits"), ("K7", "Ben's")]


def test_a_label_waiting_under_a_name_two_codes_had_is_taken_along_by_neither(abc, give):  # noqa: F811
    """Anna merges K1 into K2; Carol calls K3 K1 and then K5. Ben gave one passage K1 and K2 and takes it all at once: his label of K1
    waits under Removed codes, and K5 has none."""
    anna, ben, carol = abc
    _book(anna, ben, carol, codes=THREE)
    _label(ben, "K1", "waits")
    _label(ben, "K2", "counts")
    _change(anna, merge=("K1", "K2"))
    give(anna, carol)
    _change(carol, {"K3": "K1"})
    _change(carol, {"K1": "K5"})
    give(carol, anna)
    give(anna, ben)
    give(ben, carol)
    for p in (ben, carol):
        assert _rows(p) == [("K1", "waits"), ("K2", "counts")] and _counted(p) == [(_at(p, 0), "K2")]


def test_a_code_removed_and_made_anew_under_its_name_takes_no_label_of_the_one_before(abc, give):  # noqa: F811
    """Ben removes K3 and makes another K3, in two saves. Anna's label is of the one he removed: it waits, in every copy."""
    anna, ben, carol = abc
    _book(ben, anna, carol, codes=THREE)
    _label(anna, "K3", "of the first")
    _label(anna, "K1", "Anna's")
    _change(ben, drop=["K3"])
    _change(ben, new=["K3"])
    give(anna, ben)
    assert _counted(ben) == [(_at(ben, 0), "K1")]
    for a, b in ((ben, carol), (carol, anna), (anna, ben), (ben, carol), (carol, anna)):
        give(a, b)
        assert _counted(b) == [(_at(b, 0), "K1")]
    assert ("K3", "of the first") in _rows(anna) and len(_names(anna)) == 3 and "K3" not in _names(anna)


def test_a_name_kept_with_keep_mine_is_not_a_new_codes(abc):  # noqa: F811
    """Anna kept her labels under K1, which is K9 now. Ben makes another K1: hers do not count for it. The name is his code's now, so
    they go to the name their own code has, and she is told."""
    anna, ben, _carol = abc
    _book(anna, ben)
    _label(anna, "K1", "kept")
    _change(ben, {"K1": "K9"})
    anna.bring_in(ben.send())
    _answer(anna, False)
    _change(ben, new=["K1"])
    assert _rows(anna) == [("K1", "kept")] and _counted(anna) == []
    said = "\n".join(anna.bring_in(ben.send())["lines"])
    assert _names(anna) == {"K9", "K2", "K1"} and _rows(anna) == [("K9", "kept")] and _counted(anna) == [(_at(anna, 0), "K9")]
    assert "“K1” to “K9”" in said, said


# ---- small things ----------------------------------------------------------------------------------------------------------------
def test_following_reads_the_settings_once_however_many_labels_move(abc, monkeypatch):  # noqa: F811
    from enlens_claims import home

    anna, _ben, _carol = abc
    _book(anna)
    reads, real = [], home.load_settings
    monkeypatch.setattr(home, "load_settings", lambda *a, **kw: reads.append(1) or real(*a, **kw))

    def cost(n: int, name: str) -> int:
        with anna, anna.ws.connect() as cx:
            for i in range(n):
                cx.execute("INSERT OR IGNORE INTO labels(label_id, passage_id, doc_id, framework, code, source, created_at) VALUES "
                           "(?, ?, 'd', 'cb', 'K2', 'person', '2026-01-01')", (profile.label_id("cb", f"{name}{i}", "K2", "person"), f"{name}{i}"))
            reads.clear()
            codebooks._go(cx, "cb", [{"op": "rename", "id": name, "at": "2030", "from": "K2", "to": name, "uid": "b"}], {name},
                          {"K2": "b"}, moving=True)
            return len(reads)

    assert cost(40, "a") == cost(2, "b")


@pytest.mark.parametrize("scope", ["shared", "all"])
def test_your_other_computer_gets_the_question_that_waits(abc, tmp_path, scope):  # noqa: F811
    """Anna opens her own zip on another computer while Ben's rename waits for her."""
    anna, ben, _carol = abc
    _book(anna, ben)
    _label(anna, "K1")
    _change(ben, {"K1": "K9"})
    anna.bring_in(ben.send())
    with anna:
        f = tmp_path / "mine.zip"
        bundle.export_project(anna.ws, f, scope=scope)
        ws = bundle.import_project(f, tmp_path / "second")
        try:
            codebooks.follow(ws)
            assert [o["labels"] for o in codebooks.offers(ws)] == [1]
            assert not ws.query("SELECT 1 FROM meta WHERE key LIKE 'codebook_waiting:%'")
            assert codebooks.answer_offer(ws, "cb", True)["moved"] == 1
            assert [r[0] for r in ws.query("SELECT code FROM labels")] == ["K9"]
        finally:
            ws.close_all()


def test_a_change_another_program_followed_meanwhile_is_not_followed_twice(abc, monkeypatch):  # noqa: F811
    """This program has read the codebook's list when another one saves a swap and follows it."""
    anna, _ben, _carol = abc
    _book(anna)
    _label(anna, "K1")
    _change(anna, {"K2": "K7"})
    with anna, anna.ws.connect() as cx:
        cx.execute("UPDATE meta SET value='[]' WHERE key='codebook_followed:cb'")
    real, done = codebooks.checked_events, []

    def other_program(events):
        if not done:
            done.append(1)
            _change(anna, {"K1": "K7", "K7": "K1"})
        return real(events)

    monkeypatch.setattr(codebooks, "checked_events", other_program)
    with anna:
        codebooks.follow(anna.ws)
        codebooks.follow(anna.ws)
    assert _rows(anna) == [("K7", "x")]


# ---- a check that is still being made -------------------------------------------------------------------------------------------
CLAIM = "Seawater desalination adds little to the cost of hydrogen."


def _sent_half_way(p, monkeypatch, send):
    """`p` checks a hypothesis; `send` runs while its excerpts are being chosen. Returns (the check, what `send` gave)."""
    got, real = [], claimcheck._run_check

    def run(*a, **kw):
        if not got:
            got.append(send())
        return real(*a, **kw)

    with monkeypatch.context() as m, p:
        m.setattr(claimcheck, "_run_check", run)
        hid = claimcheck.check_hypothesis(p.ws, CLAIM, BaselineBackend(), "baseline", k=2)
    return hid, got[0]


def _look(ws, monkeypatch) -> list[dict]:
    """The Results list after ENLENS was closed and opened again."""
    with monkeypatch.context() as m:
        m.setattr(claimcheck, "_STARTED", "2999-01-01T00:00:00+00:00")
        return claimcheck.history(ws)


def _checks(p) -> list[tuple]:
    with p:
        return [tuple(r) for r in p.ws.query("SELECT hyp_id, model FROM hypotheses")]


def test_a_check_that_is_being_made_comes_in_when_it_is_done(abc, monkeypatch):  # noqa: F811
    anna, ben, _carol = abc
    hid, half = _sent_half_way(anna, monkeypatch, anna.send)
    lines = ben.bring_in(half)["lines"]
    assert _checks(ben) == [] and any("1 check still running in Anna's copy did not come in yet" in x for x in lines)
    ben.bring_in(anna.send())
    assert _checks(ben) == [(hid, "baseline")]


@pytest.fixture
def half_made(abc, monkeypatch):  # noqa: F811
    """Ben's copy holds Anna's check as it was while its excerpts were being chosen (an earlier version took such a check)."""
    from enlens_claims.sync import merge

    anna, ben, _carol = abc
    hid, half = _sent_half_way(anna, monkeypatch, anna.send)
    with monkeypatch.context() as m:
        m.setattr(merge, "being_chosen", lambda unit: False)
        ben.bring_in(half)
    assert _checks(ben) == [(hid, None)]
    return hid


def test_a_colleagues_check_that_was_not_finished_says_so_and_gives_way_to_the_finished_one(abc, half_made, monkeypatch):  # noqa: F811
    anna, ben, _carol = abc
    with ben:
        row = _look(ben.ws, monkeypatch)[0]
        r = claimcheck.hypothesis_result(ben.ws, half_made)
    assert (row["status"], row["ended_why"]) == ("failed", claimcheck.ELSEWHERE_WHY)
    assert r["status"] == "failed" and r["can_run_again"] and r["parts"][0]["ended"]["why"] == claimcheck.ELSEWHERE_WHY
    ben.bring_in(anna.send())
    assert _checks(ben) == [(half_made, "baseline")]
    with ben:
        assert _look(ben.ws, monkeypatch)[0]["ended_why"] is None


def test_a_colleagues_check_that_was_not_finished_can_be_run_again_here(abc, half_made, monkeypatch):  # noqa: F811
    _anna, ben, _carol = abc
    with ben:
        assert claimcheck.run_again(ben.ws, half_made, BaselineBackend(), "baseline") == 1
        r = claimcheck.hypothesis_result(ben.ws, half_made)
    assert not r["can_run_again"] and r["parts"][0]["round_status"] == "done"


@pytest.mark.parametrize("a_day_later", [False, True])
@pytest.mark.parametrize("run_again", [False, True])
def test_your_own_check_that_another_computer_was_making_gives_way_to_the_finished_one(abc, monkeypatch, tmp_path, a_day_later, run_again):  # noqa: F811
    """Anna's zip is opened on her other computer while the first still makes a check. It reads as not finished there, however long
    ago, until the finished one comes; one she ran again there is her own version, and the other waits beside it."""
    anna, _ben, _carol = abc

    def second():
        f = tmp_path / "mine.zip"
        bundle.export_project(anna.ws, f, scope="all")
        return bundle.import_project(f, tmp_path / "second")

    hid, ws = _sent_half_way(anna, monkeypatch, second)
    try:
        with anna:
            row = _look(ws, monkeypatch)[0]
            assert (row["hyp_id"], row["ended_why"]) == (hid, claimcheck.ELSEWHERE_WHY)
            if a_day_later:
                with ws.connect() as cx:
                    cx.execute("UPDATE meta SET value=? WHERE key LIKE 'made_elsewhere:%'", (json.dumps("2026-01-01T00:00:00+00:00"),))
                    cx.execute("UPDATE hypotheses SET created_at='2026-01-01T00:00:00+00:00'")
            assert claimcheck.history(ws)[0]["status"] == "failed" and _look(ws, monkeypatch)[0]["ended_why"] == claimcheck.ELSEWHERE_WHY
            assert claimcheck.hypothesis_result(ws, hid)["can_run_again"]
            if run_again:
                assert claimcheck.run_again(ws, hid, BaselineBackend(), "baseline") == 1
            f = tmp_path / "finished.zip"
            bundle.export_project(anna.ws, f, scope="all")
            sync.bring_in(ws, f)
            assert len(ws.query("SELECT 1 FROM hypotheses")) == (2 if run_again else 1)
            assert ws.scalar("SELECT model FROM hypotheses WHERE hyp_id=?", (hid,)) == "baseline"
            assert not ws.query("SELECT 1 FROM meta WHERE key LIKE 'made_elsewhere:%'")
    finally:
        ws.close_all()
