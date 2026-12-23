"""Who chose which label (choices.py): each person's own word on a passage and a code, whoever's file brings it and in whatever
order. Random programs are in test_hunt3_who_chose_random.py."""
from __future__ import annotations

import itertools
import json
import sqlite3
import zipfile

import pytest
from owner_more_helpers import zips
from test_authorship import _same_as_row
from test_hunt1_merge import abc  # noqa: F401  (fixture)
from test_hunt3_renames import _book, _change, _made, _passages
from test_shared_folder import _round, shared_dir  # noqa: F401  (fixture)

from enlens_claims import bundle, choices, codebooks, profile, sharing
from enlens_claims.sync import folder

MAIN, MENTIONED = "main", "mentioned"


@pytest.fixture(autouse=True)
def ticks(monkeypatch):
    """A second goes by between any two acts (what happens within one second has its own tests)."""
    import datetime as dt

    n, start = itertools.count(), dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    for m, name in ((profile, "now"), (codebooks, "now"), (sharing, "_at")):
        monkeypatch.setattr(m, name, lambda *_a: (start + dt.timedelta(seconds=next(n))).isoformat())


def _lid(p, code: str = "K1", pas: int = 0, source: str = "person") -> str:
    return profile.label_id("cb", _passages(p)[pas], code, source)


def _label(p, relevance: str = MAIN, code: str = "K1", pas: int = 0, quote: str | None = None) -> str:
    with p:
        return profile.add_label(p.ws, "cb", _passages(p)[pas], code, relevance=relevance, quote=quote)


def _decide(p, decision: str, relevance: str | None = None, code: str = "K1", source: str = "person", pas: int = 0) -> None:
    with p:
        profile.set_label(p.ws, _lid(p, code, pas, source), decision, relevance=relevance)


def _chosen(p, code: str = "K1", pas: int = 0) -> dict[str, str]:
    """{person: the relevance they chose}, as this copy knows it; '' is the label without a name."""
    with p:
        return {who: c["v"][0] for who, c in choices.read(p.ws._conn(), "cb", _lid(p, code, pas)).items()}


def _counts(p, code: str = "K1", pas: int = 0) -> str | None:
    """The relevance that counts for the passage and the code; None: the passage does not have it."""
    with p:
        got = [r for light in (False, True) for r in profile.effective(p.ws, "cb", light=light)
               if r["code"] == code and r["passage_id"] == _passages(p)[pas]]
    assert len(got) in (0, 2) and len({(r["relevance"], r["source"]) for r in got}) <= 1
    return got[0]["relevance"] if got else None


def _row(p, code: str = "K1", pas: int = 0) -> tuple | None:
    with p:
        r = p.ws.query("SELECT relevance, quote, merged_from FROM labels WHERE label_id=?", (_lid(p, code, pas),))
        return tuple(r[0]) if r else None


def _old(p) -> None:
    """Every label of `p` as an older ENLENS left it: no choices, no note of whom it came from."""
    with p, p.ws.connect() as cx:
        cx.execute("DELETE FROM meta WHERE key >= 'choice:' AND key < 'choice;'")
        cx.execute("DELETE FROM sync_from WHERE kind='row:label'")
        cx.execute("DELETE FROM sync_via WHERE kind='choice'")


def _relabel_in_an_older_version(p, relevance: str, minutes: int) -> None:
    """An older ENLENS writes the row alone."""
    import datetime as dt

    with p, p.ws.connect() as cx:
        at = (dt.datetime.fromisoformat(cx.execute("SELECT created_at FROM labels WHERE label_id=?", (_lid(p),)).fetchone()[0])
              + dt.timedelta(minutes=minutes)).isoformat()
        cx.execute("UPDATE labels SET relevance=?, created_at=? WHERE label_id=?", (relevance, at, _lid(p)))


# ---- each person's word -------------------------------------------------------------------------------------------------------
def test_your_own_label_counts_for_you_and_a_colleagues_is_kept_beside_it(abc):  # noqa: F811
    anna, ben, carol = abc
    _book(anna, ben, carol)
    _label(anna, MAIN)
    _label(ben, MENTIONED)
    anna.bring_in(ben.send())
    ben.bring_in(anna.send())
    both = {anna.id: MAIN, ben.id: MENTIONED}
    assert _chosen(anna) == _chosen(ben) == both
    assert (_counts(anna), _counts(ben)) == (MAIN, MENTIONED) == (_row(anna)[0], _row(ben)[0])
    carol.bring_in(ben.send())      # (through Ben: both)
    assert _chosen(carol) == both


def test_one_persons_later_word_stands_through_whoevers_file_in_every_order(abc):  # noqa: F811
    """Ben labels, changes his mind and changes it again; Anna and Carol pass his labels on. Carol's copy ends the same whatever
    the order of six files, each taken twice."""
    anna, ben, carol = abc
    _book(anna, ben, carol)
    _label(ben, MAIN)
    files = [ben.send()]
    anna.bring_in(files[0])
    _label(anna, MAIN)
    files.append(anna.send())
    _decide(ben, "change", MENTIONED)
    anna.bring_in(ben.send())
    files.append(anna.send())
    empty = carol.send()
    for order in itertools.permutations(files):
        with carol:
            carol.ws = bundle.import_project(empty, carol.home / f"again-{'-'.join(f.stem for f in order)}")
        for f in (*order, *order):
            carol.bring_in(f)
        assert _chosen(carol) == {anna.id: MAIN, ben.id: MENTIONED}, order
        assert _counts(carol) == MENTIONED == _row(carol)[0], order


def test_removing_your_label_takes_away_yours_only(abc, monkeypatch):  # noqa: F811
    anna, ben, carol = abc
    _book(anna, ben, carol)
    _label(anna, MAIN)
    _label(ben, MENTIONED)
    anna.bring_in(ben.send())
    _decide(anna, "reject")
    assert _counts(anna) == MENTIONED       # (Ben's is there; hers she took back)
    ben.bring_in(anna.send())
    assert _counts(ben) == MENTIONED
    monkeypatch.setattr(profile, "now", lambda at=profile.now(): at)
    for _ in range(2):                      # within one second
        _label(anna, MAIN)
        assert _counts(anna) == MAIN
        _decide(anna, "reject")
        assert _counts(anna) == MENTIONED
    carol.bring_in(anna.send())
    assert _counts(carol) == MENTIONED


def test_a_colleagues_label_you_reject_counts_for_them_and_not_for_you(abc):  # noqa: F811
    anna, ben, _carol = abc
    _book(anna, ben)
    _label(ben, MENTIONED)
    anna.bring_in(ben.send())
    _decide(anna, "reject")
    ben.bring_in(anna.send())
    assert (_counts(anna), _counts(ben)) == (None, MENTIONED)
    _decide(anna, "clear")
    assert _counts(anna) == MENTIONED
    _decide(anna, "reject")
    _label(anna, MAIN)                      # and she adds it herself
    assert _counts(anna) == MAIN


def test_your_change_of_a_colleagues_label_is_your_own_choice(abc):  # noqa: F811
    anna, ben, _carol = abc
    _book(anna, ben)
    _label(ben, MENTIONED)
    anna.bring_in(ben.send())
    _decide(anna, "change", MAIN)
    assert _chosen(anna) == {anna.id: MAIN, ben.id: MENTIONED} and _counts(anna) == MAIN
    with anna:
        assert not anna.ws.scalar("SELECT COUNT(*) FROM reviews WHERE item_kind='label'")
    ben.bring_in(anna.send())
    assert (_chosen(ben), _counts(ben)) == ({anna.id: MAIN, ben.id: MENTIONED}, MENTIONED)


def test_your_word_on_the_ais_label_stays_when_a_colleague_adds_one(abc):  # noqa: F811
    anna, ben, _carol = abc
    _book(anna, ben)
    for p in (anna, ben):
        _made(p, "K1", at="2026-01-01T00:00:00+00:00")
    _decide(anna, "change", MENTIONED, source="model")
    _label(ben, MAIN)
    anna.bring_in(ben.send())
    assert _counts(anna) == MENTIONED
    ben.bring_in(anna.send())
    assert _counts(ben) == MAIN


def test_a_colleague_agreed_with_what_the_ai_said_in_their_copy(abc):  # noqa: F811
    """The AI read the passage in both copies, and said another thing in each."""
    anna, ben, _carol = abc
    _book(anna, ben)
    for p, says in ((anna, MENTIONED), (ben, MAIN)):
        _made(p, "K1", at="2026-01-01T00:00:00+00:00")
        with p, p.ws.connect() as cx:
            cx.execute("UPDATE labels SET relevance=?", (says,))
    _decide(ben, "accept", source="model")
    anna.bring_in(ben.send())
    assert _counts(anna) == MAIN == _counts(ben)


def test_a_choice_that_came_without_its_quote_gets_it_from_its_authors_file(abc):  # noqa: F811
    """Carol's file says what Anna chose, and her label's row shows Carol's own, with Carol's quote. In Ben's copy the row shows
    Anna's, the later: never with Carol's quote, and with Anna's own once her file comes."""
    anna, ben, carol = abc
    _book(anna, ben, carol)
    with anna:
        words = anna.ws.scalar("SELECT text FROM passages WHERE passage_id=?", (_passages(anna)[0],)).split()
    carols, annas = " ".join(words[1:6]), " ".join(words[2:8])
    _label(carol, MENTIONED, quote=carols)
    _label(anna, MAIN, quote=annas)
    carol.bring_in(anna.send())
    ben.bring_in(carol.send())
    assert _row(carol)[1].split() == carols.split() and _row(ben)[:2] == (MAIN, None)
    ben.bring_in(anna.send())
    assert _row(ben)[0] == MAIN and _row(ben)[1].split() == annas.split()


# ---- labels from before choices were kept --------------------------------------------------------------------------------------
def test_an_old_label_keeps_its_place_until_you_choose(abc):  # noqa: F811
    anna, ben, carol = abc
    _book(anna, ben, carol)
    _label(anna, MAIN)
    _old(anna)
    assert _chosen(anna) == {} and _counts(anna) == MAIN
    _label(ben, MENTIONED)
    anna.bring_in(ben.send())
    assert _chosen(anna) == {"": MAIN, ben.id: MENTIONED} and _counts(anna) == MAIN
    carol.bring_in(anna.send())             # (it stood in Anna's copy)
    assert _chosen(carol) == {anna.id: MAIN, ben.id: MENTIONED}
    with carol:
        assert {c: x["how"] for c, x in choices.read(carol.ws._conn(), "cb", _lid(carol)).items()} == {anna.id: "copy", ben.id: "own"}
    _decide(anna, "change", MENTIONED)
    assert _chosen(anna) == {anna.id: MENTIONED, ben.id: MENTIONED}
    carol.bring_in(anna.send())
    assert _chosen(carol) == {anna.id: MENTIONED, ben.id: MENTIONED}


def test_the_same_old_label_in_two_copies_writes_nothing_down(abc):  # noqa: F811
    anna, ben, _carol = abc
    _book(anna, ben)
    _label(anna, MAIN)
    ben.bring_in(anna.send())
    _old(anna)
    _old(ben)
    anna.bring_in(ben.send())
    assert _chosen(anna) == {} and _counts(anna) == MAIN


@pytest.mark.parametrize("before", [True, False])
def test_an_older_copy_that_still_has_your_earlier_label_brings_nothing_back(abc, before):  # noqa: F811
    """Ben's older ENLENS took Anna's label and never brings it up to date. His file says nothing about him."""
    anna, ben, _carol = abc
    _book(anna, ben)
    _label(anna, MAIN)
    ben.bring_in(anna.send())
    _old(ben)
    f = ben.send()
    if before:
        anna.bring_in(f)
    _decide(anna, "change", MENTIONED)
    anna.bring_in(f)
    assert _chosen(anna) == {anna.id: MENTIONED} and _counts(anna) == MENTIONED


def test_a_label_set_with_an_older_enlens_is_that_persons_newer_word(abc):  # noqa: F811
    anna, ben, _carol = abc
    _book(anna, ben)
    _label(ben, MAIN)
    anna.bring_in(ben.send())
    _relabel_in_an_older_version(ben, MENTIONED, 5)
    f = ben.send()                          # (sent by either version: the row says it)
    assert _counts(ben) == MENTIONED
    anna.bring_in(f)
    assert _chosen(anna) == {ben.id: MENTIONED} and _counts(anna) == MENTIONED
    ben.bring_in(anna.send())
    assert _chosen(ben) == {ben.id: MENTIONED} and _counts(ben) == MENTIONED


def test_a_label_an_older_enlens_renamed_keeps_who_chose_it(abc):  # noqa: F811
    anna, ben, _carol = abc
    _book(anna, ben)
    _label(ben, MENTIONED)
    anna.bring_in(ben.send())
    _label(anna, MAIN)
    with anna, anna.ws.connect() as cx:     # (as an older version moves a label: the row, and not the choices)
        new = profile.label_id("cb", _passages(anna)[0], "K2", "person")
        cx.execute("UPDATE labels SET label_id=?, code='K2' WHERE label_id=?", (new, _lid(anna)))
        choices.mend(cx)
    assert _chosen(anna, "K2") == {anna.id: MAIN, ben.id: MENTIONED} and _chosen(anna) == {}


# ---- two accounts --------------------------------------------------------------------------------------------------------------
def test_your_two_accounts_are_one_person(abc):  # noqa: F811
    """Ben and Carol are one human. What they say last on either counts on both, a label taken back included."""
    anna, ben, carol = abc
    _book(anna, ben, carol)
    for p in abc:
        _same_as_row(p.ws, carol.id, ben.id)
    _label(ben, MAIN)
    carol.bring_in(ben.send())
    _decide(carol, "change", MENTIONED)
    ben.bring_in(carol.send())
    assert _counts(ben) == _counts(carol) == MENTIONED
    _label(anna, MAIN)
    ben.bring_in(anna.send())
    carol.bring_in(anna.send())
    assert _counts(ben) == _counts(carol) == MENTIONED
    _decide(ben, "reject")
    carol.bring_in(ben.send())
    assert _counts(ben) == _counts(carol) == MAIN      # (Anna's)


# ---- a label's key changes -----------------------------------------------------------------------------------------------------
def test_agreeing_on_one_computer_is_about_what_that_computer_showed(abc):  # noqa: F811
    """Ben and Carol are one human. One agrees with Anna's label before the other's own, earlier choice has come."""
    anna, ben, carol = abc
    _book(anna, ben, carol)
    for p in abc:
        _same_as_row(p.ws, carol.id, ben.id)
    _label(anna, MAIN)
    carol.bring_in(anna.send())
    _label(ben, MENTIONED)
    _decide(carol, "accept")
    ben.bring_in(carol.send())
    carol.bring_in(ben.send())
    assert _counts(ben) == _counts(carol) == MAIN


def test_two_accounts_that_chose_in_one_second_have_one_word():
    """What the row shows and what counts beside reviews are the same choice, in every copy."""
    cs = {p: {"v": [w, "not_stated"], "at": "2026-03-01T00:00:11+00:00", "how": "own"} for p, w in (("p1", MAIN), ("p2", MENTIONED))}
    for both in (cs, dict(reversed(cs.items()))):
        assert choices.shown(both, {"p1", "p2"}) == choices.word(both, [], {"p1", "p2"})["who"] == "p1"


def test_a_label_taken_back_on_both_computers_is_taken_back():
    """Not "this passage does not have the code": there was nobody else's label to say that of."""
    own = {"laptop": {"v": ["main", "not_stated"], "at": "2026-03-01T10:00:00+00:00", "how": "own"}}
    said = [{"who": who, "decision": "reject", "at": f"2026-03-01T10:0{i}:00+00:00", "proposed": None, "corrected": None, "note": None}
            for i, who in ((1, "desk"), (2, "laptop"))]
    assert choices.word(own, said, {"desk", "laptop"}) is None
    theirs = {**own, "ben": {"v": ["main", "not_stated"], "at": "2026-03-01T10:01:30+00:00", "how": "own"}}
    assert choices.word(theirs, said, {"desk", "laptop"})["says"] is None      # (the second was of Ben's)


@pytest.mark.parametrize("source", ["person", "model"])
def test_a_label_rejected_again_within_the_second_is_rejected_in_every_copy(abc, monkeypatch, source):  # noqa: F811
    anna, ben, _carol = abc
    _book(anna, ben)
    if source == "person":
        _label(anna)
    else:
        for p in (anna, ben):
            _made(p, "K1")
    zips(anna, ben)
    monkeypatch.setattr(profile, "now", lambda: "2027-03-01T10:00:00+00:00")
    for decision in ("reject", "clear", "reject"):
        _decide(anna, decision, source=source)
    zips(anna, ben)
    assert [_counts(p) for p in (anna, ben)] == [None, None]


def test_your_own_choice_that_waits_here_does_not_come_back_without_a_name(abc):  # noqa: F811
    """Ben's copy merges K3 into K1 and Anna's choice goes along; in hers Carol's K1 has the place, so it waits under K3."""
    anna, ben, carol = abc
    _book(anna, ben, carol, codes=("K1", "K2", "K3"))
    _label(anna, MAIN, "K3")
    ben.bring_in(anna.send())
    _label(carol, MENTIONED, "K1")
    anna.bring_in(carol.send())
    _change(ben, merge=("K3", "K1"))
    anna.bring_in(ben.send())
    assert "" not in _chosen(anna, "K1") and _chosen(anna, "K3") == {anna.id: MAIN}


@pytest.mark.parametrize("relabel", [False, True])
def test_undoing_a_merge_gives_each_choice_back_to_the_code_it_was_made_for(abc, relabel):  # noqa: F811
    """Anna's K1 goes into K2 by a merge; Ben's own K2 comes to the same passage; the merge is undone."""
    anna, ben, _carol = abc
    _book(anna, ben)
    _label(anna, MAIN, "K1")
    _label(ben, MENTIONED, "K2")
    f = ben.send()
    with anna:
        codes = codebooks.state_of(anna.ws, "cb")["codes"]
    _change(anna, merge=("K1", "K2"))
    anna.bring_in(f)
    assert _chosen(anna, "K2") == {anna.id: MAIN, ben.id: MENTIONED}
    if relabel:
        _decide(anna, "change", MENTIONED, "K2")
    with anna:                              # (as the editor's Undo saves it)
        codebooks.save(anna.ws, "cb", {**codebooks.state_of(anna.ws, "cb"), "codes": codes})
    if relabel:                              # (she chose K2 itself since)
        assert _chosen(anna, "K2") == {anna.id: MENTIONED, ben.id: MENTIONED}
        return
    assert _chosen(anna, "K1") == {anna.id: MAIN} and _chosen(anna, "K2") == {ben.id: MENTIONED}
    assert (_counts(anna, "K1"), _counts(anna, "K2")) == (MAIN, MENTIONED)
    ben.bring_in(anna.send())
    assert _chosen(ben, "K1") == {anna.id: MAIN} and _chosen(ben, "K2") == {ben.id: MENTIONED}


def test_your_own_label_goes_with_a_merge_into_a_code_you_had_taken_back(abc):  # noqa: F811
    """The passage has both codes, and the person took back the one that stays: the other says that it applies."""
    anna, *_ = abc
    _book(anna)
    _label(anna, MENTIONED, "K1")
    _label(anna, MAIN, "K2")
    _decide(anna, "reject", code="K2")
    with anna:
        codes = codebooks.state_of(anna.ws, "cb")["codes"]
    _change(anna, merge=("K1", "K2"))
    assert _counts(anna, "K2") == MENTIONED
    with anna:
        codebooks.save(anna.ws, "cb", {**codebooks.state_of(anna.ws, "cb"), "codes": codes})
    assert (_counts(anna, "K1"), _counts(anna, "K2")) == (MENTIONED, None)


def test_a_removed_document_takes_its_choices_with_it_and_brings_yours_back(abc):  # noqa: F811
    anna, ben, _carol = abc
    _book(anna, ben)
    _label(anna, MAIN)
    ben.bring_in(anna.send())
    with anna:
        doc = _passages(anna)[0].split(":")[0]
        anna.ws.remove_document(doc)
        assert not anna.ws.scalar("SELECT COUNT(*) FROM meta WHERE key LIKE 'choice:%'")
        with anna.ws.connect() as cx:
            cx.execute("DELETE FROM sync_removed")      # (*Bring it back*)
    anna.bring_in(ben.send())
    assert _counts(anna) == MAIN                        # in her copy, without a name, as nobody may write in hers


def test_clearing_a_project_takes_who_chose_along(abc):  # noqa: F811
    anna, *_ = abc
    _book(anna)
    _label(anna, MAIN)
    with anna:
        anna.ws.reset_corpus()
        assert not anna.ws.scalar("SELECT COUNT(*) FROM meta WHERE key LIKE 'choice:%'")


# ---- what leaves a copy ---------------------------------------------------------------------------------------------------------
def _db_of(f, tmp) -> sqlite3.Connection:
    with zipfile.ZipFile(f) as z:
        name = next(n for n in z.namelist() if n.endswith(".db") or n.endswith(".sqlite"))
        z.extract(name, tmp)
    return sqlite3.connect(tmp / name)


def test_who_chose_goes_with_its_codebook_and_says_no_more_than_the_choice(abc, tmp_path):  # noqa: F811
    """A private codebook's choices stay here; what goes says the relevance and the direction, and not a word of the document."""
    anna, *_ = abc
    _book(anna)
    with anna:
        codebooks.create(anna.ws, "secret", "secret", "project", "fresh")
        codebooks.save(anna.ws, "secret", {**codebooks.state_of(anna.ws, "secret"), "codes": [
            {"code": "S", "description": "s", "group": "", "include": "", "exclude": "", "keywords": "", "examples": []}]})
        text = anna.ws.scalar("SELECT text FROM passages WHERE passage_id=?", (_passages(anna)[0],))
        quote = " ".join(text.split()[2:8])
        hidden = profile.add_label(anna.ws, "secret", _passages(anna)[0], "S", quote=quote, note="hush")
        sharing.unshare(anna.ws, [{"kind": "codebook", "key": "secret"}])
    _label(anna, MAIN, quote=quote)
    f = tmp_path / "shared.zip"
    with anna:
        bundle.export_project(anna.ws, f, scope="shared")
    cx = _db_of(f, tmp_path / "out")
    got = dict(cx.execute("SELECT key, value FROM meta WHERE key LIKE 'choice:%'"))
    assert list(got) == [f"choice:label:cb|{_lid(anna)}|{anna.id}"]
    assert set(json.loads(got.popitem()[1])) == {"v", "at", "how"}
    cx.close()
    raw = next((tmp_path / "out").rglob("*.db"), None) or next((tmp_path / "out").rglob("*.sqlite"))
    assert hidden.encode() not in raw.read_bytes() and b"choice:label:secret" not in raw.read_bytes()


def test_the_shared_folder_carries_who_chose_and_nothing_private(abc, shared_dir):  # noqa: F811
    anna, ben, _carol = abc
    _book(anna, ben)
    with anna:
        codebooks.create(anna.ws, "secret", "secret", "project", "fresh")
        codebooks.save(anna.ws, "secret", {**codebooks.state_of(anna.ws, "secret"), "codes": [
            {"code": "S", "description": "s", "group": "", "include": "", "exclude": "", "keywords": "", "examples": []}]})
        hidden = profile.add_label(anna.ws, "secret", _passages(anna)[0], "S")
        sharing.unshare(anna.ws, [{"kind": "codebook", "key": "secret"}])
    for p in (anna, ben):
        with p:
            folder.set_folder(p.ws, str(shared_dir))
    _label(ben, MENTIONED)
    for p in (ben, anna, ben):
        _round(p)
    assert _chosen(anna) == {ben.id: MENTIONED}
    _label(anna, MAIN)
    _round(anna)
    _round(ben)
    assert _chosen(ben) == _chosen(anna) == {anna.id: MAIN, ben.id: MENTIONED}
    _decide(ben, "change", MAIN)            # only the choice changes, and the round notices
    _round(ben)
    _round(anna)
    assert _chosen(anna) == {anna.id: MAIN, ben.id: MAIN}
    for f in shared_dir.rglob("*"):
        if f.is_file():
            blobs = [f.read_bytes()]
            if zipfile.is_zipfile(f):
                with zipfile.ZipFile(f) as z:
                    blobs += [z.read(n) for n in z.namelist()]
            for b in blobs:
                for w in (hidden.encode(), b"label:secret"):
                    assert w not in b, (f, b[max(b.index(w) - 200, 0):b.index(w) + 200])


def test_the_bundled_codebooks_choices_travel_by_the_folder(abc, shared_dir):  # noqa: F811
    from enlens_claims import frameworks

    anna, ben, carol = abc
    fw = frameworks.BUNDLED[0]
    pas = _passages(anna)
    with anna:
        code = next(iter(frameworks.get(fw).codes))
        lid, kept = (profile.add_label(anna.ws, fw, x, code, relevance=MENTIONED) for x in (pas[0], pas[-1]))
    for p in (anna, ben):
        with p:
            folder.set_folder(p.ws, str(shared_dir))
    for p in (anna, ben):
        _round(p)
    with ben:
        assert set(choices.read(ben.ws._conn(), fw, lid)) == {anna.id}
    # and of a document kept out of the folder none leave
    with anna:
        rows = sharing.ProjectRows(anna.ws._conn(), anna.ws.root, {pas[-1].split(":")[0]})
        keys = {i[0] for t, _r, i, _c in rows.scan({"meta"})}
        assert any(lid in str(k) for k in keys) and not any(kept in str(k) for k in keys)
