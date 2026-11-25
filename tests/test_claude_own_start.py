"""2026-11-25: work never goes to Claude Code already at work without its own Start (claudegate.py).

The owner started a hypothesis while Claude Code, started from the app for other work, was answering the project's
queue: the new check went to it at once, though only Check had been pressed. Now a job whose work reaches the queue
while something answers it keeps its tasks out (`tasks.wait_start`), says it waits for its Start, and goes on when the
person presses that Start (POST /queue/agent with {"job": id}) or the Start of the whole project.
"""
from __future__ import annotations

import fake_claude_code as fcc
from test_app import CLAIM, _wait_until, api, home  # noqa: F401  (fixtures)
from test_queue import Session, _project

from enlens_claims import claude_setup, taskqueue, tasks
from enlens_claims.claudegate import GATE, ClaudeGate
from enlens_claims.gui import server


def _held(ws, job_id=None) -> int:
    if job_id is None:
        return int(ws.scalar("SELECT COUNT(*) FROM tasks WHERE wait_start IS NOT NULL") or 0)
    return tasks.held_for(ws, job_id)


# ---------------------------------------------------------------------------------------------------------------------
# the task layer
# ---------------------------------------------------------------------------------------------------------------------
def test_a_waiting_gate_keeps_its_tasks_out_of_the_queue_even_for_the_connector(ws):
    gate = ClaudeGate("job1", answering=lambda: True)
    token = GATE.set(gate)
    try:
        with tasks.queueing(), ws.connect() as cx:
            tasks._insert_task(cx, "expand:h1", "expand", "sonnet", {"claim": "Repair cafés reduce waste."})
    finally:
        GATE.reset(token)
    assert gate.state == "wait"
    row = ws.query("SELECT queued, wait_start FROM tasks WHERE task_id='expand:h1'")[0]
    assert not row["queued"] and row["wait_start"] == "job1"
    assert taskqueue.status(ws)["waiting"] == 0 and taskqueue.next_tasks(ws)["claim"] is None
    # the connector (no job, no gate) moving checks on asks for it: it stays out
    with tasks.queueing(), ws.connect() as cx:
        assert tasks.mark_queued(cx, ["expand:h1"]) == 0
    assert _held(ws, "job1") == 1 and taskqueue.status(ws)["waiting"] == 0
    # its Start: into the queue
    assert tasks.release_held(ws, ["job1"]) == 1
    assert _held(ws) == 0 and taskqueue.status(ws)["waiting"] == 1


def test_nothing_answering_lets_the_work_in_as_before(ws):
    gate = ClaudeGate("job2", answering=lambda: False)
    token = GATE.set(gate)
    try:
        with tasks.queueing(), ws.connect() as cx:
            tasks._insert_task(cx, "expand:h2", "expand", "sonnet", {"claim": "Repair cafés reduce waste."})
    finally:
        GATE.reset(token)
    assert gate.state == "go" and _held(ws) == 0 and taskqueue.status(ws)["waiting"] == 1


def test_a_started_job_takes_a_task_another_job_kept(ws):
    waiting, started = ClaudeGate("a", answering=lambda: True), ClaudeGate("b", answering=lambda: False)
    token = GATE.set(waiting)
    try:
        with tasks.queueing(), ws.connect() as cx:
            tasks._insert_task(cx, "expand:h3", "expand", "sonnet", {"claim": "x"})
    finally:
        GATE.reset(token)
    token = GATE.set(started)
    try:
        with ws.connect() as cx:
            assert tasks.mark_queued(cx, ["expand:h3"]) == 1
    finally:
        GATE.reset(token)
    assert _held(ws) == 0 and taskqueue.status(ws)["waiting"] == 1


def test_the_wait_says_it_waits_for_its_start_and_stop_ends_it(ws, monkeypatch):
    import threading

    from enlens_claims.llm import BackendError

    monkeypatch.setattr(taskqueue, "QUEUE_POLL", 0.02)
    gate = ClaudeGate("job3", answering=lambda: True)
    seen: list[dict] = []
    stop = threading.Event()

    class Be:
        should_stop = staticmethod(stop.is_set)

        @staticmethod
        def progress(info):
            seen.append(info)

    def run():
        GATE.set(gate)
        with tasks.queueing(), ws.connect() as cx:
            tasks._insert_task(cx, "expand:h4", "expand", "sonnet", {"claim": "x"})
        try:
            taskqueue.wait_for(ws, "expand:h4", Be())
        except BackendError as e:
            seen.append({"stopped": str(e)})

    t = threading.Thread(target=run, daemon=True)
    t.start()
    _wait_until(lambda: any(i.get("gated") for i in seen))
    said = next(i for i in seen if i.get("gated"))
    assert said["text"] == "Waits for you to start Claude Code: 1 set of search words" and said["job"] == "job3"
    assert taskqueue.status(ws)["waiting"] == 0
    stop.set()
    t.join(5)
    assert seen[-1] == {"stopped": "Stopped."}


# ---------------------------------------------------------------------------------------------------------------------
# in the app: a check started while Claude Code answers the queue
# ---------------------------------------------------------------------------------------------------------------------
def test_a_check_started_while_claude_code_works_waits_for_its_own_start(api, corpus, monkeypatch):  # noqa: F811
    _project(api, corpus)
    monkeypatch.setattr(server.App, "app_run_going", lambda self, name: True)   # Claude Code is at work
    starts: list[str] = []
    monkeypatch.setattr(claude_setup, "start_run", lambda name, **kw: starts.append(name) or {"running": True})
    from enlens_claims import home as core

    ws = core.open_project("P")
    r = api("POST", "/api/projects/P/checks", {"text": CLAIM, "k": 3})[1]
    jid = r["job"]["id"]

    def says_it_waits():
        j = api("GET", f"/api/jobs/{jid}")[1]
        return (j.get("claude") or {}).get("gate") == "wait" and \
            ((j["progress"].get("model") or {}).get("plain") or "").startswith("Waits for you to start Claude Code")

    _wait_until(says_it_waits)
    assert _held(ws, jid) >= 1 and api("GET", "/api/projects/P/queue")[1]["waiting"] == 0
    assert next(j for j in api("GET", "/api/jobs")[1]["jobs"] if j["id"] == jid)["on_hold"] is True
    # the session already at work finds nothing of it, also after moving the project's checks on
    fcc.run("P", tools=fcc.DirectTools())
    taskqueue.after_store(ws, {"expand", "check"})
    assert _held(ws, jid) >= 1 and api("GET", f"/api/jobs/{jid}")[1]["state"] == "running"
    assert ws.scalar("SELECT COUNT(*) FROM results") == 0

    # its own Start: the agent is asked to start (it already runs: no second one), and its work enters the queue
    st, _r = api("POST", "/api/projects/P/queue/agent", {"job": jid})
    assert st == 200 and starts == ["P"]
    assert api("GET", f"/api/jobs/{jid}")[1]["claude"]["gate"] == "go" and _held(ws) == 0
    s = Session("P")
    s.start()
    try:
        j = api.wait(jid, timeout=90)
    finally:
        s.finish()
    assert j["state"] == "done" and j["result"]["status"] != "waiting", j
    assert not s.errors, s.errors


def test_the_projects_start_lets_every_waiting_job_in(api, corpus, monkeypatch):  # noqa: F811
    _project(api, corpus)
    monkeypatch.setattr(server.App, "app_run_going", lambda self, name: True)
    monkeypatch.setattr(claude_setup, "start_run", lambda name, **kw: {"running": True})
    from enlens_claims import home as core

    ws = core.open_project("P")
    a = api("POST", "/api/projects/P/checks", {"text": CLAIM, "k": 3})[1]["job"]["id"]
    b = api("POST", "/api/projects/P/checks", {"text": "Hydrogen needs fresh water.", "k": 3})[1]["job"]["id"]
    _wait_until(lambda: _held(ws, a) and _held(ws, b))
    # the Start of the first job lets only its own work in
    assert api("POST", "/api/projects/P/queue/agent", {"job": a})[0] == 200
    assert _held(ws, a) == 0 and _held(ws, b) >= 1
    assert api("GET", f"/api/jobs/{b}")[1]["claude"]["gate"] == "wait"
    # the sidebar's Start (no job) lets every job's in
    assert api("POST", "/api/projects/P/queue/agent", {})[0] == 200
    assert _held(ws) == 0 and api("GET", f"/api/jobs/{b}")[1]["claude"]["gate"] == "go"
    for j in (a, b):
        assert api("POST", f"/api/jobs/{j}/cancel")[0] == 200
        api.wait(j)


def test_a_check_started_while_nothing_answers_goes_to_the_queue_as_before(api, corpus, monkeypatch):  # noqa: F811
    _project(api, corpus)
    monkeypatch.setattr(server.App, "app_run_going", lambda self, name: False)
    r = api("POST", "/api/projects/P/checks", {"text": CLAIM, "k": 3})[1]
    _wait_until(lambda: api("GET", "/api/projects/P/queue")[1].get("waiting") == 1)
    assert api("GET", f"/api/jobs/{r['job']['id']}")[1]["claude"]["gate"] == "go"
    assert api("POST", f"/api/jobs/{r['job']['id']}/cancel")[0] == 200
    api.wait(r["job"]["id"])


def test_work_kept_for_a_job_that_has_gone_enters_the_queue_once_nothing_runs(ws):
    with ws.connect() as cx:
        tasks._insert_task(cx, "expand:h5", "expand", "sonnet", {"claim": "x"})
        cx.execute("UPDATE tasks SET wait_start='gone', queued=0 WHERE task_id='expand:h5'")
        cx.execute("INSERT INTO check_holds(hyp_id, job_id) VALUES ('h5', 'gone')")
    assert tasks.stale_held(ws, {"alive"}) == ["gone"] and tasks.stale_held(ws, {"gone"}) == []
    assert tasks.release_held(ws, ["gone"]) == 1
    assert _held(ws) == 0 and not ws.scalar("SELECT COUNT(*) FROM check_holds")
    assert taskqueue.status(ws)["waiting"] == 1


def test_a_task_already_marked_as_queued_is_taken_out_for_the_hold(ws):
    with tasks.queueing(), ws.connect() as cx:   # a failed task asked for again, still marked as in the queue
        tasks._insert_task(cx, "second:x", "expand", "sonnet", {"claim": "x"})
    assert taskqueue.status(ws)["waiting"] == 1
    token = GATE.set(ClaudeGate("j9", answering=lambda: True))
    try:
        with ws.connect() as cx:
            tasks.mark_queued(cx, ["second:x"])
    finally:
        GATE.reset(token)
    assert _held(ws, "j9") == 1 and taskqueue.status(ws)["waiting"] == 0 and taskqueue.next_tasks(ws)["claim"] is None


def test_stop_before_its_start_takes_the_kept_tasks_away(ws):
    token = GATE.set(ClaudeGate("j10", answering=lambda: True))
    try:
        with tasks.queueing(), ws.connect() as cx:
            tasks._insert_task(cx, "expand:h6", "expand", "sonnet", {"claim": "x"})
    finally:
        GATE.reset(token)
    assert tasks.drop_held(ws, "j10") == 1
    assert not ws.scalar("SELECT COUNT(*) FROM tasks WHERE task_id='expand:h6'")


def test_the_connector_moving_a_kept_check_on_keeps_its_new_tasks_out(home, corpus):  # noqa: F811
    """The review's case: Claude Code answered a task of a kept check (it reached the queue a moment before the hold),
    and the connector, in Claude Code's program with no job and no gate, moves the check on: the excerpts it hands
    out next are kept for the job's Start too."""
    from enlens_claims import claimcheck, ingest, routing

    ws = home.create_project("Demo")
    ingest.ingest(ws, [corpus])
    home.update_settings({"allow_claude_code": True, "backend": "claude_code"})
    token = GATE.set(ClaudeGate("jc", answering=lambda: True))
    try:
        with tasks.queueing():
            hid = claimcheck.queue_check(ws, CLAIM, routing.from_settings(home.load_settings()), k=3)
    finally:
        GATE.reset(token)
    assert ws.scalar("SELECT job_id FROM check_holds WHERE hyp_id=?", (hid,)) == "jc"
    assert _held(ws, "jc") == 1 and taskqueue.status(ws)["waiting"] == 0
    # the search words got through (the race): Claude Code answers them, and the connector moves the check on
    with ws.connect() as cx:
        cx.execute("UPDATE tasks SET wait_start=NULL, queued=1, queued_at='2026-01-01' WHERE wait_start='jc'")
    fcc.run("Demo", tools=fcc.DirectTools())
    kinds = {r[0] for r in ws.query("SELECT DISTINCT kind FROM tasks WHERE wait_start='jc'")}
    assert kinds == {"check"}, kinds
    assert not ws.scalar("SELECT COUNT(*) FROM results WHERE kind='check'")
    assert claimcheck.hypothesis_result(ws, hid)["status"] == "waiting"
    # its Start: the check goes on to the end
    tasks.release_held(ws, ["jc"])
    fcc.run("Demo", tools=fcc.DirectTools())
    assert claimcheck.hypothesis_result(ws, hid)["queue"] == "done"


# ---------------------------------------------------------------------------------------------------------------------
# the page: the job's Claude panel has its own Start while Claude Code works on other work
# ---------------------------------------------------------------------------------------------------------------------
GATED_PROBE = r"""
const L = await import(LIB);
const { aiRun } = await import(LIB.replace(/lib\.js$/, "views/progress.js"));
L.App.state = { settings: { backend: "claude_code" }, project: "p" };
L.App.project = "p";
const posted = [];
const answer = globalThis.fetch;
globalThis.fetch = async (url, opts = {}) => {
  if ((opts.method || "GET") === "POST") posted.push({ url: String(url), body: JSON.parse(opts.body || "{}") });
  return answer(url, opts);
};
// Claude Code, started from the app, is at work on other work of the project (QUEUE.runner.running)
const qWords = { waiting: 1, being_answered: 0, command: "/enlens-run p", privacy: null, gated: true,
  text: "Waits for you to start Claude Code: 1 set of search words" };
const job = (gate) => ({ id: "j7", kind: "check", state: "running", seconds: 5, queue: true, claude: { gate },
  progress: { model: { phase: "queue", queue: qWords } } });
const panel = aiRun({ size: "compact", title: "Checking", noun: "excerpt" });
document.body.appendChild(panel.el);
panel.update(job("wait")); await tick(); await tick();
const out = { text: panel.sides.cloud.textContent, start: !!find(panel.sides.cloud, "Start Claude Code"),
  stop: !!find(panel.sides.cloud, "Stop Claude Code") };
find(panel.sides.cloud, "Start Claude Code").click();
for (let i = 0; i < 10; i++) await tick();
out.posted = posted;
// its Start was pressed: the job now says go, and the panel shows Claude Code at work on it
panel.update(job("go")); await tick(); await tick();
out.after = { start: !!find(panel.sides.cloud, "Start Claude Code"), stop: !!find(panel.sides.cloud, "Stop Claude Code") };
console.log(JSON.stringify(out));
process.exit(0);
"""


def test_the_panel_of_a_held_job_has_its_own_start(tmp_path):
    import pytest
    from _fakedom import NODE, run
    from test_ai_run_panel_fixes import MORE_DOM

    if not NODE:
        pytest.skip("node is not installed")
    out = run(MORE_DOM + GATED_PROBE, tmp_path)
    assert out["start"] and not out["stop"], out
    assert "Waits for you to start Claude Code" in out["text"] and "already at work" in out["text"], out
    assert [p for p in out["posted"] if p["url"].endswith("/queue/agent")][0]["body"]["job"] == "j7", out
    assert out["after"] == {"start": False, "stop": True}, out


def test_the_projects_start_decides_nothing_for_a_job_whose_work_has_not_come(home, monkeypatch):  # noqa: F811
    import threading

    from test_app import Api

    from enlens_claims.gui.api_common import Job
    from enlens_claims.gui.server import make_server

    monkeypatch.setattr(claude_setup, "start_run", lambda name, **kw: {"running": True})
    srv, app = make_server("127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        api = Api(f"http://127.0.0.1:{srv.server_address[1]}", app.token)
        assert api("PUT", "/api/settings", {"allow_claude_code": True, "backend": "claude_code"})[0] == 200
        assert api("POST", "/api/projects", {"name": "P"})[0] == 200
        later, waiting = Job("check", "Not in the queue yet", "P"), Job("check", "Kept", "P")
        later.claude_gate = ClaudeGate(later.id, answering=lambda: True)
        waiting.claude_gate = ClaudeGate(waiting.id, answering=lambda: True)
        assert waiting.claude_gate.holds()
        app.jobs.jobs.update({later.id: later, waiting.id: waiting})
        assert api("POST", "/api/projects/P/queue/agent", {})[0] == 200
        assert later.claude_gate.state == "auto" and waiting.claude_gate.state == "go"
    finally:
        srv.shutdown()
        srv.server_close()
