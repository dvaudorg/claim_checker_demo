"""A stopped or failed check in a shared project: every copy shows it as it stands, and once its maker runs it again every
copy has the answers, without a second copy of the check."""
from __future__ import annotations

import pytest

from enlens_claims import claimcheck, sharing, tasks
from enlens_claims.llm import BaselineBackend
from owner_helpers import add_doc, sync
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
