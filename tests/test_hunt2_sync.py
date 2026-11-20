"""Hunt, phase 2, family 2 (sync and merge): what `tests/test_sync_journey.py` found, as plain tests.

Each finding is a small direct test of the fault, then (when the machine printed one) the program it printed, pasted
as it was. Every test is `xfail(strict=True)`: when the product is fixed the test passes and the mark must go.
The machine's property leaves out exactly the behaviour named by the `FOUND-S<n>` comment in test_sync_journey.py.
"""
from __future__ import annotations

import pytest

from enlens_claims import claimcheck, sharing
from enlens_claims.llm import BaselineBackend
from owner_helpers import TEXTS
from test_hunt1_merge import _first_doc, abc  # noqa: F401  (fixture)
from test_sync_journey import _sync_clean_up  # noqa: F401  (autouse: puts a machine away after a program that failed halfway)

CLAIM = "Seawater desalination adds little to the cost of hydrogen."


def _notes_of(p, hid: str) -> dict[str, str]:
    """Every check of the copy that is `hid` or a clash copy of it, with its note."""
    with p:
        rows = p.ws._conn().execute("SELECT hyp_id, note FROM hypotheses").fetchall()
    return {r[0]: r[1] for r in rows}


@pytest.mark.xfail(strict=True, reason="FOUND-S1: a third copy that takes A's and B's files holds B's note twice and loses A's")
def test_a_third_copy_keeps_the_makers_version_beside_a_colleagues(abc):
    """Anna makes and shares a check; Ben and Carol hold it. Anna notes a1 and sends to Ben; Ben notes b1 and sends back
    (Anna keeps a1, with b1 beside it, as the manual says). Anna's file and Ben's file then reach Carol: she holds a1
    and b1, never b1 twice."""
    anna, ben, carol = abc
    with anna:
        hid = claimcheck.check_hypothesis(anna.ws, CLAIM, BaselineBackend(), "baseline", k=3)
        sharing.share(anna.ws, [{"kind": "check", "key": hid}])
    for r in (ben, carol):
        r.bring_in(anna.send())
    with anna:
        claimcheck.set_note(anna.ws, hid, "a1")
    ben.bring_in(anna.send())
    with ben:
        claimcheck.set_note(ben.ws, hid, "b1")
    anna.bring_in(ben.send())
    assert sorted(_notes_of(anna, hid).values()) == ["a1", "b1"]
    carol.bring_in(anna.send())
    carol.bring_in(ben.send())
    assert sorted(_notes_of(carol, hid).values()) == ["a1", "b1"], _notes_of(carol, hid)


@pytest.mark.xfail(strict=True, reason="FOUND-S2: a rename travels with a document the receiver does not hold yet")
def test_a_rename_stays_in_the_renamers_copy_also_for_a_document_new_to_the_receiver(abc, tmp_path):
    """Manual (explore.md, Rename): a new title is in the renamer's copy only. Ben adds a document and renames it; Anna,
    who does not hold the document yet, must read the title from the file, as Ben did, not take his."""
    from enlens_claims import bibliography, ingest

    anna, ben, carol = abc
    f = tmp_path / "ben-files" / "tides.txt"
    f.parent.mkdir()
    f.write_text(TEXTS["interview"], encoding="utf-8")
    with ben:
        before = {r[0] for r in ben.ws._conn().execute("SELECT doc_id FROM documents")}
        ingest.ingest(ben.ws, [f])
        [did] = {r[0] for r in ben.ws._conn().execute("SELECT doc_id FROM documents")} - before
        read = ben.ws.scalar("SELECT title FROM documents WHERE doc_id=?", (did,))
        bibliography.set_title(ben.ws, did, "Ben's own name for it")
    anna.bring_in(ben.send())
    with anna:
        assert anna.ws.scalar("SELECT title FROM documents WHERE doc_id=?", (did,)) == read


@pytest.mark.xfail(strict=True, reason="FOUND-S3: an older file of a colleague's version, taken after the newer one, replaces it")
def test_an_older_file_of_a_colleagues_version_does_not_replace_the_newer(abc):
    """Manual (how-two-copies-come-together.md): "A newer version replaces the older one"; a file brought in twice, or an
    older one after a newer, changes nothing. Ben sets a check's note b1 and then b2; Anna (the check's maker) holds his
    version beside hers as a clash copy. His first file, taken after his second, puts b1 back over b2 and reports a clash."""
    anna, ben, carol = abc
    with anna:
        hid = claimcheck.check_hypothesis(anna.ws, CLAIM, BaselineBackend(), "baseline", k=3)
        sharing.share(anna.ws, [{"kind": "check", "key": hid}])
    for r in (ben, carol):
        r.bring_in(anna.send())
    with ben:
        claimcheck.set_note(ben.ws, hid, "b1")
    first = ben.send()
    anna.bring_in(first)
    with ben:
        claimcheck.set_note(ben.ws, hid, "b2")
    anna.bring_in(ben.send())
    assert sorted(v for v in _notes_of(anna, hid).values() if v) == ["b2"]
    rep = anna.bring_in(first)
    assert not rep["checks"]["clash"], rep["checks"]["clash"]
    assert sorted(v for v in _notes_of(anna, hid).values() if v) == ["b2"], _notes_of(anna, hid)


# ---------------------------------------------------------------------------------------------------------------------
# What the machine (tests/test_sync_journey.py) found, as the programs it printed, pasted as they were. Each is
# `xfail(strict=True)`: the machine's narrowing for that finding (`NARROW["S<n>"]`) is switched off for the test, which then
# fails at the printed step; once the product is fixed it passes and the mark, and the narrowing, must go. `heavy`: a
# machine run takes 10 to 60 seconds. Run them with `--runxfail` to see each failure.
# ---------------------------------------------------------------------------------------------------------------------


@pytest.mark.heavy
@pytest.mark.xfail(strict=True, reason="FOUND-S1: a third copy holds a colleague's version twice (and loses the maker's)")
def test_found_s1_the_printed_program(monkeypatch):
    from test_sync_journey import CAPS, NARROW, PROFILE_NAME, SyncJourney  # noqa: F401

    monkeypatch.setitem(CAPS, PROFILE_NAME, None)   # (the programs were found by the long profile, which has no spending cap)
    monkeypatch.setitem(NARROW, "S1", False)
    state = SyncJourney()
    state.team(order=[2, 1, 0], channel='folder')
    state.inv_copies()
    state.macro_more(k=3, kind_i=3, p=0, perm=[2, 1, 0], same_second=False, shift=1, third_first=True)
    state.inv_copies()
    state.macro_more(k=3, kind_i=20, p=0, perm=[1, 2, 0], same_second=True, shift=1, third_first=True)
    state.inv_copies()
    state.replay(kind_i=4, s=0, shift=2)
    state.inv_copies()
    state.macro_more(k=2, kind_i=3, p=2, perm=[2, 1, 0], same_second=True, shift=1, third_first=False)
    state.inv_copies()
    state.macro(k=3, kind_i=13, p=2, perm=[0, 1, 2], same_second=False, shift=2, third_first=True)
    state.inv_copies()
    state.remove_check(a=3, p=0)
    state.inv_copies()
    state.macro(k=2, kind_i=15, p=1, perm=[1, 2, 0], same_second=False, shift=2, third_first=True)
    state.inv_copies()
    state.macro_more(k=2, kind_i=12, p=2, perm=[1, 0, 2], same_second=False, shift=2, third_first=True)
    state.inv_copies()
    state.order(k=2, perm=[0, 2, 1], r=1)
    state.inv_copies()
    state.macro_more(k=3, kind_i=13, p=2, perm=[2, 0, 1], same_second=True, shift=2, third_first=True)
    state.inv_copies()
    state.macro(k=2, kind_i=20, p=2, perm=[2, 0, 1], same_second=True, shift=2, third_first=False)
    state.inv_copies()
    state.round_trip(a=1, shift=1)
    state.inv_copies()
    state.macro_more(k=2, kind_i=0, p=0, perm=[2, 1, 0], same_second=False, shift=2, third_first=True)
    state.inv_copies()
    state.teardown()



@pytest.mark.heavy
@pytest.mark.xfail(strict=True, reason="FOUND-S2: a document new to a copy comes with its sender's title")
def test_found_s2_the_printed_program(monkeypatch):
    from test_sync_journey import CAPS, NARROW, PROFILE_NAME, SyncJourney  # noqa: F401

    monkeypatch.setitem(CAPS, PROFILE_NAME, None)   # (the programs were found by the long profile, which has no spending cap)
    monkeypatch.setitem(NARROW, "S2", False)
    state = SyncJourney()
    state.team(channel='folder', order=[0, 1, 2])
    state.inv_copies()
    state.macro(k=2, kind_i=0, p=0, perm=[0, 1, 2], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.macro(k=2, kind_i=0, p=0, perm=[0, 1, 2], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.converge()
    state.inv_copies()
    state.macro(k=2, kind_i=0, p=0, perm=[0, 1, 2], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.macro(k=2, kind_i=0, p=0, perm=[0, 1, 2], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.remove_check(a=0, p=0)
    state.inv_copies()
    state.macro(k=2, kind_i=0, p=0, perm=[0, 1, 2], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.macro(k=2, kind_i=0, p=0, perm=[0, 1, 2], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.round(p=0, same_second=False)
    state.inv_copies()
    state.macro(k=2, kind_i=0, p=0, perm=[0, 1, 2], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.macro(k=2, kind_i=0, p=0, perm=[0, 1, 2], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.round(p=0, same_second=False)
    state.inv_copies()
    state.macro(k=2, kind_i=0, p=0, perm=[0, 1, 2], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.teardown()


@pytest.mark.heavy
@pytest.mark.xfail(strict=True, reason="FOUND-S3: an older file of a colleague puts an older version in place of a newer one")
def test_found_s3_the_printed_program(monkeypatch):
    from test_sync_journey import CAPS, NARROW, PROFILE_NAME, SyncJourney  # noqa: F401

    monkeypatch.setitem(CAPS, PROFILE_NAME, None)   # (the programs were found by the long profile, which has no spending cap)
    monkeypatch.setitem(NARROW, "S3", False)
    state = SyncJourney()
    state.team(order=[2, 0, 1], channel='space')
    state.inv_copies()
    state.macro_more(k=2, kind_i=0, p=1, perm=[2, 1, 0], same_second=True, shift=2, third_first=False)
    state.inv_copies()
    state.macro(k=2, kind_i=13, p=0, perm=[0, 2, 1], same_second=True, shift=1, third_first=False)
    state.inv_copies()
    state.macro_more(k=3, kind_i=13, p=1, perm=[0, 1, 2], same_second=False, shift=2, third_first=True)
    state.inv_copies()
    state.macro_more(k=2, kind_i=0, p=1, perm=[2, 0, 1], same_second=True, shift=1, third_first=False)
    state.inv_copies()
    state.macro(k=2, kind_i=20, p=2, perm=[2, 1, 0], same_second=True, shift=1, third_first=True)
    state.inv_copies()
    state.send_zip(cli_i=1, s=2, same_second=False, shift=1)
    state.inv_copies()
    state.macro(k=2, kind_i=0, p=2, perm=[0, 2, 1], same_second=True, shift=1, third_first=True)
    state.inv_copies()
    state.macro(k=2, kind_i=13, p=2, perm=[2, 0, 1], same_second=True, shift=2, third_first=False)
    state.inv_copies()
    state.round(p=2, same_second=False)
    state.inv_copies()
    state.macro_more(k=3, kind_i=5, p=1, perm=[2, 1, 0], same_second=False, shift=2, third_first=False)
    state.inv_copies()
    state.macro_more(k=2, kind_i=0, p=0, perm=[2, 1, 0], same_second=False, shift=2, third_first=False)
    state.inv_copies()
    state.add_document(key_i=3, p=1, same_second=True, twice=True)
    state.inv_copies()
    state.send_zip(cli_i=2, s=0, same_second=False, shift=2)
    state.inv_copies()
    state.send_zip(cli_i=3, s=1, same_second=True, shift=2)
    state.inv_copies()
    state.round_trip(a=2, shift=1)
    state.inv_copies()
    state.remove_check(a=1, p=0)
    state.inv_copies()
    state.order(k=2, perm=[2, 1, 0], r=2)
    state.inv_copies()
    state.round_trip(a=0, shift=1)
    state.inv_copies()
    state.replay(kind_i=2, s=2, shift=1)
    state.inv_copies()
    state.round(p=1, same_second=False)
    state.inv_copies()
    state.send_zip(cli_i=2, s=2, same_second=False, shift=2)
    state.inv_copies()
    state.add_document(key_i=1, p=2, same_second=True, twice=True)
    state.inv_copies()
    state.round(p=1, same_second=False)
    state.inv_copies()
    state.add_document(key_i=0, p=2, same_second=True, twice=True)
    state.inv_copies()
    state.converge()
    state.inv_copies()
    state.replay(kind_i=4, s=2, shift=2)
    state.inv_copies()
    state.add_document(key_i=3, p=0, same_second=False, twice=False)
    state.inv_copies()
    state.replay(kind_i=1, s=0, shift=2)
    state.teardown()


@pytest.mark.heavy
@pytest.mark.xfail(strict=True, reason="FOUND-S5: a code removed on one copy and reworded on another is kept or removed by the order of the files")
def test_found_s5_the_printed_program(monkeypatch):
    from test_sync_journey import CAPS, NARROW, PROFILE_NAME, SyncJourney  # noqa: F401

    monkeypatch.setitem(CAPS, PROFILE_NAME, None)   # (the programs were found by the long profile, which has no spending cap)
    monkeypatch.setitem(NARROW, "S5", False)
    state = SyncJourney()
    state.team(order=[2, 1, 0], channel='folder')
    state.inv_copies()
    state.macro(k=2, kind_i=12, p=1, perm=[0, 2, 1], same_second=False, shift=2, third_first=True)
    state.inv_copies()
    state.macro(k=3, kind_i=15, p=0, perm=[0, 1, 2], same_second=True, shift=2, third_first=True)
    state.inv_copies()
    state.replay(kind_i=1, s=0, shift=1)
    state.inv_copies()
    state.macro(k=2, kind_i=3, p=0, perm=[2, 1, 0], same_second=True, shift=2, third_first=True)
    state.inv_copies()
    state.macro(k=2, kind_i=5, p=1, perm=[0, 2, 1], same_second=True, shift=2, third_first=False)
    state.inv_copies()
    state.send_zip(cli_i=0, s=2, same_second=True, shift=2)
    state.inv_copies()
    state.macro(k=3, kind_i=13, p=2, perm=[1, 2, 0], same_second=False, shift=2, third_first=True)
    state.teardown()


@pytest.mark.heavy
@pytest.mark.xfail(strict=True, reason="FOUND-S6: opposite merges of two codes leave no code in the copy that took the files in one order")
def test_found_s6_the_printed_program(monkeypatch):
    from test_sync_journey import CAPS, NARROW, PROFILE_NAME, SyncJourney  # noqa: F401

    monkeypatch.setitem(CAPS, PROFILE_NAME, None)   # (the programs were found by the long profile, which has no spending cap)
    monkeypatch.setitem(NARROW, "S6", False)
    state = SyncJourney()
    state.team(order=[0, 1, 2], channel='space')
    state.inv_copies()
    state.macro_more(k=3, kind_i=11, p=0, perm=[1, 2, 0], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.macro_more(k=3, kind_i=15, p=0, perm=[2, 1, 0], same_second=True, shift=1, third_first=False)
    state.inv_copies()
    state.check(claim_i=0, p=1, same_second=True)
    state.inv_copies()
    state.macro(k=3, kind_i=2, p=2, perm=[0, 1, 2], same_second=True, shift=1, third_first=False)
    state.inv_copies()
    state.macro_more(k=2, kind_i=10, p=0, perm=[1, 0, 2], same_second=False, shift=2, third_first=False)
    state.teardown()


@pytest.mark.heavy
@pytest.mark.xfail(strict=True, reason="FOUND-S7: the file taken last, taken again, makes another clash copy of a check")
def test_found_s7_the_printed_program(monkeypatch):
    from test_sync_journey import CAPS, NARROW, PROFILE_NAME, SyncJourney  # noqa: F401

    monkeypatch.setitem(CAPS, PROFILE_NAME, None)   # (the programs were found by the long profile, which has no spending cap)
    monkeypatch.setitem(NARROW, "S7", False)
    state = SyncJourney()
    state.team(channel='space', order=[2, 0, 1])
    state.inv_copies()
    state.macro_more(k=3, kind_i=4, p=0, perm=[0, 1, 2], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.macro_more(k=3, kind_i=7, p=1, perm=[1, 2, 0], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.remove_check(a=6, p=1)
    state.inv_copies()
    state.macro_more(k=3, kind_i=13, p=0, perm=[2, 1, 0], same_second=True, shift=1, third_first=True)
    state.inv_copies()
    state.macro_more(k=3, kind_i=0, p=0, perm=[2, 0, 1], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.macro_more(k=3, kind_i=3, p=0, perm=[0, 2, 1], same_second=True, shift=1, third_first=False)
    state.inv_copies()
    state.macro_more(k=3, kind_i=0, p=1, perm=[2, 0, 1], same_second=False, shift=1, third_first=True)
    state.inv_copies()
    state.macro_more(k=3, kind_i=8, p=0, perm=[0, 2, 1], same_second=False, shift=2, third_first=True)
    state.inv_copies()
    state.round(p=1, same_second=True)
    state.inv_copies()
    state.macro_more(k=2, kind_i=12, p=0, perm=[0, 2, 1], same_second=True, shift=2, third_first=False)
    state.inv_copies()
    state.macro_more(k=3, kind_i=20, p=2, perm=[0, 1, 2], same_second=False, shift=2, third_first=False)
    state.inv_copies()
    state.check(claim_i=3, p=0, same_second=True)
    state.inv_copies()
    state.fault(kind_i=0, n=4, p=2)
    state.inv_copies()
    state.replay(kind_i=3, s=1, shift=2)
    state.inv_copies()
    state.fault(kind_i=0, n=2, p=2)
    state.inv_copies()
    state.add_document(key_i=2, p=2, same_second=False, twice=False)
    state.inv_copies()
    state.fault(kind_i=0, n=4, p=1)
    state.inv_copies()
    state.fault(kind_i=1, n=3, p=0)
    state.inv_copies()
    state.order(k=2, perm=[1, 2, 0], r=1)
    state.inv_copies()
    state.edit(a=4, b=4, p=0, same_second=True, verdict='supports', what='judge')
    state.inv_copies()
    state.edit(a=3, b=3, p=0, same_second=True, verdict=None, what='code_describe')
    state.inv_copies()
    state.add_document(key_i=0, p=0, same_second=False, twice=True)
    state.inv_copies()
    state.converge()
    state.inv_copies()
    state.fault(kind_i=1, n=3, p=0)
    state.inv_copies()
    state.replay(kind_i=4, s=2, shift=2)
    state.inv_copies()
    state.replay(kind_i=5, s=0, shift=1)
    state.inv_copies()
    state.edit(a=9, b=8, p=2, same_second=False, verdict=None, what='code_merge')
    state.inv_copies()
    state.check(claim_i=0, p=2, same_second=False)
    state.inv_copies()
    state.round(p=2, same_second=False)
    state.inv_copies()
    state.check(claim_i=0, p=2, same_second=False)
    state.inv_copies()
    state.edit(a=0, b=3, p=0, same_second=False, verdict='supports', what='note_edit')
    state.inv_copies()
    state.add_document(key_i=3, p=0, same_second=False, twice=False)
    state.inv_copies()
    state.add_document(key_i=1, p=0, same_second=True, twice=True)
    state.inv_copies()
    state.replay(kind_i=0, s=1, shift=2)
    state.teardown()


@pytest.mark.heavy
@pytest.mark.xfail(strict=True, reason="FOUND-S8: after an M2 history a third copy holds a colleague's older and newer version as two copies")
def test_found_s8_the_printed_program(monkeypatch):
    from test_sync_journey import CAPS, NARROW, PROFILE_NAME, SyncJourney  # noqa: F401

    monkeypatch.setitem(CAPS, PROFILE_NAME, None)   # (the programs were found by the long profile, which has no spending cap)
    monkeypatch.setitem(NARROW, "S8", False)
    state = SyncJourney()
    state.team(channel='folder', order=[1, 2, 0])
    state.inv_copies()
    state.macro(k=3, kind_i=7, p=1, perm=[1, 0, 2], same_second=False, shift=1, third_first=True)
    state.inv_copies()
    state.macro(k=3, kind_i=17, p=2, perm=[2, 0, 1], same_second=False, shift=1, third_first=True)
    state.inv_copies()
    state.edit(a=0, b=0, p=2, same_second=False, verdict='not_relevant', what='note_remove')
    state.inv_copies()
    state.macro(k=2, kind_i=4, p=1, perm=[2, 0, 1], same_second=True, shift=2, third_first=True)
    state.inv_copies()
    state.macro_more(k=3, kind_i=14, p=2, perm=[2, 0, 1], same_second=False, shift=2, third_first=False)
    state.inv_copies()
    state.check(claim_i=3, p=0, same_second=False)
    state.inv_copies()
    state.macro(k=3, kind_i=15, p=2, perm=[0, 2, 1], same_second=False, shift=2, third_first=False)
    state.inv_copies()
    state.macro_more(k=3, kind_i=2, p=1, perm=[2, 0, 1], same_second=True, shift=1, third_first=False)
    state.inv_copies()
    state.edit(a=7, b=8, p=1, same_second=True, verdict='partially_supports', what='rename')
    state.inv_copies()
    state.macro_more(k=3, kind_i=9, p=1, perm=[2, 1, 0], same_second=True, shift=2, third_first=False)
    state.inv_copies()
    state.macro_more(k=3, kind_i=10, p=0, perm=[2, 0, 1], same_second=False, shift=1, third_first=True)
    state.inv_copies()
    state.teardown()


@pytest.mark.heavy
@pytest.mark.xfail(strict=True, reason="FOUND-S9: a clash copy of a clash copy is made")
def test_found_s9_the_printed_program(monkeypatch):
    from test_sync_journey import CAPS, NARROW, PROFILE_NAME, SyncJourney  # noqa: F401

    monkeypatch.setitem(CAPS, PROFILE_NAME, None)   # (the programs were found by the long profile, which has no spending cap)
    monkeypatch.setitem(NARROW, "S9", False)
    state = SyncJourney()
    state.team(order=[1, 0, 2], channel='space')
    state.inv_copies()
    state.macro(k=3, kind_i=17, p=1, perm=[1, 2, 0], same_second=False, shift=1, third_first=True)
    state.inv_copies()
    state.macro_more(k=2, kind_i=18, p=2, perm=[1, 0, 2], same_second=True, shift=1, third_first=False)
    state.inv_copies()
    state.macro_more(k=3, kind_i=19, p=0, perm=[2, 0, 1], same_second=True, shift=1, third_first=False)
    state.inv_copies()
    state.macro(k=2, kind_i=6, p=2, perm=[1, 2, 0], same_second=True, shift=1, third_first=False)
    state.inv_copies()
    state.macro(k=3, kind_i=7, p=2, perm=[2, 0, 1], same_second=True, shift=1, third_first=True)
    state.inv_copies()
    state.macro(k=2, kind_i=18, p=1, perm=[2, 1, 0], same_second=True, shift=2, third_first=True)
    state.inv_copies()
    state.macro_more(k=3, kind_i=18, p=0, perm=[0, 1, 2], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.macro_more(k=3, kind_i=20, p=1, perm=[2, 0, 1], same_second=False, shift=2, third_first=False)
    state.inv_copies()
    state.check(claim_i=4, p=0, same_second=False)
    state.inv_copies()
    state.macro(k=2, kind_i=13, p=0, perm=[0, 2, 1], same_second=False, shift=1, third_first=True)
    state.inv_copies()
    state.replay(kind_i=2, s=0, shift=2)
    state.inv_copies()
    state.converge()
    state.inv_copies()
    state.edit(a=2, b=4, p=1, same_second=True, verdict='refutes', what='mark')
    state.inv_copies()
    state.remove_check(a=4, p=2)
    state.inv_copies()
    state.check(claim_i=4, p=0, same_second=True)
    state.inv_copies()
    state.edit(a=4, b=5, p=1, same_second=False, verdict='supports', what='code_merge')
    state.inv_copies()
    state.replay(kind_i=1, s=2, shift=1)
    state.inv_copies()
    state.round(p=0, same_second=False)
    state.inv_copies()
    state.replay(kind_i=3, s=2, shift=1)
    state.inv_copies()
    state.send_zip(cli_i=0, s=1, same_second=True, shift=2)
    state.inv_copies()
    state.edit(a=2, b=4, p=1, same_second=True, verdict='not_relevant', what='note')
    state.inv_copies()
    state.round(p=2, same_second=False)
    state.inv_copies()
    state.round(p=1, same_second=True)
    state.inv_copies()
    state.round_trip(a=2, shift=1)
    state.inv_copies()
    state.replay(kind_i=0, s=1, shift=2)
    state.inv_copies()
    state.send_zip(cli_i=2, s=0, same_second=False, shift=2)
    state.inv_copies()
    state.round_trip(a=2, shift=2)
    state.inv_copies()
    state.check(claim_i=2, p=0, same_second=False)
    state.inv_copies()
    state.round(p=1, same_second=True)
    state.inv_copies()
    state.replay(kind_i=2, s=0, shift=1)
    state.inv_copies()
    state.edit(a=4, b=1, p=2, same_second=False, verdict='refutes', what='code_remove')
    state.inv_copies()
    state.edit(a=6, b=2, p=0, same_second=False, verdict=None, what='note')
    state.inv_copies()
    state.send_zip(cli_i=3, s=0, same_second=False, shift=1)
    state.inv_copies()
    state.replay(kind_i=5, s=1, shift=1)
    state.inv_copies()
    state.round(p=2, same_second=True)
    state.inv_copies()
    state.replay(kind_i=4, s=0, shift=1)
    state.inv_copies()
    state.edit(a=9, b=8, p=2, same_second=True, verdict='not_relevant', what='note_remove')
    state.inv_copies()
    state.send_zip(cli_i=1, s=2, same_second=False, shift=1)
    state.inv_copies()
    state.teardown()
