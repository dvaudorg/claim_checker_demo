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
from test_codebook_from_theory import project  # noqa: E402,F401  (fixture)
from test_shared_folder import shared_dir  # noqa: E402,F401  (fixture)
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
    gone = kind == "removed"  # (her copy keeps her title of a document it no longer holds, from her notes of the renames)
    assert (A1 in words) == (kind in NAMES_IT), words
    assert {e["title"] for e in _page(anna, rows).values() if e["subject_id"] == d1} <= {A1}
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


# ---- codebooks: a group made from a theory document, an example's place -----------------------------------------------
from enlens_claims import codebooks, sharing  # noqa: E402
from owner_helpers import TEXTS  # noqa: E402


def _files(p, name: str) -> dict[str, str]:
    with p:
        root = Path(p.ws.root) / "frameworks"
    return {f.suffix: f.read_text(encoding="utf-8") for f in sorted(root.glob(name + ".*")) if f.suffix in (".csv", ".json")}


def _theory_codes(anna) -> tuple[str, str]:
    d1, d2 = _first_doc(anna), _first_doc(anna, "jobs")
    with anna:
        bibliography.set_title(anna.ws, d1, A1)
        bibliography.set_title(anna.ws, d2, A2)
        codebooks.create(anna.ws, "theory_codes", "Theory codes", start="theory", source={
            "doc_ids": [d1, d2], "codes": [{"code": "Brine", "description": "salt", "source_doc": d1},
                                           {"code": "Wages", "description": "pay", "source_doc": d2}]})
        sharing.share(anna.ws, [{"kind": "codebook", "key": "theory_codes"}])
    return d1, d2


def _group_names(p) -> list[str]:
    with p:
        return [g["group_name"] for g in codebooks.load(p.ws, "theory_codes")["groups"]]


def test_a_group_made_from_a_theory_document_names_it_by_id(abc):
    """A codebook made from two theory documents has a group for each, named after it. The files hold the title
    each document has outside the copy of the person who renamed it, and say which document it is (`doc_id`,
    `project`); the editor shows this copy's title of it."""
    anna, ben, carol = abc
    d1, d2 = _theory_codes(anna)
    with ben:
        shared = [ben.ws.scalar("SELECT title FROM documents WHERE doc_id=?", (d,)) for d in (d1, d2)]
    files = _files(anna, "theory_codes")
    assert A1 not in files[".csv"] + files[".json"] and A2 not in files[".csv"] + files[".json"]
    assert shared[0] in files[".csv"] and shared[1] in files[".csv"]
    groups = json.loads(files[".json"])["groups"]
    assert [g["doc_id"] for g in groups] == [d1, d2] and all(g["project"] for g in groups)
    assert [g["group_name"] for g in groups] == shared
    assert _group_names(anna) == [A1, A2]


def test_groups_go_to_a_colleague_and_back_unchanged(abc):
    """Anna's codebook goes to Ben and his copy goes back to her: the files are the same bytes in both copies, so
    nothing is new or updated, and her page still names the groups as she does. Ben's names them by his own title
    of the document, or the shared one."""
    anna, ben, carol = abc
    d1, d2 = _theory_codes(anna)
    with ben:
        shared = [ben.ws.scalar("SELECT title FROM documents WHERE doc_id=?", (d,)) for d in (d1, d2)]
    ben.bring_in(anna.send())
    assert _files(ben, "theory_codes") == _files(anna, "theory_codes")
    assert _group_names(ben) == shared
    rep = anna.bring_in(ben.send())
    assert rep["codebooks"]["updated"] == [] and not rep["codebooks"]["new"], rep["codebooks"]
    assert _group_names(anna) == [A1, A2]
    with ben:
        bibliography.set_title(ben.ws, d2, B1)
    assert _group_names(ben) == [shared[0], B1]
    assert _files(ben, "theory_codes") == _files(anna, "theory_codes")


def test_saving_a_codebook_keeps_a_group_linked_unless_it_was_renamed_by_hand(abc):
    """The editor's state has this copy's title of the document as the group's name. A save that leaves it keeps the link
    and stores the shared title; a name changed by hand is the person's: it is stored as typed, with no link."""
    anna, ben, carol = abc
    d1, d2 = _theory_codes(anna)
    with anna:
        st = codebooks.load(anna.ws, "theory_codes")
        codebooks.save(anna.ws, "theory_codes", st)
    files = _files(anna, "theory_codes")
    assert A1 not in files[".csv"] + files[".json"]
    assert [g.get("doc_id") for g in json.loads(files[".json"])["groups"]] == [d1, d2]
    with anna:
        st = codebooks.load(anna.ws, "theory_codes")
        st["groups"][0]["group_name"] = "Brine theory"
        codebooks.save(anna.ws, "theory_codes", st)
    files = _files(anna, "theory_codes")
    groups = json.loads(files[".json"])["groups"]
    assert groups[0]["group_name"] == "Brine theory" and "doc_id" not in groups[0] and groups[1]["doc_id"] == d2
    assert "Brine theory" in files[".csv"] and A2 not in files[".csv"]
    with anna:
        bibliography.set_title(anna.ws, d1, "Brine theory")  # (a title that happens to be the name: still no link)
    assert _group_names(anna) == ["Brine theory", A2]


def test_a_code_named_like_a_document_is_left_alone(abc):
    """A code, and a group named by hand, that are called what a document is called now are never taken for it, by
    the log or by a codebook file."""
    anna, ben, carol = abc
    d1 = _first_doc(anna)
    with anna:
        bibliography.set_title(anna.ws, d1, "Salinity")
        codebooks.create(anna.ws, "water", "Water", "project", "fresh")
        st = codebooks.load(anna.ws, "water")
        st["groups"] = [{"group": "1", "group_name": "Salinity"}]
        st["codes"] = [{"uid": "", "code": "Salinity", "description": "salt in water", "group": "1", "keywords": [],
                        "examples": []}]
        codebooks.save(anna.ws, "water", st)
        sharing.share(anna.ws, [{"kind": "codebook", "key": "water"}])
        with anna.ws.connect() as cx:
            researchlog.record(cx, "code-note", "Looked at the code “Salinity”.", "code", "Salinity", "Salinity",
                               data={"code": "Salinity"})
    ben.bring_in(anna.send())
    for p in (anna, ben):
        files = _files(p, "water")
        assert json.loads(files[".json"])["groups"] == [{"group": "1", "group_name": "Salinity"}], files
        with p:
            row = p.ws.query("SELECT text, title, data_json FROM research_log WHERE kind='code-note'")[0]
        assert tuple(row) == ("Looked at the code “Salinity”.", "Salinity", '{"code": "Salinity"}')


def test_an_example_names_its_document_by_id(abc):
    """REVIEW-A2 2: an example kept in a codebook says where its quote was found. The title stored is the shared one;
    the editor fills in this copy's by the document's id; no file of the codebook, in a zip of what is shared or in a
    colleague's copy, holds the title Anna gave the document."""
    import zipfile

    from enlens_claims import bundle

    anna, ben, carol = abc
    d1 = _first_doc(anna)
    quote = "Seawater desalination adds little to the cost of electrolytic hydrogen in arid export regions."
    with anna:
        shared = anna.ws.scalar("SELECT title FROM documents WHERE doc_id=?", (d1,))
        bibliography.set_title(anna.ws, d1, "Quokka privately named")
        codebooks.create(anna.ws, "water", "Water", "project", "fresh")
        st = codebooks.load(anna.ws, "water")
        st["groups"] = [{"group": "1", "group_name": "Water"}]
        st["codes"] = [{"uid": "", "code": "Salt", "description": "salt", "group": "1", "keywords": [],
                        "examples": [{"quote": quote}]}]
        codebooks.save(anna.ws, "water", st)
        sharing.share(anna.ws, [{"kind": "codebook", "key": "water"}])
        ex = codebooks.load(anna.ws, "water")["codes"][0]["examples"][0]
        assert ex["doc_id"] == d1 and ex["title"] == "Quokka privately named"
        # the person saves the editor's state again, as it was shown: the title shown is not what is stored
        codebooks.save(anna.ws, "water", codebooks.load(anna.ws, "water"))
        bundle.export_project(anna.ws, anna.files / "shared.zip", scope="shared")
    for p in (anna,):
        side = _files(p, "water")[".json"]
        assert "Quokka" not in side and json.loads(side)["places"][next(iter(json.loads(side)["places"]))][0]["title"] == shared
    with zipfile.ZipFile(anna.files / "shared.zip") as zf:
        assert not [n for n in zf.namelist() if b"Quokka" in zf.read(n)]
    ben.bring_in(anna.send())
    assert "Quokka" not in _files(ben, "water")[".json"]
    with ben:
        assert codebooks.load(ben.ws, "water")["codes"][0]["examples"][0]["title"] == shared
        bibliography.set_title(ben.ws, d1, B1)
        assert codebooks.load(ben.ws, "water")["codes"][0]["examples"][0]["title"] == B1


def test_a_code_made_from_a_theory_document_names_it_by_the_shared_title(project):
    """The description of a code drafted from a theory document quotes its definition "with the document and page": it
    is words in a codebook file that goes to colleagues, so it names the document by the title it has outside the copy
    of the person who renamed it."""
    from enlens_claims import theorycodes

    ws, theory, _ev = project
    shared = ws.scalar("SELECT title FROM documents WHERE doc_id=?", (theory,))
    bibliography.set_title(ws, theory, A1)
    got = theorycodes.candidates(ws, theory, with_examples=False)
    assert got["title"] == A1 and got["concepts"]
    assert all(A1 not in c["code"]["description"] for c in got["concepts"])
    assert any(shared in c["code"]["description"] for c in got["concepts"])
# ---- no route carries a title a person gave a document -----------------------------------------------------------------
def _db_holds(p, text: str) -> list[str]:
    """The tables (and columns) of the copy's database that hold `text`, found in a dump of it (a deleted row left in
    a free page is not a row)."""
    with p:
        cx = p.ws._conn()
        found = []
        for (table,) in cx.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
            if table.startswith("sqlite_"):
                continue
            cols = [c[1] for c in cx.execute(f'PRAGMA table_info("{table}")')]
            for col in cols:
                if cx.execute(f'SELECT 1 FROM "{table}" WHERE CAST("{col}" AS TEXT) LIKE ? LIMIT 1',
                              (f"%{text}%",)).fetchone():
                    found.append(f"{table}.{col}")
        return found


def _anna_works(anna, tmp_path) -> tuple[str, str]:
    """Anna renames two documents, marks one as theory, makes a codebook from both and shares it, and the log gets
    the entries of the kinds above."""
    d1, d2 = _theory_codes(anna)
    with anna:
        from enlens_claims import access, docrole

        docrole.set_roles(anna.ws, [d1, d2], "working")
        access.set_documents(anna.ws, [d1], setting="local")
        anna.ws.remove_document(add_doc(anna, tmp_path, "interview"), why="a duplicate")
    return d1, d2


def test_a_colleagues_copy_of_the_whole_project_holds_no_title_she_gave(abc, tmp_path):
    """Carol makes a copy of the whole project from Anna's whole-copy zip, and Ben takes it into his own: neither
    holds a title Anna gave a document, in any table, and neither holds the notes of her renames. Her copy keeps hers
    and her notes."""
    from enlens_claims import bundle

    anna, ben, carol = abc
    _anna_works(anna, tmp_path)
    ben.bring_in(anna.send())
    sent = anna.send()
    with carol:
        carol.ws = bundle.import_project(sent, tmp_path / "carol-copy")
    for p in (ben, carol):
        for t in (A1, A2):
            assert _db_holds(p, t) == [], (p.name, t, _db_holds(p, t))
        with p:
            assert not p.ws.scalar("SELECT COUNT(*) FROM research_log WHERE kind='document-title'")
    assert _db_holds(anna, A1) and "research_log.text" in _db_holds(anna, A1)  # (hers: in her notes)
    for p in (ben, carol):
        assert _files(p, "theory_codes") == _files(anna, "theory_codes")


def test_the_shared_folder_and_the_zip_of_what_is_shared_hold_no_title_she_gave(abc, shared_dir, tmp_path):
    from enlens_claims import bundle
    from enlens_claims.sync import folder
    from owner_helpers import sync
    from test_hunt2_sync import _holds

    anna, ben, carol = abc
    for p in (anna, ben, carol):
        with p:
            folder.set_folder(p.ws, str(shared_dir))
    sync(anna, ben, carol)
    _anna_works(anna, tmp_path)
    sync(anna, ben, carol, rounds=2)
    with anna:
        bundle.export_project(anna.ws, tmp_path / "shared.zip", scope="shared")
    for t in (A1, A2):
        assert _holds(shared_dir, t) == [], t
        assert _holds(tmp_path / "shared.zip", t) == [], t
        for p in (ben, carol):
            assert _db_holds(p, t) == [], (p.name, t)


def test_a_hand_made_zip_opened_by_a_colleague_holds_no_title_given_up_or_of_a_removed_document(abc, tmp_path):
    """REVIEW-A2 5: Anna renames A and B, writes entries about both, gives A's title back, removes B, and zips the
    database by hand. Carol's copy of it holds none of Anna's titles and none of the notes of her renames."""
    import sqlite3
    import zipfile

    from enlens_claims import bundle

    anna, ben, carol = abc
    d1, d2 = _first_doc(anna), _first_doc(anna, "jobs")
    with anna:
        bibliography.set_title(anna.ws, d1, A1)
        bibliography.set_title(anna.ws, d2, A2)
        from enlens_claims import access, docrole

        docrole.set_roles(anna.ws, [d1, d2], "working")
        access.set_documents(anna.ws, [d1, d2], setting="local")
        bibliography.set_title(anna.ws, d1, None)  # (given back)
        anna.ws.remove_document(d2, why="not a source")
        db = tmp_path / "copy.sqlite"
        src, dst = sqlite3.connect(anna.ws.db_path), sqlite3.connect(db)
        src.backup(dst)
        src.close()
        dst.close()
    f = tmp_path / "by-hand.zip"
    with zipfile.ZipFile(f, "w") as zf:
        zf.write(db, "Anna project/enlens.sqlite")
    with carol:
        carol.ws = bundle.import_project(f, tmp_path / "carol-by-hand")
    for t in (A1, A2):
        assert _db_holds(carol, t) == [], t
    with carol:
        assert not carol.ws.scalar("SELECT COUNT(*) FROM research_log WHERE kind='document-title'")


# ---- rows and codebooks an older version wrote, in the person's own copy -----------------------------------------------
def _old_row(cx, kind, text, subject=None, title=None, data=None, at="2026-11-01T10:00:00Z", person=None):
    """A row as an older version wrote it: the person's own title in the words, no `doc_refs`."""
    cx.execute("INSERT INTO research_log(entry_id, at, person_id, kind, subject_kind, subject_id, title, text, "
               "data_json, app_version) VALUES (?,?,?,?,?,?,?,?,?,?)",
               ("e" + format(abs(hash((kind, text, at))) % 16 ** 16, "016x"), at, person or "", kind,
                "document" if subject else None, subject, title, text, json.dumps(data) if data is not None else None,
                "0.21.0"))


def _old_copy(p, tmp_path, other):
    """Anna's copy as the version before this one left it: two documents renamed (one given back after, notes of every
    rename), entries naming them by her titles, a theory codebook with her titles in its groups and examples, a code
    and a group called "Salinity", and the marker of the conversion removed. Returns (d1, d2, the codebook's files)."""
    d1, d2 = _theory_codes(p)
    quote = "Seawater desalination adds little to the cost of electrolytic hydrogen in arid export regions."
    with other:  # (a copy that holds the titles as read)
        shared1 = other.ws.scalar("SELECT title FROM documents WHERE doc_id=?", (d1,))
        shared2 = other.ws.scalar("SELECT title FROM documents WHERE doc_id=?", (d2,))
    with p:
        st = codebooks.load(p.ws, "theory_codes")
        st["codes"][0]["examples"] = [{"quote": quote}]
        codebooks.save(p.ws, "theory_codes", st)
        codebooks.create(p.ws, "salty", "Salty", "project", "fresh")
        st = codebooks.load(p.ws, "salty")
        st["groups"] = [{"group": "1", "group_name": "Salinity"}]
        st["codes"] = [{"uid": "", "code": "Salinity", "description": "salt", "group": "1", "keywords": [], "examples": []}]
        codebooks.save(p.ws, "salty", st)
        with p.ws.connect() as cx:
            cx.execute("DELETE FROM research_log WHERE kind NOT IN ('document-title', 'entry')")
            cx.execute("UPDATE research_log SET doc_refs=NULL")
            _old_row(cx, "document-role", f"{quoted(A1)} and {quoted(A2, 12)} marked as theory.", d1, A1,
                     {"role": "theory", "documents": [d1, d2]}, at="2026-11-02T10:00:00Z")
            _old_row(cx, "document-removed", f"Removed the document {quoted(A2)}.", d2, A2, at="2026-11-03T10:00:00Z")
            _old_row(cx, "future-kind", "A code named like a document: “Salinity”.", None, "Salinity",
                     {"code": "Salinity"}, at="2026-11-04T10:00:00Z")
            _old_row(cx, "codebook-added", f"Made the codebook “Theory codes” from 2 theory documents: {quoted(A1, 80)} and "
                     f"{quoted(A2, 80)}, kept in this project (2 codes).", None, None, {"where": "project", "start": "theory"},
                     at="2026-11-05T10:00:00Z")
            cx.execute("UPDATE research_log SET subject_kind='codebook', subject_id='theory_codes' WHERE kind='codebook-added'")
            cx.execute("DELETE FROM meta WHERE key='doc_refs_done'")
        root = Path(p.ws.root) / "frameworks"
        for f in (root / "theory_codes.csv", root / "theory_codes.json"):
            f.write_text(f.read_text(encoding="utf-8").replace(shared1, A1).replace(shared2, A2), encoding="utf-8")
        side = json.loads((root / "theory_codes.json").read_text(encoding="utf-8"))
        for g in side["groups"]:
            g.pop("doc_id", None)
            g.pop("project", None)
        (root / "theory_codes.json").write_text(json.dumps(side), encoding="utf-8")
    return d1, d2, (shared1, shared2)


from enlens_claims.researchlog import quoted  # noqa: E402


def test_a_copy_an_older_version_wrote_is_tidied_once_at_opening(abc, tmp_path):
    """Anna's copy holds, from before, entries, codebook groups and examples that name documents by the titles she gave
    them. Opened by this version it is tidied once, silently: rows hold the titles outside her copy with spans, groups
    are linked, and what she sees is as it was. A code and a group called "Salinity" are left alone, and a second
    opening changes nothing."""
    anna, ben, carol = abc
    d1, d2, (s1, s2) = _old_copy(anna, tmp_path, ben)
    with anna:
        before = anna.ws.scalar("SELECT COUNT(*) FROM research_log")
        shown = {e["kind"]: e["text"] for e in researchlog.entries(anna.ws)["entries"] if e["kind"] != "document-title"}
        versions = len(list((Path(anna.ws.root) / "frameworks").rglob("c*.json")))
    from enlens_claims.store import Workspace

    with anna:
        anna.ws = Workspace.open(anna.ws.root)
        assert anna.ws.scalar("SELECT COUNT(*) FROM research_log") == before  # (silent)
        rows = {r["kind"]: dict(r) for r in anna.ws.query("SELECT * FROM research_log WHERE kind != 'document-title'")}
        for kind in ("document-role", "document-removed", "codebook-added"):
            assert A1 not in json.dumps(rows[kind]) and A2 not in json.dumps(rows[kind]), kind
            assert rows[kind]["doc_refs"] is not None
        assert rows["document-role"]["text"] == f"{quoted(s1)} and {quoted(s2, 12)} marked as theory."
        assert rows["document-role"]["title"] == s1
        assert rows["future-kind"] == {**rows["future-kind"], "doc_refs": None, "title": "Salinity",
                                       "data_json": '{"code": "Salinity"}'}
        now = {e["kind"]: e["text"] for e in researchlog.entries(anna.ws)["entries"] if e["kind"] != "document-title"}
        assert now["document-role"] == shown["document-role"] and now["codebook-added"] == shown["codebook-added"]
        assert A1 in now["document-role"] and A2 in now["document-removed"]  # (what she sees is as it was)
        assert [g["group_name"] for g in codebooks.load(anna.ws, "theory_codes")["groups"]] == [A1, A2]
    files = _files(anna, "theory_codes")
    assert A1 not in files[".csv"] + files[".json"] and A2 not in files[".csv"] + files[".json"]
    assert [g["doc_id"] for g in json.loads(files[".json"])["groups"]] == [d1, d2]
    assert json.loads(_files(anna, "salty")[".json"])["groups"] == [{"group": "1", "group_name": "Salinity"}]
    assert len(list((Path(anna.ws.root) / "frameworks").rglob("c*.json"))) == versions  # (no version)
    again = (_files(anna, "theory_codes"), [dict(r) for r in anna.ws.query("SELECT * FROM research_log ORDER BY rowid")])
    with anna:
        anna.ws.set_meta("doc_refs_done", None)
        anna.ws.query("SELECT 1")
        from enlens_claims import doctitles

        assert doctitles.migrate(anna.ws) == 0
        assert (_files(anna, "theory_codes"), [dict(r) for r in anna.ws.query("SELECT * FROM research_log ORDER BY rowid")]) == again


def test_a_hand_made_zip_of_an_old_copy_holds_no_title_given_up_or_of_a_removed_document(abc, tmp_path):
    """REVIEW-A2 5, with rows an older version wrote: Anna's old copy, then she gives A's title back and removes B, and
    zips the project folder by hand. Carol opens it: the entries, the codebook's groups and the notes hold none of
    Anna's titles, for the one given back and the one of a document removed since."""
    import zipfile

    anna, ben, carol = abc
    d1, d2, (s1, s2) = _old_copy(anna, tmp_path, ben)
    with anna:
        bibliography.set_title(anna.ws, d1, None)
        anna.ws.remove_document(d2, why="not a source")
        anna.ws.close_all()
        root = Path(anna.ws.root)
    f = tmp_path / "by-hand.zip"
    with zipfile.ZipFile(f, "w") as zf:
        for part in ("enlens.sqlite", "frameworks/theory_codes.csv", "frameworks/theory_codes.json"):
            zf.write(root / part, "Anna project/" + part)
    from enlens_claims import bundle

    with carol:
        carol.ws = bundle.import_project(f, tmp_path / "carol-by-hand")
    for t in (A1, A2):
        assert _db_holds(carol, t) == [], (t, _db_holds(carol, t))
    files = _files(carol, "theory_codes")
    assert A1 not in files[".csv"] + files[".json"] and A2 not in files[".csv"] + files[".json"]
    with carol:
        rows = carol.ws.query("SELECT text FROM research_log WHERE kind='document-removed'")
        assert any(s2 in r[0] for r in rows), [r[0] for r in rows]


def test_a_whole_copy_of_an_older_version_leaves_no_title_in_a_colleagues_log_or_codebooks(abc, tmp_path):
    """A colleague's whole copy that an older version made (entries, groups and examples with Anna's own titles, and
    the notes of her renames) is read as this version reads its own: Ben's copy of it holds none of her titles, in
    any table or codebook file, and shows his titles of the documents in the entries."""
    anna, ben, carol = abc
    d1, d2, (s1, s2) = _old_copy(anna, tmp_path, ben)
    ben.bring_in(anna.send())
    for t in (A1, A2):
        assert _db_holds(ben, t) == [], (t, _db_holds(ben, t))
    files = _files(ben, "theory_codes")
    assert A1 not in files[".csv"] + files[".json"] and A2 not in files[".csv"] + files[".json"]
    with ben:
        bibliography.set_title(ben.ws, d1, B1)
        words = {e["kind"]: e["text"] for e in researchlog.entries(ben.ws)["entries"]}
    assert B1 in words["document-role"] and s2 in words["document-removed"] and A1 not in words["document-role"]
    assert [g["group_name"] for g in codebooks.load(ben.ws, "theory_codes")["groups"]] == [B1, s2]
    with anna:
        assert [g["group_name"] for g in codebooks.load(anna.ws, "theory_codes")["groups"]] == [A1, A2]


def _leak(ben, eid, own, shared, good):
    """Ben's copy of a row of Anna's as an older version of hers sent it: her own title in the words, none of the spans."""
    with ben:
        with ben.ws.connect() as cx:
            cx.execute("UPDATE research_log SET text=?, title=?, data_json=?, doc_refs=NULL WHERE entry_id=?",
                       (good["text"].replace(shared, own), (good["title"] or "").replace(shared, own),
                        (good["data_json"] or "").replace(shared, own), eid))


def test_a_colleagues_corrected_row_replaces_the_copy_of_it_that_leaked_a_title(abc):
    """An entry of Anna's that reached Ben with her own title in it (from an older version of hers) is replaced when
    her corrected row comes: the same entry, spans added, its words differing only inside the spans. Narrowly: a row
    that differs anywhere else, one of Ben's own, and an older file's row without spans change nothing."""
    from enlens_claims import docrole

    anna, ben, carol = abc
    d1 = _first_doc(anna)
    with ben:
        shared = ben.ws.scalar("SELECT title FROM documents WHERE doc_id=?", (d1,))
    with anna:
        bibliography.set_title(anna.ws, d1, A1)
        docrole.set_roles(anna.ws, [d1, _first_doc(anna, "jobs")], "working")
        eid = anna.ws.scalar("SELECT entry_id FROM research_log WHERE kind='document-role'")
    ben.bring_in(anna.send())
    good = _stored(ben.ws, eid)
    assert good["doc_refs"] and A1 not in good["text"]
    # (a) the leaked copy, with words that differ outside the spans too: not replaced
    _leak(ben, eid, A1, shared, good)
    with ben:
        with ben.ws.connect() as cx:
            cx.execute("UPDATE research_log SET text=REPLACE(text, 'marked', 'MARKED') WHERE entry_id=?", (eid,))
        before = _stored(ben.ws, eid)
    ben.bring_in(anna.send())
    with ben:
        assert _stored(ben.ws, eid) == before
    # (b) the leaked copy as it was sent: replaced by her corrected row
    _leak(ben, eid, A1, shared, good)
    with ben:
        assert A1 in _stored(ben.ws, eid)["text"]
    rep = ben.bring_in(anna.send())
    with ben:
        assert _stored(ben.ws, eid) == good
    assert rep["log"] >= 1
    # (c) a row of Ben's own is never replaced by a colleague's file: the same entry under his name stays as it is
    with ben:
        with ben.ws.connect() as cx:
            from enlens_claims import people

            cx.execute("UPDATE research_log SET person_id=? WHERE entry_id=?", (people.me(), eid))
            mine = dict(cx.execute("SELECT * FROM research_log WHERE entry_id=?", (eid,)).fetchone())
    ben.bring_in(anna.send())
    with ben:
        assert _stored(ben.ws, eid)["person_id"] == mine["person_id"]


def test_the_codebook_a_person_downloads_has_their_own_titles(abc):
    """What Anna downloads is hers: the groups named after her theory documents carry her titles, while the codebook
    file in the project (and so in every colleague's copy) holds the titles outside her copy."""
    anna, ben, carol = abc
    _theory_codes(anna)
    with anna:
        name, data = codebooks.csv_of(anna.ws, "theory_codes")
    assert name == "theory_codes.csv" and A1 in data.decode("utf-8") and A2 in data.decode("utf-8")
    assert A1 not in _files(anna, "theory_codes")[".csv"]
    ben.bring_in(anna.send())
    with ben:
        assert A1 not in codebooks.csv_of(ben.ws, "theory_codes")[1].decode("utf-8")


def test_three_copies_renaming_one_document_differently_agree_on_what_is_stored_and_each_shows_its_own(abc):
    """Anna, Ben and Carol each rename a document differently and each writes an entry about it. Their files come in
    in either order, over two rounds: every copy holds the same rows (the words, the spans, the title), and each shows
    the document by the title it gave it."""
    from enlens_claims import access, docrole

    anna, ben, carol = abc
    d1, d2 = _first_doc(anna), _first_doc(anna, "jobs")
    own = {anna: "Anna's name for it", ben: "Ben's name for it", carol: "Carol's name for it"}
    acts = {anna: lambda p: docrole.set_roles(p.ws, [d1, d2], "working"),
            ben: lambda p: access.set_documents(p.ws, [d1], setting="local"),
            carol: lambda p: access.set_documents(p.ws, [d1, d2], setting="none")}
    for p in (anna, ben, carol):
        with p:
            bibliography.set_title(p.ws, d1, own[p])
            acts[p](p)
    for order in ([anna, ben, carol], [carol, ben, anna]):
        for p in order:
            for q in order:
                if q is not p:
                    p.bring_in(q.send())
    rows = [_rows_without_notes(p) for p in (anna, ben, carol)]
    keep = ("entry_id", "text", "title", "doc_refs", "data_json", "subject_id", "kind")
    stored = [{k: {c: v[c] for c in keep} for k, v in r.items()
               if v["kind"] in ("document-role", "ai-access")} for r in rows]
    assert stored[0] == stored[1] == stored[2] and len(stored[0]) >= 3
    for p in (anna, ben, carol):
        with p:
            words = " ".join(e["text"] for e in researchlog.entries(p.ws)["entries"] if e["kind"] != "document-title")
        assert own[p] in words and all(o not in words for q, o in own.items() if q is not p), (p.name, words)


def test_one_title_on_two_documents_is_told_apart_by_id(abc):
    """Anna gives two documents the same title, writes an entry about both, then renames one of them: each place in the
    entry shows the title of its own document."""
    from enlens_claims import docrole

    anna, ben, carol = abc
    d1, d2 = _first_doc(anna), _first_doc(anna, "jobs")
    with anna:
        bibliography.set_title(anna.ws, d1, "Twin")
        bibliography.set_title(anna.ws, d2, "Twin")
        docrole.set_roles(anna.ws, [d1, d2], "working")
        eid = anna.ws.scalar("SELECT entry_id FROM research_log WHERE kind='document-role'")
        assert researchlog.entry(anna.ws, eid)["text"].endswith("The documents: “Twin” and “Twin”.")
        bibliography.set_title(anna.ws, d2, "Other")
        assert researchlog.entry(anna.ws, eid)["text"].endswith("The documents: “Twin” and “Other”.")
    ben.bring_in(anna.send())
    with ben:
        assert "Twin" not in researchlog.entry(ben.ws, eid)["text"]
        bibliography.set_title(ben.ws, d2, "Ben's second")
        assert researchlog.entry(ben.ws, eid)["text"].endswith("and “Ben's second”.")


def test_reading_a_codebook_never_writes_the_projects_uid(demo):
    """The editor's state and a download are reads: the project's uid (which `Workspace.project_uid` makes when there is
    none) is not made by them. (The queue journey found it: a write in the middle of a transaction of the AI queue.)"""
    codebooks.create(demo, "water", "Water", "project", "fresh")
    with demo.connect() as cx:
        cx.execute("DELETE FROM meta WHERE key='project_uid'")
    codebooks.state_of(demo, "water")
    codebooks.csv_of(demo, "water")
    assert demo.meta("project_uid") is None


# ---- review F5b, finding 1: a group fills in this copy's title by its link alone -------------------------------------
def _work(p, doc_id: str, title: str = "The work both copies cite") -> str:
    """A work of the bibliography linked to the document by the person's word (so its title is the document's shared one)."""
    with p:
        with p.ws.connect() as cx:
            cx.execute("INSERT INTO bib_items(item_key, item_type, title, seq) VALUES (?,?,?,?)",
                       ("zotero:user:F5B1", "article", title, 1))
        bibliography.decide(p.ws, "zotero:user:F5B1", doc_id, "same")
    return title


def test_a_group_shows_this_copys_title_whatever_the_stored_name_is(abc):
    """Anna's group shows A1, and Ben's shows his own rename, after a work is linked to the document (the title outside
    each copy is now the work's, not the name the file holds): the editor, the download and a save all keep the link."""
    anna, ben, carol = abc
    d1, d2 = _theory_codes(anna)
    work = _work(anna, d1)
    assert _group_names(anna) == [A1, A2]
    with anna:
        assert A1 in codebooks.csv_of(anna.ws, "theory_codes")[1].decode("utf-8")
        st = codebooks.load(anna.ws, "theory_codes")
        st["codes"][0]["description"] = "salt, again"  # (a save that changes nothing writes nothing)
        codebooks.save(anna.ws, "theory_codes", st)
    groups = json.loads(_files(anna, "theory_codes")[".json"])["groups"]
    assert [g.get("doc_id") for g in groups] == [d1, d2] and groups[0]["group_name"] == work
    ben.bring_in(anna.send())
    _work(ben, d1)
    with ben:
        bibliography.set_title(ben.ws, d1, B1)
    assert _group_names(ben)[0] == B1
    with ben:
        assert B1 in codebooks.csv_of(ben.ws, "theory_codes")[1].decode("utf-8")
        st = codebooks.load(ben.ws, "theory_codes")
        st["codes"][0]["description"] = "salt, again"
        codebooks.save(ben.ws, "theory_codes", st)
    assert json.loads(_files(ben, "theory_codes")[".json"])["groups"][0]["doc_id"] == d1
    assert B1 not in _files(ben, "theory_codes")[".csv"]



# ---- review F5b, finding 2: the versions a codebook kept are tidied with it ------------------------------------------
def _old_versions(anna, s1: str, s2: str) -> list[Path]:
    """The versions Anna's old copy kept of her codebook, as an older version wrote them: her titles in the groups, no
    links. (Returns the files.)"""
    with anna:
        files = sorted((Path(anna.ws.root) / "frameworks" / "history" / "theory_codes").rglob("c*.json"))
        for f in files:
            d = json.loads(f.read_text(encoding="utf-8"))
            for g in d["meta"].get("groups") or []:
                g.pop("doc_id", None)
                g.pop("project", None)
            text = json.dumps(d, ensure_ascii=False).replace(s1, A1).replace(s2, A2)
            f.write_text(text, encoding="utf-8")
        with anna.ws.connect() as cx:
            cx.execute("DELETE FROM meta WHERE key='doc_refs_done'")
    return files


def _tree_holds(root: Path, text: str) -> list[str]:
    return [str(f.relative_to(root)) for f in sorted(root.rglob("*")) if f.is_file() and text.encode() in f.read_bytes()]


def test_the_versions_a_codebook_kept_hold_no_title_either(abc, tmp_path):
    """Anna's old copy kept a version of her codebook with her titles in it. Opened by this version, her whole-copy zip
    and Carol's copy of it hold none of them in the codebook's history, and restoring that version shows her own titles
    and stores none (not the old names back)."""
    import zipfile
    from enlens_claims import bundle
    from enlens_claims.store import Workspace

    anna, ben, carol = abc
    d1, d2, (s1, s2) = _old_copy(anna, tmp_path, ben)
    versions = _old_versions(anna, s1, s2)
    assert versions and A1 in versions[0].read_text(encoding="utf-8")
    with anna:
        anna.ws = Workspace.open(anna.ws.root)
        assert not any(A1 in f.read_text(encoding="utf-8") or A2 in f.read_text(encoding="utf-8") for f in versions)
    sent = anna.send()
    with zipfile.ZipFile(sent) as zf:
        held = [n for n in zf.namelist() if n.startswith("frameworks/") and (A1.encode() in zf.read(n) or A2.encode() in zf.read(n))]
    assert held == []
    with carol:
        carol.ws = bundle.import_project(sent, tmp_path / "carol-old-copy")
        root = Path(carol.ws.root)
    for t in (A1, A2):
        assert _tree_holds(root / "frameworks", t) == [] and _db_holds(carol, t) == []
    # restoring the version: her own titles on screen, none stored
    with anna:
        vid = sorted(versions, key=lambda f: json.loads(f.read_text(encoding="utf-8"))["ns"])[0].stem
        assert codebooks._restore(anna.ws, "theory_codes", vid)["restored"]
        assert [g["group_name"] for g in codebooks.load(anna.ws, "theory_codes")["groups"]] == [A1, A2]
    files = _files(anna, "theory_codes")
    assert A1 not in files[".csv"] + files[".json"] and A2 not in files[".csv"] + files[".json"]
    assert [g.get("doc_id") for g in json.loads(files[".json"])["groups"]] == [d1, d2]
    assert _tree_holds(Path(anna.ws.root) / "frameworks" / "history", A1) == []
    # idempotent: a second pass over the same copy changes no version
    from enlens_claims import doctitles

    with anna:
        before = {f: f.read_bytes() for f in versions}
        anna.ws.set_meta("doc_refs_done", None)
        assert doctitles.migrate(anna.ws) == 0
        assert {f: f.read_bytes() for f in versions} == before


# ---- review F5b, finding 3: a corrected row is accepted only as decision 5 says ---------------------------------------
def test_a_corrected_row_that_changes_the_title_or_the_data_is_refused(abc):
    """Decision 5 is the same entry, spans added, words differing only in the spans. A row that also changes the title
    or the data of the copy Ben holds is not that: it changes nothing, whatever its words say."""
    from enlens_claims import docrole

    anna, ben, carol = abc
    d1 = _first_doc(anna)
    with ben:
        shared = ben.ws.scalar("SELECT title FROM documents WHERE doc_id=?", (d1,))
    with anna:
        bibliography.set_title(anna.ws, d1, A1)
        docrole.set_roles(anna.ws, [d1, _first_doc(anna, "jobs")], "working")
        eid = anna.ws.scalar("SELECT entry_id FROM research_log WHERE kind='document-role'")
    ben.bring_in(anna.send())
    good = _stored(ben.ws, eid)
    for column, value in (("data_json", '{"role": "other", "x": 1}'), ("title", "Something else")):
        _leak(ben, eid, A1, shared, good)
        with ben:
            with ben.ws.connect() as cx:
                cx.execute(f"UPDATE research_log SET {column}=? WHERE entry_id=?", (value, eid))
            before = _stored(ben.ws, eid)
        ben.bring_in(anna.send())
        with ben:
            assert _stored(ben.ws, eid) == before, column
    # the approved case is still accepted (the leaked copy, and nothing else changed)
    _leak(ben, eid, A1, shared, good)
    ben.bring_in(anna.send())
    with ben:
        assert _stored(ben.ws, eid) == good


# ---- review F5b, finding 4: a removed document keeps the person's own title in their own log -------------------------
def _everywhere(anna) -> str:
    """The log as Anna reads it: the entries, the Markdown and the table."""
    with anna:
        return json.dumps(researchlog.entries(anna.ws, limit=None)["entries"], ensure_ascii=False) \
            + researchlog.markdown(anna.ws, "p") + json.dumps(researchlog.table(anna.ws), ensure_ascii=False)


def test_a_document_removed_keeps_the_title_its_person_gave_it_in_their_log(abc, tmp_path):
    """Anna renames a document, marks it working and removes it: her log, Markdown and table still call it by her title
    in the entry of the removal and in the one of the role. A colleague's copy names it by the title outside hers."""
    from enlens_claims import docrole

    anna, ben, carol = abc
    d1 = _first_doc(anna)
    with anna:
        bibliography.set_title(anna.ws, d1, A1)
        docrole.set_role(anna.ws, d1, "working")
        anna.ws.remove_document(d1, why="a duplicate")
        rows = {e["kind"]: e for e in researchlog.entries(anna.ws, limit=None)["entries"]}
    assert A1 in rows["document-removed"]["text"] and rows["document-removed"]["title"] == A1, rows
    assert rows["document-role"]["title"] == A1, rows  # (its words do not name the document: its title column does)
    seen = _everywhere(anna)
    assert f"Removed the document {researchlog.quoted(A1)}" in seen
    with anna:
        assert f"Removed the document {researchlog.quoted(A1)}" in researchlog.markdown(anna.ws, "p")
        assert f"Removed the document {researchlog.quoted(A1)}" in json.dumps(researchlog.table(anna.ws), ensure_ascii=False)
    with anna:
        assert [e for e in researchlog.entries(anna.ws, q="private name")["entries"] if e["kind"] == "document-removed"]


def test_an_old_row_about_a_document_removed_since_looks_as_it_did_once_tidied(abc, tmp_path):
    """The same for rows an older version wrote: Anna's old copy, then she removes the document; opened by this version
    the rows hold the title outside her copy with spans, and what she reads is what she read."""
    from enlens_claims.store import Workspace

    anna, ben, carol = abc
    d1, d2, (s1, s2) = _old_copy(anna, tmp_path, ben)
    with anna:
        anna.ws.remove_document(d2, why="not a source")
        with anna.ws.connect() as cx:
            cx.execute("DELETE FROM meta WHERE key='doc_refs_done'")
    with anna:
        anna.ws = Workspace.open(anna.ws.root)
        row = dict(anna.ws.query("SELECT * FROM research_log WHERE kind='document-removed'")[0])
        assert A2 not in json.dumps(row) and row["doc_refs"] is not None
        words = {e["kind"]: e["text"] for e in researchlog.entries(anna.ws, limit=None)["entries"]}
    assert A2 in words["document-removed"] and A1 in words["document-role"]
    assert A2 in _everywhere(anna)


# ---- review rr4, finding 2: a restore after a hand rename stores no title a person gave ---------------------------
def test_restoring_a_version_after_a_hand_rename_stores_no_title_she_gave(abc):
    """Anna renames a theory group by hand (its link goes), then brings back a version from before: the version's group
    is shown by her title, but the codebook files stay the shared ones, the link returns and the display is the same."""
    anna, ben, carol = abc
    d1, d2 = _theory_codes(anna)
    with anna:
        st = codebooks.load(anna.ws, "theory_codes")
        st["codes"][0]["description"] = "salt, again"
        codebooks.save(anna.ws, "theory_codes", st)
        st = codebooks.load(anna.ws, "theory_codes")
        st["groups"][0]["group_name"] = "Brine theory"
        codebooks.save(anna.ws, "theory_codes", st)
        hist = Path(anna.ws.root) / "frameworks" / "history"
        kept = sorted(hist.rglob("c*.json"), key=lambda f: json.loads(f.read_text(encoding="utf-8"))["ns"])
        linked = [f.stem for f in kept
                  if any(g.get("doc_id") == d1 for g in json.loads(f.read_text(encoding="utf-8"))["meta"].get("groups") or [])]
        assert codebooks._restore(anna.ws, "theory_codes", linked[0])["restored"]
    files = _files(anna, "theory_codes")
    assert A1 not in files[".csv"] + files[".json"] and A2 not in files[".csv"] + files[".json"]
    assert [g.get("doc_id") for g in json.loads(files[".json"])["groups"]] == [d1, d2]
    assert _group_names(anna) == [A1, A2]


# ---- review rr4, finding 3: decision 5 is neither wider nor narrower than approved -----------------------------------
LONG_OWN = "Anna's private and rather long name for the desalination study, with more words and yet more words to pass eighty"


CURLY_OWN = "Anna’s “salt” study"


@pytest.mark.parametrize("own", [A1 + ".", LONG_OWN, CURLY_OWN], ids=["ends-in-a-full-stop", "cut-short", "curly-quotes"])
def test_a_corrected_row_is_taken_whatever_the_own_title_looked_like_in_the_words(abc, own):
    """The leaked copy names the title as an entry prints it: a title ending in a full stop loses it, a long one is cut
    ("…"). The title column and the data hold it whole. The corrected row still replaces the copy."""
    from enlens_claims import access

    anna, ben, carol = abc
    d1 = _first_doc(anna)
    with ben:
        shared = ben.ws.scalar("SELECT title FROM documents WHERE doc_id=?", (d1,))
    with anna:
        bibliography.set_title(anna.ws, d1, own)
        access.set_documents(anna.ws, [d1], setting="local")
        eid = anna.ws.scalar("SELECT entry_id FROM research_log WHERE kind='ai-access' ORDER BY rowid DESC LIMIT 1")
    ben.bring_in(anna.send())
    good = _stored(ben.ws, eid)
    assert good["doc_refs"] and good["title"] == shared
    with ben:
        with ben.ws.connect() as cx:
            cx.execute("UPDATE research_log SET text=?, title=?, data_json=?, doc_refs=NULL WHERE entry_id=?",
                       (good["text"].replace(researchlog.quoted(shared, 80), researchlog.quoted(own, 80)),
                        (good["title"] or "").replace(shared, own), (good["data_json"] or "").replace(shared, own), eid))
        assert _stored(ben.ws, eid)["text"] != good["text"]
    ben.bring_in(anna.send())
    with ben:
        assert _stored(ben.ws, eid) == good


# ---- review rr4, finding 4: a removed document keeps the title of this person's rename only ----------------------------
def test_a_colleagues_note_of_a_rename_gives_no_title_to_a_document_removed_here(abc):
    """Ben's copy holds Anna's note of a rename (merged by a version that sent them). When he removes the document his
    log names it by the title outside Anna's copy, not by hers."""
    from enlens_claims import access

    anna, ben, carol = abc
    d1 = _first_doc(anna)
    with anna:
        bibliography.set_title(anna.ws, d1, A1)
        access.set_documents(anna.ws, [d1], setting="local")
        note = dict(anna.ws.query("SELECT * FROM research_log WHERE kind='document-title'")[0])
    ben.bring_in(anna.send())
    with ben:
        assert not ben.ws.query("SELECT 1 FROM research_log WHERE kind='document-title'")
        with ben.ws.connect() as cx:  # (as an older version of Ben's took it in from Anna's file)
            cx.execute(f"INSERT INTO research_log({','.join(note)}) VALUES ({','.join('?' * len(note))})", list(note.values()))
        ben.ws.remove_document(d1, why="not mine")
        words = [e["text"] for e in researchlog.entries(ben.ws, limit=None)["entries"] if e["kind"] == "ai-access"]
    assert words and not any(A1 in w for w in words), words


# ---- review rr4, finding 5: a hand-edited side file does not stop the project opening ---------------------------------
def test_a_hand_edited_codebook_file_that_cannot_be_read_is_left_as_it_is_and_the_project_opens(abc):
    """The one-time tidy skips a codebook file, and a kept version, whose side file is not what ENLENS writes (here
    `places` is a list): it stays as it is, and the project opens."""
    anna, ben, carol = abc
    _theory_codes(anna)
    with anna:
        root = Path(anna.ws.root)
        bad = {"csv": "code\nX\n", "meta": {"places": ["x"]}}
        version = root / "frameworks" / "history" / "theory_codes" / "cbad.json"
        version.parent.mkdir(parents=True, exist_ok=True)
        version.write_text(json.dumps(bad), encoding="utf-8")
        (root / "frameworks" / "hand.csv").write_text("code\nX\n", encoding="utf-8")
        (root / "frameworks" / "hand.json").write_text(json.dumps(bad["meta"]), encoding="utf-8")
        before = [p.read_bytes() for p in (version, root / "frameworks" / "hand.json")]
        with anna.ws.connect() as cx:
            cx.execute("DELETE FROM meta WHERE key='doc_refs_done'")
    ws = Workspace.open(root)
    assert [p.read_bytes() for p in (version, root / "frameworks" / "hand.json")] == before
    assert ws.scalar("SELECT value FROM meta WHERE key='doc_refs_done'") is not None


# ---- review rr5, finding 1: an own title with curly quotes in it is matched as the entry prints it ---------------------
def test_a_corrected_row_naming_two_documents_is_taken_when_one_own_title_has_curly_quotes():
    """The two titles an entry names stay two spans: a title holding “ or ” is matched whole, and one span never
    swallows both. Narrowly: a copy whose words differ outside the spans is still not replaced."""
    s1, s2, o2 = "Shared one", "Shared two", "Anna’s second"
    first = "Compared "
    new = f"{first}{quoted(s1, 80)} with {quoted(s2, 80)} today."
    a1, a2 = len(first), len(first) + len(quoted(s1, 80)) + len(" with ")
    refs = json.dumps([[a1, a1 + len(quoted(s1, 80)), "d1", 80], [a2, a2 + len(quoted(s2, 80)), "d2", 80]])
    row = {"text": new, "title": None, "data_json": None, "doc_refs": refs, "kind": "compare", "subject_kind": None,
           "subject_id": None, "at": "2026-11-01T10:00:00Z"}

    def have(own1, tail=" today."):
        text = f"{first}{quoted(own1, 80)} with {quoted(o2, 80)}{tail}"
        return ("pa", None, text, None, "compare", None, None, "2026-11-01T10:00:00Z", None, None)

    assert researchlog._corrects(have(CURLY_OWN), row)
    assert researchlog._corrects(have("Plain"), row)
    assert not researchlog._corrects(have(CURLY_OWN, " yesterday."), row)
    assert not researchlog._corrects(have(CURLY_OWN, " today.”"), row)


# ---- review rr5, finding 2: the tidy skips only the odd part of a codebook file --------------------------------------
def test_a_codebook_file_with_one_odd_group_is_tidied_but_for_that_group_and_the_project_opens(abc):
    """Group 1 holds Anna's own title (no link); group 2's name was typed as a number by hand. The app reads the file
    (the number as text), so the shared .csv and .json no longer hold her title once the project is opened, and the odd
    group is left as it is."""
    anna, ben, carol = abc
    d1, d2 = _theory_codes(anna)
    with ben:
        s1 = ben.ws.scalar("SELECT title FROM documents WHERE doc_id=?", (d1,))
    with anna:
        root = Path(anna.ws.root)
        side, csvp = root / "frameworks" / "theory_codes.json", root / "frameworks" / "theory_codes.csv"
        meta = json.loads(side.read_text(encoding="utf-8"))
        for g in meta["groups"]:
            g.pop("doc_id", None), g.pop("project", None)
        meta["groups"][0]["group_name"] = A1
        meta["groups"][1]["group_name"] = 7
        side.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
        csvp.write_text(csvp.read_text(encoding="utf-8").replace(s1, A1), encoding="utf-8")
        with anna.ws.connect() as cx:
            cx.execute("DELETE FROM meta WHERE key='doc_refs_done'")
    Workspace.open(root)
    files = _files(anna, "theory_codes")
    assert A1 not in files[".csv"] + files[".json"]
    got = json.loads(files[".json"])["groups"]
    assert got[0]["group_name"] == s1 and got[0]["doc_id"] == d1 and got[1]["group_name"] == 7 and "doc_id" not in got[1]
    assert _group_names(anna)[0] == A1
