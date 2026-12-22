"""Labels when a codebook's codes are renamed, merged, unmerged or swapped in one copy and used in another. Each copy first
follows the changes in its own rows, the file's rows follow what their copy had not, and only then are labels compared. So
nobody's label, review or waiting choice is lost, left under a name that is gone, or counted twice, whatever the order of the
exchanges and whatever the computers' clocks say."""
from __future__ import annotations

import datetime as dt
import itertools
import json
import os
import random

import pytest
from owner_more_helpers import join_zip
from test_authorship import _forge
from test_hunt1_merge import abc  # noqa: F401  (fixture)
from test_shared_folder import _round, shared_dir  # noqa: F401  (fixture)

from enlens_claims import claimcheck, codebooks, people, profile, sharing
from enlens_claims.llm import BaselineBackend
from enlens_claims.sync import folder


# ---- small things ----------------------------------------------------------------------------------------------------------------
class _Off:
    """A computer whose clock is `minutes` off: the time of a label, of a review and of a change of a codebook."""

    def __init__(self, mp, minutes: int):
        self.mp, self.by = mp, dt.timedelta(minutes=minutes)

    def __enter__(self):
        self.real = [(m, n, getattr(m, n)) for m, n in ((profile, "now"), (codebooks, "now"), (sharing, "_at"))]
        for m, n, f in self.real:
            self.mp.setattr(m, n, lambda f=f: (dt.datetime.fromisoformat(f()) + self.by).isoformat())

    def __exit__(self, *exc):
        for m, n, f in self.real:
            self.mp.setattr(m, n, f)


def _code(name: str) -> dict:
    return {"code": name, "description": f"about {name}", "group": "", "include": "", "exclude": "", "keywords": "",
            "examples": []}


def _book(maker, *others, codes=("K1", "K2")) -> None:
    with maker:
        codebooks.create(maker.ws, "cb", "cb", "project", "fresh")
        st = codebooks.state_of(maker.ws, "cb")
        codebooks.save(maker.ws, "cb", {**st, "codes": [_code(c) for c in codes]})
        sharing.share(maker.ws, [{"kind": "codebook", "key": "cb"}])
    f = maker.send()
    for p in others:
        p.bring_in(f)


def _change(p, names: dict | None = None, merge: tuple | None = None, new=(), drop=(), reword: str | None = None,
            back: str | None = None) -> None:
    """One save of the codebook in `p`'s editor."""
    with p:
        st = codebooks.state_of(p.ws, "cb")
        uid = {c["code"]: c["uid"] for c in st["codes"]}
        merges = [{"from": uid[merge[0]], "into": uid[merge[1]]}] if merge else []
        codes = [c for c in st["codes"] if c["code"] not in {*drop, *(merge[:1] if merge else ())}]
        for c in codes:
            c["code"] = (names or {}).get(c["code"], c["code"])
            if c["code"] == reword:
                c["description"] += ", in other words"
        if back:
            gone = next(x for x in codebooks.removed_codes(p.ws, "cb") if x["code"] == back)
            codes.append({**_code(back), "uid": gone["uid"]})
        codebooks.save(p.ws, "cb", {**st, "codes": codes + [_code(c) for c in new]}, merges=merges)


def _passages(p) -> list[str]:
    with p:
        return [r[0] for r in p.ws.query("SELECT passage_id FROM passages WHERE section='body' ORDER BY passage_id")]


def _label(p, code: str, note: str = "x", relevance: str = "main", pas: str | None = None) -> str:
    pas = pas or _passages(p)[0]
    with p:
        return profile.add_label(p.ws, "cb", pas, code, relevance=relevance, note=note)


def _made(p, code: str, source: str = "model", confidence: float = 0.9, pas: str | None = None, at: str | None = None) -> str:
    """A label of the AI's or of the keyword pass."""
    pas = pas or _passages(p)[0]
    lid = profile.label_id("cb", pas, code, source)
    with p, p.ws.connect() as cx:
        cx.execute("INSERT INTO labels(label_id, passage_id, doc_id, framework, code, relevance, direction, confidence, source, "
                   "created_at) VALUES (?,?,?,'cb',?,'main','not_stated',?,?,?)",
                   (lid, pas, pas.split(":")[0], code, confidence, source, at or profile.now()))
    return lid


def _decide(p, code: str, decision: str, source: str = "person") -> None:
    with p:
        lid = p.ws.scalar("SELECT label_id FROM labels WHERE code=? AND source=?", (code, source))
        profile.set_label(p.ws, lid, decision)


def _rows(p) -> list[tuple]:
    """Every label row: the code it stands under and its note."""
    with p:
        return sorted((r[0], r[1]) for r in p.ws.query("SELECT code, COALESCE(reason, source) FROM labels WHERE framework='cb'"))


def _reviews(p) -> list[tuple]:
    """Every review of a label: the code of its label here (None: of no label here), the decision, its author's id."""
    with p:
        return sorted(((r[0] or "", r[1], r[2] or p.id) for r in p.ws.query(
            "SELECT l.code, r.decision, r.person_id FROM reviews r LEFT JOIN labels l ON l.label_id=r.item_id "
            "WHERE r.item_kind='label'")))


def _counted(p) -> list[tuple[str, str]]:
    """What the Profile counts: (passage, code), of the codes the codebook has."""
    with p:
        have = {c["code"] for c in codebooks.state_of(p.ws, "cb")["codes"]}
        return sorted((r["passage_id"], r["code"]) for r in profile.effective(p.ws, "cb") if r["code"] in have)


def _names(p) -> set[str]:
    with p:
        return {c["code"] for c in codebooks.state_of(p.ws, "cb")["codes"]}


def _answer(p, follow: bool) -> int:
    with p:
        return codebooks.answer_offer(p.ws, "cb", follow)["moved"]


def _offered(p) -> list[int]:
    with p:
        return [o["labels"] for o in codebooks.offers(p.ws)]


def _open(p) -> None:
    """What opening the project does."""
    with p:
        codebooks.follow(p.ws, wait=False)


@pytest.fixture(params=["zip", "folder"])
def give(request, abc, shared_dir):  # noqa: F811
    """`give(a, b)`: b takes what a has, from a zip or through the shared folder."""
    if request.param == "zip":
        return lambda a, b: b.bring_in(a.send())
    joined = set()

    def through_the_folder(a, b):
        for p in (a, b):
            if p.name not in joined:
                joined.add(p.name)
                with p:
                    folder.set_folder(p.ws, str(shared_dir))
        _round(a)
        _round(b)
    return through_the_folder


# ---- the list keeps the order the changes were made in --------------------------------------------------------------------------
def test_a_change_made_on_top_of_another_stays_after_it_whatever_the_clocks(abc, monkeypatch):  # noqa: F811
    """Ben's clock is an hour ahead when he renames K1; Anna takes that and renames the code again. Ben has meanwhile reworded
    another code, so the two lists are put together. Carol, who has followed neither, ends with her label under the last name."""
    anna, ben, carol = abc
    _book(anna, ben, carol)
    _label(carol, "K1")
    with _Off(monkeypatch, 60):
        _change(ben, {"K1": "B1"})
    anna.bring_in(ben.send())
    _change(anna, {"B1": "A1"})
    _change(ben, reword="K2")
    anna.bring_in(ben.send())
    with anna:
        moves = [(e["from"], e["to"]) for e in codebooks._events(codebooks.frameworks.get("cb", anna.ws).meta)]
    assert moves == [("K1", "B1"), ("B1", "A1")]
    carol.bring_in(anna.send())
    assert _rows(carol) == [("A1", "x")]


def test_a_code_renamed_by_a_merge_of_two_lists_is_dated_after_every_change_in_them(abc, monkeypatch):  # noqa: F811
    """Anna and Ben each add a code X; the merge names Ben's "X (Ben)". His clock is an hour ahead and he had renamed the code to
    X: the merge's own rename stands after that one also when the list is sorted again."""
    anna, ben, _carol = abc
    _book(anna, ben)
    _change(anna, new=["X"])
    with _Off(monkeypatch, 60):
        _change(ben, new=["Y"])
        _change(ben, {"Y": "X"})
    anna.bring_in(ben.send())
    with anna:
        events = codebooks._events(codebooks.frameworks.get("cb", anna.ws).meta)
    assert [(e["from"], e["to"]) for e in sorted(events, key=lambda e: e["at"])] == [("Y", "X"), ("X", "X (Ben)")]


def test_the_last_moment_there_is_in_a_list_stops_no_later_change(abc, tmp_path):  # noqa: F811
    anna, _ben, _carol = abc
    assert codebooks._next_stamp([{"op": "rename", "id": "1", "at": "9999-12-31T23:59:59.999999+00:00"}], "2026-01-01") == \
        "2026-01-01"


# ---- what hangs on a label moves with it ------------------------------------------------------------------------------------------
def test_a_review_taken_back_before_the_rename_goes_from_the_other_copy_too(abc, give):  # noqa: F811
    """Anna agrees with Ben's label and Ben takes that. She takes it back, renames the code and sends."""
    anna, ben, _carol = abc
    _book(anna, ben)
    _label(ben, "K1")
    give(ben, anna)
    _decide(anna, "K1", "accept")
    give(anna, ben)
    assert _reviews(ben) == [("K1", "accept", anna.id)]
    _decide(anna, "K1", "clear")
    _change(anna, {"K1": "K9"})
    give(anna, ben)
    assert (_reviews(ben), _rows(ben)) == ([], [("K9", "x")])


def test_a_review_that_came_through_someone_else_still_says_so_after_a_rename(abc):  # noqa: F811
    """Ben's review reached Carol in Anna's file. She renames the code: it is still "via Anna", so Ben's own file has the word."""
    anna, ben, carol = abc
    _book(carol, anna, ben)
    _label(anna, "K1")
    ben.bring_in(anna.send())
    _decide(ben, "K1", "reject")
    anna.bring_in(ben.send())
    carol.bring_in(anna.send())
    with carol:
        assert set(people.via(carol.ws._conn()).values()) >= {anna.id}
    _change(carol, {"K1": "K9"})
    with carol:
        key = people.review_key(dict(carol.ws.query("SELECT * FROM reviews WHERE item_kind='label'")[0]))
        assert key in people.relayed(carol.ws._conn(), "review")
    ben.bring_in(carol.send())
    _decide(ben, "K9", "clear")
    _decide(ben, "K9", "accept")
    carol.bring_in(ben.send())
    assert _reviews(carol) == [("K9", "accept", ben.id)]


# ---- which labels a change moves ----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("minutes", [60, -60])
def test_a_swap_of_two_names_moves_each_label_to_its_own_code(abc, give, monkeypatch, minutes):  # noqa: F811
    """Ben's clock is an hour off; he has a label of each of two codes on one passage, and Carol rejected one of them. Anna swaps the
    two names."""
    anna, ben, carol = abc
    _book(anna, ben, carol)
    with _Off(monkeypatch, minutes):
        _label(ben, "K1", "one")
        _label(ben, "K2", "two")
    give(ben, carol)
    _decide(carol, "K1", "reject")
    give(carol, ben)
    _change(anna, {"K1": "K2", "K2": "K1"})
    give(anna, ben)
    assert _rows(ben) == [("K1", "two"), ("K2", "one")]
    assert _reviews(ben) == [("K2", "reject", carol.id)]
    give(ben, anna)
    give(carol, anna)      # (Carol has not heard of the swap)
    assert _rows(anna) == [("K1", "two"), ("K2", "one")]
    assert _reviews(anna) == [("K2", "reject", carol.id)]
    give(anna, carol)
    assert _rows(carol) == [("K1", "two"), ("K2", "one")] and _counted(anna) == _counted(ben) == _counted(carol)


@pytest.mark.parametrize("minutes", [60, -60])
def test_a_label_of_the_earlier_code_never_becomes_one_of_the_code_that_took_its_name(abc, give, monkeypatch, minutes):  # noqa: F811
    """Anna renames K1 to K9 and makes a new K1. Ben has followed neither."""
    anna, ben, _carol = abc
    _book(anna, ben)
    with _Off(monkeypatch, minutes):
        _label(ben, "K1")
    _change(anna, {"K1": "K9"})
    _change(anna, new=["K1"])
    give(anna, ben)
    assert _rows(ben) == [("K9", "x")]
    give(ben, anna)
    assert _rows(anna) == [("K9", "x")]


@pytest.mark.parametrize("minutes", [60, -60])
def test_your_own_rename_takes_a_colleagues_label_along_whatever_their_clock_said(abc, monkeypatch, minutes):  # noqa: F811
    anna, ben, _carol = abc
    _book(anna, ben)
    with _Off(monkeypatch, minutes):
        _label(ben, "K1")
    anna.bring_in(ben.send())
    _change(anna, {"K1": "K9"})
    assert _rows(anna) == [("K9", "x")]
    ben.bring_in(anna.send())
    assert _rows(ben) == [("K9", "x")]


def test_two_codes_of_one_name_each_keep_their_labels_in_a_third_copy(abc):  # noqa: F811
    """Anna and Ben each add a code X. Carol has Anna's X with a label. Anna's merge names Ben's "X (Ben)"; Carol takes it."""
    anna, ben, carol = abc
    _book(anna, ben, carol)
    _change(anna, new=["X"])
    carol.bring_in(anna.send())
    _label(carol, "X", "of Anna's X")
    _change(ben, new=["X"])
    _label(ben, "X", "of Ben's X")
    anna.bring_in(ben.send())
    assert _rows(anna) == [("X (Ben)", "of Ben's X")]
    carol.bring_in(anna.send())
    assert _rows(carol) == [("X", "of Anna's X"), ("X (Ben)", "of Ben's X")]
    ben.bring_in(carol.send())
    anna.bring_in(carol.send())
    assert _rows(anna) == _rows(carol)


@pytest.mark.parametrize("minutes", [60, -60])
def test_a_merge_and_its_undoing_give_each_label_back_whatever_the_clocks(abc, give, monkeypatch, minutes):  # noqa: F811
    anna, ben, _carol = abc
    _book(anna, ben)
    with _Off(monkeypatch, minutes):
        _label(ben, "K1", "one")
        _label(ben, "K2", "two", pas=_passages(ben)[1])
    _change(anna, merge=("K1", "K2"))
    give(anna, ben)
    assert _rows(ben) == [("K2", "one"), ("K2", "two")]
    with anna:
        codebooks._restore(anna.ws, "cb", codebooks._versions(anna.ws, "cb")[0]["version_id"])
    give(anna, ben)
    assert _rows(ben) == [("K1", "one"), ("K2", "two")]
    give(ben, anna)
    one, two = _passages(anna)[:2]
    for p in (anna, ben):
        assert _names(p) == {"K1", "K2"} and _rows(p) == [("K1", "one"), ("K2", "two")]
        assert _counted(p) == [(one, "K1"), (two, "K2")]


def test_labels_of_a_code_you_removed_are_not_taken_by_a_colleagues_code_of_that_name(abc):  # noqa: F811
    """Ben removed K1; his label waits. Carol makes another code K1 and renames it. His label still waits, and comes back."""
    anna, ben, carol = abc
    _book(anna, ben, carol)
    _label(ben, "K1", "waits")
    _change(ben, drop=["K1"])
    _change(carol, drop=["K1"])
    _change(carol, new=["K1"])
    _label(carol, "K1", "Carol's")
    _change(carol, {"K1": "K7"})
    ben.bring_in(carol.send())
    if _offered(ben):
        _answer(ben, True)
    assert _rows(ben) == [("K1", "waits"), ("K7", "Carol's")]


def test_a_file_without_its_record_of_changes_followed_moves_nothing_twice(abc, tmp_path):  # noqa: F811
    """Anna swapped two names and labelled since. Her file does not say which changes she followed: her labels stay where they are."""
    anna, ben, _carol = abc
    _book(anna, ben)
    _label(anna, "K1", "one")
    _change(anna, {"K1": "K2", "K2": "K1"})
    _label(anna, "K1", "two", pas=_passages(anna)[1])
    f = _forge(anna.send(), tmp_path / "no-record.zip", ("DELETE FROM meta WHERE key LIKE 'codebook_followed:%'", ()))
    ben.bring_in(f)
    assert _rows(ben) == _rows(anna) == [("K1", "two"), ("K2", "one")]


def test_a_merged_code_that_comes_back_under_another_name_has_all_its_labels(abc):  # noqa: F811
    """A passage had both codes, so the merge left the label of the first where it was; the first comes back as K7."""
    anna, _ben, _carol = abc
    _book(anna)
    _label(anna, "K1", "one")
    _label(anna, "K2", "two")
    _label(anna, "K1", "three", pas=_passages(anna)[1])
    _change(anna, merge=("K1", "K2"))
    with anna:
        uid = next(iter(codebooks.frameworks.get("cb", anna.ws).meta["removed"]))
        st = codebooks.state_of(anna.ws, "cb")
        codebooks.save(anna.ws, "cb", {**st, "codes": st["codes"] + [{**_code("K7"), "uid": uid}]})
    assert _rows(anna) == [("K2", "two"), ("K7", "one"), ("K7", "three")]


def test_a_check_that_comes_with_the_swap_is_not_swapped_again(abc):  # noqa: F811
    """Anna's check is tagged with K1. She swaps the names of two codes and changes the check: Ben takes both in one file, and the
    check is tagged as hers is. One he already has, and she did not change, follows."""
    anna, ben, _carol = abc
    _book(anna, ben)
    hids = []
    for claim in ("Desalination plants use water.", "Electrolysers create local jobs."):
        with anna:
            hids.append(claimcheck.check_hypothesis(anna.ws, claim, BaselineBackend(), "baseline", k=2))
            with anna.ws.connect() as cx:
                cx.execute("UPDATE hypotheses SET framework='cb', code='K1'")
                cx.execute("UPDATE user_claims SET framework='cb', target='K1'")
            sharing.share(anna.ws, [{"kind": "check", "key": hids[-1]}])
    ben.bring_in(anna.send())
    _change(anna, {"K1": "K2", "K2": "K1"})
    with anna:
        claimcheck.set_note(anna.ws, hids[0], "changed since")
    ben.bring_in(anna.send())
    for p in (anna, ben):
        with p:
            assert {r[0]: r[1] for r in p.ws.query("SELECT hyp_id, code FROM hypotheses")} == dict.fromkeys(hids, "K2")


# ---- labels are compared once both copies have followed ---------------------------------------------------------------------------------
@pytest.mark.parametrize("anna_takes_first", [True, False])
@pytest.mark.parametrize("minutes", [0, 60, -60])
def test_a_rename_leaves_no_second_label_in_either_copy(abc, give, monkeypatch, minutes, anna_takes_first):  # noqa: F811
    """Ben labels, Anna takes it (or not yet), Anna renames; then two exchanges each way."""
    anna, ben, carol = abc
    _book(anna, ben, carol)
    with _Off(monkeypatch, minutes):
        _label(ben, "K1")
    if anna_takes_first:
        give(ben, anna)
    _change(anna, {"K1": "K9"})
    for a, b in ((anna, ben), (ben, anna)) * 2:
        give(a, b)
        assert _rows(b) == [("K9", "x")]
    give(ben, carol)
    assert _rows(carol) == [("K9", "x")]


def test_a_colleague_who_has_not_followed_sends_no_second_label(abc, give):  # noqa: F811
    """Anna took Ben's label and renamed; Ben sends again before he has taken the rename, with a new version of his label."""
    anna, ben, _carol = abc
    _book(anna, ben)
    _label(ben, "K1", "first")
    give(ben, anna)
    _change(anna, {"K1": "K9"})
    with ben:
        lid = _label(ben, "K1", "second", "mentioned")
        assert lid
    if give.__name__ == "<lambda>":
        give(ben, anna)
        assert _rows(anna) == [("K9", "second")]
    give(anna, ben)
    give(ben, anna)
    assert _rows(anna) == _rows(ben) == [("K9", "second")]


@pytest.mark.parametrize("source", ["model", "keywords"])
def test_labels_of_the_ai_and_of_the_keywords_follow_with_the_reviews_of_both(abc, source):  # noqa: F811
    """Both copies hold the same label, and each person agreed with it. Anna renames the code."""
    anna, ben, _carol = abc
    _book(anna, ben)
    for p in (anna, ben):
        _made(p, "K1", source, at="2026-01-01T00:00:00+00:00")
        _decide(p, "K1", "accept", source)
    _change(anna, {"K1": "K9"})
    for a, b in ((anna, ben), (ben, anna)):
        b.bring_in(a.send())
    for p in (anna, ben):
        assert _rows(p) == [("K9", source)]
        assert _reviews(p) == sorted([("K9", "accept", anna.id), ("K9", "accept", ben.id)])


def test_a_codebook_kept_beside_yours_takes_its_labels_to_the_right_name(abc):  # noqa: F811
    """Ben has a codebook "cb" of his own, so Anna's stands beside it under another name. Her later rename moves her labels there, and
    none of his."""
    anna, ben, _carol = abc
    _book(ben)
    _label(ben, "K1", "Ben's")
    _book(anna)
    _label(anna, "K1", "Anna's")
    _change(anna, {"K1": "K9"})
    _change(anna, new=["K1"])
    ben.bring_in(anna.send())
    with ben:
        beside = next(n for n in codebooks.frameworks.available(ben.ws) if n.startswith("cb-"))
        rows = sorted((r[0], r[1], r[2]) for r in ben.ws.query("SELECT framework, code, reason FROM labels"))
    assert rows == [("cb", "K1", "Ben's"), (beside, "K9", "Anna's")]


def test_a_rejection_of_a_code_merged_away_counts_on_the_code_it_went_into(abc):  # noqa: F811
    """Carol rejected the AI's label of K1; Ben has the AI's label of K2 on the same passage and Anna merged K1 into K2. In Ben's copy
    Carol's rejection speaks of the code there is now. Her own copy, once it has followed, sends the same."""
    anna, ben, carol = abc
    _book(anna, ben, carol)
    _made(carol, "K1")
    _decide(carol, "K1", "reject", "model")
    _made(ben, "K2")
    _change(anna, merge=("K1", "K2"))
    ben.bring_in(anna.send())
    ben.bring_in(carol.send())
    assert _reviews(ben) == [("K2", "reject", carol.id)]
    carol.bring_in(anna.send())
    ben.bring_in(carol.send())
    assert _reviews(ben) == [("K2", "reject", carol.id)]


# ---- a change that waits for your word --------------------------------------------------------------------------------------------------
def _offer_waits(anna, ben, give, relevance="main") -> None:
    """Ben made the codebook and a label; Anna took it and renamed the code. In Ben's copy the rename waits for his word, with the
    label Anna sent under the new name beside his."""
    _book(ben, anna)
    _label(ben, "K1", "Ben's", relevance)
    give(ben, anna)
    _change(anna, {"K1": "K9"})
    give(anna, ben)
    assert _rows(ben) == [("K1", "Ben's"), ("K9", "Ben's")] and _offered(ben) == [1]


@pytest.mark.parametrize("sent_meanwhile", [False, True])
def test_following_later_joins_your_label_with_the_one_that_came(abc, give, sent_meanwhile):  # noqa: F811
    anna, ben, carol = abc
    _offer_waits(anna, ben, give)
    if sent_meanwhile:
        give(ben, anna)
        give(ben, carol)
        assert _rows(anna) == [("K9", "Ben's")]
        assert _rows(carol) == [("K9", "Ben's")]
    assert _answer(ben, True) == 1
    assert _rows(ben) == [("K9", "Ben's")] and _offered(ben) == []
    for p in (anna, carol):
        give(ben, p)
        assert _rows(p) == [("K9", "Ben's")]
    with ben:   # it is his: made here
        assert not ben.ws.scalar("SELECT COUNT(*) FROM sync_from WHERE kind='row:label'")


@pytest.mark.parametrize("minutes", [60, -60])
def test_your_own_label_stays_when_it_is_joined_with_a_colleagues_whatever_the_clocks(abc, give, monkeypatch, minutes):  # noqa: F811
    """While the rename waits, Anna makes the label again under the new name with a clock that is off, and Ben agrees with hers."""
    anna, ben, carol = abc
    _offer_waits(anna, ben, give)
    with _Off(monkeypatch, minutes):
        _label(anna, "K9", "Anna's", "mentioned")
    give(anna, ben)
    _decide(ben, "K9", "accept")
    give(ben, carol)
    _answer(ben, True)
    assert _rows(ben) == [("K9", "Ben's")] and _reviews(ben) == [("K9", "accept", ben.id)]
    give(ben, anna)
    assert _rows(anna) == [("K9", "Anna's")]     # (hers stays in her copy, as any label two people made)
    assert _counted(anna) == _counted(ben)


def test_keeping_your_labels_undoes_nothing_later(abc, give):  # noqa: F811
    """*Keep mine*. Opening the project and further exchanges join nothing: Ben's label waits under the name that is gone, and Anna
    has it beside the one she made of it, which alone counts."""
    anna, ben, _carol = abc
    _offer_waits(anna, ben, give)
    give(ben, anna)
    _answer(ben, False)
    _open(ben)
    both = [("K1", "Ben's"), ("K9", "Ben's")]
    assert _rows(ben) == both
    for _ in range(2):
        give(ben, anna)
        assert _rows(anna) == both
        give(anna, ben)
        assert _rows(ben) == both and _offered(ben) == []
    _open(anna)
    assert _rows(anna) == both and _counted(anna) == _counted(ben) and len(_counted(anna)) == 1


def test_an_answer_reaches_the_shared_folder(abc, shared_dir):  # noqa: F811
    """What waits for Ben's word is left out of the changes his files say he followed, and either answer sends the codebook again."""
    anna, ben, _carol = abc
    for p in (anna, ben):
        with p:
            folder.set_folder(p.ws, str(shared_dir))

    def give(a, b):
        _round(a)
        _round(b)

    def said() -> list[str]:
        with ben:
            return json.loads(sharing.rows_of(ben.ws._conn(), "codebook", "cb")["meta"][0]["value"])

    _offer_waits(anna, ben, give)
    waiting = said()
    _round(ben)
    _answer(ben, False)
    assert len(said()) == len(waiting) + 1
    sent = _round(ben)
    assert sent["wrote"]["items"], sent


def test_a_review_taken_back_while_the_rename_waits_is_not_forgotten(abc, give):  # noqa: F811
    """Ben holds Anna's review of his label under the old name when her note that she took it back names the new one."""
    anna, ben, _carol = abc
    _book(ben, anna)
    _label(ben, "K1")
    give(ben, anna)
    _decide(anna, "K1", "reject")
    give(anna, ben)
    assert _reviews(ben) == [("K1", "reject", anna.id)]
    _change(anna, {"K1": "K9"})
    _decide(anna, "K9", "clear")
    give(anna, ben)
    _answer(ben, True)
    assert _reviews(ben) == [] and _rows(ben) == [("K9", "x")]


@pytest.mark.parametrize("who", ["Anna", "Ben"])
def test_following_goes_on_through_the_changes_made_since(abc, give, who):  # noqa: F811
    """Carol's rename waits for Ben. The codebook's maker, or Ben himself, renames the code again. He then follows: his label goes to
    the name the code has now, and so it did in the copies that heard from him meanwhile."""
    anna, ben, carol = abc
    _book(anna, ben, carol)
    _label(ben, "K1")
    _change(carol, {"K1": "K9"})
    give(carol, ben)
    assert _offered(ben) == [1]
    if who == "Anna":
        give(carol, anna)
        _change(anna, {"K9": "K10"})
        give(anna, ben)
    else:
        _change(ben, {"K9": "K10"})
    assert ("K1", "x") in _rows(ben) and _offered(ben) == [1]
    give(ben, anna)
    if _offered(anna):
        _answer(anna, True)
    assert ("K10", "x") in _rows(anna) and _names(anna) >= {"K10"}
    assert _answer(ben, True) >= 1
    assert _rows(ben) == [("K10", "x")]


def test_labels_of_a_new_code_under_the_old_name_stay_while_a_rename_waits(abc, monkeypatch):  # noqa: F811
    """Ben's label under K1 waits. Anna makes a new K1, which he takes and uses on another passage; he renames that code himself.
    Following then moves the one that waits and leaves the other."""
    anna, ben, _carol = abc
    give = lambda a, b: b.bring_in(a.send())  # noqa: E731
    _offer_waits(anna, ben, give)
    _change(anna, new=["K1"])
    give(anna, ben)
    _label(ben, "K1", "of the new K1", pas=_passages(ben)[1])
    _change(ben, {"K1": "K5"})
    assert ("K1", "Ben's") in _rows(ben) and ("K5", "of the new K1") in _rows(ben)
    _answer(ben, True)
    assert _rows(ben) == [("K5", "of the new K1"), ("K9", "Ben's")]


def test_a_swap_that_waits_loses_no_label(abc):  # noqa: F811
    """Anna swaps the names of two of Ben's codes, which both stand on one passage. While it waits he uses one of the names again on
    another passage: that one is of the code it names now."""
    anna, ben, _carol = abc
    _book(ben, anna)
    _label(ben, "K1", "one")
    _label(ben, "K2", "two")
    _change(anna, {"K1": "K2", "K2": "K1"})
    ben.bring_in(anna.send())
    _label(ben, "K1", "new", pas=_passages(ben)[1])
    assert _offered(ben) == [2]
    _answer(ben, True)
    assert _rows(ben) == [("K1", "new"), ("K1", "two"), ("K2", "one")]


def test_a_merge_that_waits_is_followed_as_one_followed_at_once(abc):  # noqa: F811
    """Ben has both codes on one passage and rejected the one that stays. Anna merges the other into it, then renames it."""
    anna, ben, _carol = abc
    _book(ben, anna)
    _label(ben, "K1", "one")
    _label(ben, "K2", "two")
    _decide(ben, "K1", "accept")
    _decide(ben, "K2", "reject")
    _change(anna, merge=("K1", "K2"))
    ben.bring_in(anna.send())
    _change(anna, {"K2": "K8"})
    ben.bring_in(anna.send())
    assert _offered(ben) == [2]
    _answer(ben, True)
    assert _rows(ben) == [("K1", "one"), ("K8", "two")]
    assert [c for _p, c in _counted(ben)] == ["K8"]


def test_a_copy_made_from_a_file_with_a_waiting_change_follows_it(abc, tmp_path, monkeypatch):  # noqa: F811
    """Carol starts a copy from Ben's zip while Anna's rename waits for him: the question is his, and her labels go by the codebook."""
    anna, ben, carol = abc
    _offer_waits(anna, ben, lambda a, b: b.bring_in(a.send()))
    for scope in ("all", "shared"):
        join_zip(carol, ben, tmp_path / f"carol-{scope}", scope=scope)
        assert _offered(carol) == []
        _open(carol)
        assert _counted(carol) == _counted(ben) and ("K9", "Ben's") in _rows(carol)
    assert _offered(ben) == [1]


@pytest.mark.parametrize("minutes", [60, -60])
def test_a_file_sent_while_a_swap_waits_says_which_labels_it_is_about(abc, give, monkeypatch, minutes):  # noqa: F811
    """Carol swaps two names; it waits for Ben, whose clock is an hour off, and he uses one of the names again meanwhile. Anna takes
    Carol's file and then his: each of his labels stands under its own code there, and once he has followed nothing changes."""
    anna, ben, carol = abc
    _book(anna, ben, carol)
    with _Off(monkeypatch, minutes):
        _label(ben, "K1", "one")
        _change(carol, {"K1": "K2", "K2": "K1"})
        give(carol, ben)
        _label(ben, "K1", "new", pas=_passages(ben)[1])
        assert _offered(ben) == [1] and _rows(ben) == [("K1", "new"), ("K1", "one")]
    give(carol, anna)
    give(ben, anna)
    want = [("K1", "new"), ("K2", "one")]
    assert _rows(anna) == want
    _answer(ben, True)
    assert _rows(ben) == want
    give(ben, anna)
    assert _rows(anna) == want


@pytest.mark.parametrize("follow", [True, False])
def test_an_offer_an_earlier_version_made_can_still_be_answered(abc, follow):  # noqa: F811
    """It does not say which labels it is about; a rename that comes later joins it."""
    anna, ben, _carol = abc
    _offer_waits(anna, ben, lambda a, b: b.bring_in(a.send()))
    with ben:
        offer = ben.ws.meta("codebook_offers:cb")
        del offer["labels"]
        ben.ws.set_meta("codebook_offers:cb", offer)
    _change(anna, {"K9": "K10"})
    ben.bring_in(anna.send())
    assert _offered(ben) and _offered(ben)[0] >= 1
    anna.bring_in(ben.send())
    assert [c for _p, c in _counted(anna)] == ["K10"]
    _answer(ben, follow)
    assert [c for c, _n in _rows(ben)] == (["K10"] if follow else ["K1", "K10"] if ("K9", "Ben's") not in _rows(ben) else ["K1", "K10", "K9"])


# ---- old pairs are left alone -------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("how", ["rename", "merge"])
def test_a_label_of_a_removed_code_under_a_name_used_before_comes_back(abc, how):  # noqa: F811
    """K1 is renamed K9 (or merged into it). A new K1 is made, used on a passage that has K9 as well, and removed. Opening the
    project deletes nothing, and *Bring it back* gives the code its label."""
    anna, _ben, _carol = abc
    _book(anna, codes=("K1", "K9") if how == "merge" else ("K1", "K2"))
    _label(anna, "K1", "first")
    _change(anna, **({"merge": ("K1", "K9")} if how == "merge" else {"names": {"K1": "K9"}}))
    _change(anna, new=["K1"])
    _label(anna, "K1", "of the new K1")
    _change(anna, drop=["K1"])
    _open(anna)
    assert _rows(anna) == [("K1", "of the new K1"), ("K9", "first")]
    _change(anna, back="K1")
    assert [c for _p, c in _counted(anna)] == ["K1", "K9"]


def test_a_pair_from_before_is_not_mended(abc, tmp_path):  # noqa: F811
    """A copy that got its second label from an earlier version: nothing tells it from a label someone kept, so it stays. It counts
    nowhere."""
    anna, ben, _carol = abc
    _book(anna, ben)
    _label(ben, "K1")
    anna.bring_in(ben.send())
    _change(anna, {"K1": "K9"})
    ben.bring_in(anna.send())
    with ben, ben.ws.connect() as cx:
        r = dict(ben.ws.query("SELECT * FROM labels")[0])
        r.update(code="K1", label_id=profile.label_id("cb", r["passage_id"], "K1", "person"))
        cx.execute(f"INSERT INTO labels({','.join(r)}) VALUES ({','.join('?' * len(r))})", list(r.values()))
    _open(ben)
    anna.bring_in(ben.send())
    for p in (anna, ben):
        assert [c for c, _n in _rows(p)] == ["K1", "K9"] and [c for _p, c in _counted(p)] == ["K9"]


# ---- three people, any order ----------------------------------------------------------------------------------------------------------------
LONG = os.environ.get("ENLENS_LONG_RANDOM") == "1"
SEEDS = int(os.environ.get("ENLENS_RENAME_SEEDS") or (200 if LONG else 24 if os.environ.get("CI") else 4))
FIRST = int(os.environ.get("ENLENS_RENAME_FIRST") or 0)
NAMES = ("K1", "K2", "K3", "K4", "K5")


def _team_of(people_, seed: int, mp, undo: bool) -> None:
    """A random program: three people whose clocks differ label, agree, change the codebook and exchange files. One rule keeps the
    codebook itself out of the question (two people who change one code at the same time each keep their wording): it is changed only
    in a copy that has its last version. Whoever is asked to follow does, at once or much later.

    What each person did is known by the code's own id. After everyone has everything, every copy counts each label a person made
    once, under the name its code has by then (or the code it went into), and holds every agreement on it."""
    rnd = random.Random(seed)
    anna, *_ = people_
    _book(anna, *people_[1:], codes=("K1", "K2", "K3"))
    clocks = {p.name: _Off(mp, rnd.choice((-90, -30, 0, 30, 90))) for p in people_}
    pages = _passages(anna)[:3]
    newest = {p.name for p in people_}          # who has the codebook's last version
    made: set[tuple[str, str]] = set()          # (passage, the id of the code) of every label a person made
    agreed: set[tuple[str, str, str]] = set()   # ... and (who, passage, code) of every agreement
    into: dict[str, str] = {}                   # a merged code -> the code it went into
    log = []

    def codes(p) -> dict[str, str]:
        with p:
            return {c["code"]: c["uid"] for c in codebooks.state_of(p.ws, "cb")["codes"]}

    def held(p) -> list[tuple[str, str, str]]:
        """(label, passage, code id) of the labels in `p`'s copy that count and came by no merge."""
        at = codes(p)
        with p:
            return sorted((r[0], r[1], at[r[2]]) for r in p.ws.query("SELECT label_id, passage_id, code FROM labels WHERE "
                                                                     "merged_from IS NULL") if r[2] in at)

    def answer(p) -> None:
        if _offered(p):
            log.append((p.name, "follows"))
            _answer(p, True)

    def give(a, b) -> None:
        log.append((a.name, "->", b.name))
        b.bring_in(a.send())
        if a.name in newest:
            newest.add(b.name)

    for _ in range(14):
        p = rnd.choice(people_)
        what = rnd.choice(("label", "label", "agree", "change", "change", "give", "give", "give", "answer"))
        with clocks[p.name]:
            if what == "label":
                (name, uid), pas = rnd.choice(sorted(codes(p).items())), rnd.choice(pages)
                with p:
                    there = p.ws.scalar("SELECT merged_from FROM labels WHERE label_id=?", (profile.label_id("cb", pas, name, "person"),))
                if there is None:   # (one that came by a merge would be written over, and nothing would come back)
                    log.append((p.name, "labels", name, pages.index(pas)))
                    _label(p, name, f"{p.name}", pas=pas)
                    made.add((pas, uid))
            elif what == "agree" and held(p):
                lid, pas, uid = rnd.choice(held(p))
                log.append((p.name, "agrees", pages.index(pas), uid))
                with p:
                    profile.set_label(p.ws, lid, "accept")
                agreed.add((p.id, pas, uid))
            elif what == "change" and p.name in newest:
                at = codes(p)
                have, free = sorted(at), [n for n in NAMES if n not in at]
                a, b = rnd.sample(have, 2) if len(have) > 1 else (have[0], None)
                op = rnd.choice(("rename", "rename", "swap", "add", "merge", "undo" if undo else "rename"))
                try:
                    if op == "rename" and free:
                        _change(p, {a: rnd.choice(free)})
                    elif op == "swap" and b:
                        _change(p, {a: b, b: a})
                    elif op == "add" and free:
                        _change(p, new=[rnd.choice(free)])
                    elif op == "merge" and b and len(have) > 2:
                        _change(p, merge=(a, b))
                        into[at[a]] = at[b]
                    elif op == "undo" and into:
                        back = rnd.choice(sorted(into))
                        with p:
                            gone = codebooks.frameworks.get("cb", p.ws).meta["removed"][back]["code"]
                            st = codebooks.state_of(p.ws, "cb")
                            codebooks.save(p.ws, "cb", {**st, "codes": st["codes"] + [{**_code(gone), "uid": back}]})
                        into.pop(back)
                    else:
                        continue
                except ValueError:   # a name that labels wait under
                    continue
                log.append((p.name, op, a, b, sorted(codes(p))))
                newest.clear()
                newest.add(p.name)
            elif what == "give":
                give(p, rnd.choice([q for q in people_ if q is not p]))
            elif what == "answer":
                answer(p)
    for _ in range(3):
        for a, b in rnd.sample(list(itertools.permutations(people_, 2)), 6):
            give(a, b)
            if rnd.random() < 0.5:
                answer(b)
    for p in people_:
        answer(p)
    for a, b in itertools.permutations(people_, 2):
        give(a, b)
    said = "\n".join(map(str, log))
    name_of = {u: n for n, u in codes(anna).items()}

    def now_(uid: str) -> str:
        while uid in into:
            uid = into[uid]
        return name_of[uid]

    want = sorted({(pas, now_(uid)) for pas, uid in made})
    for p in people_:
        assert not _offered(p), said
        assert _counted(p) == want, f"{p.name}\n{said}"
        assert not [c for c, _n in _rows(p) if c.startswith("~")], said
        with p:
            got = {(r[0] or p.id, r[1], r[2]) for r in p.ws.query(
                "SELECT r.person_id, l.passage_id, l.code FROM reviews r JOIN labels l ON l.label_id=r.item_id")}
            assert not p.ws.scalar("SELECT COUNT(*) FROM reviews WHERE item_kind='label' AND item_id NOT IN "
                                   "(SELECT label_id FROM labels)"), said
        lost = {(who, pas) for who, pas, _u in agreed} - {(who, pas) for who, pas, _c in got}
        assert not lost, f"{p.name} {lost}\n{said}"


@pytest.mark.parametrize("seed", range(FIRST, FIRST + SEEDS))
def test_whatever_the_order_every_label_counts_once_under_its_code(abc, monkeypatch, seed):  # noqa: F811
    _team_of(abc, seed, monkeypatch, undo=seed % 2 == 1)
