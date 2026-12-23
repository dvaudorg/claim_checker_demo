"""0.19.17: a second opinion compares with a first reading, so it is never asked of excerpts no model has read yet.

The owner's report: "second opinion differs on 7" in the Hypotheses list and "judged 7 differently" on the result,
but no card on the page showed where. All seven were excerpts of a new document still waiting for the local model:
Claude's second opinion had read them (the document had been switched to "Claude may read it"), there was no first
reading to compare with, so each counted as a difference, and such excerpts are not drawn as cards.
"""
from __future__ import annotations

import pytest
from helpers import a_later_second
from helpers_mixed_corpus import LOCAL_MARK, Cloud, _doc, mixed_project, use_local_model
from test_local_memory import GB, HYP, Watched

from enlens_claims import access, claimcheck, home as home_mod, ingest


@pytest.fixture
def waiting(tmp_path, monkeypatch):
    """A check read in full, then a further round of a new local document whose local part waits; the document is
    then switched to Claude may read it."""
    monkeypatch.setenv("ENLENS_HOME", str(tmp_path / "home"))
    monkeypatch.delenv("ENLENS_LOCAL_ONLY", raising=False)
    ws = home_mod.create_project("Mixed")
    mixed_project(ws, tmp_path / "corpus")
    use_local_model(monkeypatch, Watched(free=64 * GB))
    cloud = Cloud()
    hid = claimcheck.check_hypothesis(ws, HYP, cloud, "claude-opus", k=12, per_doc=4)
    a_later_second()
    (tmp_path / "new").mkdir()
    (tmp_path / "new" / "later_study.txt").write_text(_doc("Later study on hydrogen and water", LOCAL_MARK))
    ingest.ingest(ws, [tmp_path / "new"], ai_access="cloud")
    new = ws.scalar("SELECT doc_id FROM documents WHERE title LIKE 'Later study%'")
    access.set_documents(ws, [new], "local")
    cid = ws.scalar("SELECT claim_id FROM user_claims WHERE hyp_id=?", (hid,))
    r = claimcheck.more_passages(ws, cid, k=8, model="claude-opus", doc_ids=[new], main_levels=("cloud",),
                                 local_reader=True)
    assert set(r["parts"]) == {"local"}
    access.set_documents(ws, [new], "cloud")
    return ws, hid, cid, r["parts"]["local"], cloud


def test_a_second_opinion_is_not_asked_of_a_part_not_read_yet(waiting):
    ws, hid, cid, local_tid, cloud = waiting
    out = claimcheck.second_opinion(ws, [hid], cloud, "claude-opus", "claude-sonnet")
    assert out["rounds"] >= 1   # the first round, read, has its second opinion
    assert ws.scalar("SELECT 1 FROM tasks WHERE task_id=?", (f"second:{local_tid}:claude-sonnet",)) is None
    assert LOCAL_MARK.lower() not in cloud.text()


def test_a_second_reading_of_an_excerpt_not_read_yet_is_no_difference(waiting):
    ws, hid, cid, local_tid, cloud = waiting
    import json

    pids = [p["passage_id"] for p in json.loads(ws.scalar("SELECT payload_json FROM tasks WHERE task_id=?",
                                                          (local_tid,)))["passages"]]
    with ws.connect() as cx:   # as an earlier version left it: the second opinion read the waiting excerpts
        for pid in pids:
            cx.execute("INSERT INTO second_opinions(subject_id, passage_id, model, verdict, confidence, at) "
                       "VALUES (?,?,?,?,?,?)", (cid, pid, "claude-sonnet", "supports", 0.9, "2026-11-17T18:54:10"))
    res = claimcheck.hypothesis_result(ws, hid)
    waiting_items = [x for p in res["parts"] for x in p["passages"] if x["passage_id"] in pids]
    assert waiting_items and all(x["second"] is None for x in waiting_items)
    assert res["disagreements"] == 0
    assert next(h for h in claimcheck.history(ws) if h["hyp_id"] == hid)["disagreements"] == 0


# -- mut-store: what a second opinion asks, asks again, and does not skip ------------------------------------------------
class AskedWith(Cloud):
    """Claude as a stand-in that notes the model each task was asked with; `spoil` gives second readings whose quotes
    are not in the excerpt (an answer the quote check refuses, three times)."""

    def __init__(self, spoil: bool = False):
        super().__init__()
        self.asked: list[tuple[str, str | None]] = []
        self.spoil = spoil

    def complete(self, kind, system, user, model, payload=None):
        self.asked.append((kind, model))
        if self.spoil and kind == "second":
            import json

            return json.dumps({"evidence": [{"passage": 1, "verdict": "supports", "confidence": 0.9,
                                             "quote": "words that are nowhere in the excerpt"}]})
        return super().complete(kind, system, user, model, payload)


def _second_tasks(ws) -> dict[str, tuple[str, str, int]]:
    return {r["task_id"]: (r["status"], r["model"], r["attempts"])
            for r in ws.query("SELECT task_id, status, model, attempts FROM tasks WHERE kind='second' ORDER BY task_id")}


def test_a_second_opinion_is_graded_by_the_second_model(waiting):
    """mut-store `second_opinion` 179/183: every reading of a second opinion is asked of the second model, never the first,
    nor a model written on its task since (`refresh` keeps a second opinion's model: next test)."""
    ws, hid, _cid, _local, _cloud = waiting
    asked = AskedWith()
    out = claimcheck.second_opinion(ws, [hid], asked, "claude-opus", "claude-sonnet")
    assert out["graded"] >= 1 and out["failed"] == 0
    assert {m for kind, m in asked.asked if kind == "second"} == {"claude-sonnet"}
    assert {m for _s, m, _a in _second_tasks(ws).values()} == {"claude-sonnet"}
    with ws.connect() as cx:   # as a task is left that was queued again with another model written on it
        cx.execute("UPDATE tasks SET model='claude-haiku', status='pending' WHERE kind='second'")
    again = AskedWith()
    out = claimcheck.second_opinion(ws, [hid], again, "claude-opus", "claude-sonnet")
    assert out["failed"] == 0
    assert {m for kind, m in again.asked if kind == "second"} == {"claude-sonnet"}


def test_refreshing_with_another_model_queues_a_checks_second_opinions_again_but_keeps_their_model(waiting):
    """`enlens refresh second --model X`: a second opinion is about its own model (as the audits of a VCA check are), so a
    check's second opinions go back in the queue under the new prompt but are still asked of the model they were made for."""
    from enlens_claims import prompts, tasks

    ws, hid, _cid, _local, _cloud = waiting
    claimcheck.second_opinion(ws, [hid], AskedWith(), "claude-opus", "claude-sonnet")
    done = _second_tasks(ws)
    assert done and {s for s, _m, _a in done.values()} == {"done"}
    with ws.connect() as cx:   # made under an older prompt
        cx.execute("UPDATE tasks SET prompt_version='old' WHERE kind='second'")
    assert tasks.refresh(ws, "second", "claude-haiku") == len(done)
    assert {(s, m) for s, m, _a in _second_tasks(ws).values()} == {("pending", "claude-sonnet")}
    assert {r[0] for r in ws.query("SELECT prompt_version FROM tasks WHERE kind='second'")} == {prompts.VERSIONS["second"]}
    again = AskedWith()
    out = claimcheck.second_opinion(ws, [hid], again, "claude-opus", "claude-sonnet")
    assert out["graded"] == len(done) and out["failed"] == 0
    assert {m for kind, m in again.asked if kind == "second"} == {"claude-sonnet"}
    assert {(s, m) for s, m, _a in _second_tasks(ws).values()} == {("done", "claude-sonnet")}


def test_a_second_opinion_that_failed_is_asked_again_with_three_new_tries(waiting):
    """mut-store `second_opinion` 130-136: the second model's answers did not pass the quote check, so the opinion failed; asked
    again, the failed task gets new tries (not the end of the old ones) and is read."""
    ws, hid, _cid, _local, _cloud = waiting
    spoiled = AskedWith(spoil=True)
    out = claimcheck.second_opinion(ws, [hid], spoiled, "claude-opus", "claude-sonnet")
    assert out["failed"] >= 1 and out["graded"] == 0
    assert {s for s, _m, _a in _second_tasks(ws).values()} == {"failed"} and all(a >= 3 for _s, _m, a in _second_tasks(ws).values())
    again = AskedWith()
    out = claimcheck.second_opinion(ws, [hid], again, "claude-opus", "claude-sonnet")
    assert out["graded"] >= 1 and out["failed"] == 0 and out["skipped"] == 0
    assert any(kind == "second" for kind, _m in again.asked)
    assert {s for s, _m, _a in _second_tasks(ws).values()} == {"done"}


def test_a_second_opinion_reaches_a_later_round_beyond_a_part_that_waits_or_is_not_its_to_read(waiting, tmp_path):
    """mut-store `second_opinion` 45/51/66: round 1's person part, round 2's local part still waiting and round 1's local part
    (only a local model may give its second opinion) come before round 3, Claude's own: none of them ends the search for
    rounds to ask about."""
    from enlens_claims import tasks

    ws, hid, cid, local_tid, cloud = waiting
    (tmp_path / "open").mkdir()
    (tmp_path / "open" / "open_note.txt").write_text(_doc("Open note on hydrogen and water", None))
    ingest.ingest(ws, [tmp_path / "open"], ai_access="cloud")
    opened = ws.scalar("SELECT doc_id FROM documents WHERE title LIKE 'Open note%'")
    r = claimcheck.more_passages(ws, cid, k=8, model="claude-opus", doc_ids=[opened], main_levels=("cloud",), local_reader=True)
    tasks.run_one(ws, r["parts"]["main"], cloud, "claude-opus")
    ids = [t["task_id"] for t in claimcheck._check_tasks(ws, cid)]
    assert ids.index(r["parts"]["main"]) > ids.index(local_tid) and any(t.endswith(":person") for t in ids[:ids.index(r["parts"]["main"])])
    asked = AskedWith()
    out = claimcheck.second_opinion(ws, [hid], asked, "claude-opus", "claude-sonnet")
    assert out["rounds"] == out["graded"] == 2 and out["restricted"] > 0
    assert f"second:{r['parts']['main']}:claude-sonnet" in _second_tasks(ws)
