"""Hunt, phase 2, family 2 (sync and merge): what `tests/test_sync_journey.py` found, as plain tests.

Each finding is a small direct test of the fault, then (when the machine printed one) the program it printed, pasted
as it was. All nine are fixed, so every test passes; the machine no longer leaves out any of them (one rule of its
property, `KEPT_APART`, stays: a code one copy removed and another reworded may differ between two copies).
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import pytest

from enlens_claims import access, bibliography, claimcheck, codebooks, frameworks, judgements, profile, sharing, sync, terms
from enlens_claims.llm import BaselineBackend
from owner_helpers import TEXTS, add_doc
from owner_more_helpers import join_zip
from test_authorship import _forge
from test_hunt1_merge import _first_doc, abc  # noqa: F401  (fixture)
from test_shared_folder import _round, anna_and_ben, pair, shared_dir  # noqa: F401  (fixtures)
from test_hunt15_concepts import _merge
from test_hunt15_merge import _theme_run
from test_shared_folder import _round, pair, shared_dir  # noqa: F401  (fixtures)
from test_shared_projects import Person, anna_and_ben  # noqa: F401  (anna_and_ben: fixture)
from test_sync_journey import _sync_clean_up  # noqa: F401  (autouse: puts a machine away after a program that failed halfway)

CLAIM = "Seawater desalination adds little to the cost of hydrogen."
FIELD_NOTES = ("Field notes from the coastal site\n\nThe outfall was visited twice. Brine was diluted before discharge "
               "on both days, and salinity near the outfall stayed within the permit.\n")


def _notes_of(p, hid: str) -> dict[str, str]:
    """Every check of the copy that is `hid` or a clash copy of it, with its note."""
    with p:
        rows = p.ws._conn().execute("SELECT hyp_id, note FROM hypotheses").fetchall()
    return {r[0]: r[1] for r in rows}


def _shared_check(anna, ben, carol) -> str:
    with anna:
        hid = claimcheck.check_hypothesis(anna.ws, CLAIM, BaselineBackend(), "baseline", k=3)
        sharing.share(anna.ws, [{"kind": "check", "key": hid}])
    for r in (ben, carol):
        r.bring_in(anna.send())
    return hid


def _note(p, hid, text):
    with p:
        claimcheck.set_note(p.ws, hid, text)


@pytest.mark.parametrize("anna_first", [True, False])
def test_a_third_copy_holds_a_colleagues_newer_version_once(abc, anna_first):
    """FOUND-S1. Anna makes and shares a check; Ben and Carol hold it. Anna notes a1 and sends to Ben; Ben notes b1 and
    sends back (Anna keeps a1, her own, with b1 beside it). Anna's file and Ben's then reach Carol, in either order: b1 is
    the newer version of a check that is not hers, so she holds b1, once (the manual: a newer version replaces the older
    one), never b1 twice. Where she had held a1 before, it is in her History."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    _note(anna, hid, "a1")
    ben.bring_in(anna.send())
    _note(ben, hid, "b1")
    anna.bring_in(ben.send())
    assert sorted(_notes_of(anna, hid).values()) == ["a1", "b1"]
    with anna:
        assert anna.ws.scalar("SELECT note FROM hypotheses WHERE hyp_id=?", (hid,)) == "a1"
    fa, fb = anna.send(), ben.send()
    for f in ((fa, fb) if anna_first else (fb, fa)):
        carol.bring_in(f)
    assert _notes_of(carol, hid) == {hid: "b1"}, _notes_of(carol, hid)
    for f in (fa, fb, fa):                                # and the files again change nothing
        rep = carol.bring_in(f)
        assert not rep["checks"]["clash"] and not rep["checks"]["updated"], rep["checks"]
    assert _notes_of(carol, hid) == {hid: "b1"}


def test_a_rename_stays_in_the_renamers_copy_also_for_a_document_new_to_the_receiver(abc, tmp_path):
    """Manual (explore.md, Rename): a new title is in the renamer's copy only. Ben adds a document and renames it; Anna,
    who does not hold the document yet, must read the title from the file, as Ben did, not take his."""
    from enlens_claims import bibliography, ingest

    anna, ben, carol = abc
    f = tmp_path / "ben-files" / "tides.txt"
    f.parent.mkdir()
    f.write_text(TEXTS["interview"], encoding="utf-8")
    with ben:
        before = {r[0] for r in ben.ws._conn().execute("SELECT doc_id FROM documents")}
        ingest.ingest(ben.ws, [f])
        [did] = {r[0] for r in ben.ws._conn().execute("SELECT doc_id FROM documents")} - before
        read = ben.ws.scalar("SELECT title FROM documents WHERE doc_id=?", (did,))
        bibliography.set_title(ben.ws, did, "Ben's own name for it")
    anna.bring_in(ben.send())
    with anna:
        assert anna.ws.scalar("SELECT title FROM documents WHERE doc_id=?", (did,)) == read


def _holds(where, text: str) -> list[str]:
    """The files at or under `where` (and the parts of each zip among them) that hold `text`."""
    import zipfile

    out, needle = [], text.encode("utf-8")
    for f in [where] if where.is_file() else sorted(p for p in where.rglob("*") if p.is_file()):
        if needle in f.read_bytes():
            out.append(str(f))
        elif zipfile.is_zipfile(f):
            with zipfile.ZipFile(f) as zf:
                out += [f"{f}:{n}" for n in zf.namelist() if needle in zf.read(n)]
    return out


@pytest.mark.parametrize("renamed_after", [True, False])
def test_a_rename_stays_in_the_renamers_copy_whenever_the_reading_went_into_the_folder(pair, shared_dir, tmp_path,
                                                                                         renamed_after):
    """F5. Manual (explore.md, Rename): in a shared project the new title is in your copy only. Anna adds a document;
    its reading goes into the shared folder with her next round, and she renames it after that round (`renamed_after`:
    the reading says nothing of a rename) or before it. Ben, who takes the document in through the folder, has the title
    read from the file, as Anna did, either way; Anna keeps hers, and nothing in the folder holds it (its stub carried
    it, so Ben's copy kept it when the reading was written before the rename)."""
    from enlens_claims import bibliography, ingest

    anna, ben = pair
    _round(anna)
    _round(ben)
    f = tmp_path / "anna-files" / "tides.txt"
    f.parent.mkdir()
    f.write_text(TEXTS["interview"], encoding="utf-8")
    mine = "Anna's own name for the tides"
    with anna:
        ingest.ingest(anna.ws, [f])
        did = anna.ws.scalar("SELECT doc_id FROM documents WHERE path LIKE '%tides.txt'")
        read = anna.ws.scalar("SELECT title FROM documents WHERE doc_id=?", (did,))
    assert read and read != mine
    if renamed_after:
        assert _round(anna)["wrote"]["readings"] == 1
    with anna:
        bibliography.set_title(anna.ws, did, mine)
    _round(anna)
    _round(ben)
    with ben:
        assert ben.ws.scalar("SELECT title FROM documents WHERE doc_id=?", (did,)) == read
        assert ben.ws.scalar("SELECT own_title FROM documents WHERE doc_id=?", (did,)) is None
    with anna:
        assert anna.ws.scalar("SELECT title FROM documents WHERE doc_id=?", (did,)) == mine
    assert _holds(shared_dir, mine) == []
    # Ben's own rename, after he holds it, stays with him too; Anna's stays with her
    with ben:
        bibliography.set_title(ben.ws, did, "Ben's own name for the tides")
    _round(ben)
    _round(anna)
    with anna:
        assert anna.ws.scalar("SELECT title FROM documents WHERE doc_id=?", (did,)) == mine
    assert _holds(shared_dir, "Ben's own name for the tides") == []


def test_a_rename_does_not_leave_in_a_zip_for_a_colleague_but_moves_with_its_person(abc, tmp_path):
    """F5, the project zip: a zip of what Anna shared holds no title she gave a document; a copy a colleague makes of her
    whole project has the title read from the file; the same project moved by Anna to another computer keeps hers."""
    from enlens_claims import bibliography, bundle

    anna, ben, carol = abc
    did = _first_doc(anna)
    mine = "Anna's own name for desalination"
    with anna:
        read = anna.ws.scalar("SELECT title FROM documents WHERE doc_id=?", (did,))
        bibliography.set_title(anna.ws, did, mine)
        bundle.export_project(anna.ws, tmp_path / "shared.zip", scope="shared")
    assert _holds(tmp_path / "shared.zip", mine) == []
    whole = anna.send()
    with carol:
        ws = bundle.import_project(whole, tmp_path / "carol-whole")
        assert ws.scalar("SELECT title FROM documents WHERE doc_id=?", (did,)) == read
    with anna:
        ws = bundle.import_project(whole, tmp_path / "anna-elsewhere")
        assert ws.scalar("SELECT title FROM documents WHERE doc_id=?", (did,)) == mine


def _zip_titles(f) -> dict[str, str | None]:
    """{doc_id: title} of the project database in the zip `f`."""
    import sqlite3
    import tempfile
    import zipfile

    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(f) as zf:
        db = Path(tmp) / "db.sqlite"
        db.write_bytes(zf.read(next(n for n in zf.namelist() if n.endswith("enlens.sqlite"))))
        cx = sqlite3.connect(db)
        out = dict(cx.execute("SELECT doc_id, title FROM documents"))
        cx.close()
    return out


def _link_to_work(p, did: str, work_title: str) -> None:
    """The person's bibliography gets one work, linked to `did` by the person's word."""
    from enlens_claims import bibliography

    with p:
        works = bibliography.parse_csl(json.dumps([{"id": "w-" + did, "type": "article-journal", "title": work_title,
                                                    "issued": {"date-parts": [[2021]]}}]))
        bibliography.save(p.ws, works, {"kind": "file", "name": "lib.json", "format": "csl"})
        key = p.ws.scalar("SELECT item_key FROM bib_items")
        bibliography.decide(p.ws, key, did, "same")
        assert p.ws.scalar("SELECT title FROM documents WHERE doc_id=?", (did,)) == work_title


def test_a_title_given_again_or_over_a_works_leaves_as_the_project_has_it(abc, tmp_path, monkeypatch):
    """F5 after review. A document renamed to the title it already has (nothing replaced: no `file_title`) went out
    untitled; a document linked to a work and renamed went out with the file's title, where *Use the title it had
    before* gives back the work's. What leaves carries the title the document would have without the rename: its work's,
    else the one read from the file. The same on the receiving side, for a file of an older version that still holds
    the sender's own titles (sync/merge.py)."""
    from enlens_claims import bibliography, bundle, sharing

    anna, ben, carol = abc
    same, linked = _first_doc(anna), _first_doc(anna, "jobs")
    work = "The work's own title for jobs"
    with anna:
        read = anna.ws.scalar("SELECT title FROM documents WHERE doc_id=?", (same,))
        assert bibliography.set_title(anna.ws, same, read)["changed"]
    _link_to_work(anna, linked, work)
    with anna:
        bibliography.set_title(anna.ws, linked, "Anna's name for jobs")
        bundle.export_project(anna.ws, tmp_path / "shared.zip", scope="shared")
    got = _zip_titles(tmp_path / "shared.zip")
    assert got[same] == read and got[linked] == work
    # a whole-project copy a colleague makes, and the reading the shared folder gets, the same
    whole = anna.send()
    with carol:
        ws = bundle.import_project(whole, tmp_path / "carol-whole")
        assert ws.scalar("SELECT title FROM documents WHERE doc_id=?", (same,)) == read
        assert tuple(ws._conn().execute("SELECT title, file_title, own_title FROM documents WHERE doc_id=?",
                                        (linked,)).fetchone()) == \
            (work, anna.ws.scalar("SELECT file_title FROM documents WHERE doc_id=?", (linked,)), None)
    # the receiving side: a file of an older version holds Anna's own titles of two documents new to Ben
    new_same, new_linked = add_doc(anna, tmp_path, "interview"), add_doc(anna, tmp_path, "field", text=FIELD_NOTES)
    with anna:
        read_new = anna.ws.scalar("SELECT title FROM documents WHERE doc_id=?", (new_same,))
        bibliography.set_title(anna.ws, new_same, read_new)
    _link_to_work(anna, new_linked, "The work's own title for the note")
    with anna:
        bibliography.set_title(anna.ws, new_linked, "Anna's name for the note")
    monkeypatch.setattr(sharing, "without_own_titles", lambda cx, docs=None: 0)  # (as an older version sends)
    ben.bring_in(anna.send())
    with ben:
        assert ben.ws.scalar("SELECT title FROM documents WHERE doc_id=?", (new_same,)) == read_new
        assert ben.ws.scalar("SELECT title FROM documents WHERE doc_id=?", (new_linked,)) == \
            "The work's own title for the note"
        assert not ben.ws.scalar("SELECT COUNT(*) FROM documents WHERE own_title IS NOT NULL")


def test_a_project_zipped_by_hand_keeps_its_persons_titles_and_not_a_colleagues(abc, tmp_path):
    """F5 after review: a zip with no word of who made it (a project folder zipped by hand) is the person's own when the
    research log says they gave the titles: they keep them when they open it elsewhere; a colleague who opens it does
    not get them."""
    import sqlite3
    import zipfile

    from enlens_claims import bibliography, bundle

    anna, ben, carol = abc
    did = _first_doc(anna)
    mine = "Anna's own name for desalination"
    with anna:
        read = anna.ws.scalar("SELECT title FROM documents WHERE doc_id=?", (did,))
        bibliography.set_title(anna.ws, did, mine)
        db = tmp_path / "copy.sqlite"
        src, dst = sqlite3.connect(anna.ws.db_path), sqlite3.connect(db)
        src.backup(dst)
        src.close()
        dst.close()
    f = tmp_path / "by-hand.zip"
    with zipfile.ZipFile(f, "w") as zf:
        zf.write(db, "Anna project/enlens.sqlite")
    with anna:
        ws = bundle.import_project(f, tmp_path / "anna-elsewhere")
        assert ws.scalar("SELECT title FROM documents WHERE doc_id=?", (did,)) == mine
    with carol:
        ws = bundle.import_project(f, tmp_path / "carol-by-hand")
        assert ws.scalar("SELECT title FROM documents WHERE doc_id=?", (did,)) == read


def test_nothing_a_member_does_after_renaming_documents_takes_the_titles_out(abc, shared_dir, tmp_path):
    """F5 after review: Ben (a Member of Anna's project, through the shared folder) renames documents, then does what
    writes about them in the research log, in a removal note or in a proposal: marks one as theory and two as working
    documents, one as non-scientific, keeps one in its second language (an entry as the Documents page writes it), lets
    no AI and then Claude read one (a proposal to the owner), takes a stricter setting the owner made, adds a document
    and renames it, and removes it. His titles are in nothing that leaves his copy, and in no colleague's copy; his own
    copy keeps them."""
    from enlens_claims import access, bibliography, docrole, researchlog
    from enlens_claims.sync import folder
    from owner_helpers import sync

    anna, ben, carol = abc
    for p in (anna, ben, carol):
        with p:
            folder.set_folder(p.ws, str(shared_dir))
    sync(anna, ben, carol)
    desal, jobs, grid = _first_doc(ben), _first_doc(ben, "jobs"), _first_doc(ben, "grid")
    mine = {desal: "Ben's name for the desalination study", jobs: "Ben's name for the jobs study",
            grid: "Ben's name for the grid study"}
    with ben:
        for d, t in mine.items():
            bibliography.set_title(ben.ws, d, t)
    added = add_doc(ben, tmp_path, "interview")
    mine[added] = "Ben's name for the interview"
    with ben:
        bibliography.set_title(ben.ws, added, mine[added])
    sync(ben, anna, carol)
    with ben:
        docrole.set_role(ben.ws, desal, "theory")
        docrole.set_roles(ben.ws, [jobs, grid], "working")
        docrole.set_nonscientific(ben.ws, jobs, True)
        with ben.ws.connect() as cx:
            researchlog.record(cx, "document-language", "Kept only the English of this document in two languages.",
                               "document", desal, mine[desal], data={"keep": "en", "was": None, "blocks": 1})
        access.set_documents(ben.ws, [grid], setting="none")
    with anna:
        access.set_documents(anna.ws, [desal], setting="local")
    sync(anna, ben)
    with ben:
        access.set_documents(ben.ws, [grid], setting="cloud")
        ben.ws.remove_document(added, why="Not a source")
    sync(ben, anna, carol, rounds=3)
    with ben:
        log = " ".join(r[0] or "" for r in ben.ws.query("SELECT text FROM research_log WHERE kind != 'document-title'"))
        kinds = {r[0] for r in ben.ws.query("SELECT kind FROM research_log")}
        assert {"document-role", "document-mark", "document-language", "ai-access", "document-removed",
                "proposal"} <= kinds, kinds
        assert ben.ws.scalar("SELECT title FROM documents WHERE doc_id=?", (desal,)) == mine[desal]
    assert "“" in log
    for t in mine.values():
        assert _holds(shared_dir, t) == [], t
        for p in (anna, carol):
            with p:
                cx = p.ws._conn()
                found = [(table, col) for table, col in (("documents", "title"), ("research_log", "text"),
                                                         ("research_log", "title"), ("research_log", "data_json"),
                                                         ("proposals", "title"), ("canon", "title"),
                                                         ("sync_removed", "title"))
                         if cx.execute(f"SELECT 1 FROM {table} WHERE {col} LIKE ?", (f"%{t[:30]}%",)).fetchone()]
                assert not found, (p.name, t, found)


def test_an_older_file_of_a_colleagues_version_does_not_replace_the_newer(abc):
    """Manual (how-two-copies-come-together.md): "A newer version replaces the older one"; a file brought in twice, or an
    older one after a newer, changes nothing. Ben sets a check's note b1 and then b2; Anna (the check's maker) holds his
    version beside hers as a clash copy. His first file, taken after his second, puts b1 back over b2 and reports a clash."""
    anna, ben, carol = abc
    with anna:
        hid = claimcheck.check_hypothesis(anna.ws, CLAIM, BaselineBackend(), "baseline", k=3)
        sharing.share(anna.ws, [{"kind": "check", "key": hid}])
    for r in (ben, carol):
        r.bring_in(anna.send())
    with ben:
        claimcheck.set_note(ben.ws, hid, "b1")
    first = ben.send()
    anna.bring_in(first)
    with ben:
        claimcheck.set_note(ben.ws, hid, "b2")
    anna.bring_in(ben.send())
    assert sorted(v for v in _notes_of(anna, hid).values() if v) == ["b2"]
    rep = anna.bring_in(first)
    assert not rep["checks"]["clash"], rep["checks"]["clash"]
    assert sorted(v for v in _notes_of(anna, hid).values() if v) == ["b2"], _notes_of(anna, hid)


def test_a_judgement_taken_back_is_counted_once(abc):
    """FOUND-S4 (the machine's report): the same file that holds a judgement its author took back, brought in again, says
    "1 judgement came in" every time though nothing changes."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    with anna:
        cid = anna.ws.scalar("SELECT claim_id FROM user_claims WHERE hyp_id=?", (hid,))
        pg = anna.ws.scalar("SELECT passage_id FROM verifications WHERE subject_id=?", (cid,))
        claimcheck.set_judgement(anna.ws, cid, pg, "refutes", note="n1")
    assert ben.bring_in(anna.send())["judgements"] == 1
    with anna:
        claimcheck.set_judgement(anna.ws, cid, pg, None)
    f = anna.send()
    assert ben.bring_in(f)["judgements"] == 1          # the take-back comes in
    rep = ben.bring_in(f)
    assert rep["judgements"] == 0, rep["lines"]        # and the same file again brings nothing


def test_a_file_between_the_first_and_the_last_taken_again_changes_nothing(abc):
    """FOUND-S3, S7 (an in-between version). Ben sets b1, b2, b3; Anna (the maker) takes his three files, then the second
    again: his version beside hers stays b3, no second copy, no clash in the report."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    files = []
    for text in ("b1", "b2", "b3"):
        _note(ben, hid, text)
        files.append(ben.send())
        anna.bring_in(files[-1])
    assert sorted(v for v in _notes_of(anna, hid).values() if v) == ["b3"]
    for f in (files[1], files[0], files[1]):
        rep = anna.bring_in(f)
        assert not rep["checks"]["clash"] and not rep["checks"]["updated"], rep["checks"]
        assert sorted(v for v in _notes_of(anna, hid).values() if v) == ["b3"], _notes_of(anna, hid)


@pytest.mark.parametrize("anna_first", [True, False])
def test_a_third_copy_holds_one_version_of_each_colleague(abc, anna_first):
    """FOUND-S8. Carol and Ben each change Anna's check (c1, b1); Carol takes Ben's (b1 beside hers). Anna sets a1 and Ben,
    who kept his own, sets b2 and sends it to Anna (who keeps it beside hers). Carol then takes Anna's file and Ben's, in
    either order: she holds her own, Anna's and Ben's newest, not Ben's older one too."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    _note(carol, hid, "c1")
    _note(ben, hid, "b1")
    carol.bring_in(ben.send())
    _note(anna, hid, "a1")
    ben.bring_in(anna.send())
    _note(ben, hid, "b2")
    anna.bring_in(ben.send())
    assert sorted(_notes_of(anna, hid).values()) == ["a1", "b2"]
    fa, fb = anna.send(), ben.send()
    for f in ((fa, fb) if anna_first else (fb, fa)):
        carol.bring_in(f)
    assert sorted(_notes_of(carol, hid).values()) == ["a1", "b2", "c1"], _notes_of(carol, hid)
    with carol:
        assert carol.ws.scalar("SELECT note FROM hypotheses WHERE hyp_id=?", (hid,)) == "c1"   # hers is still hers


# ---- F4b: a person's judgement belongs to the excerpt, whatever the version of the check --------------------------
def _excerpt(p, hid: str) -> tuple[str, str]:
    """The first part of the check and its first excerpt (the same ids in every copy that holds the check as it is)."""
    with p:
        cid = p.ws.scalar("SELECT claim_id FROM user_claims WHERE hyp_id=? ORDER BY part, claim_id LIMIT 1", (hid,))
        pg = p.ws.scalar("SELECT passage_id FROM verifications WHERE subject_kind='user_claim' AND subject_id=? "
                         "ORDER BY passage_id LIMIT 1", (cid,))
    return cid, pg


def _judge(p, cid: str, pg: str, verdict: str | None, note: str | None = None) -> None:
    with p:
        claimcheck.set_judgement(p.ws, cid, pg, verdict, note=note)


def _rows_on(p, hid: str, pg: str, who) -> dict[str, tuple]:
    """`who`'s row on the excerpt in every version of the check `p` holds ({version: (verdict, note, at)}), with
    `hid` itself as "check" and a clash copy of it as "copy"."""
    with p:
        rows = p.ws._conn().execute(
            "SELECT u.hyp_id, j.verdict, j.note, j.at FROM judgements j JOIN user_claims u ON u.claim_id=j.claim_id "
            "WHERE j.passage_id=? AND j.person_id=? AND (u.hyp_id=? OR u.hyp_id LIKE ?)",
            (pg, who.id, hid, hid + "-%")).fetchall()
    return {("check" if h == hid else "copy"): (v, n, at) for h, v, n, at in rows}


def _shown(p, hid: str, pg: str) -> tuple:
    """What the card of the excerpt on `hid` (this person's own version) shows: the verdict in force and whose it is."""
    with p:
        return tuple(p.ws._conn().execute(
            "SELECT v.user_verdict, v.user_by FROM verifications v JOIN user_claims u ON u.claim_id=v.subject_id "
            "WHERE u.hyp_id=? AND v.passage_id=?", (hid, pg)).fetchone())


def _ben_holds_carols_clashing_version(abc, older_first: bool = True):
    """Anna's shared check; Carol judges an excerpt of it (refutes) and sends (`older`). Ben and Carol then each change the
    check's note, so Ben keeps Carol's version beside his own as a clash copy. Ben takes Carol's older file (her version
    in it is older than his: the judgement comes onto his own version) and then her newer one, or only the newer one."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    cid, pg = _excerpt(carol, hid)
    _judge(carol, cid, pg, "refutes", "c-old")
    older = carol.send()
    _note(ben, hid, "b1")
    _note(carol, hid, "c1")
    if older_first:
        ben.bring_in(older)
    ben.bring_in(carol.send())
    assert sorted(v for v in _notes_of(ben, hid).values() if v) == ["b1", "c1"]     # his and hers, beside it
    return hid, cid, pg, older


def test_a_colleagues_changed_judgement_reaches_your_own_version_of_the_check(abc):
    """F4b (the machine's X5, and next to it). Ben holds his own version of a check and Carol's, which clashes with it, as
    a clash copy; Carol's judgement of an excerpt is on both. Carol then changes her verdict: the manual's "the latest
    colleague's judgement counts" holds on Ben's own version too, not only on the version Carol holds."""
    _anna, ben, carol = abc
    hid, cid, pg, _older = _ben_holds_carols_clashing_version(abc)
    assert {v[:2] for v in _rows_on(ben, hid, pg, carol).values()} == {("refutes", "c-old")}
    _judge(carol, cid, pg, "supports", "c-new")
    ben.bring_in(carol.send())
    rows = _rows_on(ben, hid, pg, carol)
    assert set(rows) == {"check", "copy"} and {v[:2] for v in rows.values()} == {("supports", "c-new")}, rows
    assert _shown(ben, hid, pg) == ("supports", carol.id)


def test_a_colleagues_judgement_taken_back_leaves_every_version(abc):
    """F4b. As above, but Carol takes her judgement back: it is gone from every version of the check in Ben's copy, also
    from his own, where it counted until then."""
    _anna, ben, carol = abc
    hid, cid, pg, _older = _ben_holds_carols_clashing_version(abc)
    assert _shown(ben, hid, pg) == ("refutes", carol.id)
    _judge(carol, cid, pg, None)
    ben.bring_in(carol.send())
    rows = _rows_on(ben, hid, pg, carol)
    assert rows and all(v[0] is None and v[1] is None for v in rows.values()), rows
    assert _shown(ben, hid, pg)[1] != carol.id, _shown(ben, hid, pg)


@pytest.mark.parametrize("older_first", [True, False])
def test_a_colleagues_newest_judgement_counts_whatever_order_the_files_come_in(abc, older_first):
    """F4b. Carol's older file (her judgement on a version older than Ben's) and her newest (her own version, clashing with
    Ben's, with the verdict changed) end in the same copy in either order: her newest judgement on every version. Her
    newest file alone shows it on Ben's own version, and her older one after it changes nothing (the machine's X5)."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    cid, pg = _excerpt(carol, hid)
    _judge(carol, cid, pg, "refutes", "c-old")
    older = carol.send()
    _note(ben, hid, "b1")
    _note(carol, hid, "c1")
    _judge(carol, cid, pg, "supports", "c-new")
    newest = carol.send()
    with carol:
        hers = carol.ws._conn().execute("SELECT verdict, note, at FROM judgements WHERE claim_id=? AND passage_id=?",
                                        (cid, pg)).fetchone()
    if older_first:
        ben.bring_in(older)
        ben.bring_in(newest)
    else:
        ben.bring_in(newest)
        assert _rows_on(ben, hid, pg, carol) == {"check": tuple(hers), "copy": tuple(hers)}
        with ben:
            before = sorted(map(tuple, ben.ws._conn().execute("SELECT * FROM judgements").fetchall()))
        rep = ben.bring_in(older)
        assert rep["judgements"] == 0, rep["lines"]
        with ben:
            assert sorted(map(tuple, ben.ws._conn().execute("SELECT * FROM judgements").fetchall())) == before
    assert _rows_on(ben, hid, pg, carol) == {"check": tuple(hers), "copy": tuple(hers)}
    assert _shown(ben, hid, pg) == ("supports", carol.id)
    with ben:   # her own file brought all of it: nothing is marked as relayed by someone else
        assert not ben.ws._conn().execute("SELECT key FROM sync_via WHERE kind='judgement'").fetchall()


@pytest.mark.parametrize("on_his_own", ["supports", "refutes"])
def test_two_versions_holding_a_colleagues_judgements_of_one_time_and_two_verdicts_end_alike_whichever_holds_which(
        abc, on_his_own):  # noqa: F811
    """F4b: Carol's judgements of one excerpt on Ben's two versions of the check say different things at the very same
    time (her two computers, say). Whichever version holds which, Ben's copy ends with the same one on both: where the
    time and the rest are the same, the content decides, not the order of the rows."""
    _anna, ben, carol = abc
    hid, _cid, pg, _older = _ben_holds_carols_clashing_version(abc)
    other = {"supports": "refutes", "refutes": "supports"}[on_his_own]
    with ben, ben.ws.connect() as cx:
        for version, verdict in (("check", on_his_own), ("copy", other)):
            cx.execute("UPDATE judgements SET verdict=?, note=NULL, at='2999-01-01T00:00:00+00:00' WHERE person_id=? "
                       "AND passage_id=? AND claim_id IN (SELECT claim_id FROM user_claims WHERE hyp_id "
                       f"{'=' if version == 'check' else 'LIKE'} ?)", (verdict, carol.id, pg, hid if version == "check"
                                                                       else hid + "-%"))
    assert {v[0] for v in _rows_on(ben, hid, pg, carol).values()} == {"supports", "refutes"}
    _note(carol, hid, "c2")  # her next file touches the check: the copies of her judgement are brought together
    ben.bring_in(carol.send())
    rows = _rows_on(ben, hid, pg, carol)
    assert set(rows) == {"check", "copy"} and {v[0] for v in rows.values()} == {"supports"}, rows
    assert {v[2] for v in rows.values()} == {"2999-01-01T00:00:00+00:00"}


def test_a_colleagues_own_judgement_at_the_time_you_hold_but_with_another_verdict_ends_alike_on_both_versions(
        abc):  # noqa: F811
    """F4b, the tie that comes in: Ben holds Carol's judgement of one excerpt on both versions of the check, and her own
    file brings a row of the same time with another verdict (her two computers, say). The content decides at a tie, as
    above: Ben's copy ends with the one her copy holds on both versions, not with what it held (mut-merge `_by_excerpt`
    160)."""
    _anna, ben, carol = abc
    hid, _cid, pg, _older = _ben_holds_carols_clashing_version(abc)
    at = "2999-01-01T00:00:00+00:00"
    with ben, ben.ws.connect() as cx:
        cx.execute("UPDATE judgements SET verdict='refutes', note=NULL, at=? WHERE person_id=? AND passage_id=?",
                   (at, carol.id, pg))
    with carol, carol.ws.connect() as cx:
        cx.execute("UPDATE judgements SET verdict='supports', note=NULL, at=? WHERE person_id=? AND passage_id=?",
                   (at, carol.id, pg))
    _note(carol, hid, "c2")
    ben.bring_in(carol.send())
    rows = _rows_on(ben, hid, pg, carol)
    assert set(rows) == {"check", "copy"} and {v[0] for v in rows.values()} == {"supports"}, rows


def test_a_colleagues_judgement_of_the_second_part_of_a_check_reaches_your_own_version_of_that_part(abc):  # noqa: F811
    """F4b, a check of two parts: the excerpt a colleague judged is that of the second part, and it is that part of
    your own version (not the first one) that holds her judgement beside the one of her version."""
    from enlens_claims import sharing

    anna, ben, carol = abc
    with anna:
        hid = claimcheck.check_hypothesis(anna.ws, "Desalination is cheap and electrolysers create local jobs.",
                                          BaselineBackend(), "baseline", k=2,
                                          parts=["Seawater desalination adds little to the cost of hydrogen.",
                                                 "Electrolysers create local jobs."])
        sharing.share(anna.ws, [{"kind": "check", "key": hid}])
    for r in (ben, carol):
        r.bring_in(anna.send())

    def parts(p: Person) -> dict[str, list[str]]:  # version -> its claim ids in the order of the parts
        with p:
            rows = p.ws._conn().execute("SELECT hyp_id, claim_id FROM user_claims WHERE hyp_id=? OR hyp_id LIKE ? "
                                        "ORDER BY hyp_id, part", (hid, hid + "-%")).fetchall()
        out: dict[str, list[str]] = {}
        for h, c in rows:
            out.setdefault(h, []).append(c)
        return out

    second = parts(carol)[hid][1]
    with carol:
        pg = carol.ws.scalar("SELECT passage_id FROM verifications WHERE subject_kind='user_claim' AND subject_id=? "
                             "ORDER BY passage_id LIMIT 1", (second,))
    _judge(carol, second, pg, "refutes", "c-old")
    _note(ben, hid, "b1")
    _note(carol, hid, "c1")
    ben.bring_in(carol.send())
    held = parts(ben)
    assert len(held) == 2 and all(len(v) == 2 for v in held.values()), held
    with ben:
        on = {r[0]: r[1:] for r in ben.ws._conn().execute(
            "SELECT claim_id, verdict, note FROM judgements WHERE passage_id=? AND person_id=?", (pg, carol.id))}
    assert on == {c[1]: ("refutes", "c-old") for c in held.values()}, on


def test_your_own_judgement_of_the_excerpt_is_never_replaced_by_a_colleagues(abc):
    """F4b. Ben judged the excerpt on his own version himself: Carol's judgement comes beside his (and her newest one
    replaces her older one there), never in place of his, and his own still counts. Their files going both ways again
    record nothing as a row under Ben's name that his copy refused."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    cid, pg = _excerpt(ben, hid)
    _judge(ben, cid, pg, "not_relevant", "mine")
    _judge(carol, cid, pg, "refutes", "c-old")
    older = carol.send()
    _note(ben, hid, "b1")
    _note(carol, hid, "c1")
    with ben:
        his = ben.ws._conn().execute("SELECT verdict, note, at FROM judgements WHERE claim_id=? AND passage_id=? AND "
                                     "person_id=?", (cid, pg, ben.id)).fetchone()
    ben.bring_in(older)
    ben.bring_in(carol.send())
    _judge(carol, cid, pg, "supports", "c-new")
    ben.bring_in(carol.send())
    carol.bring_in(ben.send())
    ben.bring_in(carol.send())
    assert _rows_on(ben, hid, pg, ben)["check"] == tuple(his)
    assert {v[:2] for v in _rows_on(ben, hid, pg, carol).values()} == {("supports", "c-new")}, _rows_on(ben, hid, pg, carol)
    assert _shown(ben, hid, pg) == ("not_relevant", ben.id)
    with ben:
        assert not ben.ws._conn().execute("SELECT key FROM sync_refused WHERE kind='judgement'").fetchall()


def _refused(p) -> list[dict]:
    with p:
        return [dict(r) for r in p.ws._conn().execute("SELECT key, what_json FROM sync_refused WHERE kind='judgement'")]


def _carol_holds_bens_judgement(abc):
    """Ben judges an excerpt (refutes); Ben and Carol each change the check's note; Carol takes Ben's file, so she holds
    Ben's version as a clash copy and (F4b) his judgement on both versions. Returns Carol's file of that moment."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    cid, pg = _excerpt(ben, hid)
    _judge(ben, cid, pg, "refutes", "b-old")
    _note(ben, hid, "b1")
    _note(carol, hid, "c1")
    carol.bring_in(ben.send())
    assert {v[:2] for v in _rows_on(carol, hid, pg, ben).values()} == {("refutes", "b-old")}
    return hid, cid, pg, carol.send()


@pytest.mark.parametrize("change", ["none", "changed", "taken_back"])
def test_your_own_judgement_coming_back_on_a_colleagues_version_is_not_refused(abc, change):
    """F4b (review). Carol's copy holds Ben's judgement on her version too; when her file comes back, that row under Ben's
    name is his own word, also after he changed or took back his judgement since (his row is then newer): nothing is
    recorded as a row in his name that his copy refused, and his own judgement stays as he left it."""
    _anna, ben, _carol = abc
    hid, cid, pg, f = _carol_holds_bens_judgement(abc)
    if change != "none":
        _judge(ben, cid, pg, *(("supports", "b-new") if change == "changed" else (None,)))
    with ben:
        his = tuple(ben.ws._conn().execute("SELECT verdict, note, at FROM judgements WHERE claim_id=? AND passage_id=? "
                                           "AND person_id=?", (cid, pg, ben.id)).fetchone())
    ben.bring_in(f)
    assert not _refused(ben), _refused(ben)
    assert _rows_on(ben, hid, pg, ben)["check"] == his


def test_a_colleagues_own_judgement_coming_back_from_your_older_file_is_not_refused(abc):
    """F4b (review), the other way: Carol judges, Ben (who holds her version beside his) takes her file, so his copy holds
    her judgement on his version too; Carol then changes hers and takes Ben's file of before: nothing refused in hers."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    cid, pg = _excerpt(carol, hid)
    _judge(carol, cid, pg, "refutes", "c-old")
    _note(ben, hid, "b1")
    _note(carol, hid, "c1")
    ben.bring_in(carol.send())
    assert {v[:2] for v in _rows_on(ben, hid, pg, carol).values()} == {("refutes", "c-old")}
    f = ben.send()
    _judge(carol, cid, pg, "supports", "c-new")
    carol.bring_in(f)
    assert not _refused(carol), _refused(carol)


def test_your_judgement_on_a_version_you_removed_coming_back_is_not_refused(abc):
    """F4b (review). Ben removes his own version of the check and keeps Carol's (the clash copy); her next file holds his
    judgement on her version, as her copy took it from his: his own earlier word on a version he removed, not taken (no
    row under his name ever is) and not recorded as refused."""
    from enlens_claims import judgements

    _anna, ben, carol = abc
    hid, _cid, pg, f = _carol_holds_bens_judgement(abc)
    ben.bring_in(f)
    with ben:
        judgements.delete_hypothesis(ben.ws, hid)
    _note(carol, hid, "c2")
    ben.bring_in(carol.send())
    assert not _refused(ben), _refused(ben)
    assert not _rows_on(ben, hid, pg, ben), _rows_on(ben, hid, pg, ben)


@pytest.mark.parametrize("removed", [False, True])
def test_a_row_in_your_name_that_says_something_else_later_is_still_refused(abc, removed):
    """F4b (review): what is not refused stays narrow. A row under Ben's name in Carol's file that says other than any of
    his and is newer than all of them (and, where he removed his version, made after the removal) is recorded."""
    from enlens_claims import judgements

    _anna, ben, carol = abc
    hid, _cid, pg, f = _carol_holds_bens_judgement(abc)
    ben.bring_in(f)
    if removed:
        with ben:
            judgements.delete_hypothesis(ben.ws, hid)
    with carol, carol.ws.connect() as cx:
        cx.execute("UPDATE judgements SET verdict='supports', note='forged', at='2099-01-01T00:00:00.000001+00:00' "
                   "WHERE person_id=? AND passage_id=?", (ben.id, pg))
    _note(carol, hid, "c2")
    ben.bring_in(carol.send())
    got = _refused(ben)
    assert got and all('"forged"' in r["what_json"] for r in got), got


def test_a_colleagues_judgement_brought_onto_your_other_version_is_in_the_report(abc):
    """F4b (review). Ben's copy holds Carol's judgement on her version but not on his own (as a copy did before F4b): her
    same file again changes nothing that came in, but puts her judgement onto his version, and the report says so in a
    line of its own instead of "Nothing new"."""
    from enlens_claims import people

    _anna, ben, carol = abc
    hid, cid, pg, _older = _ben_holds_carols_clashing_version(abc, older_first=False)
    f = carol.send()
    ben.bring_in(f)
    with ben, ben.ws.connect() as cx:
        cx.execute("DELETE FROM judgements WHERE claim_id=? AND passage_id=? AND person_id=?", (cid, pg, carol.id))
        people.refresh(cx, None, ben.id)
    assert _shown(ben, hid, pg) == (None, None)
    rep = ben.bring_in(f)
    assert _shown(ben, hid, pg) == ("refutes", carol.id)
    assert rep["judgements"] == 0 and rep["judgements_elsewhere"] == 1, rep["lines"]
    assert any("brought up to date on the other versions" in x for x in rep["lines"]), rep["lines"]
    assert not any(x.startswith("Nothing new") for x in rep["lines"]), rep["lines"]
    assert not ben.bring_in(f)["judgements_elsewhere"]                                  # and once only


def test_a_relayed_judgement_its_authors_own_row_replaces_is_not_counted_as_come_in(abc):
    """F4b (review). Ben holds Anna's own judgement (refutes) on his version. Anna changes it (supports); Carol takes it,
    and her file brings it to Ben relayed, on her version, new to him (a clash copy). Anna's own row on Ben's version is in
    force over a relayed one whatever its time (DESIGN-roles §4.8), so it is the one on both versions: the report does not
    count the relayed row as come in, but the row brought onto the new version."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    cid, pg = _excerpt(anna, hid)
    _judge(anna, cid, pg, "refutes", "a1")
    ben.bring_in(anna.send())
    _judge(anna, cid, pg, "supports", "a2")
    carol.bring_in(anna.send())
    _note(ben, hid, "b1")
    _note(carol, hid, "c1")
    rep = ben.bring_in(carol.send())
    rows = _rows_on(ben, hid, pg, anna)
    assert set(rows) == {"check", "copy"} and {v[:2] for v in rows.values()} == {("refutes", "a1")}, rows
    assert rep["judgements"] == 0 and rep["judgements_elsewhere"] == 1, (rep["judgements"], rep["lines"])


def test_your_other_accounts_judgement_stays_on_its_version(abc):
    """F4b (review): the owner marked Carol as the same person as Ben (`same_as`). Her judgements count as his in his copy
    (people.refresh), so, like his own, they are not put onto his other versions of the check."""
    from enlens_claims import ownership

    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    for p in (ben, carol):
        anna.bring_in(p.send())
    with anna:
        ownership.set_same_as(anna.ws, carol.id, ben.id)
    ben.bring_in(anna.send())
    cid, pg = _excerpt(carol, hid)
    _judge(carol, cid, pg, "refutes", "c-old")
    _note(ben, hid, "b1")
    _note(carol, hid, "c1")
    ben.bring_in(carol.send())
    assert set(_rows_on(ben, hid, pg, carol)) == {"copy"}, _rows_on(ben, hid, pg, carol)


# ---- S5, S6, N1, N2 and rings: codebooks ------------------------------------------------------------
def _water(anna, ben, carol):
    with anna:
        codebooks.create(anna.ws, "water", "Water", "project", "csv", {"csv": "code,description\nA,aaa\nB,bbb\nC,ccc\n"})
    for r in (ben, carol):
        r.bring_in(anna.send())


def _edit(p, change):
    with p:
        st = codebooks.load(p.ws, "water")
        codes = [dict(c) for c in st["codes"]]
        change(codes)
        codebooks.save(p.ws, "water", {**st, "codes": codes})


def _describe(code, value):
    def change(codes):
        next(c for c in codes if c["code"] == code)["description"] = value
    return change


def _remove(code):
    return lambda codes: codes.remove(next(c for c in codes if c["code"] == code))


def _codes(p):
    with p:
        return {c.code: c.description for c in frameworks.get("water", p.ws).codes.values()}


def _clashes(p):
    with p:
        return [(c["theirs"]["description"], c["name"], c["removed_here"]) for c in codebooks.load(p.ws, "water")["clashes"]]


def _quiet(rep) -> bool:
    c = rep["codebooks"]
    return not (c["new"] or c["updated"] or c["clash"] or c["merged"])


def test_a_code_both_changed_stays_yours_in_both_copies(abc):
    anna, ben, carol = abc
    _water(anna, ben, carol)
    _edit(anna, _describe("A", "Anna's A"))
    _edit(ben, _describe("A", "Ben's A"))
    ben.bring_in(anna.send())
    anna.bring_in(ben.send())
    assert _codes(anna)["A"] == "Anna's A" and _clashes(anna) == [("Ben's A", "Ben", False)]
    assert _codes(ben)["A"] == "Ben's A" and _clashes(ben) == [("Anna's A", "Anna", False)]
    for _ in range(2):                                   # and the two go quiet
        assert _quiet(ben.bring_in(anna.send())) and _quiet(anna.bring_in(ben.send()))
    with ben:                                            # Keep mine holds when Anna changes another code
        codebooks.settle_clash(ben.ws, "water", codebooks.load(ben.ws, "water")["clashes"][0]["uid"], "mine")
    _edit(anna, _describe("C", "Anna's C"))
    rep = ben.bring_in(anna.send())
    assert rep["codebooks"]["merged"][0]["theirs"] == ["C"] and not rep["codebooks"]["merged"][0]["clash"]
    assert _codes(ben) == {"A": "Ben's A", "B": "bbb", "C": "Anna's C"} and not _clashes(ben)


def test_a_code_you_removed_stays_removed_when_the_colleague_who_changed_it_sends_back(abc):
    anna, ben, carol = abc
    _water(anna, ben, carol)
    _edit(anna, _remove("A"))
    _edit(ben, _describe("A", "Ben's A"))
    ben.bring_in(anna.send())
    assert _codes(ben)["A"] == "Ben's A"                  # he changed it after she removed it: it stays in his
    anna.bring_in(ben.send())
    assert "A" not in _codes(anna) and _clashes(anna) == [("Ben's A", "Ben", True)]
    assert _quiet(ben.bring_in(anna.send())) and _quiet(anna.bring_in(ben.send()))


@pytest.mark.parametrize("ben_first", [True, False])
def test_a_code_reworded_here_and_removed_by_a_colleague_stays_whoever_sends_first(abc, ben_first):
    """Carol rewords A, Anna removes it, Ben takes Anna's file and then Carol's. Carol takes Ben's and Anna's files in
    either order: her code stays as she worded it."""
    anna, ben, carol = abc
    _water(anna, ben, carol)
    _edit(carol, _describe("A", "Carol's A"))
    _edit(anna, _remove("A"))
    ben.bring_in(anna.send())
    ben.bring_in(carol.send())
    assert "A" not in _codes(ben) and _clashes(ben) == [("Carol's A", "Carol", True)]
    fa, fb = anna.send(), ben.send()
    for f in ((fb, fa) if ben_first else (fa, fb)):
        carol.bring_in(f)
    assert _codes(carol)["A"] == "Carol's A", _codes(carol)
    assert not _clashes(carol)


# ---- S6 ---------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("earlier", ["anna", "carol"])
@pytest.mark.parametrize("who_changes", ["anna", "carol"])
def test_opposite_merges_settled_in_one_copy_leave_one_code_in_the_other(abc, who_changes, earlier, monkeypatch):
    """Anna merges B into C, Carol C into B (`earlier`: whose merge is the earlier, which stands). Carol takes Anna's
    file (one merge stands, the other is undone, in her copy). Before the file goes back, one of them changes another
    code, so the two codebooks are merged code by code: both hold the same one code of the two, never neither."""
    anna, ben, carol = abc
    _water(anna, ben, carol)
    times = ("2026-11-20T10:00:01+00:00", "2026-11-20T10:00:05+00:00")
    for p, (src, dst), at in ((anna, "BC", times[earlier != "anna"]), (carol, "CB", times[earlier != "carol"])):
        monkeypatch.setattr(codebooks, "now", lambda at=at: at)
        with p:
            _merge(p.ws, "water", src, dst)
    monkeypatch.undo()
    carol.bring_in(anna.send())
    left = set(_codes(carol)) - {"A"}
    assert left == ({"C"} if earlier == "anna" else {"B"}), _codes(carol)
    _edit(anna if who_changes == "anna" else carol, _describe("A", "A, said anew"))
    anna.bring_in(carol.send())
    assert set(_codes(anna)) - {"A"} == left, _codes(anna)
    carol.bring_in(anna.send())
    assert set(_codes(carol)) - {"A"} == left, _codes(carol)
    assert _codes(anna) == _codes(carol)


def test_the_ring_of_three_merges_leaves_one_code_in_every_copy(abc, monkeypatch):
    """S6, rings: Anna merges A into B, Ben B into C, Carol C into A, each before any exchange. After the files went
    round, every copy holds the same one code of the three (the merge that closed the ring is undone), never none."""
    anna, ben, carol = abc
    with anna:
        codebooks.create(anna.ws, "ring", "Ring", "project", "csv", {"csv": "code,description\nA,aaa\nB,bbb\nC,ccc\nD,ddd\n"})
    for r in (ben, carol):
        r.bring_in(anna.send())
    for p, (src, dst), at in ((anna, "AB", "2026-11-20T10:00:01+00:00"), (ben, "BC", "2026-11-20T10:00:02+00:00"),
                              (carol, "CA", "2026-11-20T10:00:03+00:00")):
        monkeypatch.setattr(codebooks, "now", lambda at=at: at)
        with p:
            _merge(p.ws, "ring", src, dst)
    monkeypatch.undo()
    for _ in range(2):
        for s, r in ((anna, ben), (ben, carol), (carol, anna), (anna, carol), (carol, ben), (ben, anna)):
            r.bring_in(s.send())
    got = []
    for p in (anna, ben, carol):
        with p:
            got.append(sorted(frameworks.get("ring", p.ws).codes))
    assert got[0] == got[1] == got[2] and len(got[0]) == 2 and "D" in got[0], got


@pytest.mark.parametrize("carol_first", [True, False])
def test_a_code_you_removed_stays_removed_when_a_merge_of_it_is_undone(abc, carol_first, monkeypatch):
    """Ben removes B. Anna merges C into B, Carol later B into C; Anna takes Carol's file (hers stands, Carol's is
    undone). Ben takes Anna's and Carol's files in either order: B stays removed, as he removed it. Undoing Carol's
    merge gives back only what her merge took away; when Ben had taken Carol's file first, it brought back the B he had
    removed himself, so the order of the files decided."""
    anna, ben, carol = abc
    _water(anna, ben, carol)
    _edit(ben, _remove("B"))
    for p, (src, dst), at in ((anna, "CB", "2026-11-20T10:00:01+00:00"), (carol, "BC", "2026-11-20T10:00:05+00:00")):
        monkeypatch.setattr(codebooks, "now", lambda at=at: at)
        with p:
            _merge(p.ws, "water", src, dst)
    monkeypatch.undo()
    anna.bring_in(carol.send())
    assert set(_codes(anna)) == {"A", "B"}, _codes(anna)
    fa, fc = anna.send(), carol.send()
    for f in ((fc, fa) if carol_first else (fa, fc)):
        ben.bring_in(f)
    assert _codes(ben) == {"A": "aaa"}, _codes(ben)
    assert not _clashes(ben)


@pytest.mark.parametrize("carol_first", [True, False])
def test_a_code_you_removed_stays_removed_before_anyone_undid_the_merge_of_it(abc, carol_first, monkeypatch):
    """The same, but Anna sends her file before she took Carol's, so no undo is written yet: Ben, who removed B, keeps
    it removed in either order (taking Carol's file first, B came back)."""
    anna, ben, carol = abc
    _water(anna, ben, carol)
    _edit(ben, _remove("B"))
    for p, (src, dst), at in ((anna, "CB", "2026-11-20T10:00:01+00:00"), (carol, "BC", "2026-11-20T10:00:05+00:00")):
        monkeypatch.setattr(codebooks, "now", lambda at=at: at)
        with p:
            _merge(p.ws, "water", src, dst)
    monkeypatch.undo()
    fa, fc = anna.send(), carol.send()
    for f in ((fc, fa) if carol_first else (fa, fc)):
        ben.bring_in(f)
    assert _codes(ben) == {"A": "aaa"}, _codes(ben)
    assert not _clashes(ben)


@pytest.mark.parametrize("ben_took_anna", [True, False])
def test_a_colleagues_removal_reaches_you_whether_or_not_they_took_your_merge(abc, ben_took_anna, monkeypatch):
    """The other side of the same: Ben removes B and takes Carol's file (her merge of B into C), with Anna's or
    without. Anna, whose merge of C into B stands, takes Ben's file: B goes, as a code he removed and she did not change
    does. Without Anna's file in his copy, Carol's merge was taken for what took B away in his, and B stayed."""
    anna, ben, carol = abc
    _water(anna, ben, carol)
    _edit(ben, _remove("B"))
    for p, (src, dst), at in ((anna, "CB", "2026-11-20T10:00:01+00:00"), (carol, "BC", "2026-11-20T10:00:05+00:00")):
        monkeypatch.setattr(codebooks, "now", lambda at=at: at)
        with p:
            _merge(p.ws, "water", src, dst)
    monkeypatch.undo()
    anna.bring_in(carol.send())
    if ben_took_anna:
        ben.bring_in(anna.send())
    ben.bring_in(carol.send())
    anna.bring_in(ben.send())
    assert _codes(anna) == {"A": "aaa"}, _codes(anna)


def test_a_codebook_changed_right_after_it_came_in_is_merged_as_one_persons_change(abc):
    """N1: Ben takes Anna's new codebook and rewords A before he ever sends; Carol takes it and removes C. Anna, who
    reworded B meanwhile, takes both files: Ben's A comes in without a clash, and C is removed."""
    anna, ben, carol = abc
    _water(anna, ben, carol)
    _edit(ben, _describe("A", "Ben's A"))
    _edit(carol, _remove("C"))
    _edit(anna, _describe("B", "Anna's B"))
    rep = anna.bring_in(ben.send())
    assert rep["codebooks"]["merged"][0]["theirs"] == ["A"] and not rep["codebooks"]["merged"][0]["clash"]
    rep = anna.bring_in(carol.send())
    assert rep["codebooks"]["merged"][0]["removed"] == ["C"]
    assert _codes(anna) == {"A": "Ben's A", "B": "Anna's B"} and not _clashes(anna)


def test_a_codebook_brought_up_to_date_whole_keeps_the_version_it_had(abc):
    """N2: Ben rewords A; Anna, who changed nothing, takes his file: her codebook is brought up to date and the version
    she had is in History."""
    anna, ben, carol = abc
    _water(anna, ben, carol)
    _edit(ben, _describe("A", "Ben's A"))
    with anna:
        before = codebooks.load(anna.ws, "water")["versions"]
    rep = anna.bring_in(ben.send())
    assert rep["codebooks"]["updated"] == ["water"]
    with anna:
        assert codebooks.load(anna.ws, "water")["versions"] == before + 1


# ---------------------------------------------------------------------------------------------------------------------
# What the machine (tests/test_sync_journey.py) found, as the programs it printed, pasted as they were. Each passes with
# the machine's narrowing for it gone. `heavy`: a machine run takes 10 to 60 seconds.
# ---------------------------------------------------------------------------------------------------------------------


@pytest.mark.heavy
def test_found_s1_the_printed_program(monkeypatch):
    from test_sync_journey import CAPS, PROFILE_NAME, SyncJourney

    monkeypatch.setitem(CAPS, PROFILE_NAME, None)   # (the programs were found by the long profile, which has no spending cap)
    state = SyncJourney()
    state.team(order=[2, 1, 0], channel='folder')
    state.inv_copies()
    state.macro_more(k=3, kind_i=3, p=0, perm=[2, 1, 0], same_second=False, shift=1, third_first=True)
    state.inv_copies()
    state.macro_more(k=3, kind_i=20, p=0, perm=[1, 2, 0], same_second=True, shift=1, third_first=True)
    state.inv_copies()
    state.replay(kind_i=4, s=0, shift=2)
    state.inv_copies()
    state.macro_more(k=2, kind_i=3, p=2, perm=[2, 1, 0], same_second=True, shift=1, third_first=False)
    state.inv_copies()
    state.macro(k=3, kind_i=13, p=2, perm=[0, 1, 2], same_second=False, shift=2, third_first=True)
    state.inv_copies()
    state.remove_check(a=3, p=0)
    state.inv_copies()
    state.macro(k=2, kind_i=15, p=1, perm=[1, 2, 0], same_second=False, shift=2, third_first=True)
    state.inv_copies()
    state.macro_more(k=2, kind_i=12, p=2, perm=[1, 0, 2], same_second=False, shift=2, third_first=True)
    state.inv_copies()
    state.order(k=2, perm=[0, 2, 1], r=1)
    state.inv_copies()
    state.macro_more(k=3, kind_i=13, p=2, perm=[2, 0, 1], same_second=True, shift=2, third_first=True)
    state.inv_copies()
    state.macro(k=2, kind_i=20, p=2, perm=[2, 0, 1], same_second=True, shift=2, third_first=False)
    state.inv_copies()
    state.round_trip(a=1, shift=1)
    state.inv_copies()
    state.macro_more(k=2, kind_i=0, p=0, perm=[2, 1, 0], same_second=False, shift=2, third_first=True)
    state.inv_copies()
    state.teardown()



@pytest.mark.heavy
def test_found_s2_the_printed_program(monkeypatch):
    from test_sync_journey import CAPS, PROFILE_NAME, SyncJourney

    monkeypatch.setitem(CAPS, PROFILE_NAME, None)   # (the programs were found by the long profile, which has no spending cap)
    state = SyncJourney()
    state.team(channel='folder', order=[0, 1, 2])
    state.inv_copies()
    state.macro(k=2, kind_i=0, p=0, perm=[0, 1, 2], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.macro(k=2, kind_i=0, p=0, perm=[0, 1, 2], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.converge()
    state.inv_copies()
    state.macro(k=2, kind_i=0, p=0, perm=[0, 1, 2], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.macro(k=2, kind_i=0, p=0, perm=[0, 1, 2], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.remove_check(a=0, p=0)
    state.inv_copies()
    state.macro(k=2, kind_i=0, p=0, perm=[0, 1, 2], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.macro(k=2, kind_i=0, p=0, perm=[0, 1, 2], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.round(p=0, same_second=False)
    state.inv_copies()
    state.macro(k=2, kind_i=0, p=0, perm=[0, 1, 2], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.macro(k=2, kind_i=0, p=0, perm=[0, 1, 2], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.round(p=0, same_second=False)
    state.inv_copies()
    state.macro(k=2, kind_i=0, p=0, perm=[0, 1, 2], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.teardown()


@pytest.mark.heavy
def test_found_s3_the_printed_program(monkeypatch):
    from test_sync_journey import CAPS, PROFILE_NAME, SyncJourney

    monkeypatch.setitem(CAPS, PROFILE_NAME, None)   # (the programs were found by the long profile, which has no spending cap)
    state = SyncJourney()
    state.team(order=[2, 0, 1], channel='space')
    state.inv_copies()
    state.macro_more(k=2, kind_i=0, p=1, perm=[2, 1, 0], same_second=True, shift=2, third_first=False)
    state.inv_copies()
    state.macro(k=2, kind_i=13, p=0, perm=[0, 2, 1], same_second=True, shift=1, third_first=False)
    state.inv_copies()
    state.macro_more(k=3, kind_i=13, p=1, perm=[0, 1, 2], same_second=False, shift=2, third_first=True)
    state.inv_copies()
    state.macro_more(k=2, kind_i=0, p=1, perm=[2, 0, 1], same_second=True, shift=1, third_first=False)
    state.inv_copies()
    state.macro(k=2, kind_i=20, p=2, perm=[2, 1, 0], same_second=True, shift=1, third_first=True)
    state.inv_copies()
    state.send_zip(cli_i=1, s=2, same_second=False, shift=1)
    state.inv_copies()
    state.macro(k=2, kind_i=0, p=2, perm=[0, 2, 1], same_second=True, shift=1, third_first=True)
    state.inv_copies()
    state.macro(k=2, kind_i=13, p=2, perm=[2, 0, 1], same_second=True, shift=2, third_first=False)
    state.inv_copies()
    state.round(p=2, same_second=False)
    state.inv_copies()
    state.macro_more(k=3, kind_i=5, p=1, perm=[2, 1, 0], same_second=False, shift=2, third_first=False)
    state.inv_copies()
    state.macro_more(k=2, kind_i=0, p=0, perm=[2, 1, 0], same_second=False, shift=2, third_first=False)
    state.inv_copies()
    state.add_document(key_i=3, p=1, same_second=True, twice=True)
    state.inv_copies()
    state.send_zip(cli_i=2, s=0, same_second=False, shift=2)
    state.inv_copies()
    state.send_zip(cli_i=3, s=1, same_second=True, shift=2)
    state.inv_copies()
    state.round_trip(a=2, shift=1)
    state.inv_copies()
    state.remove_check(a=1, p=0)
    state.inv_copies()
    state.order(k=2, perm=[2, 1, 0], r=2)
    state.inv_copies()
    state.round_trip(a=0, shift=1)
    state.inv_copies()
    state.replay(kind_i=2, s=2, shift=1)
    state.inv_copies()
    state.round(p=1, same_second=False)
    state.inv_copies()
    state.send_zip(cli_i=2, s=2, same_second=False, shift=2)
    state.inv_copies()
    state.add_document(key_i=1, p=2, same_second=True, twice=True)
    state.inv_copies()
    state.round(p=1, same_second=False)
    state.inv_copies()
    state.add_document(key_i=0, p=2, same_second=True, twice=True)
    state.inv_copies()
    state.converge()
    state.inv_copies()
    state.replay(kind_i=4, s=2, shift=2)
    state.inv_copies()
    state.add_document(key_i=3, p=0, same_second=False, twice=False)
    state.inv_copies()
    state.replay(kind_i=1, s=0, shift=2)
    state.teardown()


@pytest.mark.heavy
def test_found_s5_the_printed_program(monkeypatch):
    from test_sync_journey import CAPS, PROFILE_NAME, SyncJourney

    monkeypatch.setitem(CAPS, PROFILE_NAME, None)   # (the programs were found by the long profile, which has no spending cap)
    state = SyncJourney()
    state.team(order=[2, 1, 0], channel='folder')
    state.inv_copies()
    state.macro(k=2, kind_i=12, p=1, perm=[0, 2, 1], same_second=False, shift=2, third_first=True)
    state.inv_copies()
    state.macro(k=3, kind_i=15, p=0, perm=[0, 1, 2], same_second=True, shift=2, third_first=True)
    state.inv_copies()
    state.replay(kind_i=1, s=0, shift=1)
    state.inv_copies()
    state.macro(k=2, kind_i=3, p=0, perm=[2, 1, 0], same_second=True, shift=2, third_first=True)
    state.inv_copies()
    state.macro(k=2, kind_i=5, p=1, perm=[0, 2, 1], same_second=True, shift=2, third_first=False)
    state.inv_copies()
    state.send_zip(cli_i=0, s=2, same_second=True, shift=2)
    state.inv_copies()
    state.macro(k=3, kind_i=13, p=2, perm=[1, 2, 0], same_second=False, shift=2, third_first=True)
    state.teardown()


@pytest.mark.heavy
def test_found_s6_the_printed_program(monkeypatch):
    from test_sync_journey import CAPS, PROFILE_NAME, SyncJourney

    monkeypatch.setitem(CAPS, PROFILE_NAME, None)   # (the programs were found by the long profile, which has no spending cap)
    state = SyncJourney()
    state.team(order=[0, 1, 2], channel='space')
    state.inv_copies()
    state.macro_more(k=3, kind_i=11, p=0, perm=[1, 2, 0], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.macro_more(k=3, kind_i=15, p=0, perm=[2, 1, 0], same_second=True, shift=1, third_first=False)
    state.inv_copies()
    state.check(claim_i=0, p=1, same_second=True)
    state.inv_copies()
    state.macro(k=3, kind_i=2, p=2, perm=[0, 1, 2], same_second=True, shift=1, third_first=False)
    state.inv_copies()
    state.macro_more(k=2, kind_i=10, p=0, perm=[1, 0, 2], same_second=False, shift=2, third_first=False)
    state.teardown()


@pytest.mark.heavy
def test_found_s7_the_printed_program(monkeypatch):
    from test_sync_journey import CAPS, PROFILE_NAME, SyncJourney

    monkeypatch.setitem(CAPS, PROFILE_NAME, None)   # (the programs were found by the long profile, which has no spending cap)
    state = SyncJourney()
    state.team(channel='space', order=[2, 0, 1])
    state.inv_copies()
    state.macro_more(k=3, kind_i=4, p=0, perm=[0, 1, 2], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.macro_more(k=3, kind_i=7, p=1, perm=[1, 2, 0], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.remove_check(a=6, p=1)
    state.inv_copies()
    state.macro_more(k=3, kind_i=13, p=0, perm=[2, 1, 0], same_second=True, shift=1, third_first=True)
    state.inv_copies()
    state.macro_more(k=3, kind_i=0, p=0, perm=[2, 0, 1], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.macro_more(k=3, kind_i=3, p=0, perm=[0, 2, 1], same_second=True, shift=1, third_first=False)
    state.inv_copies()
    state.macro_more(k=3, kind_i=0, p=1, perm=[2, 0, 1], same_second=False, shift=1, third_first=True)
    state.inv_copies()
    state.macro_more(k=3, kind_i=8, p=0, perm=[0, 2, 1], same_second=False, shift=2, third_first=True)
    state.inv_copies()
    state.round(p=1, same_second=True)
    state.inv_copies()
    state.macro_more(k=2, kind_i=12, p=0, perm=[0, 2, 1], same_second=True, shift=2, third_first=False)
    state.inv_copies()
    state.macro_more(k=3, kind_i=20, p=2, perm=[0, 1, 2], same_second=False, shift=2, third_first=False)
    state.inv_copies()
    state.check(claim_i=3, p=0, same_second=True)
    state.inv_copies()
    state.fault(kind_i=0, n=4, p=2)
    state.inv_copies()
    state.replay(kind_i=3, s=1, shift=2)
    state.inv_copies()
    state.fault(kind_i=0, n=2, p=2)
    state.inv_copies()
    state.add_document(key_i=2, p=2, same_second=False, twice=False)
    state.inv_copies()
    state.fault(kind_i=0, n=4, p=1)
    state.inv_copies()
    state.fault(kind_i=1, n=3, p=0)
    state.inv_copies()
    state.order(k=2, perm=[1, 2, 0], r=1)
    state.inv_copies()
    state.edit(a=4, b=4, p=0, same_second=True, verdict='supports', what='judge')
    state.inv_copies()
    state.edit(a=3, b=3, p=0, same_second=True, verdict=None, what='code_describe')
    state.inv_copies()
    state.add_document(key_i=0, p=0, same_second=False, twice=True)
    state.inv_copies()
    state.converge()
    state.inv_copies()
    state.fault(kind_i=1, n=3, p=0)
    state.inv_copies()
    state.replay(kind_i=4, s=2, shift=2)
    state.inv_copies()
    state.replay(kind_i=5, s=0, shift=1)
    state.inv_copies()
    state.edit(a=9, b=8, p=2, same_second=False, verdict=None, what='code_merge')
    state.inv_copies()
    state.check(claim_i=0, p=2, same_second=False)
    state.inv_copies()
    state.round(p=2, same_second=False)
    state.inv_copies()
    state.check(claim_i=0, p=2, same_second=False)
    state.inv_copies()
    state.edit(a=0, b=3, p=0, same_second=False, verdict='supports', what='note_edit')
    state.inv_copies()
    state.add_document(key_i=3, p=0, same_second=False, twice=False)
    state.inv_copies()
    state.add_document(key_i=1, p=0, same_second=True, twice=True)
    state.inv_copies()
    state.replay(kind_i=0, s=1, shift=2)
    state.teardown()


@pytest.mark.heavy
def test_found_s8_the_printed_program(monkeypatch):
    from test_sync_journey import CAPS, PROFILE_NAME, SyncJourney

    monkeypatch.setitem(CAPS, PROFILE_NAME, None)   # (the programs were found by the long profile, which has no spending cap)
    state = SyncJourney()
    state.team(channel='folder', order=[1, 2, 0])
    state.inv_copies()
    state.macro(k=3, kind_i=7, p=1, perm=[1, 0, 2], same_second=False, shift=1, third_first=True)
    state.inv_copies()
    state.macro(k=3, kind_i=17, p=2, perm=[2, 0, 1], same_second=False, shift=1, third_first=True)
    state.inv_copies()
    state.edit(a=0, b=0, p=2, same_second=False, verdict='not_relevant', what='note_remove')
    state.inv_copies()
    state.macro(k=2, kind_i=4, p=1, perm=[2, 0, 1], same_second=True, shift=2, third_first=True)
    state.inv_copies()
    state.macro_more(k=3, kind_i=14, p=2, perm=[2, 0, 1], same_second=False, shift=2, third_first=False)
    state.inv_copies()
    state.check(claim_i=3, p=0, same_second=False)
    state.inv_copies()
    state.macro(k=3, kind_i=15, p=2, perm=[0, 2, 1], same_second=False, shift=2, third_first=False)
    state.inv_copies()
    state.macro_more(k=3, kind_i=2, p=1, perm=[2, 0, 1], same_second=True, shift=1, third_first=False)
    state.inv_copies()
    state.edit(a=7, b=8, p=1, same_second=True, verdict='partially_supports', what='rename')
    state.inv_copies()
    state.macro_more(k=3, kind_i=9, p=1, perm=[2, 1, 0], same_second=True, shift=2, third_first=False)
    state.inv_copies()
    state.macro_more(k=3, kind_i=10, p=0, perm=[2, 0, 1], same_second=False, shift=1, third_first=True)
    state.inv_copies()
    state.teardown()


@pytest.mark.heavy
def test_found_s9_the_printed_program(monkeypatch):
    from test_sync_journey import CAPS, PROFILE_NAME, SyncJourney

    monkeypatch.setitem(CAPS, PROFILE_NAME, None)   # (the programs were found by the long profile, which has no spending cap)
    state = SyncJourney()
    state.team(order=[1, 0, 2], channel='space')
    state.inv_copies()
    state.macro(k=3, kind_i=17, p=1, perm=[1, 2, 0], same_second=False, shift=1, third_first=True)
    state.inv_copies()
    state.macro_more(k=2, kind_i=18, p=2, perm=[1, 0, 2], same_second=True, shift=1, third_first=False)
    state.inv_copies()
    state.macro_more(k=3, kind_i=19, p=0, perm=[2, 0, 1], same_second=True, shift=1, third_first=False)
    state.inv_copies()
    state.macro(k=2, kind_i=6, p=2, perm=[1, 2, 0], same_second=True, shift=1, third_first=False)
    state.inv_copies()
    state.macro(k=3, kind_i=7, p=2, perm=[2, 0, 1], same_second=True, shift=1, third_first=True)
    state.inv_copies()
    state.macro(k=2, kind_i=18, p=1, perm=[2, 1, 0], same_second=True, shift=2, third_first=True)
    state.inv_copies()
    state.macro_more(k=3, kind_i=18, p=0, perm=[0, 1, 2], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.macro_more(k=3, kind_i=20, p=1, perm=[2, 0, 1], same_second=False, shift=2, third_first=False)
    state.inv_copies()
    state.check(claim_i=4, p=0, same_second=False)
    state.inv_copies()
    state.macro(k=2, kind_i=13, p=0, perm=[0, 2, 1], same_second=False, shift=1, third_first=True)
    state.inv_copies()
    state.replay(kind_i=2, s=0, shift=2)
    state.inv_copies()
    state.converge()
    state.inv_copies()
    state.edit(a=2, b=4, p=1, same_second=True, verdict='refutes', what='mark')
    state.inv_copies()
    state.remove_check(a=4, p=2)
    state.inv_copies()
    state.check(claim_i=4, p=0, same_second=True)
    state.inv_copies()
    state.edit(a=4, b=5, p=1, same_second=False, verdict='supports', what='code_merge')
    state.inv_copies()
    state.replay(kind_i=1, s=2, shift=1)
    state.inv_copies()
    state.round(p=0, same_second=False)
    state.inv_copies()
    state.replay(kind_i=3, s=2, shift=1)
    state.inv_copies()
    state.send_zip(cli_i=0, s=1, same_second=True, shift=2)
    state.inv_copies()
    state.edit(a=2, b=4, p=1, same_second=True, verdict='not_relevant', what='note')
    state.inv_copies()
    state.round(p=2, same_second=False)
    state.inv_copies()
    state.round(p=1, same_second=True)
    state.inv_copies()
    state.round_trip(a=2, shift=1)
    state.inv_copies()
    state.replay(kind_i=0, s=1, shift=2)
    state.inv_copies()
    state.send_zip(cli_i=2, s=0, same_second=False, shift=2)
    state.inv_copies()
    state.round_trip(a=2, shift=2)
    state.inv_copies()
    state.check(claim_i=2, p=0, same_second=False)
    state.inv_copies()
    state.round(p=1, same_second=True)
    state.inv_copies()
    state.replay(kind_i=2, s=0, shift=1)
    state.inv_copies()
    state.edit(a=4, b=1, p=2, same_second=False, verdict='refutes', what='code_remove')
    state.inv_copies()
    state.edit(a=6, b=2, p=0, same_second=False, verdict=None, what='note')
    state.inv_copies()
    state.send_zip(cli_i=3, s=0, same_second=False, shift=1)
    state.inv_copies()
    state.replay(kind_i=5, s=1, shift=1)
    state.inv_copies()
    state.round(p=2, same_second=True)
    state.inv_copies()
    state.replay(kind_i=4, s=0, shift=1)
    state.inv_copies()
    state.edit(a=9, b=8, p=2, same_second=True, verdict='not_relevant', what='note_remove')
    state.inv_copies()
    state.send_zip(cli_i=1, s=2, same_second=False, shift=1)
    state.inv_copies()
    state.teardown()


# ---------------------------------------------------------------------------------------------------------------------
# Amendment 1: the designer's four doubts about changes that never travel (sync/merge.py `_judgements`, `_links`,
# `_bibliography`, `_labels`), each settled by a direct test.
# ---------------------------------------------------------------------------------------------------------------------
def _hid_and_claim(anna):
    with anna:
        hid = claimcheck.check_hypothesis(anna.ws, CLAIM, BaselineBackend(), "baseline", k=3)
        sharing.share(anna.ws, [{"kind": "check", "key": hid}])
        return hid, anna.ws.scalar("SELECT claim_id FROM user_claims WHERE hyp_id=?", (hid,))


def test_a_judgements_comment_changed_at_once_after_its_verdict_travels(abc):
    """Doubt 1 (merge.py about 988): a verdict, then its comment, set in one second. Not a bug: a judgement's `at` is timed to
    the microsecond (`people.record_judgement`), so the second write is later and the upsert's `excluded.at > at` takes it."""
    anna, ben, carol = abc
    hid, cid = _hid_and_claim(anna)
    ben.bring_in(anna.send())
    with anna:
        pas = anna.ws.scalar("SELECT passage_id FROM verifications WHERE subject_id=? LIMIT 1", (cid,))
        claimcheck.set_judgement(anna.ws, cid, pas, "refutes")
        claimcheck.set_judgement(anna.ws, cid, pas, "refutes", note="the comment")
    ben.bring_in(anna.send())
    with ben:
        rows = ben.ws._conn().execute("SELECT verdict, note FROM judgements WHERE claim_id=? AND passage_id=?", (cid, pas)).fetchall()
    assert [tuple(r) for r in rows] == [("refutes", "the comment")]


def _terms_pair(p):
    from enlens_claims import terms

    with p:
        terms.build(p.ws)
        ids = [r[0] for r in p.ws._conn().execute("SELECT term_id FROM terms ORDER BY term_id LIMIT 2")]
    return ids


def test_a_changed_relation_between_two_terms_reaches_a_colleague(abc):
    """Doubt 2 (merge.py `_links`, `INSERT OR IGNORE` of concept_links): Anna adds a link `same` between two terms and
    shares it; Ben takes it. She then adds the pair again as `related` (the card's change): `set_link` replaces her own row, but
    Ben keeps the first relation. Manual (how-two-copies-come-together.md): "a newer version replaces the older one"."""
    from enlens_claims import terms

    anna, ben, carol = abc
    for p in (anna, ben):
        a, b = _terms_pair(p)
    with anna:
        terms.set_link(anna.ws, a, b, "add", "same")
        sharing.share(anna.ws, [{"kind": "link", "key": f"{min(a, b)}|{max(a, b)}"}])
    ben.bring_in(anna.send())
    with anna:
        terms.set_link(anna.ws, a, b, "add", "related")
    ben.bring_in(anna.send())
    with ben:
        got = [r[0] for r in ben.ws._conn().execute("SELECT relation FROM concept_links WHERE a=? AND b=? AND source='person'", (min(a, b), max(a, b)))]
    assert got == ["related"], got


def test_a_bibliography_link_changed_from_confirmed_to_rejected_travels(abc):
    """Doubt 3 (merge.py `_bibliography`): the incoming link replaces the held one only while the held one is undecided. Anna
    confirms a work for a document; Ben takes it; Anna then rejects it: Ben keeps `confirmed`. Manual: a newer version replaces the older."""
    from enlens_claims import bibliography

    anna, ben, carol = abc
    meta = {"kind": "csl", "library": "x", "collection": "y", "format": "json"}
    doc = _first_doc(anna)
    for p in (anna, ben):
        with p:
            p.ws.set_meta("bibliography", meta)
            with p.ws.connect() as cx:
                cx.execute("INSERT OR IGNORE INTO bib_items(item_key, item_type, title) VALUES ('w1', 'book', 'A work')")
    with anna:
        bibliography.decide(anna.ws, "w1", doc, "same")
    ben.bring_in(anna.send())
    with anna:
        bibliography.decide(anna.ws, "w1", doc, "different")
    ben.bring_in(anna.send())
    with ben:
        got = ben.ws.scalar("SELECT status FROM bib_links WHERE item_key='w1' AND doc_id=?", (doc,))
    assert got == "rejected", got


def test_a_changed_relevance_of_a_persons_own_label_travels(abc):
    """Doubt 4 (merge.py `_labels`, about 464): Anna's own label, then her review "change relevance", reach Ben. Not a bug:
    a person changes their label's relevance as a review (`profile.set_label`), and reviews travel as a log."""
    from enlens_claims import codebooks, profile

    anna, ben, carol = abc
    with anna:
        codebooks.create(anna.ws, "cb", "cb", "project", "fresh")
        st = codebooks.state_of(anna.ws, "cb")
        st["codes"] = [{"code": "K1", "description": "d", "group": "", "include": "", "exclude": "", "keywords": "", "examples": []}]
        codebooks.save(anna.ws, "cb", st)
        pas = anna.ws.scalar("SELECT passage_id FROM passages LIMIT 1")
        lid = profile.add_label(anna.ws, "cb", pas, "K1")
        sharing.share(anna.ws, [{"kind": "codebook", "key": "cb"}])
    ben.bring_in(anna.send())
    with anna:
        profile.set_label(anna.ws, lid, "change", relevance="mentioned")
    ben.bring_in(anna.send())
    with ben:
        got = [r[0] for r in ben.ws._conn().execute("SELECT corrected FROM reviews WHERE item_kind='label' AND item_id=?", (lid,))]
    assert got and "mentioned" in got[-1], got


def test_a_label_made_again_with_another_relevance_reaches_a_colleague(abc):
    """Doubt 4, the other way a person changes their own label (merge.py `_labels`, `INSERT OR IGNORE`): the same passage and
    code labelled again as `mentioned` replaces Anna's row (`INSERT OR REPLACE`, same id); Ben keeps `main`."""
    from enlens_claims import codebooks, profile

    anna, ben, carol = abc
    with anna:
        codebooks.create(anna.ws, "cb", "cb", "project", "fresh")
        st = codebooks.state_of(anna.ws, "cb")
        st["codes"] = [{"code": "K1", "description": "d", "group": "", "include": "", "exclude": "", "keywords": "", "examples": []}]
        codebooks.save(anna.ws, "cb", st)
        pas = anna.ws.scalar("SELECT passage_id FROM passages LIMIT 1")
        lid = profile.add_label(anna.ws, "cb", pas, "K1")
        sharing.share(anna.ws, [{"kind": "codebook", "key": "cb"}])
    ben.bring_in(anna.send())
    with anna:
        profile.add_label(anna.ws, "cb", pas, "K1", relevance="mentioned")
    ben.bring_in(anna.send())
    with ben:
        got = ben.ws.scalar("SELECT relevance FROM labels WHERE label_id=?", (lid,))
    assert got == "mentioned", got


def test_a_judgement_on_a_colleagues_version_kept_as_a_clash_copy_reaches_them(abc):
    """Amendment row C6. Carol sets a check's note; Anna, the maker, holds Carol's version beside hers as a clash copy and
    judges an excerpt on it; Ben, who set a note of his own too, took Carol's file and holds her version as his own clash copy,
    takes Anna's file.
    Manual ("Each person's judgements"): each judgement is kept under the name of who made it, and the card lists those of
    others; here Ben never sees Anna's judgement.
    (The machine filed it as FOUND?-S13; the review's M4 is the same fault.)"""
    anna, ben, carol = abc
    hid, cid = _hid_and_claim(anna)
    for r in (ben, carol):
        r.bring_in(anna.send())
    with ben:
        claimcheck.set_note(ben.ws, hid, "ben's version")
    anna.bring_in(ben.send())
    with carol:
        claimcheck.set_note(carol.ws, hid, "carol's version")
    fc = carol.send()
    anna.bring_in(fc)
    ben.bring_in(fc)
    with anna:
        copy = [h for h, in anna.ws._conn().execute("SELECT key FROM sync_copies WHERE kind='check'") if (anna.ws.scalar("SELECT note FROM hypotheses WHERE hyp_id=?", (h,)) or "") == "carol's version"][0]
        ccid = anna.ws.scalar("SELECT claim_id FROM user_claims WHERE hyp_id=?", (copy,))
        pas = anna.ws.scalar("SELECT passage_id FROM verifications WHERE subject_id=? LIMIT 1", (ccid,))
        claimcheck.set_judgement(anna.ws, ccid, pas, "refutes", note="on the copy")
    ben.bring_in(anna.send())
    with ben:
        bcopy = [h for h, in ben.ws._conn().execute("SELECT key FROM sync_copies WHERE kind='check'") if (ben.ws.scalar("SELECT note FROM hypotheses WHERE hyp_id=?", (h,)) or "") == "carol's version"][0]
        got = ben.ws._conn().execute("SELECT u.hyp_id, j.verdict FROM judgements j JOIN user_claims u ON u.claim_id=j.claim_id "
                                     "WHERE j.person_id=? AND j.note='on the copy'", (anna.id,)).fetchall()
    # on his copy of Carol's version and (F4b, the owner's decision: a judgement belongs to the excerpt, whatever the version
    # of the check) on his own version too, where he has not judged the excerpt himself
    assert sorted(tuple(r) for r in got) == sorted([(bcopy, "refutes"), (hid, "refutes")]), got


def test_an_older_file_does_not_put_a_colleagues_older_name_back(abc):
    """Amendment row P1. Ben's file, then his new name and a newer file; Anna takes the newer and then the older: his name
    in her copy goes back to the old one. Manual: "a newer version replaces the older one"; an older file never puts an
    older value back (the same fault as FOUND-S3, for `people`)."""
    from enlens_claims import home

    anna, ben, carol = abc
    hid, cid = _hid_and_claim(anna)
    ben.bring_in(anna.send())
    with ben:
        old = home.load_settings()["your_name"]
    first = ben.send()
    with ben:
        home.update_settings({"your_name": "Benedek"})
    second = ben.send()
    anna.bring_in(second)
    anna.bring_in(first)
    with anna:
        got = anna.ws.scalar("SELECT name FROM people WHERE person_id=?", (ben.id,))
    assert got == "Benedek", (got, old)


def _cb_with_code(anna, ben):
    from enlens_claims import codebooks

    with anna:
        codebooks.create(anna.ws, "cb", "cb", "project", "fresh")
        st = codebooks.state_of(anna.ws, "cb")
        st["codes"] = [{"code": "K1", "description": "d", "group": "", "include": "", "exclude": "", "keywords": "", "examples": []}]
        codebooks.save(anna.ws, "cb", st)
        sharing.share(anna.ws, [{"kind": "codebook", "key": "cb"}])
    ben.bring_in(anna.send())


def _reword(p, text=None, title=None):
    from enlens_claims import codebooks

    with p:
        st = codebooks.state_of(p.ws, "cb")
        if text:
            st["codes"][0]["description"] = text
        if title:
            st["title"] = title
        codebooks.save(p.ws, "cb", st)


def test_a_codebook_title_changed_alone_reaches_a_colleague(abc):
    """Amendment row K4. Anna gives the shared codebook a new title and changes nothing else; Ben takes her file: his copy
    keeps the old title, for every later file. (Together with a change to a code the title arrives.) Manual
    (how-two-copies-come-together.md): "A newer version replaces the older one"; `FOUND?` because the manual does not name a
    codebook's title."""
    anna, ben, carol = abc
    _cb_with_code(anna, ben)
    _reword(anna, title="a new title")
    ben.bring_in(anna.send())
    with ben:
        from enlens_claims import codebooks

        got = codebooks.state_of(ben.ws, "cb")["title"]
    assert got == "a new title", got


# ---------------------------------------------------------------------------------------------------------------------
# The review of the merge fix (M1 to M4, S4, S5, and the tests the review asked for about what the others do not cover)
# ---------------------------------------------------------------------------------------------------------------------


def _whose(p) -> dict[str, str]:
    """{the note of each sync-clash copy of the copy `p`: whose version the list says it is}."""
    with p:
        named = {k: v["name"] for k, v in sync.copies_of(p.ws, "check", settled=True).items()}
        return {p.ws.scalar("SELECT note FROM hypotheses WHERE hyp_id=?", (k,)): n for k, n in named.items()}


def _copy_of(p, note: str) -> str:
    with p:
        return p.ws.scalar("SELECT h.hyp_id FROM hypotheses h JOIN sync_copies c ON c.kind='check' AND c.key=h.hyp_id "
                           "WHERE h.note=?", (note,))


def _excerpt(p, hyp_id: str) -> tuple[str, str]:
    """(part, passage) of the first excerpt of a check of `p`."""
    with p:
        cid = p.ws.scalar("SELECT claim_id FROM user_claims WHERE hyp_id=? ORDER BY claim_id", (hyp_id,))
        return cid, p.ws.scalar("SELECT passage_id FROM verifications WHERE subject_id=? ORDER BY passage_id", (cid,))


def _judged(p, hyp_id: str) -> set[tuple]:
    """{(who, verdict)} on the excerpts of a check of `p`."""
    with p:
        return {tuple(r) for r in p.ws._conn().execute(
            "SELECT j.person_id, j.verdict FROM judgements j JOIN user_claims c ON c.claim_id=j.claim_id WHERE "
            "c.hyp_id=?", (hyp_id,))}


# ---- M1: a copy you removed stays removed, under whatever id its version comes -----------------------------------------
@pytest.mark.parametrize("through", ["their_own_file", "a_third_persons_file", "their_older_file"])
def test_a_copy_you_removed_does_not_come_back_until_they_change_it(abc, through):
    """Anna keeps Ben's b1 beside her own; his b2 brings that copy up to date in place (its id is still b1's). She
    removes the copy. His unchanged file, a third person's file that carries his b2 under another id, and his older
    file bring nothing back. When he changes it again (b3), it comes, as the manual says."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    _note(anna, hid, "a1")
    _note(carol, hid, "c1")
    _note(ben, hid, "b1")
    first = ben.send()
    anna.bring_in(first)
    _note(ben, hid, "b2")
    anna.bring_in(ben.send())
    carol.bring_in(ben.send())                 # Carol keeps his b2 beside hers too, under the id b2 gives
    assert sorted(_notes_of(anna, hid).values()) == ["a1", "b2"]
    with anna:
        judgements.delete_hypothesis(anna.ws, _copy_of(anna, "b2"))
    f = {"their_own_file": ben.send, "a_third_persons_file": carol.send, "their_older_file": lambda: first}[through]()
    for again in (False, True):
        rep = anna.bring_in(f)
        # (Carol's file brings Carol's own c1 beside Anna's, once; of Ben's it brings nothing)
        assert len(rep["checks"]["clash"]) == (through == "a_third_persons_file" and not again), rep["checks"]
        assert not rep["checks"]["updated"]
        got = sorted(_notes_of(anna, hid).values())
        assert got == (["a1", "c1"] if through == "a_third_persons_file" else ["a1"]), got
    _note(ben, hid, "b3")
    anna.bring_in(ben.send())
    assert "b3" in _notes_of(anna, hid).values() and "b2" not in _notes_of(anna, hid).values()


# ---- M2: a colleague's file with a state that has no fingerprint ----------------------------------------------------------
def test_a_file_with_a_state_without_a_fingerprint_is_brought_in(abc, tmp_path):
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    _note(carol, hid, "c1")
    _note(ben, hid, "b1")
    bad = _forge(ben.send(), tmp_path / "ben-null.zip",
                 ("INSERT INTO sync_seen(kind, key, fp) VALUES ('check', ?, NULL)", (hid,)),
                 ("INSERT INTO sync_seen(kind, key, fp) VALUES ('check', ?, 7)", (hid,)))
    rep = carol.bring_in(bad)
    assert len(rep["checks"]["clash"]) == 1
    assert sorted(_notes_of(carol, hid).values()) == ["b1", "c1"]
    _note(ben, hid, "b2")
    carol.bring_in(ben.send())                 # and his later files go on coming
    assert sorted(_notes_of(carol, hid).values()) == ["b2", "c1"]


# ---- M3: what a file says of its own earlier states replaces nothing this copy did not see --------------------------------
def test_a_file_that_claims_a_third_persons_version_among_its_own_states_replaces_nothing(abc, tmp_path):
    """Carol keeps Ben's b1 beside her own. Anna's file says (in a row added by hand) that her copy of the check once
    held b1. Carol's copy of Ben's version stays as it is and Anna's comes in beside it, each under its own name; Ben's
    unchanged file changes nothing, and his next version brings his copy up to date."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    _note(carol, hid, "c1")
    _note(ben, hid, "b1")
    carol.bring_in(ben.send())
    with ben:
        his = [r[0] for r in ben.ws._conn().execute("SELECT fp FROM sync_seen WHERE kind='check' AND key=?", (hid,))]
    _note(anna, hid, "a1")
    forged = _forge(anna.send(), tmp_path / "anna-forged.zip",
                    *[("INSERT OR IGNORE INTO sync_seen(kind, key, fp) VALUES ('check', ?, ?)", (hid, f)) for f in his])
    carol.bring_in(forged)
    assert _whose(carol) == {"b1": "Ben", "a1": "Anna"}, _whose(carol)
    rep = carol.bring_in(ben.send())
    assert not rep["checks"]["clash"] and not rep["checks"]["updated"]
    assert _whose(carol) == {"b1": "Ben", "a1": "Anna"}
    carol.bring_in(forged)                     # and the same file again deletes nothing
    assert _whose(carol) == {"b1": "Ben", "a1": "Anna"}
    _note(ben, hid, "b2")
    carol.bring_in(ben.send())
    assert _whose(carol) == {"b2": "Ben", "a1": "Anna"}
    with carol:
        assert carol.ws.scalar("SELECT note FROM hypotheses WHERE hyp_id=?", (hid,)) == "c1"


def test_a_colleague_who_took_a_version_and_changed_it_brings_that_copy_up_to_date(abc):
    """The honest case of the same shape: Dan (here Carol) holds Ben's b1 as her check, unchanged, and sends it; Anna,
    the maker, keeps it beside hers. Ben's own file with b1 says the same. Ben then sets b2: Anna has seen his own
    file hold b1, so the copy is brought up to date (one copy, his name), whoever's file brought b1 first."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    _note(anna, hid, "a1")
    _note(ben, hid, "b1")
    carol.bring_in(ben.send())                 # Carol changed nothing: his b1 is her check now
    anna.bring_in(carol.send())                # Anna: a1, and b1 beside it, from Carol's file
    assert _whose(anna) == {"b1": "Carol"}
    anna.bring_in(ben.send())                  # Ben's own file holds b1 too
    _note(ben, hid, "b2")
    rep = anna.bring_in(ben.send())
    assert rep["checks"]["updated"] == 1 and not rep["checks"]["clash"]
    assert _whose(anna) == {"b2": "Ben"}, _whose(anna)
    rep = anna.bring_in(carol.send())          # Carol's copy still holds b1: the older version, nothing comes
    assert not rep["checks"]["clash"] and not rep["checks"]["updated"] and _whose(anna) == {"b2": "Ben"}


def test_a_version_this_copy_never_saw_its_sender_hold_stays_until_its_holder_moves_on(abc):
    """What trusting less costs. As above, but Anna never saw Ben's own file hold b1 (he sent it to Carol only) before
    his b2 comes: she cannot tell this from a file that lies, so Carol's b1 stays and Ben's b2 comes in beside it.
    Carol's next file, once she took b2, takes the older one away."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    _note(anna, hid, "a1")
    _note(ben, hid, "b1")
    carol.bring_in(ben.send())
    anna.bring_in(carol.send())
    _note(ben, hid, "b2")
    anna.bring_in(ben.send())
    assert _whose(anna) == {"b1": "Carol", "b2": "Ben"}, _whose(anna)
    carol.bring_in(ben.send())
    anna.bring_in(carol.send())
    assert _whose(anna) == {"b2": "Ben"}, _whose(anna)


def test_a_relayed_version_waits_for_its_authors_own_file(abc):
    """Carol keeps Ben's b1 beside hers, from his own file. His b2 reaches Anna, and Anna's file carries it to Carol:
    a relayed version never replaces what came from the person, and makes no second copy of his. His own file brings
    Carol's copy up to date."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    _note(carol, hid, "c1")
    _note(anna, hid, "a1")
    _note(ben, hid, "b1")
    carol.bring_in(ben.send())
    _note(ben, hid, "b2")
    anna.bring_in(ben.send())
    carol.bring_in(anna.send())
    assert _whose(carol) == {"b1": "Ben", "a1": "Anna"}, _whose(carol)
    carol.bring_in(ben.send())
    assert _whose(carol) == {"b2": "Ben", "a1": "Anna"}, _whose(carol)
    rep = carol.bring_in(anna.send())
    assert not rep["checks"]["clash"] and not rep["checks"]["updated"]


def test_a_relayed_copy_follows_its_relay_and_gives_way_to_the_authors_own_file(abc):
    """Anna knows Ben's version only through Carol's files: the copy follows what Carol's files carry (b1, then b2).
    Ben's own file then takes its place, whatever it holds (here his older b1, from a file he made earlier): the
    relayed one was Carol's word. His current file brings b2 again, and Carol's file changes nothing after that."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    _note(carol, hid, "c1")
    _note(anna, hid, "a1")
    _note(ben, hid, "b1")
    earlier = ben.send()
    carol.bring_in(earlier)
    anna.bring_in(carol.send())
    assert _whose(anna) == {"c1": "Carol", "b1": "Ben"}
    _note(ben, hid, "b2")
    carol.bring_in(ben.send())
    rep = anna.bring_in(carol.send())
    assert _whose(anna) == {"c1": "Carol", "b2": "Ben"} and rep["checks"]["updated"] == 1
    anna.bring_in(earlier)
    assert _whose(anna) == {"c1": "Carol", "b1": "Ben"}
    rep = anna.bring_in(carol.send())          # relayed again: it waits, now that his own file was here
    assert _whose(anna) == {"c1": "Carol", "b1": "Ben"} and not rep["checks"]["updated"]
    anna.bring_in(ben.send())
    assert _whose(anna) == {"c1": "Carol", "b2": "Ben"}
    assert all(k == hid or k[len(hid) + 1:].count("-") == 0 for k in _notes_of(anna, hid))


def test_a_copy_that_came_relayed_is_no_longer_marked_so_once_its_authors_own_file_says_the_same(abc):  # noqa: F811
    """Anna knows Ben's b1 only through Carol's file, and the copy is marked as relayed. Ben's own file says the same:
    the copy is his word now, and nothing says it came through Carol."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    _note(carol, hid, "c1")
    _note(anna, hid, "a1")
    _note(ben, hid, "b1")
    carol.bring_in(ben.send())
    anna.bring_in(carol.send())

    def relayed(p) -> int:
        with p:
            return p.ws.scalar("SELECT COUNT(*) FROM sync_via WHERE kind='check-copy'")

    assert _whose(anna) == {"c1": "Carol", "b1": "Ben"} and relayed(anna) == 1
    anna.bring_in(ben.send())
    assert _whose(anna) == {"c1": "Carol", "b1": "Ben"} and relayed(anna) == 0


def test_a_relayed_copy_goes_when_your_check_and_the_relay_come_to_say_what_it_says(abc):  # noqa: F811
    """Anna knows Ben's b1 only through Carol's file (a copy whose author is not the sender of the file). Anna and Carol
    then both word the check's note as his: when Carol's file comes, the check says what the relayed copy says, and the
    copy goes (mut-merge `_tidy` 48/49/51)."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    _note(carol, hid, "c1")
    _note(anna, hid, "a1")
    _note(ben, hid, "b1")
    carol.bring_in(ben.send())
    anna.bring_in(carol.send())
    assert _whose(anna) == {"c1": "Carol", "b1": "Ben"}
    _note(anna, hid, "b1")
    _note(carol, hid, "b1")
    anna.bring_in(carol.send())
    assert "b1" not in _whose(anna), _notes_of(anna, hid)


@pytest.mark.parametrize("two_parts", [False, True])
def test_a_copy_of_a_colleagues_version_goes_when_your_check_comes_to_say_the_same(abc, two_parts):  # noqa: F811
    """Anna and Ben each changed the note of a shared check, so she keeps his version beside hers. She then words her
    note as his, and his own file (his version again) finds the check and the copy saying the same: the copy goes, also
    for a check of two parts."""
    from enlens_claims import sharing

    anna, ben, carol = abc
    parts = ["Seawater desalination adds little to the cost of hydrogen.", "Electrolysers create local jobs."]
    with anna:
        hid = claimcheck.check_hypothesis(anna.ws, "Desalination is cheap and electrolysers create local jobs.",
                                          BaselineBackend(), "baseline", k=2, **({"parts": parts} if two_parts else {}))
        sharing.share(anna.ws, [{"kind": "check", "key": hid}])
    for r in (ben, carol):
        r.bring_in(anna.send())
    _note(anna, hid, "a1")
    _note(ben, hid, "b1")
    anna.bring_in(ben.send())
    assert _whose(anna) == {"b1": "Ben"}
    _note(anna, hid, "b1")
    anna.bring_in(ben.send())
    assert set(_notes_of(anna, hid)) == {hid} and _notes_of(anna, hid)[hid] == "b1"
    with anna:
        assert not anna.ws.scalar("SELECT COUNT(*) FROM user_claims WHERE hyp_id != ?", (hid,))
        assert anna.ws.scalar("SELECT COUNT(*) FROM user_claims WHERE hyp_id=?", (hid,)) == 1 + two_parts


def test_a_copy_of_a_colleagues_set_of_themes_goes_when_your_set_comes_to_say_the_same(abc):  # noqa: F811
    """The same for a set of themes: Anna and Ben each name a theme; she keeps his set beside hers; she names hers as he
    did, and his own file leaves one set."""
    from enlens_claims import sharing

    anna, ben, carol = abc
    with anna:
        run = _theme_run(anna.ws)
        sharing.share(anna.ws, [{"kind": "themes", "key": run}])
    for r in (ben, carol):
        r.bring_in(anna.send())
    _name_theme(anna, run, "a1")
    _name_theme(ben, run, "b1")
    anna.bring_in(ben.send())
    assert sorted(_themes_of(anna, run).values()) == ["a1", "b1"]
    _name_theme(anna, run, "b1")
    anna.bring_in(ben.send())
    assert _themes_of(anna, run) == {run: "b1"}


# ---- M4 and S4: what people decided on a copy ------------------------------------------------------------------------------
def test_a_judgement_on_a_copy_two_people_hold_reaches_the_other(abc):
    """Anna and Carol both keep Ben's b1 beside their own, under one id. Anna judges an excerpt of his version: her
    judgement reaches Carol's copy of it."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    _note(anna, hid, "a1")
    _note(carol, hid, "c1")
    _note(ben, hid, "b1")
    f = ben.send()
    anna.bring_in(f)
    carol.bring_in(f)
    copy = _copy_of(anna, "b1")
    assert _copy_of(carol, "b1") == copy
    cid, pg = _excerpt(anna, copy)
    with anna:
        claimcheck.set_judgement(anna.ws, cid, pg, "refutes", note="on Ben's version")
    rep = carol.bring_in(anna.send())
    assert rep["judgements"] == 1
    assert _judged(carol, copy) == {(anna.id, "refutes")}


def test_judgements_on_a_copy_that_is_merged_away_go_to_the_check_that_takes_its_place(abc):
    """Carol holds Anna's a1 as the check and Ben's b1 beside it (from Anna's file). Carol judges an excerpt of his
    version, and so does Anna in her copy. Ben's own file then replaces the check with b1 and the copy that says the
    same goes: Carol's judgement is on the check now, and Anna's, which her next file brings on the copy that is no
    longer there, comes to the check too."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    _note(anna, hid, "a1")
    ben.bring_in(anna.send())
    _note(ben, hid, "b1")
    anna.bring_in(ben.send())
    carol.bring_in(anna.send())
    copy = _copy_of(carol, "b1")
    cid, pg = _excerpt(carol, copy)
    with carol:
        claimcheck.set_judgement(carol.ws, cid, pg, "supports")
    with anna:
        claimcheck.set_judgement(anna.ws, *_excerpt(anna, _copy_of(anna, "b1")), "refutes")
    carol.bring_in(ben.send())
    assert _notes_of(carol, hid) == {hid: "b1"}
    assert _judged(carol, hid) == {(carol.id, "supports")}
    with carol:                                 # the judgement in force on the excerpt is hers
        assert carol.ws.scalar("SELECT user_verdict FROM verifications WHERE subject_id=? AND passage_id=?",
                               (_excerpt(carol, hid)[0], pg)) == "supports"
        assert not carol.ws.scalar("SELECT COUNT(*) FROM judgements WHERE claim_id NOT IN (SELECT claim_id FROM "
                                   "user_claims)")
    carol.bring_in(anna.send())
    assert _judged(carol, hid) == {(carol.id, "supports"), (anna.id, "refutes")}


def test_a_part_its_author_removed_goes_with_its_judgements_and_leaves_no_row_behind(abc):
    """S4, the first part. Ben's version b1 has two parts; Anna keeps it beside hers (from Carol's file, who holds it
    unchanged) and judges an excerpt of each part. Ben removes the second part (b2), and Anna keeps that beside too.
    Carol takes b2 and sends: her older version goes into the copy of the newer one. Anna's judgement of the part
    that is left is on that copy now; the one of the removed part goes with the part, as in Ben's own copy, and no
    row of it is left behind."""
    from enlens_claims import sharing

    anna, ben, carol = abc
    with anna:
        hid = claimcheck.check_hypothesis(anna.ws, "Desalination is cheap and electrolysers create local jobs.",
                                          BaselineBackend(), "baseline", k=2,
                                          parts=["Seawater desalination adds little to the cost of hydrogen.",
                                                 "Electrolysers create local jobs."])
        sharing.share(anna.ws, [{"kind": "check", "key": hid}])
    for r in (ben, carol):
        r.bring_in(anna.send())
    _note(anna, hid, "a1")
    _note(ben, hid, "b1")
    carol.bring_in(ben.send())
    anna.bring_in(carol.send())
    older = _copy_of(anna, "b1")
    with anna:
        parts = [r[0] for r in anna.ws._conn().execute("SELECT claim_id FROM user_claims WHERE hyp_id=? ORDER BY part",
                                                        (older,))]
        assert len(parts) == 2
        for cid in parts:
            pg = anna.ws.scalar("SELECT passage_id FROM verifications WHERE subject_id=? ORDER BY passage_id", (cid,))
            claimcheck.set_judgement(anna.ws, cid, pg, "supports")
    with ben:
        judgements.delete_claim(ben.ws, ben.ws.scalar("SELECT claim_id FROM user_claims WHERE hyp_id=? ORDER BY part "
                                                      "DESC", (hid,)))
        claimcheck.set_note(ben.ws, hid, "b2")
    anna.bring_in(ben.send())
    assert _whose(anna) == {"b1": "Carol", "b2": "Ben"}
    carol.bring_in(ben.send())
    anna.bring_in(carol.send())
    assert _whose(anna) == {"b2": "Ben"}
    newer = _copy_of(anna, "b2")
    with anna:
        left = [r[0] for r in anna.ws._conn().execute("SELECT claim_id FROM user_claims WHERE hyp_id=?", (newer,))]
        assert len(left) == 1
        assert [tuple(r) for r in anna.ws._conn().execute("SELECT claim_id, person_id, verdict FROM judgements")] == \
            [(left[0], anna.id, "supports")]


# ---- S5: a copy says whose version it holds ---------------------------------------------------------------------------------
def test_a_copy_brought_up_to_date_by_an_earlier_version_is_named_after_whose_version_it_holds(abc):
    """Before hunt phase 2 a copy that another person's file brought up to date kept the first person's name. Such a
    copy (made here by hand: Carol's copy of Ben's b1, named Anna's, with the note that it took its state from Ben's
    file) is named Ben's at the next merge, and his next version brings it up to date."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    _note(carol, hid, "c1")
    _note(ben, hid, "b1")
    carol.bring_in(ben.send())
    copy = _copy_of(carol, "b1")
    with carol:
        with carol.ws.connect() as cx:
            assert cx.execute("SELECT person FROM sync_from WHERE kind='check' AND key=?", (copy,)).fetchone()[0] == ben.id
            cx.execute("UPDATE sync_copies SET person_id=? WHERE kind='check' AND key=?", (anna.id, copy))
            cx.execute("DELETE FROM sync_from WHERE kind='check-held'")     # (as a project of an earlier version)
    assert _whose(carol) == {"b1": "Anna"}
    carol.bring_in(anna.send())                # any merge
    assert _whose(carol) == {"b1": "Ben"}
    _note(ben, hid, "b2")
    rep = carol.bring_in(ben.send())
    assert rep["checks"]["updated"] == 1 and _whose(carol) == {"b2": "Ben"}


# ---- S6: what the direct tests did not cover -------------------------------------------------------------------------------
def test_a_copy_with_work_under_way_is_not_merged_away(abc):
    """Carol holds Ben's b1 as the check's copy and, by her own edit, the same words in the check itself. A round of
    the copy waits for Claude Code. Ben's file says what both say: the copy stays while its work is under way, and
    goes with the first file after."""
    from enlens_claims import tasks

    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    _note(carol, hid, "c1")
    _note(ben, hid, "b1")
    carol.bring_in(ben.send())
    copy = _copy_of(carol, "b1")
    _note(carol, hid, "b1")                    # the state an earlier version left: one version twice
    cid, _pg = _excerpt(carol, copy)
    with carol:
        p = carol.ws.query("SELECT passage_id, doc_id, text FROM passages WHERE section='body' LIMIT 1")[0]
        with carol.ws.connect() as cx:
            tasks._insert_task(cx, f"check:{cid}:r2", "check", "opus",
                               {"subject_id": cid, "claim": "x", "passages": [{"passage_id": p[0], "doc_id": p[1],
                                                                               "text": p[2]}]})
            cx.execute("UPDATE tasks SET queued=1 WHERE task_id=?", (f"check:{cid}:r2",))
    carol.bring_in(ben.send())
    assert _notes_of(carol, hid) == {hid: "b1", copy: "b1"}
    with carol:
        assert carol.ws.scalar("SELECT queued FROM tasks WHERE task_id=?", (f"check:{cid}:r2",)) == 1
        with carol.ws.connect() as cx:
            cx.execute("UPDATE tasks SET queued=0, status='done' WHERE task_id=?", (f"check:{cid}:r2",))
    carol.bring_in(ben.send())
    assert _notes_of(carol, hid) == {hid: "b1"}            # (and this is the mending of a doubled copy)


def _name_theme(p, run: str, name: str) -> None:
    with p:
        with p.ws.connect() as cx:
            cx.execute("UPDATE themes SET name=? WHERE run_id=?", (name, run))


def _themes_of(p, run: str) -> dict[str, str]:
    with p:
        return {r[0]: r[1] for r in p.ws._conn().execute("SELECT run_id, name FROM themes WHERE run_id=? OR run_id LIKE ?",
                                                         (run, run + "-%"))}


@pytest.mark.parametrize("anna_first", [True, False])
def test_a_third_copy_holds_one_version_of_each_colleagues_set_of_themes(abc, anna_first):
    """S8's and S3's shape for a set of themes (the same code, `kind == "themes"`): Carol and Ben each rename a theme
    of Anna's set (c1, b1) and Carol takes Ben's; Anna names it a1; Ben names it b2 and sends it to Anna. Carol takes
    Anna's file and Ben's in either order: her own, Anna's and Ben's newest, and his older file changes nothing."""
    from enlens_claims import sharing

    anna, ben, carol = abc
    with anna:
        run = _theme_run(anna.ws)
        sharing.share(anna.ws, [{"kind": "themes", "key": run}])
    for r in (ben, carol):
        r.bring_in(anna.send())
    _name_theme(carol, run, "c1")
    _name_theme(ben, run, "b1")
    older = ben.send()
    carol.bring_in(older)
    _name_theme(anna, run, "a1")
    ben.bring_in(anna.send())
    _name_theme(ben, run, "b2")
    anna.bring_in(ben.send())
    assert sorted(_themes_of(anna, run).values()) == ["a1", "b2"]
    fa, fb = anna.send(), ben.send()
    for f in ((fa, fb) if anna_first else (fb, fa)):
        carol.bring_in(f)
    assert sorted(_themes_of(carol, run).values()) == ["a1", "b2", "c1"], _themes_of(carol, run)
    assert _themes_of(carol, run)[run] == "c1"
    for f in (older, fa, fb):
        rep = carol.bring_in(f)
        assert not rep["themes"]["clash"] and not rep["themes"]["updated"], rep["themes"]
    assert sorted(_themes_of(carol, run).values()) == ["a1", "b2", "c1"]


@pytest.mark.parametrize("order", [0, 1, 2])
def test_the_ring_of_three_merges_ends_alike_in_every_order_of_the_files(abc, monkeypatch, order):
    """The ring test took the files in one order. Here in three: every copy ends with the same one code of the three,
    and it is the same code whichever order."""
    anna, ben, carol = abc
    with anna:
        codebooks.create(anna.ws, "ring", "Ring", "project", "csv", {"csv": "code,description\nA,aaa\nB,bbb\nC,ccc\nD,ddd\n"})
    for r in (ben, carol):
        r.bring_in(anna.send())
    for p, (src, dst), at in ((anna, "AB", "2026-11-20T10:00:01+00:00"), (ben, "BC", "2026-11-20T10:00:02+00:00"),
                              (carol, "CA", "2026-11-20T10:00:03+00:00")):
        monkeypatch.setattr(codebooks, "now", lambda at=at: at)
        with p:
            _merge(p.ws, "ring", src, dst)
    monkeypatch.undo()
    pairs = [(anna, ben), (ben, carol), (carol, anna), (anna, carol), (carol, ben), (ben, anna)]
    pairs = [pairs, pairs[::-1], pairs[3:] + pairs[:3]][order]
    for _ in range(3):
        for s, r in pairs:
            r.bring_in(s.send())
    got = []
    for p in (anna, ben, carol):
        with p:
            got.append(sorted(frameworks.get("ring", p.ws).codes))
    assert got[0] == got[1] == got[2] == ["C", "D"], got


def test_the_version_kept_of_a_codebook_brought_up_to_date_whole_holds_what_it_said(abc):
    """N2's test counted the versions. The one kept holds Anna's wording as it was."""
    anna, ben, carol = abc
    _water(anna, ben, carol)
    _edit(ben, _describe("A", "Ben's A"))
    with anna:
        had = {v["version_id"] for v in codebooks._versions(anna.ws, "water")}
    anna.bring_in(ben.send())
    assert _codes(anna)["A"] == "Ben's A"
    with anna:
        new = [v["version_id"] for v in codebooks._versions(anna.ws, "water") if v["version_id"] not in had]
        assert len(new) == 1
        info, st = codebooks._load_version(anna.ws, "water", new[0])
        assert {c["code"]: c["description"] for c in st["codes"]} == {"A": "aaa", "B": "bbb", "C": "ccc"}
        assert "Ben" in (info["label"] or "")


# ---------------------------------------------------------------------------------------------------------------------
# Sync triage 2: S10 to S12, S14 to S19 (the machine's later findings and what checking them turned up)
# ---------------------------------------------------------------------------------------------------------------------


# ---- S10: a link between two terms, made again ------------------------------------------------------------------------------
def _relation(p, a, b):
    with p:
        return [r[0] for r in p.ws._conn().execute("SELECT relation FROM concept_links WHERE a=? AND b=? AND "
                                                    "source='person'", (min(a, b), max(a, b)))]


def _link(p, a, b, relation, share=True):
    from enlens_claims import terms

    with p:
        terms.set_link(p.ws, a, b, "add", relation)
        if share:
            sharing.share(p.ws, [{"kind": "link", "key": f"{min(a, b)}|{max(a, b)}"}])


def test_a_changed_relation_comes_from_its_owner_only_and_an_older_file_puts_nothing_back(abc):
    """Anna links two terms as `same` and shares it; Ben and Carol take it. She makes it `related`. Carol takes that;
    a link follows only the sender it was taken from, so Carol's file does not change Ben's (he took his from Anna: it
    waits for Anna's own file). Anna's file does. Her older file, taken after, puts `same` back nowhere."""
    anna, ben, carol = abc
    for p in (anna, ben, carol):
        a, b = _terms_pair(p)
    _link(anna, a, b, "same")
    older = anna.send()
    for p in (ben, carol):
        p.bring_in(older)
    _link(anna, a, b, "related", share=False)
    newer = anna.send()
    carol.bring_in(newer)
    assert _relation(carol, a, b) == ["related"]
    ben.bring_in(carol.send())
    assert _relation(ben, a, b) == ["same"]
    ben.bring_in(newer)
    assert _relation(ben, a, b) == ["related"]
    rep = ben.bring_in(older)
    assert _relation(ben, a, b) == ["related"] and rep["links"] == 0


def test_a_colleagues_link_never_replaces_your_own_link_of_the_same_two_terms(abc):
    """Own word: Ben linked the two terms himself (`broader`); Anna's link of the same pair, made later, and made again,
    leaves his as it is."""
    anna, ben, carol = abc
    for p in (anna, ben):
        a, b = _terms_pair(p)
    _link(ben, a, b, "broader")
    _link(anna, a, b, "same")
    ben.bring_in(anna.send())
    _link(anna, a, b, "related", share=False)
    ben.bring_in(anna.send())
    assert _relation(ben, a, b) == ["broader"]


# ---- S11: a decision on a work and a document, changed ----------------------------------------------------------------------
def test_an_older_file_does_not_put_an_earlier_decision_on_a_bibliography_link_back(abc):
    """A decision on a work and a document follows that sender's later decision (the sender it was taken from), and
    an older file of theirs puts the earlier one back nowhere."""
    from enlens_claims import bibliography

    anna, ben, carol = abc
    meta = {"kind": "csl", "library": "x", "collection": "y", "format": "json"}
    doc = _first_doc(anna)
    for p in (anna, ben):
        with p:
            p.ws.set_meta("bibliography", meta)
            with p.ws.connect() as cx:
                cx.execute("INSERT OR IGNORE INTO bib_items(item_key, item_type, title) VALUES ('w1', 'book', 'A work')")
    with anna:
        bibliography.decide(anna.ws, "w1", doc, "same")
    older = anna.send()
    with anna:
        bibliography.decide(anna.ws, "w1", doc, "different")
    ben.bring_in(anna.send())
    ben.bring_in(older)
    with ben:
        assert ben.ws.scalar("SELECT status FROM bib_links WHERE item_key='w1' AND doc_id=?", (doc,)) == "rejected"


# ---- S12: a person's own label, made again ----------------------------------------------------------------------------------
def test_an_older_file_does_not_put_a_labels_earlier_relevance_back(abc):
    from enlens_claims import profile

    anna, ben, carol = abc
    _cb_with_code(anna, ben)
    with anna:
        pas = anna.ws.scalar("SELECT passage_id FROM passages WHERE section='body' LIMIT 1")
        lid = profile.add_label(anna.ws, "cb", pas, "K1")
    older = anna.send()
    ben.bring_in(older)
    with anna:
        profile.add_label(anna.ws, "cb", pas, "K1", relevance="mentioned")
    ben.bring_in(anna.send())
    rep = ben.bring_in(older)
    with ben:
        assert ben.ws.scalar("SELECT relevance FROM labels WHERE label_id=?", (lid,)) == "mentioned"
    assert rep["labels"] == 0


# ---- S14: a person's name -----------------------------------------------------------------------------------------------------
def test_a_new_name_arrives_and_the_same_file_again_changes_nothing(abc):
    """The other order of FOUND-S14's test: the older file, then the newer: the new name; and again: nothing."""
    from enlens_claims import home

    anna, ben, carol = abc
    hid, _cid = _hid_and_claim(anna)
    ben.bring_in(anna.send())
    first = ben.send()
    with ben:
        home.update_settings({"your_name": "Benedek"})
    second = ben.send()
    for f in (first, second, second, first):
        anna.bring_in(f)
    with anna:
        assert anna.ws.scalar("SELECT name FROM people WHERE person_id=?", (ben.id,)) == "Benedek"


# ---- S15: a codebook's title --------------------------------------------------------------------------------------------------
def _title(p) -> str:
    with p:
        return codebooks.state_of(p.ws, "cb")["title"]


def test_an_older_file_does_not_put_a_codebooks_earlier_title_back_and_two_new_titles_stay_apart(abc):
    anna, ben, carol = abc
    _cb_with_code(anna, ben)
    older = anna.send()
    _reword(anna, title="a new title")
    newer = anna.send()
    with ben:
        had = codebooks.load(ben.ws, "cb")["versions"]
    rep = ben.bring_in(newer)
    assert _title(ben) == "a new title" and rep["codebooks"]["updated"] == ["cb"]
    with ben:
        assert codebooks.load(ben.ws, "cb")["versions"] == had + 1     # the version he had is kept
    rep = ben.bring_in(older)
    assert _title(ben) == "a new title" and not rep["codebooks"]["updated"]
    rep = ben.bring_in(newer)
    assert not rep["codebooks"]["updated"]
    # both give it a title: each keeps their own
    _reword(anna, title="Anna's title")
    _reword(ben, title="Ben's title")
    ben.bring_in(anna.send())
    anna.bring_in(ben.send())
    assert (_title(anna), _title(ben)) == ("Anna's title", "Ben's title")


def test_a_new_title_arrives_also_when_the_colleague_changed_a_code_meanwhile(abc):
    """Anna gives the codebook a new title; Ben rewords its code meanwhile, so her file holds an older version of the
    codes than his. Her title reaches him all the same, his wording reaches her, and then there is nothing more."""
    anna, ben, carol = abc
    _cb_with_code(anna, ben)
    _reword(anna, title="a new title")
    _reword(ben, text="Ben's words")
    rep = ben.bring_in(anna.send())
    assert _title(ben) == "a new title" and rep["codebooks"]["updated"] == ["cb"]
    with ben:
        assert codebooks.state_of(ben.ws, "cb")["codes"][0]["description"] == "Ben's words"
    anna.bring_in(ben.send())
    with anna:
        assert codebooks.state_of(anna.ws, "cb")["codes"][0]["description"] == "Ben's words"
    assert _title(anna) == "a new title"
    for p, q in ((ben, anna), (anna, ben)):
        c = p.bring_in(q.send())["codebooks"]
        assert not (c["updated"] or c["merged"] or c["clash"]), c


# ---- S16: a document's own title, through the shared folder -------------------------------------------------------------------
def test_a_rename_stays_in_the_renamers_copy_through_the_shared_folder(pair, tmp_path):
    """FOUND-S2's rule on the other road. Anna adds a document and her round writes it into the shared folder; she then
    gives it a title of her own, before Ben's copy has taken it. Ben gets the title read from the file. She renames it
    again: his stays."""
    from enlens_claims import bibliography, ingest

    anna, ben = pair
    f = tmp_path / "anna-files" / "tides.txt"
    f.parent.mkdir()
    f.write_text(TEXTS["interview"], encoding="utf-8")
    with anna:
        before = {r[0] for r in anna.ws._conn().execute("SELECT doc_id FROM documents")}
        ingest.ingest(anna.ws, [f])
        [did] = {r[0] for r in anna.ws._conn().execute("SELECT doc_id FROM documents")} - before
        read = anna.ws.scalar("SELECT title FROM documents WHERE doc_id=?", (did,))
    _round(anna)
    with anna:
        bibliography.set_title(anna.ws, did, "Anna's own name for it")
    _round(anna)
    _round(ben)
    with ben:
        assert tuple(ben.ws._conn().execute("SELECT title, own_title FROM documents WHERE doc_id=?", (did,)).fetchone()) \
            == (read, None)
    with anna:
        bibliography.set_title(anna.ws, did, "Another name")
    _round(anna)
    _round(ben)
    with ben:
        assert ben.ws.scalar("SELECT title FROM documents WHERE doc_id=?", (did,)) == read
    with anna:
        assert anna.ws.scalar("SELECT title FROM documents WHERE doc_id=?", (did,)) == "Another name"


# ---- S17: what an older file says a colleague judged ---------------------------------------------------------------------------
def test_an_older_file_adds_no_judgement_to_your_check_when_its_authors_version_is_beside_it(abc):
    """Anna judges an excerpt of her check and makes a file. Ben sets a note of his own; Anna sets hers, and Ben takes
    that file: her version, with her judgement, is beside his, and (F4b: a judgement belongs to the excerpt) her
    judgement is on his own version too. Her older file then changes nothing and reports nothing: the same two
    judgements, once each. (The older file's row says what the newer one does, so the test cannot tell which of the two
    is in force; `test_a_colleagues_newest_judgement_counts_whatever_order_the_files_come_in` does.)"""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    with anna:
        cid = anna.ws.scalar("SELECT claim_id FROM user_claims WHERE hyp_id=?", (hid,))
        pas = anna.ws.scalar("SELECT passage_id FROM verifications WHERE subject_id=? ORDER BY passage_id", (cid,))
        claimcheck.set_judgement(anna.ws, cid, pas, "supports")
    older = anna.send()
    _note(ben, hid, "b1")
    _note(anna, hid, "a1")
    ben.bring_in(anna.send())
    copy = _copy_of(ben, "a1")

    def judged(p):
        with p:
            return {(r[0], r[1]) for r in p.ws._conn().execute(
                "SELECT u.hyp_id, j.person_id FROM judgements j JOIN user_claims u ON u.claim_id=j.claim_id")}

    # her judgement is on her version and (F4b, the owner's decision: a judgement belongs to the excerpt, whatever the
    # version of the check) on Ben's own, where he has not judged the excerpt: her newest word, which the older file only repeats
    assert judged(ben) == {(copy, anna.id), (hid, anna.id)}
    for _ in range(2):
        rep = ben.bring_in(older)
        assert rep["judgements"] == 0 and not rep.get("judgements_elsewhere"), rep["lines"]
        assert judged(ben) == {(copy, anna.id), (hid, anna.id)}


# ---- S18: where a code that comes from a colleague's codebook stands ------------------------------------------------------------
def _order(p) -> list[str]:
    with p:
        return list(frameworks.get("water", p.ws).codes)


def test_a_code_a_colleague_added_stands_where_they_put_it(abc):
    """Anna puts a new code first in the list; Ben rewords C. Ben takes her file (merged code by code): her code stands
    first in his list too, and when the file goes back both hold one list, in one order, and nothing more to say."""
    anna, ben, carol = abc
    _water(anna, ben, carol)
    _edit(anna, lambda codes: codes.insert(0, {"uid": "", "code": "X", "description": "xxx", "group": "", "keywords": [],
                                               "examples": []}))
    _edit(ben, _describe("C", "Ben's C"))
    ben.bring_in(anna.send())
    assert _order(ben) == ["X", "A", "B", "C"], _order(ben)
    rep = anna.bring_in(ben.send())
    assert _order(anna) == ["X", "A", "B", "C"]
    for p, q in ((ben, anna), (anna, ben)):
        c = p.bring_in(q.send())["codebooks"]
        assert not (c["updated"] or c["merged"] or c["clash"]), c


# ---- S19: an older file's version of a code --------------------------------------------------------------------------------------
def test_an_older_file_does_not_put_an_earlier_version_of_a_code_in_the_place_of_the_one_that_waits(abc):
    """Anna removes code A; Ben rewords it twice. Anna takes his newer file (his version waits beside her removal),
    then his older one: the version that waits is still the newer one, and the older file says nothing. The same for
    a code both reworded."""
    anna, ben, carol = abc
    _water(anna, ben, carol)
    _edit(anna, _remove("A"))
    _edit(anna, _describe("B", "Anna's B"))
    _edit(ben, _describe("A", "Ben's A, first"))
    _edit(ben, _describe("B", "Ben's B, first"))
    older = ben.send()
    _edit(ben, _describe("A", "Ben's A, second"))
    _edit(ben, _describe("B", "Ben's B, second"))
    anna.bring_in(ben.send())
    want = sorted([("Ben's A, second", "Ben", True), ("Ben's B, second", "Ben", False)])
    assert sorted(_clashes(anna)) == want
    for _ in range(2):
        c = anna.bring_in(older)["codebooks"]
        assert sorted(_clashes(anna)) == want, _clashes(anna)
        assert not (c["updated"] or c["merged"] or c["clash"]), c


def test_a_colleagues_return_to_an_earlier_wording_is_shown_only_with_their_next_change(abc):
    """S19's known limit. Anna and Ben both reworded a code; Ben rewords it again, then goes back to exactly his first wording:
    the one that waits at Anna's stays his second, until he changes the code again."""
    anna, ben, carol = abc
    _water(anna, ben, carol)
    _edit(anna, _describe("A", "Anna's A"))
    for text, waits in (("Ben's A, first", "first"), ("Ben's A, second", "second"), ("Ben's A, first", "second"),
                        ("Ben's A, third", "third")):
        _edit(ben, _describe("A", text))
        anna.bring_in(ben.send())
        assert _clashes(anna) == [(f"Ben's A, {waits}", "Ben", False)], text
        assert _codes(anna)["A"] == "Anna's A"


# ---- S20: a code has one place for a waiting version (a known limit) --------------------------------------------------------------
@pytest.mark.parametrize("carol_last", [True, False])
@pytest.mark.parametrize("anna_does", ["rewords", "removes"])
def test_a_code_has_one_place_for_a_waiting_version_which_holds_the_one_taken_last(abc, anna_does, carol_last):
    """Ben and Carol each reworded a code that Anna reworded, or removed. She takes both files: her own word stays, and of the
    two only the one from the file she took last waits. Ben and Carol keep their own wordings."""
    anna, ben, carol = abc
    _water(anna, ben, carol)
    _edit(anna, _describe("A", "Anna's A") if anna_does == "rewords" else _remove("A"))
    _edit(ben, _describe("A", "Ben's A"))
    _edit(carol, _describe("A", "Carol's A"))
    for p in ((ben, carol) if carol_last else (carol, ben)):
        anna.bring_in(p.send())
    last = "Carol" if carol_last else "Ben"
    assert _clashes(anna) == [(f"{last}'s A", last, anna_does == "removes")]
    assert _codes(anna).get("A") == ("Anna's A" if anna_does == "rewords" else None)
    assert (_codes(ben)["A"], _codes(carol)["A"]) == ("Ben's A", "Carol's A")


@pytest.mark.parametrize("removal_first", [True, False])
def test_a_code_one_removed_and_another_reworded_ends_in_a_third_copy_by_the_file_taken_first(abc, removal_first):
    anna, ben, carol = abc
    _water(anna, ben, carol)
    _edit(anna, _remove("A"))
    _edit(ben, _describe("A", "Ben's A"))
    for p in ((anna, ben) if removal_first else (ben, anna)):
        carol.bring_in(p.send())
    assert _codes(carol).get("A") == (None if removal_first else "Ben's A")
    assert _clashes(carol) == ([("Ben's A", "Ben", True)] if removal_first else [])


# ---------------------------------------------------------------------------------------------------------------------
# Sync triage 3 (the second review of the merge: M5, M6, M7, S8, and the cost of M3 as it is)
# ---------------------------------------------------------------------------------------------------------------------


def _notes(p) -> list[str]:
    with p:
        return sorted(r[0] or "" for r in p.ws._conn().execute("SELECT note FROM hypotheses"))


def _clash(rep) -> list:
    return [c["hyp_id"] for c in rep["checks"]["clash"]]


class _Clock:
    """A computer whose clock is `minutes` off, for what a person does inside `with`: the time of a label
    (profile.now), of a link between terms and of a decision on a bibliography link (sharing._at)."""

    def __init__(self, monkeypatch, minutes: int):
        self.mp, self.by = monkeypatch, dt.timedelta(minutes=minutes)

    def __enter__(self):
        real_now, real_at = profile.now, sharing._at
        self.mp.setattr(profile, "now", lambda: (dt.datetime.fromisoformat(real_now()) + self.by).isoformat())
        self.mp.setattr(sharing, "_at", lambda: (dt.datetime.fromisoformat(real_at()) + self.by).isoformat())
        self.real = (real_now, real_at)
        return self

    def __exit__(self, *exc):
        self.mp.setattr(profile, "now", self.real[0])
        self.mp.setattr(sharing, "_at", self.real[1])


# ---- M5: an older file of a colleague, after their newest ----------------------------------------------------------------------
def test_an_older_file_changes_nothing_when_the_newest_came_first(abc):
    """Anna, the maker, changed her check. Carol sends three versions of hers as three files. Anna takes the newest:
    it stands beside hers. Then the two older ones, in both orders, and the newest again: nothing comes of any, and
    no report names a clash. (Before the fix the oldest came in as a second copy of Carol's.)"""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    _note(anna, hid, "a1")
    files = []
    for t in ("c1", "c2", "c3"):
        _note(carol, hid, t)
        files.append(carol.send())
    assert _clash(anna.bring_in(files[2])) and _notes(anna) == ["a1", "c3"]
    for i in (0, 1, 2, 1, 0):
        rep = anna.bring_in(files[i])
        assert _notes(anna) == ["a1", "c3"] and not _clash(rep), (i, _notes(anna), rep["lines"])
    _note(carol, hid, "c4")                      # her next version still comes
    anna.bring_in(carol.send())
    assert _notes(anna) == ["a1", "c4"]


def test_an_older_file_does_not_bring_back_a_version_of_a_copy_you_removed(abc):
    """The same order, and Anna removed Carol's newest version from her copy: the older files bring nothing back.
    Carol's next change comes, as the rule has it."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    _note(anna, hid, "a1")
    files = []
    for t in ("c1", "c2", "c3"):
        _note(carol, hid, t)
        files.append(carol.send())
    [copy] = _clash(anna.bring_in(files[2]))
    with anna:
        judgements.delete_hypothesis(anna.ws, copy)
    for i in (0, 1, 2):
        rep = anna.bring_in(files[i])
        assert _notes(anna) == ["a1"] and not _clash(rep), (i, _notes(anna))
    _note(carol, hid, "c4")
    anna.bring_in(carol.send())
    assert _notes(anna) == ["a1", "c4"]


def test_what_a_file_says_came_before_counts_for_its_senders_own_copy_only(abc):
    """M3 stays closed with M5's note. Ben built b1 on Anna's a1, so his own file says his check was a1 before.
    Carol, who has her own c1, takes Ben's file. Anna's own a1 is then not "an older file of Ben's": it comes in
    beside, under her name, and Ben's version stays."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    _note(carol, hid, "c1")
    _note(anna, hid, "a1")
    fa = anna.send()
    ben.bring_in(fa)
    _note(ben, hid, "b1")
    carol.bring_in(ben.send())
    assert _notes(carol) == ["b1", "c1"]
    rep = carol.bring_in(fa)
    assert _notes(carol) == ["a1", "b1", "c1"] and len(_clash(rep)) == 1


# ---- the cost of M3, as it is ----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("order", ["BAB", "ABA", "BA"])
def test_cost_of_m3_a_makers_version_a_colleague_built_on_stays_beside_until_the_maker_changes_it(abc, order):
    """What IS, not what is wished (the owner's to change): Carol has her own c1. Anna, the maker, sets a1; Ben takes
    it and builds b1 on it. Carol ends with c1, Ben's b1 AND Anna's a1, which b1 replaced: Ben's word that his
    check was a1 before proves nothing about Anna's (it is what a forged file would say). Neither Anna's next
    unchanged file nor Ben's removes a1. It goes when Anna changes her check again."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    _note(carol, hid, "c1")
    _note(anna, hid, "a1")
    fa = anna.send()
    ben.bring_in(fa)
    _note(ben, hid, "b1")
    fb = ben.send()
    for who in order:
        carol.bring_in(fa if who == "A" else fb)
    assert _notes(carol) == ["a1", "b1", "c1"]
    carol.bring_in(anna.send())
    carol.bring_in(ben.send())
    assert _notes(carol) == ["a1", "b1", "c1"]
    _note(anna, hid, "a2")
    carol.bring_in(anna.send())
    assert _notes(carol) == ["a2", "b1", "c1"]


# ---- M6: a person's label, two people, two clocks ----------------------------------------------------------------------------------
def _label(p, pas, relevance, note):
    with p:
        return profile.add_label(p.ws, "cb", pas, "K1", relevance=relevance, note=note)


def _label_says(p, lid):
    with p:
        return tuple(p.ws._conn().execute("SELECT relevance, reason FROM labels WHERE label_id=?", (lid,)).fetchone())


def _passage(p) -> str:
    with p:
        return p.ws.scalar("SELECT passage_id FROM passages WHERE section='body' ORDER BY passage_id LIMIT 1")


@pytest.mark.parametrize("minutes", [10, -10])
def test_two_people_who_label_one_passage_differently_each_keep_their_own_whatever_the_clocks(abc, monkeypatch, minutes):
    """Ben's clock is ten minutes off (fast, then slow). He puts a code on a passage as "minor"; Anna, after him, puts
    the same code on the same passage as "main". In both directions, and again: each copy keeps what its person set."""
    anna, ben, carol = abc
    _cb_with_code(anna, ben)
    pas = _passage(anna)
    with _Clock(monkeypatch, minutes):
        lid = _label(ben, pas, "minor", "Ben's reason")
    _label(anna, pas, "main", "Anna's reason")
    for _ in range(2):
        rep = anna.bring_in(ben.send())
        assert _label_says(anna, lid) == ("main", "Anna's reason") and rep["labels"] == 0
        rep = ben.bring_in(anna.send())
        assert _label_says(ben, lid) == ("minor", "Ben's reason") and rep["labels"] == 0


@pytest.mark.parametrize("minutes", [10, -10])
def test_an_authors_later_label_reaches_a_colleague_whatever_the_clocks(abc, monkeypatch, minutes):
    """The form of S12 that is still true. Ben sets a label while his clock is ten minutes off; Anna takes it. His
    clock is put right and he makes the label again; Anna takes that. An older file of his puts nothing back. Anna
    then makes the label again herself: from then on it is hers, and Ben's next change does not replace it."""
    anna, ben, carol = abc
    _cb_with_code(anna, ben)
    pas = _passage(ben)
    with _Clock(monkeypatch, max(minutes, 0)):
        lid = _label(ben, pas, "main", "first")
    older = ben.send()
    anna.bring_in(older)
    assert _label_says(anna, lid) == ("main", "first")
    with _Clock(monkeypatch, min(minutes, 0)):
        _label(ben, pas, "minor", "second")
    rep = anna.bring_in(ben.send())
    assert _label_says(anna, lid) == ("minor", "second") and rep["labels"] == 1
    assert anna.bring_in(older)["labels"] == 0 and _label_says(anna, lid) == ("minor", "second")
    _label(anna, pas, "mentioned", "Anna's own")
    _label(ben, pas, "main", "third")
    assert anna.bring_in(ben.send())["labels"] == 0 and _label_says(anna, lid) == ("mentioned", "Anna's own")
    ben.bring_in(anna.send())
    assert _label_says(ben, lid) == ("main", "third")


def test_a_copy_made_from_a_colleagues_file_follows_their_later_labels(abc, tmp_path, monkeypatch):
    """A label that came with the file a copy was made from was taken from that file's sender: Dora joins from
    Anna's zip, Anna makes her label again, Dora's copy takes it."""
    anna, ben, carol = abc
    _cb_with_code(anna, ben)
    pas = _passage(anna)
    lid = _label(anna, pas, "main", "first")
    dora = Person(tmp_path, "Dora", monkeypatch)
    join_zip(dora, anna, tmp_path / "dora-project")
    assert _label_says(dora, lid) == ("main", "first")
    _label(anna, pas, "minor", "second")
    dora.bring_in(anna.send())
    assert _label_says(dora, lid) == ("minor", "second")


# ---- M7: a decision on a work and a document ---------------------------------------------------------------------------------------
def _bib(*people):
    meta = {"kind": "csl", "library": "x", "collection": "y", "format": "json"}
    for p in people:
        with p:
            p.ws.set_meta("bibliography", meta)
            with p.ws.connect() as cx:
                cx.execute("INSERT OR IGNORE INTO bib_items(item_key, item_type, title) VALUES ('w1', 'book', 'A work')")


def _decide(p, doc, decision):
    with p:
        bibliography.decide(p.ws, "w1", doc, decision)


def _decided(p, doc):
    with p:
        return p.ws.scalar("SELECT status FROM bib_links WHERE item_key='w1' AND doc_id=?", (doc,))


@pytest.mark.parametrize("minutes", [10, -10])
def test_two_people_who_decide_one_bibliography_link_differently_each_keep_their_own(abc, monkeypatch, minutes):
    anna, ben, carol = abc
    _bib(anna, ben)
    doc = _first_doc(anna)
    with _Clock(monkeypatch, minutes):
        _decide(ben, doc, "same")
    _decide(anna, doc, "different")
    for _ in range(2):
        anna.bring_in(ben.send())
        ben.bring_in(anna.send())
        assert (_decided(anna, doc), _decided(ben, doc)) == ("rejected", "confirmed")


@pytest.mark.parametrize("minutes", [10, -10])
def test_an_authors_later_decision_on_a_bibliography_link_reaches_a_colleague_whatever_the_clocks(abc, monkeypatch,
                                                                                                    minutes):
    anna, ben, carol = abc
    _bib(anna, ben)
    doc = _first_doc(anna)
    with _Clock(monkeypatch, max(minutes, 0)):
        _decide(ben, doc, "same")
    older = ben.send()
    anna.bring_in(older)
    with _Clock(monkeypatch, min(minutes, 0)):
        _decide(ben, doc, "different")
    anna.bring_in(ben.send())
    assert _decided(anna, doc) == "rejected"
    anna.bring_in(older)
    assert _decided(anna, doc) == "rejected"
    _decide(anna, doc, "same")                    # hers now
    _decide(ben, doc, "same")
    _decide(ben, doc, "different")
    anna.bring_in(ben.send())
    assert _decided(anna, doc) == "confirmed"


# ---- S8: a link between two terms ----------------------------------------------------------------------------------------------------
def _link_by_hand(p, a, b, relation, share=False):
    with p:
        terms.set_link(p.ws, a, b, "add", relation)
        if share:
            sharing.share(p.ws, [{"kind": "link", "key": f"{min(a, b)}|{max(a, b)}"}])


@pytest.mark.parametrize("minutes", [10, -10])
def test_a_link_you_made_again_yourself_is_not_replaced_by_its_first_owner(abc, monkeypatch, minutes):
    """Anna, whose clock is ten minutes off, links two terms as `same` and shares it; Ben takes it. Ben makes the link
    again as `broader`: the mark of sharing still names Anna, the row is his. Anna changes hers to `related`. Her
    file leaves Ben's as he set it; his leaves hers."""
    anna, ben, carol = abc
    for p in (anna, ben):
        a, b = _terms_pair(p)
    with _Clock(monkeypatch, minutes):
        _link_by_hand(anna, a, b, "same", share=True)
    ben.bring_in(anna.send())
    _link_by_hand(ben, a, b, "broader")
    with _Clock(monkeypatch, minutes):
        _link_by_hand(anna, a, b, "related")
    for _ in range(2):
        assert ben.bring_in(anna.send())["links"] == 0 and _relation(ben, a, b) == ["broader"]
        anna.bring_in(ben.send())
        assert _relation(anna, a, b) == ["related"]


def test_a_copy_made_from_a_colleagues_file_follows_their_later_decision_on_a_bibliography_link_and_change_of_a_link(
        abc, tmp_path, monkeypatch):  # noqa: F811
    """A decision on a work and a document, and a link between two terms, that came with the file a copy was made from
    were taken from that file's sender (as the labels were): Dora joins from Anna's zip, Anna decides the link again and
    changes the relation, and Dora's copy follows both. Her own decision in between would have stopped it."""
    anna, _ben, _carol = abc
    _bib(anna)
    doc = _first_doc(anna)
    a, b = _terms_pair(anna)
    _decide(anna, doc, "same")
    _link_by_hand(anna, a, b, "same")
    dora = Person(tmp_path, "Dora", monkeypatch)
    join_zip(dora, anna, tmp_path / "dora-project")
    assert (_decided(dora, doc), _relation(dora, a, b)) == ("confirmed", ["same"])
    with _Clock(monkeypatch, 5):
        _decide(anna, doc, "different")
        _link_by_hand(anna, a, b, "related")
    rep = dora.bring_in(anna.send())
    assert (_decided(dora, doc), _relation(dora, a, b)) == ("rejected", ["related"]), rep["lines"]


def test_a_link_you_made_yourself_does_not_hold_up_the_next_one_a_colleague_changes_and_it_keeps_its_confidence(
        abc, monkeypatch):  # noqa: F811
    """Anna links two pairs of terms; Ben made the first pair's link himself before her file came and takes the second
    as hers. She changes the second link's relation: it follows although the first link comes before it in her file (and
    stays Ben's), and it is as sure as a link a person makes (confidence 1)."""
    anna, ben, _carol = abc
    for p in (anna, ben):
        with p:
            terms.build(p.ws)
    with anna:
        t1, t2, t3, t4 = [r[0] for r in anna.ws._conn().execute("SELECT term_id FROM terms ORDER BY term_id LIMIT 4")]
    assert t1 < t2 < t3 < t4
    _link_by_hand(anna, t1, t2, "same")
    _link_by_hand(anna, t3, t4, "same")
    _link_by_hand(ben, t1, t2, "broader")
    ben.bring_in(anna.send())
    assert (_relation(ben, t1, t2), _relation(ben, t3, t4)) == (["broader"], ["same"])
    with _Clock(monkeypatch, 5):
        _link_by_hand(anna, t1, t2, "related")
        _link_by_hand(anna, t3, t4, "related")
    rep = ben.bring_in(anna.send())
    assert (_relation(ben, t1, t2), _relation(ben, t3, t4)) == (["broader"], ["related"]), rep["lines"]
    with ben:
        assert ben.ws.scalar("SELECT confidence FROM concept_links WHERE a=? AND b=? AND source='person'",
                             (t3, t4)) == 1.0


def test_a_bibliography_a_colleague_set_up_comes_in_where_this_copy_has_none_and_their_decision_beats_an_undecided_link(
        abc):  # noqa: F811
    """Anna's bibliography settings and her decision on a work and a document come into Ben's copy, which had no
    settings, over his own link of the same two (a proposal nobody has decided)."""
    anna, ben, _carol = abc
    _bib(anna)
    doc = _first_doc(anna)
    with ben, ben.ws.connect() as cx:
        cx.execute("INSERT INTO bib_items(item_key, item_type, title) VALUES ('w1', 'book', 'A work')")
        cx.execute("INSERT INTO bib_links(item_key, doc_id, status, method, score) VALUES ('w1', ?, 'proposed', "
                   "'title', 0.5)", (doc,))
        assert not ben.ws.meta("bibliography")
    _decide(anna, doc, "same")
    rep = ben.bring_in(anna.send())
    with ben:
        assert ben.ws.meta("bibliography") == {"kind": "csl", "library": "x", "collection": "y", "format": "json"}
    assert (rep["bibliography"], _decided(ben, doc)) == ("new", "confirmed")


@pytest.mark.parametrize("what", ["kind", "library", "collection", "format"])
def test_a_colleagues_bibliography_that_is_not_the_same_one_as_yours_changes_nothing_here(abc, what):  # noqa: F811
    """Two bibliographies are the same one only when the kind, the library, the collection and the format all are: a
    colleague's decision on another bibliography's work does not come into yours (and the report says yours is kept)."""
    anna, ben, _carol = abc
    _bib(anna, ben)
    doc = _first_doc(anna)
    with ben:
        meta = ben.ws.meta("bibliography")
        ben.ws.set_meta("bibliography", {**meta, what: "other"})
    _decide(anna, doc, "same")
    rep = ben.bring_in(anna.send())
    assert rep["bibliography"] == "kept_yours" and _decided(ben, doc) is None
    with ben:
        assert ben.ws.meta("bibliography")[what] == "other"


def test_a_colleagues_spent_cap_on_a_document_does_not_make_yours_local_only(abc):  # noqa: F811
    """Anna let Claude read a document up to a cap and it has: in her copy it counts as read by this computer's AI only,
    for now. The setting she chose is still "Claude may read it": Ben's copy keeps its own setting."""
    anna, ben, _carol = abc
    doc = _first_doc(anna)
    for p in (anna, ben):
        with p, p.ws.connect() as cx:
            cx.execute("UPDATE documents SET ai_access='cloud' WHERE doc_id=?", (doc,))
    with anna, anna.ws.connect() as cx:
        cx.execute("UPDATE documents SET ai_budget=10 WHERE doc_id=?", (doc,))
        cx.execute("INSERT INTO ai_sent(passage_id, doc_id, route, sent_at) SELECT passage_id, doc_id, 'cloud', "
                   "'2026-01-01T00:00:00+00:00' FROM passages WHERE doc_id=?", (doc,))
    with anna:
        assert access.levels(anna.ws, [doc]) == {doc: "local"}  # (spent there)
    ben.bring_in(anna.send())
    with ben:
        assert ben.ws.scalar("SELECT ai_access FROM documents WHERE doc_id=?", (doc,)) == "cloud"


# ---------------------------------------------------------------------------------------------------------------------
# A known limit: a code has one place for a waiting version (sync triage 3, section 8). The random programs that found it.
# ---------------------------------------------------------------------------------------------------------------------
def _random_profile(monkeypatch) -> None:
    """The machine as it is in the random profiles, whichever profile this run has (CI's leaves the table's rows out of the
    shapes, so the numbers of a printed program would pick other steps), and with no spending cap: a program found there
    means the same with and without `CI`."""
    import test_sync_journey as tsj

    monkeypatch.setitem(tsj.CAPS, tsj.PROFILE_NAME, None)
    if not tsj.RANDOM_PROFILE:
        for row in tsj.T_ROWS:
            monkeypatch.setitem(tsj.SHAPES, f"T:{row}", (1, 4, f"table row {row}: its change travelled and T held"))
        monkeypatch.setattr(tsj.SyncJourney, "MACROS", {**tsj.SyncJourney.MACROS, "again": tuple(f"T:{r}" for r in tsj.T_ROWS),
                                                        "remove_copy": ("S4",)})


@pytest.mark.heavy
def test_three_people_who_rename_one_code_end_with_different_wordings_waiting(monkeypatch):
    """The machine's program (long profile, no spending cap): Anna, Ben and Carol each rename one code. After every copy
    has taken every file each holds its own name and one colleague's waiting, and which one differs: a code has one place
    for a waiting version, a known limit (the manual says so; `test_a_code_has_one_place_...` shows it small). The
    machine leaves it out for that code only (`THREE_WORDINGS`), which this test switches off."""
    import test_sync_journey
    from test_sync_journey import SyncJourney

    _random_profile(monkeypatch)
    monkeypatch.setattr(test_sync_journey, "THREE_WORDINGS", False)
    state = SyncJourney()
    state.team(channel='folder', order=[0, 1, 2])
    state.inv_copies()
    state.macro_more(k=2, kind_i=1, p=1, perm=[0, 2, 1], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.macro_more(k=2, kind_i=6, p=1, perm=[2, 1, 0], same_second=True, shift=1, third_first=False)
    state.inv_copies()
    state.edit(a=9, b=9, p=1, same_second=True, verdict='refutes', what='code_rename')
    state.inv_copies()
    state.macro_more(k=2, kind_i=18, p=2, perm=[1, 0, 2], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.macro_more(k=2, kind_i=1, p=1, perm=[1, 0, 2], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    try:
        with pytest.raises(AssertionError, match=r"K5\? cb versions"):   # (only this difference between the copies)
            state.converge()
    finally:
        state.teardown()


# ---------------------------------------------------------------------------------------------------------------------
# The third review of the merge (sync triage 4): R3-1, R3-2, R3-3, R3-6, R3-8, fixed.
# ---------------------------------------------------------------------------------------------------------------------
def test_a_links_owner_still_updates_a_link_that_came_through_someone_else(abc):
    """R3-1. Anna links two terms and shares the link; Ben takes it; Carol gets it through Ben's file. Anna changes the
    relation: her own file brings Carol's up to date (the link there is still exactly as Carol took it, and the mark of
    sharing names Anna). Her older file puts nothing back; and once Carol makes the link again herself it is hers."""
    anna, ben, carol = abc
    for p in abc:
        a, b = _terms_pair(p)
    _link(anna, a, b, "same")
    older = anna.send()
    ben.bring_in(older)
    carol.bring_in(ben.send())
    assert _relation(carol, a, b) == ["same"]
    _link(anna, a, b, "related", share=False)
    assert carol.bring_in(anna.send())["links"] == 1 and _relation(carol, a, b) == ["related"]
    assert carol.bring_in(older)["links"] == 0 and _relation(carol, a, b) == ["related"]
    _link(carol, a, b, "broader", share=False)
    _link(anna, a, b, "same", share=False)
    assert carol.bring_in(anna.send())["links"] == 0 and _relation(carol, a, b) == ["broader"]


def _rename_k1(p, to: str = "K9") -> None:
    with p:
        st = codebooks.state_of(p.ws, "cb")
        st["codes"][0]["code"] = to
        codebooks.save(p.ws, "cb", st)


def test_a_label_still_follows_its_colleague_after_the_code_is_renamed(abc, monkeypatch):
    """R3-2. Ben puts a code on a passage and Anna takes it. Anna renames the code; Ben follows the rename, then makes
    his label again under the new name: Anna's copy takes it (its note of whom the label came from moved with the
    label's id)."""
    anna, ben, carol = abc
    _cb_with_code(anna, ben)
    pas = _passage(ben)
    with _Clock(monkeypatch, -1):          # (made a minute before the rename, whatever the second)
        _label(ben, pas, "minor", "first")
    anna.bring_in(ben.send())
    _rename_k1(anna)
    ben.bring_in(anna.send())
    with ben:
        profile.add_label(ben.ws, "cb", pas, "K9", relevance="main", note="second")
    anna.bring_in(ben.send())
    with anna:
        got = [tuple(r) for r in anna.ws._conn().execute("SELECT relevance, reason FROM labels WHERE source='person' "
                                                         "AND code='K9'")]
    assert got == [("main", "second")], got


def test_a_decision_still_follows_its_colleague_after_the_work_gets_a_new_key(abc):
    """R3-2, the bibliography's half. Ben says a work and a document are the same; Anna takes it. Both read the
    bibliography again from another source, which gives the work a new key (the decision follows the work). Ben then
    says they are different: Anna's copy takes it."""
    anna, ben, carol = abc
    doc = _first_doc(anna)

    def read(p, name: str, key: str) -> str:
        text = (f"@techreport{{{key},\n  title = {{Annual report on the tides}},\n"
                f"  author = {{{{Water Board North}}}},\n  year = {{2023}}\n}}\n")
        with p:
            _f, works = bibliography.parse_file(name, text)
            bibliography.save(p.ws, works, {"kind": "file", "name": name})
        return works[0]["key"]

    def said(p, key: str):
        with p:
            return p.ws.scalar("SELECT status FROM bib_links WHERE item_key=? AND doc_id=?", (key, doc))

    first = read(ben, "a.bib", "north2023")
    assert read(anna, "a.bib", "north2023") == first
    with ben:
        bibliography.decide(ben.ws, first, doc, "same")
    anna.bring_in(ben.send())
    assert said(anna, first) == "confirmed"
    second = read(anna, "b.bib", "WBN-2023")
    assert read(ben, "b.bib", "WBN-2023") == second != first
    assert said(anna, second) == "confirmed"
    with ben:
        bibliography.decide(ben.ws, second, doc, "different")
    anna.bring_in(ben.send())
    assert said(anna, second) == "rejected"


@pytest.mark.parametrize("what", ["label", "decision", "link", "name"])
def test_a_stamp_that_is_not_text_in_a_colleagues_file_stops_nothing(abc, tmp_path, what):
    """R3-3, R3-8. A file of Ben's holds a time stored as bytes (a label's, a bibliography decision's, a term link's,
    or his own row of `people`). Anna takes it: it counts as no stamp. She can still set the same thing herself, and
    Ben's next genuine files come in, twice, without an error; what she set stays hers."""
    anna, ben, carol = abc
    _cb_with_code(anna, ben)
    _bib(anna, ben)
    doc, pas = _first_doc(anna), _passage(ben)
    for p in (anna, ben):
        a, b = _terms_pair(p)
    lid = _label(ben, pas, "minor", "first")
    _decide(ben, doc, "same")
    _link(ben, a, b, "same")
    sql = {"label": "UPDATE labels SET created_at=? WHERE source='person'", "decision": "UPDATE bib_links SET decided_at=?",
           "link": "UPDATE concept_links SET created_at=? WHERE source='person'", "name": "UPDATE people SET seen_at=?"}[what]
    anna.bring_in(_forge(ben.send(), tmp_path / "ben-odd.zip", (sql, (b"\x00odd",))))
    _label(anna, pas, "main", "Anna's")
    _decide(anna, doc, "different")
    _link(anna, a, b, "related", share=False)
    _label(ben, pas, "mentioned", "second")
    _decide(ben, doc, "different")
    _decide(ben, doc, "same")
    _link(ben, a, b, "broader", share=False)
    for _ in range(2):
        anna.bring_in(ben.send())
    assert _label_says(anna, lid) == ("main", "Anna's")
    assert _decided(anna, doc) == "rejected" and _relation(anna, a, b) == ["related"]


def test_a_cleared_decision_keeps_its_stamp_as_the_floor_for_the_next(abc, monkeypatch):
    """R3-6. Ben's clock is ten minutes fast when he says "the same"; Anna takes it. With his clock put right he clears
    the decision and says "different": the new stamp is still later than the one Anna took, and she takes it."""
    anna, ben, carol = abc
    _bib(anna, ben)
    doc = _first_doc(anna)
    with _Clock(monkeypatch, 10):
        _decide(ben, doc, "same")
    anna.bring_in(ben.send())
    _decide(ben, doc, "clear")
    _decide(ben, doc, "different")
    anna.bring_in(ben.send())
    assert _decided(anna, doc) == "rejected"


# ---------------------------------------------------------------------------------------------------------------------
# Held for the owner (sync triage 4): each test asks for what is wished and fails on what is; the steps are the third
# reviewer's. None is patched: each needs a decision about whose word a row or a version is.
# ---------------------------------------------------------------------------------------------------------------------
@pytest.mark.heavy
def test_a_removed_code_two_people_reworded_waits_with_one_rewording_only(monkeypatch):
    """The same known limit, in FOUND-S2's printed program with the machine's one exemption (`THREE_WORDINGS`) switched
    off: a code one person removed and two others reworded waits in the remover's copy with one of the two rewordings."""
    import test_sync_journey

    monkeypatch.setattr(test_sync_journey, "THREE_WORDINGS", False)
    with pytest.raises(AssertionError, match="kept apart"):
        test_found_s2_the_printed_program(monkeypatch)


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="R3-4 (held for the owner): a row a copy took before this version has no note of whom it came "
                          "from, counts as made here, and follows no one")
def test_held_a_label_taken_before_this_version_follows_no_one(abc):
    anna, ben, carol = abc
    _cb_with_code(anna, ben)
    pas = _passage(ben)
    lid = _label(ben, pas, "minor", "first")
    anna.bring_in(ben.send())
    with anna, anna.ws.connect() as cx:          # as a copy that took the label before this version: no note
        cx.execute("DELETE FROM sync_from WHERE kind LIKE 'row:%'")
    _label(ben, pas, "main", "second")
    anna.bring_in(ben.send())
    assert _label_says(anna, lid) == ("main", "second")


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="R3-5 (held for the owner): a row follows the colleague whose file it first came in, not its "
                          "author: Ben's label that reached Carol in Anna's file is not changed by Ben's own later file")
def test_held_a_label_that_came_through_a_third_person_does_not_follow_its_author(abc):
    anna, ben, carol = abc
    _cb_with_code(anna, ben)
    carol.bring_in(anna.send())
    pas = _passage(ben)
    lid = _label(ben, pas, "minor", "first")
    anna.bring_in(ben.send())
    carol.bring_in(anna.send())
    assert _label_says(carol, lid) == ("minor", "first")
    _label(ben, pas, "main", "second")
    carol.bring_in(ben.send())
    assert _label_says(carol, lid) == ("main", "second")


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="R3-7, M5a (held for the owner; older than the last two merge commits): a colleague's newest "
                          "version that came relayed is replaced by that colleague's own older file, until their own "
                          "newest arrives (M5b: a relayed version you removed comes back the same way)")
def test_held_an_older_file_replaces_a_newest_version_that_came_relayed(abc):
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    _note(anna, hid, "a1")
    _note(carol, hid, "c1")
    _note(ben, hid, "b1")
    older = ben.send()
    _note(ben, hid, "b2")
    carol.bring_in(ben.send())
    anna.bring_in(carol.send())
    assert _notes(anna) == ["a1", "b2", "c1"]
    anna.bring_in(older)
    assert _notes(anna) == ["a1", "b2", "c1"]


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="held for the owner (third review, a person's two accounts): a label made again on one of a "
                          "person's two computers does not reach the other: the exemption `_may_replace` has for this "
                          "pair covers checks and themes, not rows")
def test_held_a_label_changed_on_one_of_your_two_computers_does_not_reach_the_other(abc, tmp_path, monkeypatch):
    from enlens_claims import home

    anna, ben, carol = abc
    _cb_with_code(anna, ben)
    pas = _passage(anna)
    desk = Person(tmp_path, "AnnaDesk", monkeypatch)
    with desk:
        home.update_settings({"person_id": anna.id, "your_name": "Anna"})
    lid = _label(anna, pas, "minor", "on the laptop")
    join_zip(desk, anna, tmp_path / "desk-project")
    _label(anna, pas, "main", "on the laptop, later")
    desk.bring_in(anna.send())
    assert _label_says(desk, lid) == ("main", "on the laptop, later")


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="held for the owner (third review, `c2.py`; older than the last two merge commits): after "
                          "taking a code's rename a colleague keeps their label twice, under the old name and the new "
                          "(the label is merged before the rename is followed), and the old one travels back")
def test_held_a_colleague_keeps_a_second_label_under_the_old_name_after_a_rename(abc, monkeypatch):
    anna, ben, carol = abc
    _cb_with_code(anna, ben)
    pas = _passage(ben)
    with _Clock(monkeypatch, -1):
        _label(ben, pas, "minor", "first")
    anna.bring_in(ben.send())
    _rename_k1(anna)
    ben.bring_in(anna.send())
    with ben:
        codes = sorted(r[0] for r in ben.ws._conn().execute("SELECT code FROM labels WHERE source='person'"))
    assert codes == ["K9"], codes


@pytest.mark.heavy
def test_which_of_two_rewordings_waits_for_a_code_you_removed_depends_on_the_order_of_the_files(monkeypatch):
    """The same known limit (`REMOVED_COUNTS`): the one waiting place holds the rewording you took last, so two copies of
    yours that took the same files in another order differ. The machine's program (random profile, no spending cap). Anna
    removed the code. Its last step gives her the same
    three files in two orders: Carol's newest, Carol's oldest, Ben's; and Ben's, Carol's oldest, Carol's newest."""
    import test_sync_journey
    from test_sync_journey import SyncJourney

    _random_profile(monkeypatch)
    monkeypatch.setattr(test_sync_journey, "REMOVED_COUNTS", False)
    state = SyncJourney()
    try:
        state.team(channel='folder', order=[0, 2, 1])
        state.inv_copies()
        state.macro_more(k=3, kind_i=16, p=0, perm=[2, 0, 1], same_second=True, shift=2, third_first=True)
        state.inv_copies()
        state.macro_more(k=2, kind_i=9, p=1, perm=[2, 1, 0], same_second=True, shift=1, third_first=True)
        state.inv_copies()
        state.converge()
        state.inv_copies()
        state.macro_more(k=2, kind_i=13, p=1, perm=[1, 2, 0], same_second=True, shift=2, third_first=True)
        state.inv_copies()
        state.macro_more(k=3, kind_i=1, p=0, perm=[1, 0, 2], same_second=False, shift=2, third_first=False)
        state.inv_copies()
        state.check(claim_i=0, p=0, same_second=True)
        state.inv_copies()
        state.macro_more(k=2, kind_i=6, p=0, perm=[1, 2, 0], same_second=True, shift=2, third_first=True)
        state.inv_copies()
        state.macro_more(k=2, kind_i=8, p=2, perm=[1, 0, 2], same_second=True, shift=1, third_first=True)
        state.inv_copies()
        state.check(claim_i=1, p=2, same_second=True)
        state.inv_copies()
        with pytest.raises(AssertionError, match=r"K5\? cb versions"):
            state.macro_more(k=3, kind_i=10, p=0, perm=[1, 2, 0], same_second=False, shift=1, third_first=True)
    finally:
        state.teardown()
