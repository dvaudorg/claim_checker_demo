"""Hunt, phase 2, F5: a log entry names a document by its id, and each copy fills in its own title.

The research log's words name a document by the title it has outside the copy of the person who renamed it (what
`sharing.shared_title` gives), and `research_log.doc_refs` marks each span of the words that names a document. What is
shown fills in the title the document has in *this* copy. Nothing stored holds a title a person gave a document.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from enlens_claims import bibliography, ingest, researchlog
from enlens_claims.store import Workspace

DEMO = Path(__file__).resolve().parents[1] / "tools" / "demo_corpus"
MINE = "Anna's private name for it"


@pytest.fixture
def demo(tmp_path) -> Workspace:
    ws = Workspace.create(tmp_path / "ws")
    ingest.ingest(ws, [DEMO])
    return ws


def _docs(ws: Workspace, n: int = 2) -> list[tuple[str, str]]:
    return [tuple(r) for r in ws.query("SELECT doc_id, title FROM documents ORDER BY doc_id LIMIT ?", (n,))]


def _stored(ws: Workspace, eid: str) -> dict:
    return dict(ws.query("SELECT * FROM research_log WHERE entry_id=?", (eid,))[0])


def test_an_entry_shows_the_title_the_document_has_in_this_copy(demo):
    """The words stored name the shared title; the spans say where; what is shown has this copy's title."""
    (a, ta), (b, tb) = _docs(demo)
    with demo.connect() as cx:
        eid = researchlog.record(cx, "document-role", researchlog.text(
            "Marked ", researchlog.Doc(a), " and ", researchlog.Doc(b), " as working documents."), "document", a, ta)
    row = _stored(demo, eid)
    assert row["text"] == f"Marked {researchlog.quoted(ta)} and {researchlog.quoted(tb)} as working documents."
    refs = json.loads(row["doc_refs"])
    assert [r[2] for r in refs] == [a, b] and row["text"][refs[0][0]:refs[0][1]] == researchlog.quoted(ta)
    bibliography.set_title(demo, a, MINE)
    shown = researchlog.entry(demo, eid)
    assert shown["text"] == f"Marked {researchlog.quoted(MINE)} and {researchlog.quoted(tb)} as working documents."
    assert shown["title"] == MINE  # the subject's title, likewise
    assert _stored(demo, eid)["text"] == row["text"]  # what is stored is not changed by a rename
    assert MINE in researchlog.markdown(demo, "p") and MINE in json.dumps(researchlog.table(demo))


def test_a_document_not_in_this_copy_keeps_the_stored_title(demo):
    (a, ta), _ = _docs(demo)
    with demo.connect() as cx:
        eid = researchlog.record(cx, "document-role", researchlog.text("Marked ", researchlog.Doc("not-here", title="Far away"),
                                                                       " as theory."), "document", "not-here", "Far away")
        row = cx.execute("SELECT text, title, doc_refs FROM research_log WHERE entry_id=?", (eid,)).fetchone()
    assert row[0] == "Marked “Far away” as theory." and row[1] == "Far away" and json.loads(row[2])
    assert researchlog.entry(demo, eid)["text"] == "Marked “Far away” as theory."


@pytest.mark.parametrize("refs", ["[[0, 3, \"%s\", 120]]", "[[6, 9, \"%s\", 120]]", "[[-4, 8, \"%s\", 120]]",
                                  "[[2, 400, \"%s\", 120]]", "[[\"a\", \"b\", \"%s\", 1]]", "[[1]]", "{\"a\": 1}",
                                  "not json", "[[0, 8, 17, 120]]"])
def test_a_span_that_is_not_a_quoted_title_is_ignored(demo, refs):
    """A tampered or stale span (not around a quoted string, out of range, not text) never changes the words."""
    (a, ta), _ = _docs(demo)
    bibliography.set_title(demo, a, MINE)
    with demo.connect() as cx:
        eid = researchlog.record(cx, "document-role", "Marked it as theory.", "document", a, ta)
        cx.execute("UPDATE research_log SET doc_refs=? WHERE entry_id=?", (refs.replace("%s", a) if "%s" in refs else refs, eid))
    shown = researchlog.entry(demo, eid)
    assert shown["text"] == "Marked it as theory."


def test_two_spans_overlapping_are_not_both_taken(demo):
    (a, ta), (b, tb) = _docs(demo)
    bibliography.set_title(demo, a, MINE)
    with demo.connect() as cx:
        eid = researchlog.record(cx, "document-role", researchlog.text("Marked ", researchlog.Doc(a), " as theory."),
                                 "document", a, ta)
        s, e, _, n = json.loads(cx.execute("SELECT doc_refs FROM research_log WHERE entry_id=?", (eid,)).fetchone()[0])[0]
        cx.execute("UPDATE research_log SET doc_refs=? WHERE entry_id=?",
                   (json.dumps([[s, e, a, n], [s + 1, e, b, n]]), eid))
    assert researchlog.entry(demo, eid)["text"] == f"Marked {researchlog.quoted(MINE)} as theory."


# ---- every entry that names a document names it by id --------------------------------------------------------------
from owner_helpers import add_doc  # noqa: E402
from test_hunt1_merge import _first_doc, abc  # noqa: E402,F401  (fixture)

A1, A2 = "Anna's private name for the desalination study", "Anna's private name for the jobs study"
B1 = "Ben's own name for the desalination study"


def _role_one(p, d1, d2, tmp):
    from enlens_claims import docrole

    docrole.set_role(p.ws, d1, "theory")


def _role_many(p, d1, d2, tmp):
    from enlens_claims import docrole

    docrole.set_roles(p.ws, [d1, d2], "working")


def _mark(p, d1, d2, tmp):
    from enlens_claims import docrole

    docrole.set_nonscientific(p.ws, d1, True)


def _access_one(p, d1, d2, tmp):
    from enlens_claims import access

    access.set_documents(p.ws, [d1], setting="local")


def _access_many(p, d1, d2, tmp):
    from enlens_claims import access

    access.set_documents(p.ws, [d1, d2], setting="none")


def _providers(p, d1, d2, tmp):
    from enlens_claims import access

    access.set_documents(p.ws, [d1], allow=["anthropic"])


def _removed(p, d1, d2, tmp):
    p.ws.remove_document(d1, why="a duplicate")


def _theory_codebook(p, d1, d2, tmp):
    from enlens_claims import codebooks, docrole

    docrole.set_roles(p.ws, [d1, d2], "theory")
    codebooks.create(p.ws, "project", "Theory codes", "theory", {
        "codes": [{"code": "Salinity", "source_doc": d1}, {"code": "Jobs", "source_doc": d2}], "doc_ids": [d1, d2]})


KINDS = {"role-one": _role_one, "role-many": _role_many, "mark": _mark, "access-one": _access_one,
         "access-many": _access_many, "providers": _providers, "removed": _removed}
# the kinds whose words name the first document (the others name it in the subject's title only, or not at all)
NAMES_IT = {"role-many", "access-one", "providers", "removed"}


def _rows_without_notes(p) -> dict[str, dict]:
    with p:
        return {r["entry_id"]: dict(r) for r in p.ws.query("SELECT * FROM research_log WHERE kind != 'document-title'")}


def _page(p, ids) -> dict[str, dict]:
    with p:
        return {e["entry_id"]: e for e in researchlog.entries(p.ws)["entries"] if e["entry_id"] in ids}


@pytest.mark.parametrize("kind", sorted(KINDS))
def test_an_entry_about_renamed_documents_holds_no_title_a_person_gave(abc, tmp_path, kind):
    """Anna renames two documents and does what writes about them in the log. What is stored holds neither of her
    titles, in any column; her page names them as she does; Ben's copy, brought from hers, holds the same rows, and
    his page names the document by the title it has in his copy: the shared one, then his own rename of it."""
    anna, ben, carol = abc
    d1, d2 = _first_doc(anna), _first_doc(anna, "jobs")
    with anna:
        bibliography.set_title(anna.ws, d1, A1)
        bibliography.set_title(anna.ws, d2, A2)
    before = set(_rows_without_notes(anna))
    with anna:
        KINDS[kind](anna, d1, d2, tmp_path)
    rows = {k: v for k, v in _rows_without_notes(anna).items() if k not in before}
    assert rows, kind
    for row in rows.values():
        assert not [c for c, v in row.items() if A1 in str(v) or A2 in str(v)], row
        assert row["doc_refs"] is not None
    with ben:
        shared = ben.ws.scalar("SELECT title FROM documents WHERE doc_id=?", (d1,))
    words = " ".join(e["text"] for e in _page(anna, rows).values())
    gone = kind == "removed"  # (a document her copy no longer holds is named by the title stored: the shared one)
    assert (A1 in words) == (kind in NAMES_IT and not gone), words
    assert {e["title"] for e in _page(anna, rows).values() if e["subject_id"] == d1} <= {shared if gone else A1}
    ben.bring_in(anna.send())
    got = _rows_without_notes(ben)
    for k, row in rows.items():
        assert {c: v for c, v in got[k].items() if c != "app_version"} == {c: v for c, v in row.items() if c != "app_version"}
    words = " ".join(e["text"] for e in _page(ben, rows).values())
    assert A1 not in words and A2 not in words and ((shared in words) == (kind in NAMES_IT))
    if gone:  # (Ben's copy took the removal: the document is not there to rename)
        return
    with ben:
        bibliography.set_title(ben.ws, d1, B1)
    words = " ".join(e["text"] for e in _page(ben, rows).values())
    assert (B1 in words) == (kind in NAMES_IT) and shared not in words.replace(B1, "") and A1 not in words
    assert {e["title"] for e in _page(ben, rows).values() if e["subject_id"] == d1} <= {B1}
    for k, row in rows.items():
        assert _rows_without_notes(ben)[k]["text"] == row["text"]  # what is stored does not change with a rename


def test_the_entry_of_a_document_added_names_it_by_id(abc, tmp_path):
    """The entry for documents added quotes up to five titles and holds each in its data: stored with the title as read,
    shown with the title the document has in this copy once it is renamed."""
    anna, ben, carol = abc
    new = add_doc(anna, tmp_path, "interview")
    with anna:
        eid = anna.ws.scalar("SELECT entry_id FROM research_log WHERE kind='documents-added' ORDER BY rowid DESC LIMIT 1")
        read = anna.ws.scalar("SELECT title FROM documents WHERE doc_id=?", (new,))
        bibliography.set_title(anna.ws, new, A1)
        row = _stored(anna.ws, eid)
        assert A1 not in json.dumps(row) and read in row["text"]
        assert json.loads(row["data_json"])["documents"][0]["title"] == read
        assert researchlog.entry(anna.ws, eid)["text"] == f"Added 1 document: {researchlog.quoted(A1, 80)}."
