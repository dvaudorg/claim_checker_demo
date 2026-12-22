"""Where each person's word on a label stands, with whose quote and note: after a document is read again and its passages split or
join, after *Undo* of a change to a colleague's label, and after somebody agreed with a choice that changed later. Random programs
are in test_hunt3_who_chose_random.py."""
from __future__ import annotations

import json
import sqlite3
import zipfile

import pytest
from owner_more_helpers import join_zip, small_project, zips
from test_hunt1_merge import abc  # noqa: F401  (fixture)
from test_hunt3_mixed import _doc, _said, _swap
from test_hunt3_renames import _book, _passages
from test_hunt3_who_chose import MAIN, MENTIONED, _counts, _decide, _label, _lid, _old, ticks  # noqa: F401  (ticks: a fixture)
from test_shared_folder import _round, shared_dir  # noqa: F401  (fixture)
from test_shared_projects import Person

from enlens_claims import choices, flexiconc_export, ingest, mixed, ownership, people, profile, qdpx, reread
from enlens_claims.store import change_config
from enlens_claims.sync import folder

# three words of the first half of the document, and of the second
ANNAS, BENS, CAROLS = "Seawater desalination adds little", "Operators in the study", "The energy needed to desalinate"


def _team(tmp_path, monkeypatch) -> tuple[Person, ...]:
    """Three people, one document, read by an earlier reader."""
    team = anna, *others = [Person(tmp_path, n, monkeypatch) for n in ("Anna", "Ben", "Carol")]
    small_project(anna, tmp_path / "anna-project", keys=("desalination",), reader=1)
    for p in others:
        join_zip(p, anna, tmp_path / f"{p.name}-project")
    return tuple(team)


def _add(p, pas: int, quote: str, relevance: str = MAIN) -> None:
    with p:
        profile.add_label(p.ws, "cb", _passages(p)[pas], "K1", relevance=relevance, quote=quote, note=f"{p.name} on {quote}")


def _read_again(p) -> None:
    with p:
        doc = p.ws.scalar("SELECT doc_id FROM documents")
        if p.ws.scalar("SELECT reader FROM documents") != ingest.READER:
            reread.move(p.ws, doc, p.id)


def _exchange(way: str, team, rounds: int = 2) -> None:
    if way == "zip":
        zips(*team, rounds=rounds)
        return
    for _ in range(rounds + 1):
        for p in team:
            _round(p)
            with p:
                for d in ownership.moves_due(p.ws):
                    ownership.move_now(p.ws, d)


def _held(p, team) -> dict[int, dict[str, str]]:
    """{passage: {person: what they chose}} of K1 in this copy, and that no quote or note stands beside another person's word."""
    names, out = {x.id: x.name for x in team}, {}
    with p:
        for i, pid in enumerate(_passages(p)):
            row = choices.label_row(p.ws._conn(), profile.label_id("cb", pid, "K1", "person"))
            if row is None:
                continue
            cs = choices.read(p.ws._conn(), "cb", row["label_id"])
            out[i] = {names[who]: c["v"][0] for who, c in cs.items()}
            text = p.ws.scalar("SELECT text FROM passages WHERE passage_id=?", (pid,))
            assert row["quote"] in text and row["reason"].endswith(f" on {row['quote']}"), (p.name, i, row["quote"], row["reason"])
            assert row["reason"].split()[0] in {names[who] for who, c in cs.items() if c["at"] == row["created_at"]}, (p.name, i)
    return out


def _row(p, code: str = "K1", pas: int = 0) -> tuple:
    with p:
        r = choices.label_row(p.ws._conn(), _lid(p, code, pas))
    return tuple(r[c] for c in ("relevance", "quote", "start", "end", "reason"))


def test_your_own_word_never_differs_from_a_label_without_a_name(abc):  # noqa: F811
    anna, ben, _carol = abc
    _book(anna, ben)
    for code in ("K1", "K2"):
        _label(anna, MAIN, code)
    _old(anna)
    ben.bring_in(anna.send())
    _label(ben, MAIN, pas=1)
    anna.bring_in(ben.send())                   # (she works in a team)
    _decide(anna, "reject")                     # (removed long ago, on an older version)
    _decide(anna, "change", MENTIONED, "K2")
    _old(ben)
    assert (_said(anna), _said(anna, "K2")) == (None, None) and (_counts(anna), _counts(anna, "K2")) == (None, MENTIONED)
    _decide(ben, "change", MENTIONED)
    anna.bring_in(ben.send())                   # a colleague's word against it makes it Mixed, and the box shows all three
    assert _said(anna) == {"you": "not this code", "Ben": "mentioned", "in this copy": "main topic"}


def test_removing_a_document_does_not_look_through_every_setting(abc, monkeypatch):  # noqa: F811
    """(It took minutes in a project of thousands of labels.)"""
    anna, ben, _carol = abc
    _book(anna, ben)
    _label(anna)
    run: list[str] = []
    with anna:
        cx = anna.ws._conn()
        cx.set_trace_callback(run.append)
        try:
            anna.ws.remove_document(_doc(anna))
        finally:
            cx.set_trace_callback(None)
        whole = []
        for sql in {s for s in run if s.startswith("DELETE") and "meta" in s}:
            for r in cx.execute("EXPLAIN QUERY PLAN " + sql):
                if r[3].startswith(("SCAN meta", "SCAN m ")) or r[3] == "SCAN m":
                    whole.append((sql, r[3]))
        assert run and not whole
        assert not choices.kept(cx, "cb")


def test_a_document_read_again_takes_its_labels_along_into_the_folder(tmp_path, monkeypatch, shared_dir):  # noqa: F811
    """A colleague puts one's bundles on top of each other: a document of the new reading with labels of the older one, whose
    passages have the same ids, had them on passages they were never given to."""
    team = anna, ben, carol = _team(tmp_path, monkeypatch)
    _book(anna, ben, carol)
    for p in team:
        with p:
            folder.set_folder(p.ws, str(shared_dir))
    _add(ben, 0, BENS)
    _exchange("folder", team)
    _read_again(anna)
    _round(anna)
    _read_again(ben)
    _round(ben)             # (his labels are as Anna's file has them by now)
    bundles = []
    for f in sorted(next(d for d in shared_dir.rglob(ben.id) if d.is_dir()).glob("bundles/*.zip")):
        with zipfile.ZipFile(f) as z:
            bundles.append(json.loads(z.read("bundle.json")))
    was = None
    for b in bundles:
        for d in b["documents"]:
            if was and d["text_fp"] != was:
                assert [i["key"] for i in b["items"]] == ["cb"]
            was = d["text_fp"]
    assert was != bundles[0]["documents"][0]["text_fp"]
    _exchange("folder", team)
    assert [_held(p, team) for p in team] == [{1: {"Ben": MAIN}}] * 3
