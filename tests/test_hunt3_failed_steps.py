"""A check by queue whose next step fails is marked failed, with the reason on the Results list, and can be run again; the
others move on, one that was deleted is passed over without a word, and the reason never holds a document's text."""
from __future__ import annotations

import json
import sqlite3

import pytest

import fake_claude_code as fcc
from test_app import CLAIM, api, home  # noqa: F401  (fixtures)
from test_hunt3_stopped_checks import PARTS, _answer_one, _queued, _there, ws  # noqa: F401  (a fixture)

SECRET = "Quinces ripen behind the vicarage wall"


def _breaks(monkeypatch, wrong=lambda text: True, error=None):
    """Choosing the excerpts of the parts `wrong` names raises an error that quotes a document."""
    from enlens_claims import claimcheck

    real = claimcheck.rank_passages

    def rank(ws, text, *a, **kw):
        if wrong(text):
            raise error or KeyError(SECRET)
        return real(ws, text, *a, **kw)

    monkeypatch.setattr(claimcheck, "rank_passages", rank)
    return lambda: monkeypatch.setattr(claimcheck, "rank_passages", real)


def _at_the_search(ws):
    """A check whose search words were asked for in vain: its next step chooses the excerpts."""
    from enlens_claims import claimcheck

    hid = claimcheck.queue_check(ws, CLAIM, None, k=3)
    with ws.connect() as cx:
        assert cx.execute("UPDATE tasks SET status='failed' WHERE kind='expand'").rowcount == 1
    return hid


@pytest.mark.parametrize("error", [KeyError(SECRET), ValueError(SECRET), RuntimeError(SECRET)])
def test_a_step_that_fails_marks_the_check_failed_with_the_reason_and_it_can_be_run_again(ws, monkeypatch, error):  # noqa: F811
    from enlens_claims import claimcheck, taskqueue

    mend = _breaks(monkeypatch, error=error)
    hid = _queued(ws, parts=None)
    assert taskqueue.advance(ws) == []
    row = claimcheck.history(ws)[0]
    assert row["status"] == "failed" and type(error).__name__ in row["ended_why"]
    r = claimcheck.hypothesis_result(ws, hid)
    assert r["queue"] == "done" and r["can_run_again"] and r["parts"][0]["ended"] == {"how": "failed", "why": row["ended_why"]}
    everything = "\n".join(str(tuple(x)) for t in ("tasks", "user_claims", "hypotheses", "results") for x in ws.query(f"SELECT * FROM {t}"))
    assert SECRET not in everything + json.dumps(r) + json.dumps(row)
    assert taskqueue.status(ws, "P")["waiting"] == 0
    mend()
    assert claimcheck.reopen(ws, hid, queue=True) and taskqueue.advance(ws) == [hid]
    fcc.run("P", tools=fcc.DirectTools())
    row = claimcheck.history(ws)[0]
    assert row["status"] == "supported" and not row["ended_why"] and len(claimcheck.history(ws)) == 1


def test_one_failing_check_does_not_hold_the_others(ws, monkeypatch):  # noqa: F811
    from enlens_claims import claimcheck, taskqueue

    _breaks(monkeypatch, lambda text: "Hydrogen production" in text, RuntimeError(SECRET))
    bad = claimcheck.queue_check(ws, PARTS[0]["text"], None, k=3, expand=False)
    good = claimcheck.queue_check(ws, PARTS[1]["text"], None, k=3, expand=False)
    assert taskqueue.advance(ws) == [good]
    assert claimcheck.hypothesis_result(ws, bad)["status"] == "failed"
    fcc.run("P", tools=fcc.DirectTools())
    assert claimcheck.hypothesis_result(ws, good)["queue"] == "done"


def test_one_failing_part_does_not_hold_the_other_parts(ws, monkeypatch):  # noqa: F811
    from enlens_claims import claimcheck, taskqueue

    mend = _breaks(monkeypatch, lambda text: "Hydrogen production" in text)
    hid = _queued(ws)
    assert taskqueue.advance(ws) == [hid]
    _answer_one(ws)
    taskqueue.advance(ws)
    r = claimcheck.hypothesis_result(ws, hid)
    assert [p["round_status"] for p in r["parts"]] == ["failed", "done"] and r["queue"] == "done"
    mend()
    assert len(claimcheck.reopen(ws, hid, queue=True)) == 1
    taskqueue.advance(ws)
    _answer_one(ws)
    taskqueue.advance(ws)
    assert [p["round_status"] for p in claimcheck.hypothesis_result(ws, hid)["parts"]] == ["done", "done"]


def test_a_step_before_the_parts_are_made_that_fails_is_said_too(ws, monkeypatch):  # noqa: F811
    from enlens_claims import claimcheck, taskqueue

    real = claimcheck.new_claim

    def broken(*a, **kw):
        raise ValueError(SECRET)

    hid = claimcheck.queue_check(ws, CLAIM, None, k=3, decompose=True, expand=False)
    if ws.scalar("SELECT COUNT(*) FROM tasks WHERE kind='decompose'"):
        with ws.connect() as cx:
            cx.execute("UPDATE tasks SET status='failed' WHERE kind='decompose'")
    monkeypatch.setattr(claimcheck, "new_claim", broken)
    assert taskqueue.advance(ws) == []
    row = claimcheck.history(ws)[0]
    assert row["hyp_id"] == hid and row["status"] == "failed" and row["ended_why"] and SECRET not in row["ended_why"]
    monkeypatch.setattr(claimcheck, "new_claim", real)
    claimcheck.reopen(ws, hid, queue=True)
    assert taskqueue.advance(ws) == [hid]
    fcc.run("P", tools=fcc.DirectTools())
    assert claimcheck.history(ws)[0]["status"] == "supported"


def test_a_check_deleted_meanwhile_is_passed_over_without_a_word(ws, monkeypatch):  # noqa: F811
    from enlens_claims import claimcheck, taskqueue

    hid = _at_the_search(ws)

    def gone(*a, **kw):
        claimcheck.delete_hypothesis(ws, hid, unmade=True)
        raise KeyError(hid)

    monkeypatch.setattr(claimcheck, "rank_passages", gone)
    assert taskqueue.advance(ws) == [] and not _there(ws, hid)
    for table in ("user_claims", "tasks"):
        assert not ws.scalar(f"SELECT COUNT(*) FROM {table}"), table


def test_a_busy_database_is_no_fault_of_the_check(ws, monkeypatch):  # noqa: F811
    from enlens_claims import claimcheck

    hid = _at_the_search(ws)
    mend = _breaks(monkeypatch, error=sqlite3.OperationalError("database is locked"))
    with pytest.raises(sqlite3.OperationalError):
        claimcheck.advance_queued(ws)
    assert claimcheck.hypothesis_result(ws, hid)["status"] == "waiting"
    mend()
    assert claimcheck.advance_queued(ws) == [hid]


def test_run_again_through_the_app_by_queue(api, home, corpus, monkeypatch):  # noqa: F811
    from enlens_claims import claimcheck, ingest
    from test_app import _wait_until

    w = home.create_project("P")
    ingest.ingest(w, [corpus])
    api("PUT", "/api/settings", {"allow_claude_code": True, "backend": "claude_code", "embed_backend": "off"})
    mend = _breaks(monkeypatch)
    r = api("POST", "/api/projects/P/checks", {"text": CLAIM, "k": 3, "expand": False})[1]
    hid = api.wait(r["job"]["id"])["result"]["hyp_id"]
    row = api("GET", "/api/projects/P/hypotheses")[1]["hypotheses"][0]
    assert row["status"] == "failed" and row["ended_why"]
    mend()
    st, r = api("POST", f"/api/projects/P/hypotheses/{hid}/run-again", {})
    assert st == 200 and r["job"]["kind"] == "run-again" and r["job"]["scope"] == hid, r
    assert api("POST", f"/api/projects/P/hypotheses/{hid}/run-again", {})[1]["job"]["id"] == r["job"]["id"]
    _wait_until(lambda: api("GET", "/api/projects/P/queue")[1].get("waiting") == 1)
    fcc.run("P", tools=fcc.DirectTools())
    assert api.wait(r["job"]["id"])["state"] == "done"
    assert claimcheck.history(w)[0]["status"] == "supported"


# ---- the search server -----------------------------------------------------------------------------------------------
@pytest.fixture
def by_meaning(ws, home, monkeypatch):  # noqa: F811
    """A project searched by meaning, two checks at the search, and the stand-in for the embedding server."""
    import fake_servers
    from enlens_claims import claimcheck, embed

    monkeypatch.setattr(claimcheck, "_SEARCH_OFF", {}, raising=False)
    srv, url = fake_servers.start("ollama")
    home.update_settings({"embed_backend": "ollama", "ollama_url": url, "embed_model": fake_servers.FAKE_EMBED})
    emb = home.make_embedder(home.load_settings())
    embed.build(ws, emb)
    hids = [claimcheck.queue_check(ws, CLAIM, None, k=3, embed_model=emb.model) for _ in range(2)]
    with ws.connect() as cx:
        cx.execute("UPDATE tasks SET status='failed' WHERE kind='expand'")
    yield srv, url, hids
    try:
        srv.shutdown()
        srv.server_close()
    except OSError:
        pass


def test_a_search_server_that_is_off_is_no_fault_of_the_check(ws, by_meaning, monkeypatch):  # noqa: F811
    import fake_servers
    from enlens_claims import claimcheck, embed, taskqueue

    srv, url, hids = by_meaning
    words = claimcheck.queue_check(ws, PARTS[0]["text"], None, k=3)   # one that searches by words alone
    with ws.connect() as cx:
        cx.execute("UPDATE tasks SET status='failed' WHERE kind='expand'")
    srv.shutdown()
    srv.server_close()
    asked, real = [], embed.query_vector
    monkeypatch.setattr(embed, "query_vector", lambda *a: (asked.append(1), real(*a))[1])
    assert set(taskqueue.advance(ws)) == {*hids, words}
    assert len(asked) == 1   # one try per look, whatever waits for it; none again for a moment
    assert set(taskqueue.advance(ws)) == {*hids, words} and len(asked) == 1
    rows = {r["hyp_id"]: r for r in claimcheck.history(ws)}
    assert all(r["status"] == "waiting" and not r["ended_why"] for r in rows.values())
    assert [claimcheck.queue_stage(ws, h)["step"] for h in (*hids, words)] == ["rank", "rank", "grade"]
    # there again: the checks go on, by meaning too
    back = fake_servers.start("ollama")[0]
    monkeypatch.setattr(claimcheck, "SEARCH_AGAIN", 0)
    from enlens_claims import home as h
    h.update_settings({"ollama_url": f"http://127.0.0.1:{back.server_address[1]}"})
    try:
        taskqueue.advance(ws)
        assert claimcheck.queue_stage(ws, hids[0])["step"] == "grade"
        found = json.loads(ws.scalar("SELECT payload_json FROM tasks WHERE task_id=?", (f"check:{hids[0]}",)))["passages"]
        assert any(p["found_by"] != "keywords" for p in found)
    finally:
        back.shutdown()
        back.server_close()


def test_the_job_says_that_the_search_server_is_off_and_goes_on_waiting(ws, by_meaning):  # noqa: F811
    from enlens_claims.gui import server
    from enlens_claims.gui.api_common import Jobs
    from enlens_claims.gui.server import Tracker
    from test_app import _wait_until

    srv, _url, hids = by_meaning
    srv.shutdown()
    srv.server_close()
    app, jobs = server.App.__new__(server.App), Jobs()

    def run(job):
        job.tracker = Tracker()
        app.follow_queued(job, ws, hids, job.tracker, poll=0.01)

    job = jobs.start("check", CLAIM, "P", run, uses_model=False)
    try:
        _wait_until(lambda: "search by meaning" in json.dumps(job.view()))
        assert job.finished is None and "Waiting for the server of search by meaning" in json.dumps(job.view())
    finally:
        job.cancel.set()
        _wait_until(lambda: job.finished is not None)


@pytest.mark.parametrize("answer, said", [
    ((404, "model 'fake-embed:latest' not found, try pulling it first"), "fake-embed"),
    ((401, SECRET), "refused")])
def test_a_search_model_that_is_not_there_says_failed_and_what_to_do(ws, by_meaning, monkeypatch, answer, said):  # noqa: F811
    import io
    from urllib.error import HTTPError

    from enlens_claims import claimcheck, embed, taskqueue

    def refuse(req, timeout=None):
        raise HTTPError(req.full_url, answer[0], "no", {}, io.BytesIO(json.dumps({"error": answer[1]}).encode()))

    monkeypatch.setattr(embed, "local_urlopen", refuse)
    assert taskqueue.advance(ws) == []
    for r in claimcheck.history(ws):
        assert r["status"] == "failed" and said in r["ended_why"] and "Run it again" in r["ended_why"]
        assert "Settings" in r["ended_why"] and SECRET not in r["ended_why"]


def test_a_busy_database_is_tried_once_per_look(ws, monkeypatch):  # noqa: F811
    """Every waiting check was tried in turn, each for up to a minute, and Stop was not seen meanwhile."""
    from enlens_claims import claimcheck

    for _ in range(3):
        claimcheck.queue_check(ws, CLAIM, None, k=3)
    tried = []

    def busy(*a, **kw):
        tried.append(1)
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(claimcheck, "_advance_one", busy)
    with pytest.raises(sqlite3.OperationalError):
        claimcheck.advance_queued(ws)
    assert len(tried) == 1
