"""Two ways a check could end without a word: ENLENS closed before the check had chosen its excerpts ("Nothing in your documents
matched", though nobody looked), and a connection that fails while a further round is read (what was judged in it meanwhile
went out of view)."""
from __future__ import annotations

import json
import os
import subprocess
import sys

import pytest

from enlens_claims.llm import BackendError, BaselineBackend
from test_app import CLAIM, home  # noqa: F401  (fixture)
from test_hunt3_check_ends_random import AT, _more_documents
from test_hunt3_run_again import _part
from test_hunt3_stopped_checks import PARTS, ws  # noqa: F401

CHECKS = """
import json
import os
import sys

from enlens_claims import claimcheck, tasks
from enlens_claims.llm import BaselineBackend
from enlens_claims.store import Workspace

at, parts = sys.argv[2], json.loads(sys.argv[3])
n, real = 0, claimcheck.rank_passages

def wait(*a, **kw):
    print("here", flush=True)
    sys.stdin.readline()
    os._exit(9)

def rank(*a, **kw):
    global n
    n += 1
    return wait() if n == int(at[-1]) else real(*a, **kw)

if at == "the split":
    claimcheck._decompose = wait
elif at == "the words":
    claimcheck._expand = wait
else:
    claimcheck.rank_passages = rank
claimcheck.check_hypothesis(Workspace(sys.argv[1]), sys.argv[4], BaselineBackend(), "baseline", parts=parts, k=2,
                            expand=at == "the words", decompose=at == "the split")
"""


def _look(ws):  # noqa: F811
    from enlens_claims import claimcheck

    hid = ws.scalar("SELECT hyp_id FROM hypotheses")
    r, rows = claimcheck.hypothesis_result(ws, hid), claimcheck.history(ws)
    return hid, r, rows[0] if rows else None


@pytest.mark.parametrize("at, parts", [("the split", None), ("the words", None), ("search 1", None), ("search 1", PARTS),
                                       ("search 2", PARTS)])
def test_a_check_enlens_was_closed_in_before_its_excerpts_were_chosen(ws, tmp_path, at, parts):  # noqa: F811
    """While another ENLENS makes it, it is no check that ended. Killed, it is not finished, says why, and is run again whole."""
    from enlens_claims import claimcheck

    script = tmp_path / "enlens_checks.py"
    script.write_text(CHECKS)
    p = subprocess.Popen([sys.executable, str(script), str(ws.root), at, json.dumps(parts), CLAIM], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, text=True, env={**os.environ})
    try:
        assert p.stdout.readline().strip() == "here"
        hid, r, _row = _look(ws)
        assert not r["can_run_again"] and not any(x.get("ended") for x in r["parts"])
    finally:
        p.kill()
        p.wait()
        p.stdin.close()
        p.stdout.close()
    hid, r, row = _look(ws)
    assert r["can_run_again"] and r["incomplete"] and r["status"] != "no_passages"
    assert row["status"] != "no_passages" and row["ended_why"] == claimcheck.LEFT_WHY
    assert len(r["parts"]) == len(parts or [1])
    ended = [x["ended"] and x["ended"]["why"] for x in r["parts"]]
    assert ended == ([None, claimcheck.LEFT_WHY] if at == "search 2" else [claimcheck.LEFT_WHY] * len(ended))
    assert claimcheck.run_again(ws, hid, BaselineBackend(), "baseline", ) == len([x for x in ended if x])
    hid, r, row = _look(ws)
    assert not r["can_run_again"] and [x["round_status"] for x in r["parts"]] == ["done"] * len(ended)
    assert not ws.scalar("SELECT COUNT(*) FROM meta WHERE key LIKE 'reading:%'")


def test_a_check_being_made_here_is_not_taken_for_a_dead_one(ws, monkeypatch):  # noqa: F811
    from enlens_claims import claimcheck

    seen, real = [], claimcheck.rank_passages

    def rank(*a, **kw):
        monkeypatch.setattr(claimcheck, "_STARTED", "2999-01-01T00:00:00+00:00")
        _hid, r, _row = _look(ws)
        seen.append((r["can_run_again"], r["parts"][0].get("ended")))
        return real(*a, **kw)

    monkeypatch.setattr(claimcheck, "rank_passages", rank)
    claimcheck.check_hypothesis(ws, CLAIM, BaselineBackend(), "baseline", k=2, expand=False)
    assert seen == [(False, None)]


def test_a_check_that_matched_nothing_still_says_so(ws, monkeypatch):  # noqa: F811
    from enlens_claims import claimcheck

    monkeypatch.setattr(claimcheck, "_STARTED", "2999-01-01T00:00:00+00:00")
    claimcheck.check_hypothesis(ws, "Zebras xylophone quizzically.", BaselineBackend(), "baseline", expand=False)
    _hid, r, row = _look(ws)
    assert row["status"] == "no_passages" and not r["can_run_again"]


@pytest.mark.parametrize("how", ["no connection", "stopped"])
def test_what_was_judged_while_a_further_round_was_read_stays_when_it_fails(ws, monkeypatch, tmp_path, how):  # noqa: F811
    """The person judges an excerpt that is theirs to judge, and a colleague's judgement comes for one the AI is to read."""
    from enlens_claims import access, claimcheck, people, tasks

    _more_documents(ws, tmp_path)
    hid = claimcheck.check_hypothesis(ws, CLAIM, BaselineBackend(), "baseline", k=2, per_doc=1, expand=False)
    first = {p["passage_id"] for p in _part(ws, hid)["passages"]}
    docs = [d for (d,) in ws.query("SELECT doc_id FROM documents WHERE title LIKE 'report%' OR path LIKE '%report%' ORDER BY doc_id")]
    access.set_documents(ws, docs[:2], "none")
    judged = {}

    def lost(w, tid, *a, **kw):
        def of(t):
            return [p["passage_id"] for p in json.loads(w.scalar("SELECT payload_json FROM tasks WHERE task_id=?", (t,)))["passages"]]

        judged["mine"], judged["theirs"] = of(tid + ":person")[0], of(tid)[0]
        claimcheck.set_judgement(w, hid, judged["mine"], "refutes", "mine")
        with w.connect() as cx:
            cx.execute("INSERT INTO judgements(claim_id, passage_id, person_id, verdict, note, at) VALUES (?, ?, 'colleague', "
                       "'supports', 'theirs', ?)", (hid, judged["theirs"], AT))
            people.refresh(cx, [hid])
        raise BackendError("no connection") if how == "no connection" else KeyboardInterrupt

    with monkeypatch.context() as m:
        m.setattr(tasks, "run_one", lost)
        with pytest.raises((BackendError, KeyboardInterrupt)):
            claimcheck.continue_check(ws, hid, BaselineBackend(), "baseline", k=12)
    part = _part(ws, hid)
    shown = {p["passage_id"]: p for p in part["passages"]}
    assert first < set(shown)
    for who, verdict in (("mine", "refutes"), ("theirs", "supports")):
        assert (shown[judged[who]]["user_verdict"], shown[judged[who]]["counted"]) == (verdict, True), who
    assert part["round_status"] == "done" and not part["ended"]
    # what nobody judged is to read again
    assert claimcheck.continue_check(ws, hid, BaselineBackend(), "baseline", k=12)["ok"]
    got = [p["passage_id"] for p in _part(ws, hid)["passages"]]
    assert len(got) == len(set(got)) and len(got) > len(shown)
