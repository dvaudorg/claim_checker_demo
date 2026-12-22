"""*Run it again*: what a person judged, and what an AI had answered, stays shown and counted all the way; the part never
reads as "nothing matched" in between, also when the app is closed there; and a part is only marked ended when it is."""
from __future__ import annotations

import json

import pytest

import fake_claude_code as fcc
from enlens_claims.llm import BackendError, BaselineBackend
from test_app import CLAIM, api, home  # noqa: F401  (fixtures)
from test_hunt3_failed_steps import _breaks
from test_hunt3_stopped_checks import PARTS, _answer_one, _follow, _queued, _stopped_whole, _there, ws  # noqa: F401


def _failed_whole(ws):
    """A check of one part whose answers could not be used after three tries."""
    from enlens_claims import taskqueue

    hid = _queued(ws, parts=None)
    with ws.connect() as cx:
        cx.execute("UPDATE tasks SET status='failed', queued=0 WHERE kind='check'")
    taskqueue.advance(ws)
    return hid


ENDED = {"failed": _failed_whole, "stopped": _stopped_whole}


def _part(ws, hid, n=0):
    from enlens_claims import claimcheck

    return claimcheck.hypothesis_result(ws, hid)["parts"][n]


def _mine(ws, hid, pid):
    """What the result shows of the person's judgement of an excerpt: (verdict, comment, counted)."""
    got = [p for p in _part(ws, hid)["passages"] if p["passage_id"] == pid]
    assert len(got) <= 1
    return got and (got[0]["user_verdict"], got[0]["user_note"], got[0]["counted"])


def _run(ws, hid, route):
    from enlens_claims import claimcheck, taskqueue

    if route == "queue":
        assert claimcheck.reopen(ws, hid, queue=True)
        taskqueue.advance(ws)
        _answer_one(ws)
        taskqueue.advance(ws)
    else:
        assert claimcheck.run_again(ws, hid, BaselineBackend(), "baseline") == 1


@pytest.mark.parametrize("route", ["queue", "own"])
@pytest.mark.parametrize("how", ["failed", "stopped"])
def test_a_judgement_counts_as_soon_as_the_part_is_read_again(ws, route, how):  # noqa: F811
    from enlens_claims import claimcheck

    hid = ENDED[how](ws)
    pid = _part(ws, hid)["passages"][0]["passage_id"]
    claimcheck.set_judgement(ws, hid, pid, "refutes", "my comment")
    _run(ws, hid, route)
    r = claimcheck.hypothesis_result(ws, hid)
    assert _mine(ws, hid, pid) == ("refutes", "my comment", True) and r["parts"][0]["round_status"] == "done"
    assert r["status"] in ("contradicted", "contested") and r["reviewed"] == 1
    row = claimcheck.history(ws)[0]
    assert row["status"] == r["status"] and row["refutes"] == 1


@pytest.mark.parametrize("found", ["something else", "nothing"])
@pytest.mark.parametrize("route", ["queue", "own"])
def test_a_judged_excerpt_the_new_search_does_not_find_stays_and_counts(ws, monkeypatch, route, found):  # noqa: F811
    from enlens_claims import claimcheck, taskqueue

    hid = _failed_whole(ws)
    ps = [p["passage_id"] for p in _part(ws, hid)["passages"]]
    claimcheck.set_judgement(ws, hid, ps[0], "refutes", "my comment")
    real = claimcheck.rank_passages
    monkeypatch.setattr(claimcheck, "rank_passages", lambda *a, **kw: [] if found == "nothing" else [
        p for p in real(*a, **{**kw, "k": 8}) if p["passage_id"] != ps[0]][:2])
    if found == "nothing" and route == "queue":
        claimcheck.reopen(ws, hid, queue=True)
        assert taskqueue.advance(ws) == []
    else:
        _run(ws, hid, route)
    r = claimcheck.hypothesis_result(ws, hid)
    assert _mine(ws, hid, ps[0]) == ("refutes", "my comment", True) and r["queue"] != "waiting"
    assert r["status"] in (("contradicted",) if found == "nothing" else ("contradicted", "contested")) and not r["can_run_again"]
    # taken back, it waits for the person like any excerpt no AI read
    claimcheck.set_judgement(ws, hid, ps[0], None)
    assert _part(ws, hid)["waiting_for_you"] == 1


def test_nothing_judged_and_nothing_found_any_more_says_so(ws, monkeypatch):  # noqa: F811
    from enlens_claims import claimcheck, taskqueue

    hid = _stopped_whole(ws)
    monkeypatch.setattr(claimcheck, "rank_passages", lambda *a, **kw: [])
    claimcheck.reopen(ws, hid, queue=True)
    taskqueue.advance(ws)
    r = claimcheck.hypothesis_result(ws, hid)
    assert r["status"] == "no_passages" and not r["can_run_again"] and not r["parts"][0].get("ended")


def test_a_judgement_is_shown_while_the_part_waits_and_when_it_is_stopped_again(ws):  # noqa: F811
    from enlens_claims import claimcheck, taskqueue

    hid = _failed_whole(ws)
    pid = _part(ws, hid)["passages"][0]["passage_id"]
    claimcheck.set_judgement(ws, hid, pid, "refutes", "my comment")
    claimcheck.reopen(ws, hid, queue=True)
    assert _mine(ws, hid, pid)[:2] == ("refutes", "my comment")   # before the search
    taskqueue.advance(ws)
    r = claimcheck.hypothesis_result(ws, hid)
    assert r["status"] == "waiting" and _mine(ws, hid, pid)[:2] == ("refutes", "my comment")
    claimcheck.stop_check(ws, hid)
    assert _mine(ws, hid, pid)[:2] == ("refutes", "my comment") and claimcheck.to_run_again(ws, hid)


def test_a_judged_excerpt_moved_by_a_setting_while_it_waits_keeps_its_judgement(ws):  # noqa: F811
    from enlens_claims import access, claimcheck, taskqueue

    hid = _failed_whole(ws)
    x = _part(ws, hid)["passages"][0]
    claimcheck.set_judgement(ws, hid, x["passage_id"], "refutes", "my comment")
    claimcheck.reopen(ws, hid, queue=True)
    taskqueue.advance(ws)
    access.set_documents(ws, [x["doc_id"]], "none")
    taskqueue.advance(ws)
    assert _mine(ws, hid, x["passage_id"])[:2] == ("refutes", "my comment")
    if taskqueue.status(ws, "P")["waiting"]:
        fcc.run("P", tools=fcc.DirectTools())
    assert _mine(ws, hid, x["passage_id"]) == ("refutes", "my comment", True)


def test_a_part_with_judged_excerpts_for_the_person_takes_the_new_ones_too(ws, monkeypatch):  # noqa: F811
    """The excerpts of a document no AI may read, found by the second search only, were dropped without a word when the
    person had judged one of the first search."""
    from enlens_claims import access, claimcheck, taskqueue

    real, few = claimcheck.rank_passages, [True]
    hits = [p["doc_id"] for p in real(ws, CLAIM, [], k=40, per_doc=40)]
    doc = max(set(hits), key=hits.count)
    assert hits.count(doc) > 1
    access.set_documents(ws, [doc], "none")

    def rank(w, *a, **kw):
        got = real(w, *a, **{**kw, "k": 40, "per_doc": 40})
        kept = [p for p in got if p["doc_id"] == doc]
        return (kept[:1] if few[0] else kept) + [p for p in got if p["doc_id"] != doc][:2]

    monkeypatch.setattr(claimcheck, "rank_passages", rank)
    hid = _queued(ws, parts=None)
    first = next(p for p in _part(ws, hid)["passages"] if p["read_by"] == "you")
    claimcheck.set_judgement(ws, hid, first["passage_id"], "supports")
    claimcheck.stop_check(ws, hid)
    few[0] = False
    claimcheck.reopen(ws, hid, queue=True)
    taskqueue.advance(ws)
    shown = {p["passage_id"] for p in _part(ws, hid)["passages"] if p["read_by"] == "you"}
    assert shown == {p["passage_id"] for p in rank(ws, CLAIM, []) if p["doc_id"] == doc}
    assert _mine(ws, hid, first["passage_id"])[0] == "supports"


def test_what_the_local_model_had_read_stays_when_the_rest_is_run_again(ws):  # noqa: F811
    from enlens_claims import claimcheck, taskqueue

    hid = _queued(ws, parts=None)
    task = dict(ws.query("SELECT * FROM tasks WHERE kind='check'")[0])
    pl = json.loads(task["payload_json"])
    with ws.connect() as cx:   # one excerpt was the local model's, and it has answered
        x = pl["passages"].pop()
        cx.execute("UPDATE tasks SET payload_json=? WHERE task_id=?", (json.dumps(pl), task["task_id"]))
        cx.execute("INSERT INTO tasks(task_id, kind, model, prompt_version, payload_json, status, attempts, created_at, queued, "
                   "access) VALUES (?, 'check', 'local', ?, ?, 'done', 1, ?, 0, 'local')",
                   (task["task_id"] + ":local", task["prompt_version"], json.dumps({**pl, "passages": [x]}), task["created_at"]))
        cx.execute("INSERT INTO results(task_id, attempt, kind, model, raw_json, valid, received_at) VALUES (?, 1, 'check', "
                   "'small', '{}', 1, ?)", (task["task_id"] + ":local", task["created_at"]))
        cx.execute("INSERT INTO verifications(ver_id, subject_kind, subject_id, passage_id, doc_id, verdict, confidence, model) "
                   "VALUES ('vlocal', 'user_claim', ?, ?, ?, 'supports', 0.9, 'small')", (hid, x["passage_id"], x["doc_id"]))
    assert claimcheck.stop_check(ws, hid) == {"kept": True, "stopped": 1}
    _run(ws, hid, "queue")
    got = [p for p in _part(ws, hid)["passages"] if p["passage_id"] == x["passage_id"]]
    assert len(got) == 1 and got[0]["ai_verdict"] == "supports" and got[0]["read_by"] == "local"
    assert ws.scalar("SELECT COUNT(*) FROM results WHERE task_id=?", (task["task_id"] + ":local",)) == 1


# ---- in between ------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("how", ["failed", "stopped"])
def test_the_app_closed_during_run_it_again_leaves_a_part_that_can_be_run_again(ws, monkeypatch, how):  # noqa: F811
    """By the app's own AI: whatever it was doing when it was killed, the state on disk never says "nothing matched"."""
    from enlens_claims import claimcheck

    hid = ENDED[how](ws)
    seen = []

    def look(*a, **kw):
        r = claimcheck.hypothesis_result(ws, hid)
        seen.append((r["status"], r["can_run_again"], claimcheck.history(ws)[0]["status"]))

    real = claimcheck._expand
    monkeypatch.setattr(claimcheck, "_expand", lambda *a, **kw: (look(), real(*a, **kw))[1])
    rank = claimcheck.rank_passages
    monkeypatch.setattr(claimcheck, "rank_passages", lambda *a, **kw: (look(), rank(*a, **kw))[1])
    with ws.connect() as cx:
        cx.execute("UPDATE user_claims SET options_json=json_set(options_json, '$.expand', json('true'))")
        cx.execute("UPDATE hypotheses SET options_json=json_set(options_json, '$.expand', json('true'))")
    assert claimcheck.run_again(ws, hid, BaselineBackend(), "baseline") == 1
    said = "failed" if how == "failed" else "not_checked"
    assert seen == [(said, True, said)] * 2


def test_the_app_closed_while_the_parts_are_made_again_leaves_a_check_that_is_shown(ws, monkeypatch):  # noqa: F811
    from enlens_claims import claimcheck

    hid = claimcheck.queue_check(ws, CLAIM, None, k=3, decompose=True, expand=False)
    claimcheck.set_note(ws, hid, "a note")
    claimcheck.stop_check(ws, hid)
    seen = []

    class Killed(BaseException):
        pass

    def look(*a, **kw):
        seen.append([(x["hyp_id"], x["status"]) for x in claimcheck.history(ws)])
        raise Killed

    monkeypatch.setattr(claimcheck, "rank_passages", look)
    monkeypatch.setattr(claimcheck, "_decompose", lambda *a, **kw: [])
    with pytest.raises(Killed):
        claimcheck.run_again(ws, hid, BaselineBackend(), "baseline")
    assert seen == [[(hid, "not_checked")]] and claimcheck.to_run_again(ws, hid)


@pytest.mark.parametrize("at", ["words", "excerpts"])
def test_run_again_by_queue_says_waiting_at_every_step_and_can_be_stopped_there(ws, at):  # noqa: F811
    from enlens_claims import claimcheck, taskqueue

    hid = _stopped_whole(ws)
    with ws.connect() as cx:
        for t in ("user_claims", "hypotheses"):
            cx.execute(f"UPDATE {t} SET options_json=json_set(options_json, '$.expand', json('true'))")
    before = [p["passage_id"] for p in _part(ws, hid)["passages"]]
    claimcheck.reopen(ws, hid, queue=True)
    if at == "words":
        taskqueue.advance(ws)
    r = claimcheck.hypothesis_result(ws, hid)
    assert r["status"] == "waiting" and not r["parts"][0]["ended"] and claimcheck.history(ws)[0]["status"] == "waiting"
    assert claimcheck.stop_check(ws, hid) == {"kept": True, "stopped": 1}
    r = claimcheck.hypothesis_result(ws, hid)
    assert r["can_run_again"] and [p["passage_id"] for p in r["parts"][0]["passages"]] == before
    assert not ws.scalar("SELECT COUNT(*) FROM tasks WHERE status='pending'")


def test_a_check_whose_parts_were_not_made_is_marked_again_when_stopped_before_the_next_look(ws):  # noqa: F811
    from enlens_claims import claimcheck, taskqueue

    hid = claimcheck.queue_check(ws, CLAIM, None, k=3, decompose=True, expand=False)
    claimcheck.set_note(ws, hid, "a note")
    claimcheck.stop_check(ws, hid)
    assert claimcheck.reopen(ws, hid, queue=True)
    assert claimcheck.hypothesis_result(ws, hid)["status"] == "waiting"
    assert claimcheck.stop_check(ws, hid)["kept"]
    assert taskqueue.advance(ws) == [] and claimcheck.to_run_again(ws, hid) and _there(ws, hid)
    row = claimcheck.history(ws)[0]
    assert row["status"] == "not_checked" and row["ended_why"]


def test_the_parts_that_cannot_be_made_a_second_time_say_so_again(ws, monkeypatch):  # noqa: F811
    from enlens_claims import claimcheck, taskqueue

    def broken(*a, **kw):
        raise ValueError("x")

    real = claimcheck.new_claim
    monkeypatch.setattr(claimcheck, "new_claim", broken)
    hid = claimcheck.queue_check(ws, CLAIM, None, k=3, expand=False)
    assert claimcheck.reopen(ws, hid, queue=True) and taskqueue.advance(ws) == []
    assert claimcheck.history(ws)[0]["status"] == "failed" and claimcheck.to_run_again(ws, hid)
    monkeypatch.setattr(claimcheck, "new_claim", real)
    claimcheck.reopen(ws, hid, queue=True)
    assert taskqueue.advance(ws) == [hid]


# ---- marked ended only when it is ------------------------------------------------------------------------------------
def test_a_step_that_fails_as_the_answer_lands_leaves_the_answer(ws, monkeypatch):  # noqa: F811
    from enlens_claims import claimcheck, taskqueue

    hid = _queued(ws, parts=None)
    tid = ws.scalar("SELECT task_id FROM tasks WHERE kind='check'")

    def held(w, rows, prov):
        _answer_one(ws)          # another program, at that moment
        raise RuntimeError("boom")

    monkeypatch.setattr(claimcheck, "_held_in", held)
    taskqueue.advance(ws)
    assert ws.scalar("SELECT COUNT(*) FROM results WHERE task_id=? AND valid=1", (tid,)) == 1
    r = claimcheck.hypothesis_result(ws, hid)
    assert r["status"] == "supported" and r["parts"][0]["round_status"] == "done" and not r["parts"][0]["ended"]


def _no_connection(monkeypatch):
    def boom(*a, **kw):
        raise BackendError("no connection")

    monkeypatch.setattr("enlens_claims.tasks.run_one", boom)


def test_a_stopped_part_whose_next_try_fails_gives_that_reason(ws, monkeypatch):  # noqa: F811
    from enlens_claims import claimcheck

    hid = _stopped_whole(ws)
    _no_connection(monkeypatch)
    with pytest.raises(BackendError):
        claimcheck.run_again(ws, hid, BaselineBackend(), "baseline")
    e = _part(ws, hid)["ended"]
    assert e["how"] == "failed" and "Stopped" not in e["why"] and "could not reach the AI" in e["why"]
    assert claimcheck.to_run_again(ws, hid)


def test_a_check_with_a_part_answered_is_kept_when_the_connection_fails(ws, monkeypatch):  # noqa: F811
    """By the app's own AI: the answer that was in went with the check."""
    from enlens_claims import claimcheck

    real, n = claimcheck._run_check, []

    def run(*a, **kw):
        if n:
            raise BackendError("no connection")
        n.append(1)
        return real(*a, **kw)

    monkeypatch.setattr(claimcheck, "_run_check", run)
    with pytest.raises(BackendError) as e:
        claimcheck.check_hypothesis(ws, CLAIM, BaselineBackend(), "baseline", k=3, expand=False, parts=PARTS)
    hid = e.value.kept
    r = claimcheck.hypothesis_result(ws, hid)
    assert [p["round_status"] for p in r["parts"]] == ["done", "failed"] and r["can_run_again"]
    assert "could not reach the AI" in r["parts"][1]["ended"]["why"]
    n.clear()
    monkeypatch.setattr(claimcheck, "_run_check", lambda *a, **kw: (_ for _ in ()).throw(BackendError("x")))
    with pytest.raises(BackendError):
        claimcheck.check_hypothesis(ws, PARTS[1]["text"], BaselineBackend(), "baseline", k=3, expand=False)
    assert len(claimcheck.history(ws)) == 1   # nothing in it was answered: nothing is left behind


# ---- further reading of a part that ended early ----------------------------------------------------------------------
@pytest.mark.parametrize("judged", [False, True])
def test_read_more_on_a_stopped_part_reads_its_best_excerpts_first(ws, judged):  # noqa: F811
    """They counted as seen, so they stayed unread for good, and *Run it again* went away."""
    from enlens_claims import claimcheck

    hid = _stopped_whole(ws, k=1)
    top = _part(ws, hid)["passages"][0]["passage_id"]
    if judged:
        claimcheck.set_judgement(ws, hid, top, "refutes", "mine")
    r = claimcheck.continue_check(ws, hid, BaselineBackend(), "baseline", k=2)
    assert r["ok"] and r["round"] == 1
    got = _part(ws, hid)["passages"]
    assert len(got) == 2 and all(p["ai_read"] for p in got) and top in [p["passage_id"] for p in got]
    assert not judged or _mine(ws, hid, top) == ("refutes", "mine", True)


def test_other_words_that_find_nothing_leave_a_stopped_part_as_it_was(ws):  # noqa: F811
    from enlens_claims import claimcheck

    hid = _stopped_whole(ws)
    before = _part(ws, hid)
    assert claimcheck.continue_check(ws, hid, BaselineBackend(), "baseline", terms=["xylophone"])["passages"] == []
    assert _part(ws, hid)["passages"] == before["passages"] and claimcheck.to_run_again(ws, hid)


def test_read_more_on_a_stopped_part_that_fails_leaves_it_to_be_run_again(ws, monkeypatch):  # noqa: F811
    from enlens_claims import claimcheck

    hid = _stopped_whole(ws)
    pid = _part(ws, hid)["passages"][0]["passage_id"]
    claimcheck.set_judgement(ws, hid, pid, "refutes", "mine")
    _no_connection(monkeypatch)
    with pytest.raises(BackendError):
        claimcheck.continue_check(ws, hid, BaselineBackend(), "baseline")
    r = claimcheck.hypothesis_result(ws, hid)
    assert r["status"] == "failed" and r["can_run_again"] and _mine(ws, hid, pid)[:2] == ("refutes", "mine")


def test_the_new_documents_are_not_read_in_place_of_a_stopped_part(ws, corpus, tmp_path):  # noqa: F811
    from enlens_claims import claimcheck, ingest

    hid = _queued(ws)
    _answer_one(ws)
    claimcheck.stop_check(ws, hid)
    alone = _stopped_whole(ws)
    (tmp_path / "new.txt").write_text("Hydrogen production uses fresh water. Water stress rises in arid regions with green "
                                      "hydrogen production. " * 5)
    ingest.ingest(ws, [tmp_path / "new.txt"])
    before = _part(ws, hid, 1)["passages"]
    r = claimcheck.read_new_documents(ws, hid, BaselineBackend(), "baseline")
    assert len(r["rounds"]) == 1 and _part(ws, hid, 1)["passages"] == before and claimcheck.to_run_again(ws, hid)
    with pytest.raises(ValueError, match="Run it again"):   # nothing in it was read yet: run again, it reads them too
        claimcheck.read_new_documents(ws, alone, BaselineBackend(), "baseline")


def test_the_app_says_to_run_a_stopped_check_again_before_its_new_documents(api, home, corpus):  # noqa: F811
    from enlens_claims import ingest

    w = home.create_project("P")
    ingest.ingest(w, [corpus])
    hid = _stopped_whole(w)
    st, r = api("POST", f"/api/projects/P/hypotheses/{hid}/read-new")
    assert st == 409 and "Run it again" in r["error"]
    assert "Run it again" in api("GET", f"/api/projects/P/hypotheses/{hid}/unread")[1]["waits"]
