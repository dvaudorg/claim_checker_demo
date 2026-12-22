"""What the project database and the task queue do today, written down so that a change of it is seen: the functions ENLENS
itself never calls (scripts and add-ons may), the counts that removing returns, the order of the queue, what an answer of the
queue keeps about itself, and where the excerpts of a check go when a document's AI setting changes while they wait."""
from __future__ import annotations

import json
import sqlite3

import fake_claude_code as fcc
import pytest
from test_app import CLAIM
from test_hunt2_queue import _docs_of, _held, _queued_check, _row, _split_world
from test_hunt3_stopped_checks import _queued, home, ws  # noqa: F401  (fixtures)

from enlens_claims import access, claimcheck, judgements, taskqueue, tasks
from enlens_claims.llm import BaselineBackend


# ---- functions nothing in ENLENS calls: an interface for scripts and add-ons ----------------------------------------------
def test_check_claim_checks_one_claim_as_written_against_a_code_of_the_sdgs(loaded):
    hid = claimcheck.check_claim(loaded, CLAIM + " It also creates jobs.", BaselineBackend(), "baseline", target="6.4", k=2,
                                 expand=False)
    h = loaded.query("SELECT text, framework, code FROM hypotheses WHERE hyp_id=?", (hid,))[0]
    assert (h["text"], h["framework"], h["code"]) == (CLAIM + " It also creates jobs.", "sdg", "6.4")
    assert loaded.scalar("SELECT COUNT(*) FROM user_claims WHERE hyp_id=?", (hid,)) == 1      # one part: never split
    [row] = [r for r in claimcheck.history(loaded) if r["hyp_id"] == hid]
    assert row["target"] == row["code"] == "6.4"          # the list names the code under both names


def test_a_suggested_code_carries_its_goal_as_a_number_and_a_code_of_your_own_its_group(loaded):
    from enlens_claims import frameworks

    [jobs] = claimcheck.suggest_targets("Hydrogen projects create local jobs", n=1)
    assert jobs["code"] == "8.5" and jobs["goal"] == 8
    frameworks.save(loaded, "remote_work", "code,description,group,group_name\nH1,Remote work lowers commuting,20,Commuting\n")
    [own] = claimcheck.suggest_targets("Remote work lowers commuting", n=1, framework="remote_work", ws=loaded)
    assert own["code"] == "H1" and own["goal"] == "20"


def test_a_projects_connection_runs_a_script_a_backup_and_a_cursor_as_any_sqlite_connection(ws, tmp_path):  # noqa: F811
    cx = ws._conn()   # (not inside `ws.connect()`: sqlite's executescript commits the transaction that is open)
    cx.executescript("CREATE TABLE nums(n INTEGER); INSERT INTO nums VALUES (1), (2), (3), (4);")
    cur = cx.cursor()
    assert [r[0] for r in cur.execute("SELECT n FROM nums WHERE n > ? ORDER BY n", (1,))] == [2, 3, 4]
    cur.execute("SELECT n FROM nums ORDER BY n")
    assert [r[0] for r in cur.fetchmany()] == [1]              # without a size: the cursor's `arraysize`, which is 1
    cur.arraysize = 2
    assert [r[0] for r in cur.fetchmany()] == [2, 3]
    assert [r[0] for r in cur.fetchmany()] == [4] and cur.fetchmany() == []
    copy = sqlite3.connect(tmp_path / "copy.sqlite")
    try:
        cx.backup(copy)
        assert copy.execute("SELECT SUM(n) FROM nums").fetchone()[0] == 10
    finally:
        copy.close()


# ---- the counts that removing returns ----------------------------------------------------------------------------------
def test_removing_a_document_returns_how_many_rows_of_each_kind_went(loaded):
    doc = loaded.scalar("SELECT doc_id FROM passages GROUP BY doc_id ORDER BY COUNT(*) DESC, doc_id LIMIT 1")
    pid = loaded.scalar("SELECT passage_id FROM passages WHERE doc_id=? ORDER BY passage_id LIMIT 1", (doc,))
    with loaded.connect() as cx:
        cx.executemany("INSERT INTO labels(label_id, passage_id, doc_id, framework, code, source) VALUES (?,?,?,'sdg',?,'person')",
                       [("l1", pid, doc, "6.4"), ("l2", pid, doc, "8.5")])
    n = loaded.scalar("SELECT COUNT(*) FROM passages WHERE doc_id=?", (doc,))
    assert n >= 1 and loaded.remove_document(doc) == {
        "claims": 0, "interactions": 0, "verifications": 0, "labels": 2, "mentions": 0, "passages": n, "documents": 1}


def test_starting_over_returns_how_many_rows_of_each_table_went(loaded):
    claimcheck.check_hypothesis(loaded, CLAIM, BaselineBackend(), "baseline", k=2, expand=False)
    tables = {"documents", "pages", "paragraphs", "headings", "passages", "embeddings", "doc_refs", "claims", "claim_targets",
              "evidence", "interactions", "verifications", "labels", "terms", "term_mentions", "concepts", "concept_terms",
              "theme_runs", "themes", "theme_members", "mentions", "bib_links", "blocks", "doc_tables", "block_choices",
              "concept_link_sentences", "concept_group_names", "concept_group_quotes", "ai_cache", "results", "tasks",
              "user_claims", "judgements", "second_opinions", "hypotheses", "reviews"}
    had = {t: loaded.scalar(f"SELECT COUNT(*) FROM {t}") for t in tables}
    assert had["documents"] > 1 and had["hypotheses"] == 1 and had["tasks"] >= 1 and had["verifications"] >= 1
    assert loaded.reset_corpus() == had


# ---- the queue ---------------------------------------------------------------------------------------------------------
def test_kinds_the_queues_order_does_not_name_come_last_in_the_order_their_tasks_were_made(ws):  # noqa: F811
    with ws.connect() as cx:
        for i, kind in enumerate(["zeta", "alpha", "zeta"]):
            cx.execute("INSERT INTO tasks(task_id, kind, payload_json, status, queued, access) VALUES (?,?,'{}','pending',1,'cloud')",
                       (f"x{i}", kind))
    assert taskqueue._kind_order(ws, ["check", "label"], ["alpha", "label", "zeta", "check"]) == ["check", "label", "zeta", "alpha"]


def test_an_answer_of_the_queue_keeps_its_route_its_helper_and_the_model_set_for_it(ws):  # noqa: F811
    _queued(ws)
    fcc.run("P", tools=fcc.DirectTools())
    rows = ws.query("SELECT t.payload_json, t.kind, r.settings_json FROM results r JOIN tasks t USING(task_id) WHERE r.valid=1")
    assert rows
    for r in rows:
        assert json.loads(r["settings_json"]) == {"backend": "claude_code", "route": "Claude Code", "helper": "enlens-checker",
                                                  "model_as_set": "sonnet"}


def test_when_nothing_is_left_for_the_cloud_the_part_stays_empty_and_says_where_its_excerpts_went(home, tmp_path):  # noqa: F811
    """Every document of a queued part turns Only a local AI: its excerpts are the local model's. The part itself is kept,
    done, with no excerpt and in the person's name: it carries the note of the move the result shows."""
    ws, d = _split_world(home, tmp_path)   # noqa: F811
    docs = [d["IRENA"], d["OECD"]]
    hid, base = _queued_check(ws, docs)
    n = len(_held(ws, base)["passages"])
    access.set_documents(ws, docs, "local")
    taskqueue.advance(ws)
    assert _row(ws, base) == {"status": "done", "queued": 0, "access": "none", "model": claimcheck.PERSON}
    left = _held(ws, base)
    assert left["passages"] == []
    assert [(m["kept"], m["local"], m["person"]) for m in left["moved_out"]] == [(0, n, 0)]
    assert _docs_of(ws, base + ":local") == set(docs) and _row(ws, base + ":person") is None
    assert claimcheck.only_local_waits(ws, hid)


@pytest.mark.parametrize("local", [True, False])
def test_excerpts_moved_away_from_claude_stay_moved_when_the_document_is_switched_back(home, tmp_path, local):  # noqa: F811
    ws, d = _split_world(home, tmp_path, local=local)   # noqa: F811
    _hid, base = _queued_check(ws, [d["IRENA"], d["OECD"]])
    there = base + (":local" if local else ":person")
    access.set_documents(ws, [d["OECD"]], "local")
    taskqueue.advance(ws)
    moved = _held(ws, there)["passages"]
    assert {p["doc_id"] for p in moved} == {d["OECD"]} and _docs_of(ws, base) == {d["IRENA"]}
    access.set_documents(ws, [d["OECD"]], "cloud")
    for _ in range(2):
        taskqueue.advance(ws)
    assert _docs_of(ws, base) == {d["IRENA"]} and _held(ws, there)["passages"] == moved
    assert _row(ws, there)["queued"] == 0
    got = taskqueue.next_tasks(ws, "check")
    assert len(got["tasks"]) == 1 and not any(p["text"][:60] in got["tasks"][0]["prompt"] for p in moved)


def test_a_part_you_had_begun_to_judge_comes_to_you_whole_with_the_excerpts_claude_could_still_read(home, tmp_path):  # noqa: F811
    ws, d = _split_world(home, tmp_path, local=False)   # noqa: F811
    _hid, base = _queued_check(ws, [d["IRENA"], d["OECD"], d["UNEP"]])
    access.set_documents(ws, [d["OECD"]], "none")
    taskqueue.advance(ws)
    held = _held(ws, base + ":person")
    judgements.set_judgement(ws, held["subject_id"], held["passages"][0]["passage_id"], "not_relevant")
    access.set_documents(ws, [d["UNEP"]], "none")
    taskqueue.advance(ws)
    assert _row(ws, base) == {"status": "done", "queued": 0, "access": "none", "model": claimcheck.PERSON}
    assert _docs_of(ws, base) == {d["IRENA"], d["UNEP"]}          # IRENA's is still marked for cloud AI
    assert _held(ws, base)["moved_out"][-1]["whole"] is True
    assert _docs_of(ws, base + ":person") == {d["OECD"]}


def test_stopping_a_job_takes_back_a_task_it_queued_also_when_another_job_queued_it_again(ws):  # noqa: F811
    """Rare: the app refuses two jobs of the same work, so two jobs seldom share a task. When they do, Stop on the first takes
    the task out of the queue although the second put it there again."""
    import threading
    import types

    from test_app import _wait_until

    from enlens_claims.gui import server
    from enlens_claims.gui.api_common import Jobs

    app = types.SimpleNamespace(jobs=Jobs(), queue_mode=lambda: True)
    queued = lambda: ws.scalar("SELECT queued FROM tasks WHERE task_id='label:shared' AND status='pending'")
    first_did, end_second = threading.Event(), threading.Event()

    def put():
        with ws.connect() as cx:
            tasks._insert_task(cx, "label:shared", "label", "sonnet", {"passages": []})

    def first(job):
        put()
        first_did.set()
        job.cancel.wait(10)

    def second(job):
        put()
        end_second.wait(10)

    a = server.App.start_job(app, "label", "one", "P", first, withdraw=("label",), ws=ws)
    assert first_did.wait(10) and queued() == 1
    with ws.connect() as cx:                                   # a setting change takes it out
        cx.execute("UPDATE tasks SET queued=0 WHERE task_id='label:shared'")
    b = server.App.start_job(app, "label", "two", "P", second, withdraw=("label",), ws=ws)
    try:
        _wait_until(lambda: queued() == 1)
        app.jobs.cancel(a)
        _wait_until(lambda: a.finished is not None)
        assert not queued() and b.finished is None
    finally:
        end_second.set()
        _wait_until(lambda: b.finished is not None)


def test_the_queue_command_moves_waiting_checks_on(home, tmp_path, capsys):  # noqa: F811
    """`enlens queue status` shows what waits, and first moves the checks on, as the queue page does: a document turned No AI since the
    check was prepared, so its excerpts are handed to the person here."""
    from enlens_claims import cli

    ws, d = _split_world(home, tmp_path, local=False)   # noqa: F811
    _hid, base = _queued_check(ws, [d["IRENA"], d["OECD"]])
    access.set_documents(ws, [d["OECD"]], "none")
    assert _row(ws, base + ":person") is None and _row(ws, base)["queued"] == 0
    assert cli.main(["--ws", str(ws.root), "queue", "status"]) == 0
    assert json.loads(capsys.readouterr().out)["waiting"] == 1
    assert _docs_of(ws, base + ":person") == {d["OECD"]} and _docs_of(ws, base) == {d["IRENA"]}
    assert _row(ws, base)["queued"] == 1
