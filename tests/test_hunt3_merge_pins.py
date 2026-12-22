"""What a colleague's file does today in three cases, written down so that a change of it is seen: the references of a document
(it, the plant) come in only where there are none, a shared item its owner removes, and a mark by someone else than the owner
that a shared item was taken back."""
from __future__ import annotations

import pytest
from test_authorship import _forge
from test_hunt1_merge import _first_doc, abc  # noqa: F401  (fixture)
from test_hunt15_merge import FAR, _note, _state, _theme_run

from enlens_claims import (
    claimcheck,
    codebooks,
    frameworks,
    notes,
    researchlog,
    sharing,
    themes,
)
from enlens_claims.llm import BaselineBackend

CLAIM = "Seawater desalination adds little to the cost of hydrogen."


def _check(p) -> str:
    with p:
        hid = claimcheck.check_hypothesis(p.ws, CLAIM, BaselineBackend(), "baseline", k=2)
        sharing.share(p.ws, [{"kind": "check", "key": hid}])
    return hid


def _held(p, table: str, col: str, key: str) -> bool:
    with p:
        return bool(p.ws.scalar(f"SELECT 1 FROM {table} WHERE {col}=?", (key,)))


def test_a_documents_references_come_in_only_where_this_copy_has_none(abc):  # noqa: F811
    """The references of one document are one reading: a colleague's come in whole or not at all, never chain by chain."""
    anna, ben, _carol = abc

    def follow(p, doc: str, *chains) -> None:
        with p, p.ws.connect() as cx:
            pid = cx.execute("SELECT passage_id FROM passages WHERE doc_id=? ORDER BY passage_id LIMIT 1", (doc,)).fetchone()[0]
            cx.executemany("INSERT INTO mentions(doc_id, chain_id, start, end, text, is_named, source, model, passage_id, window) "
                           "VALUES (?,?,?,?,?,0,'model','stand-in',?,'w')", [(doc, n, n, n + 5, text, pid) for n, text in chains])

    def has(p, doc: str) -> list:
        with p:
            return [r[0] for r in p.ws._conn().execute("SELECT text FROM mentions WHERE doc_id=? ORDER BY chain_id", (doc,))]

    one = _first_doc(anna)
    with anna:
        other = anna.ws.scalar("SELECT doc_id FROM passages WHERE doc_id != ? LIMIT 1", (one,))
    for doc in (one, other):
        follow(anna, doc, (1, "the plant"), (2, "it"))
    follow(ben, one, (1, "this plant"))
    for _ in range(2):
        ben.bring_in(anna.send())
        assert has(ben, one) == ["this plant"]                 # Ben's own reading: Anna's second chain does not join it
        assert has(ben, other) == ["the plant", "it"]


def test_an_owners_removal_withdraws_only_their_checks_and_themes(abc):  # noqa: F811
    """Ben holds what Anna shared; she removes all of it. Her check and her themes stay in his copy, marked taken back, and so go
    no further through it. Her codebook stays there as it was, shared. Her note and her log entry are her own words: they
    leave his copy too (their marks stay as they were)."""
    anna, ben, _carol = abc
    hid, nid = _check(anna), _note(anna)
    with anna:
        run = _theme_run(anna.ws)
        eid = researchlog.add(anna.ws, "Met the water board.")["entry_id"]
        codebooks.create(anna.ws, "water", "Water", "project", "csv", {"csv": "code,description\nA,aaa\nB,bbb\n"})
        sharing.share(anna.ws, [{"kind": "themes", "key": run}, {"kind": "log", "key": eid}, {"kind": "codebook", "key": "water"}])
    items = [("check", hid), ("themes", run), ("note", nid), ("log", eid), ("codebook", "water")]
    ben.bring_in(anna.send())
    assert [_state(ben, *it) for it in items] == ["shared"] * 5
    with anna:
        claimcheck.delete_hypothesis(anna.ws, hid)
        themes.delete_run(anna.ws, run)
        notes.remove(anna.ws, nid)
        researchlog.remove(anna.ws, eid)
        codebooks.remove(anna.ws, "water")
    rep = ben.bring_in(anna.send())
    assert [_state(ben, *it) for it in items] == ["withdrawn", "withdrawn", "shared", "shared", "shared"]
    assert len(rep["shares"]["withdrawn"]) == 2
    assert _held(ben, "hypotheses", "hyp_id", hid) and _held(ben, "theme_runs", "run_id", run)
    assert not _held(ben, "notes", "note_id", nid) and not _held(ben, "research_log", "entry_id", eid)
    with ben:
        assert set(frameworks.get("water", ben.ws).codes) == {"A", "B"}


@pytest.mark.parametrize("at", ["2020-01-01T00:00:00+00:00", FAR])
def test_a_mark_by_someone_else_that_a_shared_check_was_taken_back_keeps_it_out_of_that_file_only(abc, tmp_path, at):  # noqa: F811
    """Carol's file holds Anna's shared check and a mark, in Carol's name, that it was taken back. Ben does not get the check
    from that file (the mark only blocks, which is the safe side), and gets it from Anna's own."""
    anna, ben, carol = abc
    hid = _check(anna)
    carol.bring_in(anna.send())
    forged = _forge(carol.send(), tmp_path / "carol-marked.zip",
                    ("UPDATE shares SET state='withdrawn', by=?, at=?, title=NULL WHERE kind='check' AND key=?",
                     (carol.id, at, hid)))
    rep = ben.bring_in(forged)
    assert not _held(ben, "hypotheses", "hyp_id", hid) and rep["shares"]["withheld"] == [CLAIM]
    ben.bring_in(anna.send())
    assert _held(ben, "hypotheses", "hyp_id", hid) and _state(ben, "check", hid) == "shared"
