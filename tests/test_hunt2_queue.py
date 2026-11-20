"""Phase 2, the mixed-run machine (tests/test_queue_journey.py): what it found, as plain tests.

Each finding is a strict expected failure (`xfail(strict=True)`: it turns into a failure by itself the day the fault is
fixed, which is the sign to take the marker off), in two forms: a small direct test through the routes a person or a helper
takes, and the program the machine would print (pasted as it is, the machine's exemption for exactly that behaviour switched
off so that the property sees it). The machine goes on hunting past a finding with a named, counted exemption
(`KNOWN["Q<n>"]`, `# FOUND-Q<n>`).

Settled first (the designer's two suspicions):
  Q1 stands, through the command line's route (a check prepared by `enlens prepare check` has no job of the app to follow
     it); through the app's own route it does not: the job that follows a check hands the held part to the person within a
     poll, and says so (`held_parts`, `hand_to_person`), so a person who started the check in the app never meets it.
  Q2 stands, through two label runs of two codebooks (the server refuses two runs of one codebook, 409, so the designer's
     "two label runs on different documents" cannot overlap; two codebooks can).
  Q3 is the machine's own (a job's local gate against the page).
"""
from __future__ import annotations

import pytest

import test_queue_journey as tqj
from test_queue_journey import QueueJourney, _queue_clean_up  # noqa: F401  (the fixture puts a failed program's server away)


@pytest.fixture
def no_exemptions(monkeypatch):
    """The machine's exemptions off, as ENLENS_QUEUE_NO_EXEMPTIONS=1 does."""
    monkeypatch.setattr(tqj, "EXEMPT", False)


# ---------------------------------------------------------------------------------------------------------------------
# FOUND-Q1 (P3 every check settles): a check prepared on the command line, whose round waits in the queue, is stranded when a
# cloud document of the round turns local or none
# manual/privacy.md 166: "A check that was waiting for Claude Code when a document's setting changed stops waiting and says
# so: its excerpts are then for the local model or for you."
# ---------------------------------------------------------------------------------------------------------------------
@pytest.mark.xfail(strict=True, reason="FOUND-Q1: a command-line check stays waiting for ever when a document of its round turns local")
def test_q1_a_check_prepared_on_the_command_line_stops_waiting_when_a_document_turns_local():
    state = QueueJourney()
    state.team()
    chk = state.start_check("kelp", 1, False, "cli")                  # `enlens prepare check`: its round waits in the queue
    assert state.status_of(chk.hyp) == "waiting"
    state.change_access("e", "local", probe=False)                    # Documents: Only a local AI
    page = state.queue_page()                                        # the queue panel (it also moves the checks on)
    assert page["waiting"] == 0 and page["being_answered"] == 0       # nothing waits for Claude Code any more
    left = [t["task_id"] for t in state.task_rows() if t["status"] in ("pending", "retry")]
    assert not any(t.endswith(":local") for t in left)                 # and no local part waits for the local model
    # the promise: it stops waiting (its excerpts are for the local model or for the person)
    assert state.status_of(chk.hyp) != "waiting", f"still waiting, with nothing that waits for anything: {left}"
    state.teardown()


@pytest.mark.xfail(strict=True, reason="FOUND-Q1: the program the machine printed (M4 through the command line's check)")
def test_q1_the_machines_program(no_exemptions):
    state = QueueJourney()
    state.team()
    state.inv_queue()
    state.inv_views()
    state.macro_a(flag=False, how='myself', to='local', topic='gull', verdict='supports', via='cli', which=2, x='app', y='app')
    state.inv_queue()
    state.inv_views()
    state.teardown()


def test_q1_through_the_apps_own_route_the_check_stops_waiting(monkeypatch):
    """The same flip, a check started in the app: the job that follows it hands the held part to the person (this passes)."""
    state = QueueJourney()
    state.team()
    chk = state.start_check("kelp", 1, False, "queue")
    state.change_access("e", "local", probe=False)
    state.until(lambda: state.status_of(chk.hyp) != "waiting", "the app's check stops waiting")
    state.teardown()


# ---------------------------------------------------------------------------------------------------------------------
# FOUND-Q2 (P3 Stop): Stop on one label run takes out the waiting tasks of another label run
# manual/claude-code.md 147: "Stop on a waiting page takes its tasks that no session has taken yet out of the queue"
# (gui/server.py start_job: `taskqueue.withdraw(ws, kinds, since=since)`: every waiting task of the kind queued since that
# job started, whoever's they are)
# ---------------------------------------------------------------------------------------------------------------------
def _two_label_runs(state):
    state.set_route("queue")
    state.ensure_cb2()
    a = state.start_labels(("a",), "queue", fw="cb")
    b = state.start_labels(("b",), "queue", fw="cb2")
    assert a and b
    return a, b


@pytest.mark.xfail(strict=True, reason="FOUND-Q2: Stop on a label run takes out the waiting tasks of another label run")
def test_q2_stop_on_one_label_run_leaves_the_other_runs_tasks():
    state = QueueJourney()
    state.team()
    a, b = _two_label_runs(state)
    mine = {t["task_id"] for t in state.task_rows() if t["task_id"].startswith("label:cb2:") and t["status"] == "pending"}
    assert mine, "the second run has queued no task"
    state.call("POST", f"/api/jobs/{a['id']}/cancel", {})
    state.until(lambda: state.job_view(a["id"])["state"] not in ("queued", "running"), "the first run has ended")
    left = {t["task_id"] for t in state.task_rows() if t["task_id"].startswith("label:cb2:")}
    assert mine <= left, f"Stop on the first run took the second run's waiting tasks out of the queue: {sorted(mine - left)}"
    state.teardown()


@pytest.mark.xfail(strict=True, reason="FOUND-Q2: the program the machine printed (two label runs, Stop on one)")
def test_q2_the_machines_program(no_exemptions):
    state = QueueJourney()
    state.team()
    state.inv_queue()
    state.inv_views()
    state.two_label_runs(flag=True)
    state.inv_queue()
    state.inv_views()
    state.teardown()


# ---------------------------------------------------------------------------------------------------------------------
# FOUND-Q3 (a local gate, job view against page): the job of a check made by the app's own backend whose local part waits at
# the local gate goes on saying "n excerpts wait for the local model", and never ends, after those excerpts were handed to
# the person (Judge it myself) or read by another job (Read them now)
# manual/local-models.md 163: Judge it myself "hands those excerpts to you ... no model reads them"
# ---------------------------------------------------------------------------------------------------------------------
@pytest.mark.xfail(strict=True, reason="FOUND-Q3: a check job's local gate still counts excerpts handed to the person")
def test_q3_the_job_stops_waiting_for_the_local_model_when_the_excerpts_go_to_the_person():
    state = QueueJourney()
    state.team()
    state.set_local(True)
    chk = state.start_check("kelp", 1, False, "app")                  # the app's backend answers; its local part waits for Start
    view = state.job_view(chk.job)
    assert view["state"] == "running" and view["local"]["waiting"] == 3 and state.page(chk.hyp)["waiting_local"] == 3
    state.call("POST", f"{state.pq()}/hypotheses/{chk.hyp}/judge-local", {})      # Judge it myself
    assert state.page(chk.hyp)["waiting_local"] == 0                  # the page: nothing waits for the local model
    state.until(lambda: state.job_view(chk.job)["state"] not in ("queued", "running")
                or state.job_view(chk.job)["local"]["waiting"] == 0, "the job lets go of the excerpts it no longer waits for", 3)
    state.teardown()


@pytest.mark.xfail(strict=True, reason="FOUND-Q3: the program the machine printed (the app's check, Judge it myself)")
def test_q3_the_machines_program(no_exemptions):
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
