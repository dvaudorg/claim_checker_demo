"""Phase 2, the mixed-run machine (tests/test_queue_journey.py): what it found (Q1 to Q3, fixed) and what the triage of its
findings suspected (S1 to S7), as plain tests (spec and triage: .claude/audits/2026-11-19-phase2/queue-spec.md and
queue-triage.md).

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
def test_q1_a_check_prepared_on_the_command_line_stops_waiting_when_a_document_turns_local():
    state = QueueJourney()
    state.team()
    chk = state.start_check("kelp", 1, False, "cli")                  # `enlens prepare check`: its round waits in the queue
    assert state.status_of(chk.hyp) == "waiting"
    state.change_access("e", "local", probe=False)                    # Documents: Only a local AI
    page = state.queue_page()                                        # the queue panel (it also moves the checks on)
    assert page["waiting"] == 0 and page["being_answered"] == 0       # nothing waits for Claude Code any more
    assert state.status_of(chk.hyp) != "waiting"
    state.teardown()


def test_q1_the_same_with_no_ai_the_excerpts_wait_for_the_person_and_nothing_is_queued():
    state = QueueJourney()
    state.team()
    chk = state.start_check("kelp", 1, False, "cli")
    state.change_access("e", "none", probe=False)
    state.queue_page()
    assert state.status_of(chk.hyp) != "waiting"
    page = state.page(chk.hyp)
    items = [it for p in page["parts"] for it in p["passages"] if it["doc_id"] == state.doc["e"]]
    assert items and all(it["read_by"] == "you" and it["waiting_for_you"] for it in items)
    assert not [t for t in state.task_rows() if t["kind"] == "check" and t["queued"] == 1 and t["status"] in ("pending", "retry")]
    state.teardown()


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
    state.change_access("e", "local", probe=False)
    state.until(lambda: "keeps these excerpts from every cloud AI" in json.dumps(state.job_view(chk.job).get("progress")),
                "the job says the excerpts wait for the person", 10)
    state.until(lambda: state.status_of(chk.hyp) != "waiting", "the check stops waiting", 10)
    state.teardown()


def test_q1_through_the_apps_own_route_the_check_stops_waiting():
    state = QueueJourney()
    state.team()
    chk = state.start_check("kelp", 1, False, "queue")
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
    """S2: Stop on *Look before checking* withdrew the `decompose:` task of a check by queue started meanwhile."""
    state = QueueJourney()
    state.team()
    state.set_route("queue")
    body = {"text": tqj.claim_text("kelp", "S") + " " + tqj.claim_text("gull", "R"), "k": 15, "per_doc": 5, "expand": False,
            "semantic": False, "second_pass": False, "decompose": True}
    state.call("POST", state.pq() + "/checks", body)
    state.until(lambda: [t for t in state.task_rows() if t["task_id"].startswith("decompose:") and t["queued"] == 1], "decompose is queued")
    r = state.call("POST", state.pq() + "/prepare", {"text": body["text"], "decompose": True, "expand": False})
    state.until(lambda: [t for t in state.task_rows() if t["task_id"].startswith("decompose:") and t["queued"] == 1], "decompose of the preparation", 10)
    state.call("POST", f"/api/jobs/{r['job']['id']}/cancel", {})
    state.until(lambda: state.job_view(r["job"]["id"])["state"] not in ("queued", "running"), "the preparation has ended")
    assert [t for t in state.task_rows() if t["task_id"].startswith("decompose:") and t["queued"] == 1 and t["status"] == "pending"]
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
# The triage's suspicions the machine did not find (queue-triage.md §7)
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


@pytest.mark.xfail(strict=True, reason="SUSPECT-Q6: a label run whose tasks the person took out ends 'done' (failed 1) without saying so")
def test_s6_a_label_run_whose_tasks_are_taken_out_by_the_person_does_not_end_as_if_finished():
    state = QueueJourney()
    state.team()
    rec = state.start_labels(("a",), "queue")
    assert rec
    state.call("POST", state.pq() + "/queue/withdraw", {"kind": "label"})
    state.until(lambda: state.job_view(rec["id"])["state"] not in ("queued", "running"), "the run ends")
    v = state.job_view(rec["id"])
    said = json.dumps([v.get("state"), v.get("error"), v.get("result")]).lower()
    assert v["state"] != "done" or "taken out" in said or "withdrawn" in said, said
    state.teardown()


@pytest.mark.xfail(strict=True, reason="SUSPECT-Q7: the late-submit reply says 'handed to another session' when none took the task "
                                       "(the fix, the triage's wording, changes tests/test_ai_guard.py 286, which pins the old words)")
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
