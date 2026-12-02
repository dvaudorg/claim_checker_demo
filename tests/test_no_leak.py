"""0.11: no text of a restricted document ever reaches a cloud model, in any feature.

A project has three documents: one Claude may read, one marked "Only a local AI" (every sentence carries LOCALMARK)
and one marked "No AI" (NONEMARK). Every kind of AI task is run through a recording stand-in for Claude, through the
queue for Claude Code (the stand-in Claude Code takes the batches), and through the connector's tools; no marker may
appear in anything they were given. The local model may read LOCALMARK but never NONEMARK.
"""
from __future__ import annotations

import json

import pytest
from helpers_mixed_corpus import LOCAL_MARK, NONE_MARK, Cloud, Local, mixed_project, use_local_model

from enlens_claims import access, claimcheck, home, profile, references, tasks, terms, themes
from enlens_claims.store import Workspace

HYP = "Green hydrogen production can increase water stress in arid regions."


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("ENLENS_HOME", str(tmp_path / "home"))
    monkeypatch.delenv("ENLENS_LOCAL_ONLY", raising=False)
    ws = home.create_project("Mixed")
    ids = mixed_project(ws, tmp_path / "corpus")
    cloud, local = Cloud(), Local()
    use_local_model(monkeypatch, local)
    return ws, ids, cloud, local


def _no_leak(cloud: Cloud, local: Local | None = None):
    assert cloud.sent, "the cloud model was asked nothing: the test proves nothing"
    assert cloud.leaked() == [], f"restricted text reached the cloud model: {cloud.leaked()}"
    if local is not None:
        assert NONE_MARK.lower() not in local.text(), "a document marked No AI reached the local model"


def test_every_task_kind_through_a_cloud_model(env):
    ws, ids, cloud, local = env
    # checks: search words, parts, rounds, a further round, a batch
    hid = claimcheck.check_hypothesis(ws, HYP + " It also creates jobs.", cloud, "claude-opus", decompose=True, k=12,
                                      per_doc=4)
    res = claimcheck.hypothesis_result(ws, hid)
    shown = {x["doc_id"] for p in res["parts"] for x in p["passages"]}
    assert ids["local"] in shown and ids["none"] in shown and ids["cloud"] in shown  # all three compete
    for p in res["parts"]:
        claimcheck.continue_check(ws, p["claim_id"], cloud, "claude-opus", k=12)
    claimcheck.check_batch(ws, [{"text": "Electrolysis needs fresh water."}, {"text": "Hydrogen creates local jobs."}],
                           cloud, "claude-opus", k=12, per_doc=4)
    # a second opinion, reading an excerpt again (one Claude may read, one only the local model may)
    claimcheck.second_opinion(ws, [hid], cloud, "claude-opus", "claude-opus")
    part = claimcheck.hypothesis_result(ws, hid)["parts"][0]
    by = {x["doc_id"]: x for x in part["passages"]}
    claimcheck.reread_excerpt(ws, part["claim_id"], by[ids["cloud"]]["passage_id"], cloud, "claude-opus")
    claimcheck.reread_excerpt(ws, part["claim_id"], by[ids["local"]]["passage_id"], cloud, "claude-opus")
    with pytest.raises(ValueError, match="No AI"):
        claimcheck.reread_excerpt(ws, part["claim_id"], by[ids["none"]]["passage_id"], cloud, "claude-opus")
    # Profile's AI pass over all passages, themes and their names, concepts and their links, references
    profile.ensure_pass1(ws, "sdg")
    profile.run_labels(ws, "sdg", cloud, "claude-haiku", all_passages=True)
    terms.ensure(ws)
    run_id = themes.run(ws, k=3, mode="words")
    themes.name_with_model(ws, run_id, cloud, "claude-sonnet")
    ts = [r["term_id"] for r in ws.query("SELECT term_id FROM terms ORDER BY tf DESC LIMIT 8")]
    marked = [r["term_id"] for r in ws.query("SELECT term_id FROM terms WHERE label LIKE ?", (f"%{LOCAL_MARK.lower()}%",))]
    pairs = [(a, b) for i, a in enumerate(ts) for b in ts[i + 1:]][:10] + [(ts[0], m) for m in marked[:2]]
    terms.judge_links(ws, pairs, cloud, "claude-haiku")
    references.resolve_document(ws, ids["cloud"], cloud, "claude-sonnet")
    references.resolve_document(ws, ids["local"], cloud, "claude-sonnet")
    with pytest.raises(ValueError, match="No AI"):
        references.resolve_document(ws, ids["none"], cloud, "claude-sonnet")
    _no_leak(cloud, local)
    assert local.sent and LOCAL_MARK.lower() in local.text()  # the local model did read the local document
    kinds = set(cloud.kinds)
    assert {"expand", "decompose", "check", "second", "reread", "label", "theme", "link", "resolve"} <= kinds


def test_the_sdg_pack_and_the_file_queue(env, vca_xlsx):
    ws, ids, cloud, local = env
    from enlens_claims import sources, vca

    vca.load_into(ws, vca_xlsx)
    sources.match(ws)
    tasks.make_extract(ws, "claude-sonnet", only_screened=False)
    tasks.make_verify_vca(ws, "claude-opus", k=12, beyond_cited=True, per_doc=4)
    assert ws.scalar("SELECT COUNT(*) FROM tasks WHERE access='local'")  # the split made local parts
    for kind in ("extract", "verify_set"):
        tasks.run(ws, kind, cloud)
    files = tasks.export(ws, "extract")
    written = "".join(f.read_text() for f in files).lower()
    _no_leak(cloud, local)
    assert LOCAL_MARK.lower() not in written and NONE_MARK.lower() not in written


def test_a_set_of_passages_split_by_ai_setting_gives_the_cloud_task_only_what_claude_may_read(env, vca_xlsx):
    """mut-queue `make_verify_vca` 276: a claim's passages of documents with different AI settings become two tasks
    (and a No AI document's passages none): the cloud task holds `cloud` passages only and says how many others are
    judged elsewhere; the `:local` task holds the local ones. (A cloud task that kept every passage was caught by no
    test.)"""
    ws, ids, _cloud, _local = env
    from enlens_claims import sources, vca

    vca.load_into(ws, vca_xlsx)
    sources.match(ws)
    tasks.make_split(ws, "m")
    for r in ws.query("SELECT task_id, payload_json FROM tasks WHERE kind='split' ORDER BY task_id LIMIT 3"):
        quote = " ".join(json.loads(r["payload_json"])["justification"].split()[:6])
        assert tasks.ingest_result(ws, r["task_id"], {"claims": [{"text": quote, "quote": quote, "direction": "negative"}]})[0]
    tasks.make_verify_vca(ws, "claude-opus", k=12, beyond_cited=True, per_doc=4)
    rows = ws.query("SELECT task_id, access, payload_json FROM tasks WHERE kind='verify_set'")
    parts = {}
    for r in rows:
        payload = json.loads(r["payload_json"])
        base = r["task_id"].removesuffix(":local")
        parts.setdefault(base, {})["local" if r["task_id"].endswith(":local") else "cloud"] = (r["access"], payload)
    both = [v for v in parts.values() if "cloud" in v and "local" in v]
    assert both, "the test needs a claim whose passages come from documents with different settings"
    for v in parts.values():
        for which, (level, payload) in v.items():
            assert level == which
            assert {p["doc_id"] for p in payload["passages"]} <= {ids[which]}
    for v in both:
        total = len(v["cloud"][1]["passages"]) + len(v["local"][1]["passages"])
        assert v["cloud"][1]["read_elsewhere"] >= len(v["local"][1]["passages"])      # the others are said to be elsewhere
        assert v["local"][1]["read_elsewhere"] >= len(v["cloud"][1]["passages"])
        assert v["cloud"][1]["read_elsewhere"] + len(v["cloud"][1]["passages"]) >= total
    assert NONE_MARK.lower() not in "".join(r["payload_json"] for r in rows).lower()


def test_the_queue_for_claude_code(env):
    """Checks, labels and theme names by queue: the stand-in Claude Code takes every batch it is given."""
    ws, ids, _cloud, local = env
    import fake_claude_code

    from enlens_claims import taskqueue

    seen: list[str] = []

    class Recording(fake_claude_code.DirectTools):
        def next_tasks(self, project, kind=None, n=None, model=None, taken_by=None, helper=None):
            got = super().next_tasks(project, kind, n, model, taken_by, helper)
            seen.append(json.dumps(got, ensure_ascii=False))
            return got

    with tasks.queueing():
        hid = claimcheck.queue_check(ws, HYP, None, k=12, per_doc=4)
        profile.ensure_pass1(ws, "sdg")
        plan = profile.label_plan(ws, "sdg", all_passages=True)
        profile.make_label_tasks(ws, "sdg", plan["passage_ids"], "haiku", all_passages=True)
    assert ws.scalar("SELECT COUNT(*) FROM tasks WHERE queued=1 AND access != 'cloud'") == 0
    for _ in range(6):
        fake_claude_code.run("Mixed", tools=Recording(), wrong_first=False)
        claimcheck.run_local_parts(ws, [hid], access.Readers(None, ""))
        taskqueue.advance(ws)
    text = "\n".join(seen).lower()
    assert seen and "zqx" not in text
    res = claimcheck.hypothesis_result(ws, hid)
    who = {x["doc_id"]: x["read_by"] for p in res["parts"] for x in p["passages"]}
    assert who.get(ids["cloud"]) == "claude" and who.get(ids["local"]) == "local" and who.get(ids["none"]) == "you"
    assert res["status"] != "waiting"
    # the ledger has what Claude Code took, and nothing of the restricted documents
    sent = {r["doc_id"] for r in access.ledger(ws)}
    assert ids["cloud"] in sent and not sent & {ids["local"], ids["none"]}


def test_the_connector_tools(env):
    pytest.importorskip("mcp")
    import asyncio

    from mcp import Client

    from enlens_claims.mcp_server import build_server

    ws, ids, _cloud, _local = env
    out: list[str] = []

    async def run():
        async with Client(build_server()) as c:
            async def call(name, args):
                r = await c.call_tool(name, args)
                assert not r.is_error, r.content[0].text
                out.append(r.content[0].text)
                return json.loads(r.content[0].text)

            docs = (await call("list_documents", {"project": "Mixed"}))["documents"]
            assert {d["ai_access"] for d in docs} == {"cloud", "local", "none"}
            assert any(d["title"] == "Restricted document 1" for d in docs)
            s = await call("search_corpus", {"project": "Mixed", "query": "water", "lines": 200})
            assert s["restricted_hits"] > 0 and s["lines"]
            await call("find_concept", {"project": "Mixed", "name": "green hydrogen"})
            for d in ids.values():
                await call("document_profile", {"project": "Mixed", "document_id": d})
            st = await call("start_check", {"project": "Mixed", "claim": HYP, "search_terms": ["water", "groundwater"],
                                            "passages": 12, "per_document": 4})
            assert st["passages"] and st["restricted_passages"] > 0
            grades = [{"passage": 1, "verdict": "supports", "confidence": 0.9,
                       "quote": " ".join(st["passages"][0]["text"].split()[:6])}]
            await call("submit_grades", {"check_id": st["check_id"], "grades": grades, "summary": "One passage."})
            await call("more_passages", {"check_id": st["check_id"], "passages": 12})
            g = await call("get_check", {"check_id": st["check_id"]})
            assert g.get("restricted_evidence") is not None or g.get("restricted_note")

    asyncio.run(run())
    text = "\n".join(out).lower()
    assert "zqx" not in text, "restricted text or a restricted title reached the connector's answers"


def test_without_a_local_model_restricted_excerpts_wait_for_a_person(env, monkeypatch):
    ws, ids, cloud, _local = env
    use_local_model(monkeypatch, None)
    hid = claimcheck.check_hypothesis(ws, HYP, cloud, "claude-opus", k=12, per_doc=4)
    res = claimcheck.hypothesis_result(ws, hid)
    waiting = [x for p in res["parts"] for x in p["passages"] if x["waiting_for_you"]]
    assert waiting and {x["doc_id"] for x in waiting} == {ids["local"], ids["none"]}
    assert res["waiting_for_you"] == len(waiting)
    # a person's judgement of one of them counts like any other
    x = waiting[0]
    claimcheck.set_judgement(ws, res["parts"][0]["claim_id"], x["passage_id"], "supports")
    assert claimcheck.hypothesis_result(ws, hid)["waiting_for_you"] == len(waiting) - 1
    _no_leak(cloud)


def test_a_project_reopened_keeps_its_settings(env):
    ws, ids, _cloud, _local = env
    again = Workspace.open(ws.root)
    assert access.levels(again, list(ids.values())) == {ids["cloud"]: "cloud", ids["local"]: "local", ids["none"]: "none"}


def _copy_of(ws, doc_ids):
    """(task id, kind, payload, model) of the label tasks of these documents' passages, as a model test hands them to
    `answer_on_copy`."""
    out = []
    for r in ws.query("SELECT task_id, kind, payload_json, model FROM tasks WHERE kind='label' ORDER BY task_id"):
        payload = json.loads(r["payload_json"])
        if ws.scalar("SELECT doc_id FROM passages WHERE passage_id=?", (payload["passage_id"],)) in doc_ids:
            out.append((r["task_id"], r["kind"], payload, r["model"]))
    return out


def test_a_model_test_on_a_scratch_copy_goes_to_the_provider_that_answers_it_and_each_row_keeps_its_passage(
        monkeypatch, corpus):
    """mut-queue `answer_on_copy` 31/32/45/134: the copy hands a task over only where the provider of the helper that
    answers it (Codex: OpenAI; Claude Code: Anthropic) may read the documents; the rows the copy's helper leaves in its
    ledger reach this project's ledger each with its own passage (they were stored with the document's id)."""
    from test_agent_cli import CODEX, _project

    from enlens_claims import access, home, taskqueue

    monkeypatch.setenv("ENLENS_CODEX", CODEX)
    ws = _project(corpus, "claude_code", allow=("anthropic", "openai"))     # the project's own route is Claude Code
    home.update_settings({"allow_codex": True})
    docs = [r[0] for r in ws.query("SELECT d.doc_id FROM documents d JOIN passages p ON p.doc_id=d.doc_id "
                                   "GROUP BY d.doc_id ORDER BY COUNT(*) DESC, d.doc_id")]
    assert len(docs) >= 2
    openai_doc, claude_doc = docs[:2]
    access.set_documents(ws, [openai_doc], allow=["openai"])
    access.set_documents(ws, [claude_doc], allow=["anthropic"])
    items_openai, items_claude = _copy_of(ws, {openai_doc}), _copy_of(ws, {claude_doc})
    assert len(items_openai) >= 2 and items_claude
    taken = []

    def taken_by(route):
        def wait(copy, task_id, backend, poll=None):    # the helper takes the whole batch through the connector
            if not taken:
                taken.append(taskqueue.next_tasks(copy, "label", route=route)["claim"])
            return False, []
        return wait

    codex = type("Codex", (), {"name": "codex", "should_stop": None})()
    claude = type("ClaudeCode", (), {"name": "claude_code", "should_stop": None})()
    monkeypatch.setattr(taskqueue, "wait_for", taken_by("codex"))
    raws, _secs = taskqueue.answer_on_copy(ws, items_openai + items_claude, codex)
    assert set(raws) == {i[0] for i in items_openai}                      # Codex reads what OpenAI may read, no more
    rows = ws.query("SELECT passage_id, doc_id, provider FROM ai_sent WHERE feature LIKE 'label (%'")
    assert {r["passage_id"] for r in rows} == {i[2]["passage_id"] for i in items_openai}   # each with its own passage
    assert {r["doc_id"] for r in rows} == {openai_doc} and {r["provider"] for r in rows} == {"openai"}
    taken.clear()
    monkeypatch.setattr(taskqueue, "wait_for", taken_by("claude_code"))
    raws, _secs = taskqueue.answer_on_copy(ws, items_openai + items_claude, claude)
    assert set(raws) == {i[0] for i in items_claude}                      # and Claude Code what Anthropic may read


def _check_of(ws, doc_id):
    """A queued check task of two excerpts of one document (the same question each time it is made)."""
    cid = claimcheck.new_claim(ws, HYP)
    picked = [dict(r) for r in ws.query("SELECT p.passage_id, p.doc_id, d.title, p.page, p.text FROM passages p "
                                        "JOIN documents d ON d.doc_id=p.doc_id WHERE p.doc_id=? ORDER BY p.passage_id "
                                        "LIMIT 2", (doc_id,))]
    with ws.connect() as cx, tasks.queueing(True):
        tasks._insert_task(cx, f"check:{cid}", "check", "sonnet", claimcheck._payload(ws, cid, HYP, None, None, picked))
    return f"check:{cid}", picked


def test_a_kept_answer_is_never_used_for_a_task_whose_document_became_no_ai(env):
    """mut-queue `next_tasks` 119: the queue answers a task from the kept answer to the same question (no helper
    reads it); not when the task's document has become No AI since (the task still says `cloud` until it is looked at
    again): the setting of now decides, so no AI's answer to the same text is given for it."""
    from enlens_claims import taskqueue

    ws, ids, _cloud, _local = env
    first, picked = _check_of(ws, ids["cloud"])
    answer = {"evidence": [{"passage": i, "verdict": "supports", "confidence": 0.9,
                            "quote": " ".join(p["text"].split()[:6])} for i, p in enumerate(picked, 1)]}
    assert tasks.ingest_result(ws, first, answer, model="sonnet") == (True, [])      # the answer is kept
    same, _p = _check_of(ws, ids["cloud"])
    taskqueue.next_tasks(ws, "check")                                                # still cloud: answered from it
    assert ws.scalar("SELECT status FROM tasks WHERE task_id=?", (same,)) == "done"
    assert ws.scalar("SELECT route FROM results WHERE task_id=?", (same,)).endswith("(kept answer)")
    again, _p = _check_of(ws, ids["cloud"])
    access.set_documents(ws, [ids["cloud"]], "none")
    with ws.connect() as cx:   # (what is stored on the task has not caught up with the document yet)
        cx.execute("UPDATE tasks SET access='cloud', queued=1 WHERE task_id=?", (again,))
    taskqueue.next_tasks(ws, "check")
    assert ws.scalar("SELECT status FROM tasks WHERE task_id=?", (again,)) != "done"
    assert not ws.query("SELECT 1 FROM results WHERE task_id=?", (again,))


def test_a_file_queue_export_writes_a_ledger_row_naming_the_task_its_kind_and_the_person(env, monkeypatch):
    """mut-queue `export` 94/97/108: each excerpt written to a task file is recorded as sent to Claude through the
    file queue, with the task, the kind of task and the person who sent it. The person is looked up once for the whole
    export, as `access.sender` asks of a loop (for speed; the same person either way)."""
    ws, ids, _cloud, _local = env
    mine = iter(f"p{n:08d}" for n in range(1, 50))
    monkeypatch.setattr(access, "sender", lambda: next(mine))
    t1, _p1 = _check_of(ws, ids["cloud"])
    t2, _p2 = _check_of(ws, ids["cloud"])
    files = tasks.export(ws, "check")
    assert files
    rows = ws.query("SELECT task_id, feature, route, provider, person_id, passage_id FROM ai_sent WHERE route='file queue'")
    assert rows and {r["task_id"] for r in rows} == {t1, t2}
    assert {r["feature"] for r in rows} == {"check"} and {r["provider"] for r in rows} == {"anthropic"}
    assert {r["person_id"] for r in rows} == {"p00000001"}          # looked up once (sender's own rule), so one id


def test_the_waiting_line_of_the_queue_says_where_the_passages_go(env):
    """mut-queue `queue_info` 233: the line a page shows while it waits carries the privacy words of the route that
    answers the queue: Claude Code sends the passages to Anthropic, Codex to OpenAI."""
    from enlens_claims import taskqueue

    ws, ids, _cloud, _local = env
    _check_of(ws, ids["cloud"])
    info = taskqueue.queue_info(ws, "check")
    assert info["privacy"] == taskqueue.PRIVACY_LINE and "Anthropic" in info["privacy"]
    home.update_settings({"allow_codex": True, "backend": "codex"})
    info = taskqueue.queue_info(ws, "check")
    assert info["privacy"].startswith("Codex sends the passages") and "OpenAI" in info["privacy"]



def _passages_of(ws, task_id):
    pl = ws.scalar("SELECT payload_json FROM tasks WHERE task_id=?", (task_id,))
    return json.loads(pl)["passages"] if pl else []


@pytest.mark.parametrize("subset, local_model", [
    (("cloud", "local", "none"), True),     # the local model reads one kind, the person judges the other
    (("cloud", "local"), True),             # a `:local` part and no `:person` one
    (("cloud", "none"), True),              # a `:person` part and no `:local` one
    (("cloud", "local", "none"), False),    # no local model: the person judges both
])
def test_a_chat_round_is_logged_as_a_check_by_the_chat_and_its_kept_local_note_counts_each_kind(env, monkeypatch, subset, local_model):
    """mut-store `_chat_round` 39 (the AI log row's feature), 85/94 (the note names how many the local model reads and how many
    wait for the person) and 89 (a round with a `:local` part and no `:person` one): what a Claude chat is shown goes in the
    log as a check, with the task, the chat's model and no context; and the note says where the others went."""
    ws, ids, _cloud, _local = env
    if not local_model:
        use_local_model(monkeypatch, None)
    claim = claimcheck.open_check(ws, HYP, ["water", "groundwater"], k=12, per_doc=4, doc_ids=[ids[x] for x in subset])
    main = f"check:{claim['check_id']}"
    rows = ws.query("SELECT feature, model, passage_id FROM ai_sent WHERE task_id=?", (main,))
    assert {r["feature"] for r in rows} == {"check"} and {r["model"] for r in rows} == {claimcheck.CHAT_MODEL}
    assert {r["passage_id"] for r in rows} == {p["passage_id"] for p in _passages_of(ws, main)}   # the excerpts, no context
    assert len(rows) == len(claim["passages"])
    n_local, n_person = len(_passages_of(ws, main + ":local")), len(_passages_of(ws, main + ":person"))
    assert (n_local > 0, n_person > 0) == (local_model and "local" in subset,
                                           "none" in subset or ("local" in subset and not local_model))
    assert claim["restricted_passages"] == n_local + n_person
    kinds = [f"{n_local} are read by the local model"] * bool(n_local) + [f"{n_person} wait for the user's own judgement"] * bool(n_person)
    assert claim["restricted_note"] == (f"{n_local + n_person} further excerpts come from documents the user keeps on this computer: "
                                        + ", ".join(kinds) + ". They are not shown to you; say so when you report the result.")
