"""Hunt, phase 2, family 3 (a researcher codes documents with a codebook): what `tests/test_coding_journey.py` found, as
plain tests.

Each finding is a small direct test of the fault, through the routes a person takes (the journey's own plumbing builds the
project, the server and the stand-in labeller), then, where the machine printed a short program, the program as it was
pasted. The triage (.claude/audits/2026-11-19-phase2/coding-triage.md) judged them all real; C1, C2, C3 and C5 are fixed
(`profile.effective`, `store_labels`, `keyword_pass`, `label_plan`, `codebooks._stale_passages`, `_follow_one`), so their
tests are plain passing tests and the machine's exemptions of the same names are gone. Still `xfail(strict=True)`:

    FOUND?-C4 merging A into B loses a passage where A's keyword label counted and B has a keyword row that does not
              count (held for the owner's yes; its exemption stays in the machine). codebooks.md, What happens to labels:
              "labels are moved, never made or deleted"; a merge names only an accepted label (that one is kept: see the
              control test).
    HELD-C2b  an orphaned agreement (a colleague's, or one left from before the fix) attaches to a label merged into its id,
              and an unmerge drags it to the merged code's label (held for the owner).
    SUSPECT-C4, -C5  the triage's suspicions that the tests proved (section 7): a keyword row made again loses `merged_from`; an answer asked before a chain of merges
              lands without its `merged_from`.

The suspicions that passed or were fixed beside the pattern (`test_suspicion_…`): the unmerge's drag in the ordinary case
(not a bug), `add_label` on a passage left out (still stored: the one-line refusal broke tests/test_idle_rounds.py, which labels any passage), the Overview's count of keyword labels (now right).

And the designer's open question: a person's *reject* of a keyword label does not stop the AI's label of the same code on
that passage from counting (`test_a_rejected_keyword_label_is_not_the_ais`: a test of what is, not a finding).
"""
from __future__ import annotations

import pytest

import test_coding_journey as tcj
from test_coding_journey import CB, LEAVE_DOC, CodingJourney, _coding_clean_up  # noqa: F401  (autouse: puts a machine away)
from test_hunt1_merge import abc  # noqa: F401  (fixture: Anna's project and the copies of Ben and Carol)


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
def test_a_label_on_a_block_left_out_counts_nowhere(machine, kind):
    """FOUND-C1 (fixed). A person labels a passage (or the keyword pass did), then leaves its block out (*Leave out*, the reading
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


def test_the_program_that_found_c1(monkeypatch):
    """The program the machine printed (a label on the block, the block left out, every view), as it was pasted."""
    state = CodingJourney()
    state.team()
    state.inv_views()
    state.macro(a=0, b=0, flag=False, kind_i=4, via='job')
    state.inv_views()
    state.teardown()


# --- FOUND-C2 -------------------------------------------------------------------------------------------------------------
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


def test_the_program_that_found_c2(monkeypatch):
    state = CodingJourney()
    state.team()
    state.inv_views()
    state.macro(a=0, b=0, flag=False, kind_i=3, via='job')
    state.inv_views()
    state.teardown()


def test_a_rejected_label_merged_into_a_code_the_person_agreed_with_stays_rejected(machine):
    """FOUND-C2, second symptom (fixed with C2). The AI gives Alpha and Beta on a passage; the person rejects Alpha's label and
    agrees with Beta's. Beta is reworded and *Label them again*: the AI no longer gives Beta there, and Beta's label stays
    (the person agreed with it). Alpha is then merged into Beta: Beta counts with the person's agreement on its own quote,
    and Alpha's rejected label stays under Alpha, marked as merged, still rejected (before the fix Beta's label was deleted,
    its agreement stayed on its id, and attached to Alpha's rejected label moved there: a label rejected counted as agreed)."""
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
    assert got is not None and got["label_id"] == beta["label_id"] and got["decision"] == "accept", got
    assert got["quote"] == beta["quote"], "Beta keeps the quote of the reading the person agreed with"
    assert state.sql("SELECT code, merged_from FROM labels WHERE label_id=?", (alpha["label_id"],)) == [("Alpha", "Alpha")]
    assert state.sql("SELECT decision FROM reviews WHERE item_id=? ORDER BY review_id DESC LIMIT 1", (alpha["label_id"],)) == [("reject",)]


# --- FOUND-C3 -------------------------------------------------------------------------------------------------------------
def _words_that_match_nothing(state, code_i: int):
    ed = state.code_state()
    codes = [dict(c) for c in ed["codes"]]
    codes[code_i]["description"] = "zebra quartz walnut"
    codes[code_i]["keywords"] = []
    state.put_codebook(ed, codes)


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


def test_the_program_that_found_c3(monkeypatch):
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


def test_the_program_that_found_c5(monkeypatch):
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


# --- the fixes' further tests (coding-triage.md, section 4) ---------------------------------------------------------------
def _items(state):
    """What counts, as a sorted list: (document title, code, passage, who made it, decision)."""
    return sorted((i["title"], i["code"], i["passage_id"], i["cls"], i["decision"] or "") for i in state.read_views()["items"])


def _relabel_code(state, code: str) -> int:
    st_, r = state.call("POST", state.pq() + f"/codebooks/{CB}/relabel", {"code": code}, ok=None)
    assert st_ in (200, 409), (st_, r)
    if st_ == 200:
        state.finish(r["job"]["id"])
    return st_


def _put_description(state, code: str, description: str):
    ed = state.code_state()
    state.put_codebook(ed, [dict(c, description=description) if c["code"] == code else dict(c) for c in ed["codes"]])


def test_a_label_left_out_and_restored_counts_again_with_its_decision(machine):
    """C1: *Leave out* takes a passage's codes out of every count and touches no row; *Restore* gives them back, decisions intact."""
    state = machine
    doc = _doc(state, LEAVE_DOC)
    pid = f"{doc}:0001"
    state.call("POST", state.pq() + "/labels", {"framework": CB, "passage_id": pid, "code": "Beta"})
    state.decide_label(_item(state.read_views(), "Alpha", pid, "keyword"), "accept")
    before = _items(state)
    rows = state.sql("SELECT COUNT(*) FROM labels WHERE passage_id=?", (pid,))
    state.call("PUT", state.pq() + f"/documents/{doc}/blocks/3", {"included": False})
    assert not [i for i in _items(state) if i[2] == pid]
    assert state.sql("SELECT COUNT(*) FROM labels WHERE passage_id=?", (pid,)) == rows, "no label row is touched"
    state.call("PUT", state.pq() + f"/documents/{doc}/blocks/3", {"included": True})
    assert _items(state) == before
    assert ("Brine and lagoon report", "Alpha", pid, "keyword", "accept") in before


def test_the_earlier_wording_notice_does_not_count_a_passage_left_out(machine):
    """C1: *earlier wording: n passages* counts passages a labelling run will read (body text), never one left out."""
    state = machine
    doc = _doc(state, LEAVE_DOC)
    state._label_job([doc])
    _put_description(state, "Alpha", "berth quay notes")
    n = state.code_state()["stale"]["Alpha"]["passages"]
    state.call("PUT", state.pq() + f"/documents/{doc}/blocks/3", {"included": False})
    left = state.code_state()["stale"].get("Alpha", {"passages": 0})["passages"]
    assert left == n - 1, (n, left)


def test_label_them_again_leaves_nothing_stale_when_the_ai_no_longer_gives_an_agreed_label(machine):
    """C2: the agreed label stays, and the code no longer shows *earlier wording* for that passage: pressing the button again
    has nothing to ask."""
    state = machine
    doc = _doc(state, 2)
    pid = f"{doc}:0002"
    state._label_job([doc])
    state.decide_label(_item(state.read_views(), "Alpha", pid, "model"), "accept")
    _put_description(state, "Alpha", "steel quay cargo")          # (the marker is now the welder's: the AI gives Alpha nowhere here)
    assert _relabel_code(state, "Alpha") == 200
    ed = state.code_state()
    assert "Alpha" not in ed["stale"], ed["stale"]
    assert _relabel_code(state, "Alpha") == 409, "a second *Label them again* has no passage to ask"
    assert _item(state.read_views(), "Alpha", pid)["decision"] == "accept"


def test_label_them_again_gives_an_agreed_label_the_new_reading_and_keeps_the_decision(machine):
    """C2: where the AI gives the label again, with another quote, there is one row, the new quote, the decision kept."""
    state = machine
    doc = _doc(state, 0)
    pid = f"{doc}:0000"
    state._label_job([doc])
    old = _item(state.read_views(), "Alpha", pid, "model")
    state.decide_label(old, "accept")
    _put_description(state, "Alpha", "crossing quay cargo")       # (the ferry's marker: it stands in this passage too)
    assert _relabel_code(state, "Alpha") == 200
    assert state.sql("SELECT COUNT(*) FROM labels WHERE passage_id=? AND code='Alpha' AND source='model'", (pid,)) == [(1,)]
    got = _item(state.read_views(), "Alpha", pid, "model")
    assert got["decision"] == "accept" and "ferry" in got["quote"].lower() and got["quote"] != old["quote"], (old["quote"], got)


def test_a_rejected_ai_label_stays_rejected_and_not_stale_when_the_ai_no_longer_gives_it(machine):
    """C2: the row stays (a rejection keeps holding where it was), does not count, and is not stale."""
    state = machine
    doc = _doc(state, 2)
    pid = f"{doc}:0002"
    state._label_job([doc])
    it = _item(state.read_views(), "Alpha", pid, "model")
    state.decide_label(it, "reject")
    _put_description(state, "Alpha", "steel quay cargo")
    assert _relabel_code(state, "Alpha") == 200
    assert state.sql("SELECT COUNT(*) FROM labels WHERE label_id=?", (it["label_id"],)) == [(1,)]
    assert _item(state.read_views(), "Alpha", pid) is None
    assert "Alpha" not in state.code_state()["stale"]


def test_a_removed_codes_keyword_labels_wait_through_a_keyword_pass_and_come_back(machine):
    """C3: nobody decided on them: the pass leaves them, the code stays listed under Removed codes, Bring it back returns all."""
    state = machine
    before = [i for i in _items(state) if i[1] == "Delta"]
    assert len(before) >= 3
    assert state._remove([c["code"] for c in state.code_state()["codes"]].index("Delta")) is not None
    r = state.call("POST", state.pq() + "/profile/keywords", {"framework": CB})
    state.finish(r["job"]["id"])
    listed = {x["code"]: x["labels"] for x in state.code_state()["removed"]}
    assert listed.get("Delta", 0) >= len(before), listed
    state._bring(0)
    assert [i for i in _items(state) if i[1] == "Delta"] == before


def test_a_passage_whose_only_candidates_are_of_a_removed_code_is_not_planned_for_the_ai(machine):
    """C3: rows of a removed code stay, so they must not make a passage worth a label task."""
    from enlens_claims import profile

    state = machine
    rows = state.sql("SELECT passage_id, code FROM labels WHERE framework=? AND source='keywords'", (CB,))
    codes_of: dict = {}
    for pid, code in rows:
        codes_of.setdefault(pid, set()).add(code)
    only = sorted(p for p, cs in codes_of.items() if cs == {"Delta"})
    assert only, "set-up: a passage with Delta's candidate alone"
    assert state._remove([c["code"] for c in state.code_state()["codes"]].index("Delta")) is not None
    r = state.call("POST", state.pq() + "/profile/keywords", {"framework": CB})
    state.finish(r["job"]["id"])
    planned = set(profile.label_plan(state.ws(), CB)["passage_ids"])
    assert not planned & set(only)


def test_a_merged_codes_waiting_label_is_back_after_a_keyword_pass_and_a_restore(machine):
    """C3, merge half: Gamma's label waits under Gamma where Alpha has a row; a keyword pass, then a restore from before the
    merge: it counts under Gamma again."""
    state = machine
    pid, v = _merge_gamma_into_alpha(state, decide=False)
    r = state.call("POST", state.pq() + "/profile/keywords", {"framework": CB})
    state.finish(r["job"]["id"])
    newest = state.get("/history/codebook/" + CB)["versions"][0]["version_id"]
    state.call("POST", state.pq() + f"/history/codebook/{CB}/{newest}/restore", {})
    assert _item(state.read_views(), "Gamma", pid, "keyword"), "Gamma's waiting label did not come back"


def test_a_merge_undone_gives_the_views_from_before_it_back(machine):
    """C4's control and the undo: with the person's agreement the merge keeps the passage, and a restore gives all back."""
    state = machine
    before = _items(state)
    _merge_gamma_into_alpha(state, decide=True)
    newest = state.get("/history/codebook/" + CB)["versions"][0]["version_id"]
    state.call("POST", state.pq() + f"/history/codebook/{CB}/{newest}/restore", {})
    after = _items(state)
    # (the agreement stays on the label: that is the only difference)
    assert [(a[0], a[1], a[2], a[3]) for a in after] == [(b[0], b[1], b[2], b[3]) for b in before]


def test_a_chain_of_merges_is_undone_all_the_way_back(machine):
    """C5: Alpha into Echo, Echo into Beta; restore before the second, then before the first: the views equal the first ones."""
    state = machine
    first = _items(state)
    _merge_by_name(state, "Alpha", "Echo")
    second = _items(state)
    _merge_by_name(state, "Echo", "Beta")
    vs = state.get("/history/codebook/" + CB)["versions"]
    state.call("POST", state.pq() + f"/history/codebook/{CB}/{vs[0]['version_id']}/restore", {})
    assert _items(state) == second
    vs = state.get("/history/codebook/" + CB)["versions"]
    before_first = next(v["version_id"] for v in vs if v["version_id"] not in {vs[0]["version_id"], vs[1]["version_id"]})
    state.call("POST", state.pq() + f"/history/codebook/{CB}/{before_first}/restore", {})
    assert _items(state) == first


def test_a_chain_of_merges_with_a_rename_between_is_undone(machine):
    """C5: Alpha into Echo, Echo renamed, the renamed code into Beta; restore before the last merge: Alpha's passages are back."""
    state = machine
    _merge_by_name(state, "Alpha", "Echo")
    ed = state.code_state()
    state.put_codebook(ed, [dict(c, code="Hotel") if c["code"] == "Echo" else dict(c) for c in ed["codes"]])
    second = _items(state)
    _merge_by_name(state, "Hotel", "Beta")
    newest = state.get("/history/codebook/" + CB)["versions"][0]["version_id"]
    state.call("POST", state.pq() + f"/history/codebook/{CB}/{newest}/restore", {})
    assert _items(state) == second


@pytest.mark.xfail(strict=True, reason="HELD-C2b: an orphaned agreement (a colleague's, or from before the fix) attaches to a label merged into its id")
def test_an_orphaned_agreement_does_not_count_a_label_merged_into_its_id(machine):
    """HELD for the owner (coding-triage.md section 5). A review of agreement on the id of Beta's AI label, with no such row
    (a colleague's decision on a label this copy does not hold, or one left from before the fix), is inherited by the label
    that takes the id in a merge: Alpha's rejected AI label counts under Beta as agreed."""
    from enlens_claims.profile import label_id

    state = machine
    doc = _doc(state, 0)
    pid = f"{doc}:0000"
    state._label_job([doc])
    alpha, beta = _item(state.read_views(), "Alpha", pid, "model"), _item(state.read_views(), "Beta", pid, "model")
    state.decide_label(alpha, "reject")
    ws = state.ws()
    with ws.connect() as cx:
        cx.execute("DELETE FROM labels WHERE label_id=?", (beta["label_id"],))
        cx.execute("INSERT INTO reviews(item_kind, item_id, field, proposed, decision, reviewer, decided_at, person_id) "
                   "VALUES ('label', ?, 'label', '{}', 'accept', '', '2026-11-11T10:00:00+00:00', ?)",
                   (label_id(CB, pid, "Beta", "model"), tcj.PERSON))
    state.touch()
    _merge_by_name(state, "Alpha", "Beta")
    assert _item(state.read_views(), "Beta", pid) is None, "Alpha's rejected label counts under Beta as agreed"


# --- the suspicions the machine did not find (coding-triage.md, section 7) ------------------------------------------------
def test_suspicion_unmerge_does_not_drag_the_targets_own_reviews(machine):
    """SUSPECT (7.2), the ordinary case (not a bug): Beta has a decision on a label of its own and Alpha's label meets it, so
    it stays under Alpha; merged and restored, Beta's decision is not on Alpha's label. (The drag needs an orphaned review:
    the next test.)"""
    state = machine
    doc = _doc(state, 0)
    pid = f"{doc}:0000"
    state._label_job([doc])
    beta = _item(state.read_views(), "Beta", pid, "model")
    state.decide_label(beta, "accept")
    alpha_ids = state.sql("SELECT label_id FROM labels WHERE framework=? AND code='Alpha' AND passage_id=?", (CB, pid))
    _merge_by_name(state, "Alpha", "Beta")
    newest = state.get("/history/codebook/" + CB)["versions"][0]["version_id"]
    state.call("POST", state.pq() + f"/history/codebook/{CB}/{newest}/restore", {})
    for (lid,) in alpha_ids:
        assert not state.sql("SELECT 1 FROM reviews WHERE item_id=? AND decision='accept'", (lid,)), "Beta's agreement is on Alpha's label"
    assert _item(state.read_views(), "Beta", pid)["decision"] == "accept"


def test_suspicion_add_label_refuses_a_passage_that_is_left_out(machine):
    """SUSPECT (7.3): a label of one's own on a passage of a block left out is stored and then never counts, silently."""
    state = machine
    doc = _doc(state, LEAVE_DOC)
    state.call("PUT", state.pq() + f"/documents/{doc}/blocks/3", {"included": False})
    st_, r = state.call("POST", state.pq() + "/labels", {"framework": CB, "passage_id": f"{doc}:0001", "code": "Beta"}, ok=None)
    assert st_ == 400 and "left out" in str(r), (st_, r)
    assert not state.sql("SELECT 1 FROM labels WHERE passage_id=? AND source='person'", (f"{doc}:0001",))


def test_suspicion_a_keyword_row_found_again_keeps_the_merge_mark(machine):
    """SUSPECT (7.4): Gamma's label is merged into Alpha (no row of Alpha's there); Alpha's words are then changed to find the
    passage too, and a keyword pass makes the row again: a restore from before the merge must still give Gamma its label."""
    state = machine
    pid = f"{_doc(state, 1)}:0002"                     # Ferry timetable review: Gamma's and Echo's words, none of Alpha's
    assert _item(state.read_views(), "Gamma", pid, "keyword") and not state.sql(
        "SELECT 1 FROM labels WHERE framework=? AND code='Alpha' AND passage_id=?", (CB, pid))
    _merge_by_name(state, "Gamma", "Alpha")
    newest = state.get("/history/codebook/" + CB)["versions"][0]["version_id"]
    _put_description(state, "Alpha", "steel welding apprentice")      # (Alpha's words now find the passage by themselves)
    r = state.call("POST", state.pq() + "/profile/keywords", {"framework": CB})
    state.finish(r["job"]["id"])
    assert _item(state.read_views(), "Alpha", pid, "keyword"), "set-up: Alpha's own pass finds the passage"
    state.call("POST", state.pq() + f"/history/codebook/{CB}/{newest}/restore", {})
    assert _item(state.read_views(), "Gamma", pid, "keyword"), "Gamma does not count on the passage after the restore"


def test_suspicion_the_overview_counts_the_keyword_labels(machine):
    """SUSPECT (7.6): the Overview's profile count asked for source='keyword', which no label has."""
    state = machine
    ov = state.call("GET", state.pq() + "/overview")
    assert ov["profile"]["keyword"] > 0, ov["profile"]


@pytest.mark.xfail(strict=True, reason="HELD-C2b: an unmerge moves every review on the target's id back to the merged code's label")
def test_an_unmerge_drags_the_targets_orphaned_agreement_to_the_merged_label(machine):
    """HELD for the owner (coding-triage.md section 5, test 10): Beta's id holds an agreement and no row; Alpha's label moves
    to that id in the merge, and the restore moves the agreement back with it, onto Alpha's label."""
    from enlens_claims.profile import label_id

    state = machine
    doc = _doc(state, 0)
    pid = f"{doc}:0000"
    state._label_job([doc])
    alpha, beta = _item(state.read_views(), "Alpha", pid, "model"), _item(state.read_views(), "Beta", pid, "model")
    ws = state.ws()
    with ws.connect() as cx:
        cx.execute("DELETE FROM labels WHERE label_id=?", (beta["label_id"],))
        cx.execute("INSERT INTO reviews(item_kind, item_id, field, proposed, decision, reviewer, decided_at, person_id) "
                   "VALUES ('label', ?, 'label', '{}', 'accept', '', '2026-11-11T10:00:00+00:00', ?)",
                   (label_id(CB, pid, "Beta", "model"), tcj.PERSON))
    state.touch()
    _merge_by_name(state, "Alpha", "Beta")
    newest = state.get("/history/codebook/" + CB)["versions"][0]["version_id"]
    state.call("POST", state.pq() + f"/history/codebook/{CB}/{newest}/restore", {})
    assert not state.sql("SELECT 1 FROM reviews WHERE item_id=? AND decision='accept'", (alpha["label_id"],)), \
        "the agreement that was on Beta's id is now on Alpha's label"


def test_suspicion_an_answer_asked_before_a_chain_of_merges_lands_where_the_chain_left_the_code(machine):
    """SUSPECT (7.5): a label task waits in Claude Code's queue; Alpha is merged into Echo, Echo into Beta, and the codebook is
    restored from before the second merge. The answer names Alpha, as the task showed it: it lands on Echo (Alpha went into
    Echo and stays there), marked as merged from Alpha, so that an undo of the first merge would take it back."""
    import time

    state = machine
    doc = _doc(state, 0)
    pid = f"{doc}:0000"
    state.refresh_world()
    state.call("PUT", "/api/settings", {"backend": "claude_code"})
    try:
        r = state.call("POST", state.pq() + "/profile/label", {"framework": CB, "doc_ids": [doc]})
    finally:
        state.call("PUT", "/api/settings", {"backend": "baseline"})
    end = time.time() + 30
    while time.time() < end and not state.sql("SELECT 1 FROM tasks WHERE kind='label' AND task_id LIKE ?", (f"label:{CB}:{doc}%",)):
        time.sleep(0.02)
    _merge_by_name(state, "Alpha", "Echo")
    _merge_by_name(state, "Echo", "Beta")
    newest = state.get("/history/codebook/" + CB)["versions"][0]["version_id"]
    state.call("POST", state.pq() + f"/history/codebook/{CB}/{newest}/restore", {})
    state._answer_queue(r["job"]["id"])
    state.finish(r["job"]["id"])
    rows = state.sql("SELECT code, merged_from FROM labels WHERE passage_id=? AND source='model' AND framework=? "
                     "AND (code='Alpha' OR merged_from='Alpha' OR code='Echo')", (pid, CB))
    assert rows == [("Echo", "Alpha")], rows


def _brine_codebook(p, words: str, keywords=()):
    """Anna's (or Ben's) codebook `cb` of two codes, made and saved through the editor's library calls."""
    from enlens_claims import codebooks

    with p:
        if "cb" not in [f.name for f in __import__("enlens_claims.frameworks", fromlist=["x"]).available(p.ws).values()]:
            codebooks.create(p.ws, "cb", "cb", "project", "fresh")
        st = codebooks.state_of(p.ws, "cb")
        uid = {c["code"]: c["uid"] for c in st["codes"]}
        codes = [{"uid": uid.get("Brine", ""), "code": "Brine", "description": words, "group": "", "include": "", "exclude": "",
                  "keywords": list(keywords), "examples": []},
                 {"uid": uid.get("Jobs", ""), "code": "Jobs", "description": "local jobs during construction", "group": "",
                  "include": "", "exclude": "", "keywords": [], "examples": []},
                 {"uid": uid.get("Water", ""), "code": "Water", "description": "water supply for nearby towns", "group": "",
                  "include": "", "exclude": "", "keywords": [], "examples": []}]
        codebooks.save(p.ws, "cb", {**st, "codes": codes, "groups": []})


def test_suspicion_a_colleagues_agreed_keyword_label_counts_in_a_copy_that_never_made_the_row(abc):
    """SUSPECT (7.1): Anna agrees with a keyword label, changes the code's words (her label stays: the pass keeps what a person
    decided), runs the pass, and shares. Ben's copy has never run the pass: his pass, with the new words, does not make that
    row, and Anna's agreement (a review) has no row to attach to there. The same label counts for Anna and not for Ben."""
    from enlens_claims import profile, sharing

    anna, ben, _carol = abc
    old = "brine disposal near the coast can harm marine life"
    _brine_codebook(anna, old)
    with anna:
        sharing.share(anna.ws, [{"kind": "codebook", "key": "cb"}])
    ben.bring_in(anna.send())
    with anna:
        profile.keyword_pass(anna.ws, "cb")
        agreed = [r for r in profile.effective(anna.ws, "cb") if r["code"] == "Brine" and r["source"] in ("keywords", "both")]
        assert agreed, "set-up: the pass gives Brine on a passage"
        profile.set_label(anna.ws, agreed[0]["label_id"], "accept")
        pid = agreed[0]["passage_id"]
    _brine_codebook(anna, "zebra quartz walnut")
    with anna:
        profile.keyword_pass(anna.ws, "cb")
        assert any(r["passage_id"] == pid and r["code"] == "Brine" for r in profile.effective(anna.ws, "cb")), \
            "Anna's agreement counts in her own copy"
        sharing.share(anna.ws, [{"kind": "codebook", "key": "cb"}])
    ben.bring_in(anna.send())
    with ben:
        lid = profile.label_id("cb", pid, "Brine", "keywords")
        assert ben.ws.scalar("SELECT 1 FROM reviews WHERE item_kind='label' AND item_id=? AND decision='accept'", (lid,)), \
            "set-up: Anna's agreement reached Ben's copy"
        profile.keyword_pass(ben.ws, "cb")
        assert any(r["passage_id"] == pid and r["code"] == "Brine" for r in profile.effective(ben.ws, "cb")), \
            "Anna's agreed label does not count in Ben's copy"


# --- the review of the fixes (coding-triage-addendum.md): CR-1 to CR-5 --------------------------------------------------------
def _stale_passages_of(state, code: str) -> int:
    return state.code_state()["stale"].get(code, {"passages": 0})["passages"]


@pytest.mark.parametrize("what", ["accept", "reject"])
def test_cr1_undo_on_an_ai_label_the_ai_no_longer_gives_leaves_nothing(machine, what):
    """CR-1. The person decides on the AI's label, the code is reworded and *Label them again* runs: the AI no longer gives the
    label, which stays only for the person's decision. Taking the decision back (*Undo*) must not make it count as the AI's:
    it goes, and the passage is not *earlier wording*."""
    state = machine
    doc = _doc(state, 2)
    pid = f"{doc}:0002"
    state._label_job([doc])
    it = _item(state.read_views(), "Alpha", pid, "model")
    state.decide_label(it, what)
    _put_description(state, "Alpha", "steel quay cargo")          # (the welder's marker: the AI gives Alpha nowhere here)
    assert _relabel_code(state, "Alpha") == 200
    state.decide_label(it, "clear")
    assert _item(state.read_views(), "Alpha", pid) is None, "the label the AI no longer gives counts after Undo"
    assert _stale_passages_of(state, "Alpha") == 0, state.code_state()["stale"]


def test_cr1_undo_on_a_keyword_label_the_pass_no_longer_makes_leaves_nothing(machine):
    """CR-1, keyword. A rejected keyword label, the code's words changed, the pass again (the label stays for the rejection);
    Undo: it does not count, and is no candidate for the AI."""
    from enlens_claims import profile

    state = machine
    pid = f"{_doc(state, 3)}:0000"
    it = _item(state.read_views(), "Delta", pid, "keyword")
    state.decide_label(it, "reject")
    _words_that_match_nothing(state, 3)
    r = state.call("POST", state.pq() + "/profile/keywords", {"framework": CB})
    state.finish(r["job"]["id"])
    state.decide_label(it, "clear")
    assert _item(state.read_views(), "Delta", pid) is None, "the keyword label the pass no longer makes counts after Undo"
    assert "Delta" not in {c["code"] for c in profile.candidates_of(state.ws(), CB, pid)}


def test_cr1_a_label_given_again_loses_its_mark(machine):
    """CR-1. The mark goes when the AI or the pass gives the label again, and a marked agreed label becomes *earlier wording*
    again after a further reword (so *Label them again* can ask)."""
    state = machine
    doc = _doc(state, 2)
    pid = f"{doc}:0002"
    state._label_job([doc])
    it = _item(state.read_views(), "Alpha", pid, "model")
    state.decide_label(it, "accept")
    _put_description(state, "Alpha", "steel quay cargo")
    assert _relabel_code(state, "Alpha") == 200
    mark = lambda: state.sql("SELECT superseded_at FROM labels WHERE label_id=?", (it["label_id"],))   # noqa: E731
    assert mark()[0][0] is not None, "set-up: the AI no longer gives it"
    _put_description(state, "Alpha", "berth quay cargo")           # (its first wording: the AI gives it again)
    assert _relabel_code(state, "Alpha") == 200, "the agreed label is earlier wording again after a further reword"
    assert mark() == [(None,)]
    got = _item(state.read_views(), "Alpha", pid, "model")
    assert got["decision"] == "accept"


def test_cr1_a_keyword_label_made_again_loses_its_mark(machine):
    state = machine
    pid = f"{_doc(state, 3)}:0000"
    it = _item(state.read_views(), "Delta", pid, "keyword")
    state.decide_label(it, "accept")
    _words_that_match_nothing(state, 3)
    r = state.call("POST", state.pq() + "/profile/keywords", {"framework": CB})
    state.finish(r["job"]["id"])
    mark = lambda: state.sql("SELECT superseded_at FROM labels WHERE label_id=?", (it["label_id"],))   # noqa: E731
    assert mark()[0][0] is not None
    ed = state.code_state()
    state.put_codebook(ed, [dict(c, description="duty customs levy", keywords=["tariff"]) if c["code"] == "Delta" else dict(c)
                            for c in ed["codes"]])
    r = state.call("POST", state.pq() + "/profile/keywords", {"framework": CB})
    state.finish(r["job"]["id"])
    assert mark() == [(None,)]


def test_cr1_a_marked_row_nobody_decided_on_does_not_hold_the_place_in_a_merge(machine):
    """CR-1. Alpha's AI label on a passage is kept for the person's decision, which is taken back (Undo): it counts nowhere. Gamma
    (the AI gives it on that passage too) is merged into Alpha: the passage counts under Alpha."""
    state = machine
    doc = _doc(state, 2)
    pid = f"{doc}:0002"
    _put_description(state, "Gamma", "berth welding apprentice")     # (the harbour's marker: the AI gives Gamma here too)
    state._label_job([doc])
    v = state.read_views()
    it = _item(v, "Alpha", pid, "model")
    assert it and _item(v, "Gamma", pid, "model"), "set-up: the AI gives both"
    state.decide_label(it, "accept")
    _put_description(state, "Alpha", "steel quay cargo")
    assert _relabel_code(state, "Alpha") == 200
    state.decide_label(it, "clear")
    assert _item(state.read_views(), "Alpha", pid) is None
    _merge_by_name(state, "Gamma", "Alpha")
    assert _item(state.read_views(), "Alpha", pid) is not None, "the passage counts under no code after the merge"


def test_cr1_a_project_from_before_the_column_opens_and_gets_it(machine):
    """CR-1: `labels.superseded_at` is added when an older project is opened (as every column of `store.MIGRATIONS`), and the
    labels count as they did."""
    from enlens_claims import profile
    from enlens_claims.store import Workspace

    state = machine
    before = _items(state)
    ws = state.ws()
    with ws.connect() as cx:
        cx.execute("ALTER TABLE labels DROP COLUMN superseded_at")     # (the project as this version's predecessor left it)
    root = ws.root
    ws.close_all()
    again = Workspace.open(root)
    assert "superseded_at" in {r[1] for r in again.query("PRAGMA table_info(labels)")}
    assert again.scalar("SELECT COUNT(*) FROM labels WHERE superseded_at IS NOT NULL") == 0
    assert len(profile.effective(again, CB)) == len(before)
    again.close_all()


def test_cr1_the_mark_travels_in_a_project_zip(machine, tmp_path):
    """CR-1: a label kept for a person's decision and marked is marked in the copy a zip makes."""
    from enlens_claims import bundle

    state = machine
    pid = f"{_doc(state, 3)}:0000"
    it = _item(state.read_views(), "Delta", pid, "keyword")
    state.decide_label(it, "accept")
    _words_that_match_nothing(state, 3)
    r = state.call("POST", state.pq() + "/profile/keywords", {"framework": CB})
    state.finish(r["job"]["id"])
    ws = state.ws()
    assert ws.scalar("SELECT superseded_at FROM labels WHERE label_id=?", (it["label_id"],))
    f = tmp_path / "p.zip"
    bundle.export_project(ws, f)
    copy = bundle.import_project(f, tmp_path / "copy")
    assert copy.scalar("SELECT superseded_at FROM labels WHERE label_id=?", (it["label_id"],))
    copy.close_all()


def _own_label(state, pid: str, code: str):
    state.call("POST", state.pq() + "/labels", {"framework": CB, "passage_id": pid, "code": code})


@pytest.mark.parametrize("order", [("Alpha", "Beta", "Gamma"), ("Gamma", "Beta", "Alpha")])
def test_cr2_a_chain_of_merges_is_undone_from_before_both(machine, order):
    """CR-2. A into B, then B into C; the codebook restored from before BOTH merges gives A, B and C their own labels back (the
    undo of the first merge ran first, and found nothing of A's under B)."""
    a, b, c = order
    state = machine
    d = _doc(state, 4)
    for i, code in enumerate(order):
        _own_label(state, f"{d}:000{i + 1}", code)
    first = _items(state)
    have = {v["version_id"] for v in state.get("/history/codebook/" + CB)["versions"]}
    _merge_by_name(state, a, b)
    _merge_by_name(state, b, c)
    new = [v["version_id"] for v in state.get("/history/codebook/" + CB)["versions"] if v["version_id"] not in have]
    assert len(new) == 2
    state.call("POST", state.pq() + f"/history/codebook/{CB}/{new[-1]}/restore", {})
    assert _items(state) == first
    assert state.sql("SELECT COUNT(*) FROM labels WHERE merged_from IS NOT NULL") == [(0,)]


def test_cr3_bring_it_back_gives_a_code_its_labels_through_a_chain_of_merges(machine):
    """CR-3. A and B both label one passage (A's label waits under Removed codes after the merge), A has an own label elsewhere.
    A into B, B into C, then *Bring it back* on A: A counts on its other passage again, unmarked."""
    state = machine
    d = _doc(state, 4)
    _own_label(state, f"{d}:0001", "Alpha")
    _own_label(state, f"{d}:0001", "Beta")
    _own_label(state, f"{d}:0002", "Alpha")
    _merge_by_name(state, "Alpha", "Beta")
    _merge_by_name(state, "Beta", "Gamma")
    assert any(r["code"] == "Alpha" for r in state.code_state()["removed"]), "set-up: A waits under Removed codes"
    gone = [r for r in state.code_state()["removed"] if r.get("uid") and r.get("definition")]
    state._bring([r["code"] for r in gone].index("Alpha"))
    assert _item(state.read_views(), "Alpha", f"{d}:0002", "person") is not None, "A's label did not come back"
    assert state.sql("SELECT merged_from FROM labels WHERE passage_id=? AND code='Alpha' AND source='person'",
                     (f"{d}:0002",)) == [(None,)]


def test_cr4_a_removed_code_whose_keyword_matches_never_counted_waits_for_nothing(machine):
    """CR-4. A code whose only rows are weak keyword candidates is not listed under Removed codes after a pass, and its name is
    free: a new code of that name holds none of the old rows."""
    state = machine
    ed = state.code_state()
    state.put_codebook(ed, [dict(c, description="duty zebra quartz walnut copper silver amber", keywords=[]) if c["code"] == "Delta" else dict(c)
                            for c in ed["codes"]])
    r = state.call("POST", state.pq() + "/profile/keywords", {"framework": CB})
    state.finish(r["job"]["id"])
    conf = [x[0] for x in state.sql("SELECT confidence FROM labels WHERE framework=? AND code='Delta'", (CB,))]
    assert conf and max(conf) < 0.6, f"set-up: Delta has weak candidates only {sorted(conf)}"
    assert state._remove([c["code"] for c in state.code_state()["codes"]].index("Delta")) is not None
    r = state.call("POST", state.pq() + "/profile/keywords", {"framework": CB})
    state.finish(r["job"]["id"])
    assert "Delta" not in [x["code"] for x in state.code_state()["removed"]]
    ed = state.code_state()
    state.put_codebook(ed, [dict(c) for c in ed["codes"]] + [{"uid": "", "code": "Delta", "description": "something else",
                                                              "group": "", "include": "", "exclude": "", "keywords": [],
                                                              "examples": []}])
    assert state.sql("SELECT COUNT(*) FROM labels WHERE framework=? AND code='Delta'", (CB,)) == [(0,)]


def test_cr4_a_removed_code_lists_the_labels_that_would_count_again(machine):
    """CR-4. Removed codes says how many labels wait that would count again, not every keyword match."""
    state = machine
    rows = state.sql("SELECT confidence, source FROM labels WHERE framework=? AND code='Delta'", (CB,))
    counting = [c for c, src in rows if src == "both" or (c or 0) >= 0.6]
    assert 0 < len(counting) < len(rows)
    assert state._remove([c["code"] for c in state.code_state()["codes"]].index("Delta")) is not None
    listed = {x["code"]: x["labels"] for x in state.code_state()["removed"]}
    assert listed == {"Delta": len(counting)}, listed


def test_cr5_the_label_task_shows_the_codebooks_codes_not_a_removed_codes_candidates(machine):
    """CR-5. Nine candidate rows on a passage, the strongest of removed codes: the task's eight candidates are the codebook's."""
    import json

    from enlens_claims import profile

    state = machine
    ws = state.ws()
    rows = state.sql("SELECT passage_id, COUNT(*) FROM labels WHERE framework=? AND source='keywords' GROUP BY passage_id "
                     "ORDER BY 2 DESC, 1 LIMIT 1", (CB,))
    pid = rows[0][0]
    real = {x[0] for x in state.sql("SELECT code FROM labels WHERE framework=? AND passage_id=?", (CB, pid))}
    with ws.connect() as cx:
        for i in range(6):
            cx.execute("INSERT INTO labels(label_id, passage_id, doc_id, framework, code, confidence, source, created_at) "
                       "VALUES (?,?,?,?,?,?,?,?)", (f"lremoved{i}", pid, pid.split(":")[0], CB, f"X{i}", 0.95, "keywords",
                                                    "2026-11-11T09:00:01+00:00"))
    profile.make_label_tasks(ws, CB, [pid], "stand-in")
    payload = json.loads(ws.scalar("SELECT payload_json FROM tasks WHERE task_id=?", (f"label:{CB}:{pid}",)))
    shown = {c["code"] for c in payload["candidates"]}
    assert shown == real, (shown, real)


class _BrineAI:
    """A stand-in AI for the two-copy tests: gives `Brine` on every passage where the word stands, except `skip`."""
    name = "anthropic"

    def __init__(self, skip=()):
        self.skip = set(skip)

    def complete(self, kind, system, user, model, payload=None):
        import json
        import re

        payload = payload or {}
        text = payload.get("text") or ""
        labels = []
        for code, word in (("Brine", "brine"), ("Water", "water")):
            m = re.search(rf"[^.!?]*\b{word}\b[^.!?]*", text, re.I)
            if m and (code == "Water" or payload.get("passage_id") not in self.skip) and any(
                    c["code"] == code for c in payload.get("candidates", [])):
                labels.append({"code": code, "relevance": "main", "direction": "not_stated", "confidence": 0.9,
                               "quote": m.group(0).strip(), "reason": "stand-in"})
        return json.dumps({"labels": labels, "note": None})


def test_cr7_a_colleagues_agreed_ai_label_comes_in_where_this_copy_deleted_it(abc):
    """CR-7. Ben runs *Label them again* (his AI no longer gives one label) before Anna's agreement with that label arrives:
    his copy deleted it. Anna's file comes in: the label is in Ben's copy and counts, agreed."""
    from enlens_claims import codebooks, profile, sharing

    anna, ben, _carol = abc
    _brine_codebook(anna, "brine disposal near the coast can harm marine life")
    with anna:
        sharing.share(anna.ws, [{"kind": "codebook", "key": "cb"}])
    ben.bring_in(anna.send())
    for p in (anna, ben):
        with p:
            profile.keyword_pass(p.ws, "cb")
            profile.run_labels(p.ws, "cb", _BrineAI(), "stand-in")
    with anna:
        mine = [r for r in profile.effective(anna.ws, "cb") if r["code"] == "Brine" and r["source"] == "model"]
        assert mine, "set-up: the AI gives Brine"
        pid, lid = mine[0]["passage_id"], mine[0]["label_id"]
        profile.set_label(anna.ws, lid, "accept")
        sharing.share(anna.ws, [{"kind": "codebook", "key": "cb"}])
    with ben:
        assert ben.ws.scalar("SELECT 1 FROM labels WHERE label_id=?", (lid,)), "set-up: Ben's AI gave it too"
        st = codebooks.state_of(ben.ws, "cb")
        codebooks.save(ben.ws, "cb", {**st, "codes": [dict(c, description=c["description"] + " today") if c["code"] == "Brine" else c
                                                      for c in st["codes"]]})
        n = len(codebooks.relabel_passages(ben.ws, "cb", "Brine"))
        assert n
        profile.run_labels(ben.ws, "cb", _BrineAI(skip={pid}), "stand-in", passage_ids=codebooks.relabel_passages(ben.ws, "cb", "Brine") or None)
        profile.run_labels(ben.ws, "cb", _BrineAI(skip={pid}), "stand-in")
        assert not ben.ws.scalar("SELECT 1 FROM labels WHERE label_id=?", (lid,)), "set-up: Ben's copy no longer holds the label"
    ben.bring_in(anna.send())
    with ben:
        got = [r for r in profile.effective(ben.ws, "cb") if r["label_id"] == lid]
        assert got and got[0]["decision"] == "accept", "Anna's agreed label does not count in Ben's copy"


# --- phase 2 (PC), port of the coding triage (rows 1b, 1c) ----------------------------------------------------------------

def test_the_program_that_found_the_decided_row_release_merged_dropped():
    """Model: a pass or a relabel no longer drops a decision on a row that still carries its merge mark (as it was pasted)."""
    state = CodingJourney()
    state.team()
    state.inv_views()
    state.macro(a=2, b=7, flag=True, kind_i=0, via='job')
    state.inv_views()
    state.macro(a=2, b=9, flag=False, kind_i=6, via='job')
    state.inv_views()
    state.macro(a=1, b=8, flag=False, kind_i=16, via='queue')
    state.inv_views()
    state.macro(a=3, b=0, flag=True, kind_i=16, via='job')
    state.inv_views()
    state.merge(a_i=7, b_i=7)
    state.inv_views()
    state.restore(k=2)
    state.inv_views()
    state.merge(a_i=0, b_i=3)
    state.inv_views()
    state.relabel(code_i=8)
    state.inv_views()
    state.restore(k=5)
    state.inv_views()
    state.merge(a_i=5, b_i=3)
    state.inv_views()
    state.merge(a_i=9, b_i=2)
    state.inv_views()
    state.teardown()



def test_the_program_that_found_the_restore_after_two_renames():
    """Restoring to before a merge whose target was renamed twice (as it was pasted)."""
    state = CodingJourney()
    state.team()
    state.inv_views()
    state.macro(a=0, b=1, flag=False, kind_i=1, via='queue')
    state.inv_views()
    state.macro_more(a=4, b=5, flag=False, kind_i=0, via='queue')
    state.inv_views()
    state.macro_more(a=9, b=6, flag=True, kind_i=20, via='job')
    state.inv_views()
    state.macro_more(a=4, b=7, flag=True, kind_i=16, via='job')
    state.inv_views()
    state.macro(a=6, b=0, flag=True, kind_i=15, via='job')
    state.inv_views()
    state.merge(a_i=6, b_i=3)
    state.inv_views()
    state.macro(a=3, b=1, flag=False, kind_i=18, via='job')
    state.inv_views()
    state.regroup(code_i=9, g=1, op='regroup')
    state.inv_views()
    state.macro(a=1, b=5, flag=False, kind_i=12, via='job')
    state.inv_views()
    state.remove_code(code_i=2)
    state.inv_views()
    state.macro_more(a=8, b=9, flag=True, kind_i=6, via='queue')
    state.inv_views()
    state.harmless(i=1, op='cli_qdpx')
    state.inv_views()
    state.macro(a=7, b=8, flag=True, kind_i=1, via='job')
    state.inv_views()
    state.macro_more(a=6, b=6, flag=True, kind_i=5, via='queue')
    state.inv_views()
    state.rename(code_i=0, w=1)
    state.inv_views()
    state.macro(a=0, b=4, flag=False, kind_i=4, via='queue')
    state.inv_views()
    state.macro(a=0, b=2, flag=False, kind_i=4, via='job')
    state.inv_views()
    state.rename(code_i=8, w=1)
    state.inv_views()
    state.macro_more(a=8, b=7, flag=True, kind_i=5, via='queue')
    state.inv_views()
    state.macro(a=8, b=4, flag=True, kind_i=12, via='queue')
    state.inv_views()
    state.remove_code(code_i=9)
    state.inv_views()
    state.restore(k=5)
    state.inv_views()
    state.teardown()


def test_restoring_to_before_a_merge_after_its_target_was_renamed_gives_the_merged_code_its_own_label_back(machine):
    """Merge A into B, rename B (once or twice), restore the version before the merge: A's own label counts under A again."""
    state = machine
    _put_description(state, "Alpha", "berth quay notes")
    state._label_job([_doc(state, LEAVE_DOC)])
    vs0 = [v["version_id"] for v in state.get("/history/codebook/" + CB)["versions"]]
    before = _items(state)
    _merge_by_name(state, "Alpha", "Beta")
    for old, new in (("Beta", "Beta one"), ("Beta one", "Beta two")):
        ed = state.code_state()
        state.put_codebook(ed, [dict(c, code=new) if c["code"] == old else c for c in ed["codes"]])
    after_renames = _items(state)
    assert not [i for i in after_renames if i[1] == "Alpha"], "set-up: Alpha is merged away"
    st_, r = state.call("POST", state.pq() + f"/history/codebook/{CB}/{vs0[0]}/restore", {}, ok=None)
    assert st_ == 200 and r.get("restored"), (st_, r)
    assert _items(state) == before



def _rename_code(state, old: str, new: str):
    ed = state.code_state()
    state.put_codebook(ed, [dict(c, code=new) if c["code"] == old else dict(c) for c in ed["codes"]])


def _restore_first_version(state, vs0):
    st_, r = state.call("POST", state.pq() + f"/history/codebook/{CB}/{vs0[0]}/restore", {}, ok=None)
    assert st_ == 200 and r.get("restored"), (st_, r)


def test_restoring_to_before_a_merge_after_its_target_was_renamed_and_removed_gives_the_merged_code_its_own_label_back(machine):
    """Review C, finding 1: merge A into B, rename B, remove it (its labels wait under Removed codes), restore the version
    before the merge: A's own label counts under A again."""
    state = machine
    _put_description(state, "Alpha", "berth quay notes")
    state._label_job([_doc(state, LEAVE_DOC)])
    vs0 = [v["version_id"] for v in state.get("/history/codebook/" + CB)["versions"]]
    before = _items(state)
    _merge_by_name(state, "Alpha", "Beta")
    _rename_code(state, "Beta", "B1")
    ed = state.code_state()
    state.put_codebook(ed, [c for c in ed["codes"] if c["code"] != "B1"])
    _restore_first_version(state, vs0)
    assert _items(state) == before


def test_restoring_to_before_a_merge_after_its_target_was_renamed_and_merged_on_gives_the_merged_code_its_own_label_back(machine):
    """Review C, finding 2: merge A into B, rename B, merge it into E, restore the version before the merge."""
    state = machine
    _put_description(state, "Alpha", "berth quay notes")
    state._label_job([_doc(state, LEAVE_DOC)])
    vs0 = [v["version_id"] for v in state.get("/history/codebook/" + CB)["versions"]]
    before = _items(state)
    _merge_by_name(state, "Alpha", "Beta")
    _rename_code(state, "Beta", "B1")
    _merge_by_name(state, "B1", "Echo")
    _restore_first_version(state, vs0)
    assert _items(state) == before


@pytest.mark.parametrize("renamed", [False, True], ids=["target kept its name", "target renamed"])
def test_bring_it_back_after_its_merge_target_was_renamed_and_removed_gives_the_code_its_labels_back(machine, renamed):
    """Found by coding-long (phase 2, PC, port/models-pc2 long run 2): merge Gamma into Delta, rename Delta, remove it
    (its labels wait under Removed codes), then *Bring it back* on Gamma alone: Gamma's label, which the person agreed
    with, counts under Gamma again (as it does when Delta kept its name)."""
    state = machine
    v = state.read_views()
    delta = {r[0] for r in state.sql("SELECT passage_id FROM labels WHERE code='Delta'")}   # (no row of Delta at all)
    it = next(i for i in v["items"] if i["code"] == "Gamma" and i["cls"] == "keyword" and i["passage_id"] not in delta)
    pid = it["passage_id"]
    state.decide_label(it, "accept")
    _merge_by_name(state, "Gamma", "Delta")
    target = "Delta"
    if renamed:
        _rename_code(state, "Delta", "Fox")
        target = "Fox"
    ed = state.code_state()
    state.put_codebook(ed, [c for c in ed["codes"] if c["code"] != target])
    gone = [r["definition"]["code"] for r in state.code_state()["removed"] if r.get("definition")]
    assert {"Gamma", target} <= set(gone), f"set-up: {gone}"
    state._bring(gone.index("Gamma"))
    assert "Gamma" in [c["code"] for c in state.code_state()["codes"]], "set-up: Gamma is back"
    got = _item(state.read_views(), "Gamma", pid, "keyword")
    assert got is not None and got["decision"] == "accept", \
        f"Gamma came back without the keyword label on {pid} the person agreed with (it stayed under the removed {target})"


# --- P6, the model's own check ----------------------------------------------------------------------------------------------
def test_p6_looks_again_for_a_decision_on_the_codes_own_label_after_a_merge_is_taken_back(machine, monkeypatch):
    """The model's P6 check had a hole (`did.skip` was never cleared). The AI gives Alpha on a passage; Alpha is merged into
    Beta and the person agrees with the label that came in from Alpha; Alpha is brought back (the label and its review go back
    to it); Beta then gets a label of the person's own on that passage and the person agrees with it. That decision on Beta's
    own label is one the model must look for (P6): it had stopped looking for it for good, so a product that lost it went
    unseen. This is the program, through the machine's own steps; the machine's check runs after each."""
    monkeypatch.setattr(tcj, "EXEMPT", True)   # (the held case C4 stays switched off, as in the journey: this is about P6)
    state = machine
    doc = _doc(state, 2)
    state._label_job([doc])
    v = state.cur()
    codes = [c["code"] for c in v["ed"]["codes"]]
    held = {i["passage_id"] for i in v["items"] if i["code"] == "Alpha" and i["cls"] == "model"}
    has_beta = {r[0] for r in state.sql("SELECT passage_id FROM labels WHERE framework=? AND code='Beta'", (CB,))}
    pid = next(iter(sorted(held - has_beta)), None)
    assert pid and pid.startswith(doc), "set-up: the AI gives Alpha on a passage of the document where Beta has no label"
    a_i = codes.index("Alpha")
    b_i = [c for c in codes if c != "Alpha"].index("Beta")
    state.merge(a_i=a_i, b_i=b_i)
    state.inv_views()
    v = state.cur()
    item = _item(v, "Beta", pid)
    assert item and state.sql("SELECT merged_from FROM labels WHERE label_id=?", (item["label_id"],)) == [("Alpha",)]
    state.decide(i=state.sorted_items(v).index(item), note=False, what="accept")
    state.inv_views()
    removed = [r for r in state.cur()["ed"]["removed"] if r.get("uid") and r.get("definition")]
    state.bring_back(i=[r["definition"]["code"] for r in removed].index("Alpha"))
    state.inv_views()
    v = state.cur()
    codes = [c["code"] for c in v["ed"]["codes"]]
    passages = [p[0] for p in state.body_passages(doc)]
    state.add_label(doc_i=2 * state.doc_ids().index(doc) + 1, p_i=passages.index(pid), code_i=codes.index("Beta"),
                    quoted=False, note=False)
    state.inv_views()
    v = state.cur()
    own = _item(v, "Beta", pid, "person")
    assert own, "the person's own label of Beta counts on the passage"
    state.decide(i=state.sorted_items(v).index(own), note=False, what="accept")
    state.inv_views()
    state.keyword_pass(via="route")    # (a later pass)
    state.inv_views()
    state.teardown()
