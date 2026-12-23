"""Where each person's word on a label stands, with whose quote and note: after a document is read again and its passages split or
join, after *Undo* of a change to a colleague's label, and after somebody agreed with a choice that changed later. Random programs
are in test_hunt3_who_chose_random.py."""
from __future__ import annotations

import json
import sqlite3
import zipfile

import pytest
from owner_more_helpers import join_zip, small_project, zips
from test_hunt1_merge import abc  # noqa: F401  (fixture)
from test_hunt3_mixed import _doc, _said, _swap
from test_hunt3_renames import _book, _passages
from test_hunt3_who_chose import MAIN, MENTIONED, _counts, _decide, _label, _lid, _old, ticks  # noqa: F401  (ticks: a fixture)
from test_shared_folder import _round, shared_dir  # noqa: F401  (fixture)
from test_shared_projects import Person

from enlens_claims import choices, flexiconc_export, ingest, mixed, ownership, people, profile, qdpx, reread
from enlens_claims.store import change_config
from enlens_claims.sync import folder

# three words of the first half of the document, and of the second
ANNAS, BENS, CAROLS = "Seawater desalination adds little", "Operators in the study", "The energy needed to desalinate"


def _team(tmp_path, monkeypatch) -> tuple[Person, ...]:
    """Three people, one document, read by an earlier reader."""
    team = anna, *others = [Person(tmp_path, n, monkeypatch) for n in ("Anna", "Ben", "Carol")]
    small_project(anna, tmp_path / "anna-project", keys=("desalination",), reader=1)
    for p in others:
        join_zip(p, anna, tmp_path / f"{p.name}-project")
    return tuple(team)


def _add(p, pas: int, quote: str, relevance: str = MAIN) -> None:
    with p:
        profile.add_label(p.ws, "cb", _passages(p)[pas], "K1", relevance=relevance, quote=quote, note=f"{p.name} on {quote}")


def _read_again(p) -> None:
    with p:
        doc = p.ws.scalar("SELECT doc_id FROM documents")
        if p.ws.scalar("SELECT reader FROM documents") != ingest.READER:
            reread.move(p.ws, doc, p.id)


def _exchange(way: str, team, rounds: int = 2) -> None:
    if way == "zip":
        zips(*team, rounds=rounds)
        return
    for _ in range(rounds + 1):
        for p in team:
            _round(p)
            with p:
                for d in ownership.moves_due(p.ws):
                    ownership.move_now(p.ws, d)


def _held(p, team) -> dict[int, dict[str, str]]:
    """{passage: {person: what they chose}} of K1 in this copy, and that no quote or note stands beside another person's word."""
    names, out = {x.id: x.name for x in team}, {}
    with p:
        for i, pid in enumerate(_passages(p)):
            row = choices.label_row(p.ws._conn(), profile.label_id("cb", pid, "K1", "person"))
            if row is None:
                continue
            cs = choices.read(p.ws._conn(), "cb", row["label_id"])
            out[i] = {names[who]: c["v"][0] for who, c in cs.items()}
            text = p.ws.scalar("SELECT text FROM passages WHERE passage_id=?", (pid,))
            assert row["quote"] in text and row["reason"].endswith(f" on {row['quote']}"), (p.name, i, row["quote"], row["reason"])
            assert row["reason"].split()[0] in {names[who] for who, c in cs.items() if c["at"] == row["created_at"]}, (p.name, i)
    return out


@pytest.mark.parametrize("way", ["zip", "folder"])
@pytest.mark.parametrize("first", [0, 1, 2])
def test_a_passage_that_splits_leaves_each_word_at_its_own_quote(tmp_path, monkeypatch, shared_dir, way, first):  # noqa: F811
    team = anna, ben, carol = _team(tmp_path, monkeypatch)
    _book(anna, ben, carol)
    for p in team if way == "folder" else ():
        with p:
            folder.set_folder(p.ws, str(shared_dir))
    _add(anna, 0, ANNAS)
    _add(ben, 0, BENS, MENTIONED)
    _add(carol, 0, CAROLS)
    _exchange(way, team)
    _read_again(team[first])
    if first:       # (one's own reading, before the owner's)
        _exchange(way, team, 1)
        _read_again(anna)
    _exchange(way, team)
    for p in team:
        _read_again(p)
    _exchange(way, team)
    want = {0: {"Anna": MAIN, "Carol": MAIN}, 1: {"Ben": MENTIONED}}
    assert [_held(p, team) for p in team] == [want] * 3
    _decide(ben, "change", MAIN, pas=1)
    _exchange(way, team)
    assert [_held(p, team) for p in team] == [{**want, 1: {"Ben": MAIN}}] * 3
    for p in team:
        with p:
            assert mixed.places(p.ws, "cb") == {}


@pytest.mark.parametrize("way", ["zip", "folder"])
@pytest.mark.parametrize("order", ["012", "210", "120"])
def test_two_passages_that_join_leave_the_later_word_of_each_person(tmp_path, monkeypatch, shared_dir, way, order):  # noqa: F811
    real = ingest.ingest

    def in_short_passages(ws, *a, **k):
        change_config(ws.root / "config.json", {"passages": {"max_chars": 160, "min_chars": 40}})
        try:
            return real(ws, *a, **k)
        finally:
            change_config(ws.root / "config.json", {"passages": {"max_chars": 1100, "min_chars": 200}})

    monkeypatch.setattr(ingest, "ingest", in_short_passages)
    team = anna, ben, carol = _team(tmp_path, monkeypatch)
    monkeypatch.setattr(ingest, "ingest", real)
    _book(anna, ben, carol)
    for p in team if way == "folder" else ():
        with p:
            folder.set_folder(p.ws, str(shared_dir))

    def words(p, pas: int, n: int) -> str:
        with p:
            return " ".join(p.ws.scalar("SELECT text FROM passages WHERE passage_id=?", (_passages(p)[pas],)).split()[n:n + 3])

    _add(anna, 0, words(anna, 0, 3))
    _add(ben, 1, words(ben, 1, 6), MENTIONED)
    _add(anna, 2, words(anna, 2, 0))
    _add(carol, 1, words(carol, 1, 3))
    _add(ben, 0, words(ben, 0, 0))
    _exchange(way, team)
    for i in order:
        _read_again(team[int(i)])
        _exchange(way, [team[int(j)] for j in order], 1)
    _exchange(way, team)
    assert [_held(p, team) for p in team] == [{0: {"Anna": MAIN, "Ben": MAIN, "Carol": MAIN}, 1: {"Anna": MAIN}}] * 3
    for p in team:
        with p:
            assert mixed.places(p.ws, "cb") == {}


def test_a_review_that_came_with_a_record_without_a_place_stands_once(tmp_path, monkeypatch):
    """A colleague read the document again first, and their file holds the label that has no place any more with its reviews."""
    team = anna, ben, carol = _team(tmp_path, monkeypatch)
    _book(anna, ben, carol)
    _add(anna, 0, ANNAS)
    zips(*team)
    _decide(carol, "reject")
    with anna, anna.ws.connect() as cx:         # (the words of the quote are not in the new reading)
        cx.execute("UPDATE labels SET quote='words that stand nowhere'")
    zips(*team)
    for p in (ben, carol):
        with p, p.ws.connect() as cx:
            cx.execute("UPDATE labels SET quote='words that stand nowhere'")
    _read_again(anna)
    ben.bring_in(anna.send())
    _read_again(ben)
    with ben:
        assert ben.ws.scalar("SELECT COUNT(*) FROM reviews WHERE item_kind='label'") == 1


def _row(p, code: str = "K1", pas: int = 0) -> tuple:
    with p:
        r = choices.label_row(p.ws._conn(), _lid(p, code, pas))
    return tuple(r[c] for c in ("relevance", "quote", "start", "end", "reason"))


@pytest.mark.parametrize("again", [False, True])
def test_undo_of_a_change_gives_the_colleagues_quote_place_and_note_back(abc, again):  # noqa: F811
    anna, ben, carol = abc
    _book(anna, ben, carol)
    with carol:
        text = carol.ws.scalar("SELECT text FROM passages WHERE passage_id=?", (_passages(carol)[0],))
        quote = " ".join(text.split("\n")[0].split()[1:5])
        profile.add_label(carol.ws, "cb", _passages(carol)[0], "K1", quote=quote, note="Carol's why")
    anna.bring_in(carol.send())
    was = _row(anna)
    assert was[1] == quote and was[2] is not None and was[4] == "Carol's why"
    _decide(anna, "change", MENTIONED)
    assert _row(anna)[4] != "Carol's why"
    f = anna.send()
    _decide(anna, "reject")                     # (*Undo*, and *Remove my label*)
    assert _row(anna) == was and _said(anna) is None
    if again:                                   # (she takes that back too: her own word stands, then goes again)
        _decide(anna, "clear")
        assert _row(anna)[0] == MENTIONED and _counts(anna) == MENTIONED
        _decide(anna, "reject")
        assert _row(anna) == was
    ben.bring_in(f)                             # a third person, by her files first
    ben.bring_in(anna.send())
    ben.bring_in(carol.send())
    assert _row(ben) == was
    anna.bring_in(ben.send())
    anna.bring_in(carol.send())
    assert _row(anna) == was


def test_a_copys_own_notes_of_quotes_never_leave_it(abc):  # noqa: F811
    anna, ben, carol = abc
    _book(anna, ben, carol)
    with carol:
        profile.add_label(carol.ws, "cb", _passages(carol)[0], "K1", note="Carol's own reason")
    anna.bring_in(carol.send())
    _decide(anna, "change", MENTIONED)
    with anna:
        assert anna.ws.scalar("SELECT COUNT(*) FROM sync_from WHERE kind=?", (choices.SAID,)) == 1
    f = anna.send()
    ben.bring_in(f)
    with ben:
        assert ben.ws.scalar("SELECT COUNT(*) FROM sync_from WHERE kind=? AND fp LIKE '%own reason%'", (choices.SAID,)) == 0


def test_your_own_word_never_differs_from_a_label_without_a_name(abc):  # noqa: F811
    anna, ben, _carol = abc
    _book(anna, ben)
    for code in ("K1", "K2"):
        _label(anna, MAIN, code)
    _old(anna)
    ben.bring_in(anna.send())
    _label(ben, MAIN, pas=1)
    anna.bring_in(ben.send())                   # (she works in a team)
    _decide(anna, "reject")                     # (removed long ago, on an older version)
    _decide(anna, "change", MENTIONED, "K2")
    _old(ben)
    assert (_said(anna), _said(anna, "K2")) == (None, None) and (_counts(anna), _counts(anna, "K2")) == (None, MENTIONED)
    _decide(ben, "change", MENTIONED)
    anna.bring_in(ben.send())                   # a colleague's word against it makes it Mixed, and the box shows all three
    assert _said(anna) == {"you": "not this code", "Ben": "mentioned", "in this copy": "main topic"}


def test_removing_a_document_does_not_look_through_every_setting(abc, monkeypatch):  # noqa: F811
    """(It took minutes in a project of thousands of labels.)"""
    anna, ben, _carol = abc
    _book(anna, ben)
    _label(anna)
    run: list[str] = []
    with anna:
        cx = anna.ws._conn()
        cx.set_trace_callback(run.append)
        try:
            anna.ws.remove_document(_doc(anna))
        finally:
            cx.set_trace_callback(None)
        whole = []
        for sql in {s for s in run if s.startswith("DELETE") and "meta" in s}:
            for r in cx.execute("EXPLAIN QUERY PLAN " + sql):
                if r[3].startswith(("SCAN meta", "SCAN m ")) or r[3] == "SCAN m":
                    whole.append((sql, r[3]))
        assert run and not whole
        assert not choices.kept(cx, "cb")


def test_who_agreed_with_a_choice_that_changed_since_is_named_beside_it(abc, tmp_path):  # noqa: F811
    anna, ben, carol = abc
    _book(anna, ben, carol)
    with anna:
        text = anna.ws.scalar("SELECT text FROM passages WHERE passage_id=?", (_passages(anna)[0],)).split()
        profile.add_label(anna.ws, "cb", _passages(anna)[0], "K1", quote=" ".join(text[:4]), note="Anna's first note")
    ben.bring_in(anna.send())
    _decide(ben, "accept")
    with anna:
        profile.add_label(anna.ws, "cb", _passages(anna)[0], "K1", relevance=MENTIONED, quote=" ".join(text[6:9]), note="Anna's later note")
    ben.bring_in(anna.send())
    with ben:
        row, = profile.labels_table(ben.ws, "cb")
        assert (row["Relevance"], row["Labelled by"], row["Colleagues' choices"]) == ("main topic", "you", "Anna: mentioned")
        assert row["Quote"] == "" and "later" not in row["Reason"]
        it, = (x for c in profile.doc_profile(ben.ws, "cb", _doc(ben))["codes"] for x in c["items"])
        assert (it["added_by"]["name"], it["chosen_by"]["name"], it["relevance"], it["quote"]) == ("Anna", "you", MAIN, None)
        out = tmp_path / "ben.db"
        flexiconc_export.export(ben.ws, out, framework="cb", embeddings=False)
        qdpx.export_project(ben.ws, tmp_path / "ben.qdpx", "cb")
    cx = sqlite3.connect(out)
    try:
        told = [x for (t,) in cx.execute("SELECT token_analysis_json FROM sentences WHERE token_analysis_json IS NOT NULL")
                if (x := json.loads(t)) and x.get("code")]
    finally:
        cx.close()
    assert all((x["relevance"], x["labelled_by"]) == ("main", "you") and "note" not in (x.get("reason") or "") for x in told), told
    with zipfile.ZipFile(tmp_path / "ben.qdpx") as z:
        xml = z.read(next(n for n in z.namelist() if n.endswith(".qde"))).decode("utf-8")
    assert "Anna's later note" not in xml and "Anna's first note" not in xml
    _swap(anna, ben, carol)
    with carol:                                 # (Anna's word is the later: hers counts there)
        row, = profile.labels_table(carol.ws, "cb")
        assert (row["Relevance"], row["Labelled by"]) == ("mentioned", "Anna")
    with ben:
        assert people.me() == ben.id


def test_a_document_read_again_takes_its_labels_along_into_the_folder(tmp_path, monkeypatch, shared_dir):  # noqa: F811
    """A colleague puts one's bundles on top of each other: a document of the new reading with labels of the older one, whose
    passages have the same ids, had them on passages they were never given to."""
    team = anna, ben, carol = _team(tmp_path, monkeypatch)
    _book(anna, ben, carol)
    for p in team:
        with p:
            folder.set_folder(p.ws, str(shared_dir))
    _add(ben, 0, BENS)
    _exchange("folder", team)
    _read_again(anna)
    _round(anna)
    _read_again(ben)
    _round(ben)             # (his labels are as Anna's file has them by now)
    bundles = []
    for f in sorted(next(d for d in shared_dir.rglob(ben.id) if d.is_dir()).glob("bundles/*.zip")):
        with zipfile.ZipFile(f) as z:
            bundles.append(json.loads(z.read("bundle.json")))
    was = None
    for b in bundles:
        for d in b["documents"]:
            if was and d["text_fp"] != was:
                assert [i["key"] for i in b["items"]] == ["cb"]
            was = d["text_fp"]
    assert was != bundles[0]["documents"][0]["text_fp"]
    _exchange("folder", team)
    assert [_held(p, team) for p in team] == [{1: {"Ben": MAIN}}] * 3
