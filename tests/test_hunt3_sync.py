"""How two copies of a project come together: judgements on a version that goes, instructions that are empty or no JSON,
numbers that are not taken, whose each version of a check or a set of themes is, and when one takes another's place."""
from __future__ import annotations

import json

import pytest
from test_authorship import _forge
from test_hunt1_merge import abc  # noqa: F401  (fixture)
from test_hunt2_sync import _copy_of, _excerpt, _note, _shared_check

from enlens_claims import ownership
from enlens_claims.sync import folder

EARLY, LATE = "2026-01-01T00:00:00+00:00", "2026-01-02T00:00:00+00:00"


# ---- a judgement on a version that goes -----------------------------------------------------------------------------------
@pytest.mark.parametrize("on_the_check, on_the_copy, stays", [
    # (verdict, time, came through Ben): the row of the check, the row of the copy beside it, the verdict that stays
    (("supports", EARLY, False), ("refutes", LATE, True), "supports"),       # Carol's own word over a later relayed one
    (("supports", LATE, True), ("refutes", EARLY, False), "refutes"),
    (("supports", EARLY, True), ("refutes", LATE, True), "refutes"),         # both relayed: the later one
    (("refutes", EARLY, False), ("supports", EARLY, False), "supports"),     # the same time: what they say decides,
    (("supports", EARLY, False), ("refutes", EARLY, False), "supports"),     # whichever version has which
    (("supports", EARLY, False), (None, EARLY, False), None),                # the same time: a take-back
])
def test_of_two_judgements_of_one_person_the_same_one_stays_when_a_version_goes(abc, on_the_check, on_the_copy, stays):  # noqa: F811
    """Anna keeps Ben's version beside hers, with a judgement of Carol's on each. She words hers as his, and the copy goes."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    _note(anna, hid, "a1")
    _note(ben, hid, "b1")
    anna.bring_in(ben.send())
    with anna, anna.ws.connect() as cx:
        for version, (verdict, at, relayed) in ((hid, on_the_check), (_copy_of(anna, "b1"), on_the_copy)):
            cid, pg = _excerpt(anna, version)
            cx.execute("INSERT INTO judgements(claim_id, passage_id, person_id, verdict, at) VALUES (?,?,?,?,?)",
                       (cid, pg, carol.id, verdict, at))
            if relayed:
                cx.execute("INSERT INTO sync_via(kind, key, author, via, at) VALUES ('judgement', ?, ?, ?, ?)",
                           (f"{cid}|{pg}|{carol.id}", carol.id, ben.id, at))
    _note(anna, hid, "b1")
    anna.bring_in(ben.send())
    with anna:
        got = [tuple(r) for r in anna.ws.query("SELECT u.hyp_id, j.verdict FROM judgements j JOIN user_claims u ON "
                                               "u.claim_id=j.claim_id WHERE j.person_id=?", (carol.id,))]
        assert got == [(hid, stays)]
        via = anna.ws.scalar("SELECT COUNT(*) FROM sync_via WHERE kind='judgement'")
    assert via == next(r for v, _at, r in (on_the_check, on_the_copy) if v == stays)


# ---- instructions of a task: empty, or no JSON ---------------------------------------------------------------------------------
def _task(p, hid: str) -> str:
    """An answered reading of the check's first excerpt, with the passage in its instructions."""
    cid, pg = _excerpt(p, hid)
    tid = f"reread:{cid}:{pg}:1"
    with p, p.ws.connect() as cx:
        cx.execute("INSERT INTO tasks(task_id, kind, model, payload_json, status) VALUES (?,?,?,?,?)",
                   (tid, "reread", "m", json.dumps({"passages": [{"passage_id": pg}]}), "done"))
    return tid


@pytest.mark.parametrize("payload", [None, "", "{}", "null", "[]", '{"kept_out": true}'])
def test_instructions_that_name_nothing_are_for_no_ai(abc, tmp_path, payload):  # noqa: F811
    """A task whose instructions came empty, or as the mark that they were taken out, names no document: that is no ground to
    let Claude read what it was about. Where this copy has the task's own instructions, they stay and decide."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    tid = _task(ben, hid)
    _note(ben, hid, "b1")
    whole = ben.send()
    emptied = _forge(whole, tmp_path / "emptied.zip", ("UPDATE tasks SET payload_json=? WHERE task_id=?", (payload, tid)))

    def access(p):
        with p:
            return p.ws.scalar("SELECT access FROM tasks WHERE task_id LIKE 'reread:%'")

    anna.bring_in(emptied)
    assert access(anna) == "none"
    carol.bring_in(whole)
    assert access(carol) == "cloud"
    _note(ben, hid, "b2")
    carol.bring_in(_forge(ben.send(), tmp_path / "again.zip", ("UPDATE tasks SET payload_json=? WHERE task_id=?",
                                                              (payload, tid))))
    kept = payload in (None, '{"kept_out": true}')
    assert access(carol) == ("cloud" if kept else "none")


def test_search_words_name_no_document_and_stay_open_to_claude(abc):  # noqa: F811
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    cid, _pg = _excerpt(ben, hid)
    with ben, ben.ws.connect() as cx:
        cx.execute("INSERT OR REPLACE INTO tasks(task_id, kind, model, payload_json, status) VALUES (?, 'expand', 'm', "
                   "'{\"claim\": \"x\"}', 'done')", (f"expand:{cid}",))
    _note(ben, hid, "b1")
    carol.bring_in(ben.send())
    with carol:
        assert carol.ws.scalar("SELECT access FROM tasks WHERE task_id=?", (f"expand:{cid}",)) == "cloud"


@pytest.mark.parametrize("kept_out", [set(), {"d0a1b2c3d4e5"}, {"dffffffffff0"}])
def test_instructions_that_are_no_json_never_go_into_the_folder(kept_out):
    """What they name cannot be told, so none of their words go: also when no document is kept out, or only another one."""
    whole = {"passages": [{"passage_id": "d1:0001", "text": "a public passage"}]}
    got = folder._keep_words_out({"tasks": [
        {"task_id": "reread:c1a2b3c4:d0a1b2c3d4e5:12:1", "payload_json": "the mayor's zebrafish permit, in words"},
        {"task_id": "reread:c1a2b3c4:d1:1:1", "payload_json": json.dumps(whole)},
        {"task_id": "expand:c1a2b3c4", "payload_json": None}]}, kept_out)["tasks"]
    assert [json.loads(t["payload_json"] or "null") for t in got] == [{"kept_out": True}, whole, None]


# ---- numbers that are not taken ------------------------------------------------------------------------------------------------
def test_the_roles_list_ignores_a_row_numbered_0(abc):  # noqa: F811
    """A merge takes a role from number 1 on; a row numbered 0 in one copy only made that copy see another team."""
    anna, ben, _carol = abc
    with anna, anna.ws.connect() as cx:
        cx.execute("INSERT INTO roles(person, by, owner_seq, n, role, grant) VALUES (?, ?, 1, 0, 'co', 'g')", (ben.id, anna.id))
        assert ben.id not in ownership.roles(cx)
        cx.execute("UPDATE roles SET n=1")
        assert ownership.roles(cx)[ben.id]["role"] == "co"


@pytest.mark.parametrize("numbers, said", [
    ([2 ** 53, 2 ** 53 + 1, 2 ** 62], "3 changes in Ben's file were refused: their number was too high."),
    ([2 ** 60], "1 change in Ben's file was refused: its number was too high."),
    ([None, -1], None),
])
def test_the_report_says_how_many_changes_had_too_high_a_number(abc, tmp_path, numbers, said):  # noqa: F811
    anna, ben, carol = abc
    rows = [("INSERT INTO canon(doc, by, n) VALUES (?, ?, ?)", (f"dforged{i}", carol.id, n)) for i, n in enumerate(numbers)]
    rep = anna.bring_in(_forge(ben.send(), tmp_path / "high.zip", *rows))
    assert [x for x in rep["lines"] if "number" in x] == ([said] if said else [])
    with anna:
        assert not anna.ws.scalar("SELECT COUNT(*) FROM canon WHERE doc LIKE 'dforged%'")
