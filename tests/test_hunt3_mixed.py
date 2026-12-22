"""The Mixed label (mixed.py): where people chose differently for one code on one passage; its chip, filter, number and export."""
from __future__ import annotations

import json

import pytest
from test_authorship import _same_as_row
from test_hunt1_merge import abc  # noqa: F401  (fixture)
from test_hunt3_renames import _book, _made, _passages
from test_hunt3_who_chose import MAIN, MENTIONED, _counts, _decide, _label, _lid, _old, ticks  # noqa: F401  (ticks: a fixture)

from enlens_claims import annotate, choices, codebooks, flexiconc_export, mixed, profile, qdpx


def _doc(p, pas: int = 0) -> str:
    return _passages(p)[pas].split(":")[0]


def _said(p, code: str = "K1", pas: int = 0) -> dict[str, str] | None:
    """Who chose what, as the box says it; None: the label is not Mixed. The chip, the filter's number, the codebook's page and the
    table all say the same."""
    pid = _passages(p)[pas]
    with p:
        prof = profile.doc_profile(p.ws, "cb", _doc(p, pas))
        items = {(c["code"], x["passage_id"]): x for c in prof["codes"] for x in c["items"]}
        chips = {k for k, x in items.items() if x["mixed"]}
        found = mixed.places(p.ws, "cb")
        page = mixed.listing(p.ws, "cb")
        rows = profile.labels_table(p.ws, "cb") + profile.labels_table(p.ws, "cb", counted=False)
    assert chips == {(c, q) for q, c in found if q.split(":")[0] == _doc(p, pas)} and prof["mixed"] == len(chips)
    assert page["count"] == len(page["items"]) == len(found) == sum(1 for r in rows if r["Colleagues' choices"])
    it = items.get((code, pid))
    if not it or not it["mixed"]:
        return None
    assert it["counts"] == (_counts(p, code, pas) is not None)
    return {mixed.who_text(v): mixed.words(v) for v in it["mixed"]}


def _swap(*people) -> None:
    for _ in range(2):
        for p in people:
            f = p.send()
            for q in people:
                if q is not p:
                    q.bring_in(f)


def test_two_people_who_chose_differently_are_mixed_until_one_changes(abc):  # noqa: F811
    anna, ben, carol = abc
    _book(anna, ben, carol)
    _label(anna, MAIN)
    assert _said(anna) is None
    _label(ben, MENTIONED)
    _swap(anna, ben, carol)
    assert _said(anna) == {"you": "main topic", "Ben": "mentioned"}
    assert _said(ben) == {"you": "mentioned", "Anna": "main topic"}
    assert _said(carol) == {"Anna": "main topic", "Ben": "mentioned"} and _counts(carol) == MENTIONED
    _decide(ben, "change", MAIN)
    _swap(anna, ben, carol)
    assert [_said(p) for p in abc] == [None] * 3 and _counts(anna) == MAIN


def test_one_who_rejects_a_colleagues_label_makes_it_mixed_and_it_stays_listed(abc):  # noqa: F811
    anna, ben, carol = abc
    _book(anna, ben, carol)
    _label(ben, MAIN)
    anna.bring_in(ben.send())
    _decide(anna, "reject")
    _swap(anna, ben, carol)
    assert _said(anna) == {"you": "not this code", "Ben": "main topic"} and _counts(anna) is None
    assert _said(ben) == {"you": "main topic", "Anna": "not this code"} and _counts(ben) == MAIN
    assert _said(carol) == {"Anna": "not this code", "Ben": "main topic"} and _counts(carol) is None    # (Anna's is the later)
    with anna:
        prof = profile.doc_profile(anna.ws, "cb", _doc(anna))
        code = next(c for c in prof["codes"] if c["code"] == "K1")
        it, = code["items"]
        assert (code["passages"], code["mixed"], it["decision"], it["decided_by"]["me"]) == (0, 1, "reject", True)
        assert it["added_by"]["name"] == "Ben" and profile.labels_table(anna.ws, "cb") == []    # (not among those that count)
        row, = profile.labels_table(anna.ws, "cb", counted=False)
        assert (row["Colleagues' choices"], row["Labelled by"], row["Your decision"]) == ("Ben: main topic", "Ben", "reject")
        assert [n for n, _r in profile.label_sheets(anna.ws, "cb")] == ["Labels", "Mixed, not counted here"]
    with ben:
        assert profile.labels_table(ben.ws, "cb")[0]["Colleagues' choices"] == "Anna: not this code"
    _decide(carol, "reject")
    _swap(anna, ben, carol)
    _decide(ben, "reject")          # (he takes his own back: he has no word, and the two who rejected it agree)
    _swap(anna, ben, carol)
    assert [_said(p) for p in abc] == [None] * 3


def test_what_people_said_of_the_ais_label_can_be_mixed_and_the_ai_alone_never_is(abc):  # noqa: F811
    anna, ben, carol = abc
    _book(anna, ben, carol)
    for p in abc:
        _made(p, "K1", at="2026-01-01T00:00:00+00:00")
    _decide(anna, "reject", source="model")
    _swap(anna, ben, carol)
    assert [_said(p) for p in abc] == [None] * 3        # (one person against the AI)
    _decide(ben, "accept", source="model")
    _swap(anna, ben, carol)
    assert _said(carol) == {"Anna": "not this code", "Ben": "main topic"}
    assert _said(anna) == {"you": "not this code", "Ben": "main topic"}
    _decide(anna, "change", MENTIONED, source="model")
    _swap(anna, ben, carol)
    assert _said(ben) == {"you": "main topic", "Anna": "mentioned"}
    _decide(anna, "accept", source="model")
    _swap(anna, ben, carol)
    assert [_said(p) for p in abc] == [None] * 3


def test_a_direction_that_is_not_stated_disagrees_with_none_and_a_quote_makes_nothing_mixed():
    say = lambda r, d: [r, d]
    assert not choices.differ(say(MAIN, "not_stated"), say(MAIN, "helps"))
    assert choices.differ(say(MAIN, "hinders"), say(MAIN, "helps")) and choices.differ(say(MAIN, "mixed"), say(MAIN, "helps"))
    assert not choices.differ(say(MAIN, "hinders"), say(MAIN, "helps"), directional=False)
    assert not choices.differ(say(None, None), say(MAIN, "helps")) and choices.differ(None, say(None, None))
    assert not choices.differ(None, None)


def test_a_label_without_a_name_is_a_voice_in_a_team_and_yours_when_you_work_alone(abc):  # noqa: F811
    anna, ben, _carol = abc
    _book(anna, ben)
    _label(anna, MAIN)
    ben.bring_in(anna.send())
    _old(anna)
    _old(ben)
    _decide(ben, "change", MENTIONED)       # (his word takes the nameless one's place in his copy)
    assert _said(ben) is None
    anna.bring_in(ben.send())
    assert _said(anna) == {"Ben": "mentioned", "in this copy": "main topic"} and _counts(anna) == MAIN
    with anna:
        assert profile.labels_table(anna.ws, "cb")[0]["Labelled by"] == "in this copy"
    _decide(anna, "change", MENTIONED)
    assert _said(anna) is None
    _label(anna, MAIN, "K2")
    _old(anna)
    _decide(anna, "reject", code="K2")
    assert _said(anna, "K2") is None             # (it can be her own: her word never differs from it)
    with anna, anna.ws.connect() as cx:
        cx.execute("DELETE FROM people WHERE person_id != ?", (anna.id,))
        cx.execute("DELETE FROM meta WHERE key LIKE 'choice:%'")
    assert _said(anna, "K2") is None


def test_two_accounts_of_one_person_are_one_voice(abc):  # noqa: F811
    anna, ben, carol = abc
    _book(anna, ben, carol)
    for p in abc:
        _same_as_row(p.ws, carol.id, ben.id)
    _label(ben, MAIN)
    _label(carol, MENTIONED)
    _swap(*abc)
    assert [_said(p) for p in abc] == [None] * 3
    _label(anna, MAIN)
    _swap(*abc)
    assert _said(ben) == _said(carol) == {"you": "mentioned", "Anna": "main topic"}


def test_a_choice_that_came_through_somebody_elses_file_says_so(abc):  # noqa: F811
    anna, ben, carol = abc
    _book(anna, ben, carol)
    _label(anna, MAIN)
    _label(ben, MENTIONED)
    carol.bring_in(ben.send())
    ben.bring_in(anna.send())
    carol.bring_in(ben.send())

    def via() -> dict:
        with carol:
            codes = profile.doc_profile(carol.ws, "cb", _doc(carol))["codes"]
        return {v["name"]: v["via"] for v in codes[0]["items"][0]["mixed"]}

    assert via() == {"Anna": "Ben", "Ben": None}
    carol.bring_in(anna.send())
    assert via() == {"Anna": None, "Ben": None}


def test_a_colleagues_words_never_stand_as_yours(abc):  # noqa: F811
    """Ben's note on his label, his agreement with the AI's and his name as the one who labelled."""
    anna, ben, _carol = abc
    _book(anna, ben)
    for p in (anna, ben):
        _made(p, "K2", at="2026-01-01T00:00:00+00:00")
    with ben:
        profile.add_label(ben.ws, "cb", _passages(ben)[0], "K1", note="Ben's own reason")
        profile.set_label(ben.ws, _lid(ben, "K2", source="model"), "accept", note="Ben agrees because")
    anna.bring_in(ben.send())
    with anna:
        rows = {r["Code"]: r for r in profile.labels_table(anna.ws, "cb")}
        items = {c["code"]: c["items"][0] for c in profile.doc_profile(anna.ws, "cb", _doc(anna))["codes"]}
    assert rows["K1"]["Labelled by"] == "Ben" and rows["K2"]["Labelled by"] == "the AI"
    assert (rows["K2"]["Your decision"], rows["K2"]["Your note"]) == ("accept (Ben)", "Ben agrees because (Ben)")
    assert items["K1"]["added_by"]["name"] == "Ben" == items["K2"]["decided_by"]["name"]
    _decide(anna, "change", MENTIONED)
    with anna:
        it = profile.doc_profile(anna.ws, "cb", _doc(anna))["codes"][0]["items"][0]
    assert it["added_by"]["me"] and it["reason"] == "added by you"


def test_every_export_says_what_colleagues_chose(abc, tmp_path):  # noqa: F811
    anna, ben, _carol = abc
    _book(anna, ben)
    with anna:
        quote = " ".join(anna.ws.scalar("SELECT text FROM passages WHERE passage_id=?", (_passages(anna)[0],)).split()[1:5])
    _label(anna, MAIN, quote=quote)
    _label(ben, MENTIONED)
    _swap(anna, ben)
    with anna:
        assert profile.labels_table(anna.ws, "cb")[0]["Colleagues' choices"] == "Ben: mentioned"
        flexiconc_export.export(anna.ws, tmp_path / "f.sqlite", "cb", embeddings=False)
        got = [s["token_analysis"] for s in flexiconc_export.read_document(tmp_path / "f.sqlite", _doc(anna))["sentence_analyses"]
               if s["token_analysis"]]
        assert [(x["labelled_by"], x["colleagues_choices"]) for x in got] == [("you", "Ben: mentioned")]
        qdpx.export_project(anna.ws, tmp_path / "p.qdpx", "cb")
        import zipfile

        assert "Mixed, your colleagues chose differently: Ben: mentioned" in \
            zipfile.ZipFile(tmp_path / "p.qdpx").read("project.qde").decode()
        assert any("Mixed: Ben: mentioned" in m.note for m in annotate.collect(anna.ws, _doc(anna), layers=("labels",), framework="cb"))


def test_the_directions_own_mixed_is_said_in_other_words(abc):  # noqa: F811
    anna, _ben, _carol = abc
    _book(anna)
    with anna:
        st = codebooks.state_of(anna.ws, "cb")
        codebooks.save(anna.ws, "cb", {**st, "directional": True})
        profile.add_label(anna.ws, "cb", _passages(anna)[0], "K1", direction="mixed")
        assert profile.labels_table(anna.ws, "cb")[0]["Direction"] == "helps and hinders"
        assert _said(anna) is None


@pytest.mark.parametrize("people_", [1, 3])
def test_what_counts_and_how_many_does_not_change(abc, people_):  # noqa: F811
    """The grid and the counts are the same with the Mixed labels worked out or not."""
    anna, ben, carol = abc
    _book(anna, ben, carol)
    _label(anna, MAIN)
    if people_ == 3:
        _label(ben, MENTIONED)
        _swap(*abc)
        _decide(carol, "reject")
        _swap(*abc)
    for p in abc[:people_]:
        with p:
            g = profile.grid(p.ws, "cb")
            n = {c["code"]: c["passages"] for c in g["codes"]}
            codes = profile.doc_profile(p.ws, "cb", _doc(p))["codes"]
            assert {c["code"]: c["passages"] for c in codes if c["passages"]} == n
            assert json.dumps(profile.stats(p.ws, "cb"))


@pytest.mark.parametrize("before", [None, "accept", "reject"])
def test_undo_of_a_change_of_a_colleagues_label_leaves_what_you_had_said(abc, before):  # noqa: F811
    """The page's Undo after Change on Ben's label: *reject* takes your own choice back, then what you said before is said again."""
    anna, ben, _carol = abc
    _book(anna, ben)
    _label(ben, MAIN)
    anna.bring_in(ben.send())
    if before:
        _decide(anna, before)
    was = _said(anna), _counts(anna)
    _decide(anna, "change", MENTIONED)
    assert _said(anna) == {"you": "mentioned", "Ben": "main topic"}
    for d in filter(None, ("reject", before)):
        _decide(anna, d)
    assert (_said(anna), _counts(anna)) == was
