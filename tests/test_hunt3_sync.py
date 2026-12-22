"""How two copies of a project come together: judgements on a version that goes, instructions that are empty or no JSON,
numbers that are not taken, whose each version of a check or a set of themes is, and when one takes another's place."""
from __future__ import annotations

import pytest
from test_hunt1_merge import abc  # noqa: F401  (fixture)
from test_hunt2_sync import _copy_of, _excerpt, _note, _shared_check

EARLY, LATE = "2026-01-01T00:00:00+00:00", "2026-01-02T00:00:00+00:00"


# ---- a judgement on a version that goes -----------------------------------------------------------------------------------
@pytest.mark.parametrize("on_the_check, on_the_copy, stays", [
    # (verdict, time, came through Ben): the row of the check, the row of the copy beside it, the verdict that stays
    (("supports", EARLY, False), ("refutes", LATE, True), "supports"),       # Carol's own word over a later relayed one
    (("supports", LATE, True), ("refutes", EARLY, False), "refutes"),
    (("supports", EARLY, True), ("refutes", LATE, True), "refutes"),         # both relayed: the later one
    (("refutes", EARLY, False), ("supports", EARLY, False), "supports"),     # the same time: what they say decides,
    (("supports", EARLY, False), ("refutes", EARLY, False), "supports"),     # whichever version has which
    (("supports", EARLY, False), (None, EARLY, False), None),                # the same time: a take-back
])
def test_of_two_judgements_of_one_person_the_same_one_stays_when_a_version_goes(abc, on_the_check, on_the_copy, stays):  # noqa: F811
    """Anna keeps Ben's version beside hers, with a judgement of Carol's on each. She words hers as his, and the copy goes."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    _note(anna, hid, "a1")
    _note(ben, hid, "b1")
    anna.bring_in(ben.send())
    with anna, anna.ws.connect() as cx:
        for version, (verdict, at, relayed) in ((hid, on_the_check), (_copy_of(anna, "b1"), on_the_copy)):
            cid, pg = _excerpt(anna, version)
            cx.execute("INSERT INTO judgements(claim_id, passage_id, person_id, verdict, at) VALUES (?,?,?,?,?)",
                       (cid, pg, carol.id, verdict, at))
            if relayed:
                cx.execute("INSERT INTO sync_via(kind, key, author, via, at) VALUES ('judgement', ?, ?, ?, ?)",
                           (f"{cid}|{pg}|{carol.id}", carol.id, ben.id, at))
    _note(anna, hid, "b1")
    anna.bring_in(ben.send())
    with anna:
        got = [tuple(r) for r in anna.ws.query("SELECT u.hyp_id, j.verdict FROM judgements j JOIN user_claims u ON "
                                               "u.claim_id=j.claim_id WHERE j.person_id=?", (carol.id,))]
        assert got == [(hid, stays)]
        via = anna.ws.scalar("SELECT COUNT(*) FROM sync_via WHERE kind='judgement'")
    assert via == next(r for v, _at, r in (on_the_check, on_the_copy) if v == stays)
