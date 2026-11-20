"""Hunt, phase 2, family 2 (sync and merge): what `tests/test_sync_journey.py` found, as plain tests.

Each finding is a small direct test of the fault, then (when the machine printed one) the program it printed, pasted
as it was. All nine are fixed, so every test passes; the machine no longer leaves out any of them (one rule of its
property, `KEPT_APART`, stays: a code one copy removed and another reworded may differ between two copies).
"""
from __future__ import annotations

import pytest

from enlens_claims import claimcheck, codebooks, frameworks, sharing
from enlens_claims.llm import BaselineBackend
from owner_helpers import TEXTS
from test_hunt1_merge import _first_doc, abc  # noqa: F401  (fixture)
from test_hunt15_concepts import _merge
from test_sync_journey import _sync_clean_up  # noqa: F401  (autouse: puts a machine away after a program that failed halfway)

CLAIM = "Seawater desalination adds little to the cost of hydrogen."


def _notes_of(p, hid: str) -> dict[str, str]:
    """Every check of the copy that is `hid` or a clash copy of it, with its note."""
    with p:
        rows = p.ws._conn().execute("SELECT hyp_id, note FROM hypotheses").fetchall()
    return {r[0]: r[1] for r in rows}


def _shared_check(anna, ben, carol) -> str:
    with anna:
        hid = claimcheck.check_hypothesis(anna.ws, CLAIM, BaselineBackend(), "baseline", k=3)
        sharing.share(anna.ws, [{"kind": "check", "key": hid}])
    for r in (ben, carol):
        r.bring_in(anna.send())
    return hid


def _note(p, hid, text):
    with p:
        claimcheck.set_note(p.ws, hid, text)


@pytest.mark.parametrize("anna_first", [True, False])
def test_a_third_copy_holds_a_colleagues_newer_version_once(abc, anna_first):
    """FOUND-S1. Anna makes and shares a check; Ben and Carol hold it. Anna notes a1 and sends to Ben; Ben notes b1 and
    sends back (Anna keeps a1, her own, with b1 beside it). Anna's file and Ben's then reach Carol, in either order: b1 is
    the newer version of a check that is not hers, so she holds b1, once (the manual: a newer version replaces the older
    one), never b1 twice. Where she had held a1 before, it is in her History."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    _note(anna, hid, "a1")
    ben.bring_in(anna.send())
    _note(ben, hid, "b1")
    anna.bring_in(ben.send())
    assert sorted(_notes_of(anna, hid).values()) == ["a1", "b1"]
    with anna:
        assert anna.ws.scalar("SELECT note FROM hypotheses WHERE hyp_id=?", (hid,)) == "a1"
    fa, fb = anna.send(), ben.send()
    for f in ((fa, fb) if anna_first else (fb, fa)):
        carol.bring_in(f)
    assert _notes_of(carol, hid) == {hid: "b1"}, _notes_of(carol, hid)
    for f in (fa, fb, fa):                                # and the files again change nothing
        rep = carol.bring_in(f)
        assert not rep["checks"]["clash"] and not rep["checks"]["updated"], rep["checks"]
    assert _notes_of(carol, hid) == {hid: "b1"}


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


def test_a_judgement_taken_back_is_counted_once(abc):
    """FOUND-S4 (the machine's report): the same file that holds a judgement its author took back, brought in again, says
    "1 judgement came in" every time though nothing changes."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    with anna:
        cid = anna.ws.scalar("SELECT claim_id FROM user_claims WHERE hyp_id=?", (hid,))
        pg = anna.ws.scalar("SELECT passage_id FROM verifications WHERE subject_id=?", (cid,))
        claimcheck.set_judgement(anna.ws, cid, pg, "refutes", note="n1")
    assert ben.bring_in(anna.send())["judgements"] == 1
    with anna:
        claimcheck.set_judgement(anna.ws, cid, pg, None)
    f = anna.send()
    assert ben.bring_in(f)["judgements"] == 1          # the take-back comes in
    rep = ben.bring_in(f)
    assert rep["judgements"] == 0, rep["lines"]        # and the same file again brings nothing


def test_a_file_between_the_first_and_the_last_taken_again_changes_nothing(abc):
    """FOUND-S3, S7 (an in-between version). Ben sets b1, b2, b3; Anna (the maker) takes his three files, then the second
    again: his version beside hers stays b3, no second copy, no clash in the report."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    files = []
    for text in ("b1", "b2", "b3"):
        _note(ben, hid, text)
        files.append(ben.send())
        anna.bring_in(files[-1])
    assert sorted(v for v in _notes_of(anna, hid).values() if v) == ["b3"]
    for f in (files[1], files[0], files[1]):
        rep = anna.bring_in(f)
        assert not rep["checks"]["clash"] and not rep["checks"]["updated"], rep["checks"]
        assert sorted(v for v in _notes_of(anna, hid).values() if v) == ["b3"], _notes_of(anna, hid)


@pytest.mark.parametrize("anna_first", [True, False])
def test_a_third_copy_holds_one_version_of_each_colleague(abc, anna_first):
    """FOUND-S8. Carol and Ben each change Anna's check (c1, b1); Carol takes Ben's (b1 beside hers). Anna sets a1 and Ben,
    who kept his own, sets b2 and sends it to Anna (who keeps it beside hers). Carol then takes Anna's file and Ben's, in
    either order: she holds her own, Anna's and Ben's newest, not Ben's older one too."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    _note(carol, hid, "c1")
    _note(ben, hid, "b1")
    carol.bring_in(ben.send())
    _note(anna, hid, "a1")
    ben.bring_in(anna.send())
    _note(ben, hid, "b2")
    anna.bring_in(ben.send())
    assert sorted(_notes_of(anna, hid).values()) == ["a1", "b2"]
    fa, fb = anna.send(), ben.send()
    for f in ((fa, fb) if anna_first else (fb, fa)):
        carol.bring_in(f)
    assert sorted(_notes_of(carol, hid).values()) == ["a1", "b2", "c1"], _notes_of(carol, hid)
    with carol:
        assert carol.ws.scalar("SELECT note FROM hypotheses WHERE hyp_id=?", (hid,)) == "c1"   # hers is still hers


def test_a_copy_two_people_hold_is_brought_up_to_date_not_copied_again(abc):
    """FOUND-S9. Carol keeps Anna's version beside her own; Ben's later versions bring that copy up to date in Carol's
    copy, and Carol's file takes it to Anna, who then holds the same copy with older words. Carol's next file brings
    Anna's up to date: no copy of the copy."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    _note(carol, hid, "c1")
    _note(anna, hid, "a1")
    carol.bring_in(anna.send())             # Carol: c1, and a1 beside it
    ben.bring_in(anna.send())
    _note(ben, hid, "b1")
    carol.bring_in(ben.send())              # her copy of Anna's follows Ben's newer version of it
    assert sorted(_notes_of(carol, hid).values()) == ["b1", "c1"]
    anna.bring_in(carol.send())             # Anna: a1, Carol's c1 and Ben's b1 beside it
    assert sorted(_notes_of(anna, hid).values()) == ["a1", "b1", "c1"]
    _note(ben, hid, "b2")
    carol.bring_in(ben.send())
    rep = anna.bring_in(carol.send())
    got = _notes_of(anna, hid)
    assert sorted(got.values()) == ["a1", "b2", "c1"], got
    assert all(k == hid or k[len(hid) + 1:].count("-") == 0 for k in got), got      # no <id>-<mark>-<mark>
    with anna:
        copies = dict(anna.ws._conn().execute("SELECT key, of_key FROM sync_copies WHERE kind='check'").fetchall())
    assert set(copies.values()) == {hid}, copies
    assert not rep["checks"]["clash"], rep["checks"]


# ---- S5, S6, N1, N2 and rings: codebooks ------------------------------------------------------------
def _water(anna, ben, carol):
    with anna:
        codebooks.create(anna.ws, "water", "Water", "project", "csv", {"csv": "code,description\nA,aaa\nB,bbb\nC,ccc\n"})
    for r in (ben, carol):
        r.bring_in(anna.send())


def _edit(p, change):
    with p:
        st = codebooks.load(p.ws, "water")
        codes = [dict(c) for c in st["codes"]]
        change(codes)
        codebooks.save(p.ws, "water", {**st, "codes": codes})


def _describe(code, value):
    def change(codes):
        next(c for c in codes if c["code"] == code)["description"] = value
    return change


def _remove(code):
    return lambda codes: codes.remove(next(c for c in codes if c["code"] == code))


def _codes(p):
    with p:
        return {c.code: c.description for c in frameworks.get("water", p.ws).codes.values()}


def _clashes(p):
    with p:
        return [(c["theirs"]["description"], c["name"], c["removed_here"]) for c in codebooks.load(p.ws, "water")["clashes"]]


def _quiet(rep) -> bool:
    c = rep["codebooks"]
    return not (c["new"] or c["updated"] or c["clash"] or c["merged"])


def test_a_code_both_changed_stays_yours_in_both_copies(abc):
    anna, ben, carol = abc
    _water(anna, ben, carol)
    _edit(anna, _describe("A", "Anna's A"))
    _edit(ben, _describe("A", "Ben's A"))
    ben.bring_in(anna.send())
    anna.bring_in(ben.send())
    assert _codes(anna)["A"] == "Anna's A" and _clashes(anna) == [("Ben's A", "Ben", False)]
    assert _codes(ben)["A"] == "Ben's A" and _clashes(ben) == [("Anna's A", "Anna", False)]
    for _ in range(2):                                   # and the two go quiet
        assert _quiet(ben.bring_in(anna.send())) and _quiet(anna.bring_in(ben.send()))
    with ben:                                            # Keep mine holds when Anna changes another code
        codebooks.settle_clash(ben.ws, "water", codebooks.load(ben.ws, "water")["clashes"][0]["uid"], "mine")
    _edit(anna, _describe("C", "Anna's C"))
    rep = ben.bring_in(anna.send())
    assert rep["codebooks"]["merged"][0]["theirs"] == ["C"] and not rep["codebooks"]["merged"][0]["clash"]
    assert _codes(ben) == {"A": "Ben's A", "B": "bbb", "C": "Anna's C"} and not _clashes(ben)


def test_a_code_you_removed_stays_removed_when_the_colleague_who_changed_it_sends_back(abc):
    anna, ben, carol = abc
    _water(anna, ben, carol)
    _edit(anna, _remove("A"))
    _edit(ben, _describe("A", "Ben's A"))
    ben.bring_in(anna.send())
    assert _codes(ben)["A"] == "Ben's A"                  # he changed it after she removed it: it stays in his
    anna.bring_in(ben.send())
    assert "A" not in _codes(anna) and _clashes(anna) == [("Ben's A", "Ben", True)]
    assert _quiet(ben.bring_in(anna.send())) and _quiet(anna.bring_in(ben.send()))


@pytest.mark.parametrize("ben_first", [True, False])
def test_a_code_reworded_here_and_removed_by_a_colleague_stays_whoever_sends_first(abc, ben_first):
    """Carol rewords A, Anna removes it, Ben takes Anna's file and then Carol's. Carol takes Ben's and Anna's files in
    either order: her code stays as she worded it."""
    anna, ben, carol = abc
    _water(anna, ben, carol)
    _edit(carol, _describe("A", "Carol's A"))
    _edit(anna, _remove("A"))
    ben.bring_in(anna.send())
    ben.bring_in(carol.send())
    assert "A" not in _codes(ben) and _clashes(ben) == [("Carol's A", "Carol", True)]
    fa, fb = anna.send(), ben.send()
    for f in ((fb, fa) if ben_first else (fa, fb)):
        carol.bring_in(f)
    assert _codes(carol)["A"] == "Carol's A", _codes(carol)
    assert not _clashes(carol)


# ---- S6 ---------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("earlier", ["anna", "carol"])
@pytest.mark.parametrize("who_changes", ["anna", "carol"])
def test_opposite_merges_settled_in_one_copy_leave_one_code_in_the_other(abc, who_changes, earlier, monkeypatch):
    """Anna merges B into C, Carol C into B (`earlier`: whose merge is the earlier, which stands). Carol takes Anna's
    file (one merge stands, the other is undone, in her copy). Before the file goes back, one of them changes another
    code, so the two codebooks are merged code by code: both hold the same one code of the two, never neither."""
    anna, ben, carol = abc
    _water(anna, ben, carol)
    times = ("2026-11-20T10:00:01+00:00", "2026-11-20T10:00:05+00:00")
    for p, (src, dst), at in ((anna, "BC", times[earlier != "anna"]), (carol, "CB", times[earlier != "carol"])):
        monkeypatch.setattr(codebooks, "now", lambda at=at: at)
        with p:
            _merge(p.ws, "water", src, dst)
    monkeypatch.undo()
    carol.bring_in(anna.send())
    left = set(_codes(carol)) - {"A"}
    assert left == ({"C"} if earlier == "anna" else {"B"}), _codes(carol)
    _edit(anna if who_changes == "anna" else carol, _describe("A", "A, said anew"))
    anna.bring_in(carol.send())
    assert set(_codes(anna)) - {"A"} == left, _codes(anna)
    carol.bring_in(anna.send())
    assert set(_codes(carol)) - {"A"} == left, _codes(carol)
    assert _codes(anna) == _codes(carol)


def test_the_ring_of_three_merges_leaves_one_code_in_every_copy(abc, monkeypatch):
    """S6, rings: Anna merges A into B, Ben B into C, Carol C into A, each before any exchange. After the files went
    round, every copy holds the same one code of the three (the merge that closed the ring is undone), never none."""
    anna, ben, carol = abc
    with anna:
        codebooks.create(anna.ws, "ring", "Ring", "project", "csv", {"csv": "code,description\nA,aaa\nB,bbb\nC,ccc\nD,ddd\n"})
    for r in (ben, carol):
        r.bring_in(anna.send())
    for p, (src, dst), at in ((anna, "AB", "2026-11-20T10:00:01+00:00"), (ben, "BC", "2026-11-20T10:00:02+00:00"),
                              (carol, "CA", "2026-11-20T10:00:03+00:00")):
        monkeypatch.setattr(codebooks, "now", lambda at=at: at)
        with p:
            _merge(p.ws, "ring", src, dst)
    monkeypatch.undo()
    for _ in range(2):
        for s, r in ((anna, ben), (ben, carol), (carol, anna), (anna, carol), (carol, ben), (ben, anna)):
            r.bring_in(s.send())
    got = []
    for p in (anna, ben, carol):
        with p:
            got.append(sorted(frameworks.get("ring", p.ws).codes))
    assert got[0] == got[1] == got[2] and len(got[0]) == 2 and "D" in got[0], got


@pytest.mark.parametrize("carol_first", [True, False])
def test_a_code_you_removed_stays_removed_when_a_merge_of_it_is_undone(abc, carol_first, monkeypatch):
    """Ben removes B. Anna merges C into B, Carol later B into C; Anna takes Carol's file (hers stands, Carol's is
    undone). Ben takes Anna's and Carol's files in either order: B stays removed, as he removed it. Undoing Carol's
    merge gives back only what her merge took away; when Ben had taken Carol's file first, it brought back the B he had
    removed himself, so the order of the files decided."""
    anna, ben, carol = abc
    _water(anna, ben, carol)
    _edit(ben, _remove("B"))
    for p, (src, dst), at in ((anna, "CB", "2026-11-20T10:00:01+00:00"), (carol, "BC", "2026-11-20T10:00:05+00:00")):
        monkeypatch.setattr(codebooks, "now", lambda at=at: at)
        with p:
            _merge(p.ws, "water", src, dst)
    monkeypatch.undo()
    anna.bring_in(carol.send())
    assert set(_codes(anna)) == {"A", "B"}, _codes(anna)
    fa, fc = anna.send(), carol.send()
    for f in ((fc, fa) if carol_first else (fa, fc)):
        ben.bring_in(f)
    assert _codes(ben) == {"A": "aaa"}, _codes(ben)
    assert not _clashes(ben)


@pytest.mark.parametrize("carol_first", [True, False])
def test_a_code_you_removed_stays_removed_before_anyone_undid_the_merge_of_it(abc, carol_first, monkeypatch):
    """The same, but Anna sends her file before she took Carol's, so no undo is written yet: Ben, who removed B, keeps
    it removed in either order (taking Carol's file first, B came back)."""
    anna, ben, carol = abc
    _water(anna, ben, carol)
    _edit(ben, _remove("B"))
    for p, (src, dst), at in ((anna, "CB", "2026-11-20T10:00:01+00:00"), (carol, "BC", "2026-11-20T10:00:05+00:00")):
        monkeypatch.setattr(codebooks, "now", lambda at=at: at)
        with p:
            _merge(p.ws, "water", src, dst)
    monkeypatch.undo()
    fa, fc = anna.send(), carol.send()
    for f in ((fc, fa) if carol_first else (fa, fc)):
        ben.bring_in(f)
    assert _codes(ben) == {"A": "aaa"}, _codes(ben)
    assert not _clashes(ben)


@pytest.mark.parametrize("ben_took_anna", [True, False])
def test_a_colleagues_removal_reaches_you_whether_or_not_they_took_your_merge(abc, ben_took_anna, monkeypatch):
    """The other side of the same: Ben removes B and takes Carol's file (her merge of B into C), with Anna's or
    without. Anna, whose merge of C into B stands, takes Ben's file: B goes, as a code he removed and she did not change
    does. Without Anna's file in his copy, Carol's merge was taken for what took B away in his, and B stayed."""
    anna, ben, carol = abc
    _water(anna, ben, carol)
    _edit(ben, _remove("B"))
    for p, (src, dst), at in ((anna, "CB", "2026-11-20T10:00:01+00:00"), (carol, "BC", "2026-11-20T10:00:05+00:00")):
        monkeypatch.setattr(codebooks, "now", lambda at=at: at)
        with p:
            _merge(p.ws, "water", src, dst)
    monkeypatch.undo()
    anna.bring_in(carol.send())
    if ben_took_anna:
        ben.bring_in(anna.send())
    ben.bring_in(carol.send())
    anna.bring_in(ben.send())
    assert _codes(anna) == {"A": "aaa"}, _codes(anna)


def test_a_codebook_changed_right_after_it_came_in_is_merged_as_one_persons_change(abc):
    """N1: Ben takes Anna's new codebook and rewords A before he ever sends; Carol takes it and removes C. Anna, who
    reworded B meanwhile, takes both files: Ben's A comes in without a clash, and C is removed."""
    anna, ben, carol = abc
    _water(anna, ben, carol)
    _edit(ben, _describe("A", "Ben's A"))
    _edit(carol, _remove("C"))
    _edit(anna, _describe("B", "Anna's B"))
    rep = anna.bring_in(ben.send())
    assert rep["codebooks"]["merged"][0]["theirs"] == ["A"] and not rep["codebooks"]["merged"][0]["clash"]
    rep = anna.bring_in(carol.send())
    assert rep["codebooks"]["merged"][0]["removed"] == ["C"]
    assert _codes(anna) == {"A": "Ben's A", "B": "Anna's B"} and not _clashes(anna)


def test_a_codebook_brought_up_to_date_whole_keeps_the_version_it_had(abc):
    """N2: Ben rewords A; Anna, who changed nothing, takes his file: her codebook is brought up to date and the version
    she had is in History."""
    anna, ben, carol = abc
    _water(anna, ben, carol)
    _edit(ben, _describe("A", "Ben's A"))
    with anna:
        before = codebooks.load(anna.ws, "water")["versions"]
    rep = anna.bring_in(ben.send())
    assert rep["codebooks"]["updated"] == ["water"]
    with anna:
        assert codebooks.load(anna.ws, "water")["versions"] == before + 1


# ---------------------------------------------------------------------------------------------------------------------
# What the machine (tests/test_sync_journey.py) found, as the programs it printed, pasted as they were. Each passes with
# the machine's narrowing for it gone. `heavy`: a machine run takes 10 to 60 seconds.
# ---------------------------------------------------------------------------------------------------------------------


@pytest.mark.heavy
def test_found_s1_the_printed_program(monkeypatch):
    from test_sync_journey import CAPS, PROFILE_NAME, SyncJourney

    monkeypatch.setitem(CAPS, PROFILE_NAME, None)   # (the programs were found by the long profile, which has no spending cap)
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
def test_found_s2_the_printed_program(monkeypatch):
    from test_sync_journey import CAPS, PROFILE_NAME, SyncJourney

    monkeypatch.setitem(CAPS, PROFILE_NAME, None)   # (the programs were found by the long profile, which has no spending cap)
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
def test_found_s3_the_printed_program(monkeypatch):
    from test_sync_journey import CAPS, PROFILE_NAME, SyncJourney

    monkeypatch.setitem(CAPS, PROFILE_NAME, None)   # (the programs were found by the long profile, which has no spending cap)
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
def test_found_s5_the_printed_program(monkeypatch):
    from test_sync_journey import CAPS, PROFILE_NAME, SyncJourney

    monkeypatch.setitem(CAPS, PROFILE_NAME, None)   # (the programs were found by the long profile, which has no spending cap)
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
def test_found_s6_the_printed_program(monkeypatch):
    from test_sync_journey import CAPS, PROFILE_NAME, SyncJourney

    monkeypatch.setitem(CAPS, PROFILE_NAME, None)   # (the programs were found by the long profile, which has no spending cap)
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
def test_found_s7_the_printed_program(monkeypatch):
    from test_sync_journey import CAPS, PROFILE_NAME, SyncJourney

    monkeypatch.setitem(CAPS, PROFILE_NAME, None)   # (the programs were found by the long profile, which has no spending cap)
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
def test_found_s8_the_printed_program(monkeypatch):
    from test_sync_journey import CAPS, PROFILE_NAME, SyncJourney

    monkeypatch.setitem(CAPS, PROFILE_NAME, None)   # (the programs were found by the long profile, which has no spending cap)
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
def test_found_s9_the_printed_program(monkeypatch):
    from test_sync_journey import CAPS, PROFILE_NAME, SyncJourney

    monkeypatch.setitem(CAPS, PROFILE_NAME, None)   # (the programs were found by the long profile, which has no spending cap)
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
