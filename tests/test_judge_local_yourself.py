"""0.19.8: "Judge it myself" beside Start <local model>.

Found in a user test: one excerpt of a document marked Only a local AI waited for qwen3.5:9b, which needed 8.1 GB of
memory with 6.5 GB free. The panel offered only Start and Start it anyway, side by side; the person did not want to
start a model for one excerpt. Now "Judge it myself" takes the place of Start it anyway: the excerpts wait for the
person, tagged Awaiting manual review, and no model reads them.
"""
from __future__ import annotations

import json
from pathlib import Path

from helpers_mixed_corpus import use_local_model
from test_local_memory import GB, Watched, _queued_check_answered, mixed  # noqa: F401 (the fixture)

from enlens_claims import access, claimcheck
from enlens_claims.check_exports import not_read_text
from enlens_claims.gui import server
from enlens_claims.verdicts import WAITING_LOCAL


def _local_items(res: dict, doc_id: str) -> list[dict]:
    return [x for part in res["parts"] for x in part["passages"] if x["doc_id"] == doc_id]


def test_judge_it_myself_hands_the_excerpts_to_the_person(mixed, monkeypatch):
    ws, ids = mixed
    local = Watched(need=int(8.1 * GB), free=int(6.5 * GB))
    use_local_model(monkeypatch, local)
    hid = _queued_check_answered(ws)
    before = claimcheck.hypothesis_result(ws, hid)
    n = before["waiting_local"]
    assert n > 0 and before["status_text"] == WAITING_LOCAL

    assert claimcheck.judge_local_yourself(ws, hid) == n
    res = claimcheck.hypothesis_result(ws, hid)
    assert res["waiting_local"] == 0 and res["status_text"] != WAITING_LOCAL
    items = _local_items(res, ids["local"])
    assert items and all(x["read_by"] == "you" and x["waiting_for_you"] and x["by_choice"] for x in items)
    assert res["waiting_for_you"] >= len(items)
    assert not_read_text(items[0]).startswith("Not read by an AI: you chose to judge it yourself")
    # the excerpts of the other documents are not touched
    assert not any(x["by_choice"] for x in res["parts"][0]["passages"] if x["doc_id"] != ids["local"])

    # no model reads them afterwards, not even "Start it anyway"
    assert claimcheck.local_waiting(ws, [hid]) == []
    assert claimcheck.run_local_parts(ws, [hid], access.Readers(None, "", check_memory=False), retry_failed=True) == 0
    assert local.sent == []
    assert claimcheck.judge_local_yourself(ws, hid) == 0   # a second press does nothing

    # the person's judgement counts, and the excerpt keeps where it came from
    x = items[0]
    claimcheck.set_judgement(ws, x.get("claim_id") or res["parts"][0]["claim_id"], x["passage_id"], "supports")
    after = _local_items(claimcheck.hypothesis_result(ws, hid), ids["local"])[0]
    assert after["user_verdict"] == "supports" and not after["waiting_for_you"] and after["by_choice"]


def test_excerpts_no_model_may_read_are_not_by_choice(mixed, monkeypatch):
    """Without a local model, the excerpts go to the person as before: Awaiting manual review, for its own reason."""
    ws, ids = mixed
    use_local_model(monkeypatch, Watched(free=64 * GB))
    hid = _queued_check_answered(ws)
    for r in claimcheck.local_waiting(ws, [hid]):   # the local model could not be reached: to the person
        claimcheck._to_person(ws, r["task_id"])
    items = _local_items(claimcheck.hypothesis_result(ws, hid), ids["local"])
    assert items and all(x["waiting_for_you"] and not x["by_choice"] for x in items)


def _check_state(ws):
    """Everything a check's parts hold that handing one to the person could change."""
    return {"tasks": [tuple(r) for r in ws.query("SELECT task_id, status, model, attempts, queued FROM tasks WHERE kind='check' "
                                                 "ORDER BY task_id")],
            "results": [tuple(r) for r in ws.query("SELECT task_id, attempt, model, raw_json FROM results WHERE kind='check' "
                                                   "ORDER BY task_id, attempt")],
            "rows": [tuple(r) for r in ws.query("SELECT ver_id, verdict, model, prompt_version, quote, confidence, page FROM "
                                                "verifications WHERE subject_kind='user_claim' ORDER BY ver_id")]}


def test_a_part_that_is_answered_is_never_handed_to_the_person(mixed, monkeypatch):
    """mut-store `_to_person` 10/15/16: Claude's part, the local model's part (answered) and the person's own: handing any of them
    to the person, as Judge it myself or an unreachable local model does, changes no task, answer or row."""
    ws, ids = mixed
    use_local_model(monkeypatch, Watched(free=64 * GB))
    hid = _queued_check_answered(ws)
    assert claimcheck.run_local_parts(ws, [hid], access.Readers(None, ""), retry_failed=True) == 1
    before = _check_state(ws)
    parts = [r["task_id"] for r in ws.query("SELECT task_id FROM tasks WHERE kind='check'")]
    assert len(parts) == 3 and {r[2] for r in before["tasks"]} >= {"sonnet", "person"}
    assert all(r[1] == "done" for r in before["tasks"]) and before["results"]
    for tid in parts:
        claimcheck._to_person(ws, tid)
        claimcheck._to_person(ws, tid, by_choice=True)
    assert _check_state(ws) == before


def test_judge_it_myself_again_after_a_judgement_hands_the_other_excerpts_over_and_keeps_where_they_came_from(mixed, monkeypatch):
    """mut-store `_person_rows` 28 (the loop stops at the excerpt the person already judged) and 47/48/49 (the page is lost): the
    first of the local part's excerpts is judged, the person changes their mind and presses Judge it myself again: every other
    excerpt waits for them again, on its page, and the judgement stays."""
    ws, ids = mixed
    use_local_model(monkeypatch, Watched(need=int(8.1 * GB), free=int(6.5 * GB)))
    hid = _queued_check_answered(ws)
    tid = next(r["task_id"] for r in ws.query("SELECT task_id FROM tasks WHERE kind='check'") if r["task_id"].endswith(":local"))
    payload = json.loads(ws.scalar("SELECT payload_json FROM tasks WHERE task_id=?", (tid,)))
    for i, p in enumerate(payload["passages"]):
        p["page"] = 3 + i
    with ws.connect() as cx:
        cx.execute("UPDATE tasks SET payload_json=? WHERE task_id=?", (json.dumps(payload), tid))
    cid = payload["subject_id"]
    ids_in_order = [p["passage_id"] for p in payload["passages"]]
    assert len(ids_in_order) >= 3

    def rows():
        marks = ",".join("?" * len(ids_in_order))
        return {r["passage_id"]: dict(r) for r in ws.query(
            f"SELECT passage_id, model, page, user_verdict FROM verifications WHERE subject_kind='user_claim' AND "
            f"subject_id=? AND model='person' AND passage_id IN ({marks})", (cid, *ids_in_order))}

    assert claimcheck.judge_local_yourself(ws, hid) == len(ids_in_order)
    claimcheck.set_judgement(ws, cid, ids_in_order[0], "supports")
    assert claimcheck.local_again(ws, hid) == len(ids_in_order)
    assert list(rows()) == [ids_in_order[0]]          # the judged excerpt keeps its row, the others wait for the model again
    assert claimcheck.judge_local_yourself(ws, hid) == len(ids_in_order)
    got = rows()
    assert set(got) == set(ids_in_order)
    assert [got[x]["page"] for x in ids_in_order] == [3 + i for i in range(len(ids_in_order))]
    assert got[ids_in_order[0]]["user_verdict"] == "supports"
    assert not any(got[x]["user_verdict"] for x in ids_in_order[1:])


def test_the_page_offers_judge_it_myself_in_place_of_start_it_anyway():
    static = Path(server.__file__).parent / "static"
    lib = (static / "lib.js").read_text(encoding="utf-8")
    assert "short && !yourself" in lib and '"Judge it myself"' in lib
    result = (static / "views" / "result.js").read_text(encoding="utf-8")
    assert "/judge-local" in result and "Awaiting manual review" in result and "p.by_choice" in result
    assert [m for m, _rx, h in server.ROUTES if h == "post_judge_local"] == ["POST"]


def test_no_more_link_when_the_card_shows_the_whole_excerpt():
    """0.19.8: "more…"/"less" only when the folded card leaves part of the excerpt out; otherwise the ways into the
    document are under Details (a "less" that changed nothing was confusing)."""
    js = (Path(server.__file__).parent / "static" / "views" / "result.js").read_text(encoding="utf-8")
    assert "const moreText = !!folded;" in js and "    if (moreText) {" in js
    assert "!moreText && p.in_corpus ? docLinks() : null" in js


def test_the_thinking_line_stays_inside_its_side():
    # 0.19.13: the latest words on one line inside the side (the newest at the right, the older fading out on the
    # left): the line is clipped by its own box, which never grows past the side (0.19.8: it pushed the box out)
    css = (Path(server.__file__).parent / "static" / "components.css").read_text(encoding="utf-8")
    rule = css.split(".ar-tail {", 1)[1].split("}", 1)[0]
    assert "overflow: hidden" in rule and "align-self: stretch" in rule and "mask-image" in rule
    assert ".ab-side > * { max-width: 100%; }" in css and "min-width: 0; padding: 10px 14px 12px;" in css


import pytest  # noqa: E402


@pytest.mark.parametrize("main, model_after", [("answered_by_claude", None), ("none_at_all", "local"), ("person", "local")])
def test_a_local_part_the_person_gave_back_is_asked_of_the_model_of_its_round_or_of_the_local_one(mixed, monkeypatch, main, model_after):
    """mut-store `local_again` 104/106: a round that is all local (no main part, or a main part only the person judged) has no
    model to name: the local part waits again for "local"; with a main part of Claude's it waits under that model."""
    ws, _ids = mixed
    use_local_model(monkeypatch, Watched(need=int(8.1 * GB), free=int(6.5 * GB)))
    hid = _queued_check_answered(ws)
    tid = next(r["task_id"] for r in ws.query("SELECT task_id FROM tasks WHERE kind='check'") if r["task_id"].endswith(":local"))
    base = tid[:-len(":local")]
    assert claimcheck.judge_local_yourself(ws, hid) > 0
    with ws.connect() as cx:
        if main == "none_at_all":
            cx.execute("DELETE FROM tasks WHERE task_id=?", (base,))
        elif main == "person":
            cx.execute("UPDATE tasks SET model=? WHERE task_id=?", (claimcheck.PERSON, base))
    wanted = model_after or ws.scalar("SELECT model FROM tasks WHERE task_id=?", (base,))
    assert wanted and claimcheck.local_again(ws, hid) > 0
    row = ws.query("SELECT status, model, attempts, queued, claimed_by FROM tasks WHERE task_id=?", (tid,))[0]
    assert tuple(row) == ("pending", wanted, 0, 0, None)
