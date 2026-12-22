import csv
import json

from enlens_claims import analysis, review
from enlens_claims.cli import main


def test_cli_pipeline_with_baseline(tmp_path, corpus, vca_xlsx, capsys):
    ws = str(tmp_path / "w")
    run = lambda *a: main(["--ws", ws, *a])  # noqa: E731
    assert run("init") == 0
    run("load-vca", str(vca_xlsx))
    run("ingest", "--ai-access", "cloud", str(corpus))
    run("match-sources")
    run("screen")
    run("make-tasks", "split")
    run("run", "split", "--backend", "baseline")
    run("make-tasks", "verify-vca", "--k", "3")
    run("run", "verify_set", "--backend", "baseline")
    run("make-tasks", "extract")
    run("run", "extract", "--backend", "baseline")
    capsys.readouterr()
    run("evaluate")
    metrics = json.loads(capsys.readouterr().out)
    assert metrics["vca_claims"].get("source_missing", 0) >= 1      # 1.1's paper was not provided
    assert metrics["targets_scored"] == 2                            # 6.4 and 8.5 have sources
    assert metrics["target_presence_all_targets"]["tp"] >= 1
    run("report")
    html = (tmp_path / "w" / "report" / "report.html").read_text()
    for heading in ("Does the cited literature support", "Which SDG targets", "synergies and trade-offs",
                    "When do the effects occur", "Where do the effects land", "conditions", "Gaps and new candidates"):
        assert heading in html
    for f in ("effects.csv", "claims.csv", "vca_claims.csv", "interactions.csv", "metrics.json"):
        assert (tmp_path / "w" / "report" / f).exists()
    claims = list(csv.DictReader(open(tmp_path / "w" / "report" / "claims.csv")))
    assert any(r["target"] == "6.4" and r["direction"] == "negative" for r in claims)
    assert all(r["quote"] for r in claims)


def test_inferred_interactions_and_review_roundtrip(loaded, tmp_path):
    from enlens_claims import tasks
    from enlens_claims.llm import BaselineBackend
    from enlens_claims.retrieve import screen

    screen(loaded)
    tasks.make_extract(loaded)
    tasks.run(loaded, "extract", BaselineBackend())
    n = analysis.infer_interactions(loaded)
    inter = analysis.interaction_table(loaded)
    assert n == len([1 for _ in loaded.query("SELECT * FROM interactions WHERE kind LIKE 'inferred%'")])
    assert all(i["relation"] in ("synergy", "trade_off", "shared_pressure") for i in inter)

    path = tmp_path / "queue.csv"
    stats = review.export(loaded, path, audit_fraction=1.0)
    rows = list(csv.DictReader(open(path)))
    assert stats["rows"] == len(rows) and rows
    claim_rows = [r for r in rows if r["item_kind"] == "claim"]
    claim_rows[0]["decision"] = "reject"
    if len(claim_rows) > 1:
        claim_rows[1]["decision"] = "change"
        claim_rows[1]["corrected_targets"] = "6.4:negative:direct"
        claim_rows[1]["corrected_horizon"] = "short_term"
    bad = dict(claim_rows[0], decision="change", corrected_segment="pipeline", item_id=claim_rows[0]["item_id"])
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=review.COLUMNS)
        w.writeheader()
        for r in claim_rows + [bad]:
            w.writerow(r)
    res = review.import_decisions(loaded, path, reviewer="tester")
    assert res["errors"] == 1 and "corrected_segment" in res["error_messages"][0]
    assert loaded.scalar("SELECT status FROM claims WHERE claim_id=?", (claim_rows[0]["item_id"],)) == "rejected"
    if len(claim_rows) > 1:
        cid = claim_rows[1]["item_id"]
        assert loaded.scalar("SELECT status FROM claims WHERE claim_id=?", (cid,)) == "changed"
        assert [tuple(r) for r in loaded.query("SELECT target, direction, influence FROM claim_targets WHERE claim_id=?", (cid,))] == [("6.4", "negative", "direct")]
    assert review.export_gold(loaded, tmp_path / "gold.jsonl") == res["applied"]
    # reviewed items do not come back in the next queue
    again = review.export(loaded, tmp_path / "queue2.csv", audit_fraction=1.0)
    ids = {r["item_id"] for r in csv.DictReader(open(tmp_path / "queue2.csv"))}
    assert claim_rows[0]["item_id"] not in ids and again["rows"] == len(ids)


def test_label_recovery_counts_cells(loaded):
    from enlens_claims import tasks

    # one perfect claim for 6.4 production negative, one wrong-sign claim for 8.5
    t = [r for r in loaded.query("SELECT * FROM passages WHERE text LIKE '%water stress%'")][0]
    with loaded.connect() as cx:
        cx.execute("INSERT INTO claims(claim_id, doc_id, passage_id, claim, segment, countries_json, horizon, side, status) "
                   "VALUES ('c1', ?, ?, 'x', 'production', '[]', 'short_term', 'producer', 'auto')", (t["doc_id"], t["passage_id"]))
        cx.execute("INSERT INTO claim_targets VALUES ('c1', '6.4', 'negative', 'direct')")
        cx.execute("INSERT INTO claims(claim_id, doc_id, passage_id, claim, segment, countries_json, horizon, side, status) "
                   "VALUES ('c2', ?, ?, 'y', 'production', '[]', 'not_stated', 'producer', 'auto')", (t["doc_id"], t["passage_id"]))
        cx.execute("INSERT INTO claim_targets VALUES ('c2', '8.5', 'negative', 'indirect')")
    rec = analysis.label_recovery(loaded)
    assert rec["targets_scored"] == 2
    assert rec["target_presence"]["tp"] == 2 and rec["target_presence"]["fp"] == 0
    assert rec["cell_sign"] == {"n": 2, "agree": 1, "accuracy": 0.5}
    assert rec["cell_influence"] == {"n": 2, "agree": 2, "accuracy": 1.0}
    assert rec["horizon"] == {"n": 1, "agree": 1, "accuracy": 1.0}


# ---------------------------------------------------------------------------------------------
# mut-queue batch 2, Q9: the SDG pack's tasks put in the queue
# ---------------------------------------------------------------------------------------------
def _pack(ws):
    """The pack as far as the offline demo answers it: split, the VCA checks, and the extracted claims."""
    from enlens_claims import tasks
    from enlens_claims.llm import BaselineBackend
    from enlens_claims.retrieve import screen

    tasks.make_split(ws)
    tasks.run(ws, "split", BaselineBackend())
    tasks.make_verify_vca(ws, k=3)
    tasks.run(ws, "verify_set", BaselineBackend())
    screen(ws)
    tasks.make_extract(ws)
    tasks.run(ws, "extract", BaselineBackend())


def _split(ws):
    """The VCA claims, as the offline demo's split of the VCA workbook makes them."""
    from enlens_claims import tasks
    from enlens_claims.llm import BaselineBackend

    tasks.make_split(ws)
    tasks.run(ws, "split", BaselineBackend())


def _queued(ws, where):
    return sorted(r[0] for r in ws.query(f"SELECT task_id FROM tasks WHERE {where}"))


def test_verifying_extracted_claims_puts_a_second_check_in_the_queue_for_the_auditor(loaded):
    """mut-queue `prepare_sdg` 88/117 (verify-claims crashes, or finds none of its tasks): each extracted claim gets a
    second check by the auditor's model, kept on that model (role audit), waiting in the queue."""
    from enlens_claims import routing, tasks

    _pack(loaded)
    claims = loaded.scalar("SELECT COUNT(*) FROM claims WHERE status IN ('auto', 'needs_review')")
    assert claims
    out = tasks.prepare_sdg(loaded, "verify-claims", routing.Router(route="claude_code"))
    assert out["kind"] == "verify" and out["model"] == "opus" and out["tasks"] >= 1
    mine = _queued(loaded, "kind='verify' AND task_id LIKE 'verify:%:opus' AND json_extract(payload_json, "
                           "'$.subject_kind')='claim'")
    assert len(mine) == out["tasks"] <= claims
    assert loaded.scalar(f"SELECT COUNT(*) FROM tasks WHERE task_id IN ({','.join('?' * len(mine))}) AND "
                         "role='audit' AND forced_model='opus' AND queued=1 AND status='pending'", mine) == len(mine)
    assert out["queued"] == len(mine)


def test_a_model_chosen_for_the_vca_checks_is_kept_by_each_task_and_none_chosen_leaves_it_to_the_router(loaded):
    """mut-queue `prepare_sdg` 244/246 (the model given for the run is not written to the tasks): the tasks of the run
    are answered by that model, as an acceptance run keeps its model; without one the router chooses per task."""
    from enlens_claims import routing, tasks

    router = routing.Router(route="claude_code")
    _split(loaded)
    out = tasks.prepare_sdg(loaded, "verify-vca", router, k=3)
    n = out["tasks"]
    assert n >= 1 and out["model"] == router.first("verify_set") and out["queued"] == n
    assert loaded.scalar("SELECT COUNT(*) FROM tasks WHERE kind='verify_set' AND forced_model IS NOT NULL") == 0
    chosen = tasks.prepare_sdg(loaded, "verify-vca", router, model="haiku", k=3)
    assert chosen["model"] == "haiku" and chosen["queued"] == n
    rows = loaded.query("SELECT forced_model, queued, status FROM tasks WHERE kind='verify_set'")
    assert len(rows) == n and {tuple(r) for r in rows} == {("haiku", 1, "pending")}


def test_the_pairwise_checks_of_the_vca_claims_are_the_verify_kind_and_wait_in_the_queue(loaded):
    """mut-queue `prepare_sdg` 21 (the kind of a pairwise pack is misspelt): one `verify` task per claim and passage,
    named as such, and every one of them waiting in the queue."""
    from enlens_claims import routing, tasks

    _split(loaded)
    out = tasks.prepare_sdg(loaded, "verify-vca", routing.Router(route="claude_code"), k=3, pairwise=True)
    assert out["kind"] == "verify" and out["tasks"] >= 1
    pairs = _queued(loaded, "kind='verify' AND json_extract(payload_json, '$.subject_kind')='vca_claim'")
    assert len(pairs) == out["tasks"] == out["queued"]
    assert loaded.scalar("SELECT COUNT(*) FROM tasks WHERE kind='verify_set'") == 0
    assert loaded.scalar("SELECT COUNT(*) FROM tasks WHERE kind='verify' AND queued=1") == len(pairs)


def test_the_audit_of_the_vca_checks_takes_the_sample_the_seed_chooses(loaded):
    """mut-queue `prepare_sdg` 69 (the seed given is not passed on): the same seed audits the same checks again, and
    another seed may audit others; the sample is the one `random.Random(seed)` picks from the answered checks."""
    import random

    from enlens_claims import routing, tasks

    _pack(loaded)
    done = _queued(loaded, "kind='verify_set' AND status='done' AND task_id NOT LIKE '%:audit:%'")
    assert len(done) >= 3

    def picked(seed, sample=0.5):
        rng = random.Random(seed)
        return [t for t in done if not rng.random() > sample]

    seed = next(s for s in range(1, 500) if picked(s) and picked(s) != picked(0))
    out = tasks.prepare_sdg(loaded, "audit-vca", routing.Router(route="claude_code"), sample=0.5, seed=seed)
    assert out["model"] == "opus"
    assert _queued(loaded, "task_id LIKE '%:audit:opus'") == sorted(f"{t}:audit:opus" for t in picked(seed))
    assert out["tasks"] == len(picked(seed)) and picked(seed) != picked(0)


def test_checks_beyond_the_cited_sources_cover_every_vca_claim_with_a_source_to_read(loaded):
    """mut-queue `make_verify_vca` 27 (`--beyond-cited` finds no documents): with it, every claim is checked against
    the evidence documents of the project, also the one whose own cited paper was not provided."""
    from enlens_claims import tasks

    _split(loaded)
    plain = tasks.make_verify_vca(loaded, k=3)
    assert plain["vca_claims_without_sources"] >= 1
    beyond = tasks.make_verify_vca(loaded, k=3, beyond_cited=True)
    n_claims = loaded.scalar("SELECT COUNT(*) FROM vca_claims")
    assert beyond["vca_claims_without_sources"] == 0
    assert plain["tasks"] + beyond["tasks"] >= n_claims   # (a set already made for the same passages is not made twice)
    assert loaded.scalar("SELECT COUNT(DISTINCT json_extract(payload_json, '$.subject_id')) FROM tasks "
                         "WHERE kind='verify_set'") == n_claims
