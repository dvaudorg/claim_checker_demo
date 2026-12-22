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


# ---- a left round of a part that was answered ------------------------------------------------------------------------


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
