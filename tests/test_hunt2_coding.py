"""Hunt, phase 2, family 3 (a researcher codes documents with a codebook): what `tests/test_coding_journey.py` found, as
plain tests.

Each finding is a small direct test of the fault, through the routes a person takes (the journey's own plumbing builds the
project, the server and the stand-in labeller), then, where the machine printed a short program, the program as it was
pasted. Every one is `xfail(strict=True)`: it fails today, and the day the product is fixed it passes, so pytest says so
(strict) and the machine's exemption of the same name (`KNOWN` in tests/test_coding_journey.py) is removed with the mark.

    FOUND-C1  a label on a passage later left out still counts (Profile page, document page, Excel, connector); the .qdpx
              does not place it. reading.md: "Leave out: searches, codes, themes and checks will not read this block".
    FOUND-C2  an AI label the person agreed with is gone after the code is reworded and *Label them again* when the AI no
              longer gives it. explore.md, Codes, step 3: "Your labels always count".
    FOUND-C3  a keyword label the person agreed with is gone when the keyword pass runs again and no longer finds it, and
              with it a removed code's agreed keyword labels (*Bring it back* cannot bring them back). Same line.
    FOUND?-C4 merging A into B loses a passage where A's keyword label counted and B has a keyword row that does not
              count (a candidate below the strictness). codebooks.md, What happens to labels: "labels are moved, never
              made or deleted"; the line on a merge names only an accepted label (that one is kept: see the control test).
    FOUND-C5  restoring the codebook from before a merge does not give back the labels that an earlier merge had put in the
              merged code (a chain of two merges): codebooks.md, "A merge can be undone by restoring the codebook from before".

And the designer's open question: a person's *reject* of a keyword label does not stop the AI's label of the same code on
that passage from counting (`test_a_rejected_keyword_label_is_not_the_ais`: a test of what is, not a finding).
"""
from __future__ import annotations

import pytest

import test_coding_journey as tcj
from test_coding_journey import CB, LEAVE_DOC, CodingJourney, _coding_clean_up  # noqa: F401  (autouse: puts a machine away)


@pytest.fixture
def machine(monkeypatch):
    """The journey's project (six documents, the codebook `cb`, the first keyword pass), with the exemptions off."""
    monkeypatch.setattr(tcj, "EXEMPT", False)
    state = CodingJourney()
    state.team()
    yield state
    state.teardown()


def _item(v, code, pid, cls=None):
    return next((i for i in v["items"] if i["code"] == code and i["passage_id"] == pid and (cls is None or i["cls"] == cls)), None)


def _doc(state, index):
    return state.doc_ids_all[index]


# --- FOUND-C1 -------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("kind", ["own label", "keyword label"])
@pytest.mark.xfail(strict=True, reason="FOUND-C1: a label on a passage later left out still counts on the Profile and document pages")
def test_a_label_on_a_block_left_out_counts_nowhere(machine, kind):
    """FOUND-C1. A person labels a passage (or the keyword pass did), then leaves its block out (*Leave out*, the reading
    view). The manual: searches, codes, themes and checks will not read a block left out. The Profile page and the document
    page still count the label; the .qdpx (which drops the block's text) cannot place it."""
    state = machine
    doc = _doc(state, LEAVE_DOC)
    pid = f"{doc}:0001"
    if kind == "own label":
        state.call("POST", state.pq() + "/labels", {"framework": CB, "passage_id": pid, "code": "Beta"})
        code = "Beta"
    else:
        code = "Alpha"          # (the keyword pass gave it: the passage holds the codes' words)
    assert _item(state.read_views(), code, pid), "set-up: the label should count before the block is left out"
    state.call("PUT", state.pq() + f"/documents/{doc}/blocks/3", {"included": False})
    v = state.read_views()
    assert pid in v["leftout"]
    counted = _item(v, code, pid)
    placed = [s for s in v["q"]["selections"] if s["doc"] == doc and s["code"] == code]
    assert counted is None, f"the document page counts {code} on a passage whose block is left out (the .qdpx places {len(placed)})"


@pytest.mark.xfail(strict=True, reason="FOUND-C1: a label on a passage later left out still counts on the Profile and document pages")
def test_the_program_that_found_c1(monkeypatch):
    """The program the machine printed (a label on the block, the block left out, every view), as it was pasted."""
    monkeypatch.setattr(tcj, "_OFF", {"C1"})      # (the others stay: it is this finding's exemption that is off)
    state = CodingJourney()
    state.team()
    state.inv_views()
    state.macro(a=0, b=0, flag=False, kind_i=4, via='job')
    state.inv_views()
    state.teardown()


# --- FOUND-C2 -------------------------------------------------------------------------------------------------------------
@pytest.mark.xfail(strict=True, reason="FOUND-C2: an AI label the person agreed with is gone after a reword and Label them again")
def test_an_ai_label_the_person_agreed_with_survives_label_them_again(machine):
    """FOUND-C2. The AI labels a document; the person agrees with its label of Alpha on a passage; they reword Alpha (its
    definition now points at other words) and press *Label them again*: the AI no longer gives Alpha there, and the label
    the person agreed with is deleted. The manual (explore.md): your labels always count; (codebooks.md) a reworded code's
    labels "stay as they are"."""
    state = machine
    doc = _doc(state, 2)                      # Welding school notes: its third passage holds Alpha's words only
    pid = f"{doc}:0002"
    state._label_job([doc])
    it = _item(state.read_views(), "Alpha", pid, "model")
    assert it, "set-up: the AI gives Alpha on this passage"
    state.decide_label(it, "accept")
    assert state.reworded(state.code_state(), 0, True)[1]["code"] == "Alpha"
    state._reword(0, True)                    # the definition's first word now names another marker
    state._relabel(0)                         # Label them again
    got = _item(state.read_views(), "Alpha", pid)
    assert got is not None and got["decision"] == "accept", "the label the person agreed with does not count after Label them again"


@pytest.mark.xfail(strict=True, reason="FOUND-C2: an AI label the person agreed with is gone after a reword and Label them again")
def test_the_program_that_found_c2(monkeypatch):
    monkeypatch.setattr(tcj, "_OFF", {"C2"})      # (the others stay: it is this finding's exemption that is off)
    state = CodingJourney()
    state.team()
    state.inv_views()
    state.macro(a=0, b=0, flag=False, kind_i=3, via='job')
    state.inv_views()
    state.teardown()


@pytest.mark.xfail(strict=True, reason="FOUND-C2: the agreement with a deleted label attaches to the label that later takes its id")
def test_an_orphaned_agreement_does_not_override_a_rejection_after_a_merge(machine):
    """FOUND-C2, second symptom. The AI gives Alpha and Beta on a passage; the person rejects Alpha's label and agrees with
    Beta's. Beta is reworded and *Label them again* deletes Beta's label (C2) but not the person's agreement, which stays on
    its id. Alpha is then merged into Beta: Alpha's rejected label moves to that id and the old agreement counts for it, so
    a label the person rejected counts, agreed with, under Beta."""
    state = machine
    doc = _doc(state, 0)
    pid = f"{doc}:0000"
    state._label_job([doc])
    v = state.read_views()
    alpha, beta = _item(v, "Alpha", pid, "model"), _item(v, "Beta", pid, "model")
    assert alpha and beta, "set-up: the AI gives both codes here"
    state.decide_label(alpha, "reject")
    state.decide_label(beta, "accept")
    codes = [c["code"] for c in state.code_state()["codes"]]
    state._reword(codes.index("Beta"), True)
    state._relabel(codes.index("Beta"))
    ed = state.code_state()
    a = next(c for c in ed["codes"] if c["code"] == "Alpha")
    b = next(c for c in ed["codes"] if c["code"] == "Beta")
    state.put_codebook(ed, [c for c in ed["codes"] if c["uid"] != a["uid"]], merges=[{"from": a["uid"], "into": b["uid"]}])
    got = _item(state.read_views(), "Beta", pid)
    assert got is None, f"the label the person rejected counts under Beta, {got['decision']!r}"


# --- FOUND-C3 -------------------------------------------------------------------------------------------------------------
def _words_that_match_nothing(state, code_i: int):
    ed = state.code_state()
    codes = [dict(c) for c in ed["codes"]]
    codes[code_i]["description"] = "zebra quartz walnut"
    codes[code_i]["keywords"] = []
    state.put_codebook(ed, codes)


@pytest.mark.xfail(strict=True, reason="FOUND-C3: a keyword label the person agreed with is gone when the keyword pass runs again")
def test_a_keyword_label_the_person_agreed_with_survives_the_next_keyword_pass(machine):
    """FOUND-C3. A person agrees with the keyword pass's label of Delta on a passage. They then change Delta's words and
    run the keyword pass again: it no longer finds Delta there, and deletes the label with the person's agreement. The
    manual (explore.md): a keyword label you agreed with stays; your labels always count."""
    state = machine
    pid = f"{_doc(state, 3)}:0000"            # Customs duty memo: the first passage holds Delta's words
    it = _item(state.read_views(), "Delta", pid, "keyword")
    assert it and it["provisional"], "set-up: the keyword pass gives Delta here"
    state.decide_label(it, "accept")
    _words_that_match_nothing(state, 3)
    r = state.call("POST", state.pq() + "/profile/keywords", {"framework": CB})
    state.finish(r["job"]["id"])
    got = _item(state.read_views(), "Delta", pid)
    assert got is not None and got["decision"] == "accept", "the keyword label the person agreed with is gone after the pass"


@pytest.mark.xfail(strict=True, reason="FOUND-C3: Bring it back cannot restore a removed code's agreed keyword labels after a keyword pass")
def test_bring_it_back_restores_an_agreed_keyword_label(machine):
    """FOUND-C3, the other half. The person agrees with a keyword label of Delta, removes Delta, the keyword pass runs
    (Delta is not in the codebook, so the pass deletes its keyword rows, the agreed one too), and *Bring it back* finds
    only the labels that were not keyword labels: the manual says a removed code's labels wait and come back."""
    state = machine
    pid = f"{_doc(state, 3)}:0000"
    it = _item(state.read_views(), "Delta", pid, "keyword")
    assert it, "set-up"
    state.decide_label(it, "accept")
    assert state._remove(3) is not None
    assert "Delta" in [r["code"] for r in state.code_state()["removed"]], "set-up: its labels wait under Removed codes"
    r = state.call("POST", state.pq() + "/profile/keywords", {"framework": CB})
    state.finish(r["job"]["id"])
    waiting = [r["code"] for r in state.code_state()["removed"]]
    assert "Delta" in waiting, f"Removed codes lists {waiting}: Delta, whose agreed label should wait there, is gone from it"
    state._bring(0)
    got = _item(state.read_views(), "Delta", pid)
    assert got is not None and got["decision"] == "accept", "Delta came back without the keyword label the person agreed with"


@pytest.mark.xfail(strict=True, reason="FOUND-C3: Bring it back cannot restore a removed code's agreed keyword labels after a keyword pass")
def test_the_program_that_found_c3(monkeypatch):
    monkeypatch.setattr(tcj, "_OFF", {"C3"})      # (the others stay: it is this finding's exemption that is off)
    state = CodingJourney()
    state.team()
    state.inv_views()
    state.macro(a=0, b=0, flag=True, kind_i=2, via='job')
    state.inv_views()
    state.teardown()


# --- FOUND?-C4 ------------------------------------------------------------------------------------------------------------
def _merge_gamma_into_alpha(state, decide: bool):
    """Harbour logbook, second passage: Gamma's words stand there (its keyword label counts), and a few of Alpha's (a keyword
    candidate below the strictness: a row that does not count). The person merges Gamma into Alpha."""
    pid = f"{_doc(state, 0)}:0001"
    v = state.read_views()
    assert _item(v, "Gamma", pid, "keyword") and not _item(v, "Alpha", pid), "set-up: Gamma counts here and Alpha does not"
    assert state.sql("SELECT confidence FROM labels WHERE framework=? AND code='Alpha' AND passage_id=?", (CB, pid))[0][0] < 0.6
    if decide:
        state.decide_label(_item(v, "Gamma", pid, "keyword"), "accept")
    ed = state.code_state()
    gamma = next(c for c in ed["codes"] if c["code"] == "Gamma")
    alpha = next(c for c in ed["codes"] if c["code"] == "Alpha")
    state.put_codebook(ed, [c for c in ed["codes"] if c["uid"] != gamma["uid"]],
                       merges=[{"from": gamma["uid"], "into": alpha["uid"]}])
    return pid, state.read_views()


@pytest.mark.xfail(strict=True, reason="FOUND?-C4: merging A into B loses a passage where A's keyword label counted and B's did not")
def test_a_merge_keeps_a_passage_where_the_keyword_label_of_the_merged_code_counted(machine):
    """FOUND?-C4. Gamma's keyword label counts on a passage; Alpha has a keyword row there below the strictness (it does not
    count). Merging Gamma into Alpha moves labels, never makes or deletes them (codebooks.md), but the passage counts
    under no code afterwards: Gamma's label stays under Gamma (a code that is gone), because a row of Alpha's stands there.
    The designer formed it by setting a confidence with SQL: a person's route forms it, with nothing but the keyword pass
    (any two codes whose words overlap on a passage)."""
    pid, v = _merge_gamma_into_alpha(machine, decide=False)
    assert _item(v, "Alpha", pid), "the passage counted under Gamma, and counts under no code once Gamma is merged into Alpha"


def test_a_merge_keeps_a_passage_the_person_agreed_with(machine):
    """The control of FOUND?-C4 (passes): when the person agreed with Gamma's label, their acceptance goes with the merge
    (codebooks.md), so the passage keeps the code."""
    pid, v = _merge_gamma_into_alpha(machine, decide=True)
    got = _item(v, "Alpha", pid)
    assert got is not None and got["decision"] == "accept", got


@pytest.mark.xfail(strict=True, reason="FOUND?-C4: merging A into B loses a passage where A's keyword label counted and B's did not")
def test_the_program_that_found_c4(monkeypatch):
    monkeypatch.setattr(tcj, "_OFF", {"C4"})      # (the others stay: it is this finding's exemption that is off)
    state = CodingJourney()
    state.team()
    state.inv_views()
    state.merge(a_i=2, b_i=0)
    state.inv_views()
    state.teardown()


# --- FOUND-C5 -------------------------------------------------------------------------------------------------------------
def _merge_by_name(state, a: str, b: str):
    ed = state.code_state()
    ca = next(c for c in ed["codes"] if c["code"] == a)
    cb_ = next(c for c in ed["codes"] if c["code"] == b)
    state.put_codebook(ed, [c for c in ed["codes"] if c["uid"] != ca["uid"]], merges=[{"from": ca["uid"], "into": cb_["uid"]}])


@pytest.mark.xfail(strict=True, reason="FOUND-C5: restoring from before a merge does not give back the labels an earlier merge had put in the code")
def test_a_chain_of_merges_is_undone_one_step_at_a_time(machine):
    """FOUND-C5. Alpha is merged into Echo (Echo now counts Alpha's passages), then Echo into Beta. The person restores the
    codebook from before the second merge (codebooks.md: a merge can be undone by restoring the codebook from before): Echo
    is back, but the passages that came into Echo from Alpha stay under Beta, because a label keeps only the first code it
    was merged from (`labels.merged_from` is Alpha, and the second merge's undo looks for labels merged from Echo)."""
    state = machine
    _merge_by_name(state, "Alpha", "Echo")
    before = sorted((i["title"], i["code"], i["passage_id"]) for i in state.read_views()["items"])
    assert any(code == "Echo" for _t, code, _p in before)
    _merge_by_name(state, "Echo", "Beta")
    newest = state.get("/history/codebook/" + CB)["versions"][0]["version_id"]
    state.call("POST", state.pq() + f"/history/codebook/{CB}/{newest}/restore", {})
    after = sorted((i["title"], i["code"], i["passage_id"]) for i in state.read_views()["items"])
    assert after == before, f"restoring from before the second merge moved labels: only before {[x for x in before if x not in after][:4]}, only after {[x for x in after if x not in before][:4]}"


@pytest.mark.xfail(strict=True, reason="FOUND-C5: restoring from before a merge does not give back the labels an earlier merge had put in the code")
def test_the_program_that_found_c5(monkeypatch):
    monkeypatch.setattr(tcj, "_OFF", {"C5"})      # (the others stay: it is this finding's exemption that is off)
    state = CodingJourney()
    state.team()
    state.inv_views()
    state.merge(a_i=0, b_i=3)
    state.inv_views()
    state.macro(a=3, b=0, flag=True, kind_i=1, via='job')
    state.inv_views()
    state.teardown()


# --- the designer's open question -----------------------------------------------------------------------------------------
def test_a_rejected_keyword_label_is_not_the_ais(machine):
    """The open question (not a finding): the person rejects the keyword pass's label of a code on a passage, and the AI,
    reading the passage, gives the same code: it counts. A decision belongs to one label (the keyword pass's), not to the
    passage and code, so the AI's own label of the code is a new label the person judges for themselves (the document page
    shows it with *Agree*, *Change* and *Reject*, and rejecting it keeps it away: ids are stable).

    What the manual says (explore.md, Codes, step 3): "Agree, change how it applies, reject (with *Undo*), or add a code of
    your own." It names a decision on a label and nowhere says that a rejection holds a code off a passage; (codebooks.md)
    labels follow a rename or merge as the same label. So this is intended as built, and this test says what is."""
    state = machine
    pid = f"{_doc(state, 0)}:0004"            # Harbour logbook, last passage: Beta's words without the marker (AI will not give it)
    state_pid = f"{_doc(state, 1)}:0000"      # Ferry timetable review, first passage: Beta full (the AI gives it)
    v = state.read_views()
    kw = _item(v, "Beta", state_pid, "keyword")
    assert kw and kw["provisional"], "set-up: the keyword pass's label of Beta counts here"
    state.decide_label(kw, "reject")
    assert _item(state.read_views(), "Beta", state_pid) is None, "a rejected keyword label does not count"
    state._label_job([_doc(state, 1)])
    ai = _item(state.read_views(), "Beta", state_pid)
    assert ai is not None and ai["cls"] == "model", "the AI's label of the same code counts, though the keyword label was rejected"
    state.decide_label(ai, "reject")
    assert _item(state.read_views(), "Beta", state_pid) is None, "rejecting the AI's label keeps the code off the passage"
    assert pid  # (the other passage is only named for the reader)
