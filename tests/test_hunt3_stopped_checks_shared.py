"""A stopped or failed check in a shared project: every copy shows it as it stands, and once its maker runs it again every
copy has the answers, without a second copy of the check."""
from __future__ import annotations

import pytest

from enlens_claims import claimcheck, sharing, taskqueue, tasks
from enlens_claims.llm import BaselineBackend
from owner_helpers import add_doc, sync
from enlens_claims.sync import fingerprints
from test_hunt1_merge import abc  # noqa: F401  (a fixture)
from test_sync_defects_fixed import REPORT, _rounds, trio  # noqa: F401  (a fixture)

PARTS = [{"text": "Welders were hard to find for the pipeline.", "role": None},
         {"text": "The harbour lease needed a permit.", "role": None}]


@pytest.mark.parametrize("how", ["stopped", "failed"])
def test_a_check_that_ended_early_is_the_same_in_every_copy_and_run_again_in_every_copy(trio, tmp_path, how):  # noqa: F811
    anna, ben, carol = trio
    add_doc(anna, tmp_path, "report", text=REPORT)
    sync(anna, ben, carol)
    with ben:
        with tasks.queueing():
            hid = claimcheck.queue_check(ben.ws, PARTS[0]["text"], None, k=2, expand=False, parts=PARTS)
        if how == "stopped":
            claimcheck.set_note(ben.ws, hid, "a note")   # (kept, though nothing in it was answered)
            claimcheck.stop_check(ben.ws, hid)
        else:
            h = dict(ben.ws.query("SELECT * FROM hypotheses WHERE hyp_id=?", (hid,))[0])
            for (cid,) in ben.ws.query("SELECT claim_id FROM user_claims WHERE hyp_id=?", (hid,)):
                claimcheck.step_failed(ben.ws, h, cid, RuntimeError("x"))
        with ben.ws.connect() as cx:
            cx.execute("UPDATE hypotheses SET queue='done' WHERE hyp_id=?", (hid,))
        sharing.share(ben.ws, [{"kind": "check", "key": hid}])
    _rounds((ben, anna, carol), 2)

    def seen(p):
        with p:
            assert [h for (h,) in p.ws.query("SELECT hyp_id FROM hypotheses")] == [hid], p.name
            r = claimcheck.hypothesis_result(p.ws, hid)
            return [(x["round_status"], (x["ended"] or {}).get("how"), x["model"]) for x in r["parts"]]

    assert [seen(p) for p in trio] == [[(how, how, None)] * 2] * 3
    with ben:
        assert claimcheck.run_again(ben.ws, hid, BaselineBackend(), "baseline") == 2
    assert not any(_rounds((ben, anna, carol), 3)[-1])
    assert seen(ben)[0][0] == "done" and seen(anna) == seen(ben) == seen(carol)


@pytest.fixture(params=["zip", "folder"])
def ended(request, tmp_path):
    """`ended(how)`: (Ben, who made and shared a check that ended before anything was read; Anna; Carol; the check; to
    exchange: everyone has everyone's work)."""
    folder = request.param == "folder"
    anna, ben, carol = request.getfixturevalue("trio" if folder else "abc")

    def exchange(n=1):
        for _ in range(n):
            if folder:
                _rounds((ben, anna, carol), 2)
            else:
                for a, b in ((ben, anna), (ben, carol), (anna, ben), (anna, carol), (carol, ben), (carol, anna)):
                    b.bring_in(a.send())

    def make(how):
        add_doc(anna, tmp_path, "report", text=REPORT)
        exchange()
        with ben:
            with tasks.queueing():
                hid = claimcheck.queue_check(ben.ws, PARTS[0]["text"], None, k=2, per_doc=2, expand=False)
            taskqueue.advance(ben.ws)
            if how == "stopped":
                claimcheck.set_note(ben.ws, hid, "a note")
                claimcheck.stop_check(ben.ws, hid)
            else:
                with ben.ws.connect() as cx:
                    cx.execute("UPDATE tasks SET status='failed', queued=0 WHERE kind='check'")
                taskqueue.advance(ben.ws)
            sharing.share(ben.ws, [{"kind": "check", "key": hid}])
        exchange()
        return ben, anna, carol, hid, exchange

    return make


def _shown(p, hid):
    """(the checks here, {excerpt: the judgement in force}), of a check that has no second copy."""
    with p:
        r = claimcheck.hypothesis_result(p.ws, hid)
        return p.ws.scalar("SELECT COUNT(*) FROM sync_copies WHERE kind='check'"), \
            {x["passage_id"]: x["user_verdict"] for x in r["parts"][0]["passages"]}


def _excerpts(p, hid):
    with p:
        return [x["passage_id"] for x in claimcheck.hypothesis_result(p.ws, hid)["parts"][0]["passages"]]


@pytest.mark.parametrize("how", ["stopped", "failed"])
def test_judging_an_excerpt_nobody_read_makes_no_second_copy(ended, how):
    """Anna, a colleague, judges one excerpt of Ben's check, and he another: every copy has both, on the one check, and
    once Ben runs it again they stand on the answered one."""
    ben, anna, carol, hid, exchange = ended(how)
    first, last = (ps := _excerpts(ben, hid))[0], ps[-1]
    assert first != last
    with anna:
        claimcheck.set_judgement(anna.ws, hid, first, "refutes", "not so")
    exchange()
    assert [_shown(p, hid) for p in (ben, anna, carol)] == [(0, {**dict.fromkeys(ps), first: "refutes"})] * 3
    with ben:
        claimcheck.set_judgement(ben.ws, hid, last, "supports")
    exchange(2)
    assert [_shown(p, hid) for p in (ben, anna, carol)] == [(0, {**dict.fromkeys(ps), first: "refutes", last: "supports"})] * 3
    with ben:
        assert claimcheck.run_again(ben.ws, hid, BaselineBackend(), "baseline")
    exchange(2)
    for p in (ben, anna, carol):
        copies, said = _shown(p, hid)
        assert copies == 0 and (said[first], said[last]) == ("refutes", "supports"), p.name


def test_a_judgement_taken_back_leaves_the_check_as_it_was(ended):
    ben, anna, carol, hid, exchange = ended("stopped")
    ps = _excerpts(anna, hid)
    with anna:
        claimcheck.set_judgement(anna.ws, hid, ps[0], "refutes")
    exchange()
    with anna:
        claimcheck.set_judgement(anna.ws, hid, ps[0], None)
    exchange()
    assert [_shown(p, hid) for p in (ben, anna, carol)] == [(0, dict.fromkeys(ps))] * 3


def test_a_file_of_an_older_version_brings_the_judgement_too(ended, monkeypatch):
    """Anna's ENLENS is older: it counts the row of her judgement as a change of the check. Ben's copy reads her file by
    its own rule, so his check stays one; hers may show his next version beside it (a known limit)."""
    ben, anna, _carol, hid, _exchange = ended("stopped")
    ps = _excerpts(anna, hid)
    with monkeypatch.context() as m:
        m.setattr(fingerprints, "_for_a_judgement", lambda unit: set())
        with anna:
            claimcheck.set_judgement(anna.ws, hid, ps[0], "refutes")
        f = anna.send()
    ben.bring_in(f)
    assert _shown(ben, hid) == (0, {**dict.fromkeys(ps), ps[0]: "refutes"})
