"""A round of a check that was left (the app was closed while it was read, a chat went away), and what becomes of the
rounds beside it: an earlier round's excerpts go on waiting for the local model, an answered part keeps no notice without a
button, and a part that was never read can be run again."""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time

import pytest

from enlens_claims.llm import BackendError, BaselineBackend
from test_app import CLAIM, api, home  # noqa: F401  (fixtures)
from test_hunt3_run_again import _mine, _no_connection, _part
from test_hunt3_stopped_checks import _answer_one, _queued, _stopped_whole, ws  # noqa: F401


def _to_local(ws, tid):  # noqa: F811
    """The last excerpt of a round's main part is the local model's to read: its passage id."""
    t = dict(ws.query("SELECT * FROM tasks WHERE task_id=?", (tid,))[0])
    pl = json.loads(t["payload_json"])
    x = pl["passages"].pop()
    with ws.connect() as cx:
        cx.execute("UPDATE tasks SET payload_json=? WHERE task_id=?", (json.dumps(pl), tid))
        cx.execute("INSERT INTO tasks(task_id, kind, model, prompt_version, payload_json, status, attempts, created_at, queued, "
                   "access) VALUES (?, 'check', 'local', ?, ?, 'pending', 0, ?, 0, 'local')",
                   (tid + ":local", t["prompt_version"], json.dumps({**pl, "passages": [x]}), t["created_at"]))
    return x["passage_id"]


def _answered(ws, k=1, local=False):  # noqa: F811
    """A check of one part whose first round Claude Code answered; with `local`, one excerpt waits for the local model."""
    from enlens_claims import taskqueue

    hid = _queued(ws, parts=None, k=k)
    pid = _to_local(ws, f"check:{hid}") if local else None
    _answer_one(ws)
    taskqueue.advance(ws)
    if local:   # as in a check by the app's own AI: nothing of it is in the queue
        with ws.connect() as cx:
            cx.execute("UPDATE hypotheses SET queue='done'")
            cx.execute("UPDATE user_claims SET stage='done'")
    return hid, pid


def _first_failed(ws):  # noqa: F811
    """A check by the app's own AI whose answers could not be used; one excerpt waits for the local model."""
    hid = _queued(ws, parts=None, k=2)
    _to_local(ws, f"check:{hid}")
    with ws.connect() as cx:
        cx.execute("UPDATE hypotheses SET queue=NULL")
        cx.execute("UPDATE user_claims SET stage=NULL")
        cx.execute("UPDATE tasks SET status='failed', queued=0 WHERE task_id=?", (f"check:{hid}",))
    return hid


def _left_round(ws, hid, k=2):  # noqa: F811
    """A further round that ENLENS was closed in: left between two tries."""
    from enlens_claims import claimcheck

    r = claimcheck.more_passages(ws, hid, k=k, model="opus")
    with ws.connect() as cx:
        cx.execute("UPDATE tasks SET status='retry' WHERE task_id=?", (r["parts"]["main"],))
    return r["parts"]["main"]


def _killed(ws, hid, monkeypatch):  # noqa: F811
    """*Run it again* by the app's own AI, and ENLENS is killed while the AI reads."""
    from enlens_claims import check_ends, claimcheck

    class Killed(BaseException):
        pass

    def die(*a, **kw):
        raise Killed

    with monkeypatch.context() as m:
        m.setattr(claimcheck, "_run_round", die)
        m.setattr(check_ends, "end_part", lambda *a, **kw: None)   # (nothing is written down any more)
        with pytest.raises(Killed):
            claimcheck.run_again(ws, hid, BaselineBackend(), "baseline")
    monkeypatch.setattr(claimcheck, "_STARTED", "2999-01-01T00:00:00+00:00")   # ENLENS was opened again since


# ---- an earlier round's excerpts for the local model -----------------------------------------------------------------
@pytest.mark.parametrize("fails", [False, True])
def test_read_more_after_a_left_round_leaves_the_local_models_excerpts_waiting(ws, monkeypatch, fails):  # noqa: F811
    from enlens_claims import claimcheck

    hid, pid = _answered(ws, k=2, local=True)
    _left_round(ws, hid)
    if fails:
        _no_connection(monkeypatch)
        with pytest.raises(BackendError):
            claimcheck.continue_check(ws, hid, BaselineBackend(), "baseline", k=2)
    else:
        assert claimcheck.continue_check(ws, hid, BaselineBackend(), "baseline", k=2)["ok"]
    assert [w["passages"] for w in claimcheck.local_waiting(ws, [hid])] == [1]
    assert [p["passage_id"] for p in _part(ws, hid)["passages"] if p["waiting_local"]] == [pid]
    assert not claimcheck.to_run_again(ws, hid)   # Claude's part of the first round is answered


@pytest.mark.parametrize("how", ["stopped", "failed"])
def test_a_further_round_that_ends_early_marks_only_itself(ws, how):  # noqa: F811
    from enlens_claims import claimcheck

    hid = _first_failed(ws)
    r = claimcheck.more_passages(ws, hid, k=2, model="opus")
    with ws.connect() as cx:
        assert claimcheck.end_unread(ws, cx, None, [hid], None if how == "stopped" else BackendError("x")) == 1
    assert dict(ws.query("SELECT task_id, status FROM tasks WHERE kind='check'")) == {
        f"check:{hid}": "failed", f"check:{hid}:local": "pending", r["parts"]["main"]: how}
    assert [w["passages"] for w in claimcheck.local_waiting(ws, [hid])] == [1]


def test_run_it_again_leaves_the_local_models_excerpts_waiting(ws):  # noqa: F811
    """The new round was not made at all beside them: the old failed one was asked once more, without a model."""
    from enlens_claims import claimcheck

    hid = _first_failed(ws)
    pid = next(p["passage_id"] for p in _part(ws, hid)["passages"] if p["waiting_local"])
    r = claimcheck.more_passages(ws, hid, k=2, model="opus")
    with ws.connect() as cx:
        cx.execute("UPDATE tasks SET status='failed' WHERE task_id=?", (r["parts"]["main"],))
    assert claimcheck.to_run_again(ws, hid) == [hid]
    assert claimcheck.run_again(ws, hid, BaselineBackend(), "baseline") == 1
    got = {p["passage_id"]: p for p in _part(ws, hid)["passages"]}
    assert got.pop(pid)["waiting_local"] and got and all(p["ai_read"] for p in got.values())
    assert not claimcheck.to_run_again(ws, hid)


# ---- a part that was never read --------------------------------------------------------------------------------------
def test_a_part_killed_while_it_was_read_can_be_run_again(ws, monkeypatch):  # noqa: F811
    from enlens_claims import claimcheck, taskqueue

    hid = _stopped_whole(ws)
    pid = _part(ws, hid)["passages"][0]["passage_id"]
    claimcheck.set_judgement(ws, hid, pid, "refutes", "mine")
    for route in ("own", "queue"):
        _killed(ws, hid, monkeypatch)
        r = claimcheck.hypothesis_result(ws, hid)
        assert r["status"] == "failed" and r["can_run_again"]
        assert r["parts"][0]["ended"] == {"how": "failed", "why": claimcheck.LEFT_WHY}
        assert claimcheck.history(ws)[0]["ended_why"] == claimcheck.LEFT_WHY
        assert "Run it again" in claimcheck.further_round_waits(ws, hid)
        if route == "queue":
            assert claimcheck.reopen(ws, hid, queue=True) == [hid]
            taskqueue.advance(ws)
            _answer_one(ws)
            assert taskqueue.advance(ws) == []
            assert _part(ws, hid)["round_status"] == "done" and _mine(ws, hid, pid) == ("refutes", "mine", True)
        else:   # closed again, before the new round was made
            with ws.connect() as cx:
                cx.execute("UPDATE tasks SET status='retry' WHERE kind='check'")
            assert claimcheck.to_run_again(ws, hid) == [hid]


@pytest.mark.parametrize("answers", ["fail", "work"])
def test_the_new_documents_never_stand_in_for_a_part_left_unread(ws, tmp_path, monkeypatch, answers):  # noqa: F811
    """They took its place: "Nothing in your documents matched" when their answers failed, an answer from the new document
    alone when they worked."""
    from enlens_claims import claimcheck, ingest, tasks

    hid = _stopped_whole(ws, k=2)
    _killed(ws, hid, monkeypatch)
    (tmp_path / "new.txt").write_text("Hydrogen production uses fresh water in arid regions, the new report says. " * 5)
    ingest.ingest(ws, [tmp_path / "new.txt"])
    if answers == "fail":
        def fail(w, tid, *a, **kw):
            with w.connect() as cx:
                cx.execute("UPDATE tasks SET status='failed' WHERE task_id=?", (tid,))
            return False, []

        monkeypatch.setattr(tasks, "run_one", fail)
    with pytest.raises(ValueError, match="Run it again"):
        claimcheck.read_new_documents(ws, hid, BaselineBackend(), "baseline")
    r = claimcheck.hypothesis_result(ws, hid)
    assert r["status"] == "failed" and r["can_run_again"] and r["parts"][0]["passages"]


READS = """import sys
from enlens_claims import claimcheck, tasks
from enlens_claims.llm import BaselineBackend
from enlens_claims.store import Workspace

def slow(*a, **kw):
    print("reading", flush=True)
    sys.stdin.readline()
    raise KeyboardInterrupt

tasks.run_one = slow
claimcheck.run_again(Workspace(sys.argv[1]), sys.argv[2], BaselineBackend(), "baseline")
"""


@pytest.mark.parametrize("status", ["pending", "retry"])
def test_a_round_another_enlens_reads_now_is_not_left(ws, tmp_path, monkeypatch, status):  # noqa: F811
    """`enlens` on the command line reads a check, and the app is opened meanwhile. Killed, its round is left at once."""
    from enlens_claims import claimcheck

    hid = _stopped_whole(ws)
    script = tmp_path / "enlens_reads.py"
    script.write_text(READS)
    p = subprocess.Popen([sys.executable, str(script), str(ws.root), hid], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         text=True, env={**os.environ})
    try:
        assert p.stdout.readline().strip() == "reading"
        monkeypatch.setattr(claimcheck, "_STARTED", "2999-01-01T00:00:00+00:00")
        with ws.connect() as cx:
            cx.execute("UPDATE tasks SET status=? WHERE task_id=?", (status, f"check:{hid}"))
        assert not claimcheck.to_run_again(ws, hid) and not _part(ws, hid)["ended"]
        with pytest.raises(ValueError, match="waiting to be judged"):
            claimcheck.continue_check(ws, hid, BaselineBackend(), "baseline")
    finally:
        p.kill()
        p.wait()
        p.stdin.close()
        p.stdout.close()
    assert claimcheck.to_run_again(ws, hid) == [hid]
    assert claimcheck.run_again(ws, hid, BaselineBackend(), "baseline") == 1
    assert _part(ws, hid)["round_status"] == "done"
    assert not ws.scalar("SELECT COUNT(*) FROM meta WHERE key LIKE 'reading:%'")


def test_a_round_read_here_now_or_by_a_chat_is_not_left(ws, monkeypatch):  # noqa: F811
    from enlens_claims import claimcheck, tasks

    hid = _stopped_whole(ws)
    monkeypatch.setattr(claimcheck, "_STARTED", "2999-01-01T00:00:00+00:00")
    seen, real = [], tasks.run_one

    def look(w, tid, *a, **kw):
        for st in ("retry", "pending"):
            with w.connect() as cx:
                cx.execute("UPDATE tasks SET status=? WHERE task_id=?", (st, tid))
            seen.append((claimcheck.to_run_again(w, hid), _part(w, hid)["ended"]))
        return real(w, tid, *a, **kw)

    monkeypatch.setattr(tasks, "run_one", look)
    claimcheck.run_again(ws, hid, BaselineBackend(), "baseline")
    assert seen == [([], None)] * 2
    chat = claimcheck.open_check(ws, CLAIM, k=2)["check_id"]
    assert not claimcheck.to_run_again(ws, chat)
    with ws.connect() as cx:   # it sent nothing for as long as a helper may hold a task
        cx.execute("UPDATE tasks SET created_at='2026-01-01T00:00:00+00:00' WHERE task_id=?", (f"check:{chat}",))
    assert claimcheck.to_run_again(ws, chat) == [chat]


@pytest.mark.parametrize("route", ["own", "queue"])
def test_a_part_that_ended_can_be_run_again_while_another_waits_only_for_the_local_model(ws, route):  # noqa: F811
    from enlens_claims import claimcheck, taskqueue

    hid = _queued(ws)
    first, second = [c for (c,) in ws.query("SELECT claim_id FROM user_claims WHERE hyp_id=? ORDER BY part", (hid,))]
    _to_local(ws, f"check:{first}")
    _answer_one(ws)
    assert not claimcheck.to_run_again(ws, hid)
    assert claimcheck.stop_check(ws, hid)["stopped"] == 1
    r = claimcheck.hypothesis_result(ws, hid)
    assert r["queue"] == "waiting" and claimcheck.to_run_again(ws, hid) == [second] and r["can_run_again"]
    if route == "own":
        assert claimcheck.run_again(ws, hid, BaselineBackend(), "baseline") == 1
    else:
        claimcheck.reopen(ws, hid, queue=True)
        taskqueue.advance(ws)
        _answer_one(ws)
    assert taskqueue.advance(ws) == [hid] and claimcheck.only_local_waits(ws, hid)
    assert _part(ws, hid, 1)["round_status"] == "done" and not claimcheck.to_run_again(ws, hid)


def test_a_check_with_a_part_nobody_read_does_not_say_that_nothing_matched():
    from enlens_claims import claimcheck

    assert claimcheck.aggregate(["no_passages", "no_passages"]) == "no_passages"
    assert claimcheck.aggregate(["no_passages", "not_checked"]) == "not_checked"
    assert claimcheck.aggregate(["failed", "no_passages", "not_checked"]) == "failed"


# ---- a left round of a part that was answered ------------------------------------------------------------------------
@pytest.mark.parametrize("judged", [False, True])
@pytest.mark.parametrize("then", ["no connection", "nothing found", "read"])
def test_a_left_round_of_an_answered_part_leaves_no_notice(ws, monkeypatch, then, judged):  # noqa: F811
    from enlens_claims import claimcheck

    hid, _ = _answered(ws)
    status = claimcheck.hypothesis_result(ws, hid)["status"]
    left = _left_round(ws, hid)
    pid = json.loads(ws.scalar("SELECT payload_json FROM tasks WHERE task_id=?", (left,)))["passages"][0]["passage_id"]
    assert not _part(ws, hid)["ended"]
    if judged:
        claimcheck.set_judgement(ws, hid, pid, "supports", "mine")
    if then == "nothing found":
        monkeypatch.setattr(claimcheck, "rank_passages", lambda *a, **kw: [])
    if then == "no connection":
        _no_connection(monkeypatch)
        with pytest.raises(BackendError):
            claimcheck.continue_check(ws, hid, BaselineBackend(), "baseline", k=2)
    else:
        claimcheck.continue_check(ws, hid, BaselineBackend(), "baseline", k=2)
    r = claimcheck.hypothesis_result(ws, hid)
    assert r["status"] == status and r["parts"][0]["round_status"] == "done" and not r["parts"][0]["ended"]
    assert claimcheck.history(ws)[0]["ended_why"] is None and not r["can_run_again"]
    assert _mine(ws, hid, pid) == (("supports", "mine", True) if judged else _mine(ws, hid, pid))
    if then == "no connection" and not judged:
        assert claimcheck.more_available(ws, hid)


def test_stop_of_a_further_round_leaves_the_answer_of_the_part(ws):  # noqa: F811
    """The part read "not checked" while its first round's answer was there, and an excerpt waited for the local model."""
    from enlens_claims import claimcheck

    hid, _pid = _answered(ws, k=2, local=True)
    before = claimcheck.hypothesis_result(ws, hid)
    r = claimcheck.more_passages(ws, hid, k=2, model="opus")
    with ws.connect() as cx:
        cx.execute("UPDATE hypotheses SET queue='waiting'")
        cx.execute("UPDATE user_claims SET stage='judge'")
    assert claimcheck.stop_check(ws, hid)["kept"]
    after = claimcheck.hypothesis_result(ws, hid)
    assert after["status"] == before["status"] and after["parts"][0]["passages"] == before["parts"][0]["passages"]
    assert not ws.scalar("SELECT 1 FROM tasks WHERE task_id=?", (r["parts"]["main"],))
    assert [w["passages"] for w in claimcheck.local_waiting(ws, [hid])] == [1]


# ---- Stop ------------------------------------------------------------------------------------------------------------
def test_stop_keeps_a_check_that_has_just_failed_also_after_a_setting_moved_excerpts(ws):  # noqa: F811
    from enlens_claims import access, claimcheck, taskqueue

    hid = _queued(ws, parts=None, k=4)
    ps = json.loads(ws.scalar("SELECT payload_json FROM tasks WHERE kind='check'"))["passages"]
    assert len({p["doc_id"] for p in ps}) > 1
    access.set_documents(ws, [ps[0]["doc_id"]], "none")
    assert taskqueue.advance(ws) == [hid]
    with ws.connect() as cx:
        cx.execute("UPDATE tasks SET status='failed', queued=0 WHERE task_id=?", (f"check:{hid}",))
    assert taskqueue.advance(ws) == []
    assert claimcheck.stop_check(ws, hid) == {"kept": True, "stopped": 0}
    assert claimcheck.hypothesis_result(ws, hid)["status"] == "failed" and claimcheck.to_run_again(ws, hid)


# ---- the search server -----------------------------------------------------------------------------------------------
def test_a_search_server_that_never_answers_holds_a_look_for_a_moment_only(ws, monkeypatch):  # noqa: F811
    """It accepts the connection and says nothing: every look at the queue waited five minutes for it, and Stop with it."""
    from enlens_claims import claimcheck, embed, taskqueue

    monkeypatch.setattr(claimcheck, "_SEARCH_OFF", {})
    monkeypatch.setattr(claimcheck, "QUERY_WAIT", 0.4, raising=False)
    monkeypatch.setattr(claimcheck, "SEARCH_AGAIN", 0.1)
    monkeypatch.setattr(embed, "status", lambda *a: {"embedded": 1})
    monkeypatch.setattr(claimcheck, "rank_passages", lambda *a, embedder, **kw: embed.query_vector(embedder, "x"))
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        s.listen(20)
        made = embed.OllamaEmbedder("m", f"http://127.0.0.1:{s.getsockname()[1]}", timeout=3)
        monkeypatch.setattr("enlens_claims.home.make_embedder", lambda st: made)
        hids = [claimcheck.queue_check(ws, CLAIM, None, k=3, expand=False, embed_model="m") for _ in range(2)]
        claimcheck._SEARCH_OFF.clear()   # (asked for, a check takes its first step at once)
        took = []
        for _ in range(2):
            t = time.monotonic()
            assert set(taskqueue.advance(ws)) == set(hids)
            took.append(time.monotonic() - t)
        assert 0.3 < took[0] < 2 and took[1] < 0.3, took   # one try for both; then a pause as long as the try, at least


# ---- small -----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("by", ["Claude Code", "the person"])
def test_a_colleagues_judgement_that_comes_while_a_part_waits_counts_once_it_is_answered(ws, by):  # noqa: F811
    from enlens_claims import access, claimcheck, taskqueue

    hid = _queued(ws, parts=None, k=1)
    pid = _part(ws, hid)["passages"][0]["passage_id"]
    with ws.connect() as cx:
        cx.execute("INSERT INTO judgements(claim_id, passage_id, person_id, verdict, note, at) VALUES (?, ?, 'colleague', "
                   "'refutes', 'theirs', '2026-01-01T00:00:00+00:00')", (hid, pid))
    if by == "Claude Code":
        _answer_one(ws)
    else:   # no AI may read it any more
        access.set_documents(ws, [d for (d,) in ws.query("SELECT doc_id FROM documents")], "none")
    assert taskqueue.advance(ws) == []
    r = claimcheck.hypothesis_result(ws, hid)
    assert r["status"] == "contradicted" and _mine(ws, hid, pid) == ("refutes", "theirs", True)


@pytest.mark.parametrize("by", ["app", "chat"])
def test_read_more_does_not_read_a_check_whose_parts_were_not_made_as_one(ws, by):  # noqa: F811
    from enlens_claims import claimcheck

    hid = claimcheck.queue_check(ws, CLAIM, None, k=3, decompose=True, expand=False)
    claimcheck.set_note(ws, hid, "a note")
    claimcheck.stop_check(ws, hid)
    with pytest.raises(ValueError, match="Run it again"):
        if by == "app":
            claimcheck.continue_check(ws, hid, BaselineBackend(), "baseline")
        else:
            claimcheck.more_passages(ws, hid)
    assert claimcheck.to_run_again(ws, hid) and claimcheck.reopen(ws, hid, queue=True)
    assert ws.scalar("SELECT status FROM tasks WHERE task_id=?", (f"decompose:{hid}",)) == "pending"
