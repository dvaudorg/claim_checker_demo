"""Stop of a check, by either route (the app's own AI, or the queue of Claude Code): a check nothing of which was answered
is removed, one with an answer is kept with its unread parts marked stopped, and those can be run again. The job ends as
stopped by both routes. A document's AI setting that changes at the moment of Stop makes no difference."""
from __future__ import annotations

import json

import pytest

import fake_claude_code as fcc
import fake_servers
from test_app import CLAIM, _wait_until, api, home  # noqa: F401  (fixtures)

PARTS = [{"text": "Hydrogen production uses large amounts of fresh water.", "role": "mechanism"},
         {"text": "Water stress rises in arid regions.", "role": "outcome"}]


@pytest.fixture
def ws(home, corpus):  # noqa: F811
    from enlens_claims import ingest

    w = home.create_project("P")
    ingest.ingest(w, [corpus])
    home.update_settings({"allow_claude_code": True, "backend": "claude_code", "embed_backend": "off", "project": "P"})
    return w


def _queued(ws, **kw):
    from enlens_claims import claimcheck, taskqueue

    hid = claimcheck.queue_check(ws, CLAIM, None, **{"parts": PARTS, "expand": False, "k": 3, **kw})
    taskqueue.advance(ws)
    return hid


def _answer_one(ws):
    """Claude Code answers the first check task that waits: one part of the check."""
    from enlens_claims import tasks

    t = ws.query("SELECT task_id, payload_json FROM tasks WHERE kind='check' AND status='pending' "
                 "AND access IS NOT 'local' ORDER BY rowid")[0]
    words = json.loads(t["payload_json"])["passages"][0]["text"].split()
    ans = {"evidence": [{"passage": 1, "verdict": "supports", "confidence": 0.8, "quote": " ".join(words[:8])}],
           "rationale": "The first passage states it."}
    ok, problems = tasks.ingest_result(ws, t["task_id"], ans, "sonnet", route="Claude Code", helper="enlens-checker",
                                       unheld=True)
    assert ok, problems
    return t["task_id"]


def _stopped_whole(ws, **kw):
    """A check of one part, stopped before anything in it was read; a note keeps it."""
    from enlens_claims import claimcheck

    hid = _queued(ws, **{"parts": None, **kw})
    claimcheck.set_note(ws, hid, "a note")
    assert claimcheck.stop_check(ws, hid) == {"kept": True, "stopped": 1}
    return hid


def _follow(ws, hids):
    """The job that follows checks by queue, with Stop pressed before it looks."""
    from enlens_claims.gui import server
    from enlens_claims.gui.api_common import Jobs
    from enlens_claims.gui.server import Tracker

    app, jobs = server.App.__new__(server.App), Jobs()

    def run(job):
        job.tracker = Tracker()
        job.cancel.set()
        app.follow_queued(job, ws, hids, job.tracker, poll=0.01)
        return {"hyp_id": hids[0]}

    job = jobs.start("check", CLAIM, "P", run, uses_model=False)
    _wait_until(lambda: job.finished is not None)
    return job


def _there(ws, hid):
    return bool(ws.scalar("SELECT 1 FROM hypotheses WHERE hyp_id=?", (hid,)))


def test_by_queue_a_check_with_a_part_answered_is_kept_and_says_so(ws):
    from enlens_claims import claimcheck, taskqueue

    hid = _queued(ws)
    _answer_one(ws)
    other = ws.scalar("SELECT task_id FROM tasks WHERE kind='check' AND status='pending'")
    job = _follow(ws, [hid])
    assert job.state == "cancelled" and _there(ws, hid)
    assert job.view()["result"] == {"kept": [hid], "stopped_parts": 1, "waiting_local": 0}
    r = claimcheck.hypothesis_result(ws, hid)
    assert [p["round_status"] for p in r["parts"]] == ["done", "stopped"]
    assert r["parts"][1]["status"] == "not_checked" and r["parts"][1]["ended"]["how"] == "stopped"
    assert not r["parts"][0].get("ended") and r["can_run_again"] is True and r["queue"] == "done"
    assert taskqueue.status(ws, "P")["waiting"] == 0 and taskqueue.advance(ws) == []
    row = claimcheck.history(ws)[0]
    assert row["ended_why"] and row["status"] != "waiting"
    # a helper that comes back late has nothing to answer: the task is not open any more
    from enlens_claims import tasks
    assert ws.scalar("SELECT queued FROM tasks WHERE task_id=?", (other,)) == 0
    with pytest.raises(Exception):  # noqa: B017 - refused, whichever words
        tasks.ingest_result(ws, other, {"judgements": []}, "sonnet", claim="late")


def test_by_queue_a_check_with_nothing_answered_is_removed(ws):
    hid = _queued(ws)
    job = _follow(ws, [hid])
    assert job.state == "cancelled" and not _there(ws, hid) and not (job.view()["result"] or {}).get("kept")
    assert not ws.scalar("SELECT COUNT(*) FROM tasks WHERE status IN ('pending', 'retry', 'stopped')")


@pytest.mark.parametrize("setting", ["none", "local"])
def test_a_setting_changed_as_stop_is_pressed_does_not_keep_an_unanswered_check(ws, setting):
    """The excerpts went to the person at the same look, so the check counted as ended and stayed in the list, unread."""
    from enlens_claims import access

    hid = _queued(ws)
    access.set_documents(ws, [d for (d,) in ws.query("SELECT doc_id FROM documents")], setting)
    job = _follow(ws, [hid])
    assert job.state == "cancelled" and not _there(ws, hid)


def test_a_setting_changed_as_stop_is_pressed_keeps_what_was_answered(ws):
    from enlens_claims import access

    hid = _queued(ws)
    tid = _answer_one(ws)
    access.set_documents(ws, [d for (d,) in ws.query("SELECT doc_id FROM documents")], "none")
    job = _follow(ws, [hid])
    assert job.state == "cancelled" and job.view()["result"]["kept"] == [hid]
    assert ws.scalar("SELECT status FROM tasks WHERE task_id=?", (tid,)) == "done"
    assert ws.scalar("SELECT COUNT(*) FROM results WHERE task_id=? AND valid=1", (tid,)) == 1


def test_a_check_answered_to_its_end_as_stop_is_pressed_is_done(ws):
    hid = _queued(ws)
    _answer_one(ws)
    _answer_one(ws)
    job = _follow(ws, [hid])
    assert job.state == "done" and _there(ws, hid)


def test_an_excerpt_the_person_judged_counts_as_an_answer(ws):
    from enlens_claims import access, claimcheck, taskqueue

    hid = _queued(ws)
    tid, payload = ws.query("SELECT task_id, payload_json FROM tasks WHERE kind='check' ORDER BY rowid")[0]
    x = json.loads(payload)["passages"][0]
    access.set_documents(ws, [x["doc_id"]], "none")   # kept from every AI: the person judges its excerpts
    assert taskqueue.advance(ws) == [hid]
    claimcheck.set_judgement(ws, tid.split(":")[1], x["passage_id"], "supports")
    job = _follow(ws, [hid])
    assert job.state == "cancelled" and _there(ws, hid)


def test_two_checks_one_answered_only_that_one_is_kept(ws):
    a = _queued(ws)
    _answer_one(ws)
    b = _queued(ws, parts=[{"text": "Birds nest in spring.", "role": None}, PARTS[1]])
    job = _follow(ws, [a, b])
    assert job.state == "cancelled" and _there(ws, a) and not _there(ws, b)
    assert job.view()["result"]["kept"] == [a]


def _stop_after(monkeypatch, n, press):
    """Press Stop, once, when `n` parts of a check by the app's own route have been read."""
    from enlens_claims import claimcheck

    real, seen, pressed = claimcheck._run_check, [], []

    def run(*a, **kw):
        if len(seen) == n and not pressed:
            pressed.append(1)
            press()
        out = real(*a, **kw)
        seen.append(1)
        return out

    monkeypatch.setattr(claimcheck, "_run_check", run)


@pytest.mark.parametrize("answered", [0, 1])
def test_by_the_apps_own_route_stop_keeps_the_same(api, corpus, monkeypatch, answered):  # noqa: F811
    srv, url = fake_servers.start("ollama")
    try:
        api("PUT", "/api/settings", {"backend": "ollama", "ollama_url": url, "ollama_model": fake_servers.FAKE_MODEL,
                                     "embed_backend": "off"})
        api("POST", "/api/projects", {"name": "P"})
        api.wait(api("POST", "/api/projects/P/ingest", {"ai_access": "cloud", "path": str(corpus)})[1]["job"]["id"])
        jid = []

        def press():
            _wait_until(lambda: jid)
            assert api("POST", f"/api/jobs/{jid[0]}/cancel")[0] == 200

        _stop_after(monkeypatch, answered, press)
        st, r = api("POST", "/api/projects/P/checks", {"text": CLAIM, "k": 3, "expand": False, "parts": PARTS})
        assert st == 200, r
        jid.append(r["job"]["id"])
        job = api.wait(jid[0])
        assert job["state"] == "cancelled", job
        rows = api("GET", "/api/projects/P/hypotheses")[1]["hypotheses"]
        if not answered:
            assert rows == [] and not (job.get("result") or {}).get("kept")
            return
        hid = rows[0]["hyp_id"]
        assert job["result"]["kept"] == [hid] and job["result"]["stopped_parts"] == 1
        h = api("GET", f"/api/projects/P/hypotheses/{hid}")[1]
        assert [p["round_status"] for p in h["parts"]] == ["done", "stopped"] and h["can_run_again"] is True
        first = h["parts"][0]["passages"]
        # run again: the part not read is read, the answered one is as it was
        asked = len(srv.requests)
        st, r = api("POST", f"/api/projects/P/hypotheses/{hid}/run-again", {})
        assert st == 200 and r["job"]["kind"] == "run-again", r
        assert api.wait(r["job"]["id"])["state"] == "done"
        h = api("GET", f"/api/projects/P/hypotheses/{hid}")[1]
        assert [p["round_status"] for p in h["parts"]] == ["done", "done"] and h["can_run_again"] is False
        assert h["parts"][0]["passages"] == first and len(srv.requests) > asked
        assert len(api("GET", "/api/projects/P/hypotheses")[1]["hypotheses"]) == 1
        assert api("POST", f"/api/projects/P/hypotheses/{hid}/run-again", {})[0] == 400
    finally:
        srv.shutdown()


def test_a_batch_stopped_by_the_apps_own_route_ends_as_stopped_and_keeps_the_finished_check(api, corpus, monkeypatch):  # noqa: F811
    srv, url = fake_servers.start("ollama")
    try:
        api("PUT", "/api/settings", {"backend": "ollama", "ollama_url": url, "ollama_model": fake_servers.FAKE_MODEL,
                                     "embed_backend": "off"})
        api("POST", "/api/projects", {"name": "P"})
        api.wait(api("POST", "/api/projects/P/ingest", {"ai_access": "cloud", "path": str(corpus)})[1]["job"]["id"])
        jid = []

        def press():
            _wait_until(lambda: jid)
            api("POST", f"/api/jobs/{jid[0]}/cancel")

        _stop_after(monkeypatch, 1, press)
        st, r = api("POST", "/api/projects/P/batches", {"items": [{"text": CLAIM}, {"text": PARTS[1]["text"]}], "k": 3,
                                                        "expand": False, "decompose": False})
        assert st == 200, r
        jid.append(r["job"]["id"])
        job = api.wait(jid[0])
        rows = api("GET", "/api/projects/P/hypotheses")[1]["hypotheses"]
        assert job["state"] == "cancelled" and [x["hyp_id"] for x in rows] == job["result"]["checked"] and len(rows) == 1
    finally:
        srv.shutdown()


def test_the_command_line_and_the_panel_keep_an_answered_check_too(ws, capsys):
    from enlens_claims import claimcheck, cli

    hid = _queued(ws)
    _answer_one(ws)
    empty = _queued(ws, parts=[{"text": "Birds nest in spring.", "role": None}, PARTS[1]])
    assert cli.main(["--ws", str(ws.root), "queue", "withdraw"]) == 0
    capsys.readouterr()
    assert _there(ws, hid) and not _there(ws, empty)
    assert [p["round_status"] for p in claimcheck.hypothesis_result(ws, hid)["parts"]] == ["done", "stopped"]


def test_the_panels_withdraw_keeps_an_answered_check(api, home, corpus):  # noqa: F811
    from enlens_claims import ingest

    w = home.create_project("P")
    ingest.ingest(w, [corpus])
    api("PUT", "/api/settings", {"allow_claude_code": True, "backend": "claude_code", "embed_backend": "off"})
    hid = _queued(w)
    _answer_one(w)
    st, r = api("POST", "/api/projects/P/queue/withdraw", {"kind": "check"})
    assert st == 200 and r["checks_removed"] == 0 and _there(w, hid)


def test_run_again_by_queue_asks_only_for_the_part_not_read(ws):
    from enlens_claims import claimcheck, taskqueue

    hid = _queued(ws)
    _answer_one(ws)
    _follow(ws, [hid])
    kept = claimcheck.hypothesis_result(ws, hid)["parts"][0]["passages"]
    assert claimcheck.reopen(ws, hid, queue=True)
    taskqueue.advance(ws)
    assert taskqueue.status(ws, "P")["waiting"] == 1
    fcc.run("P", tools=fcc.DirectTools())
    r = claimcheck.hypothesis_result(ws, hid)
    assert [p["round_status"] for p in r["parts"]] == ["done", "done"] and r["queue"] == "done"
    assert r["parts"][0]["passages"] == kept and not r["can_run_again"] and not claimcheck.history(ws)[0]["ended_why"]


def test_a_check_run_again_and_stopped_is_never_removed(ws):
    from enlens_claims import claimcheck, taskqueue
    from enlens_claims.gui import server
    from enlens_claims.gui.api_common import Jobs
    from enlens_claims.gui.server import Tracker

    hid = _stopped_whole(ws)
    assert _there(ws, hid) and claimcheck.reopen(ws, hid, queue=True)
    taskqueue.advance(ws)
    app, jobs = server.App.__new__(server.App), Jobs()

    def run(job):
        job.tracker = Tracker()
        job.cancel.set()
        app.follow_queued(job, ws, [hid], job.tracker, poll=0.01)

    job = jobs.start("run-again", CLAIM, "P", run, uses_model=False)
    _wait_until(lambda: job.finished is not None)
    assert job.state == "cancelled" and _there(ws, hid) and claimcheck.to_run_again(ws, hid)


def test_an_excerpt_of_a_stopped_part_can_be_judged(api, home, corpus):  # noqa: F811
    """The page shows it with the judgement buttons; the app answered that it did not know the excerpt."""
    from enlens_claims import claimcheck, ingest

    w = home.create_project("P")
    ingest.ingest(w, [corpus])
    api("PUT", "/api/settings", {"allow_claude_code": True, "backend": "claude_code", "embed_backend": "off"})
    hid = _queued(w)
    _answer_one(w)
    claimcheck.stop_check(w, hid)
    p = api("GET", f"/api/projects/P/hypotheses/{hid}")[1]["parts"][1]
    x = p["passages"][0]["passage_id"]
    assert api("PUT", f"/api/projects/P/claims/{p['claim_id']}/judgements/{x}", {"verdict": "supports"})[0] == 200
    got = {q["passage_id"]: q for q in api("GET", f"/api/projects/P/hypotheses/{hid}")[1]["parts"][1]["passages"]}
    assert got[x]["user_verdict"] == "supports" and got[x]["judged_by"] == "you"


# ---- a check that has ended is not Stop's to touch ----------------------------------------------------------------------
NOWHERE = "Zebras xylophone quokka"


def _ended_check(ws, how, monkeypatch):
    """A check that ended before Stop: nothing matched, its excerpts wait for the person, or a step of it failed."""
    from enlens_claims import access, claimcheck, taskqueue

    if how == "nothing matched":
        return claimcheck.queue_check(ws, NOWHERE, None, k=3, expand=False)
    if how == "for the person":
        docs = [d for (d,) in ws.query("SELECT doc_id FROM documents")]
        hid = claimcheck.queue_check(ws, CLAIM, None, k=3, expand=False)
        access.set_documents(ws, docs, "none")
        taskqueue.advance(ws)
        access.set_documents(ws, docs, "cloud")
        return hid
    from test_hunt3_failed_steps import _breaks

    mend = _breaks(monkeypatch, error=RuntimeError("x"))
    hid = claimcheck.queue_check(ws, CLAIM, None, k=3, expand=False)
    mend()
    return hid


@pytest.mark.parametrize("how", ["nothing matched", "for the person", "failed"])
def test_stop_on_a_list_keeps_the_checks_that_had_ended_and_names_them(ws, monkeypatch, how):
    from enlens_claims import claimcheck

    a = _ended_check(ws, how, monkeypatch)
    before = claimcheck.hypothesis_result(ws, a)
    assert before["queue"] == "done"
    b = claimcheck.queue_check(ws, PARTS[1]["text"], None, k=3, expand=False)
    job = _follow(ws, [a, b])
    assert job.state == "cancelled" and _there(ws, a) and not _there(ws, b)
    assert job.view()["result"]["kept"] == [a] and job.view()["result"]["stopped_parts"] == 0
    assert claimcheck.hypothesis_result(ws, a) == before


def test_a_check_that_ends_at_the_very_look_that_sees_stop_is_kept(ws):
    from enlens_claims import claimcheck

    a = claimcheck.queue_check(ws, NOWHERE, None, k=3)   # waits for its search words
    with ws.connect() as cx:
        cx.execute("UPDATE tasks SET status='failed' WHERE kind='expand'")
    b = claimcheck.queue_check(ws, CLAIM, None, k=3, expand=False)
    job = _follow(ws, [a, b])
    assert job.state == "cancelled" and _there(ws, a) and not _there(ws, b) and job.view()["result"]["kept"] == [a]


def test_stop_on_a_list_through_the_app_says_which_checks_are_kept(api, home, corpus):  # noqa: F811
    from enlens_claims import ingest

    ingest.ingest(home.create_project("P"), [corpus])
    api("PUT", "/api/settings", {"allow_claude_code": True, "backend": "claude_code", "embed_backend": "off"})
    r = api("POST", "/api/projects/P/batches", {"items": [{"text": NOWHERE}, {"text": CLAIM}], "k": 3, "expand": False,
                                                "decompose": False})[1]
    _wait_until(lambda: api("GET", "/api/projects/P/queue")[1].get("waiting") == 1)
    api("POST", f"/api/jobs/{r['job']['id']}/cancel")
    job = api.wait(r["job"]["id"])
    rows = api("GET", "/api/projects/P/hypotheses")[1]["hypotheses"]
    assert job["state"] == "cancelled" and [x["text"] for x in rows] == [NOWHERE]
    assert job["result"]["checked"] == [rows[0]["hyp_id"]]


# ---- what a person wrote, and a check run again, keep a check -------------------------------------------------------------
def _wrote(ws, hid, what):
    from enlens_claims import claimcheck, nonscientific, researchlog

    if what == "note":
        claimcheck.set_note(ws, hid, "my long note")
    elif what == "setting":
        nonscientific.set_counting(ws, hid, True, "they are what it is about")
    else:
        researchlog.add(ws, "Why I ask this.", "check", hid)


@pytest.mark.parametrize("split", [False, True])
@pytest.mark.parametrize("what", ["note", "setting", "log"])
def test_a_check_a_person_wrote_something_on_is_kept(ws, what, split):
    from enlens_claims import claimcheck, taskqueue

    hid = claimcheck.queue_check(ws, CLAIM, None, k=3, expand=False, decompose=split)
    _wrote(ws, hid, what)
    assert claimcheck.stop_check(ws, hid)["kept"] and _there(ws, hid)
    row = claimcheck.history(ws)[0]
    assert row["hyp_id"] == hid and row["ended_why"] == "Stopped before it was read."
    assert claimcheck.reopen(ws, hid, queue=True) and taskqueue.advance(ws) == [hid]
    # the split that was asked for is asked for again
    assert bool(ws.scalar("SELECT 1 FROM tasks WHERE kind='decompose' AND status='pending'")) == split


@pytest.mark.parametrize("route", ["panel", "command line", "job"])
def test_a_check_run_again_is_kept_by_every_way_to_stop_it(api, home, corpus, monkeypatch, route):  # noqa: F811
    """Also after a restart of the app: the check itself says that it was run again, not the job that ran it."""
    from enlens_claims import claimcheck, cli, ingest, taskqueue
    from test_hunt3_failed_steps import _breaks

    w = home.create_project("P")
    ingest.ingest(w, [corpus])
    api("PUT", "/api/settings", {"allow_claude_code": True, "backend": "claude_code", "embed_backend": "off"})
    mend = _breaks(monkeypatch)
    hid = claimcheck.queue_check(w, CLAIM, None, k=3, expand=False)
    mend()
    assert claimcheck.reopen(w, hid, queue=True) and taskqueue.advance(w) == [hid]
    if route == "panel":
        assert api("POST", "/api/projects/P/queue/withdraw", {"kind": "check"})[1]["checks_removed"] == 0
    elif route == "job":
        assert _follow(w, [hid]).state == "cancelled"
    else:
        assert cli.main(["--ws", str(w.root), "queue", "withdraw"]) == 0
    assert _there(w, hid) and claimcheck.to_run_again(w, hid)


def test_a_part_taken_out_of_the_queue_beside_one_being_answered_is_stopped_not_unmatched(ws):
    """Remove leaves a check alone while a helper answers a part of it, but took its other parts' tasks away: such a part
    then read as "Nothing in your documents matched"."""
    from enlens_claims import claimcheck, taskqueue
    from enlens_claims.store import now

    hid = _queued(ws)
    first = ws.scalar("SELECT task_id FROM tasks WHERE kind='check' ORDER BY rowid")
    with ws.connect() as cx:
        cx.execute("UPDATE tasks SET claimed_by='h1', claimed_at=? WHERE task_id=?", (now(), first))
    assert taskqueue.checks_waiting_on(ws, "check") == []
    taskqueue.withdraw(ws, ["check"])
    with ws.connect() as cx:
        cx.execute("UPDATE tasks SET claimed_by=NULL, claimed_at=NULL WHERE task_id=?", (first,))
    _answer_one(ws)
    taskqueue.advance(ws)
    r = claimcheck.hypothesis_result(ws, hid)
    assert [p["round_status"] for p in r["parts"]] == ["done", "stopped"] and r["can_run_again"]


# ---- the page ----------------------------------------------------------------------------------------------------------
from _views import needs_node, run_views  # noqa: E402

PROBE = r"""
const row = (o) => ({ passage_id: o, doc_id: "d1", title: "Repair report", text: "Excerpt of the report.", quote: "Excerpt", quote_start: 0, quote_end: 7, verdict: "supports", ai_verdict: "supports",
  confidence: 0.9, counted: true, read_by: "claude-sonnet", ai_read: true, in_corpus: true, page: 3, round: 1, found_by: "keywords", my_verdict: null, user_verdict: null, my_note: "", user_note: "" });
// an excerpt of a stopped part: chosen, and read by nobody
const unread = (o) => ({ ...row(o), verdict: null, ai_verdict: null, confidence: null, counted: false, ai_read: false, read_by: "waiting", stopped: true, quote: null, quote_start: null, quote_end: null });
const part = (n, more) => ({ claim_id: "c" + n, part: n, claim: "Claim " + n, status: "supported", round_status: "done", rounds_info: [], passages: [row("p" + n)], ended: null, ...more });
const open_ = async (t, how, more) => {
  const posts = [];
  t.state({ settings: { backend: "claude_code", threshold: 0.6 } });
  t.answer(/^GET /, (body, path) => {
    const bare = path.split("?")[0];
    if (bare === "/api/state") return t.LIB.App.state;
    if (bare === "/api/jobs") return { jobs: [] };
    if (/\/api\/jobs\/j1$/.test(bare)) return { id: "j1", kind: "run-again", state: "running", progress: {} };
    if (/\/hypotheses\/h1$/.test(bare)) return { hyp_id: "h1", text: "Two claims", status: "supported", threshold: 0.6, options: {}, decomposed: true, model: "claude-sonnet", note: "", can_run_again: !!how,
      parts: [part(1), how ? part(2, { status: how === "failed" ? "failed" : "not_checked", round_status: how, passages: how === "stopped" ? [unread("p8"), unread("p9")] : [], ended: { how, why: "The reason in words." } }) : part(2)], ...more };
    if (/\/retractions$/.test(bare)) return { by_doc: {} };
    if (/\/unread$/.test(bare)) return { documents: [] };
    if (/\/queue$/.test(bare)) return { route: "claude_code", can_start: true, waiting: 0, being_answered: 0, runner: {} };
    if (/\/file$/.test(bare) || /sync-poller$/.test(bare)) return t.fail(404, "none");
    return {};
  });
  t.answer(/^POST .*run-again$/, (b, path) => { posts.push(path); return { job: { id: "j1", kind: "run-again", state: "running" } }; });
  await t.render("views/result.js", "renderResult", ["h1"], {}); await t.settle(50);
  return posts;
};
const again = (t) => t.view.querySelectorAll("button").filter((b) => /Run it again/.test(t.text(b)));
for (const how of ["stopped", "failed", null])
  await scenario(how || "whole", async (t) => {
    const posts = await open_(t, how);
    const all = t.text(t.view), said = /The reason in words\./.test(all), n = again(t).length;
    if (n) { again(t)[0].click(); await t.settle(50); }
    return { said, n, posts, all };
  });
await scenario("judged", async (t) => {   // one of the two the person has judged
  const mine = { ...unread("p8"), verdict: "refutes", user_verdict: "refutes", my_verdict: "refutes", reviewed: true, counted: true, judged_by: "you" };
  await open_(t, "stopped", { parts: [part(1), part(2, { status: "not_checked", round_status: "stopped", passages: [mine, unread("p9")], ended: { how: "stopped", why: "The reason in words." } })] });
  return t.text(t.view);
});
const waits = (o, more) => ({ ...unread(o), stopped: false, waiting_for_you: true, ...more });
const other = (o) => ({ ...row(o), verdict: null, ai_verdict: null, confidence: null, counted: false, quote: null, quote_start: null, quote_end: null });
const about = { "all wait": [waits("p8", { suggestion: { verdict: "partial" } }), waits("p9")], "one waits": [waits("p8"), other("p9")], "none waits": [other("p8"), other("p9")] };
for (const k of Object.keys(about)) await scenario(k, async (t) => {
  await open_(t, null, { parts: [part(1), part(2, { status: "unsupported", passages: about[k] })] });
  return t.text(t.view);
});
await scenario("person only", async (t) => {
  await open_(t, null, { model: null, person_only: true, options: { model: "opus", backend: "claude_code" } });
  return t.text(t.view.querySelector(".res-tech-grid"));
});
await scenario("the list", async (t) => {
  t.state({ settings: { backend: "claude_code", threshold: 0.6 } });
  const r = (id, more) => ({ hyp_id: id, claim_id: id, claim: "Claim " + id, text: "Claim " + id, status: "supported", status_text: "Supported", created_at: "2026-11-01T10:00:00", parts: 1, framework: "", code: "", ...more });
  t.answer(/^GET /, (b, path) => /\/hypotheses(\?|$)/.test(path) ? { hypotheses: [r("h1", { status: "failed", status_text: "Not finished", ended_why: "The framework is gone." }), r("h2", { ended_why: null })] } : path === "/api/state" ? t.LIB.App.state : path === "/api/jobs" ? { jobs: [] } : {});
  const { answersList } = await t.module("views/history.js");
  const box = document.createElement("div"); document.body.append(box);
  await answersList(box, {}); await t.settle(50);
  return { said: t.text(box).split("The framework is gone.").length - 1 };
});
"""


@needs_node
def test_the_page_says_why_a_part_was_not_read_and_runs_it_again(tmp_path):
    r = run_views(PROBE, tmp_path)
    for how in ("stopped", "failed"):
        assert r[how]["said"] and r[how]["n"] == 1, r
        assert len(r[how]["posts"]) == 1 and r[how]["posts"][0].endswith("/hypotheses/h1/run-again"), r
    assert not r["whole"]["said"] and (r["whole"]["n"], r["whole"]["posts"]) == (0, []), r
    # nobody read the excerpts of a stopped part, so the page says nothing of what they are about
    for how, n in (("stopped", "2 excerpts not read"), ("judged", "1 excerpt not read")):
        said = r[how] if how == "judged" else r[how]["all"]
        assert n in said and "is about this part" not in said and "not about this part" not in said, said
    # nor while an excerpt waits for somebody's judgement
    assert "None of the 2 excerpts read is about this part" in r["none waits"], r["none waits"]
    for k in ("all wait", "one waits"):
        assert "Awaiting manual review" in r[k] and "None of the" not in r[k], r[k]
    assert r["the list"]["said"] == 1, r
    # a check only a person judged names no model under Technical details (the model chosen for it stood there)
    assert "none: every excerpt is for a person to judge" in r["person only"] and "opus" not in r["person only"], r
