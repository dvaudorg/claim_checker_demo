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
