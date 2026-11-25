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
