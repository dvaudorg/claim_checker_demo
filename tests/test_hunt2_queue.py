"""Phase 2, the mixed-run machine (tests/test_queue_journey.py): what it found (Q1 to Q3, fixed) and what reading the
code around its findings made suspect (S1 to S7), as plain tests.

Q1 a check prepared on the command line (no job of the app follows it) was stranded, waiting for ever, when a cloud document of
   its round turned local or none: the hand-over to the person lived in the app's follower only (now in `_advance_one`).
Q2 Stop on a job took every waiting task of the job's kinds queued since it started, another job's too (now only the ids the
   job itself put in the queue: `tasks.queued_by`).
Q3 the job of a check made by the app's backend kept counting excerpts at its local gate that Judge it myself or Read them now
   had taken elsewhere, and never ended (now the gate item carries a `still` test).
The machine's program for each is also here, pasted, with no exemption left to excuse it (`KNOWN` is empty).
"""
from __future__ import annotations

import json
import time

import pytest

import test_queue_journey as tqj
from test_queue_journey import QueueJourney, _queue_clean_up  # noqa: F401  (the fixture puts a failed program's server away)


# ---------------------------------------------------------------------------------------------------------------------
# Q1 (P3 every check settles): manual/privacy.md 166: "A check that was waiting for Claude Code when a document's setting
# changed stops waiting and says so: its excerpts are then for the local model or for you."
# ---------------------------------------------------------------------------------------------------------------------
def _judge_in_d(state, chk) -> None:
    """The person judges the excerpt of the No-AI document d (the round's `:person` part): from then on that part is never grown."""
    ids = {x["passage_id"] for x in state.payload_of(f"check:{chk.claims[0]}:person")["passages"]}
    p = state.page(chk.hyp)["parts"][0]
    it = next(i for i in p["passages"] if i["passage_id"] in ids and tqj.marker_in(i["text"], "kelp"))
    state.judge_item(chk, p, it, "kelp", "supports")


def test_q1_a_check_prepared_on_the_command_line_stops_waiting_when_a_document_turns_local():
    """The round of this corpus holds an answered `:person` part (document d is No AI), so the flipped part goes whole to the
    person, and the job-less check does not wait for ever ("whole", said in its `moved_out`)."""
    state = QueueJourney()
    state.team()
    chk = state.start_check("kelp", 1, False, "cli")                  # `enlens prepare check`: its round waits in the queue
    assert state.status_of(chk.hyp) == "waiting"
    _judge_in_d(state, chk)                                           # (a `:person` part nobody judged in would grow: QR2-2)
    state.change_access("e", "local", probe=False)                    # Documents: Only a local AI
    page = state.queue_page()                                        # the queue panel (it also moves the checks on)
    assert page["waiting"] == 0 and page["being_answered"] == 0       # nothing waits for Claude Code any more
    left = [t["task_id"] for t in state.task_rows() if t["status"] in ("pending", "retry")]
    assert not any(t.endswith(":local") for t in left)                 # and no local part waits for the local model
    assert state.status_of(chk.hyp) != "waiting", f"still waiting, with nothing that waits for anything: {left}"
    assert state.payload_of(f"check:{chk.claims[0]}")["moved_out"][-1]["whole"] is True
    state.teardown()


def test_q1_the_same_with_no_ai_the_excerpts_wait_for_the_person_and_nothing_is_queued():
    state = QueueJourney()
    state.team()
    chk = state.start_check("kelp", 1, False, "cli")
    state.change_access("e", "none", probe=False)
    state.queue_page()
    page = state.page(chk.hyp)
    items = [it for p in page["parts"] for it in p["passages"] if it["doc_id"] == state.doc["e"]]
    assert items and all(it["read_by"] == "you" and it["waiting_for_you"] for it in items)
    # QR2-2: the other documents' excerpts stay with Claude Code; none of the queued parts holds a text of e
    queued = [t for t in state.task_rows() if t["kind"] == "check" and t["queued"] == 1 and t["status"] in ("pending", "retry")]
    assert queued and not any(e_in(state, t) for t in queued)
    state.teardown()


def e_in(state, t) -> bool:
    return state.doc["e"] in state.doc_ids_in(state.payload_of(t["task_id"]) or {})


def test_q1_the_machines_program():
    state = QueueJourney()
    state.team()
    state.inv_queue()
    state.inv_views()
    state.macro_a(flag=False, how='myself', to='local', topic='gull', verdict='supports', via='cli', which=2, x='app', y='app')
    state.inv_queue()
    state.inv_views()
    state.teardown()


def test_q1_flipped_back_before_a_look_the_part_goes_back_to_the_queue():
    state = QueueJourney()
    state.team()
    chk = state.start_check("kelp", 1, False, "cli")
    state.change_access("e", "local", probe=False)
    state.change_access("e", "cloud", probe=False)
    state.queue_page()
    main = next(t for t in state.task_rows() if t["task_id"] == f"check:{chk.claims[0]}")
    assert main["queued"] == 1 and main["model"] != "person" and main["status"] == "pending", main
    assert state.status_of(chk.hyp) == "waiting"
    state.teardown()


def test_q1_the_apps_job_says_it(monkeypatch):
    """The job that follows a check by queue tells the person what happened to the excerpts (the follower's own words)."""
    state = QueueJourney()
    state.team()
    chk = state.start_check("kelp", 1, False, "queue")
    _judge_in_d(state, chk)
    state.change_access("e", "local", probe=False)
    state.until(lambda: "A document's AI setting changed while this check waited" in json.dumps(state.job_view(chk.job).get("progress")),
                "the job says the excerpts wait for the person", 10)
    state.until(lambda: state.status_of(chk.hyp) != "waiting", "the check stops waiting", 10)
    state.teardown()


def test_q1_through_the_apps_own_route_the_check_stops_waiting():
    state = QueueJourney()
    state.team()
    chk = state.start_check("kelp", 1, False, "queue")
    _judge_in_d(state, chk)
    state.change_access("e", "local", probe=False)
    state.until(lambda: state.status_of(chk.hyp) != "waiting", "the app's check stops waiting")
    state.teardown()


def test_q1_a_part_held_for_its_provider_still_waits_and_is_not_given_to_the_person(api, home, corpus, monkeypatch):  # noqa: F811
    """What must not change: a check by queue on the Codex route in a project that allows Anthropic only is HELD (the person
    can allow the company), not handed to the person."""
    from enlens_claims import claimcheck, ingest, taskqueue, tasks

    ws = home.create_project("Q")
    ingest.ingest(ws, [corpus])
    home.update_settings({"allow_codex": True, "backend": "codex", "project": "Q"})
    from enlens_claims import access

    access.set_providers_default(ws, ["anthropic"])
    with tasks.queueing():
        hid = claimcheck.queue_check(ws, "Electrolysers need large amounts of fresh water.", None, k=12, per_doc=4,
                                    expand=False)
    for _ in range(3):
        taskqueue.advance(ws)
    assert ws.scalar("SELECT COUNT(*) FROM tasks WHERE kind='check' AND task_id LIKE '%:person'") == 0
    held = claimcheck.held_parts(ws, [hid])
    assert held and held[0]["why"] == "provider"
    assert ws.scalar("SELECT queue FROM hypotheses WHERE hyp_id=?", (hid,)) == "waiting"
    assert hid in taskqueue.advance(ws)


from test_app import api, home  # noqa: E402,F401  (fixtures)


# ---------------------------------------------------------------------------------------------------------------------
# Q2 (P3 Stop): manual/claude-code.md 147: "Stop on a waiting page takes its tasks that no session has taken yet out of the
# queue"
# ---------------------------------------------------------------------------------------------------------------------
def _two_label_runs(state):
    state.set_route("queue")
    state.ensure_cb2()
    a = state.start_labels(("a",), "queue", fw="cb")
    b = state.start_labels(("b",), "queue", fw="cb2")
    assert a and b
    return a, b


def test_q2_stop_on_one_label_run_leaves_the_other_runs_tasks_and_that_run_goes_on():
    state = QueueJourney()
    state.team()
    a, b = _two_label_runs(state)
    mine = {t["task_id"] for t in state.task_rows() if t["task_id"].startswith("label:cb2:") and t["status"] == "pending"}
    assert mine, "the second run has queued no task"
    state.call("POST", f"/api/jobs/{a['id']}/cancel", {})
    state.until(lambda: state.job_view(a["id"])["state"] not in ("queued", "running"), "the first run has ended")
    left = {t["task_id"] for t in state.task_rows() if t["task_id"].startswith("label:cb2:")}
    assert mine <= left, f"Stop on the first run took the second run's waiting tasks out of the queue: {sorted(mine - left)}"
    # (a) the first run's own waiting tasks are gone, and the second run ends "done" with its labels once they are answered
    assert not [t for t in state.task_rows() if t["task_id"].startswith("label:cb:") and t["status"] == "pending" and t["queued"] == 1]
    state.do_take_all("A", tqj.BATCH, False, False)
    state.until(lambda: state.job_view(b["id"])["state"] == "done", "the second run ends done")
    assert state.sql("SELECT COUNT(*) FROM labels WHERE framework='cb2' AND source='model'")[0][0] > 0
    state.teardown()


def test_q2_the_machines_program():
    state = QueueJourney()
    state.team()
    state.inv_queue()
    state.inv_views()
    state.two_label_runs(flag=True)
    state.inv_queue()
    state.inv_views()
    state.teardown()


def test_q2_two_reread_jobs_stop_on_one_leaves_the_others_task():
    """S3: `once` refuses only the same excerpt; Stop on one *Read this excerpt again* took the other's task (it ended 'withdrawn')."""
    state = QueueJourney()
    state.team()
    chk = state.start_check("kelp", 1, False, "app")
    page = state.page(chk.hyp)
    items = [(p["claim_id"], it["passage_id"]) for p in page["parts"] for it in p["passages"]
             if it["access"] == "cloud" and it["doc_id"] in (state.doc["a"], state.doc["b"])]
    state.set_route("queue")
    jobs = []
    for cid, pid in (items[0], items[2]):
        r = state.call("POST", f"{state.pq()}/claims/{cid}/reread/{pid}", {})
        jobs.append(r["job"]["id"])
    state.until(lambda: len([t for t in state.task_rows() if t["kind"] == "reread" and t["queued"] == 1]) == 2, "both rereads are queued")
    state.call("POST", f"/api/jobs/{jobs[0]}/cancel", {})
    state.until(lambda: state.job_view(jobs[0])["state"] not in ("queued", "running"), "the first has ended")
    left = [t["task_id"] for t in state.task_rows() if t["kind"] == "reread" and t["queued"] == 1 and t["status"] == "pending"]
    assert len(left) == 1, left
    assert state.job_view(jobs[1])["state"] == "running" and not state.job_view(jobs[1])["error"]
    state.teardown()


def test_q2_stop_on_look_before_checking_leaves_a_checks_split():
    """S2: the preparation is started FIRST, then the check (so the check's split is queued after the preparation began:
    on bfd73bc5 Stop on the preparation took it away every time)."""
    state = QueueJourney()
    state.team()
    state.set_route("queue")
    text = tqj.claim_text("kelp", "S") + " " + tqj.claim_text("gull", "R")
    r = state.call("POST", state.pq() + "/prepare", {"text": text, "decompose": True, "expand": False})
    state.until(lambda: [t for t in state.task_rows() if t["task_id"].startswith("decompose:prep") and t["queued"] == 1], "the preparation's split is queued", 10)
    before = {t["task_id"] for t in state.task_rows() if t["task_id"].startswith("decompose:")}
    body = {"text": text, "k": 15, "per_doc": 5, "expand": False, "semantic": False, "second_pass": False, "decompose": True}
    state.call("POST", state.pq() + "/checks", body)
    mine = state.until(lambda: next(iter({t["task_id"] for t in state.task_rows() if t["task_id"].startswith("decompose:h") and t["queued"] == 1}
                                       - before), None), "the check's split is queued", 10)
    state.call("POST", f"/api/jobs/{r['job']['id']}/cancel", {})
    state.until(lambda: state.job_view(r["job"]["id"])["state"] not in ("queued", "running"), "the preparation has ended")
    rows = {t["task_id"]: t for t in state.task_rows()}
    assert rows[mine]["status"] == "pending" and rows[mine]["queued"] == 1
    assert not [t for t in rows if t.startswith("decompose:prep") and rows[t]["queued"] == 1]
    state.teardown()


# ---------------------------------------------------------------------------------------------------------------------
# Q3 (a local gate, job view against page): manual/local-models.md 163: Judge it myself "hands those excerpts to you ... no
# model reads them"
# ---------------------------------------------------------------------------------------------------------------------
def test_q3_the_job_stops_waiting_for_the_local_model_when_the_excerpts_go_to_the_person():
    state = QueueJourney()
    state.team()
    state.set_local(True)
    chk = state.start_check("kelp", 1, False, "app")                  # the app's backend answers; its local part waits for Start
    view = state.job_view(chk.job)
    assert view["state"] == "running" and view["local"]["waiting"] == 3 and state.page(chk.hyp)["waiting_local"] == 3
    state.call("POST", f"{state.pq()}/hypotheses/{chk.hyp}/judge-local", {})      # Judge it myself
    assert state.page(chk.hyp)["waiting_local"] == 0
    state.until(lambda: state.job_view(chk.job)["state"] not in ("queued", "running"), "the job ends", 5)
    state.teardown()


def test_q3_read_them_now_variant_the_job_ends_and_the_model_was_asked_once():
    state = QueueJourney()
    state.team()
    state.set_local(True)
    chk = state.start_check("kelp", 1, False, "app")
    assert state.job_view(chk.job)["state"] == "running"
    r = state.call("POST", f"{state.pq()}/hypotheses/{chk.hyp}/read-local", {})
    state.until(lambda: state.job_view(r["job"]["id"])["state"] not in ("queued", "running"), "the local model has read")
    state.until(lambda: state.job_view(chk.job)["state"] not in ("queued", "running"), "the check job ends", 4)
    assert state.local.calls == 1, state.local.calls
    state.teardown()


def test_q3_the_machines_program():
    state = QueueJourney()
    state.team()
    state.inv_queue()
    state.inv_views()
    state.settings_rule(local=True, mix='best', route='app')
    state.inv_queue()
    state.inv_views()
    state.check(expand=False, parts=1, topic='kelp', via='app')
    state.inv_queue()
    state.inv_views()
    state.local_part(action='myself', i=0)
    state.inv_queue()
    state.inv_views()
    state.teardown()


def _gate_item(still):
    from enlens_claims.localgate import LocalGate

    g = LocalGate()
    g.mixed()
    called = []
    g.later(lambda: called.append(1), n=3, noun="excerpt", still=still)
    return g, called


def test_q3_a_gate_item_that_is_no_longer_wanted_is_dropped_and_never_called():
    flag = [True]
    g, called = _gate_item(lambda: flag[0])
    assert g.waiting == 3
    flag[0] = False
    t0 = time.time()
    while g.waiting and time.time() - t0 < 3:
        time.sleep(0.05)
    assert g.waiting == 0 and not called
    t0 = time.time()
    while g._worker is not None and time.time() - t0 < 3:
        time.sleep(0.05)
    assert g._worker is None


def test_q3_a_still_test_that_raises_keeps_the_item():
    def boom():
        raise RuntimeError("no database")

    g, called = _gate_item(boom)
    time.sleep(2.2)
    assert g.waiting == 3 and not called
    g.ended = True


# ---------------------------------------------------------------------------------------------------------------------
# The suspicions the machine did not find
# ---------------------------------------------------------------------------------------------------------------------
def test_s1_a_check_started_from_a_documents_text_does_not_stick_when_that_document_turns_local():
    """A check by queue started from a document (N3) with a split: its `decompose:` and `expand:` tasks carry the document's
    setting; when it turns local they leave the queue and the check waited for them for ever (now: checked as written)."""
    state = QueueJourney()
    state.team()
    state.set_route("queue")
    body = {"text": tqj.claim_text("kelp", "S") + " " + tqj.claim_text("gull", "R"), "k": 15, "per_doc": 5, "expand": True,
            "semantic": False, "second_pass": False, "decompose": True, "from_doc": state.doc["e"]}
    r = state.call("POST", state.pq() + "/checks", body)
    state.until(lambda: [t for t in state.task_rows() if t["task_id"].startswith("decompose:") and t["queued"] == 1], "decompose is queued")
    state.call("PUT", state.pq() + "/documents/ai-access", {"doc_ids": [state.doc["e"]], "ai_access": "local"})
    state.queue_page()
    state.until(lambda: state.job_view(r["job"]["id"])["state"] not in ("queued", "running"), "the check ends", 10)
    assert state.hyp_ids() and all(h["status"] != "waiting" for h in state.get("/hypotheses")["hypotheses"])
    state.teardown()


def test_s4_read_them_now_and_the_gates_start_do_not_read_one_part_twice():
    state = QueueJourney()
    state.team()
    state.set_local(True)
    chk = state.start_check("kelp", 1, False, "app")
    state.local.delay = 0.6
    r = state.call("POST", f"{state.pq()}/hypotheses/{chk.hyp}/read-local", {})
    state.until(lambda: state.local.calls >= 1 or state.job_view(r["job"]["id"])["state"] not in ("queued", "running"), "the model is asked", 5)
    state.call("POST", f"/api/jobs/{chk.job}/local/start", {})
    state.until(lambda: state.job_view(r["job"]["id"])["state"] not in ("queued", "running"), "the read ends")
    time.sleep(1.5)
    n_rows = state.sql("SELECT COUNT(*) FROM results WHERE task_id LIKE '%:local'")[0][0]
    assert state.local.calls == 1 and n_rows == 1, (state.local.calls, n_rows)
    state.teardown()


def test_s6_a_label_run_whose_tasks_are_taken_out_by_the_person_does_not_end_as_if_finished():
    state = QueueJourney()
    state.team()
    rec = state.start_labels(("a",), "queue")
    assert rec
    state.call("POST", state.pq() + "/queue/withdraw", {"kind": "label"})
    state.until(lambda: state.job_view(rec["id"])["state"] not in ("queued", "running"), "the run ends")
    v = state.job_view(rec["id"])
    assert v["state"] == "done" and v["result"]["withdrawn"] >= 1 and v["result"]["failed"] == 0, v["result"]
    state.teardown()


def test_s7_the_late_submit_reply_names_the_reason_when_no_session_took_the_task():
    """The claim was cleared by a document's setting: the reply says 'handed to another session' though none took it."""
    state = QueueJourney()
    state.team()
    state.forget_answers()
    chk = state.start_check("kelp", 1, False, "queue")
    got = state.take_batch("A", None, tqj.BATCH)
    claim = state.claims[got["claim"]]
    state.change_access("e", "local", probe=False)
    res = state.submit(claim, answers=state.compose(claim.ids, "all"))
    said = " ".join(p for r in res["results"] for p in r["problems"])
    assert "lapsed" in said and "another session" not in said.replace("went to another session", ""), said
    state.teardown()


# ---------------------------------------------------------------------------------------------------------------------
# what the review of the first fixes found
# ---------------------------------------------------------------------------------------------------------------------
def _own_corpus(tmp_path, scen: str = "q"):
    from helpers import REPORT_B_TEXT, UNRELATED_HTML

    corp = tmp_path / f"corpus-{scen}"
    corp.mkdir()
    (corp / "irena_jobs_report.txt").write_text(REPORT_B_TEXT)
    (corp / "irena_copy_two.txt").write_text(REPORT_B_TEXT.replace("IRENA", "OECD").replace("Hydrogen", "Hydrogen fuel"))
    (corp / "birds.html").write_text(UNRELATED_HTML)
    return corp


def test_s1_a_documents_check_set_local_and_back_goes_back_to_the_queue(api, home, tmp_path):  # noqa: F811
    """A check from a document's text, the document set local and back before the split moved on: it waited for ever."""
    from enlens_claims import access, claimcheck, ingest, taskqueue, tasks

    ws = home.create_project("Q")
    ingest.ingest(ws, [_own_corpus(tmp_path)])
    d = ws.query("SELECT doc_id FROM documents ORDER BY doc_id")[0][0]
    with tasks.queueing():
        hid = claimcheck.queue_check(ws, "Hydrogen export creates many local jobs and also needs water.", None, decompose=True,
                                     expand=True, origin="document", origin_id=d)
    access.set_documents(ws, [d], "local")
    access.set_documents(ws, [d], "cloud")
    taskqueue.advance(ws)
    t = ws.query("SELECT status, queued FROM tasks WHERE task_id=?", (f"decompose:{hid}",))[0]
    assert t["status"] == "pending" and t["queued"] == 1, dict(t)
    assert taskqueue.status(ws, "Q")["waiting"] >= 1


def test_s1_a_split_held_for_its_provider_waits_and_goes_on_once_allowed(api, home, tmp_path):  # noqa: F811
    """On the Codex route in a project that allows Anthropic only, the split is held (not failed), the job can say why, and
    it goes to the queue once OpenAI is allowed."""
    from enlens_claims import access, claimcheck, ingest, taskqueue, tasks

    ws = home.create_project("Q")
    ingest.ingest(ws, [_own_corpus(tmp_path)])
    d = ws.query("SELECT doc_id FROM documents ORDER BY doc_id")[0][0]
    home.update_settings({"allow_codex": True, "backend": "codex", "project": "Q"})
    access.set_providers_default(ws, ["anthropic"])
    with tasks.queueing():
        hid = claimcheck.queue_check(ws, "Hydrogen export creates many local jobs and also needs water.", None, decompose=True,
                                     expand=True, origin="document", origin_id=d)
    for _ in range(3):
        taskqueue.advance(ws)
    tid = f"decompose:{hid}"
    assert ws.scalar("SELECT status FROM tasks WHERE task_id=?", (tid,)) == "pending"
    held = claimcheck.held_parts(ws, [hid])
    assert any(h["task_id"] == tid and h["why"] == "provider" and h["step"] == "split" for h in held), held
    access.set_providers_default(ws, ["anthropic", "openai"])
    taskqueue.advance(ws)
    assert ws.scalar("SELECT queued FROM tasks WHERE task_id=?", (tid,)) == 1
    assert not ws.scalar("SELECT COUNT(*) FROM user_claims WHERE hyp_id=?", (hid,))


def _split_waiting(home, tmp_path, limit=("anthropic",)):  # noqa: F811
    """A check from a document's text with its split waiting, on the Codex route: the person agreed to Anthropic and OpenAI
    and the owner's limit (if any) allows only `limit`. Returns (ws, document id, hyp id)."""
    from enlens_claims import access, claimcheck, ingest, tasks, teamproviders

    ws = home.create_project("Q")
    ingest.ingest(ws, [_own_corpus(tmp_path)])
    d = ws.query("SELECT doc_id FROM documents ORDER BY doc_id")[0][0]
    home.update_settings({"allow_codex": True, "backend": "codex", "project": "Q"})
    access.set_providers_default(ws, ["anthropic", "openai"])
    if limit:
        teamproviders.set_limit(ws, list(limit))
    with tasks.queueing():
        hid = claimcheck.queue_check(ws, "Hydrogen export creates many local jobs and also needs water.", None, decompose=True,
                                     expand=True, origin="document", origin_id=d)
    return ws, d, hid


def test_s6_a_split_the_owners_limit_holds_waits_and_names_the_limit(api, home, tmp_path):  # noqa: F811
    """mut-store `_held_step` 61/62/68/76: the person agreed to OpenAI, the owner's limit leaves it out: the split waits (not
    failed, not queued) and `held_parts` says "limit"; lifting the limit sends it to the queue."""
    from enlens_claims import claimcheck, taskqueue, teamproviders

    ws, _d, hid = _split_waiting(home, tmp_path)
    for _ in range(2):
        taskqueue.advance(ws)
    tid = f"decompose:{hid}"
    assert ws.query("SELECT status, queued FROM tasks WHERE task_id=?", (tid,))[0][:] == ("pending", 0)
    held = claimcheck.held_parts(ws, [hid])
    assert [(h["task_id"], h["why"], h["step"], h["passages"]) for h in held] == [(tid, "limit", "split", 0)], held
    teamproviders.set_limit(ws, None)
    taskqueue.advance(ws)
    assert ws.scalar("SELECT queued FROM tasks WHERE task_id=?", (tid,)) == 1
    assert claimcheck.held_parts(ws, [hid]) == []


def test_s6_a_split_a_documents_setting_holds_is_skipped_even_under_the_owners_limit(api, home, tmp_path):  # noqa: F811
    """mut-store `_held_step` 61 (`or`), 62 (`!=`): its document turned local, so no cloud AI may read the split, whatever the
    limit says: it is skipped (failed, `skipped` = setting) and the check goes on as written; it is not "held for the limit"."""
    from enlens_claims import access, claimcheck, taskqueue

    ws, d, hid = _split_waiting(home, tmp_path)
    access.set_documents(ws, [d], "local")
    taskqueue.advance(ws)
    tid = f"decompose:{hid}"
    row = ws.query("SELECT status, json_extract(payload_json, '$.skipped') FROM tasks WHERE task_id=?", (tid,))[0]
    assert tuple(row) == ("failed", "setting")
    assert claimcheck.held_parts(ws, [hid]) == []
    assert ws.scalar("SELECT COUNT(*) FROM user_claims WHERE hyp_id=?", (hid,)) >= 1   # it went on as written


@pytest.mark.parametrize("state", ["pending", "retry"])
def test_s6_a_split_that_may_be_read_again_goes_back_to_the_queue_whether_pending_or_retry(api, home, tmp_path, state):  # noqa: F811
    """mut-store `_step_waits` 39: a split of a check by queue that is open (also one in `retry`), not in the queue and readable
    now, is put (back) in the queue, and the check waits for it."""
    from enlens_claims import taskqueue

    ws, _d, hid = _split_waiting(home, tmp_path, limit=None)
    tid = f"decompose:{hid}"
    with ws.connect() as cx:   # as left by an earlier look: open, out of the queue
        cx.execute("UPDATE tasks SET status=?, queued=0 WHERE task_id=?", (state, tid))
    taskqueue.advance(ws)
    assert ws.query("SELECT status, queued FROM tasks WHERE task_id=?", (tid,))[0][:] == (state, 1)
    assert not ws.scalar("SELECT COUNT(*) FROM user_claims WHERE hyp_id=?", (hid,))   # the check still waits for its split


def _claim_with_round(home, tmp_path, stage, status=None):  # noqa: F811
    """A check by queue's one part at `stage`, with a first round (its main part at `status`) when `status` is given."""
    from enlens_claims import claimcheck, ingest, tasks

    ws = home.create_project("Q")
    ingest.ingest(ws, [_own_corpus(tmp_path)])
    with ws.connect() as cx:
        cx.execute("INSERT INTO hypotheses(hyp_id, text, created_at) VALUES ('h-fr', 'Water.', 'now')")
        cx.execute("INSERT INTO user_claims(claim_id, text, hyp_id, part, stage) VALUES ('c-fr', 'Water.', 'h-fr', 0, ?)", (stage,))
        if status:
            rows = cx.execute("SELECT passage_id, doc_id, text FROM passages ORDER BY passage_id LIMIT 2").fetchall()
            payload = {"claim": "Water.", "passages": [{"passage_id": r[0], "doc_id": r[1], "text": r[2]} for r in rows]}
            with tasks.queueing(False):
                claimcheck._add_round(ws, "c-fr", "check:c-fr", payload, "m", cx=cx)
            cx.execute("UPDATE tasks SET status=?, queued=0 WHERE task_id='check:c-fr'", (status,))
    return ws


@pytest.mark.parametrize("stage", ["terms", "rank"])
def test_s6_a_further_round_waits_while_the_check_is_still_choosing_its_excerpts(home, tmp_path, stage):  # noqa: F811
    """mut-store `further_round_waits` 11-14: a part still at its search words or its ranking: read further once it has finished
    (also when no round exists yet)."""
    from enlens_claims import claimcheck

    ws = _claim_with_round(home, tmp_path, stage)
    assert claimcheck.further_round_waits(ws, "h-fr") == "This check is still choosing its excerpts: read further once it has finished."


def test_s6_a_further_round_has_no_round_to_wait_for_in_a_check_with_none(home, tmp_path):  # noqa: F811
    """mut-store `further_round_waits` 27: a part past its excerpts' choice but with no round (nothing to index) waits for nothing."""
    from enlens_claims import claimcheck

    assert claimcheck.further_round_waits(_claim_with_round(home, tmp_path, "judge"), "h-fr") is None


@pytest.mark.parametrize("status,waits", [("pending", True), ("failed", False), ("done", False)])
def test_s6_a_further_round_waits_for_a_round_not_judged_and_starts_after_one_that_failed_or_is_done(home, tmp_path, status, waits):  # noqa: F811
    """mut-store `further_round_waits` 39/40 (`failed` ends a round as `done` does): excerpts not judged hold a further round back
    with the same words as *Read these*; a part that failed or was answered does not."""
    from enlens_claims import claimcheck

    ws = _claim_with_round(home, tmp_path, "judge", status)
    assert claimcheck.further_round_waits(ws, "h-fr") == (claimcheck.ROUND_WAITS if waits else None)


def test_s1_the_apps_job_says_the_split_was_skipped():
    """A check from a document's text, the document kept from every cloud AI for good: checked as written, and the job says so."""
    state = QueueJourney()
    state.team()
    state.set_route("queue")
    body = {"text": tqj.claim_text("kelp", "S") + " " + tqj.claim_text("gull", "R"), "k": 15, "per_doc": 5, "expand": False,
            "semantic": False, "second_pass": False, "decompose": True, "from_doc": state.doc["e"]}
    r = state.call("POST", state.pq() + "/checks", body)
    state.until(lambda: [t for t in state.task_rows() if t["task_id"].startswith("decompose:h") and t["queued"] == 1], "the split is queued")
    state.call("PUT", state.pq() + "/documents/ai-access", {"doc_ids": [state.doc["e"]], "ai_access": "local"})
    from enlens_claims import claimcheck

    state.until(lambda: claimcheck.NO_MODEL_SPLIT in json.dumps(state.job_view(r["job"]["id"]).get("progress")), "the job says it", 10)
    row = next(t for t in state.sql("SELECT task_id, status, json_extract(payload_json, '$.skipped') FROM tasks WHERE task_id LIKE 'decompose:h%'"))
    assert row[1] == "failed" and row[2] == "setting", row
    state.teardown()


def _round_two_copies(state, task_id_of_main):
    return next(t for t in state.task_rows() if t["task_id"] == task_id_of_main)


def test_q1_only_the_restricted_documents_excerpts_leave_the_part(api, home, tmp_path):  # noqa: F811
    """Two near-copies of a report and an unrelated page; one document of the queued part turns local: only its
    excerpts go to the person, the other document's stay in the queue and are the only ones handed out."""
    from enlens_claims import access, claimcheck, ingest, taskqueue, tasks

    ws = home.create_project("Q")
    ingest.ingest(ws, [_own_corpus(tmp_path)])
    with tasks.queueing():
        hid = claimcheck.queue_check(ws, "Hydrogen export creates many local jobs in exporting countries.", None, k=12, per_doc=6,
                                     expand=False)
    taskqueue.advance(ws)
    cid = ws.scalar("SELECT claim_id FROM user_claims WHERE hyp_id=?", (hid,))
    base = f"check:{cid}"
    first = json.loads(ws.scalar("SELECT payload_json FROM tasks WHERE task_id=?", (base,)))
    docs = sorted({p["doc_id"] for p in first["passages"]})
    assert len(docs) >= 2, docs
    flip, other = docs[0], docs[1]
    heads = [p["text"][:60] for p in first["passages"] if p["doc_id"] == flip]
    access.set_documents(ws, [flip], "local")
    taskqueue.advance(ws)
    t = ws.query("SELECT status, queued, payload_json FROM tasks WHERE task_id=?", (base,))[0]
    pl = json.loads(t["payload_json"])
    assert t["status"] == "pending" and t["queued"] == 1
    assert {p["doc_id"] for p in pl["passages"]} == set(docs) - {flip}
    assert pl["read_elsewhere"] == sum(1 for p in first["passages"] if p["doc_id"] == flip) + int(first.get("read_elsewhere") or 0)
    person = json.loads(ws.scalar("SELECT payload_json FROM tasks WHERE task_id=?", (base + ":person",)))
    assert {p["doc_id"] for p in person["passages"]} == {flip}
    assert not ws.scalar("SELECT COUNT(*) FROM verifications WHERE subject_kind='user_claim' AND model='person' AND doc_id IN "
                         "(%s)" % ",".join("?" * len(set(docs) - {flip})), list(set(docs) - {flip}))
    got = taskqueue.next_tasks(ws, "check")
    assert got["claim"] and len(got["tasks"]) == 1
    assert not any(h in got["tasks"][0]["prompt"] for h in heads)


def _two_cloud_docs_in_a_part(state):
    """A check by queue (kelp) whose queued part holds excerpts of a, b and e (cloud)."""
    chk = state.start_check("kelp", 1, False, "queue")
    state.checks.append(chk)
    base = f"check:{chk.claims[0]}"
    docs = {p["doc_id"] for p in json.loads(state.sql("SELECT payload_json FROM tasks WHERE task_id=?", (base,))[0][0])["passages"]}
    assert {state.doc["a"], state.doc["b"], state.doc["e"]} <= docs
    return chk, base


def test_q1_with_a_local_model_the_restricted_excerpts_wait_for_its_start():
    state = QueueJourney()
    state.team()
    state.set_local(True)
    chk, base = _two_cloud_docs_in_a_part(state)
    state.call("PUT", state.pq() + "/documents/ai-access", {"doc_ids": [state.doc["e"]], "ai_access": "local"})
    for _ in range(3):
        state.queue_page()
    rows = {t["task_id"]: t for t in state.task_rows()}
    loc = json.loads(state.payload_of(base + ":local") and json.dumps(state.payload_of(base + ":local")))
    assert state.doc["e"] in {p["doc_id"] for p in loc["passages"]}
    assert rows[base + ":local"]["status"] == "pending" and rows[base + ":local"]["queued"] == 0
    assert rows[base]["queued"] == 1 and not e_in(state, rows[base])
    from enlens_claims import claimcheck

    assert base + ":local" in {w["task_id"] for w in claimcheck.local_waiting(state.ws(), [chk.hyp])}
    assert state.local.calls == 0
    state.call("POST", f"/api/jobs/{chk.job}/local/start", {})
    state.until(lambda: state.sql("SELECT status FROM tasks WHERE task_id=?", (base + ":local",))[0][0] == "done", "the local part is read", 15)
    assert state.local.calls >= 1
    state.teardown()


def test_q1_a_second_flip_gives_the_rest_to_the_person():
    state = QueueJourney()
    state.team()
    state.set_local(True)
    chk, base = _two_cloud_docs_in_a_part(state)
    state.call("PUT", state.pq() + "/documents/ai-access", {"doc_ids": [state.doc["e"]], "ai_access": "local"})
    state.queue_page()
    # one request for both: between two, the job that follows the queue can move the first document's excerpts by itself
    state.call("PUT", state.pq() + "/documents/ai-access", {"doc_ids": [state.doc["a"], state.doc["b"]], "ai_access": "none"})
    state.queue_page()
    row = next(t for t in state.task_rows() if t["task_id"] == base)
    assert row["model"] == "person" and row["status"] == "done" and row["access"] == "none", row
    assert len(state.payload_of(base)["moved_out"]) == 2
    assert next(t for t in state.task_rows() if t["task_id"] == base + ":local")["status"] == "pending"
    from enlens_claims import claimcheck

    assert claimcheck.only_local_waits(state.ws(), chk.hyp)
    state.page(chk.hyp)
    state.teardown()


def test_q1_a_round_whose_person_part_holds_a_judgement_is_handed_whole_and_says_so():
    """QR2-2: a `:person` part the person has judged in is never written again: the one case that stays whole."""
    state = QueueJourney()
    state.team()
    chk, base = _two_cloud_docs_in_a_part(state)
    assert state.sql("SELECT 1 FROM tasks WHERE task_id=?", (base + ":person",))      # d (No AI) is in the round
    _judge_in_d(state, chk)
    state.call("PUT", state.pq() + "/documents/ai-access", {"doc_ids": [state.doc["e"]], "ai_access": "local"})
    state.queue_page()
    row = next(t for t in state.task_rows() if t["task_id"] == base)
    assert row["model"] == "person" and row["status"] == "done"
    last = state.payload_of(base)["moved_out"][-1]
    assert last["whole"] is True
    from enlens_claims import claimcheck

    assert "also those the cloud may still read" in claimcheck.moved_words(last, "Claude Code")
    state.teardown()


def test_q1_a_person_part_nobody_judged_in_grows_and_only_the_changed_documents_excerpts_move():
    """QR2-2: the round began with an excerpt of a No-AI document (its `:person` part): the first change in it moves only its own
    document's excerpts; the cloud ones stay in the queue."""
    state = QueueJourney()
    state.team()
    chk = state.start_check("kelp", 1, False, "queue", doc_ids=[state.doc[x] for x in "abed"])
    state.checks.append(chk)
    base = f"check:{chk.claims[0]}"
    assert state.sql("SELECT 1 FROM tasks WHERE task_id=?", (base + ":person",))
    state.call("PUT", state.pq() + "/documents/ai-access", {"doc_ids": [state.doc["e"]], "ai_access": "none"})
    state.queue_page()
    main = next(t for t in state.task_rows() if t["task_id"] == base)
    assert main["queued"] == 1 and main["status"] == "pending", main
    assert {p["doc_id"] for p in state.payload_of(base)["passages"]} == {state.doc["a"], state.doc["b"]}
    assert {p["doc_id"] for p in state.payload_of(base + ":person")["passages"]} == {state.doc["d"], state.doc["e"]}
    assert not state.payload_of(base)["moved_out"][-1].get("whole")
    state.page(chk.hyp)
    state.teardown()


def test_q1_a_second_document_in_the_same_round_moves_only_its_own_excerpts(api, home, tmp_path):  # noqa: F811
    """QR2-2 (the reviewer's `two1`): no local model; A turns No AI, then B: C's excerpts stay in the queue both times."""
    from enlens_claims import access, claimcheck, ingest, taskqueue, tasks
    from helpers import REPORT_B_TEXT, UNRELATED_HTML

    ws = home.create_project("Q")
    corp = tmp_path / "c"
    corp.mkdir()
    for name, org in (("a", "IRENA"), ("b", "OECD"), ("c", "WORLD BANK")):
        (corp / f"rep_{name}.txt").write_text(REPORT_B_TEXT.replace("IRENA", org))
    (corp / "birds.html").write_text(UNRELATED_HTML)
    ingest.ingest(ws, [corp])
    D = {}
    for d, t in ws.query("SELECT doc_id, title FROM documents"):
        for org, k in (("IRENA", "a"), ("OECD", "b"), ("WORLD BANK", "c")):
            if t and t.startswith(org):
                D[k] = d
    with tasks.queueing():
        hid = claimcheck.queue_check(ws, "Hydrogen export creates many local jobs in exporting countries.", None, k=12, per_doc=6,
                                     expand=False)
    taskqueue.advance(ws)
    base = f"check:{hid}"
    docs = lambda tid: {p["doc_id"] for p in json.loads(ws.scalar("SELECT payload_json FROM tasks WHERE task_id=?", (tid,)))["passages"]}  # noqa: E731
    assert docs(base) >= {D["a"], D["b"], D["c"]}
    access.set_documents(ws, [D["a"]], "none")
    taskqueue.advance(ws)
    access.set_documents(ws, [D["b"]], "none")
    taskqueue.advance(ws)
    assert ws.scalar("SELECT queued FROM tasks WHERE task_id=?", (base,)) == 1
    assert D["c"] in docs(base) and not ({D["a"], D["b"]} & docs(base))
    assert {D["a"], D["b"]} <= docs(base + ":person")
    assert not any(m.get("whole") for m in json.loads(ws.scalar("SELECT payload_json FROM tasks WHERE task_id=?", (base,)))["moved_out"])


def _local_read_setup():
    """A check on a, b, e with a local model chosen; e turns local and moves to the `:local` part; (state, check, base)."""
    state = QueueJourney()
    state.team()
    state.set_route("queue")
    state.set_local(True)
    chk = state.start_check("kelp", 1, False, "queue", doc_ids=[state.doc[x] for x in "abe"])
    state.checks.append(chk)
    base = f"check:{chk.claims[0]}"
    state.call("PUT", state.pq() + "/documents/ai-access", {"doc_ids": [state.doc["e"]], "ai_access": "local"})
    state.queue_page()
    assert {p["doc_id"] for p in state.payload_of(base + ":local")["passages"]} == {state.doc["e"]}
    state.until(lambda: (state.job_view(chk.job).get("local") or {}).get("waiting"), "the job's gate counts the local part", 10)
    return state, chk, base


def _local_rows(state, doc):
    return state.sql("SELECT passage_id FROM verifications WHERE subject_kind='user_claim' AND doc_id=? AND model=?",
                     (state.doc[doc], tqj.MODEL_LOCAL))


def test_q1_a_local_part_grown_while_the_model_reads_it_stores_no_answer_for_text_it_did_not_see():
    """QR2-1: the local model reads the one-excerpt `:local` part; meanwhile a second document turns local and the check moves
    on: the second document's excerpts must have no row from the local model."""
    state, chk, base = _local_read_setup()
    state.local.delay = 1.2
    state.call("POST", f"/api/jobs/{chk.job}/local/start", {})
    state.until(lambda: state.local.calls >= 1, "the local model is reading", 10)
    state.call("PUT", state.pq() + "/documents/ai-access", {"doc_ids": [state.doc["a"]], "ai_access": "local"})
    from enlens_claims import taskqueue

    taskqueue.advance(state.ws())
    state.until(lambda: state.sql("SELECT status FROM tasks WHERE task_id=?", (base + ":local",))[0][0] == "done" or
                state.local.calls >= 2, "the reading ends", 15)
    time.sleep(0.5)
    assert not _local_rows(state, "a"), "the local model has a row for text it was never shown"
    state.teardown()


def test_q1_an_answer_for_a_local_part_whose_text_changed_meanwhile_is_not_stored():
    """QR2-1 (b): whatever changes the part's text while the model reads it, its answer is not stored: the part stays pending."""
    state, chk, base = _local_read_setup()
    from enlens_claims import tasks

    pl = state.payload_of(base + ":local")
    extra = next(p for p in state.payload_of(base)["passages"] if p["doc_id"] == state.doc["b"])
    orig = state.local.complete

    def growing(*a, **k):
        out = orig(*a, **k)
        with state.ws().connect() as cx:
            tasks.replace_task(cx, base + ":local", "check", "sonnet", {**pl, "passages": pl["passages"] + [extra]})
        return out

    state.local.complete = growing
    state.call("POST", f"/api/jobs/{chk.job}/local/start", {})
    state.until(lambda: state.local.calls >= 1, "the local model has read", 10)
    time.sleep(1.0)
    assert not [r for r in _local_rows(state, "b")], "an answer for the old text was stored for the new one"
    state.teardown()


def test_q3_the_gates_count_is_refreshed_when_the_local_model_was_refused_for_memory():
    """QR2-3: the local model is refused for memory (the gate waits again), the person then judges the excerpts themselves: the
    job's count follows the page (it kept the count of before, for good)."""
    state = QueueJourney()
    state.team()
    state.set_route("queue")
    state.set_local(True)
    chk = state.start_check("kelp", 1, False, "queue")
    state.checks.append(chk)
    state.until(lambda: (state.job_view(chk.job).get("local") or {}).get("waiting", 0) > 0, "the job says how much waits for the local model", 10)
    state.local.free = 0
    state.call("POST", f"/api/jobs/{chk.job}/local/start", {})
    state.until(lambda: (state.job_view(chk.job).get("local") or {}).get("memory", {}) and
                (state.job_view(chk.job)["local"]["memory"] or {}).get("short"), "the memory refusal", 10)
    state.call("POST", f"{state.pq()}/hypotheses/{chk.hyp}/judge-local", {})
    assert state.page(chk.hyp)["waiting_local"] == 0
    state.until(lambda: state.job_view(chk.job)["state"] not in ("queued", "running")
                or (state.job_view(chk.job).get("local") or {}).get("waiting", 1) == 0, "the job's count follows the page", 6)
    state.teardown()


def test_q1_the_apps_job_says_it_whoever_moved_the_excerpts(monkeypatch):
    """Another program (the sidebar's queue look, the connector) moves the excerpts; the job still says it."""
    from enlens_claims.gui import server

    state = QueueJourney()
    state.team()
    monkeypatch.setattr(server, "FOLLOW_POLL", 1.5)
    chk = state.start_check("kelp", 1, False, "queue")
    state.call("PUT", state.pq() + "/documents/ai-access", {"doc_ids": [state.doc["e"]], "ai_access": "local"})
    from enlens_claims import taskqueue

    taskqueue.advance(state.ws())
    state.until(lambda: "A document's AI setting changed while this check waited" in json.dumps(state.job_view(chk.job).get("progress")),
                "the job says what moved", 10)
    state.teardown()


def test_q3_a_gate_item_whose_document_turned_no_ai_goes_to_the_person_on_start():
    """The local part waits at the gate; its document turns No AI; the local model's Start hands it to the person and the
    job ends done, with no model asked."""
    state = QueueJourney()
    state.team()
    state.set_local(True)
    chk = state.start_check("kelp", 1, False, "app")
    loc_docs = [d for d in {p["doc_id"] for p in state.payload_of(f"check:{chk.claims[0]}:local")["passages"]}]
    state.call("PUT", state.pq() + "/documents/ai-access", {"doc_ids": loc_docs, "ai_access": "none"})
    state.call("POST", f"/api/jobs/{chk.job}/local/start", {})
    state.until(lambda: state.job_view(chk.job)["state"] not in ("queued", "running"), "the job ends", 10)
    v = state.job_view(chk.job)
    assert v["state"] == "done" and not v["error"], v
    assert state.sql("SELECT model FROM tasks WHERE task_id=?", (f"check:{chk.claims[0]}:local",))[0][0] == "person"
    assert state.page(chk.hyp)["waiting_local"] == 0 and state.local.calls == 0
    state.teardown()


# ---------------------------------------------------------------------------------------------------------------------
# mut-store S1: what each part of a split check holds (the person relies on it for privacy)
# ---------------------------------------------------------------------------------------------------------------------
ORGS = ("IRENA", "OECD", "UNEP", "WORLDBANK", "IEA")


def _split_world(home, tmp_path, local: bool = True):  # noqa: F811
    """A project of five near-copies of one report (one matching excerpt each) and a page about birds; a local model chosen or
    not. Returns (workspace, {org: doc_id})."""
    from enlens_claims import ingest
    from helpers import REPORT_B_TEXT, UNRELATED_HTML

    ws = home.create_project("Q")
    corp = tmp_path / "corpus-split"
    corp.mkdir()
    for org in ORGS:
        (corp / f"report_{org}.txt").write_text(REPORT_B_TEXT.replace("IRENA", org))
    (corp / "birds.html").write_text(UNRELATED_HTML)
    ingest.ingest(ws, [corp])
    if local:
        home.update_settings({"restricted_server": "ollama", "restricted_model": "small"})
    ids = {}
    for doc_id, title in ws.query("SELECT doc_id, title FROM documents"):
        for org in ORGS:
            if title and title.startswith(org):
                ids[org] = doc_id
    return ws, ids


def _queued_check(ws, doc_ids, origin_id=None):
    """A check by queue over these documents, its one part queued; returns (the check's id, the main part's task id)."""
    from enlens_claims import claimcheck, taskqueue, tasks

    with tasks.queueing():
        hid = claimcheck.queue_check(ws, "Hydrogen export creates many local jobs in exporting countries.", None, k=20, per_doc=3,
                                     expand=False, doc_ids=doc_ids, origin="document" if origin_id else None, origin_id=origin_id)
    taskqueue.advance(ws)
    base = f"check:{hid}"
    assert {p["doc_id"] for p in _held(ws, base)["passages"]} == set(doc_ids)
    assert ws.scalar("SELECT queued FROM tasks WHERE task_id=?", (base,)) == 1
    return hid, base


def _held(ws, task_id):
    return json.loads(ws.scalar("SELECT payload_json FROM tasks WHERE task_id=?", (task_id,)))


def _row(ws, task_id):
    r = ws.query("SELECT status, queued, access, model FROM tasks WHERE task_id=?", (task_id,))
    return dict(r[0]) if r else None


def _docs_of(ws, task_id):
    return {p["doc_id"] for p in _held(ws, task_id)["passages"]}


def test_s1_a_split_check_gives_each_part_only_what_may_reach_it(home, tmp_path):  # noqa: F811
    """mut-store `_split_held` 120/127/128/195/161-166: a document turned No AI and one turned local: the excerpts the queue's AI
    may read stay in the queue; the local one waits for the local model's own Start (never queued); the No-AI one is the
    person's; each part says how many excerpts are read elsewhere."""
    from enlens_claims import access, taskqueue

    ws, d = _split_world(home, tmp_path)
    ids = [d["IRENA"], d["OECD"], d["UNEP"], d["WORLDBANK"]]
    _hid, base = _queued_check(ws, ids)
    access.set_documents(ws, [d["OECD"]], "none")
    access.set_documents(ws, [d["UNEP"]], "local")
    taskqueue.advance(ws)
    assert _docs_of(ws, base) == {d["IRENA"], d["WORLDBANK"]}
    assert _row(ws, base)["queued"] == 1 and _row(ws, base)["status"] == "pending"
    assert _docs_of(ws, base + ":local") == {d["UNEP"]}
    loc = _row(ws, base + ":local")
    assert loc["queued"] == 0 and loc["status"] == "pending" and loc["access"] != "cloud", loc
    assert _docs_of(ws, base + ":person") == {d["OECD"]}
    per = _row(ws, base + ":person")
    assert per["status"] == "done" and per["queued"] == 0 and per["access"] == "none", per
    assert _held(ws, base)["read_elsewhere"] == 2
    assert _held(ws, base + ":local")["read_elsewhere"] == 3
    assert "read_elsewhere" not in _held(ws, base + ":person")
    # a second document turns local while the first move is on record: the others' counts are the whole round's, not the part's
    access.set_documents(ws, [d["WORLDBANK"]], "local")
    taskqueue.advance(ws)
    assert _docs_of(ws, base) == {d["IRENA"]} and _held(ws, base)["read_elsewhere"] == 3
    assert _docs_of(ws, base + ":local") == {d["UNEP"], d["WORLDBANK"]}
    assert _held(ws, base + ":local")["read_elsewhere"] == 2
    assert _row(ws, base + ":local")["queued"] == 0


def test_s1_an_excerpt_the_queues_company_may_not_read_never_stays_in_the_part(home, tmp_path):  # noqa: F811
    """mut-store `_split_held` 42/45: on the Codex route, a document marked for cloud AI that allows Anthropic only is not the
    queue's to read: its excerpt goes to the local model (the person allowed no one else), while the document a person marked
    No AI goes to the person and the one OpenAI may read stays."""
    from enlens_claims import access, claimcheck, tasks

    ws, d = _split_world(home, tmp_path)
    home.update_settings({"allow_codex": True, "backend": "codex", "project": "Q"})
    access.set_providers_default(ws, ["anthropic", "openai"])
    _hid, base = _queued_check(ws, [d["IRENA"], d["OECD"], d["WORLDBANK"]])
    access.set_documents(ws, [d["OECD"]], "none")
    access.set_documents(ws, [d["WORLDBANK"]], allow=["anthropic"])
    assert tasks.queue_provider() == "openai"
    move = claimcheck._split_held(ws, base, tasks.queue_provider())
    assert (move["kept"], move["local"], move["person"]) == (1, 1, 1)
    assert _docs_of(ws, base) == {d["IRENA"]}
    assert _docs_of(ws, base + ":local") == {d["WORLDBANK"]}
    assert _docs_of(ws, base + ":person") == {d["OECD"]}
    assert _row(ws, base + ":local")["queued"] == 0


@pytest.mark.parametrize("change, goes_local", [
    ({"setting": "local"}, True),                  # the document the check began from is now Only a local AI
    ({"allow": ["openai"]}, True),                 # ... allows OpenAI only, and Claude Code answers the queue
    ({"setting": "none"}, False),                  # ... is No AI: no AI at all reads words taken from it
])
def test_s1_a_check_from_a_document_sends_nothing_further_than_that_document_allows(home, tmp_path, change, goes_local):  # noqa: F811
    """mut-store `_split_held` 46/48/49/52 (the part's floor for the queue's company) and 86/88 (the local model's floor): one
    excerpt's document turns No AI (the split starts); the check began from another document. Whatever that document allows
    the check's words, nothing the queue reads stays in the part: the other excerpts go to the local model, or, when the
    document is No AI, to the person with the rest."""
    from enlens_claims import access, taskqueue

    ws, d = _split_world(home, tmp_path)
    docs = [d["IRENA"], d["OECD"], d["WORLDBANK"]]
    _hid, base = _queued_check(ws, docs, origin_id=d["IEA"])
    access.set_documents(ws, [d["OECD"]], "none")
    access.set_documents(ws, [d["IEA"]], **change)
    taskqueue.advance(ws)
    main = _row(ws, base)
    assert main["queued"] == 0 and main["status"] == "done" and main["access"] == "none", main
    if goes_local:
        assert _docs_of(ws, base) == {d["OECD"]}
        assert _docs_of(ws, base + ":local") == {d["IRENA"], d["WORLDBANK"]}
        loc = _row(ws, base + ":local")
        assert loc["queued"] == 0 and loc["status"] == "pending", loc
    else:
        assert _docs_of(ws, base) == set(docs)
        assert _row(ws, base + ":local") is None
    assert _row(ws, base + ":person") is None   # the part itself is the person's: no second one


def test_the_cap_step_holds_when_the_job_puts_the_rest_of_the_part_back_at_once():
    """A document's cap is reached while a check's part waits. The hand-out takes the part out of the queue, and the job that
    follows the queue soon puts it back with the other documents' excerpts alone. Here it does so before the machine looks."""
    state = QueueJourney()
    state.team()
    take, back = state.take_batch, []

    def take_then_the_job_looks(*a, **k):
        got = take(*a, **k)
        main = f"check:{state.checks[-1].claims[0]}"
        end = time.time() + 20
        while time.time() < end and not back:
            row = next(t for t in state.task_rows() if t["task_id"] == main)
            if row["queued"] == 1 and not state.passages_of(main, "a") - state.ledger_of("a"):
                back.append(row)
            time.sleep(0.02)
        return got

    state.take_batch = take_then_the_job_looks
    state.second_line_cap("a", "kelp")
    assert back, "the job never put the rest of the part back, so this test tried nothing"
    state.teardown()
