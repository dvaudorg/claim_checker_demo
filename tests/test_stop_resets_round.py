"""0.19.17: Stop resets a further round of a check.

The owner's report: a document added as "Only a local AI" was read with *Read it*; the job's local side waited for its
Start, the job was stopped, and the document was then switched to "Claude may read it". The local model's panel stayed
on the result ("waits for your local model", Start, Judge them myself) and *Read it* never came back, so Claude could
not read the document. The rule now: Stop takes back what no model read in a further round (Read it, Read these, Read
more excerpts, Search with other words), so the page shows the button that asked for it again; clicked again, the
document's setting at that moment decides who reads it.
"""
from __future__ import annotations

import json
import time

import pytest
from helpers_mixed_corpus import LOCAL_MARK, Cloud, _doc, mixed_project, use_local_model
from test_local_memory import GB, HYP, Watched, mixed  # noqa: F401 (the fixture)
from test_n5_unread_documents import project  # noqa: F401 (the fixture)

from enlens_claims import access, claimcheck, home as home_mod, ingest, taskqueue, tasks
from enlens_claims.gui.api_common import Jobs


def _until(cond, timeout: float = 30, step: float = 0.02) -> None:
    t0 = time.monotonic()
    while not cond():
        if time.monotonic() - t0 > timeout:
            raise AssertionError("the condition was not met in time")
        time.sleep(step)


def _ended(job) -> bool:
    return job.state in ("done", "error", "cancelled") and job.finished is not None


def _tasks(ws, hid: str) -> list[str]:
    cids = [r[0] for r in ws.query("SELECT claim_id FROM user_claims WHERE hyp_id=?", (hid,))]
    return sorted(t["task_id"] for c in cids for t in claimcheck._check_tasks(ws, c))


@pytest.fixture
def checked(tmp_path, monkeypatch):
    """A check of the mixed project read in full, then a new document only the local model may read."""
    monkeypatch.setenv("ENLENS_HOME", str(tmp_path / "home"))
    monkeypatch.delenv("ENLENS_LOCAL_ONLY", raising=False)
    ws = home_mod.create_project("Mixed")
    mixed_project(ws, tmp_path / "corpus")
    local, cloud = Watched(free=64 * GB), Cloud()
    use_local_model(monkeypatch, local)
    hid = claimcheck.check_hypothesis(ws, HYP, cloud, "claude-opus", k=12, per_doc=4)  # no job: no gate, read at once
    assert not claimcheck.local_waiting(ws, [hid])
    time.sleep(1.1)  # added_at has whole seconds
    (tmp_path / "new").mkdir()
    (tmp_path / "new" / "later_study.txt").write_text(_doc("Later study on hydrogen and water", LOCAL_MARK))
    ingest.ingest(ws, [tmp_path / "new"], ai_access="cloud")
    new = ws.scalar("SELECT doc_id FROM documents WHERE title LIKE 'Later study%'")
    access.set_documents(ws, [new], "local")
    assert [d["doc_id"] for d in claimcheck.new_documents(ws, hid) if d["matching"]] == [new]
    local.sent.clear()
    cloud.sent.clear()
    return ws, hid, new, local, cloud


def _read_new(jobs, ws, hid, cloud):
    def run(job):
        return claimcheck.read_new_documents(ws, hid, cloud, "claude-opus", k=4, should_stop=job.cancel.is_set)

    return jobs.start("read-new", "Reading the new documents", "Mixed", run, uses_model=True)


def test_stop_while_the_local_side_waits_brings_read_it_back(checked):
    ws, hid, new, local, cloud = checked
    before = _tasks(ws, hid)
    jobs = Jobs()
    job = _read_new(jobs, ws, hid, cloud)
    _until(lambda: job.gate.involved and job.gate.busy())
    assert claimcheck.local_waiting(ws, [hid])            # the round's local part waits for the local Start
    jobs.cancel(job)
    _until(lambda: _ended(job))
    assert job.state == "cancelled", job.error
    assert local.sent == []
    # reset: no round left behind, no panel that waits for the local model, and Read it is back
    assert _tasks(ws, hid) == before
    assert not claimcheck.local_waiting(ws, [hid])
    assert claimcheck.hypothesis_result(ws, hid)["waiting_local"] == 0
    assert [d["doc_id"] for d in claimcheck.new_documents(ws, hid) if d["matching"]] == [new]


def test_after_the_reset_a_loosened_document_goes_to_claude(checked):
    ws, hid, new, local, cloud = checked
    jobs = Jobs()
    job = _read_new(jobs, ws, hid, cloud)
    _until(lambda: job.gate.involved and job.gate.busy())
    jobs.cancel(job)
    _until(lambda: _ended(job))
    access.set_documents(ws, [new], "cloud")              # the person lets Claude read it after all
    again = _read_new(jobs, ws, hid, cloud)                # Read it, once more
    _until(lambda: _ended(again))
    assert again.state == "done", again.error
    assert local.sent == [] and LOCAL_MARK.lower() in cloud.text()
    assert not claimcheck.local_waiting(ws, [hid])
    assert claimcheck.new_documents(ws, hid) == []
    assert not any(t.endswith(":local") and ":r" in t for t in _tasks(ws, hid))


def test_the_local_start_still_reads_and_nothing_is_reset(checked):
    ws, hid, new, local, cloud = checked
    jobs = Jobs()
    job = _read_new(jobs, ws, hid, cloud)
    _until(lambda: job.gate.involved and job.gate.busy())
    job.gate.open()
    _until(lambda: _ended(job))
    assert job.state == "done", job.error
    assert local.sent and not claimcheck.local_waiting(ws, [hid])
    assert claimcheck.new_documents(ws, hid) == []


def test_claudes_part_stays_and_only_the_waiting_local_part_goes(checked, tmp_path):
    ws, hid, new, local, cloud = checked
    cid = ws.scalar("SELECT claim_id FROM user_claims WHERE hyp_id=?", (hid,))
    (tmp_path / "open").mkdir()   # excerpts Claude may read that the check has not read yet
    (tmp_path / "open" / "open_note.txt").write_text(_doc("Open note on hydrogen and water", None))
    ingest.ingest(ws, [tmp_path / "open"], ai_access="cloud")
    # a round of both: Claude's part read, the local part still waiting (as after a Stop before the local Start)
    r = claimcheck.more_passages(ws, cid, k=8, model="claude-opus", main_levels=("cloud",), local_reader=True)
    parts = r["parts"]
    assert {"main", "local"} <= set(parts)
    from enlens_claims import tasks

    tasks.run_one(ws, parts["main"], cloud, "claude-opus")
    assert claimcheck._undo_unread(ws, cid, parts)
    ids = _tasks(ws, hid)
    assert parts["main"] in ids and parts["local"] not in ids
    assert not claimcheck.local_waiting(ws, [hid])
    # nothing left to take back the second time
    assert not claimcheck._undo_unread(ws, cid, parts)


def test_other_words_stopped_take_their_search_words_back(checked):
    ws, hid, new, local, cloud = checked
    cid = ws.scalar("SELECT claim_id FROM user_claims WHERE hyp_id=?", (hid,))
    terms_before = ws.scalar("SELECT terms_json FROM user_claims WHERE claim_id=?", (cid,))
    jobs = Jobs()

    def run(job):
        return claimcheck.continue_check(ws, cid, cloud, "claude-opus", k=8, terms=["groundwater", "electrolysis"],
                                         should_stop=job.cancel.is_set, doc_ids=[new])

    job = jobs.start("more", "Reading more passages", "Mixed", run, uses_model=True)
    _until(lambda: job.gate.involved and job.gate.busy())
    jobs.cancel(job)
    _until(lambda: _ended(job))
    assert job.state == "cancelled", job.error
    assert not claimcheck.local_waiting(ws, [hid])
    assert ws.scalar("SELECT terms_json FROM user_claims WHERE claim_id=?", (cid,)) == terms_before


# -- mut-store: what Stop takes back of a round that has a part for the person ------------------------------------------
def _round_waiting(ws):
    """A check by queue, its one round made and nothing answered: Claude's part waits in the queue, the local part for the
    local model's Start, and the part of the No-AI document is the person's. Returns (check id, claim id, parts)."""
    with tasks.queueing():
        hid = claimcheck.queue_check(ws, HYP, None, k=12, per_doc=4, expand=False)
    taskqueue.advance(ws)
    cid = ws.scalar("SELECT claim_id FROM user_claims WHERE hyp_id=?", (hid,))
    parts = {"main": f"check:{cid}", "local": f"check:{cid}:local", "person": f"check:{cid}:person"}
    assert {k: ws.scalar("SELECT status FROM tasks WHERE task_id=?", (t,)) for k, t in parts.items()} == \
        {"main": "pending", "local": "pending", "person": "done"}
    return hid, cid, parts


def _present(ws, parts):
    return {k for k, t in parts.items() if ws.scalar("SELECT 1 FROM tasks WHERE task_id=?", (t,))}


@pytest.mark.parametrize("judged_how", ["verdict_on_the_row", "note_on_the_row", "judgements_row", "nothing"])
def test_stop_keeps_a_part_the_person_judged_an_excerpt_of_beside_the_waiting_local_part(mixed, monkeypatch, judged_how):
    """mut-store `_undo_unread` 49-65 and `_person_judged` 15/25/26/29/32/33: Stop takes back what no model read, but never an excerpt
    the person judged or commented on, however that is recorded: their part stays, and only Claude's and the local part go.
    Nobody judged anything: every part of the round goes."""
    ws, ids = mixed
    use_local_model(monkeypatch, Watched(free=64 * GB))
    hid, cid, parts = _round_waiting(ws)
    pid = json.loads(ws.scalar("SELECT payload_json FROM tasks WHERE task_id=?", (parts["person"],)))["passages"][0]["passage_id"]
    row = f"v{tasks._h(parts['person'], pid)}"
    with ws.connect() as cx:
        if judged_how == "verdict_on_the_row":
            cx.execute("UPDATE verifications SET user_verdict='supports' WHERE ver_id=?", (row,))
        elif judged_how == "note_on_the_row":
            cx.execute("UPDATE verifications SET user_note='ask them' WHERE ver_id=?", (row,))
        elif judged_how == "judgements_row":
            cx.execute("INSERT INTO judgements(claim_id, passage_id, person_id, verdict) VALUES (?,?,'p1','supports')", (cid, pid))
    with ws.connect() as cx:
        assert claimcheck._person_judged(cx, cid, parts["person"]) is (judged_how != "nothing")
        assert claimcheck._person_judged(cx, cid, "check:nobody:person") is False     # a part that is not there
    assert claimcheck._undo_unread(ws, cid, parts) is True
    assert _present(ws, parts) == (set() if judged_how == "nothing" else {"person"})


@pytest.mark.parametrize("local_state", ["done", "failed"])
def test_stop_keeps_a_round_whose_local_part_the_local_model_has_already_read(mixed, monkeypatch, local_state):
    """mut-store `_undo_unread` 13/15-17/19-23: the local model read its part (or failed on it): nothing is taken back, and Stop
    says it took nothing back."""
    ws, ids = mixed
    use_local_model(monkeypatch, Watched(free=64 * GB))
    hid, cid, parts = _round_waiting(ws)
    with ws.connect() as cx:
        cx.execute("UPDATE tasks SET status=? WHERE task_id=?", (local_state, parts["local"]))
    assert claimcheck._undo_unread(ws, cid, parts) is False
    assert _present(ws, parts) == {"main", "local", "person"}


@pytest.mark.parametrize("main_state, local_state", [("done", "pending"), ("failed", "pending"), ("done", "retry"), ("failed", "retry")])
def test_stop_takes_back_only_the_local_part_when_claude_has_answered_or_failed(mixed, monkeypatch, main_state, local_state):
    """mut-store `_undo_unread` 30/31/38/39: Claude's part is answered or failed and the local part waits (a fresh wait or a retry):
    only the local part goes."""
    ws, ids = mixed
    use_local_model(monkeypatch, Watched(free=64 * GB))
    hid, cid, parts = _round_waiting(ws)
    with ws.connect() as cx:
        cx.execute("UPDATE tasks SET status=?, queued=0 WHERE task_id=?", (main_state, parts["main"]))
        cx.execute("UPDATE tasks SET status=? WHERE task_id=?", (local_state, parts["local"]))
    assert claimcheck._undo_unread(ws, cid, parts) is True
    assert _present(ws, parts) == {"main", "person"}


def test_putting_the_local_part_back_keeps_each_excerpt_the_person_judged_or_commented_on(mixed, monkeypatch):
    """mut-store `local_again` 57/58: after Judge it myself, a verdict (with or without a judgements row) and a comment alone each
    keep their excerpt's row when the person changes their mind; an excerpt they did nothing to loses its empty row."""
    ws, ids = mixed
    use_local_model(monkeypatch, Watched(need=int(8.1 * GB), free=int(6.5 * GB)))
    hid, cid, parts = _round_waiting(ws)
    assert claimcheck.judge_local_yourself(ws, hid) > 3
    pids = [p["passage_id"] for p in json.loads(ws.scalar("SELECT payload_json FROM tasks WHERE task_id=?", (parts["local"],)))["passages"]]
    claimcheck.set_judgement(ws, cid, pids[0], "supports")                       # a verdict, with its judgements row
    with ws.connect() as cx:
        cx.execute("UPDATE verifications SET user_note='ask them' WHERE subject_id=? AND passage_id=?", (cid, pids[1]))   # a comment only
        cx.execute("UPDATE verifications SET user_verdict='refutes' WHERE subject_id=? AND passage_id=?", (cid, pids[2]))  # a verdict on the row only
    assert claimcheck.local_again(ws, hid) == len(pids)
    kept = {r[0] for r in ws.query("SELECT passage_id FROM verifications WHERE subject_kind='user_claim' AND subject_id=? AND "
                                   "model='person'", (cid,))}
    assert {p for p in pids if p in kept} == set(pids[:3])


# -- mut-store: Stop and errors in a further round of a check with several parts -----------------------------------------
PART_TWO = "Electrolysis needs large amounts of fresh water for every kilogram of hydrogen."


@pytest.fixture
def two_parts(tmp_path, monkeypatch):
    """A check of two parts, read in full, then a new document Claude may read that both parts find excerpts in."""
    monkeypatch.setenv("ENLENS_HOME", str(tmp_path / "home"))
    monkeypatch.delenv("ENLENS_LOCAL_ONLY", raising=False)
    ws = home_mod.create_project("Mixed")
    mixed_project(ws, tmp_path / "corpus")
    cloud = Cloud()
    use_local_model(monkeypatch, None)
    hid = claimcheck.check_hypothesis(ws, HYP + " " + PART_TWO, cloud, "claude-opus", k=12, per_doc=4,
                                      parts=[{"text": HYP, "role": None}, {"text": PART_TWO, "role": None}])
    assert ws.scalar("SELECT COUNT(*) FROM user_claims WHERE hyp_id=?", (hid,)) == 2
    time.sleep(1.1)  # added_at has whole seconds
    (tmp_path / "new").mkdir()
    (tmp_path / "new" / "later_study.txt").write_text(_doc("Later study on hydrogen and water", None))
    ingest.ingest(ws, [tmp_path / "new"], ai_access="cloud")
    new = ws.scalar("SELECT doc_id FROM documents WHERE title LIKE 'Later study%'")
    assert [d["doc_id"] for d in claimcheck.new_documents(ws, hid) if d["matching"]] == [new]
    cloud.sent.clear()
    return ws, hid, new, cloud


class Boom(RuntimeError):
    """A crash the program has no word for."""


def _new_matching(ws, hid) -> list[str]:
    return [d["doc_id"] for d in claimcheck.new_documents(ws, hid) if d["matching"]]


def test_a_stopped_read_it_asks_no_model_and_leaves_the_check_as_it_was(two_parts):
    """mut-store `read_new_documents` 44/54: the job's Stop reaches the reading of each part, so Claude is not asked at all once
    stopped (not asked and the round taken back afterwards), and Read it is still there."""
    from enlens_claims.llm import BackendError

    ws, hid, new, cloud = two_parts
    before = _tasks(ws, hid)
    with pytest.raises(BackendError, match="Stopped"):
        claimcheck.read_new_documents(ws, hid, cloud, "claude-opus", k=4, should_stop=lambda: True)
    assert cloud.sent == [] and _tasks(ws, hid) == before and _new_matching(ws, hid) == [new]


def test_an_error_half_way_through_read_it_takes_back_the_round_of_the_part_already_made(two_parts, monkeypatch):
    """mut-store `read_new_documents` 96-99: the first part's round was made (the document is No AI: its excerpts wait for the
    person), the second part failed: the error is the job's, the first part's round is gone and the document waits for Read it."""
    ws, hid, new, cloud = two_parts
    access.set_documents(ws, [new], "none")
    before = _tasks(ws, hid)
    real, calls = claimcheck.continue_check, []

    def flaky(ws_, cid, *a, **k):
        if calls:
            raise Boom("the second part went wrong")
        calls.append(cid)
        return real(ws_, cid, *a, **k)

    monkeypatch.setattr(claimcheck, "continue_check", flaky)
    with pytest.raises(Boom):
        claimcheck.read_new_documents(ws, hid, cloud, "claude-opus", k=4)
    assert len(calls) == 1 and _tasks(ws, hid) == before and _new_matching(ws, hid) == [new]


def test_read_it_counts_every_part_reports_its_progress_and_the_document_is_no_longer_new(two_parts, tmp_path):
    """mut-store `read_new_documents` 46/56 (progress), 60-67 (its three words), 52 (k), 75/78/82/86 (what it returns per part),
    136 (read twice: the second reading moves the mark on to the newest document), 140/143 (the answer before and after is this check's)."""
    ws, hid, _new, cloud = two_parts
    claims = [r[0] for r in ws.query("SELECT claim_id FROM user_claims WHERE hyp_id=? ORDER BY part, rowid", (hid,))]
    seen: list[tuple] = []
    out = claimcheck.read_new_documents(ws, hid, cloud, "claude-opus", k=2, progress=lambda *a: seen.append(a))
    assert seen and all(len(a) == 3 and isinstance(a[0], str) and isinstance(a[1], str) and isinstance(a[2], dict)
                        for a in seen), seen
    assert any(a[2] for a in seen)
    assert [(r["claim_id"], r["round"], r["passages"], r["ok"]) for r in out["rounds"]] == [(c, 2, 2, True) for c in claims]
    assert (out["documents"], out["matching"], out["passages"], out["failed"]) == (1, 1, 4, False)
    assert out["before"]["supports"] == 2 and out["after"]["supports"] == 4 and out["changed"] == "evidence"
    assert _new_matching(ws, hid) == [] and claimcheck.new_documents(ws, hid) == []
    assert ws.scalar("SELECT docs_checked_at FROM hypotheses WHERE hyp_id=?", (hid,))
    again = claimcheck.read_new_documents(ws, hid, Cloud(), "claude-opus", k=2)   # nothing new: nothing read, no answer to compare
    assert (again["matching"], again["passages"], again["rounds"], again["before"], again["after"]) == (0, 0, [], None, None)
    # a later check of its own and a second new document: Read it again reads that one, and is about this check
    other = claimcheck.check_hypothesis(ws, "Hydrogen projects can create local jobs.", cloud, "claude-opus", k=2)
    time.sleep(1.1)
    (tmp_path / "more").mkdir()
    (tmp_path / "more" / "third_study.txt").write_text(_doc("Third study on hydrogen and water", None))
    ingest.ingest(ws, [tmp_path / "more"], ai_access="cloud")
    third = ws.scalar("SELECT doc_id FROM documents WHERE title LIKE 'Third study%'")
    assert _new_matching(ws, hid) == [third]
    out = claimcheck.read_new_documents(ws, hid, cloud, "claude-opus", k=2)
    assert out["hyp_id"] == hid and out["matching"] == 1 and out["before"] is not None and out["after"] is not None
    assert out["after"] == claimcheck._answer_now(ws, hid) and out["after"] != claimcheck._answer_now(ws, other)
    assert _new_matching(ws, hid) == []
    assert ws.scalar("SELECT mark FROM doc_marks WHERE owner=?", ("r:" + hid,)) == ws.scalar("SELECT MAX(rowid) FROM documents")


# -- mut-store: Stop of Read these (the documents the check never read) -------------------------------------------------
def _read_these_no_ai(project, stop_at_the_end: bool):  # noqa: F811
    """A check, then Read these for a document the person marked No AI (its excerpts wait for the person). Returns
    (ws, hid, doc, tasks before, the result or the exception)."""
    from test_n5_unread_documents import _check

    ws, ids = project
    hid = _check(ws)
    doc = ids["desalination"]
    access.set_documents(ws, [doc, ids["solar"], ids["irena."]], "none")   # every document Read these would read
    assert doc in {d["doc_id"] for d in claimcheck.unread_documents(ws, hid)["matching"]}
    before = _tasks(ws, hid)
    flag = {"stop": False}

    def progress(step, message, info=None):
        if stop_at_the_end and step == "grade_done":
            flag["stop"] = True   # the Stop is pressed as the last part finishes: nothing is left to interrupt

    try:
        out = claimcheck.read_unread_documents(ws, hid, __import__("test_n5_unread_documents").BE, "m", k=4,
                                               progress=progress, should_stop=lambda: flag["stop"])
    except Exception as e:  # noqa: BLE001
        out = e
    return ws, hid, doc, before, out


def test_read_these_keeps_a_round_nobody_stopped_even_when_it_waits_for_the_person(project):  # noqa: F811
    """mut-store `read_unread_documents` 161 (`or`): an unjudged round for the person is taken back only by a Stop."""
    ws, hid, doc, before, out = _read_these_no_ai(project, stop_at_the_end=False)
    assert isinstance(out, dict) and out["failed"] is False and len(out["rounds"]) == 1
    assert len(_tasks(ws, hid)) == len(before) + 1 and any(t.endswith(":person") and ":r" in t for t in _tasks(ws, hid))
    assert doc not in {d["doc_id"] for d in claimcheck.unread_documents(ws, hid)["matching"]}


def test_a_stop_as_read_these_finishes_takes_its_round_back_and_ends_the_job_as_stopped(project):  # noqa: F811
    """mut-store `read_unread_documents` 162, 165-172: a Stop pressed after the last part was read (its round waits for the
    person): the round is gone, the documents wait for Read these again, and the job ends as stopped."""
    from enlens_claims.llm import BackendError

    ws, hid, doc, before, out = _read_these_no_ai(project, stop_at_the_end=True)
    assert isinstance(out, BackendError) and "Stopped" in str(out), out
    assert _tasks(ws, hid) == before
    assert doc in {d["doc_id"] for d in claimcheck.unread_documents(ws, hid)["matching"]}


def test_a_stopped_read_these_asks_no_model(project):  # noqa: F811
    """mut-store `read_unread_documents` 158-160: the job's Stop reaches the first part (nothing is asked, `Stopped.` is the
    answer), and what ends the job is its own error, not one made by taking the rounds back."""
    from test_n5_unread_documents import _check

    from enlens_claims.llm import BackendError

    ws, _ids = project
    hid = _check(ws)
    before = _tasks(ws, hid)
    asked = Cloud()
    with pytest.raises(BackendError, match="Stopped"):
        claimcheck.read_unread_documents(ws, hid, asked, "m", k=4, should_stop=lambda: True)
    assert asked.sent == [] and _tasks(ws, hid) == before


# -- mut-store: Stop reaches a batch ---------------------------------------------------------------------------------------
def _stop_from_the_second_look():
    """False for the batch's own look before an item, True from the next look: the Stop comes while the item is read."""
    looks = []

    def stop() -> bool:
        looks.append(1)
        return len(looks) > 1

    return stop


def test_stop_reaches_the_check_a_batch_is_reading_and_the_batch_says_it_stopped(project):  # noqa: F811
    """mut-store `check_batch` 12, `_check_each` 44/54: a Stop pressed while a hypothesis of a batch is read stops that reading
    (nothing is asked), and the batch ends as stopped with nothing checked."""
    from test_n5_unread_documents import CLAIM

    ws, _ids = project
    asked = Cloud()
    out = claimcheck.check_batch(ws, [{"text": CLAIM}], asked, "m", should_stop=_stop_from_the_second_look(), k=2)
    assert out["stopped"] == "Stopped." and out["checked"] == [] and out["errors"] == [] and asked.sent == []
    again = claimcheck.check_batch(ws, [{"text": CLAIM}], asked, "m", should_stop=lambda: True, k=2)
    assert again["stopped"] == "Stopped." and again["checked"] == [] and asked.sent == []
    assert not ws.scalar("SELECT COUNT(*) FROM hypotheses")


@pytest.fixture
def waiting_second(checked):
    ws, hid, _new, _local, cloud = checked
    access.set_documents(ws, [_new], "cloud")
    return ws, hid, cloud


def test_stop_reaches_a_second_opinion(waiting_second):
    """mut-store `second_opinion` 4: a Stop pressed before the second opinion reads asks the second model nothing."""
    from enlens_claims.llm import BackendError

    ws, hid, asked = waiting_second
    with pytest.raises(BackendError, match="Stopped"):
        claimcheck.second_opinion(ws, [hid], asked, "claude-opus", "claude-sonnet", should_stop=lambda: True)
    assert "second" not in asked.kinds
