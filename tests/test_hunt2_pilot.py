"""Hunt phase 2, the pilot (tests/test_pilot_journey.py): what the state machine found, as plain tests.

Each test asserts what a person should see. The ones that failed on the code as it was are fixed; a test marked
`xfail(strict=True, reason="FOUND-n: ...")` is a fault the machine found that is not fixed here (the strict mark makes
the fix show up as a failure to remove the mark)."""
import json
import zipfile
import xml.etree.ElementTree as ET

import pytest

from enlens_claims import claimcheck, ingest, qdpx

NS = {"q": qdpx.NS}
FILL = " The survey team walked the coast every morning and wrote down what they saw in plain words."


class _Reader:
    """Stands in for Claude: it reads one sentence of each topic and quotes it."""
    name = "anthropic"

    def complete(self, kind, system, user, model, payload=None):
        if kind not in ("check", "reread"):
            return json.dumps({"terms": []})
        topic = "kelp" if "kelp" in payload["claim"].lower() else "gull"
        evidence = [{"passage": i, "verdict": "supports", "confidence": 0.9, "quote": f"{topic} numbers rose clearly"}
                    for i, p in enumerate(payload["passages"], 1) if f"{topic} numbers rose clearly" in p["text"]]
        return json.dumps({"evidence": evidence, "rationale": "stand-in"})


def _split_check_in(ws, tmp_path):
    folder = tmp_path / "docs"
    folder.mkdir()
    (folder / "bay.txt").write_text("Notes from the bay side\n\nkelp numbers rose clearly. gull numbers rose clearly."
                                    + FILL * 2, encoding="utf-8")
    plan = ingest.adding_access(ws, "cloud")
    ingest.ingest(ws, [folder], ai_access=plan["ai_access"], set_default=plan["set_default"])
    parts = ["Kelp numbers rose clearly in the bay.", "Gull numbers rose clearly in the bay."]
    return claimcheck.check_hypothesis(ws, " ".join(parts), _Reader(), "stand-in", k=15, per_doc=5, expand=False,
                                       parts=parts, terms=[[], []])


def _selection_lines(path) -> list[str]:
    root = ET.fromstring(zipfile.ZipFile(path).read("project.qde"))
    return [sel.find("q:Description", NS).text.splitlines() for sel in root.iter(f"{{{qdpx.NS}}}PlainTextSelection")
            if sel.find("q:Coding", NS) is not None and sel.find("q:Description", NS) is not None]


def test_the_qdpx_numbers_the_parts_of_a_split_hypothesis_as_the_result_page_does(ws, tmp_path):
    """A hypothesis checked in two parts: the page, the CSV and the Excel file call them part 1 and part 2 of 2. The
    `.qdpx` called them "Part 2 of 2" and "Part 3 of 2" (it numbered from one more than they are)."""
    hid = _split_check_in(ws, tmp_path)
    out = tmp_path / "project.qdpx"
    qdpx.export_project(ws, out)
    labels = sorted(lines[1] for lines in _selection_lines(out) if len(lines) > 1 and lines[1].startswith("Part "))
    assert [x.split(":")[0] for x in labels] == ["Part 1 of 2", "Part 2 of 2"], labels
    assert [p["part"] for p in claimcheck.hypothesis_result(ws, hid)["parts"]] == [1, 2]


def test_the_machine_program_that_found_it_passes_now():
    """The program Hypothesis printed for the same fault (a split hypothesis with an excerpt in each part, then the
    views compared), pasted as it was."""
    from test_pilot_journey import PilotJourney

    state = PilotJourney()
    try:
        state.corpus(stances=('for', 'for', 'for'), first_docs=[('𝔘nicode field notes', (('kelp', '𝔘 ', True, False, 0),), 'txt-lf'),
                     ('𝔘nicode field notes', (('kelp', '𝔘 ', True, False, 0),), 'txt-lf')], via='server', refusal_via='server',
                     verdict='supports', place='first', mark=False)
        state.inv1_page_matches_model()
        state.inv2_list_matches_page()
        state.inv3_connector_list()
        state.inv4_other_views()
    finally:
        state.teardown()


# ---------------------------------------------------------------------------------------------
# a document added in the same second as a check (store.now keeps whole seconds)
# ---------------------------------------------------------------------------------------------
def _one_second(monkeypatch):
    """Every time the project writes down is the same second."""
    import datetime as dt

    from enlens_claims import store

    real = dt.datetime

    class _Fixed(real):
        @classmethod
        def now(cls, tz=None):
            return real(2026, 11, 26, 9, 0, 0, 123456, tzinfo=tz)

    monkeypatch.setattr(store, "_dt", type("_dt", (), {"datetime": _Fixed, "timezone": dt.timezone}))


def _kelp_doc(ws, tmp_path, name):
    folder = tmp_path / name
    folder.mkdir()
    (folder / f"{name}.txt").write_text(f"Notes {name}\n\nkelp numbers rose clearly. gull numbers rose clearly." + FILL * 2,
                                        encoding="utf-8")
    ingest.ingest(ws, [folder], ai_access="cloud")


def _check_kelp(ws):
    return claimcheck.check_hypothesis(ws, "Kelp numbers rose clearly in the bay.", _Reader(), "stand-in", k=15,
                                       per_doc=5, expand=False, parts=["Kelp numbers rose clearly in the bay."],
                                       terms=[[]])


def _added_since(ws, hid):
    listed = next(h for h in claimcheck.history(ws) if h["hyp_id"] == hid)["docs_added_since"]
    on_page = claimcheck.hypothesis_result(ws, hid)["docs_added_since"]
    assert listed == len(on_page), (listed, on_page)   # the Results list and the page count the same documents
    assert [d["doc_id"] for d in claimcheck.new_documents(ws, hid)] == [d["doc_id"] for d in on_page]
    return [d["title"] for d in on_page]


def test_a_document_added_in_the_second_of_the_check_but_after_it_is_added_since(ws, tmp_path, monkeypatch):
    """`store.now` has no fractions, and *added since* kept only documents stamped after the check's second, so a
    document added in that same second was missing from the card, the Read it button and the Results list, and Read
    the new documents said there were none."""
    _one_second(monkeypatch)
    _kelp_doc(ws, tmp_path, "before")
    hid = _check_kelp(ws)
    _kelp_doc(ws, tmp_path, "after")
    assert _added_since(ws, hid) == ["Notes after"]


def test_a_document_added_in_the_second_of_the_check_but_before_it_is_not_added_since(ws, tmp_path, monkeypatch):
    _one_second(monkeypatch)
    _kelp_doc(ws, tmp_path, "before")
    hid = _check_kelp(ws)
    assert _added_since(ws, hid) == []


def test_a_document_added_while_the_new_documents_are_read_is_still_added_since(ws, tmp_path, monkeypatch):
    """*Read it* wrote down when it ended, so a document that came in while it read was lost from the card."""
    _one_second(monkeypatch)
    _kelp_doc(ws, tmp_path, "first")
    hid = _check_kelp(ws)
    _kelp_doc(ws, tmp_path, "second")
    assert _added_since(ws, hid) == ["Notes second"]

    class _Busy(_Reader):
        done = False

        def complete(self, kind, system, user, model, payload=None):
            if kind == "check" and not self.done:
                self.done = True
                _kelp_doc(ws, tmp_path, "third")   # arrives while the reading runs
            return super().complete(kind, system, user, model, payload)

    out = claimcheck.read_new_documents(ws, hid, _Busy(), "stand-in", k=15)
    assert out["matching"] == 1 and not out["failed"], out
    assert _added_since(ws, hid) == ["Notes third"]
    assert claimcheck.unread_documents(ws, hid)["matching_n"] == 0   # not "never shown": it is a new document
    claimcheck.read_new_documents(ws, hid, _Reader(), "stand-in", k=15)
    assert _added_since(ws, hid) == []


def test_the_newest_document_removed_then_one_added_in_the_second_of_the_check(ws, tmp_path, monkeypatch):
    """Row numbers of documents only grow: the number of a removed newest document was given to the next one, which
    was then not above the check's mark and was lost from *added since*."""
    _one_second(monkeypatch)
    _kelp_doc(ws, tmp_path, "first")
    _kelp_doc(ws, tmp_path, "old")
    hid = _check_kelp(ws)
    ws.remove_document(ws.scalar("SELECT doc_id FROM documents ORDER BY rowid DESC LIMIT 1"))
    _kelp_doc(ws, tmp_path, "late")
    assert _added_since(ws, hid) == ["Notes late"]


def test_document_row_numbers_never_go_back_whatever_inserts_the_row(ws, tmp_path, monkeypatch):
    """The highest number is kept in the project (so it outlives the document, a reopening and a copy made as a zip),
    a project made before it is given the highest of its documents, and a row put in by any other path counts too."""
    from enlens_claims import bundle
    from enlens_claims.store import Workspace

    _one_second(monkeypatch)
    for n in ("a", "b", "c"):
        _kelp_doc(ws, tmp_path, n)
    top = ws.scalar("SELECT MAX(rowid) FROM documents")
    ws.remove_document(ws.scalar("SELECT doc_id FROM documents ORDER BY rowid DESC LIMIT 1"))
    with ws.connect() as cx:   # a row that is not from ingest (a merge, a share): the same
        cx.execute("INSERT INTO documents(doc_id, sha1, title, added_at) VALUES ('x', 'x', 'X', '2026-11-26T09:00:00+00:00')")
        cx.execute("INSERT INTO documents(rowid, doc_id, sha1, title, added_at) VALUES (?, 'y', 'y', 'Y', "
                   "'2026-11-26T09:00:00+00:00')", (top,))   # the number of the one removed
    assert ws.scalar("SELECT rowid FROM documents WHERE doc_id='x'") == top + 1
    assert ws.scalar("SELECT rowid FROM documents WHERE doc_id='y'") == top + 2
    high = "SELECT CAST(value AS INT) FROM meta WHERE key='doc_rowid_high'"
    assert ws.scalar(high) == top + 2
    out = tmp_path / "all.zip"
    bundle.export_project(ws, out)
    ws.close_all()
    copy = bundle.import_project(out, tmp_path / "copy")   # a zip keeps the numbers and the highest of them
    assert copy.scalar(high) == top + 2
    copy.remove_document("y")
    with copy.connect() as cx:
        cx.execute("INSERT INTO documents(doc_id, sha1, title, added_at) VALUES ('z', 'z', 'Z', '2026-11-26T09:00:00+00:00')")
    assert copy.scalar("SELECT rowid FROM documents WHERE doc_id='z'") == top + 3
    with copy.connect() as cx:   # a project made before: no number, no trigger
        cx.execute("DROP TRIGGER doc_rowid_never_back")
        cx.execute("DELETE FROM meta WHERE key='doc_rowid_high'")
    copy.close_all()
    again = Workspace.open(tmp_path / "copy")
    assert again.scalar(high) == top + 3


def test_a_first_round_made_again_takes_a_new_mark(ws, tmp_path, monkeypatch):
    """A round taken back and made again (Continue) keeps its task id, so it kept its old row-number mark: a document
    that was there when the round was made again, in that second, was listed as added since."""
    import datetime as dt

    from enlens_claims import store

    second = [0]
    real = dt.datetime

    class _Fixed(real):
        @classmethod
        def now(cls, tz=None):
            return real(2026, 11, 26, 9, 0, second[0], 123456, tzinfo=tz)

    monkeypatch.setattr(store, "_dt", type("_dt", (), {"datetime": _Fixed, "timezone": dt.timezone}))
    _kelp_doc(ws, tmp_path, "first")
    hid = _check_kelp(ws)
    cid = ws.scalar("SELECT claim_id FROM user_claims WHERE hyp_id=?", (hid,))
    with ws.connect() as cx:
        cx.execute("UPDATE tasks SET status='retry' WHERE task_id=?", (f"check:{cid}",))
    second[0] = 5
    folder = tmp_path / "seals"
    folder.mkdir()
    (folder / "seals.txt").write_text("Notes seals\n\nSeals rested quietly." + FILL * 2, encoding="utf-8")
    ingest.ingest(ws, [folder], ai_access="cloud")   # no word of the claim: the round does not show it
    claimcheck.continue_check(ws, cid, _Reader(), "stand-in", k=15)
    assert ws.scalar("SELECT created_at FROM tasks WHERE task_id=?", (f"check:{cid}",)).endswith(":05+00:00")
    assert _added_since(ws, hid) == []
