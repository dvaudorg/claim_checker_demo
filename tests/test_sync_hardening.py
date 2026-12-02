"""Shared projects after 0.17.0: what comes into a copy from a colleague's zip or from the shared folder, what the
shared folder keeps, and the cost of a round. 0.17.0 was the first version in which other people's data comes into a
copy by itself, so each defect found in the reviews is closed here with a test that failed before its fix."""
from __future__ import annotations

import json
import sqlite3
import threading
import zipfile
from pathlib import Path

import pytest

from enlens_claims import access, bundle, claimcheck, home, notes, ownership, people, researchlog, sharing, sync
from enlens_claims.llm import BaselineBackend
from enlens_claims.sync import folder
from owner_helpers import add_doc, level, sync as rounds
from test_shared_projects import Person, anna_and_ben  # noqa: F401  (fixture)
from test_owner import shared_dir, team  # noqa: F401  (fixtures)
from test_shared_folder import pair, trio  # noqa: F401  (fixtures)


def _person(tmp: Path, name: str, mp, pid: str) -> Person:
    """A person whose id is chosen, so a test can put them before or after a colleague in the order of ids."""
    p = Person(tmp, name, mp)
    with p:
        home.update_settings({"person_id": pid})
        p.id = people.me()
    assert p.id == pid
    return p


def _round(p: Person) -> dict:
    with p:
        return folder.sync_now(p.ws)


def _forged(p: Person, tmp: Path, *statements: tuple[str, tuple]) -> Path:
    """`p`'s zip for a colleague, with its database changed by hand (any SQLite tool does this)."""
    f = p.send()
    work = tmp / f"forged-{f.stem}"
    work.mkdir()
    with zipfile.ZipFile(f) as zf:
        zf.extractall(work)
    cx = sqlite3.connect(work / "enlens.sqlite")
    for sql, args in statements:
        cx.execute(sql, args)
    cx.commit()
    cx.close()
    out = tmp / f"forged-{f.stem}.zip"
    with zipfile.ZipFile(out, "w") as zf:
        for x in sorted(work.rglob("*")):
            if x.is_file():
                zf.write(x, x.relative_to(work).as_posix())
    return out


# ---- A. privacy ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("ben_id", ["p000000000001", "pfffffffffff1"])
def test_an_item_its_owner_took_back_never_reaches_a_newcomer_through_a_colleague_whatever_the_order_of_ids(
        loaded, tmp_path, monkeypatch, ben_id):
    anna = _person(tmp_path, "Anna", monkeypatch, "p888888888888")
    ben = _person(tmp_path, "Ben", monkeypatch, ben_id)
    carol = _person(tmp_path, "Carol", monkeypatch, "p777777777777")
    anna.ws = loaded
    shared = tmp_path / "team"
    shared.mkdir()
    with anna:
        z = tmp_path / "anna-shared.zip"
        bundle.export_project(anna.ws, z, scope="shared")
    with ben:
        ben.ws = bundle.import_project(z, tmp_path / "ben-project")
    with carol:
        carol.ws = bundle.import_project(z, tmp_path / "carol-project")  # from before the check
    with anna:
        h = claimcheck.check_hypothesis(anna.ws, "Electrolysers create local jobs.", BaselineBackend(), "baseline", k=2)
        sharing.share(anna.ws, [{"kind": "check", "key": h}])
        folder.set_folder(anna.ws, str(shared))
    _round(anna)
    with ben:
        folder.set_folder(ben.ws, str(shared))
    _round(ben)
    with ben:
        cid = ben.ws.scalar("SELECT claim_id FROM user_claims WHERE hyp_id=?", (h,))
        pid = ben.ws.scalar("SELECT passage_id FROM verifications WHERE subject_id=?", (cid,))
        claimcheck.set_judgement(ben.ws, cid, pid, "supports", "Ben agrees")
    _round(ben)  # Ben's subfolder holds the whole check, with his judgement
    with anna:
        sharing.unshare(anna.ws, [{"kind": "check", "key": h}])
    _round(anna)  # Anna's subfolder: only the mark that she took it back; Ben's app stays closed
    with carol:
        folder.set_folder(carol.ws, str(shared))
    _round(carol)
    with carol:
        assert carol.ws.scalar("SELECT text FROM hypotheses WHERE hyp_id=?", (h,)) is None
        assert sharing.state(carol.ws._conn(), "check", h)["state"] == "withdrawn"


def test_the_switch_takes_out_of_the_folder_a_restricted_document_this_copy_removed(loaded, tmp_path, monkeypatch):
    anna = Person(tmp_path, "Anna", monkeypatch)
    anna.ws = ws = loaded
    shared = tmp_path / "team"
    shared.mkdir()
    with anna:
        d = ws.scalar("SELECT doc_id FROM documents ORDER BY doc_id LIMIT 1")
        with ws.connect() as cx:
            cx.execute("UPDATE documents SET ai_access='none' WHERE doc_id=?", (d,))
        folder.set_folder(ws, str(shared))
        folder.sync_now(ws)  # the switch is off: the reading of the No AI document goes into the folder
        mine = shared / folder.team_name(ws) / anna.id
        name = folder.reading_name(d, ws.scalar("SELECT text_fp FROM documents WHERE doc_id=?", (d,)))
        assert (mine / "docs" / name).is_file()
        ws.remove_document(d)
        folder.set_keep_out(ws, True)
        out = folder.sync_now(ws)
        assert out["wrote"]["taken_out"] == 1
        assert not (mine / "docs" / name).is_file()


def test_a_removed_document_that_an_ai_could_read_stays_in_the_folder_when_the_switch_comes_on(
        loaded, tmp_path, monkeypatch):
    anna = Person(tmp_path, "Anna", monkeypatch)
    anna.ws = ws = loaded
    shared = tmp_path / "team"
    shared.mkdir()
    with anna:
        d = ws.scalar("SELECT doc_id FROM documents ORDER BY doc_id LIMIT 1")
        with ws.connect() as cx:
            cx.execute("UPDATE documents SET ai_access='cloud' WHERE doc_id=?", (d,))
        folder.set_folder(ws, str(shared))
        folder.sync_now(ws)
        ws.remove_document(d)
        folder.set_keep_out(ws, True)
        out = folder.sync_now(ws)
        assert out["wrote"]["taken_out"] == 0  # nothing to take out: no new start for every colleague


def _payload_docs(payload_json: str | None) -> set[str]:
    pids, dids = access.ids_in(json.loads(payload_json or "{}"))
    return set(dids) | {p.split(":", 1)[0] for p in pids}


def test_a_task_that_comes_in_says_what_this_copy_lets_an_ai_read_not_what_the_sender_let(anna_and_ben):
    anna, ben = anna_and_ben
    with anna:
        h = claimcheck.check_hypothesis(anna.ws, "Electrolysers create local jobs.", BaselineBackend(), "baseline", k=3)
        cids = [r[0] for r in anna.ws.query("SELECT claim_id FROM user_claims WHERE hyp_id=?", (h,))]
        from enlens_claims.sync.fingerprints import check_tasks

        where, args = check_tasks(h, cids)
        sent = anna.ws.query(f"SELECT task_id, status, access, payload_json FROM tasks WHERE {where}", args)
    read = {t["task_id"]: _payload_docs(t["payload_json"]) for t in sent if t["status"] == "done"}
    docs = set().union(*read.values())
    assert docs and all((t["access"] or "cloud") == "cloud" for t in sent)
    with ben:
        access.set_documents(ben.ws, sorted(docs), setting="none")
    ben.bring_in(anna.send())
    with ben:
        got = {r["task_id"]: r["access"]
               for r in ben.ws.query(f"SELECT task_id, access FROM tasks WHERE {where}", args)}
    assert set(got) >= set(read)
    assert all(got[t] == "none" for t, d in read.items() if d)


def test_a_colleagues_bibliography_never_names_a_file_of_this_computer(anna_and_ben, tmp_path):
    from enlens_claims import bibliography

    anna, ben = anna_and_ben
    private = tmp_path / "ben-own" / "diary.txt"
    private.parent.mkdir()
    private.write_text("Ben's own private diary.", encoding="utf-8")
    files = json.dumps([{"name": "diary.txt", "path": str(private), "exists": True, "size": 24, "mtime": 1,
                         "content_type": "text/plain"}])
    forged = _forged(anna, tmp_path,
                     ("INSERT OR REPLACE INTO meta(key, value) VALUES ('bibliography', ?)",
                      (json.dumps({"kind": "file", "library": "x", "collection": None, "format": "ris"}),)),
                     ("INSERT INTO bib_items(item_key, item_type, title, files_json, seq) VALUES ('K1', 'report', "
                      "'A report', ?, 1)", (files,)))
    ben.bring_in(forged)
    with ben:
        stored = json.loads(ben.ws.scalar("SELECT files_json FROM bib_items WHERE item_key='K1'"))
        assert stored and all("path" not in f for f in stored)
        assert private not in bibliography.files_to_add(ben.ws)


def test_a_project_from_a_colleagues_zip_never_names_a_file_of_this_computer(anna_and_ben, tmp_path):
    from enlens_claims import bibliography

    anna, ben = anna_and_ben
    private = tmp_path / "ben-own" / "diary.txt"
    private.parent.mkdir()
    private.write_text("Ben's own private diary.", encoding="utf-8")
    files = json.dumps([{"name": "diary.txt", "path": str(private), "exists": True}])
    forged = _forged(anna, tmp_path, ("INSERT INTO bib_items(item_key, item_type, title, files_json, seq) VALUES "
                                      "('K2', 'report', 'A report', ?, 1)", (files,)))
    with ben:
        ws = bundle.import_project(forged, tmp_path / "ben-second-project")
        stored = json.loads(ws.scalar("SELECT files_json FROM bib_items WHERE item_key='K2'"))
        assert stored and all("path" not in f for f in stored)
        assert private not in bibliography.files_to_add(ws)


def test_the_last_look_before_writing_finds_every_row_of_an_item_that_is_not_shared(tmp_path):
    from enlens_claims.store import Workspace

    shared = [{"kind": "check", "key": "h1", "state": "shared"}, {"kind": "themes", "key": "r1", "state": "shared"}]

    def bundle_with(*statements: str) -> str | None:
        ws = Workspace.create(tmp_path / f"b{len(list(tmp_path.iterdir()))}")
        cx = sqlite3.connect(ws.db_path)
        cx.execute("INSERT INTO hypotheses(hyp_id, text) VALUES ('h1', 'shared')")
        cx.execute("INSERT INTO user_claims(claim_id, hyp_id, text) VALUES ('c1', 'h1', 'a part')")
        cx.execute("INSERT INTO theme_runs(run_id) VALUES ('r1')")
        for s in statements:
            cx.execute(s)
        cx.commit()
        try:
            return folder._leaks(cx, shared)
        finally:
            cx.close()

    assert bundle_with() is None
    assert bundle_with("INSERT INTO tasks(task_id, kind, status) VALUES ('check:c1:0', 'check', 'done')",
                       "INSERT INTO verifications(ver_id, subject_kind, subject_id, passage_id) VALUES "
                       "('v1', 'user_claim', 'c1', 'd1:0001')",
                       "INSERT INTO theme_members(run_id, theme_id, passage_id) VALUES ('r1', 0, 'd1:0001')") is None
    assert bundle_with("INSERT INTO user_claims(claim_id, hyp_id, text) VALUES ('c2', 'h2', 'private')")
    assert bundle_with("INSERT INTO verifications(ver_id, subject_kind, subject_id, passage_id) VALUES "
                       "('v2', 'user_claim', 'c9', 'd1:0001')")
    assert bundle_with("INSERT INTO tasks(task_id, kind, status) VALUES ('check:c9:0', 'check', 'done')")
    assert bundle_with("INSERT INTO tasks(task_id, kind, status) VALUES ('decompose:h2', 'decompose', 'done')")
    assert bundle_with("INSERT INTO tasks(task_id, kind, status) VALUES ('theme:r2:0', 'theme', 'done')")
    assert bundle_with("INSERT INTO theme_members(run_id, theme_id, passage_id) VALUES ('r2', 0, 'd1:0001')")


# ---- B. nothing in a colleague's file acts in this person's name ---------------------------------------------
def _a_passage(p: Person) -> tuple[str, int, int]:
    with p:
        doc = p.ws.scalar("SELECT doc_id FROM documents ORDER BY doc_id LIMIT 1")
        text = p.ws.scalar("SELECT text FROM documents WHERE doc_id=?", (doc,))
    w = text.split()
    a = text.index(w[2])
    return doc, a, a + len(w[2])


def test_a_note_in_this_persons_name_does_not_come_in_from_a_colleagues_file(anna_and_ben, tmp_path):
    anna, ben = anna_and_ben
    doc, a, z = _a_passage(anna)
    forged = _forged(anna, tmp_path, ("INSERT INTO notes(note_id, doc_id, start, end, quote, text, person_id, "
                                      "created_at, edited_at) VALUES ('n00000000000f0001', ?, ?, ?, 'x', "
                                      "'not Ben''s', ?, '2030-01-01', '2030-01-01')", (doc, a, z, ben.id)))
    got = ben.bring_in(forged)
    with ben:
        assert not ben.ws.scalar("SELECT 1 FROM notes WHERE note_id='n00000000000f0001'")
    assert got["notes"] == 0


def test_an_entry_of_the_research_log_in_this_persons_name_does_not_come_in(anna_and_ben, tmp_path):
    anna, ben = anna_and_ben
    forged = _forged(anna, tmp_path, ("INSERT INTO research_log(entry_id, at, person_id, kind, text) VALUES "
                                      "('e00000000000f0001', '2030-01-01', ?, 'entry', 'Ben never wrote this')",
                                      (ben.id,)))
    ben.bring_in(forged)
    with ben:
        assert not ben.ws.scalar("SELECT 1 FROM research_log WHERE entry_id='e00000000000f0001'")


def test_a_colleagues_note_and_entry_still_come_in(anna_and_ben, tmp_path):
    anna, ben = anna_and_ben
    doc, a, z = _a_passage(anna)
    with anna:
        n = notes.add(anna.ws, doc, a, z, text="Anna's note")
        e = researchlog.add(anna.ws, "Anna's entry")
        sharing.share(anna.ws, [{"kind": "note", "key": n["note_id"]}, {"kind": "log", "key": e["entry_id"]}])
    ben.bring_in(anna.send())
    with ben:
        assert ben.ws.scalar("SELECT person_id FROM notes WHERE note_id=?", (n["note_id"],)) == anna.id
        assert ben.ws.scalar("SELECT person_id FROM research_log WHERE entry_id=?", (e["entry_id"],)) == anna.id


def _canon_row(p: Person, doc: str) -> dict:
    with p:
        cx = p.ws._conn()
        cur = cx.execute("SELECT * FROM canon WHERE doc=? ORDER BY owner_seq DESC, n DESC LIMIT 1", (doc,))
        cols = [c[0] for c in cur.description]
        return dict(zip(cols, cur.fetchone()))


def test_the_owners_copy_takes_no_record_of_the_documents_in_the_owners_name_from_a_colleague(team, tmp_path):
    anna, ben, carol = team
    doc = add_doc(anna, tmp_path, "interview", ai="local")
    rounds(anna, ben, carol)
    assert level(anna, doc) == level(carol, doc) == "local"
    r = _canon_row(carol, doc)
    assert r["by"] == anna.id
    n = 10 ** 6
    r.update(n=n, ai_n=n, ai_access="cloud", at="2030-01-01T00:00:00+00:00",
             ai_hist_json=json.dumps(json.loads(r["ai_hist_json"] or "[]") + [[n, "cloud"]]))
    cols = list(r)
    forged = _forged(carol, tmp_path, (f"INSERT OR REPLACE INTO canon({','.join(cols)}) VALUES "
                                       f"({','.join('?' * len(cols))})", tuple(r[c] for c in cols)))
    anna.bring_in(forged)
    with anna:
        assert not anna.ws.scalar("SELECT 1 FROM canon WHERE n=?", (n,))
        ownership.settle(anna.ws)
        # roles (DESIGN-roles §4.10): the refused row is recorded, and answered with her own row above it
        assert anna.ws.scalar("SELECT via FROM sync_refused WHERE kind='canon' AND key=?", (doc,)) == carol.id
        assert anna.ws.scalar("SELECT n FROM canon WHERE doc=? AND by=?", (doc, anna.id)) > n
    assert level(anna, doc) == "local"


def test_the_owners_copy_takes_no_hand_over_decision_or_proposal_in_the_owners_name(team, tmp_path):
    anna, ben, carol = team
    forged = _forged(carol, tmp_path,
                     ("INSERT INTO ownership(seq, owner, by, at, kind, after, why) VALUES (2, ?, ?, "
                      "'2030-01-01T00:00:00+00:00', 'handover', ?, NULL)", (carol.id, anna.id, anna.id)),
                     ("INSERT INTO proposals(id, kind, doc, title, by, at, detail_json) VALUES ('xforged1', 'remove', "
                      "'dnothing', 'x', ?, '2030-01-01', '{}')", (anna.id,)),
                     ("INSERT INTO decisions(proposal, by, owner_seq, verdict, reason, at, auto) VALUES "
                      "('xforged1', ?, 1, 'accept', NULL, '2030-01-01', 0)", (anna.id,)))
    anna.bring_in(forged)
    with anna:
        cx = anna.ws._conn()
        assert not cx.execute("SELECT 1 FROM ownership WHERE seq=2").fetchone()
        assert not cx.execute("SELECT 1 FROM proposals WHERE id='xforged1'").fetchone()
        # roles (DESIGN-roles §4.10): each refused row is recorded; the answer is replaced by one of hers that counts
        # for nothing (so third copies drop the forged one)
        assert not cx.execute("SELECT 1 FROM decisions WHERE proposal='xforged1' AND verdict IN ('accept', 'decline')"
                              ).fetchone()
        assert {r[0] for r in cx.execute("SELECT kind FROM sync_refused WHERE state='new'")} == \
            {"ownership", "proposals", "decisions"}
        assert ownership.owner(cx) == anna.id


def test_an_owner_who_has_not_come_to_the_shared_folder_yet_has_not_left_it(loaded, tmp_path, monkeypatch):
    anna, ben = Person(tmp_path, "Anna", monkeypatch), Person(tmp_path, "Ben", monkeypatch)
    anna.ws = loaded
    with anna:
        z = tmp_path / "a.zip"
        bundle.export_project(anna.ws, z, scope="shared")
    shared = tmp_path / "team"
    shared.mkdir()
    with ben:
        ben.ws = bundle.import_project(z, tmp_path / "ben-project")
        folder.set_folder(ben.ws, str(shared))
        folder.sync_now(ben.ws)  # Ben is first in the folder; Anna has not chosen it yet
        with pytest.raises(ownership.NotAllowed):
            ownership.take_over(ben.ws)
        assert ownership.owner(ben.ws._conn()) == anna.id


def test_an_owner_whose_subfolder_this_copy_saw_and_that_is_gone_has_left(team, shared_dir):
    import shutil

    anna, ben, carol = team
    with ben:
        team_dir = shared_dir / folder.team_name(ben.ws)
    shutil.rmtree(team_dir / anna.id)
    with ben:
        assert ownership.owner_left(ben.ws, ben.ws._conn(), ownership.chain(ben.ws._conn()))


# ---- C. a broken or hostile sender ---------------------------------------------------------------------------
@pytest.fixture
def waiting(pair):
    """Anna and Ben in the folder after a round each; then Anna shares a new check: one bundle of hers waits for Ben."""
    anna, ben = pair
    _round(anna)
    _round(ben)
    with anna:
        anna.h = claimcheck.check_hypothesis(anna.ws, "Electrolysers create local jobs.", BaselineBackend(), "baseline",
                                             k=2)
        sharing.share(anna.ws, [{"kind": "check", "key": anna.h}])
    _round(anna)
    return anna, ben


def _count_opens(monkeypatch) -> dict[str, int]:
    """How often each member of a zip is unpacked (`ZipFile.open`, which `ZipFile.read` uses too)."""
    seen: dict[str, int] = {}
    real = zipfile.ZipFile.open

    def counted(self, name, *a, **k):
        n = name.filename if isinstance(name, zipfile.ZipInfo) else name
        seen[n] = seen.get(n, 0) + 1
        return real(self, name, *a, **k)

    monkeypatch.setattr(zipfile.ZipFile, "open", counted)
    return seen


def test_a_bundles_database_is_unpacked_once_per_round(waiting, monkeypatch):
    anna, ben = waiting
    opens = _count_opens(monkeypatch)
    monkeypatch.setattr(zipfile.ZipFile, "testzip", lambda self: pytest.fail("the whole zip was read once more"))
    out = _round(ben)
    assert [p["bundles"] for p in out["read"] if p["bundles"]]
    with ben:
        assert ben.ws.scalar("SELECT 1 FROM hypotheses WHERE hyp_id=?", (anna.h,))
    assert opens.get("rows.sqlite") == 1


def test_a_bundle_larger_than_enlens_reads_waits_with_a_message_and_changes_nothing(waiting, monkeypatch):
    anna, ben = waiting
    monkeypatch.setattr(folder, "_MAX_ROWS", 1024, raising=False)
    with ben:
        out = folder.sync_now(ben.ws)
        assert not ben.ws.scalar("SELECT 1 FROM hypotheses WHERE hyp_id=?", (anna.h,))
    got = [x for x in out["problems"] if x["kind"] == "too_large"]
    assert got and "larger than ENLENS reads" in got[0]["message"] and got[0]["person"]["id"] == anna.id
    monkeypatch.setattr(folder, "_MAX_ROWS", 4 * 1024 ** 3, raising=False)
    _round(ben)
    with ben:
        assert ben.ws.scalar("SELECT 1 FROM hypotheses WHERE hyp_id=?", (anna.h,))


def test_a_bundle_whose_description_is_too_large_is_not_read_into_memory(waiting, monkeypatch):
    anna, ben = waiting
    monkeypatch.setattr(folder, "_MAX_META", 16, raising=False)
    getattr(folder, "_META_SEEN", {}).clear()  # (what an earlier test read stays out of it)
    opens = _count_opens(monkeypatch)
    with ben:
        out = folder.sync_now(ben.ws)
    assert "too_large" in [x["kind"] for x in out["problems"]]
    assert not opens.get("bundle.json")


def test_a_reading_larger_than_enlens_reads_waits_with_a_message(pair, tmp_path, monkeypatch):
    anna, ben = pair
    _round(anna)
    _round(ben)
    add_doc(anna, tmp_path, "interview")
    _round(anna)
    monkeypatch.setattr(folder, "_MAX_READING", 16, raising=False)
    with ben:
        out = folder.sync_now(ben.ws)
    assert "too_large" in [x["kind"] for x in out["problems"]]


def test_the_team_tab_looks_at_a_waiting_bundle_without_unpacking_it(waiting, monkeypatch):
    anna, ben = waiting
    getattr(folder, "_META_SEEN", {}).clear()  # (what an earlier test read stays out of it)
    opens = _count_opens(monkeypatch)
    monkeypatch.setattr(zipfile.ZipFile, "testzip", lambda self: pytest.fail("the whole bundle was unpacked"))
    with ben:
        for _ in range(3):
            st = folder.status(ben.ws)
    assert [p["waiting"] for p in st["people"] if p["id"] == anna.id] == [1]
    assert not opens.get("rows.sqlite") and opens.get("bundle.json") == 1


def test_a_bundle_that_goes_while_it_is_brought_in_is_a_gap_not_an_unreachable_folder(waiting, monkeypatch):
    from enlens_claims.gui import poller

    anna, ben = waiting

    def gone(*a, **k):
        raise FileNotFoundError(2, "No such file or directory")

    monkeypatch.setattr(folder, "_apply_bundle", gone)
    with ben:
        out = folder.sync_now(ben.ws)
    assert [x["kind"] for x in out["problems"]] == ["gap"]
    assert not poller.offline(out)


def test_a_round_whose_only_problem_is_one_colleagues_file_is_not_offline():
    from enlens_claims.gui import poller

    one = {"problems": [{"kind": "unreachable", "person": {"id": "p1"}, "message": "", "seq": None}]}
    folder_gone = {"problems": [{"kind": "unreachable", "person": None, "message": "", "seq": None}]}
    assert not poller.offline(one)
    assert poller.offline(folder_gone) and poller.offline({"problems": folder_gone["problems"] + one["problems"]})


def _zip_of(ws, tmp: Path, name: str, extra: dict[str, bytes]) -> Path:
    f = tmp / f"{name}.zip"
    bundle.export_project(ws, f)
    out = tmp / f"{name}-changed.zip"
    with zipfile.ZipFile(f) as src, zipfile.ZipFile(out, "w") as dst:
        for i in src.infolist():
            if i.filename not in extra:
                dst.writestr(i, src.read(i))
        for n, data in extra.items():
            dst.writestr(n, data)
    return out


def test_a_project_from_a_zip_keeps_only_the_settings_enlens_knows(loaded, tmp_path):
    from enlens_claims.store import DEFAULT_CONFIG

    cfg = {"thresholds": "high", "models": {"verify": 5, "split": "claude-fable-5-1", "extract": "x" * 500},
           "passages": {"max_chars": -3, "min_chars": 200}, "ai_access_default": "local", "evil": {"a": 1},
           "shared_folder_keep_out": True}
    z = _zip_of(loaded, tmp_path, "cfg", {"config.json": json.dumps(cfg).encode()})
    ws = bundle.import_project(z, tmp_path / "imported")
    kept = json.loads(ws.config_path.read_text(encoding="utf-8"))
    assert "evil" not in kept
    assert ws.config["thresholds"] == DEFAULT_CONFIG["thresholds"]
    assert ws.config["models"]["verify"] == DEFAULT_CONFIG["models"]["verify"]
    assert ws.config["models"]["extract"] == DEFAULT_CONFIG["models"]["extract"]
    assert ws.config["models"]["split"] == "claude-fable-5-1"
    assert ws.config["passages"] == DEFAULT_CONFIG["passages"]
    assert ws.config["ai_access_default"] == "local" and ws.config["shared_folder_keep_out"] is True


def test_a_project_from_a_zip_keeps_a_colleagues_sensible_thresholds(loaded, tmp_path):
    cfg = {"thresholds": {"support_confidence": 0.7, "verify_top_k": 8, "screen_min_score": "a lot"},
           "passages": {"max_chars": 1500, "min_chars": 300}}
    z = _zip_of(loaded, tmp_path, "cfg2", {"config.json": json.dumps(cfg).encode()})
    ws = bundle.import_project(z, tmp_path / "imported2")
    assert ws.config["thresholds"]["support_confidence"] == 0.7 and ws.config["thresholds"]["verify_top_k"] == 8
    assert ws.config["thresholds"]["screen_min_score"] == 2.0
    assert ws.config["passages"] == {"max_chars": 1500, "min_chars": 300}


def test_a_project_from_a_zip_leaves_its_cache_and_backups_behind(loaded, tmp_path):
    z = _zip_of(loaded, tmp_path, "cache", {"cache/terms.bin": b"x" * 1000, "backups/before-bringing-in.sqlite": b"y"})
    ws = bundle.import_project(z, tmp_path / "imported3")
    assert not (Path(ws.root) / "cache" / "terms.bin").exists()
    assert not (Path(ws.root) / "backups" / "before-bringing-in.sqlite").exists()


def test_codebook_events_at_the_same_moment_are_ordered_alike_in_every_copy():
    from enlens_claims.sync.codebook_merge import _event_order

    mine = [{"id": "b2", "at": "2026-11-12T10:00:00", "seq": 1, "op": "rename"}]
    theirs = [{"id": "a1", "at": "2026-11-12T10:00:00", "seq": 1, "op": "merge"},
              {"id": "c3", "at": "2026-11-12T10:00:00", "seq": "not a number", "op": "unmerge"}]
    assert [e["id"] for e in sorted(mine + theirs, key=_event_order)] == \
        [e["id"] for e in sorted(theirs + mine, key=_event_order)]


def test_choosing_the_same_shared_folder_again_keeps_what_this_copy_wrote_and_read(pair, shared_dir):
    anna, ben = pair
    for p in (anna, ben, anna, ben):
        _round(p)
    with ben:
        read_before = ben.ws.query("SELECT person_id, seq FROM sync_folder_read")
        folder.clear_folder(ben.ws)
        folder.set_folder(ben.ws, str(shared_dir))
        out = folder.sync_now(ben.ws)
        assert not out["problems"]
        assert [tuple(r) for r in ben.ws.query("SELECT person_id, seq FROM sync_folder_read")] == \
            [tuple(r) for r in read_before]
        assert not (out["wrote"] or {}).get("snapshot")


def test_two_backups_at_once_each_have_their_own_temporary_file(loaded):
    errors: list[BaseException] = []
    go = threading.Barrier(6)

    def one():
        try:
            go.wait()
            for _ in range(5):
                sync._backup(loaded)
        except BaseException as e:  # noqa: BLE001
            errors.append(e)

    ts = [threading.Thread(target=one) for _ in range(6)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert not errors, errors
    assert (Path(loaded.root) / "backups" / "before-bringing-in.sqlite").is_file()
    assert not list((Path(loaded.root) / "backups").glob("*.part"))


def test_a_round_makes_one_backup_however_many_colleagues_it_brings_in(trio, shared_dir, monkeypatch):
    anna, ben, carol = trio
    with carol:
        folder.set_folder(carol.ws, str(shared_dir))
    for p in (anna, ben, carol):
        _round(p)
    for p, text in ((anna, "Electrolysers create local jobs."), (ben, "Desalination is cheap.")):
        with p:
            h = claimcheck.check_hypothesis(p.ws, text, BaselineBackend(), "baseline", k=2)
            sharing.share(p.ws, [{"kind": "check", "key": h}])
        _round(p)
    made = []
    real = sync._backup
    monkeypatch.setattr(sync, "_backup", lambda ws: made.append(1) or real(ws))
    out = _round(carol)
    assert len([p for p in out["read"] if p["report"]]) == 2
    assert len(made) == 1


# ---- D. the cost of a round ------------------------------------------------------------------------------------
def test_a_round_finds_each_reading_in_one_listing_of_the_folder(pair, tmp_path, monkeypatch):
    anna, ben = pair
    _round(anna)
    _round(ben)
    for key in ("interview", "jobs", "grid"):
        add_doc(anna, tmp_path, key)
    _round(anna)
    looked = []
    real = folder._find
    monkeypatch.setattr(folder, "_find", lambda *a: looked.append(a) or real(*a))
    _round(ben)
    with ben:
        assert ben.ws.scalar("SELECT COUNT(*) FROM documents") >= 3
    assert not looked


def test_an_original_that_changed_is_not_read_whole_again_every_round(pair, monkeypatch):
    from enlens_claims import ingest, sources

    anna, ben = pair
    with ben:  # (Ben's originals came in Anna's zip: they are in his project's folder)
        doc = ben.ws.scalar("SELECT doc_id FROM documents ORDER BY doc_id LIMIT 1")
        info = sources.original_file(ben.ws, doc, verify=False)
    assert info["inside"]
    f = Path(info["path"]).resolve()
    f.write_bytes(f.read_bytes() + b"\nchanged since")
    hashed = []
    real = ingest._sha1
    monkeypatch.setattr(ingest, "_sha1", lambda p: hashed.append(Path(p).resolve()) or real(p))
    _round(ben)
    _round(ben)
    assert hashed.count(f) == 1


def test_a_round_does_not_hold_the_projects_write_lock_while_it_works_in_the_folder(pair, monkeypatch):
    anna, ben = pair
    _round(anna)
    locked = []

    def probe(ws):
        cx = sqlite3.connect(ws.db_path, timeout=0)
        try:
            cx.execute("BEGIN IMMEDIATE")
            cx.execute("ROLLBACK")
        except sqlite3.OperationalError:
            locked.append(True)
        finally:
            cx.close()

    real_mend = folder._mend_readings

    def mend(*a, **k):
        probe(anna.ws)
        return real_mend(*a, **k)

    monkeypatch.setattr(folder, "_mend_readings", mend)
    real_begin = folder._begin_again

    def begin(*a, **k):
        probe(anna.ws)
        return real_begin(*a, **k)

    monkeypatch.setattr(folder, "_begin_again", begin)
    with anna:
        h = claimcheck.check_hypothesis(anna.ws, "Electrolysers create local jobs.", BaselineBackend(), "baseline", k=2)
        sharing.share(anna.ws, [{"kind": "check", "key": h}])
    _round(anna)
    with anna:
        sharing.unshare(anna.ws, [{"kind": "check", "key": h}])  # a new start: its bundles go from the folder
    _round(anna)
    assert not locked


# ---- mut-merge, batch 1 ------------------------------------------------------------------------------------------
def _shared_check_held_by_carol(anna: Person, ben: Person, tmp_path: Path, monkeypatch) -> tuple[str, Person]:
    """Anna shares a new check that Ben's copy has never held; Carol's copy holds it (from Anna's zip)."""
    carol = Person(tmp_path, "Carol", monkeypatch)
    with anna:
        h = claimcheck.check_hypothesis(anna.ws, "Electrolysers create local jobs.", BaselineBackend(), "baseline", k=2)
        sharing.share(anna.ws, [{"kind": "check", "key": h}])
    with carol:
        carol.ws = bundle.import_project(anna.send(), tmp_path / "carol-project")
    return h, carol


def test_a_withdrawal_by_the_owner_that_a_colleague_passes_on_still_keeps_the_check_out(
        anna_and_ben, tmp_path, monkeypatch):  # noqa: F811
    anna, ben = anna_and_ben
    h, carol = _shared_check_held_by_carol(anna, ben, tmp_path, monkeypatch)
    with anna:
        sharing.unshare(anna.ws, [{"kind": "check", "key": h}])
    carol.bring_in(anna.send())  # Carol holds the check and Anna's mark that she took it back
    with carol:
        assert sharing.state(carol.ws._conn(), "check", h)["state"] == "withdrawn"
    rep = ben.bring_in(carol.send())
    with ben:
        assert not ben.ws.scalar("SELECT 1 FROM hypotheses WHERE hyp_id=?", (h,))
    assert rep["shares"]["withheld"] == ["Electrolysers create local jobs."]


def _budget(p: Person, doc: str) -> int | None:
    with p:
        return p.ws.scalar("SELECT ai_budget FROM documents WHERE doc_id=?", (doc,))


@pytest.mark.parametrize("mine, theirs, now", [(None, 20, 20), (30, 20, 20), (10, 20, 10), (20, None, 20)])
def test_the_smaller_share_of_a_shared_document_that_claude_may_read_wins(anna_and_ben, mine, theirs, now):  # noqa: F811
    anna, ben = anna_and_ben
    with anna:
        doc = anna.ws.scalar("SELECT doc_id FROM documents ORDER BY doc_id LIMIT 1")
    for p, cap in ((anna, mine), (ben, theirs)):
        with p, p.ws.connect() as cx:
            cx.execute("UPDATE documents SET ai_budget=? WHERE doc_id=?", (cap, doc))
    anna.bring_in(ben.send())
    assert _budget(anna, doc) == now
    assert _budget(ben, doc) == theirs  # Ben's own copy is not touched by what he sent


# ---- M1: work that must not be lost in a merge ------------------------------------------------------------------
def test_the_rows_of_an_add_on_table_come_in_once_whether_or_not_it_has_a_primary_key(anna_and_ben):  # noqa: F811
    anna, ben = anna_and_ben
    tables = {"zz_addon_keyed": "k TEXT PRIMARY KEY, v TEXT", "zz_addon_plain": "k TEXT, v TEXT"}  # (sorted last)
    own = {anna: [("a1", "from Anna"), ("a2", "also Anna"), ("same", "Anna's word")],
           ben: [("b1", "Ben's own"), ("same", "Ben's word")]}
    for p, mine in own.items():
        with p, p.ws.connect() as cx:
            for t, cols in tables.items():
                cx.execute(f"CREATE TABLE {t}({cols})")
                cx.executemany(f"INSERT INTO {t} VALUES (?,?)", mine)

    for p in (anna, ben):  # (and a table with no key of which Anna has one row)
        with p, p.ws.connect() as cx:
            cx.execute("CREATE TABLE zz_addon_one(k TEXT, v TEXT)")
    with anna, anna.ws.connect() as cx:
        cx.execute("INSERT INTO zz_addon_one VALUES ('only', 'row')")
    for p in (anna, ben):  # a table that numbers its rows: Anna used up more numbers than Ben has
        with p, p.ws.connect() as cx:
            cx.execute("CREATE TABLE aa_addon_counter(id INTEGER PRIMARY KEY AUTOINCREMENT, v TEXT)")
    with anna, anna.ws.connect() as cx:
        cx.executemany("INSERT INTO aa_addon_counter(v) VALUES (?)", [("one",), ("two",), ("three",), ("four",)])
        cx.execute("DELETE FROM aa_addon_counter WHERE id > 2")
        pid, doc = cx.execute("SELECT passage_id, doc_id FROM passages ORDER BY passage_id LIMIT 1").fetchone()
        cx.execute("INSERT INTO verifications(ver_id, subject_kind, subject_id, passage_id, doc_id, verdict) "
                   "VALUES ('vsdg1', 'vca_claim', 'vc9', ?, ?, 'supports')", (pid, doc))  # the SDG pack's, of a claim

    for p in (anna, ben):  # SQLite's own statistics tables (`sqlite_stat1`) are no add-on's: each copy has its own
        with p, p.ws.connect() as cx:
            cx.execute("ANALYZE")

    def stats(p: Person) -> list[tuple]:
        with p:
            return sorted(tuple(r) for r in p.ws.query("SELECT * FROM sqlite_stat1"))

    def rows(p: Person, table: str) -> list[tuple]:
        with p:
            return sorted(tuple(r) for r in p.ws.query(f"SELECT k, v FROM {table}"))

    def sequences(p: Person) -> list[str]:  # (the counters of the tables that number their rows are no add-on's rows)
        with p:
            return sorted(r[0] for r in p.ws.query("SELECT name FROM sqlite_sequence"))

    assert stats(anna) != stats(ben)
    ben_stats = stats(ben)
    first = ben.bring_in(anna.send())
    assert stats(ben) == ben_stats
    assert first["other_rows"] == 9  # (a keyed table keeps Ben's own row of a key both have; the other keeps both)
    keyed = [("a1", "from Anna"), ("a2", "also Anna"), ("b1", "Ben's own"), ("same", "Ben's word")]
    plain = sorted(keyed + [("same", "Anna's word")])
    assert (rows(ben, "zz_addon_keyed"), rows(ben, "zz_addon_plain")) == (keyed, plain)
    assert rows(ben, "zz_addon_one") == [("only", "row")]
    with ben:
        assert ben.ws.scalar("SELECT COUNT(*) FROM verifications WHERE ver_id='vsdg1'") == 1
    again = ben.bring_in(anna.send())  # sent again: nothing is added twice
    assert not again["other_rows"]
    assert (rows(ben, "zz_addon_keyed"), rows(ben, "zz_addon_plain")) == (keyed, plain)
    anna.bring_in(ben.send())  # Ben's rows reach Anna once, and hers stay
    assert rows(anna, "zz_addon_keyed") == sorted(keyed[:3] + [("same", "Anna's word")])
    assert rows(anna, "zz_addon_plain") == plain
    assert sequences(ben) == sorted(set(sequences(ben)))  # one counter for each table, as before


def test_a_colleagues_row_of_an_add_on_table_with_a_unique_column_and_no_primary_key_does_not_stop_the_merge(
        anna_and_ben):  # noqa: F811
    anna, ben = anna_and_ben
    for p, mine in ((anna, [("a1", "from Anna"), ("same", "Anna's word")]), (ben, [("same", "Ben's word")])):
        with p, p.ws.connect() as cx:
            cx.execute("CREATE TABLE zz_addon_unique(k TEXT UNIQUE, v TEXT)")
            cx.executemany("INSERT INTO zz_addon_unique VALUES (?,?)", mine)
    with ben:  # (Ben has a document of his own too, to see that the merge goes on after the table)
        doc = ben.ws.scalar("SELECT doc_id FROM documents ORDER BY doc_id LIMIT 1")

    def rows(p: Person) -> list[tuple]:
        with p:
            return sorted(tuple(r) for r in p.ws.query("SELECT k, v FROM zz_addon_unique"))

    first = ben.bring_in(anna.send())  # the key "same" is in both copies, with another word: Ben's stays, a1 comes
    assert rows(ben) == [("a1", "from Anna"), ("same", "Ben's word")]
    assert first["other_rows"] == 1
    with ben:
        assert ben.ws.scalar("SELECT COUNT(*) FROM documents WHERE doc_id=?", (doc,)) == 1
    assert not ben.bring_in(anna.send())["other_rows"]  # sent again: nothing is added twice
    anna.bring_in(ben.send())  # and Ben's word does not replace Anna's
    assert rows(anna) == [("a1", "from Anna"), ("same", "Anna's word")]


def _without_tasks(p: Person, hid: str) -> list[str]:
    """The check's excerpts as they stand once the tasks that made them are gone (cleared by hand, or from a project
    of an older ENLENS): their ids."""
    with p, p.ws.connect() as cx:
        cx.execute("DELETE FROM results WHERE task_id IN (SELECT task_id FROM tasks WHERE task_id LIKE '%' || "
                   "(SELECT claim_id FROM user_claims WHERE hyp_id=?) || '%')", (hid,))
        cx.execute("DELETE FROM tasks WHERE task_id LIKE '%' || (SELECT claim_id FROM user_claims WHERE hyp_id=?) || '%'",
                   (hid,))
        return sorted(r[0] for r in cx.execute("SELECT ver_id FROM verifications WHERE subject_id IN "
                                               "(SELECT claim_id FROM user_claims WHERE hyp_id=?)", (hid,)))


def test_a_check_whose_excerpts_lost_their_tasks_still_comes_in_with_each_excerpt(anna_and_ben):  # noqa: F811
    anna, ben = anna_and_ben
    with anna:
        h2 = claimcheck.check_hypothesis(anna.ws, "Electrolysers create local jobs.", BaselineBackend(), "baseline", k=3)
    ids = _without_tasks(anna, h2)
    assert len(ids) >= 2
    with anna:
        assert not anna.ws.scalar("SELECT COUNT(*) FROM tasks WHERE task_id LIKE ?", (f"%{_claim_of(anna, h2)}%",))
    assert ben.bring_in(anna.send())["checks"]["new"] == 1
    with ben:
        assert sorted(r[0] for r in ben.ws.query("SELECT ver_id FROM verifications WHERE subject_id=?",
                                                 (_claim_of(ben, h2),))) == ids


def _claim_of(p: Person, hid: str) -> str:
    with p:
        return p.ws.scalar("SELECT claim_id FROM user_claims WHERE hyp_id=?", (hid,))


def test_the_excerpts_of_a_check_without_tasks_that_comes_in_beside_yours_are_named_for_the_copy(anna_and_ben):  # noqa: F811
    anna, ben = anna_and_ben
    ids = _without_tasks(anna, anna.hid)
    assert len(ids) >= 2
    for p, note in ((anna, "Anna's note"), (ben, "Ben's note")):
        with p:
            claimcheck.set_note(p.ws, anna.hid, note)
    rep = ben.bring_in(anna.send())
    (clash,) = rep["checks"]["clash"]
    copy = _claim_of(ben, clash["hyp_id"])
    with ben:
        got = sorted(r[0] for r in ben.ws.query("SELECT ver_id FROM verifications WHERE subject_id=?", (copy,)))
    from enlens_claims.sync.common import _sha

    # (each named by the original's id and the copy's claim, so it is the same in every copy that makes the copy)
    assert got == sorted(f"{i}-{_sha(copy)[:6]}" for i in ids)
    assert len(set(got)) == len(ids)


def test_a_finished_labelling_task_with_its_result_and_a_documents_reference_chains_come_in(anna_and_ben):  # noqa: F811
    anna, ben = anna_and_ben
    with anna:
        pid, doc = anna.ws.scalar("SELECT passage_id || '|' || doc_id FROM passages ORDER BY passage_id LIMIT 1").split("|")
        tid = f"label:sdg:{pid}"
        with anna.ws.connect() as cx:
            cx.execute("INSERT INTO tasks(task_id, kind, model, payload_json, status, attempts) VALUES (?,?,?,?,?,?)",
                       (tid, "label", "stand-in", json.dumps({"passages": []}), "done", 1))
            cx.execute("INSERT INTO results(task_id, attempt, kind, model, raw_json, valid, received_at) "
                       "VALUES (?,?,?,?,?,?,?)", (tid, 1, "label", "stand-in", "[]", 1, "2026-11-06T10:00:00+00:00"))
            cx.execute("INSERT INTO mentions(doc_id, chain_id, start, end, text, is_named, source, model, passage_id, "
                       "window) VALUES (?,?,?,?,?,?,?,?,?,?)", (doc, 1, 0, 5, "the plant", 0, "model", "stand-in", pid, "w"))
    ben.bring_in(anna.send())
    with ben:
        assert ben.ws.scalar("SELECT status FROM tasks WHERE task_id=?", (tid,)) == "done"
        assert ben.ws.scalar("SELECT raw_json FROM results WHERE task_id=? AND attempt=1", (tid,)) == "[]"
        assert ben.ws.scalar("SELECT text FROM mentions WHERE doc_id=?", (doc,)) == "the plant"
    again = ben.bring_in(anna.send())  # and once
    with ben:
        assert ben.ws.scalar("SELECT COUNT(*) FROM results WHERE task_id=?", (tid,)) == 1
        assert ben.ws.scalar("SELECT COUNT(*) FROM mentions WHERE doc_id=?", (doc,)) == 1
    assert again["lines"]


def test_with_a_codebook_made_under_the_same_name_here_a_colleagues_labels_and_label_tasks_follow_their_copy(
        anna_and_ben):  # noqa: F811
    from enlens_claims import codebooks, profile, teamcodebooks

    anna, ben = anna_and_ben
    with anna:
        teamcodebooks.set_share(anna.ws, False)
    for p, code in ((anna, "Y"), (ben, "Z")):
        with p:
            codebooks.create(p.ws, "ours", "Ours", "project", "csv", {"csv": f"code,description\n{code},{p.name}'s\n"})
    with anna:
        pid, doc = anna.ws.scalar("SELECT passage_id || '|' || doc_id FROM passages ORDER BY passage_id LIMIT 1").split("|")
    with ben:
        pid2, doc2 = ben.ws.scalar("SELECT passage_id || '|' || doc_id FROM passages ORDER BY passage_id DESC LIMIT 1"
                                   ).split("|")
    assert doc != doc2

    def label(p: Person, passage: str, d: str, code: str) -> str:
        lid = profile.label_id("ours", passage, code, "model")
        with p, p.ws.connect() as cx:
            cx.execute("INSERT INTO labels(label_id, passage_id, doc_id, framework, code, relevance, source, model) "
                       "VALUES (?,?,?,?,?,?,?,?)", (lid, passage, d, "ours", code, "high", "model", "stand-in"))
            cx.execute("INSERT INTO tasks(task_id, kind, model, payload_json, status, attempts) VALUES (?,?,?,?,?,?)",
                       (f"label:ours:{passage}", "label", "stand-in", "{}", "done", 1))
            cx.execute("INSERT INTO results(task_id, attempt, kind, model, raw_json, valid, received_at) "
                       "VALUES (?,?,?,?,?,?,?)", (f"label:ours:{passage}", 1, "label", "stand-in", "[]", 1,
                                                  "2026-11-06T10:00:00+00:00"))
        return lid

    label(anna, pid, doc, "Y")
    label(ben, pid2, doc2, "Z")
    with anna:
        profile.add_label(anna.ws, "sdg", pid, "16.5")  # a label of a codebook that is no clash: keeps its name
    rep = ben.bring_in(anna.send())
    (clash,) = rep["codebooks"]["clash"]
    other = clash["name"]
    assert other != "ours"
    with ben:
        labels = {(r[0], r[1], r[2]) for r in ben.ws.query("SELECT framework, code, passage_id FROM labels")}
        assert ("ours", "Z", pid2) in labels  # Ben's own stay with his codebook
        assert (other, "Y", pid) in labels and ("ours", "Y", pid) not in labels  # Anna's go with her copy of it
        assert ("sdg", "16.5", pid) in labels
        assert {r[0] for r in ben.ws.query("SELECT task_id FROM tasks WHERE task_id LIKE 'label:%'")} == \
            {f"label:ours:{pid2}", f"label:{other}:{pid}"}
        assert ben.ws.scalar("SELECT COUNT(*) FROM results WHERE task_id=?", (f"label:{other}:{pid}",)) == 1


# ---- M4: who made what, and the roles ------------------------------------------------------------------------------
@pytest.mark.parametrize("sender_format", [4, 3])
def test_a_document_that_comes_in_is_noted_as_the_senders_whatever_format_their_file_has(
        anna_and_ben, tmp_path, monkeypatch, sender_format):  # noqa: F811
    from enlens_claims.sync import formats

    anna, ben = anna_and_ben
    doc = add_doc(anna, tmp_path, "interview")
    with monkeypatch.context() as m:
        m.setattr(formats, "FORMAT", sender_format)  # the format Anna's copy writes
        f = anna.send()
    assert sync.peek(f)["sync_format"] == sender_format
    ben.bring_in(f)
    with ben:
        assert ben.ws.scalar("SELECT came_from FROM canon_seen WHERE doc=?", (doc,)) == anna.id  # not Ben's addition
        assert not ben.ws.scalar("SELECT 1 FROM canon_seen WHERE doc=? AND came_from=?", (doc, ben.id))


def test_a_role_row_in_this_persons_name_that_this_copy_never_made_is_refused_not_a_crash(
        team, tmp_path):  # noqa: F811
    _anna, ben, carol = team
    forged = _forged(carol, tmp_path,
                     (("INSERT INTO roles(person, by, owner_seq, n, role, at) VALUES (?, ?, 1, 7, 'member', "
                       "'2030-01-01T00:00:00+00:00')"), (carol.id, ben.id)))
    rep = ben.bring_in(forged)  # the merge goes through
    assert rep["lines"] is not None
    with ben:
        assert not ben.ws.scalar("SELECT 1 FROM roles WHERE person=? AND by=? AND n=7", (carol.id, ben.id))
        assert [tuple(r) for r in ben.ws.query("SELECT kind, via FROM sync_refused WHERE kind='roles'")] == \
            [("roles", carol.id)]


def test_rows_of_the_documents_with_a_number_missing_or_far_too_high_are_left_out_and_the_others_in_the_file_come(
        team, tmp_path):  # noqa: F811
    anna, ben, carol = team
    doc = add_doc(anna, tmp_path, "interview")
    rounds(anna, ben, carol)
    template = _canon_row(carol, doc)
    with ben:
        top = ben.ws.scalar("SELECT MAX(MAX(n), MAX(state_n), MAX(read_n), MAX(ai_n), MAX(blocks_n)) FROM canon")
    cols = list(template)
    forged = []
    for i, n in enumerate((None, top + ownership_step(), top + ownership_step() + 1)):
        row = {**template, "doc": f"dforged{i}", "by": carol.id, "n": n}
        forged.append((f"INSERT INTO canon(rowid, {','.join(cols)}) VALUES (?, {','.join('?' * len(cols))})",
                       (i - 10, *(row[c] for c in cols))))  # (first in the file, in this order)
    ben.bring_in(_forged(carol, tmp_path, *forged))
    with ben:
        held = {r[0]: r[1] for r in ben.ws.query("SELECT doc, n FROM canon WHERE doc LIKE 'dforged%'")}
    assert held == {"dforged1": top + ownership_step()}  # no number: no row; one past the step: none; at the step: taken


def ownership_step() -> int:
    from enlens_claims.sync.owner_merge import STEP

    return STEP


def test_two_forged_judgements_in_this_persons_name_after_one_that_agrees_are_both_refused(anna_and_ben, tmp_path):  # noqa: F811
    anna, ben = anna_and_ben
    with ben:
        cid = _claim_of(ben, anna.hid)
        passages = [r[0] for r in ben.ws.query("SELECT passage_id FROM verifications WHERE subject_id=? ORDER BY ver_id",
                                               (cid,))]
        assert len(passages) >= 3
        claimcheck.set_judgement(ben.ws, cid, passages[0], "supports", "Ben agrees")
    insert = ("INSERT INTO judgements(claim_id, passage_id, person_id, verdict, note, at) VALUES (?,?,?,?,?,?)")
    rows = [(insert, (cid, passages[0], ben.id, "supports", "Ben agrees", "2026-11-06T10:00:00+00:00")),  # as Ben's own
            (insert, (cid, passages[1], ben.id, "refutes", "forged", "2026-11-06T10:00:01+00:00")),
            (insert, (cid, passages[2], ben.id, "refutes", "forged", "2026-11-06T10:00:02+00:00"))]
    ben.bring_in(_forged(anna, tmp_path, *rows))
    with ben:
        refused = sorted(r[0] for r in ben.ws.query("SELECT key FROM sync_refused WHERE kind='judgement'"))
        assert refused == sorted(f"{cid}|{p}" for p in passages[1:3])
        assert not ben.ws.scalar("SELECT 1 FROM judgements WHERE person_id=? AND note='forged'", (ben.id,))


# ---- M6: a file that is odd in one place is merged in the rest ---------------------------------------------------------
def _rezipped(f: Path, out: Path, meta=None) -> Path:
    """`f` with its description (bundle.json) changed by `meta(dict)`: any zip tool does this."""
    with zipfile.ZipFile(f) as zf, zipfile.ZipFile(out, "w") as zo:
        for info in zf.infolist():
            data = zf.read(info.filename)
            if info.filename == "bundle.json" and meta:
                d = json.loads(data)
                meta(d)
                data = json.dumps(d).encode()
            zo.writestr(info, data)
    return out


def test_a_document_with_an_id_that_is_no_id_does_not_keep_the_good_one_after_it_out(anna_and_ben, tmp_path):  # noqa: F811
    anna, ben = anna_and_ben
    doc = add_doc(anna, tmp_path, "interview")
    bad = "../escape"  # sorts before every real id
    forged = _forged(anna, tmp_path, (("INSERT INTO documents(doc_id, path, title, text, text_fp, sha1) VALUES "
                                       "(?, 'x.txt', 'Not an id', 'words', 'fp', 'sha')"), (bad,)))
    rep = ben.bring_in(forged)
    with ben:
        assert ben.ws.scalar("SELECT 1 FROM documents WHERE doc_id=?", (doc,))  # the good one comes
        assert not ben.ws.scalar("SELECT 1 FROM documents WHERE doc_id=?", (bad,))
    assert rep["documents"]["new"]


def test_a_file_that_says_it_was_sent_at_a_number_is_merged_as_one_that_does_not_say(anna_and_ben, tmp_path):  # noqa: F811
    anna, ben = anna_and_ben
    with anna:
        claimcheck.set_note(anna.ws, anna.hid, "Anna's note")
    odd = _rezipped(anna.send(), tmp_path / "sent-at-5.zip", lambda d: d.update(sent_at=5))
    rep = ben.bring_in(odd)
    assert rep["checks"]["updated"] == 1 or rep["checks"]["clash"]
    with ben:
        assert ben.ws.scalar("SELECT note FROM hypotheses WHERE hyp_id=?", (anna.hid,)) == "Anna's note"


def test_a_record_of_what_was_met_whose_fingerprint_is_not_text_stops_nothing(anna_and_ben, tmp_path):  # noqa: F811
    anna, ben = anna_and_ben
    with anna:
        claimcheck.set_note(anna.ws, anna.hid, "Anna's note")
    forged = _forged(anna, tmp_path, ("INSERT INTO sync_seen(kind, key, fp) VALUES ('check', ?, ?)",
                                      (anna.hid, b"\x00\xff")),
                     ("INSERT INTO sync_seen(kind, key, fp) VALUES ('check', ?, NULL)", ("hother",)))
    ben.bring_in(forged)
    with ben:
        assert ben.ws.scalar("SELECT note FROM hypotheses WHERE hyp_id=?", (anna.hid,)) == "Anna's note"


@pytest.mark.parametrize("person", [None, ""])
def test_a_review_without_a_person_from_before_0_14_comes_in_as_the_senders(anna_and_ben, tmp_path, person):  # noqa: F811
    anna, ben = anna_and_ben
    forged = _forged(anna, tmp_path, (("INSERT INTO reviews(item_kind, item_id, field, decision, person_id, "
                                       "decided_at) VALUES ('label', 'lold', 'code', 'accept', ?, "
                                       "'2026-01-01T10:00:00+00:00')"), (person,)))
    ben.bring_in(forged)
    with ben:
        assert [r[0] for r in ben.ws.query("SELECT person_id FROM reviews WHERE item_id='lold'")] == [anna.id]


def test_a_judgement_on_an_excerpt_that_no_version_of_the_check_holds_stops_nothing(anna_and_ben, tmp_path):  # noqa: F811
    anna, ben = anna_and_ben
    cid = _claim_of(ben, anna.hid)
    with anna:
        claimcheck.set_note(anna.ws, anna.hid, "Anna's note")
    forged = _forged(anna, tmp_path, (("INSERT INTO judgements(claim_id, passage_id, person_id, verdict, note, at) "
                                       "VALUES (?, 'dnone:0001', ?, 'supports', NULL, '2026-11-06T10:00:00+00:00')"),
                                      (cid, "p0123456789ab")))
    ben.bring_in(forged)
    with ben:
        assert ben.ws.scalar("SELECT note FROM hypotheses WHERE hyp_id=?", (anna.hid,)) == "Anna's note"  # still merged


def test_a_judgement_in_this_persons_name_with_a_time_that_has_no_zone_is_judged_by_the_second(anna_and_ben, tmp_path):  # noqa: F811
    anna, ben = anna_and_ben
    with anna:
        claimcheck.set_note(anna.ws, anna.hid, "Anna's note")
    with ben:
        claimcheck.set_note(ben.ws, anna.hid, "Ben's note")
    (clash,) = ben.bring_in(anna.send())["checks"]["clash"]  # Ben holds Anna's version beside his
    with ben:
        claimcheck.delete_hypothesis(ben.ws, clash["hyp_id"])  # and removes that copy (a note in his name, now)
    cid = _claim_of(ben, anna.hid)
    with ben:
        pid = ben.ws.scalar("SELECT passage_id FROM verifications WHERE subject_id=? ORDER BY ver_id LIMIT 1", (cid,))
    with anna:
        claimcheck.set_note(anna.ws, anna.hid, "Anna's later note")  # so her version comes in again
    naive = _forged(anna, tmp_path, (("INSERT INTO judgements(claim_id, passage_id, person_id, verdict, note, at) "
                                      "VALUES (?, ?, ?, 'refutes', NULL, '2020-01-01T10:00:00')"), (cid, pid, ben.id)))
    ben.bring_in(naive)  # an old row (before the removal), in Ben's name: not taken, and said nothing of
    with ben:
        assert not ben.ws.scalar("SELECT 1 FROM judgements WHERE person_id=? AND verdict='refutes'", (ben.id,))
        assert not ben.ws.scalar("SELECT 1 FROM sync_refused WHERE kind='judgement'")
