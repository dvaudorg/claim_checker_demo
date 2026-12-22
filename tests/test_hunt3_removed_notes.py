"""Whoever removes a note, a highlight or a research log entry they had shared chooses whether it also goes from the
colleagues' copies. Kept, it stays there marked as withdrawn, reaches nobody else, does not come back to its author, and
nothing of its words leaves with the mark. By zip, through the shared folder and between one person's two accounts."""
from __future__ import annotations

import json
import sqlite3
import zipfile

import pytest
from test_hunt1_merge import _words, abc  # noqa: F401  (fixture)
from test_hunt15_merge import _state
from test_same_person_sync import _on, anna_and_ben, carols, owner, store_dir  # noqa: F401  (fixtures)
from test_shared_folder import shared_dir  # noqa: F401  (fixture)
from test_storage_space import _round

from enlens_claims import notes, people, researchlog, sharing
from enlens_claims.sync import folder, formats, selfsync

KINDS = ("note", "log")
WORDS = "Ask the harbour master about Tuesday."
TABLE = {"note": ("notes", "note_id"), "log": ("research_log", "entry_id")}


def _make(p, kind: str, shared: bool = True) -> str:
    with p:
        doc = p.ws.scalar("SELECT doc_id FROM documents WHERE length(text) > 60 ORDER BY doc_id LIMIT 1") if kind == "note" else None
    span = _words(p, doc) if doc else None
    with p:
        key = notes.add(p.ws, doc, *span, text=WORDS)["note_id"] if doc else researchlog.add(p.ws, WORDS)["entry_id"]
        if shared:
            sharing.share(p.ws, [{"kind": kind, "key": key}])
    return key


def _remove(p, kind: str, key: str, colleagues: bool | None = None) -> None:
    with p:
        (notes if kind == "note" else researchlog).remove(p.ws, key, colleagues)


def _has(p, kind: str, key: str) -> bool:
    table, col = TABLE[kind]
    with p:
        return bool(p.ws.scalar(f"SELECT 1 FROM {table} WHERE {col}=?", (key,)))


def _unshare(p, kind: str, key: str) -> None:
    with p:
        sharing.unshare(p.ws, [{"kind": kind, "key": key}])


def _zip(p, scope: str):
    from owner_more_helpers import send

    return send(p, scope)


def _in_file(f, tmp_path, sql: str, *args) -> list:
    with zipfile.ZipFile(f) as zf:
        zf.extract("enlens.sqlite", tmp_path / f.stem)
    cx = sqlite3.connect(tmp_path / f.stem / "enlens.sqlite")
    try:
        return cx.execute(sql, args).fetchall()
    finally:
        cx.close()


# ---- by zip ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("scope", ["shared", "all"])
@pytest.mark.parametrize("kind", KINDS)
def test_kept_by_colleagues_it_is_withdrawn_and_reaches_nobody_else(abc, tmp_path, kind, scope):  # noqa: F811
    anna, ben, carol = abc
    key = _make(anna, kind)
    first = _zip(anna, "shared")
    ben.bring_in(first)
    held = _zip(ben, "all")                       # Ben's whole copy, from while it was shared
    _remove(anna, kind, key, False)
    f = _zip(anna, scope)
    ben.bring_in(f)
    assert not _has(anna, kind, key) and _has(ben, kind, key) and _state(ben, kind, key) == "withdrawn"
    # what leaves is the mark alone: no removal, which an earlier version would carry out, and none of its words
    assert _in_file(f, tmp_path, "SELECT state, title, by FROM shares WHERE key=?", key) == [("withdrawn", None, anna.id)]
    assert not _in_file(f, tmp_path, "SELECT 1 FROM sync_removed WHERE key=?", key)
    if scope == "shared":
        with zipfile.ZipFile(f) as zf:
            assert WORDS.encode() not in zf.read("enlens.sqlite")
    # it does not come back to Anna, from Ben's file of now or of then
    for back in (_zip(ben, "all"), held):
        anna.bring_in(back)
        assert not _has(anna, kind, key) and _state(anna, kind, key) == "withdrawn"
    # and Ben's copy, which knows it was taken back, does not pass it on
    carol.bring_in(_zip(ben, "shared"))
    assert not _has(carol, kind, key)


@pytest.mark.parametrize("colleagues", [True, None])
@pytest.mark.parametrize("kind", KINDS)
def test_also_removed_or_nothing_said_it_goes_from_their_copies(abc, kind, colleagues):  # noqa: F811
    anna, ben, _carol = abc
    key = _make(anna, kind)
    ben.bring_in(_zip(anna, "shared"))
    _remove(anna, kind, key, colleagues)
    ben.bring_in(_zip(anna, "shared"))
    assert not _has(anna, kind, key) and not _has(ben, kind, key)


@pytest.mark.parametrize("colleagues", [True, False])
@pytest.mark.parametrize("kind", KINDS)
def test_a_copy_that_had_it_through_someone_else_follows_the_authors_choice(abc, kind, colleagues):  # noqa: F811
    """Carol has Anna's item from Ben's file. Anna's choice reaches her with Anna's own file; that it is withdrawn, with
    Ben's too."""
    anna, ben, carol = abc
    key = _make(anna, kind)
    ben.bring_in(_zip(anna, "shared"))
    carol.bring_in(_zip(ben, "shared"))
    assert _has(carol, kind, key)
    _remove(anna, kind, key, colleagues)
    f = _zip(anna, "shared")
    ben.bring_in(f)
    carol.bring_in(_zip(ben, "shared"))
    assert _has(carol, kind, key)                 # nobody but its author removes it
    if not colleagues:
        assert _state(carol, kind, key) == "withdrawn"
    carol.bring_in(f)
    assert _has(carol, kind, key) is not colleagues


@pytest.mark.parametrize("colleagues", [True, False])
@pytest.mark.parametrize("kind", KINDS)
def test_removed_before_it_was_ever_sent_nobody_learns_what_it_said(abc, tmp_path, kind, colleagues):  # noqa: F811
    anna, ben, _carol = abc
    key = _make(anna, kind)
    _remove(anna, kind, key, colleagues)
    f = _zip(anna, "shared")
    ben.bring_in(f)
    assert not _has(ben, kind, key) and _state(ben, kind, key) == (None if colleagues else "withdrawn")
    if not colleagues:
        with zipfile.ZipFile(f) as zf:
            assert WORDS.encode() not in zf.read("enlens.sqlite")


@pytest.mark.parametrize("colleagues", [True, False, None])
@pytest.mark.parametrize("kind", KINDS)
def test_taken_back_first_and_then_removed(abc, tmp_path, kind, colleagues):  # noqa: F811
    """Asked for, it goes from the copies that kept it, and the file holds none of its words; else they keep it."""
    anna, ben, _carol = abc
    key = _make(anna, kind)
    ben.bring_in(_zip(anna, "shared"))
    _unshare(anna, kind, key)
    ben.bring_in(_zip(anna, "shared"))
    assert _has(ben, kind, key) and _state(ben, kind, key) == "withdrawn"
    _remove(anna, kind, key, colleagues)
    f = _zip(anna, "shared")
    ben.bring_in(f)
    assert _has(ben, kind, key) is not bool(colleagues)
    with zipfile.ZipFile(f) as zf:
        assert WORDS.encode() not in zf.read("enlens.sqlite")
    if colleagues:
        assert _in_file(f, tmp_path, "SELECT title, person_id FROM sync_removed WHERE key=?", key) == [(None, anna.id)]


@pytest.mark.parametrize("kind", KINDS)
def test_a_private_one_is_only_removed_whatever_is_said(abc, tmp_path, kind):  # noqa: F811
    anna, _ben, _carol = abc
    for colleagues in (True, False, None):
        key = _make(anna, kind, shared=False)
        _remove(anna, kind, key, colleagues)
        assert not _has(anna, kind, key) and _state(anna, kind, key) is None
        assert not _in_file(_zip(anna, "shared"), tmp_path, "SELECT 1 FROM shares WHERE key=? UNION ALL SELECT 1 FROM "
                                                            "sync_removed WHERE key=?", key, key)


# ---- the shared folder -----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("before", ["shared", "withdrawn"])
@pytest.mark.parametrize("colleagues", [True, False])
@pytest.mark.parametrize("kind", KINDS)
def test_through_the_shared_folder(abc, shared_dir, kind, colleagues, before):  # noqa: F811
    anna, ben, carol = abc
    for p in (anna, ben):
        with p:
            folder.set_folder(p.ws, str(shared_dir))
    key = _make(anna, kind)
    for p in (anna, ben):
        _round(p)
    assert _has(ben, kind, key)
    if before == "withdrawn":
        _unshare(anna, kind, key)
        for p in (anna, ben):
            _round(p)
    _remove(anna, kind, key, colleagues)
    for p in (anna, ben, anna):
        _round(p)
    assert not _has(anna, kind, key) and _has(ben, kind, key) is not colleagues
    if not colleagues:
        assert _state(ben, kind, key) == "withdrawn"
    with carol:                                   # someone who joins the folder now gets nothing of it
        folder.set_folder(carol.ws, str(shared_dir))
    _round(carol)
    assert not _has(carol, kind, key)


# ---- one person, two accounts ----------------------------------------------------------------------------------------
@pytest.fixture
def linked(carols):  # noqa: F811
    """Anna, and Carol and her laptop, which send each other their private work."""
    anna, carol, laptop = carols
    _on(carol, laptop)
    _on(laptop, carol)
    for p in (carol, laptop, carol, laptop, anna):
        _round(p)
    with laptop:
        assert selfsync.partner(laptop.ws._conn(), people.me()) == carol.id
    return anna, carol, laptop


@pytest.mark.parametrize("colleagues", [True, False])
@pytest.mark.parametrize("where", ["carol", "laptop"])
def test_it_goes_from_both_accounts_of_its_author(linked, where, colleagues):
    """Carol made and shared both; she removes them on the computer that made them, or on her other one."""
    anna, carol, laptop = linked
    keys = {k: _make(carol, k) for k in KINDS}
    for p in (carol, laptop, anna):
        _round(p)
    assert all(_has(p, k, key) for p in (carol, laptop, anna) for k, key in keys.items())
    here = carol if where == "carol" else laptop
    for k, key in keys.items():
        _remove(here, k, key, colleagues)
    for _ in range(2):
        for p in (here, carol, laptop, anna):
            _round(p)
    for k, key in keys.items():
        assert not _has(carol, k, key) and not _has(laptop, k, key)
        assert _has(anna, k, key) is not colleagues
        if not colleagues:
            assert _state(anna, k, key) == "withdrawn"


def test_one_changed_on_the_other_computer_since_stays_there(linked):
    _anna, carol, laptop = linked
    key = _make(carol, "log")
    for p in (carol, laptop):
        _round(p)
    _remove(laptop, "log", key, False)
    with laptop:
        assert [a["removed"] for a in selfsync._asks(laptop.ws._conn()).values()] == ["kept"]
    with carol, carol.ws.connect() as cx:         # (changed after the removal, before it arrives)
        cx.execute("UPDATE research_log SET text='Said otherwise.', edited_at='2999-01-01T00:00:00+00:00' WHERE entry_id=?", (key,))
    for p in (laptop, carol):
        _round(p)
    assert _has(carol, "log", key)


# ---- an earlier version ----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("colleagues", [True, False])
def test_an_earlier_version_on_the_other_computer_stops_sending_and_deletes_nothing(linked, monkeypatch, colleagues):
    """An earlier version reads of the request only the state it knows."""
    anna, carol, laptop = linked
    key = _make(carol, "note")
    for p in (carol, laptop, anna):
        _round(p)
    _remove(laptop, "note", key, colleagues)
    now_, take = selfsync._carry_out, []

    def earlier(ws, asks, them):
        take.extend(asks)
        now_(ws, [{k: a[k] for k in ("kind", "key", "state", "at")} for a in asks], them)

    monkeypatch.setattr(selfsync, "_carry_out", earlier)
    for p in (laptop, carol, carol, anna):         # (the request comes in after the round of the folder: it goes on in the next)
        _round(p)
    assert len(take) == 1
    assert _has(carol, "note", key) and _state(carol, "note", key) == "withdrawn"
    assert _has(anna, "note", key) and _state(anna, "note", key) == "withdrawn"


def test_the_files_need_no_newer_version_than_before(abc, tmp_path):  # noqa: F811
    """The choice adds nothing to what a file asks of the version that reads it."""
    anna, _ben, _carol = abc
    key = _make(anna, "note")
    before = _zip(anna, "shared")
    _remove(anna, "note", key, False)

    def needs(f) -> tuple:
        with zipfile.ZipFile(f) as zf:
            meta = json.loads(zf.read("bundle.json"))
        return formats.of(meta)

    assert needs(_zip(anna, "shared")) == needs(before)
