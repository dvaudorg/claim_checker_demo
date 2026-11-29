import json

import pytest

from enlens_claims import tasks
from enlens_claims.llm import AnthropicBackend, LocalBackend
from enlens_claims.retrieve import screen


def _water_task(ws):
    screen(ws)
    tasks.make_extract(ws, model="test-model")
    rows = ws.query("SELECT * FROM tasks WHERE kind='extract'")
    t = [r for r in rows if "water stress" in json.loads(r["payload_json"])["text"]][0]
    return t, json.loads(t["payload_json"])


GOOD = {
    "claims": [{
        "claim": "Green hydrogen production can increase water stress in arid regions.",
        "activity": "electrolysis", "segment": "production",
        "targets": [{"target": "SDG 6.4", "direction": "negative", "influence": "direct"}],
        "place": "arid regions such as Morocco", "countries": ["Morocco"], "scale": "local", "side": "producer",
        "horizon": "not stated", "condition": None, "policy_lever": None, "confidence": 0.9,
        "evidence": [{"field": "claim", "quote": "Its production can increase water stress in arid regions"},
                     {"field": "place", "quote": "arid regions such as Morocco"}],
    }],
    "interactions": [],
}


def test_valid_claim_is_stored_with_document_offsets(loaded):
    t, payload = _water_task(loaded)
    ok, errors = tasks.ingest_result(loaded, t["task_id"], json.dumps(GOOD))
    assert ok and not errors
    c = loaded.query("SELECT * FROM claims")[0]
    assert c["status"] == "auto" and c["horizon"] == "not_stated" and c["model"] == "test-model"
    assert [tuple(r) for r in loaded.query("SELECT target, direction, influence FROM claim_targets")] == [("6.4", "negative", "direct")]
    text = loaded.scalar("SELECT text FROM documents WHERE doc_id=?", (payload["doc_id"],))
    for ev in loaded.query("SELECT * FROM evidence"):
        assert text[ev["start"]:ev["end"]] == ev["quote"]
    assert loaded.scalar("SELECT status FROM tasks WHERE task_id=?", (t["task_id"],)) == "done"


def test_invented_quote_is_rejected_and_task_retried(loaded):
    t, _ = _water_task(loaded)
    bad = json.loads(json.dumps(GOOD))
    bad["claims"][0]["evidence"] = [{"field": "claim", "quote": "Its production increases water stress by 30% in arid regions"}]
    ok, errors = tasks.ingest_result(loaded, t["task_id"], bad)
    assert not ok and any("quote not found" in e for e in errors)
    assert loaded.scalar("SELECT COUNT(*) FROM claims") == 0
    assert loaded.scalar("SELECT status FROM tasks WHERE task_id=?", (t["task_id"],)) == "retry"
    system, user = tasks.render(loaded, loaded.query("SELECT * FROM tasks WHERE task_id=?", (t["task_id"],))[0])
    assert "YOUR PREVIOUS ANSWER HAD THESE PROBLEMS" in user and "quote not found" in user


def test_unknown_target_and_low_confidence(loaded):
    t, _ = _water_task(loaded)
    out = json.loads(json.dumps(GOOD))
    out["claims"].append(dict(out["claims"][0], targets=[{"target": "18.2", "direction": "negative"}]))
    out["claims"][0]["confidence"] = 0.5
    ok, errors = tasks.ingest_result(loaded, t["task_id"], out)
    assert ok  # one usable claim is enough
    assert any("unknown SDG target" in e for e in errors)
    assert loaded.scalar("SELECT status FROM claims") == "needs_review"


def test_empty_answer_is_valid_and_garbage_is_not(loaded):
    t, _ = _water_task(loaded)
    assert tasks.ingest_result(loaded, t["task_id"], '```json\n{"claims": [], "interactions": []}\n```')[0]
    t2 = loaded.query("SELECT * FROM tasks WHERE kind='extract' AND status='pending' LIMIT 1")[0]
    ok, errors = tasks.ingest_result(loaded, t2["task_id"], "I could not find anything.")
    assert not ok and errors == ["no JSON object in the response"]


def test_file_queue_roundtrip(loaded):
    _water_task(loaded)
    files = tasks.export(loaded, "extract", batch_size=2)
    assert files and (loaded.root / "tasks" / "extract" / "SYSTEM.md").exists()
    first = json.loads(files[0].read_text().splitlines()[0])
    assert "PASSAGE:" in first["user"] and "task_id" in first
    res = loaded.root / "results" / "extract" / files[0].name
    lines = [json.dumps({"task_id": json.loads(l)["task_id"], "model": "worker-x", "output": {"claims": [], "interactions": []}})
             for l in files[0].read_text().splitlines()]
    res.write_text("\n".join(lines) + "\n")
    stats = tasks.import_results(loaded, [loaded.root / "results"])
    assert stats["ok"] == len(lines) and stats["invalid"] == 0
    assert tasks.import_results(loaded, [res])["skipped_done"] == len(lines)
    assert tasks.requeue(loaded, "extract") >= 0
    assert loaded.scalar("SELECT model FROM results WHERE valid=1 LIMIT 1") == "worker-x"


def test_split_requires_quotes_from_the_justification(loaded):
    tasks.make_split(loaded, model="m")
    t = loaded.query("SELECT * FROM tasks WHERE task_id='split:6.4'")[0]
    bad = {"claims": [{"text": "Hydrogen raises water stress.", "quote": "water stress doubles", "direction": "negative"}]}
    assert not tasks.ingest_result(loaded, t["task_id"], bad)[0]
    good = {"claims": [{"text": "Electrolysis needs large amounts of fresh water.", "quote": "Electrolysis needs large amounts of fresh water",
                        "segment": "production", "direction": "negative", "horizon": "short_term"},
                       {"text": "Hydrogen production can increase water stress in arid regions.",
                        "quote": "Hydrogen production can increase water stress in arid regions", "segment": "production",
                        "direction": "negative"}]}
    assert tasks.ingest_result(loaded, t["task_id"], good)[0]
    assert loaded.scalar("SELECT COUNT(*) FROM vca_claims WHERE target='6.4'") == 2


def test_verify_tasks_only_from_cited_sources_and_quote_check(loaded):
    tasks.make_split(loaded, model="m")
    for tid, quote in (("split:6.4", "Hydrogen production can increase water stress in arid regions"),
                       ("split:1.1", "Dependence on imported equipment limits local economic benefits")):
        tasks.ingest_result(loaded, tid, {"claims": [{"text": quote + ".", "quote": quote, "direction": "negative"}]})
    s = tasks.make_verify_vca(loaded, model="m", k=2, pairwise=True)
    assert s["vca_claims_without_sources"] == 1 and s["tasks"] >= 1  # 1.1's paper was not provided
    t = loaded.query("SELECT * FROM tasks WHERE kind='verify' ORDER BY task_id")[0]
    p = json.loads(t["payload_json"])
    assert not tasks.ingest_result(loaded, t["task_id"], {"verdict": "supports", "confidence": 0.9, "quote": "not in the passage at all"})[0]
    words = p["text"].split()
    assert tasks.ingest_result(loaded, t["task_id"], {"verdict": "supports", "confidence": 0.9, "quote": " ".join(words[:6])})[0]
    v = loaded.query("SELECT * FROM verifications")[0]
    text = loaded.scalar("SELECT text FROM documents WHERE doc_id=?", (v["doc_id"],))
    assert text[v["start"]:v["end"]] == v["quote"]


def test_local_backend_posts_openai_format():
    seen = {}

    class Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return json.dumps({"choices": [{"message": {"content": '{"claims": []}'}}]}).encode()

    def opener(req, timeout):
        seen["url"] = req.full_url
        seen["body"] = json.loads(req.data)
        return Resp()

    b = LocalBackend(base_url="http://localhost:9/v1", opener=opener)
    assert b.complete("extract", "SYS", "USER", "qwen", {}) == '{"claims": []}'
    assert seen["url"] == "http://localhost:9/v1/chat/completions"
    assert seen["body"]["messages"][0] == {"role": "system", "content": "SYS"} and seen["body"]["model"] == "qwen"


def test_anthropic_backend_uses_cached_system_prompt():
    calls = {}

    class Block:
        type, text = "text", '{"verdict": "supports"}'

    class Msgs:
        def create(self, **kw):
            calls.update(kw)
            return type("M", (), {"content": [Block()]})()

    client = type("C", (), {"messages": Msgs()})()
    out = AnthropicBackend(client=client).complete("verify", "SYS", "USER", "claude-opus-5-5", {})
    assert out == '{"verdict": "supports"}'
    assert calls["model"] == "claude-opus-5-5" and calls["system"][0]["cache_control"] == {"type": "ephemeral"}


def test_refresh_requeues_after_prompt_change_and_keeps_history(loaded, monkeypatch):
    from enlens_claims import prompts

    tasks.make_split(loaded, model="m")
    good = {"claims": [{"text": "Electrolysis needs large amounts of fresh water.",
                        "quote": "Electrolysis needs large amounts of fresh water", "direction": "negative"}]}
    assert tasks.ingest_result(loaded, "split:6.4", good)[0]
    monkeypatch.setitem(prompts.VERSIONS, "split", "split-test")
    assert tasks.refresh(loaded, "split") == 3
    assert loaded.scalar("SELECT status FROM tasks WHERE task_id='split:6.4'") == "pending"
    assert tasks.ingest_result(loaded, "split:6.4", good)[0]
    assert [r[0] for r in loaded.query("SELECT prompt_version FROM results WHERE task_id='split:6.4' ORDER BY attempt")] == ["split-v2", "split-test"]


def test_per_target_selection_bounds_extraction(loaded):
    screen(loaded)
    all_n = loaded.scalar("SELECT COUNT(*) FROM passages WHERE section='body' AND screened=1")
    picked = tasks.select_per_target(loaded, 1)
    assert 0 < len(picked) <= all_n
    assert tasks.make_extract(loaded, model="m", per_target=1) == len(picked)


def test_check_results_reports_problems_without_storing(loaded):
    _water_task(loaded)
    files = tasks.export(loaded, "extract", batch_size=50)
    tid = json.loads(files[0].read_text().splitlines()[0])["task_id"]
    res = loaded.root / "results" / "extract" / "batch_0001.jsonl"
    bad_claim = {"claim": "Electrolysis raises local water stress.", "activity": "electrolysis", "segment": "production",
                 "targets": [{"target": "6.4", "direction": "negative", "influence": "direct"}], "confidence": 0.9,
                 "evidence": [{"field": "claim", "quote": "a sentence that is nowhere in the passage"}]}
    res.write_text(json.dumps({"task_id": tid, "model": "w", "output": {"claims": [bad_claim]}}) + "\n" + "{oops\n")
    out = tasks.check_results(loaded, [res])
    assert out["lines"] == 2 and out["ok"] == 0 and len(out["problems"]) == 2
    assert any("quote not found" in e for e in out["problems"][0]["errors"])
    assert loaded.scalar("SELECT COUNT(*) FROM results") == 0 and loaded.scalar("SELECT COUNT(*) FROM claims") == 0
    assert loaded.scalar("SELECT status FROM tasks WHERE task_id=?", (tid,)) != "done"


def _file_answers(ws, *lines):
    """Results file for the three extract tasks of `_water_task`: ids in order, and a file holding `lines` (a callable
    of the ids gives the text of a line)."""
    _water_task(ws)
    ids = sorted(r[0] for r in ws.query("SELECT task_id FROM tasks WHERE kind='extract'"))
    assert len(ids) == 3
    res = ws.root / "results" / "extract" / "mine.jsonl"
    res.parent.mkdir(parents=True, exist_ok=True)
    res.write_text("\n".join(line(ids) if callable(line) else line for line in lines) + "\n", encoding="utf-8")
    return ids, res


EMPTY = {"claims": [], "interactions": []}


def _answer(i, model="w", **more):
    return lambda ids: json.dumps({"task_id": ids[i], "model": model, "output": EMPTY, **more})


def test_check_results_counts_the_accepted_lines_and_goes_on_past_blank_and_unknown_ones(loaded):
    """mut-queue `check_results` 136/37/88: an accepted line is counted as ok; a blank line and a line for a task that
    is not there do not stop the check of the lines after them."""
    ids, res = _file_answers(loaded, "", lambda _ids: json.dumps({"task_id": "extract:nowhere", "output": EMPTY}),
                             _answer(0), "   ", _answer(1),
                             lambda ids: json.dumps({"task_id": ids[2], "text": json.dumps(EMPTY)}), "{oops")
    out = tasks.check_results(loaded, [res])
    assert out["lines"] == 5 and out["ok"] == 3          # (blank lines are not counted; "text" is read as "output")
    assert [(p["line"], p.get("task_id")) for p in out["problems"]] == [("mine.jsonl:2", None), ("mine.jsonl:7", None)]
    assert "unknown task_id 'extract:nowhere'" in out["problems"][0]["errors"][0]
    assert loaded.scalar("SELECT COUNT(*) FROM results") == 0          # nothing stored
    assert {loaded.scalar("SELECT status FROM tasks WHERE task_id=?", (t,)) for t in ids} == {"pending"}


def test_import_results_counts_a_rejected_answer_as_invalid_and_keeps_where_each_answer_came_from(loaded):
    """mut-queue `import_results` 151, 115-132: a rejected answer is counted as `invalid` (it was a KeyError); every
    stored answer keeps the worker's digest and seed, a name as digest when the worker gave none, and that it came
    through the file queue."""
    ids, res = _file_answers(
        loaded, _answer(0, "worker-x", digest="sha256:abc", seed=7), _answer(1, "worker-y"),
        lambda ids: json.dumps({"task_id": ids[2], "output": "I could not find anything."}))
    stats = tasks.import_results(loaded, [res])
    assert stats["ok"] == 2 and stats["invalid"] == 1 and stats["lines"] == 3 and stats["unknown"] == 0
    rows = {r["task_id"]: r for r in loaded.query("SELECT task_id, digest, seed, settings_json, valid FROM results")}
    assert (rows[ids[0]]["digest"], rows[ids[0]]["seed"], rows[ids[0]]["valid"]) == ("sha256:abc", 7, 1)
    assert (rows[ids[1]]["digest"], rows[ids[1]]["seed"]) == ("name:worker-y", None)
    assert (rows[ids[2]]["digest"], rows[ids[2]]["valid"]) == (None, 0)     # no model named, so no name to go by
    assert all(json.loads(r["settings_json"]) == {"backend": "file queue"} for r in rows.values())


def test_check_results_reports_an_answer_the_store_cannot_process_as_import_results_does(loaded, monkeypatch):
    """check-results promises to work exactly as import-results: an answer that makes the store raise something
    unexpected is a rejected line in both (check-results crashed with the error)."""
    _ids, res = _file_answers(loaded, _answer(0), _answer(1))

    def boom(*a, **kw):
        raise TypeError("an answer shaped in a way nothing expected")

    monkeypatch.setattr(tasks, "_store_answer", boom)
    imported = tasks.import_results(loaded, [res])
    assert imported["invalid"] == 2 and imported["ok"] == 0
    out = tasks.check_results(loaded, [res])
    assert out["lines"] == 2 and out["ok"] == 0 and len(out["problems"]) == 2
    assert out["problems"][0]["accepted"] is False and "TypeError" in out["problems"][0]["errors"][0]


def _a_passage(ws):
    r = ws.query("SELECT passage_id, doc_id, text FROM passages WHERE section='body' ORDER BY passage_id LIMIT 1")[0]
    return {"passage_id": r["passage_id"], "doc_id": r["doc_id"], "text": r["text"], "page": None}


def _put(ws, task_id, kind, payload):
    with ws.connect() as cx:
        tasks._insert_task(cx, task_id, kind, "m", payload)


def _case_decompose(ws):
    _put(ws, "decompose:h1", "decompose", {"hyp_id": "h1", "hypothesis": "Green hydrogen raises water stress."})
    return "decompose:h1", {"parts": [{"text": " " * 12, "role": "outcome"}]}, "at least one part"


def _case_expand(ws):
    _put(ws, "expand:c1", "expand", {"claim_id": "c1", "claim": "Green hydrogen raises water stress."})
    return "expand:c1", {"terms": ["  ", ""]}, "terms"


def _case_split_partial(ws):
    tasks.make_split(ws, model="m")
    return "split:6.4", {"claims": [
        {"text": "Electrolysis needs large amounts of fresh water.", "segment": "production",
         "quote": "Electrolysis needs large amounts of fresh water", "direction": "negative"},
        {"text": "Hydrogen raises water stress.", "quote": "water stress doubles", "direction": "negative"}]}, \
        "quote not found in the justification"


def _case_reread(ws):
    _put(ws, "reread:c1:x:1", "reread", {"subject_kind": "claim", "subject_id": "c1", "passages": [_a_passage(ws)],
                                         "claim": "Hydrogen raises water stress."})
    return "reread:c1:x:1", {"evidence": [{"passage": 1, "verdict": "supports", "confidence": 0.9,
                                           "quote": "words that are nowhere in this excerpt"}]}, "quote not found"


@pytest.mark.parametrize("case", [_case_decompose, _case_expand, _case_split_partial, _case_reread])
def test_answers_that_are_empty_or_only_half_right_are_refused_with_the_problem_listed(loaded, case):
    """mut-queue `_store_split` 37, `_store_reread` 14 (an empty decompose and an empty expand beside them): an answer
    with nothing in it, a split of which one claim's quote is not in the justification, and a second reading whose
    quote is nowhere in the excerpt are not stored: each is refused with what is wrong, and the task is asked again."""
    task_id, answer, problem = case(loaded)
    ok, errors = tasks.ingest_result(loaded, task_id, answer)
    assert ok is False and errors and any(problem in e for e in errors), errors
    assert loaded.scalar("SELECT status FROM tasks WHERE task_id=?", (task_id,)) == "retry"
    assert loaded.scalar("SELECT valid FROM results WHERE task_id=?", (task_id,)) == 0
    assert loaded.scalar("SELECT COUNT(*) FROM vca_claims") == 0 and loaded.scalar("SELECT COUNT(*) FROM verifications") == 0


def test_a_second_check_that_does_not_support_a_claim_sends_it_to_review_with_the_reason(loaded):
    """mut-queue `_store_verify` 100 (that UPDATE had never run in a test): a claim the second check does not support
    with enough confidence goes to review, and says which check, which verdict and how sure; one it supports stays."""
    t, _ = _water_task(loaded)
    assert tasks.ingest_result(loaded, t["task_id"], json.dumps(GOOD))[0]
    cid = loaded.scalar("SELECT claim_id FROM claims")
    assert tasks.make_verify_claims(loaded, model="m2") == 1
    vt = loaded.query("SELECT * FROM tasks WHERE kind='verify'")[0]
    quote = " ".join(json.loads(vt["payload_json"])["text"].split()[:6])

    def answer(verdict, confidence):
        with loaded.connect() as cx:
            cx.execute("UPDATE tasks SET status='pending', attempts=0 WHERE task_id=?", (vt["task_id"],))
        ok, errors = tasks.ingest_result(loaded, vt["task_id"], {"verdict": verdict, "confidence": confidence,
                                                                 "quote": quote}, model="m2")
        assert ok, errors
        return dict(loaded.query("SELECT status, status_reason FROM claims WHERE claim_id=?", (cid,))[0])

    assert answer("supports", 0.9) == {"status": "auto", "status_reason": ""}                  # sure: stays
    assert answer("refutes", 0.85) == {"status": "needs_review",
                                           "status_reason": "second check (m2): refutes 0.85"}
    assert loaded.scalar("SELECT verdict FROM verifications WHERE subject_id=?", (cid,)) == "refutes"
    with loaded.connect() as cx:
        cx.execute("UPDATE claims SET status='auto', status_reason='' WHERE claim_id=?", (cid,))
    assert answer("supports", 0.3)["status"] == "needs_review"                               # not sure enough


def _two_vca_claims(ws):
    tasks.make_split(ws, model="m")
    for tid, quote in (("split:6.4", "Hydrogen production can increase water stress in arid regions"),
                       ("split:1.1", "Dependence on imported equipment limits local economic benefits")):
        tasks.ingest_result(ws, tid, {"claims": [{"text": quote + ".", "quote": quote, "direction": "negative"}]})


def test_set_wise_verification_grades_passages(loaded):
    from enlens_claims import analysis

    _two_vca_claims(loaded)
    s = tasks.make_verify_vca(loaded, model="m", k=3)
    assert s == {"tasks": 1, "vca_claims_without_sources": 1}
    t = loaded.query("SELECT * FROM tasks WHERE kind='verify_set'")[0]
    p = json.loads(t["payload_json"])
    assert 1 <= len(p["passages"]) <= 3 and len({x["doc_id"] for x in p["passages"]}) == min(2, len(p["passages"]))
    user = tasks.render(loaded, t)[1]
    assert "P1 |" in user and p["claim"] in user
    first = p["passages"][0]["text"]
    q = " ".join(first.split()[:6])
    # a quote attributed to the wrong passage, or a passage number that was not shown, is rejected
    if len(p["passages"]) > 1 and q not in p["passages"][1]["text"]:
        ok, errs = tasks.ingest_result(loaded, t["task_id"], {"evidence": [{"passage": 2, "verdict": "supports", "confidence": 0.9, "quote": q}]})
        assert not ok and "not found in passage P2" in errs[0]
    ok, errs = tasks.ingest_result(loaded, t["task_id"], {"evidence": [{"passage": 9, "verdict": "supports", "confidence": 0.9, "quote": q}]})
    assert not ok and "no passage P9" in errs[0]
    ok, errs = tasks.ingest_result(loaded, t["task_id"], {"evidence": [{"passage": "P1", "verdict": "partial", "confidence": 0.8, "quote": q}],
                                                          "rationale": "mechanism only"})
    assert ok, errs
    rows = loaded.query("SELECT verdict, quote, start, end, doc_id FROM verifications ORDER BY verdict")
    assert len(rows) == len(p["passages"]) and rows[-1]["verdict"] == "partially_supports"
    assert sum(r["verdict"] == "not_enough_info" for r in rows) == len(p["passages"]) - 1
    text = loaded.scalar("SELECT text FROM documents WHERE doc_id=?", (rows[-1]["doc_id"],))
    assert text[rows[-1]["start"]:rows[-1]["end"]] == rows[-1]["quote"]
    status = {x["target"]: x["status"] for x in analysis.vca_support(loaded)}
    assert status == {"6.4": "partially_supported", "1.1": "source_missing"}


def test_extraction_selection_needs_hydrogen(loaded):
    from enlens_claims.retrieve import H2_RE, screen

    screen(loaded)
    with_h2 = tasks.select_per_target(loaded, 3, only_screened=False)
    anything = tasks.select_per_target(loaded, 3, only_screened=False, hydrogen_only=False)
    rows = {r["passage_id"]: r for r in loaded.query("SELECT p.passage_id, p.text, q.text AS prev FROM passages p LEFT JOIN "
                                                       "passages q ON q.doc_id=p.doc_id AND q.seq=p.seq-1")}
    assert set(with_h2) <= set(anything)
    assert all(H2_RE.search(rows[i]["text"]) or H2_RE.search((rows[i]["prev"] or "")[-500:]) for i in with_h2)


def test_audit_of_vca_checks_is_kept_apart(loaded):
    from enlens_claims import analysis

    _two_vca_claims(loaded)
    tasks.make_verify_vca(loaded, model="m", k=3)
    t = loaded.query("SELECT * FROM tasks WHERE kind='verify_set'")[0]
    q = " ".join(json.loads(t["payload_json"])["passages"][0]["text"].split()[:6])
    assert tasks.ingest_result(loaded, t["task_id"], {"evidence": [{"passage": 1, "verdict": "supports", "confidence": 0.9, "quote": q}]})[0]
    assert tasks.make_audit_vca(loaded, "second-model", sample=1.0) == 1
    a = loaded.query("SELECT * FROM tasks WHERE task_id LIKE '%:audit:%'")[0]
    assert tasks.ingest_result(loaded, a["task_id"], {"evidence": []}, model="second-model")[0]
    assert {x["target"]: x["status"] for x in analysis.vca_support(loaded)}["6.4"] == "supported"  # audit does not change it
    s = analysis.audit_summary(loaded)["vca_checks"]
    assert s["claims"] == 1 and s["status_agreement"] == 0.0 and s["confusion"] == {"supported -> unsupported": 1}
    sens = analysis.status_sensitivity(loaded, (0.5, 0.95))
    assert sens[0]["supported"] == 1 and sens[1]["unsupported"] == 1


def test_new_documents_reach_claims_already_checked(loaded, tmp_path):
    from enlens_claims import ingest, sources

    _two_vca_claims(loaded)
    assert tasks.make_verify_vca(loaded, model="m", k=3)["tasks"] == 1
    assert tasks.make_verify_vca(loaded, model="m", k=3)["tasks"] == 0      # same passages: not asked again
    extra = tmp_path / "more"
    extra.mkdir()
    (extra / "water.txt").write_text(
        "Hydrogen production can increase water stress in arid regions, because electrolysis withdraws fresh water "
        "that local farms and households also need. Water stress from electrolysis plants is reported in several "
        "arid export regions and can increase quickly as projects scale up. " * 2)
    (extra / "manifest.csv").write_text("file,reference,doi\nwater.txt,Author A. Water footprint of electrolytic hydrogen. 2023,10.9999/papera.2023\n")
    ingest.ingest(loaded, [extra])
    sources.match(loaded)
    assert tasks.make_verify_vca(loaded, model="m", k=3)["tasks"] == 1      # the new document changes the best set
    ids = [r[0] for r in loaded.query("SELECT task_id FROM tasks WHERE kind='verify_set' ORDER BY task_id")]
    assert ids[0] == "verify_set:6.4#1" and ids[1].startswith("verify_set:6.4#1:set:")


# ---------------------------------------------------------------------------------------------
# mut-queue batch 2, Q4 rest: what an accepted answer leaves in the records
# ---------------------------------------------------------------------------------------------
def test_a_decompose_answer_is_stored_part_by_part_with_each_role_and_without_repeats(loaded):
    """mut-queue `_store_decompose` 5, 8, 10, 16, 17, 32, 35, 36: the parts are stored as the person will read them
    (one sentence each, with its role, words not turned into escapes); a part given twice (another case, a full stop
    more, other spacing) is stored once; a hypothesis is "decomposed" when it has more than one part."""
    with loaded.connect() as cx:
        for h in ("h1", "h2"):
            cx.execute("INSERT INTO hypotheses(hyp_id, text) VALUES (?, 'Green hydrogen raises water stress.')", (h,))
    _put(loaded, "decompose:h1", "decompose", {"hyp_id": "h1", "hypothesis": "Green hydrogen raises water stress."})
    _put(loaded, "decompose:h2", "decompose", {"hyp_id": "h2", "hypothesis": "Green hydrogen raises water stress."})
    answer = {"parts": [{"text": "Production needs   fresh water.", "role": "condition"},
                        {"text": "production NEEDS fresh water", "role": "outcome"},     # the same, in capitals
                        {"text": "Production needs fresh water..", "role": "outcome"},    # the same, with full stops after it
                        {"text": "Water stress rises near the plant: Süßwasser wird knapp.", "role": "outcome"}]}
    assert tasks.ingest_result(loaded, "decompose:h1", answer) == (True, [])
    raw = loaded.scalar("SELECT parts_json FROM hypotheses WHERE hyp_id='h1'")
    assert "Süßwasser" in raw and "\\u" not in raw                          # kept as written, not escaped
    assert json.loads(raw) == [{"text": "Production needs fresh water.", "role": "condition"},
                               {"text": "Water stress rises near the plant: Süßwasser wird knapp.", "role": "outcome"}]
    assert loaded.scalar("SELECT decomposed FROM hypotheses WHERE hyp_id='h1'") == 1
    # one part (given twice) is no decomposition; the role it was not given is "component"
    one = {"parts": [{"text": "Production needs fresh water."}, {"text": "production needs fresh water"}]}
    assert tasks.ingest_result(loaded, "decompose:h2", one) == (True, [])
    assert json.loads(loaded.scalar("SELECT parts_json FROM hypotheses WHERE hyp_id='h2'")) == [
        {"text": "Production needs fresh water.", "role": "component"}]
    assert loaded.scalar("SELECT decomposed FROM hypotheses WHERE hyp_id='h2'") == 0
    # two parts are one too many for "more than two": a pair is decomposed
    with loaded.connect() as cx:
        cx.execute("UPDATE tasks SET status='pending', attempts=0 WHERE task_id='decompose:h2'")
    two = {"parts": [{"text": "Production needs fresh water.", "role": "condition"},
                     {"text": "Water stress rises near the plant.", "role": "outcome"}]}
    assert tasks.ingest_result(loaded, "decompose:h2", two) == (True, [])
    assert loaded.scalar("SELECT decomposed FROM hypotheses WHERE hyp_id='h2'") == 1


def test_a_claim_below_the_acceptance_threshold_says_so_and_a_sure_one_says_nothing(loaded):
    """mut-queue `_store_extract` 151 (the reason is written for the sure claim, not the unsure one): a claim the model
    is less sure of than the threshold waits for review with the numbers; one it is sure of is stored with no reason."""
    t, _ = _water_task(loaded)
    unsure = json.loads(json.dumps(GOOD))
    unsure["claims"][0]["confidence"] = 0.5
    assert tasks.ingest_result(loaded, t["task_id"], unsure)[0]
    assert [tuple(r) for r in loaded.query("SELECT status, status_reason FROM claims")] == [
        ("needs_review", "confidence 0.50 below 0.80")]
    with loaded.connect() as cx:
        cx.execute("UPDATE tasks SET status='pending', attempts=0 WHERE task_id=?", (t["task_id"],))
    assert tasks.ingest_result(loaded, t["task_id"], GOOD)[0]
    assert [tuple(r) for r in loaded.query("SELECT status, status_reason FROM claims")] == [("auto", "")]


def _point_setup(ws):
    """A check task in the `point` form over two excerpts of one document, the second not at its start."""
    rows = ws.query("SELECT passage_id, doc_id, text, start, page FROM passages WHERE section='body' AND doc_id=("
                    "SELECT doc_id FROM passages WHERE section='body' AND start > 0 LIMIT 1) ORDER BY start LIMIT 2")
    assert len(rows) == 2
    ps = [{"passage_id": r["passage_id"], "doc_id": r["doc_id"], "text": r["text"], "page": r["page"]} for r in rows]
    payload = {"subject_kind": "claim", "subject_id": "u1", "claim": "Hydrogen raises water stress.", "passages": ps,
               "target": "6.4", "target_description": "Water-use efficiency"}
    with ws.connect() as cx:
        tasks._insert_task(cx, "check:u1", "check", "m", payload)
    return payload, rows


def test_a_point_answer_stores_each_marked_sentence_where_it_is_in_its_document_and_in_the_order_read(loaded):
    """mut-queue `_store_point` 67, 102, 103: the sentence ENLENS cuts for a mark is stored with its place in the
    document (the passage's start plus the offset), and each suggestion says its rank among the marks (None for an
    excerpt not marked) and where the excerpt comes in the reading order (marked ones first, as the model listed them)."""
    from enlens_claims import pointing

    payload, rows = _point_setup(loaded)
    # the model marks the second excerpt first, and does not mark the first one at all
    assert tasks.ingest_result(loaded, "check:u1", {"marks": [{"p": 2, "s": 1}]}, as_kind="point") == (True, [])
    by = {r["passage_id"]: dict(r) for r in loaded.query("SELECT passage_id, quote, start, end, suggestion_json, verdict "
                                                         "FROM verifications")}
    marked, other = rows[1], rows[0]
    a, b = pointing.sentences(marked["text"])[0]
    got = by[marked["passage_id"]]
    assert got["quote"] == marked["text"][a:b] and got["verdict"] == "not_enough_info"
    assert (got["start"], got["end"]) == (marked["start"] + a, marked["start"] + b) and marked["start"] > 0
    doc = loaded.scalar("SELECT text FROM documents WHERE doc_id=?", (marked["doc_id"],))
    assert doc[got["start"]:got["end"]] == got["quote"]
    assert json.loads(got["suggestion_json"]) == {"by": "local", "form": "point", "rank": 1, "order": 1}
    unmarked = by[other["passage_id"]]
    assert unmarked["quote"] is None and unmarked["start"] is None
    assert json.loads(unmarked["suggestion_json"]) == {"by": "local", "form": "point", "rank": None, "order": 2}
    # both marked: the rank follows the model's listing, the order too
    assert tasks.ingest_result(loaded, "check:u1", {"marks": [{"p": 2, "s": 1}, {"p": 1, "s": 1}]},
                               as_kind="point") == (True, [])
    ranks = {r["passage_id"]: json.loads(r["suggestion_json"]) for r in loaded.query(
        "SELECT passage_id, suggestion_json FROM verifications")}
    assert ranks[marked["passage_id"]]["rank"] == 1 and ranks[other["passage_id"]] == {
        "by": "local", "form": "point", "rank": 2, "order": 2}
    assert payload


def test_a_point_in_an_excerpt_kept_from_an_earlier_reading_is_placed_where_the_excerpt_was_moved_to(loaded):
    """mut-queue `_store_point` 79 (the excerpt's `anchor` is not passed on): an excerpt kept from an earlier reading is
    no longer the passage's text; its sentence is looked for near where the excerpt was tied to the document
    (`anchor`), not just near the passage, so a sentence that occurs twice is found at the one the person was shown."""
    quote = "Electrolysis needs a large amount of fresh water for every kilogram."
    stored = f"Older intro words here. {quote} Older closing words."
    shown = f"A different intro now. {quote} A different ending."
    doc = stored + " " + "Filler about something else entirely. " * 6 + quote + " Later words."
    second = doc.rindex(quote)
    pid, doc_id = loaded.query("SELECT passage_id, doc_id FROM passages WHERE section='body' ORDER BY passage_id "
                               "LIMIT 1")[0]
    with loaded.connect() as cx:
        cx.execute("UPDATE documents SET text=? WHERE doc_id=?", (doc, doc_id))
        cx.execute("UPDATE passages SET text=?, start=0, end=? WHERE passage_id=?", (stored, len(stored), pid))
    a = shown.index(quote)
    base = {"passage_id": pid, "doc_id": doc_id, "text": shown, "page": None}
    placed = {}
    for label, passage in (("anchored", {**base, "anchor": [a, second]}), ("not anchored", base)):
        payload = {"subject_kind": "claim", "subject_id": label, "claim": "Hydrogen raises water stress.",
                   "passages": [passage], "target": "6.4", "target_description": "Water-use efficiency"}
        with loaded.connect() as cx:
            tasks._insert_task(cx, f"check:{label}", "check", "m", payload)
        assert tasks.ingest_result(loaded, f"check:{label}", {"marks": [{"p": 1, "s": 2}]}, as_kind="point") == (True, [])
        row = loaded.query("SELECT quote, start, end FROM verifications WHERE subject_id=?", (label,))[0]
        assert row["quote"] == quote
        placed[label] = (row["start"], row["end"])
    assert placed["anchored"] == (second, second + len(quote))
    assert placed["not anchored"] == (stored.index(quote), stored.index(quote) + len(quote))   # the nearer one


def test_a_run_asks_again_when_the_first_answer_is_refused_and_tells_the_model_what_was_wrong(loaded):
    """mut-queue `run` 89 (`render` given no workspace): a task whose first answer is refused is asked a second time in
    the same run; the second prompt carries the problem found with the first answer."""
    from helpers_mixed_corpus import Cloud

    with loaded.connect() as cx:
        cx.execute("INSERT INTO user_claims(claim_id, text, model) VALUES ('c1', 'Green hydrogen raises water stress.', 'm')")
    _put(loaded, "expand:c1", "expand", {"claim_id": "c1", "claim": "Green hydrogen raises water stress."})
    answers = iter(['{"terms": ["  ", ""]}', '{"terms": ["water stress", "aquifer"]}'])
    prompts_seen: list[str] = []

    class Wrong(Cloud):
        def complete(self, kind, system, user, model, payload=None):
            prompts_seen.append(user)
            return next(answers)

    stats = tasks.run(loaded, "expand", Wrong(), model="m")
    assert len(prompts_seen) == 2 and stats["done"] == 1 and stats["retry"] == 0 and stats["failed"] == 0, stats
    assert "YOUR PREVIOUS ANSWER HAD THESE PROBLEMS" not in prompts_seen[0]
    assert "YOUR PREVIOUS ANSWER HAD THESE PROBLEMS" in prompts_seen[1]
    assert json.loads(loaded.scalar("SELECT terms_json FROM user_claims WHERE claim_id='c1'")) == [
        "water stress", "aquifer"]
    assert loaded.scalar("SELECT attempts FROM tasks WHERE task_id='expand:c1'") == 2


def test_a_failed_write_of_the_files_puts_the_tasks_back_as_they_were(loaded, monkeypatch):
    """mut-queue `export` 90/126 (the record of what each task was, and the statement that gives it back): when no
    file holds the tasks (the disk is full), they are pending or retry again, under the instructions they had, and
    the person is told what went wrong, not a second error from the clean-up."""
    tasks.make_split(loaded, model="m")
    ids = sorted(r[0] for r in loaded.query("SELECT task_id FROM tasks WHERE kind='split'"))
    assert len(ids) >= 3
    first, second, third = ids[:3]
    with loaded.connect() as cx:
        cx.execute("UPDATE tasks SET status='retry', prompt_version='split-old', attempts=1 WHERE task_id=?", (first,))
        cx.execute("UPDATE tasks SET prompt_version='split-older' WHERE task_id=?", (second,))
        cx.execute("UPDATE tasks SET claimed_by='q-live', claimed_at=? WHERE task_id=?", (tasks.now(), third))

    def disk_full(ws, kind, todo, batch_size):
        assert first in todo and second in todo and third not in todo
        assert {r[0] for r in ws.query("SELECT status FROM tasks WHERE task_id IN (?, ?)", (first, second))} == {"exported"}
        raise OSError("No space left on device")

    monkeypatch.setattr(tasks, "_write_batches", disk_full)
    with pytest.raises(OSError, match="No space left"):
        tasks.export(loaded, "split")
    rows = {r["task_id"]: tuple(r) for r in loaded.query(
        "SELECT task_id, status, prompt_version FROM tasks WHERE task_id IN (?, ?, ?)", (first, second, third))}
    assert rows[first] == (first, "retry", "split-old")
    assert rows[second] == (second, "pending", "split-older")
    assert rows[third][1] == "pending"                                       # the helper's task was never taken
    assert loaded.scalar("SELECT COUNT(*) FROM tasks WHERE status='exported'") == 0
