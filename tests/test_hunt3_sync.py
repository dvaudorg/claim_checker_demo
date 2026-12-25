"""How two copies of a project come together: judgements on a version that goes, instructions that are empty or no JSON,
numbers that are not taken, whose each version of a check or a set of themes is, and when one takes another's place."""
from __future__ import annotations

import itertools
import json
import sqlite3
import zipfile

import pytest
from owner_helpers import add_doc
from owner_more_helpers import join_zip
from test_authorship import _forge
from test_hunt1_merge import abc  # noqa: F401  (fixture)
from test_hunt2_sync import (
    CLAIM,
    _copy_of,
    _excerpt,
    _name_theme,
    _note,
    _notes_of,
    _shared_check,
    _themes_of,
)
from test_hunt15_merge import _theme_run
from test_shared_folder import _round, shared_dir  # noqa: F401  (fixture)
from test_shared_projects import Person

from enlens_claims import (
    bundle,
    claimcheck,
    codebooks,
    judgements,
    notes,
    ownership,
    people,
    sharing,
    sync,
    themes,
)
from enlens_claims.llm import BaselineBackend
from enlens_claims.sync import folder, versions
from enlens_claims.sync.fingerprints import _canon, _fingerprints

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


# ---- instructions of a task: empty, or no JSON ---------------------------------------------------------------------------------
def _task(p, hid: str) -> str:
    """An answered reading of the check's first excerpt, with the passage in its instructions."""
    cid, pg = _excerpt(p, hid)
    tid = f"reread:{cid}:{pg}:1"
    with p, p.ws.connect() as cx:
        cx.execute("INSERT INTO tasks(task_id, kind, model, payload_json, status) VALUES (?,?,?,?,?)",
                   (tid, "reread", "m", json.dumps({"passages": [{"passage_id": pg}]}), "done"))
    return tid


@pytest.mark.parametrize("payload", [None, "", "{}", "null", "[]", '{"kept_out": true}'])
def test_instructions_that_name_nothing_are_for_no_ai(abc, tmp_path, payload):  # noqa: F811
    """A task whose instructions came empty, or as the mark that they were taken out, names no document: that is no ground to
    let Claude read what it was about. Where this copy has the task's own instructions, they stay and decide."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    tid = _task(ben, hid)
    _note(ben, hid, "b1")
    whole = ben.send()
    emptied = _forge(whole, tmp_path / "emptied.zip", ("UPDATE tasks SET payload_json=? WHERE task_id=?", (payload, tid)))

    def access(p):
        with p:
            return p.ws.scalar("SELECT access FROM tasks WHERE task_id LIKE 'reread:%'")

    anna.bring_in(emptied)
    assert access(anna) == "none"
    carol.bring_in(whole)
    assert access(carol) == "cloud"
    _note(ben, hid, "b2")
    carol.bring_in(_forge(ben.send(), tmp_path / "again.zip", ("UPDATE tasks SET payload_json=? WHERE task_id=?",
                                                              (payload, tid))))
    kept = payload in (None, '{"kept_out": true}')
    assert access(carol) == ("cloud" if kept else "none")


def test_search_words_name_no_document_and_stay_open_to_claude(abc):  # noqa: F811
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    cid, _pg = _excerpt(ben, hid)
    with ben, ben.ws.connect() as cx:
        cx.execute("INSERT OR REPLACE INTO tasks(task_id, kind, model, payload_json, status) VALUES (?, 'expand', 'm', "
                   "'{\"claim\": \"x\"}', 'done')", (f"expand:{cid}",))
    _note(ben, hid, "b1")
    carol.bring_in(ben.send())
    with carol:
        assert carol.ws.scalar("SELECT access FROM tasks WHERE task_id=?", (f"expand:{cid}",)) == "cloud"


@pytest.mark.parametrize("kept_out", [set(), {"d0a1b2c3d4e5"}, {"dffffffffff0"}])
def test_instructions_that_are_no_json_never_go_into_the_folder(kept_out):
    """What they name cannot be told, so none of their words go: also when no document is kept out, or only another one."""
    whole = {"passages": [{"passage_id": "d1:0001", "text": "a public passage"}]}
    got = folder._keep_words_out({"tasks": [
        {"task_id": "reread:c1a2b3c4:d0a1b2c3d4e5:12:1", "payload_json": "the mayor's zebrafish permit, in words"},
        {"task_id": "reread:c1a2b3c4:d1:1:1", "payload_json": json.dumps(whole)},
        {"task_id": "expand:c1a2b3c4", "payload_json": None}]}, kept_out)["tasks"]
    assert [json.loads(t["payload_json"] or "null") for t in got] == [{"kept_out": True}, whole, None]


# ---- numbers that are not taken ------------------------------------------------------------------------------------------------
def test_the_roles_list_ignores_a_row_numbered_0(abc):  # noqa: F811
    """A merge takes a role from number 1 on; a row numbered 0 in one copy only made that copy see another team."""
    anna, ben, _carol = abc
    with anna, anna.ws.connect() as cx:
        cx.execute("INSERT INTO roles(person, by, owner_seq, n, role, grant) VALUES (?, ?, 1, 0, 'co', 'g')", (ben.id, anna.id))
        assert ben.id not in ownership.roles(cx)
        cx.execute("UPDATE roles SET n=1")
        assert ownership.roles(cx)[ben.id]["role"] == "co"


@pytest.mark.parametrize("numbers, said", [
    ([2 ** 53, 2 ** 53 + 1, 2 ** 62], "3 changes in Ben's file were refused: their number was too high."),
    ([2 ** 60], "1 change in Ben's file was refused: its number was too high."),
    ([None, -1], None),
])
def test_the_report_says_how_many_changes_had_too_high_a_number(abc, tmp_path, numbers, said):  # noqa: F811
    anna, ben, carol = abc
    rows = [("INSERT INTO canon(doc, by, n) VALUES (?, ?, ?)", (f"dforged{i}", carol.id, n)) for i, n in enumerate(numbers)]
    rep = anna.bring_in(_forge(ben.send(), tmp_path / "high.zip", *rows))
    assert [x for x in rep["lines"] if "number" in x] == ([said] if said else [])
    with anna:
        assert not anna.ws.scalar("SELECT COUNT(*) FROM canon WHERE doc LIKE 'dforged%'")


# ---- whose version it is --------------------------------------------------------------------------------------------------------
KINDS = ("check", "themes")


def _made(kind: str, p, *others) -> str:
    """`p` makes and shares a check or a set of themes; the others take it."""
    with p:
        key = _theme_run(p.ws) if kind == "themes" else claimcheck.check_hypothesis(p.ws, CLAIM, BaselineBackend(), "baseline", k=3)
        sharing.share(p.ws, [{"kind": kind, "key": key}])
    for o in others:
        o.bring_in(p.send())
    return key


def _say(p, kind: str, key: str, text: str) -> None:
    """The person changes the version `key` of their copy so that it says `text`."""
    if kind == "check":
        return _note(p, key, text)
    _name_theme(p, key, text)


def _held(p, kind: str, key: str) -> tuple[str | None, dict[str, str]]:
    """(what the unit itself says, {what each version beside it says: whose the copy says it is})."""
    says = _notes_of(p, key) if kind == "check" else _themes_of(p, key)
    with p:
        names = {k: c["name"] for k, c in sync.copies_of(p.ws, kind, settled=True).items() if c["of"] == key}
    return says.get(key), {says[k]: n for k, n in names.items() if k in says}


def _beside(p, kind: str, key: str, text: str) -> str:
    """The id of the version beside `key` that says `text`."""
    says = _notes_of(p, key) if kind == "check" else _themes_of(p, key)
    return next(k for k, t in says.items() if t == text and k != key)


def _noted(p, kind: str, key: str) -> str | None:
    """Whose version `p`'s copy notes the unit to be, while it is as it was taken."""
    with p:
        cx = p.ws._conn()
        r = cx.execute("SELECT fp, person FROM sync_from WHERE kind=? AND key=?", (kind, key)).fetchone()
        return r[1] if r and r[0] == _fingerprints(cx)(versions.unit_of(cx, kind, key), _canon(cx))[0] else None


def _marks(cx) -> dict[tuple[str, str], str | None]:
    """{the unit: whose version its mark says it is}."""
    return {k: m and m[0] for k, m in versions.marks_of(cx).items()}


def _dan(source, tmp_path, monkeypatch) -> Person:
    """A fourth person, whose copy is made from `source`'s zip."""
    dan = Person(tmp_path, "Dan", monkeypatch)
    join_zip(dan, source, tmp_path / "dan-project")
    return dan


def _without_marks(p, tmp_path):
    """What `p` sends, as an ENLENS version that does not know the marks sends it."""
    f = p.send()
    return _forge(f, tmp_path / f"unmarked-{f.name}",
                  ("DELETE FROM sync_seen WHERE kind LIKE 'from:%' OR kind LIKE 'said:%'", ()))


@pytest.mark.parametrize("kind", KINDS)
def test_an_unchanged_version_is_passed_on_as_its_authors(abc, tmp_path, monkeypatch, kind):  # noqa: F811
    """Carol has Anna's check from Ben alone, as he changed it, and changed nothing. In her file it is his, "via Carol"; once she changed it, it
    is hers; and an older ENLENS version, which does not say, sends it as her own."""
    anna, ben, carol = abc
    key = _made(kind, anna, ben)
    _say(anna, kind, key, "a1")
    _say(ben, kind, key, "b1")
    carol.bring_in(ben.send())
    assert _held(carol, kind, key)[0] == "b1"
    unmarked = _without_marks(carol, tmp_path)
    anna.bring_in(carol.send())
    assert _held(anna, kind, key) == ("a1", {"b1": "Ben"})
    with anna:
        assert [tuple(r) for r in anna.ws.query("SELECT author, via FROM sync_via WHERE kind=?", (f"{kind}-copy",))] == \
            [(ben.id, carol.id)]
    anna.bring_in(ben.send())                         # his own file says the same: no longer "via" anyone
    with anna:
        assert not anna.ws.scalar("SELECT COUNT(*) FROM sync_via WHERE kind=?", (f"{kind}-copy",))
    _say(carol, kind, key, "c1")
    anna.bring_in(carol.send())
    assert _held(anna, kind, key)[1]["c1"] == "Carol"
    dan = _dan(anna, tmp_path, monkeypatch)
    with dan, dan.ws.connect() as cx:                 # (a copy that never saw Ben's own file, with a check of its own)
        cx.execute("DELETE FROM sync_copies WHERE kind=?", (kind,))
        cx.execute("DELETE FROM hypotheses WHERE hyp_id != ?", (key,))
        cx.execute("DELETE FROM theme_runs WHERE run_id != ?", (key,))
    _say(dan, kind, key, "d1")
    dan.bring_in(unmarked)
    assert _held(dan, kind, key)[1] == {"b1": "Carol"}


@pytest.mark.parametrize("kind", KINDS)
def test_a_waiting_version_its_keeper_changed_goes_out_as_the_keepers(abc, kind):  # noqa: F811
    anna, ben, carol = abc
    key = _made(kind, anna, ben, carol)
    for p, text in ((anna, "a1"), (ben, "b1"), (carol, "c1")):
        _say(p, kind, key, text)
    ben.bring_in(carol.send())
    anna.bring_in(ben.send())
    assert _held(anna, kind, key) == ("a1", {"b1": "Ben", "c1": "Carol"})
    _say(ben, kind, _beside(ben, kind, key, "c1"), "b on c1")
    anna.bring_in(ben.send())
    assert _held(anna, kind, key)[1]["b on c1"] == "Ben"


@pytest.mark.parametrize("kind", KINDS)
def test_a_version_that_says_what_the_check_says_makes_it_the_makers_for_good(abc, tmp_path, kind):  # noqa: F811
    """Carol's copy holds Anna's a1 from a file that does not say whose it is: Ben's, as far as she can tell. Anna's file, or
    a file with her mark, says the same: it is hers, and no other file changes that back."""
    anna, ben, carol = abc
    key = _made(kind, anna, ben, carol)
    _say(anna, kind, key, "a1")
    ben.bring_in(anna.send())
    unmarked = _without_marks(ben, tmp_path)
    for says_so in (anna.send(), ben.send()):
        with carol, carol.ws.connect() as cx:
            cx.execute("DELETE FROM sync_from WHERE kind=?", (kind,))
        carol.bring_in(unmarked)
        with carol, carol.ws.connect() as cx:         # (as if his file had brought it)
            cx.execute("INSERT OR REPLACE INTO sync_from(kind, key, fp, person, at) VALUES (?,?,?,?,'x')",
                       (kind, key, _fingerprints(cx)(versions.unit_of(cx, kind, key), _canon(cx))[0], ben.id))
        assert _noted(carol, kind, key) == ben.id
        carol.bring_in(says_so)
        assert _noted(carol, kind, key) == anna.id
        carol.bring_in(unmarked)
        assert _noted(carol, kind, key) == anna.id


@pytest.mark.parametrize("kind", KINDS)
def test_a_copy_made_from_a_colleagues_zip_knows_whose_each_version_is(abc, tmp_path, monkeypatch, kind):  # noqa: F811
    """Dan's copy is made from Carol's project, whose version of Anna's check is her own, with Anna's and Ben's beside it. He
    changes nothing, and what he passes on is theirs, not his."""
    anna, ben, carol = abc
    key = _made(kind, anna, ben, carol)
    own = _made(kind, carol)
    for p, text in ((anna, "a1"), (ben, "b1"), (carol, "c1")):
        _say(p, kind, key, text)
    carol.bring_in(anna.send())
    carol.bring_in(ben.send())
    dan = _dan(carol, tmp_path, monkeypatch)
    assert _held(dan, kind, key) == ("c1", {"a1": "Anna", "b1": "Ben"})
    assert _noted(dan, kind, key) == _noted(dan, kind, own) == carol.id
    assert _noted(dan, kind, _beside(dan, kind, key, "a1")) == anna.id
    eve = Person(tmp_path, "Eve", monkeypatch)
    join_zip(eve, anna, tmp_path / "eve-project")
    _say(eve, kind, key, "e1")
    eve.bring_in(dan.send())
    assert _held(eve, kind, key) == ("e1", {"b1": "Ben", "c1": "Carol"})   # (hers was built on a1)
    with dan:                                         # a check Dan made himself has no note of anyone
        assert not dan.ws.scalar("SELECT COUNT(*) FROM sync_from WHERE kind=? AND person=?", (kind, dan.id))


@pytest.mark.parametrize("kind", KINDS)
def test_a_shared_zip_says_nothing_of_a_check_that_is_not_shared(abc, tmp_path, kind):  # noqa: F811
    anna, ben, _carol = abc
    key = _made(kind, anna, ben)
    with ben:
        assert ben.ws.scalar("SELECT COUNT(*) FROM sync_seen WHERE kind=? AND key=?", (f"from:{kind}", key)) == 1

    def marks(state) -> int:
        with ben:
            f = tmp_path / f"{state}.zip"
            bundle.export_project(ben.ws, f, scope="shared")
        with zipfile.ZipFile(f) as zf:
            db = tmp_path / f"{state}.sqlite"
            db.write_bytes(zf.read("enlens.sqlite"))
        cx = sqlite3.connect(db)
        n = cx.execute("SELECT COUNT(*) FROM sync_seen WHERE key=? AND kind LIKE 'from:%'", (key,)).fetchone()[0]
        cx.close()
        return n

    assert marks("shared") == 1                       # it travels with the check
    with ben, ben.ws.connect() as cx:
        cx.execute("UPDATE shares SET state='private' WHERE kind=? AND key=?", (kind, key))
    assert marks("private") == 0


def test_a_version_stays_its_authors_when_its_document_gets_the_new_reading(abc):  # noqa: F811
    """*Read with the new reader* changes what a check says of its document, not whose version it is."""
    from enlens_claims.sync import readings

    anna, ben, _carol = abc
    hid = _made("check", anna, ben)
    _cid, pg = _excerpt(ben, hid)
    doc = pg.split(":")[0]
    with ben, ben.ws.connect() as cx:
        assert _marks(cx) == {("check", hid): anna.id}
        before = readings.unit_states(cx, doc)
        cx.execute("UPDATE documents SET text=text || ' ', text_fp=NULL WHERE doc_id=?", (doc,))
        readings.remember_move(cx, doc, before)
        assert _marks(cx) == {("check", hid): anna.id}
    assert _noted(ben, "check", hid) == anna.id
    _note(ben, hid, "b1")                             # but his own change makes it his
    assert _noted(ben, "check", hid) is None
    with ben:
        assert _marks(ben.ws._conn()) == {("check", hid): None}


def test_a_mark_is_read_by_the_files_own_reading_of_a_document(abc):  # noqa: F811
    """Ben has another reading of a document than Anna. That his check is still Carol's version is told before his results are
    placed on Anna's reading, where the check says something else."""
    anna, ben, carol = abc
    hid = _made("check", anna, ben, carol)
    _note(anna, hid, "a1")
    _note(carol, hid, "c1")
    ben.bring_in(carol.send())
    _cid, pg = _excerpt(ben, hid)
    doc = pg.split(":")[0]
    from enlens_claims.sync import readings
    from enlens_claims.sync.common import text_fp

    with ben, ben.ws.connect() as cx:
        before = readings.unit_states(cx, doc)
        text = cx.execute("SELECT text FROM documents WHERE doc_id=?", (doc,)).fetchone()[0]
        cx.execute("UPDATE documents SET text=?, text_fp=?, old_fps=? WHERE doc_id=?",
                   (text + " ", text_fp(text + " "), json.dumps([text_fp(text)]), doc))
        readings.remember_move(cx, doc, before)
    rep = anna.bring_in(ben.send())
    assert rep["documents"]["other_reading"]
    assert _held(anna, "check", hid) == ("a1", {"c1": "Carol"})


# ---- when one version takes the place of another --------------------------------------------------------------------------------
@pytest.fixture
def three(abc):  # noqa: F811
    """`three(kind)`: (Anna, Ben, Carol, the check or set of themes Anna made and all three hold)."""
    return lambda kind: (*abc, _made(kind, *abc))


def _take(p, files, order) -> None:
    for i in order:
        p.bring_in(files[i])


def _quiet(rep, kind: str) -> bool:
    r = rep["checks" if kind == "check" else "themes"]
    return not r["clash"] and not r["updated"]


@pytest.mark.parametrize("order", ["01", "10", "0011", "1100", "101", "010"])
@pytest.mark.parametrize("kind", KINDS)
def test_a_version_replaces_the_one_it_was_built_on_in_every_order(three, kind, order):
    """Carol has her own version. Ben built b1 on Anna's a1: whichever file comes first, and however often, b1 stays alone
    beside hers."""
    anna, ben, carol, key = three(kind)
    _say(carol, kind, key, "c1")
    _say(anna, kind, key, "a1")
    files = [anna.send()]
    ben.bring_in(files[0])
    _say(ben, kind, key, "b1")
    files.append(ben.send())
    _take(carol, files, map(int, order))
    assert _held(carol, kind, key) == ("c1", {"b1": "Ben"})
    _say(anna, kind, key, "a2")                       # Anna's next one was not built on b1: it comes
    carol.bring_in(anna.send())
    assert _held(carol, kind, key) == ("c1", {"b1": "Ben", "a2": "Anna"})


@pytest.mark.parametrize("carol_first", [True, False])
@pytest.mark.parametrize("kind", KINDS)
def test_what_a_keeper_made_of_a_waiting_version_replaces_it(three, kind, carol_first):
    """Ben changed the copy he keeps of Carol's version: the result is his, built on hers, also where her own file came."""
    anna, ben, carol, key = three(kind)
    for p, text in ((anna, "a1"), (ben, "b1"), (carol, "c1")):
        _say(p, kind, key, text)
    files = [carol.send()]
    ben.bring_in(files[0])
    _say(ben, kind, _beside(ben, kind, key, "c1"), "b on c1")
    files.append(ben.send())
    _take(anna, files, (0, 1, 0, 1) if carol_first else (1, 0, 1, 0))
    assert _held(anna, kind, key) == ("a1", {"b1": "Ben", "b on c1": "Ben"})   # (two versions of one person, no link: both)
    _say(carol, kind, key, "c2")                      # and hers goes on coming: nothing locks her out
    anna.bring_in(carol.send())
    assert _held(anna, kind, key) == ("a1", {"b1": "Ben", "b on c1": "Ben", "c2": "Carol"})


@pytest.mark.parametrize("kind", KINDS)
def test_a_newer_version_that_came_through_someone_else_counts_as_its_authors_latest(three, kind):
    """Anna has Ben's b2 through Carol. His older file changes nothing; removed, the version does not come back from it; his
    next one comes."""
    anna, ben, carol, key = three(kind)
    _say(anna, kind, key, "a1")
    _say(carol, kind, key, "c1")
    _say(ben, kind, key, "b1")
    older = ben.send()
    _say(ben, kind, key, "b2")
    carol.bring_in(ben.send())
    f = carol.send()
    anna.bring_in(f)
    assert _held(anna, kind, key)[1]["b2"] == "Ben"
    assert _quiet(anna.bring_in(older), kind)
    assert "b1" not in _held(anna, kind, key)[1] and "b2" in _held(anna, kind, key)[1]
    with anna:
        gone = _beside(anna, kind, key, "b2")
        judgements.delete_hypothesis(anna.ws, gone) if kind == "check" else themes.delete_run(anna.ws, gone)
    for f_ in (older, f, ben.send()):
        assert _quiet(anna.bring_in(f_), kind)
        assert "Ben" not in _held(anna, kind, key)[1].values()
    _say(ben, kind, key, "b3")
    anna.bring_in(ben.send())
    assert _held(anna, kind, key)[1]["b3"] == "Ben"


@pytest.mark.parametrize("kind", KINDS)
def test_a_removed_version_hides_what_its_author_had_before_but_no_one_elses_work(three, kind):
    """Carol removes Ben's b1, which he built on Anna's a1. She never saw a1: it comes in when Anna's file brings it."""
    anna, ben, carol, key = three(kind)
    _say(carol, kind, key, "c1")
    _say(anna, kind, key, "a1")
    fa = anna.send()
    ben.bring_in(fa)
    _say(ben, kind, key, "b0")
    older = ben.send()
    _say(ben, kind, key, "b1")
    carol.bring_in(ben.send())
    with carol:
        gone = _beside(carol, kind, key, "b1")
        judgements.delete_hypothesis(carol.ws, gone) if kind == "check" else themes.delete_run(carol.ws, gone)
    for f in (older, ben.send()):
        assert _quiet(carol.bring_in(f), kind)
    assert _held(carol, kind, key) == ("c1", {})
    carol.bring_in(fa)
    assert _held(carol, kind, key) == ("c1", {"a1": "Anna"})


@pytest.mark.parametrize("kind", KINDS)
def test_without_a_link_an_authors_own_file_counts_over_a_relayed_version(three, tmp_path, kind):
    """Carol's file does not say what Ben's b2 was before (an older ENLENS version's does not). Nothing tells that his older
    b1 is older, so his own file counts: b1 takes the place of the relayed b2, a relayed b2 then waits, and his own next
    file puts it right."""
    anna, ben, carol, key = three(kind)
    _say(anna, kind, key, "a1")
    _say(carol, kind, key, "c1")
    _say(ben, kind, key, "b1")
    older = ben.send()
    _say(ben, kind, key, "b2")
    carol.bring_in(ben.send())
    f = carol.send()
    unsaid = _forge(f, tmp_path / "unsaid.zip", ("DELETE FROM sync_seen WHERE kind LIKE 'said:%'", ()))
    unmarked = _forge(f, tmp_path / "unmarked.zip", ("DELETE FROM sync_seen WHERE kind LIKE 'said:%' OR kind LIKE 'from:%'", ()))
    for relay in (unsaid, unmarked):
        anna.bring_in(relay)
        assert _held(anna, kind, key) == ("a1", {"b2": "Ben", "c1": "Carol"})
        anna.bring_in(older)
        assert _held(anna, kind, key) == ("a1", {"b1": "Ben", "c1": "Carol"})
        assert _quiet(anna.bring_in(relay), kind)
        assert _held(anna, kind, key) == ("a1", {"b1": "Ben", "c1": "Carol"})
        anna.bring_in(ben.send())
        assert _held(anna, kind, key) == ("a1", {"b2": "Ben", "c1": "Carol"})
        with anna, anna.ws.connect() as cx:           # (once more from the start, for the other file)
            copy = _beside(anna, kind, key, "b2")
            cx.execute("DELETE FROM sync_seen WHERE key=?", (copy,))
            cx.execute("DELETE FROM sync_copies WHERE key=?", (copy,))
            cx.execute("DELETE FROM sync_from WHERE key=?", (copy,))
            cx.execute("DELETE FROM user_claims WHERE hyp_id=?", (copy,))
            cx.execute("DELETE FROM hypotheses WHERE hyp_id=?", (copy,))
            cx.execute("DELETE FROM theme_runs WHERE run_id=?", (copy,))
            cx.execute("DELETE FROM themes WHERE run_id=?", (copy,))


@pytest.mark.parametrize("kind", KINDS)
def test_a_copy_in_an_older_versions_file_replaces_nothing_that_came_from_its_author(three, tmp_path, kind):
    """Ben changed his copy of Carol's c1, and his ENLENS version does not say so: the result stands under Carol's name. It
    waits for her own file, and does not take the place of what came from her."""
    anna, ben, carol, key = three(kind)
    for p, text in ((anna, "a1"), (ben, "b1"), (carol, "c1")):
        _say(p, kind, key, text)
    ben.bring_in(carol.send())
    anna.bring_in(carol.send())
    _say(ben, kind, _beside(ben, kind, key, "c1"), "b on c1")
    anna.bring_in(_without_marks(ben, tmp_path))
    assert _held(anna, kind, key) == ("a1", {"b1": "Ben", "c1": "Carol"})


@pytest.mark.parametrize("kind", KINDS)
def test_a_file_that_wrongly_claims_all_of_someones_versions_hides_theirs_until_they_change_it(three, tmp_path, kind):
    """What trusting the files costs, as it is. Anna's file says, by a row added by hand, that her version was built on Ben's
    b1: it takes its place in Carol's copy, his unchanged file brings nothing back and the report says why. His next version
    comes in."""
    anna, ben, carol, key = three(kind)
    _say(carol, kind, key, "c1")
    _say(ben, kind, key, "b1")
    fb = ben.send()
    carol.bring_in(fb)
    with ben:
        his = [r[0] for r in ben.ws.query("SELECT fp FROM sync_seen WHERE kind=? AND key=?", (kind, key))]
    _say(anna, kind, key, "a1")
    forged = _forge(anna.send(), tmp_path / "forged.zip",
                    *[("INSERT OR IGNORE INTO sync_seen(kind, key, fp) VALUES (?, ?, ?)", (kind, key, f)) for f in his])
    carol.bring_in(forged)
    assert _held(carol, kind, key) == ("c1", {"a1": "Anna"})
    rep = carol.bring_in(fb)
    assert _held(carol, kind, key) == ("c1", {"a1": "Anna"})
    what = f"“{CLAIM.rstrip(chr(46))}”" if kind == "check" else "a set of themes"
    assert rep["lines"] == [f"Ben's version of {what} is one that Anna's version, which you have, was built on: it did not "
                            "come in."]
    _say(ben, kind, key, "b2")
    carol.bring_in(ben.send())
    assert _held(carol, kind, key) == ("c1", {"a1": "Anna", "b2": "Ben"})


@pytest.mark.parametrize("kind", KINDS)
def test_a_version_whose_file_knows_of_a_later_state_comes_in_beside_the_one_built_on_it(three, kind):
    """Carol built "c on b1" on Ben's b1; meanwhile Ben made b2 and went back to b1. His file says so: b1 is his word of now,
    not an older version. Carol's file, which does not know of that, takes it away again until his next file."""
    anna, ben, carol, key = three(kind)
    for p, text in ((anna, "a1"), (ben, "b1"), (carol, "c1")):
        _say(p, kind, key, text)
    fb = ben.send()
    carol.bring_in(fb)
    _say(carol, kind, _beside(carol, kind, key, "b1"), "c on b1")
    fc = carol.send()
    _take(anna, (fb, fc), (0, 1, 0))
    hers = {"c1": "Carol", "c on b1": "Carol"}
    assert _held(anna, kind, key) == ("a1", hers)
    for text in ("b2", "b1"):
        _say(ben, kind, key, text)
        fb = ben.send()
    for f, his in ((fb, {"b1": "Ben"}), (fb, {"b1": "Ben"}), (fc, {}), (fb, {"b1": "Ben"})):
        anna.bring_in(f)
        assert _held(anna, kind, key) == ("a1", {**hers, **his})


@pytest.mark.parametrize("kind", KINDS)
def test_an_author_who_goes_back_to_an_earlier_version_is_followed(three, kind):
    """b1, b2, b1 again: the file taken last counts. So an older file taken after that puts b2 back, until his next one."""
    anna, ben, _carol, key = three(kind)
    _say(anna, kind, key, "a1")
    files = []
    for text in ("b1", "b2", "b1"):
        _say(ben, kind, key, text)
        files.append(ben.send())
        anna.bring_in(files[-1])
        assert _held(anna, kind, key) == ("a1", {text: "Ben"})
    anna.bring_in(files[1])
    assert _held(anna, kind, key) == ("a1", {"b2": "Ben"})
    anna.bring_in(files[2])
    assert _held(anna, kind, key) == ("a1", {"b1": "Ben"})


def test_a_version_with_work_under_way_stays_with_the_newer_one_beside_it(three):
    from enlens_claims import tasks

    anna, ben, _carol, key = three("check")
    _note(anna, key, "a1")
    _note(ben, key, "b1")
    anna.bring_in(ben.send())
    copy = _beside(anna, "check", key, "b1")
    cid, pg = _excerpt(anna, copy)
    with anna, anna.ws.connect() as cx:
        tasks._insert_task(cx, f"check:{cid}:r2", "check", "opus", {"subject_id": cid, "passages": [{"passage_id": pg}]})
        cx.execute("UPDATE tasks SET queued=1 WHERE task_id=?", (f"check:{cid}:r2",))
    _note(ben, key, "b2")
    for _ in range(2):
        anna.bring_in(ben.send())
        assert _held(anna, "check", key) == ("a1", {"b1": "Ben", "b2": "Ben"})
    with anna, anna.ws.connect() as cx:
        assert cx.execute("SELECT queued FROM tasks WHERE task_id=?", (f"check:{cid}:r2",)).fetchone()[0] == 1
        cx.execute("UPDATE tasks SET queued=0, status='done' WHERE task_id=?", (f"check:{cid}:r2",))
    anna.bring_in(ben.send())
    assert _held(anna, "check", key) == ("a1", {"b2": "Ben"})


@pytest.mark.parametrize("kind", KINDS)
def test_a_waiting_version_you_changed_is_never_replaced(three, kind):
    anna, ben, _carol, key = three(kind)
    _say(anna, kind, key, "a1")
    _say(ben, kind, key, "b1")
    first = ben.send()
    anna.bring_in(first)
    _say(anna, kind, _beside(anna, kind, key, "b1"), "a on b1")
    assert _quiet(anna.bring_in(first), kind)
    _say(ben, kind, key, "b2")
    anna.bring_in(ben.send())
    says = _notes_of(anna, key) if kind == "check" else _themes_of(anna, key)
    assert sorted(says.values()) == ["a on b1", "a1", "b2"]
    ben.bring_in(anna.send())                         # and what Ben makes of it stands beside it
    _say(ben, kind, _beside(ben, kind, key, "a on b1"), "b on that")
    anna.bring_in(ben.send())
    says = _notes_of(anna, key) if kind == "check" else _themes_of(anna, key)
    assert sorted(says.values()) == ["a on b1", "a1", "b on that", "b2"]


@pytest.mark.parametrize("kind", KINDS)
def test_your_own_version_that_came_back_from_a_colleague_gives_way_to_what_they_built_on_it(three, tmp_path, kind):
    """Ben lost his copy and starts again from Anna's: his b1 comes back from Carol, and then what she made of it."""
    anna, ben, carol, key = three(kind)
    for p, text in ((anna, "a1"), (ben, "b1"), (carol, "c1")):
        _say(p, kind, key, text)
    carol.bring_in(ben.send())
    join_zip(ben, anna, tmp_path / "ben-again")
    ben.bring_in(carol.send())
    assert _held(ben, kind, key) == ("a1", {"b1": "you", "c1": "Carol"})
    _say(carol, kind, _beside(carol, kind, key, "b1"), "c on b1")
    ben.bring_in(carol.send())
    assert _held(ben, kind, key) == ("a1", {"c on b1": "Carol", "c1": "Carol"})


@pytest.mark.parametrize("one_person", [True, False])
@pytest.mark.parametrize("kind", KINDS)
def test_two_accounts_of_one_person_are_one_author(three, tmp_path, monkeypatch, kind, one_person):
    """Ben's second computer made b2 on b1. The first one, at b1 again after a change he undid, says nothing newer; from
    another person the same file would bring b1 in (it knows a state that b2's does not)."""
    anna, ben, _carol, key = three(kind)
    _say(anna, kind, key, "a1")
    _say(ben, kind, key, "b1")
    dan = _dan(ben, tmp_path, monkeypatch)
    _say(dan, kind, key, "b2")
    for text in ("b0", "b1"):
        _say(ben, kind, key, text)
        fb = ben.send()
    with anna, anna.ws.connect() as cx:
        if one_person:
            cx.execute("INSERT INTO roles(person, by, owner_seq, n, role, same_as) VALUES (?, ?, 1, 9, 'member', ?)",
                       (dan.id, anna.id, ben.id))
        assert people.group(cx, ben.id) == ({ben.id, dan.id} if one_person else {ben.id})
    anna.bring_in(dan.send())
    anna.bring_in(fb)
    assert _held(anna, kind, key) == ("a1", {"b2": "Dan"} if one_person else {"b2": "Dan", "b1": "Ben"})


@pytest.mark.parametrize("kind", KINDS)
def test_the_states_of_a_version_that_goes_are_kept_only_with_its_authors_own(three, kind):
    """Anna changed her copy of Carol's version until it says what Ben's says. One of the two stays, and what it lists as its own
    earlier states holds Carol's or Ben's, never both: no one built Ben's version on Carol's."""
    anna, ben, carol, key = three(kind)

    def states(says: str) -> set[str]:
        with anna:
            return {r[0] for r in anna.ws.query("SELECT fp FROM sync_seen WHERE key=? AND kind IN (?, ?)",
                                                (_beside(anna, kind, key, says), kind, f"said:{kind}"))}

    _say(anna, kind, key, "a1")
    _say(carol, kind, key, "c1")
    anna.bring_in(carol.send())
    c1 = states("c1")
    _say(ben, kind, key, "b0")
    anna.bring_in(ben.send())
    b0 = states("b0")
    _say(ben, kind, key, "b1")
    anna.bring_in(ben.send())
    shared = b0 & c1                                  # (what Anna sent both of them)
    _say(anna, kind, _beside(anna, kind, key, "c1"), "b1")
    anna.bring_in(ben.send())
    says = _notes_of(anna, key) if kind == "check" else _themes_of(anna, key)
    assert sorted(says.values()) == ["a1", "b1"]
    left = states("b1") - shared
    assert bool(left & c1) != bool(left & b0)


def test_versions_are_told_apart_across_two_readings_of_a_document(three):
    """Ben has another reading of a document than Anna: his b1, placed on hers, is one version however often it comes, his b2
    takes its place, and his older file then changes nothing."""
    from enlens_claims.sync import readings
    from enlens_claims.sync.common import text_fp

    anna, ben, carol, key = three("check")
    _note(anna, key, "a1")
    doc = _excerpt(ben, key)[1].split(":")[0]
    with ben, ben.ws.connect() as cx:
        before = readings.unit_states(cx, doc)
        text = cx.execute("SELECT text FROM documents WHERE doc_id=?", (doc,)).fetchone()[0]
        cx.execute("UPDATE documents SET text=?, text_fp=?, old_fps=? WHERE doc_id=?",
                   (text + " ", text_fp(text + " "), json.dumps([text_fp(text)]), doc))
        readings.remember_move(cx, doc, before)
    files = []
    for text in ("b1", "b2"):
        _note(ben, key, text)
        files.append(ben.send())
    for i, says in ((0, "b1"), (0, "b1"), (1, "b2"), (0, "b2"), (1, "b2")):
        anna.bring_in(files[i])
        assert _held(anna, "check", key) == ("a1", {says: "Ben"})
    _note(carol, key, "c1")                           # and through Anna to Carol, who reads the document as Anna does
    carol.bring_in(anna.send())
    assert _held(carol, "check", key) == ("c1", {"a1": "Anna", "b2": "Ben"})
    for f in files:
        assert _quiet(carol.bring_in(f), "check")
    assert _held(carol, "check", key) == ("c1", {"a1": "Anna", "b2": "Ben"})


# ---- which version is the check, and which wait beside it --------------------------------------------------------------------------
@pytest.fixture
def newcomer(abc, tmp_path, monkeypatch):  # noqa: F811
    """`newcomer()`: Dan, with a copy made before anyone checked anything: a new copy each time."""
    anna, first, n = abc[0], tmp_path / "before-any-check.zip", itertools.count()
    dan = Person(tmp_path, "Dan", monkeypatch)
    with anna:
        bundle.export_project(anna.ws, first)

    def again() -> Person:
        with dan:
            dan.ws = bundle.import_project(first, tmp_path / f"dan-{next(n)}")
        return dan
    return again


def _line(rep, kind: str, made: str, other: str) -> str:
    what = f"the check “{CLAIM.rstrip('.')}”" if kind == "check" else "a set of themes"
    return f"{made} own version of {what} is here now; {other}, which stood in for it, waits beside it."


@pytest.mark.parametrize("kind", KINDS)
def test_a_colleagues_version_waits_beside_the_makers_also_where_you_changed_nothing(three, kind):
    """Carol changed nothing. Ben's version of Anna's check waits beside it, whichever came first, and follows his changes."""
    anna, ben, carol, key = three(kind)
    _say(ben, kind, key, "b1")
    rep = carol.bring_in(ben.send())
    made = "Water prices" if kind == "themes" else None
    assert _held(carol, kind, key) == (made, {"b1": "Ben"})
    assert any(x.startswith("Sync clash: 1 ") and "of which Ben has another version" in x for x in rep["lines"])
    _say(anna, kind, key, "a1")
    carol.bring_in(anna.send())
    assert _held(carol, kind, key) == ("a1", {"b1": "Ben"})
    _say(ben, kind, key, "b2")
    carol.bring_in(ben.send())
    assert _held(carol, kind, key) == ("a1", {"b2": "Ben"})


@pytest.mark.parametrize("kind", KINDS)
def test_the_same_files_in_any_order_end_with_the_makers_version_as_the_check(abc, newcomer, kind):  # noqa: F811
    """Ben never had Anna's check: he built b1 on Carol's c1. Dan takes the three files in every order, then once more: Anna's
    a1 is the check, b1 waits beside it, and c1, which b1 was built on, is gone."""
    anna, ben, carol = abc
    key = _made(kind, anna, carol)
    _say(carol, kind, key, "c1")
    files = [carol.send()]
    ben.bring_in(files[0])
    _say(ben, kind, key, "b1")
    files.append(ben.send())
    _say(anna, kind, key, "a1")
    files.append(anna.send())
    for order in itertools.permutations(range(3)):
        dan = newcomer()
        for again in (order, order[::-1], order):
            _take(dan, files, again)
            assert _held(dan, kind, key) == ("a1", {"b1": "Ben"}), order


@pytest.mark.parametrize("kind", KINDS)
def test_a_version_no_one_built_on_stays_whatever_the_makers_next_ones(abc, newcomer, kind):  # noqa: F811
    """Anna's a1 and a2 and Carol's c1, in every order: a2 | c1. And what Dan's copy then sends does not say that Anna's version
    was built on Carol's, which stood in its place: Ben keeps Carol's."""
    anna, ben, carol = abc
    key = _made(kind, anna, ben, carol)
    files = []
    for p, text in ((anna, "a1"), (carol, "c1"), (anna, "a2")):
        _say(p, kind, key, text)
        files.append(p.send())
    for order in itertools.permutations(range(3)):
        dan = newcomer()
        _take(dan, files, order * 2)
        assert _held(dan, kind, key) == ("a2", {"c1": "Carol"}), order
    dan = newcomer()
    _take(dan, files, (1, 0))
    ben.bring_in(files[1])
    ben.bring_in(dan.send())
    assert _held(ben, kind, key) == ("a1", {"c1": "Carol"})
    dan.bring_in(files[2])
    ben.bring_in(dan.send())
    assert _held(ben, kind, key) == ("a2", {"c1": "Carol"})
    _say(dan, kind, key, "d1")                        # and Dan's own, built on Anna's a2, was not built on Carol's either
    ben.bring_in(dan.send())
    assert _held(ben, kind, key) == ("a2", {"c1": "Carol", "d1": "Dan"})


@pytest.mark.parametrize("kind", KINDS)
def test_the_report_says_that_the_makers_version_took_its_place(abc, newcomer, kind):  # noqa: F811
    anna, _ben, carol = abc
    key = _made(kind, anna, carol)
    _say(carol, kind, key, "c1")
    dan = newcomer()
    rep = dan.bring_in(carol.send())
    assert _held(dan, kind, key) == ("c1", {}) and not rep[f"{'checks' if kind == 'check' else 'themes'}"]["clash"]
    _say(anna, kind, key, "a1")
    rep = dan.bring_in(anna.send())
    assert _line(rep, kind, "Anna's", "Carol's") in rep["lines"]
    assert not any("Sync clash" in x for x in rep["lines"])
    with dan:                                         # the version that was can be compared and restored
        got = dan.ws.query("SELECT label FROM versions WHERE kind=? AND key=? ORDER BY at", (kind, key))
        assert [r[0] for r in got][-1:] == ["before Anna's own version took its place"]
    assert _quiet(dan.bring_in(anna.send()), kind)
    _say(anna, kind, key, "a2")                       # and from then on it is brought up to date as anywhere
    assert dan.bring_in(anna.send())["checks" if kind == "check" else "themes"]["updated"] == 1
    assert _held(dan, kind, key) == ("a2", {"c1": "Carol"})


@pytest.mark.parametrize("kind", KINDS)
def test_a_version_that_stands_in_follows_its_author(abc, newcomer, kind):  # noqa: F811
    """While no version of Anna's is here, Carol's follows her files and an older one changes nothing; someone else's waits,
    unless it was built on hers."""
    anna, ben, carol = abc
    key = _made(kind, anna, ben, carol)
    files = []
    for text in ("c1", "c2"):
        _say(carol, kind, key, text)
        files.append(carol.send())
    dan = newcomer()
    _take(dan, files, (1, 0, 1, 0))
    assert _held(dan, kind, key) == ("c2", {})
    _say(ben, kind, key, "b1")
    dan.bring_in(ben.send())
    assert _held(dan, kind, key) == ("c2", {"b1": "Ben"})
    _say(carol, kind, key, "c3")
    dan.bring_in(carol.send())
    assert _held(dan, kind, key) == ("c3", {"b1": "Ben"})


@pytest.mark.parametrize("kind", KINDS)
def test_the_makers_newer_version_arrives_as_a_version_a_colleague_keeps(abc, newcomer, kind):  # noqa: F811
    """Ben has his own b1 and keeps Anna's a2 beside it. His file alone brings both: a2 is the check, in a copy that had her a1
    and in one that had nothing."""
    anna, ben, carol = abc
    key = _made(kind, anna, ben, carol)
    _say(ben, kind, key, "b1")
    _say(anna, kind, key, "a1")
    carol.bring_in(anna.send())
    _say(anna, kind, key, "a2")
    ben.bring_in(anna.send())
    assert _held(ben, kind, key) == ("b1", {"a2": "Anna"})
    f = ben.send()
    for p in (carol, newcomer()):
        for _ in range(2):
            p.bring_in(f)
            assert _held(p, kind, key) == ("a2", {"b1": "Ben"})
        assert _noted(p, kind, key) == anna.id


@pytest.mark.parametrize("kind", KINDS)
def test_a_copy_made_from_a_colleagues_zip_gets_the_makers_version_as_the_check(three, tmp_path, monkeypatch, kind):
    """Dan's copy is made from Carol's project, whose version of Anna's check is Carol's own. It is no edit of Dan's: Anna's next
    file puts hers in its place, and Carol's waits."""
    anna, _ben, carol, key = three(kind)
    _say(carol, kind, key, "c1")
    dan = _dan(carol, tmp_path, monkeypatch)
    _say(anna, kind, key, "a1")
    dan.bring_in(anna.send())
    assert _held(dan, kind, key) == ("a1", {"c1": "Carol"})


@pytest.mark.parametrize("kind", KINDS)
def test_your_own_edit_stays_the_check_until_its_maker_builds_on_it(abc, newcomer, tmp_path, kind):  # noqa: F811
    """Dan changed the version of Carol's that stood in: it is his edit now, and no file takes its place but one of Anna's own
    that was built on it."""
    anna, ben, carol = abc
    key = _made(kind, anna, ben, carol)
    _say(carol, kind, key, "c1")
    dan = newcomer()
    dan.bring_in(carol.send())
    _say(dan, kind, key, "d1")
    fd = dan.send()
    for p, text in ((anna, "a1"), (carol, "c2")):
        _say(p, kind, key, text)
        dan.bring_in(p.send())
    assert _held(dan, kind, key) == ("d1", {"a1": "Anna", "c2": "Carol"})
    ben.bring_in(fd)                                  # what Ben makes of Dan's waits beside it
    _say(ben, kind, _beside(ben, kind, key, "d1"), "b on d1")
    dan.bring_in(ben.send())
    assert _held(dan, kind, key) == ("d1", {"a1": "Anna", "c2": "Carol", "b on d1": "Ben"})
    with dan:
        his = [r[0] for r in dan.ws.query("SELECT fp FROM sync_seen WHERE kind=? AND key=?", (kind, key))]
    _say(anna, kind, key, "a2")                       # (as if Anna had taken Dan's version over and gone on from it)
    dan.bring_in(_forge(anna.send(), tmp_path / "built.zip", *[
        ("INSERT OR IGNORE INTO sync_seen(kind, key, fp) VALUES (?, ?, ?)", (kind, key, f)) for f in his]))
    assert _held(dan, kind, key)[0] == "a2" and "d1" not in _held(dan, kind, key)[1]


@pytest.mark.parametrize("kind", KINDS)
def test_a_state_you_undid_is_never_what_the_maker_built_on(three, kind):
    """Ben's b1 went out, he went back to Anna's version, and her copy took his file, which says what hers says. He makes b1 again:
    her next version was not built on it, and waits beside it."""
    anna, ben, _carol, key = three(kind)
    _say(anna, kind, key, "a1")
    ben.bring_in(anna.send())
    for text in ("b1", "a1"):
        _say(ben, kind, key, text)
        f = ben.send()
    anna.bring_in(f)
    _say(ben, kind, key, "b1")
    _say(anna, kind, key, "a2")
    ben.bring_in(anna.send())
    assert _held(ben, kind, key) == ("b1", {"a2": "Anna"})


@pytest.mark.parametrize("kind", KINDS)
def test_a_maker_who_goes_back_to_an_earlier_version_is_followed_but_never_over_your_edit(three, kind):
    """a1, a2, a1 again. Ben, who changed nothing, follows; Carol made a change of her own on a1, in the very words of a2: it
    stays, as Anna's version of now is one that came before it."""
    anna, ben, carol, key = three(kind)
    files = []
    for text in ("a1", "a2", "a1"):
        _say(anna, kind, key, text)
        files.append(anna.send())
        ben.bring_in(files[-1])
        assert _held(ben, kind, key) == (text, {})
    carol.bring_in(files[0])
    _say(carol, kind, key, "a2")
    carol.bring_in(files[2])
    assert _held(carol, kind, key) == ("a2", {})


@pytest.mark.parametrize("kind", KINDS)
def test_a_colleague_who_went_back_to_the_makers_version_leaves_nothing_beside_it(three, kind):
    """Ben made b1 and went back to Anna's a1. Whichever file comes first, and whether Anna went on to a2, his b1 is gone."""
    anna, ben, carol, key = three(kind)
    _say(anna, kind, key, "a1")
    files = [anna.send()]
    ben.bring_in(files[0])
    for text in ("b1", "a1"):
        _say(ben, kind, key, text)
        files.append(ben.send())
    _say(anna, kind, key, "a2")
    files.append(anna.send())
    _take(carol, files, (0, 1, 3))
    assert _held(carol, kind, key) == ("a2", {"b1": "Ben"})
    carol.bring_in(files[2])
    assert _held(carol, kind, key) == ("a2", {})


@pytest.mark.parametrize("carol_first", [True, False])
@pytest.mark.parametrize("kind", KINDS)
def test_of_a_makers_two_accounts_the_one_that_shares_the_check_has_its_place(abc, newcomer, kind, carol_first):  # noqa: F811
    """Anna works on two computers (Carol is the second). Each changed the check, neither knowing of the other: the version of
    the account that made it is the check, in either order."""
    anna, _ben, carol = abc
    key = _made(kind, anna, carol)
    _say(anna, kind, key, "a1")
    _say(carol, kind, key, "c1")
    files = [anna.send(), carol.send()]
    dan = newcomer()
    with dan, dan.ws.connect() as cx:
        cx.execute("INSERT INTO roles(person, by, owner_seq, n, role, same_as) VALUES (?, ?, 1, 9, 'member', ?)",
                   (carol.id, anna.id, anna.id))
    _take(dan, files, (1, 0, 1, 0) if carol_first else (0, 1, 0, 1))
    assert _held(dan, kind, key) == ("a1", {"c1": "Carol"})


@pytest.mark.parametrize("kind", KINDS)
def test_a_check_whose_maker_no_one_knows_follows_whoever_built_on_it(three, kind):
    """As before 0.18: a version built on the one here takes its place, whoever made it; another comes in beside."""
    anna, ben, carol, key = three(kind)
    _say(ben, kind, key, "b1")
    f = ben.send()
    with carol, carol.ws.connect() as cx:
        cx.execute("UPDATE shares SET owner=NULL, by=NULL WHERE key=?", (key,))
    carol.bring_in(f)
    assert _held(carol, kind, key) == ("b1", {})
    _say(anna, kind, key, "a1")
    carol.bring_in(anna.send())
    assert _held(carol, kind, key) == ("b1", {"a1": "Anna"})


@pytest.mark.parametrize("kind", KINDS)
def test_a_check_you_removed_does_not_come_back_as_anyones(three, kind):
    anna, ben, carol, key = three(kind)
    with carol:
        judgements.delete_hypothesis(carol.ws, key) if kind == "check" else themes.delete_run(carol.ws, key)
    _say(ben, kind, key, "b1")
    _say(anna, kind, key, "a1")
    for p in (ben, anna, ben):
        carol.bring_in(p.send())
        assert _held(carol, kind, key) == (None, {})


def _standing_in(anna, carol, dan) -> tuple[str, str, str, str]:
    """Dan has Carol's c1 of Anna's check. (the check, its part, two of its passages)."""
    key = _made("check", anna, carol)
    _note(carol, key, "c1")
    dan.bring_in(carol.send())
    with dan:
        cid = dan.ws.scalar("SELECT claim_id FROM user_claims WHERE hyp_id=?", (key,))
        pgs = [r[0] for r in dan.ws.query("SELECT passage_id FROM verifications WHERE subject_id=? ORDER BY passage_id", (cid,))]
    return key, cid, *pgs[:2]


def test_what_hangs_on_a_version_goes_with_it_when_the_makers_takes_its_place(abc, newcomer):  # noqa: F811
    """Judgements (Dan's and Carol's), a second opinion, the tasks and their answers: all that was Carol's version's stands on her
    version still, under its new id, and what Dan judged there holds on Anna's too. Nothing is left without its check."""
    anna, _ben, carol = abc
    dan = newcomer()
    key, cid, p1, p2 = _standing_in(anna, carol, dan)
    with dan:
        claimcheck.set_judgement(dan.ws, cid, p1, "refutes", note="not so")
    with carol, carol.ws.connect() as cx:
        cx.execute("INSERT INTO second_opinions(subject_id, passage_id, model, verdict) VALUES (?,?,'m','supports')", (cid, p1))
        cx.execute("INSERT INTO tasks(task_id, kind, model, payload_json, status) VALUES (?, 'reread', 'm', ?, 'done')",
                   (f"reread:{cid}:{p1}:1", json.dumps({"subject_id": cid, "passages": [{"passage_id": p1}]})))
        cx.execute("INSERT INTO results(task_id, attempt, kind, raw_json, valid) VALUES (?, 1, 'reread', '{}', 1)",
                   (f"reread:{cid}:{p1}:1",))
    with carol:
        claimcheck.set_judgement(carol.ws, cid, p2, "supports")
    dan.bring_in(carol.send())
    _note(anna, key, "a1")
    dan.bring_in(anna.send())
    assert _held(dan, "check", key) == ("a1", {"c1": "Carol"})
    hers = _beside(dan, "check", key, "c1")
    mark = hers[len(key):]
    with dan:
        def rows(sql, *args):
            return [tuple(r) for r in dan.ws.query(sql, args)]

        assert rows("SELECT claim_id FROM user_claims WHERE hyp_id=?", hers) == [(cid + mark,)]
        said = [(p1, dan.id, "refutes", "not so"), (p2, carol.id, "supports", None)]
        for part in (cid, cid + mark):
            assert sorted(rows("SELECT passage_id, person_id, verdict, note FROM judgements WHERE claim_id=?", part)) == sorted(said)
            assert rows("SELECT passage_id, user_verdict FROM verifications WHERE subject_id=? AND user_verdict IS NOT NULL "
                        "ORDER BY passage_id", part) == sorted([(p1, "refutes"), (p2, "supports")])
        assert rows("SELECT subject_id FROM second_opinions") == [(cid + mark,)]
        (task, payload), = rows("SELECT task_id, payload_json FROM tasks WHERE kind='reread'")
        assert task == f"reread:{cid}{mark}:{p1}:1" and json.loads(payload)["subject_id"] == cid + mark
        assert rows("SELECT task_id FROM results WHERE kind='reread'") == [(task,)]
        cx = dan.ws._conn()
        read = [rows("SELECT passage_id, quote, page FROM verifications WHERE subject_id=? ORDER BY 1", part) for part in
                (cid, cid + mark)]
        assert read[0] == read[1] and len(read[0]) > 1  # (their excerpts' own ids never meet)
        assert not rows("SELECT claim_id FROM judgements WHERE claim_id NOT IN (SELECT claim_id FROM user_claims)")
        assert not rows("SELECT ver_id FROM verifications WHERE subject_id NOT IN (SELECT claim_id FROM user_claims)")
        assert not rows("SELECT key FROM sync_seen WHERE kind LIKE '%check' AND key NOT IN (SELECT hyp_id FROM hypotheses)")
        assert sharing.state(cx, "check", key)["owner"] == anna.id == sharing.state(cx, "check", hers)["owner"]
        assert not sharing.state(cx, "check", hers)["mine"]
        assert _marks(cx) == {("check", key): anna.id, ("check", hers): carol.id}
        claimcheck.hypothesis_result(dan.ws, key), claimcheck.hypothesis_result(dan.ws, hers)
        # to remove her version takes everything of it, and nothing of Anna's
        judgements.delete_hypothesis(dan.ws, hers)
        assert not [t for t in ("user_claims", "judgements", "second_opinions") if rows(
            f"SELECT 1 FROM {t} WHERE {'subject_id' if t == 'second_opinions' else 'claim_id'}=?", cid + mark)]
        assert len(rows("SELECT 1 FROM judgements WHERE claim_id=?", cid)) == 2
    assert _quiet(dan.bring_in(carol.send()), "check")
    assert _held(dan, "check", key) == ("a1", {})     # (what she removed stays removed)


def test_a_set_of_themes_that_stood_in_keeps_its_passages_and_its_tasks(abc, newcomer):  # noqa: F811
    anna, _ben, carol = abc
    key = _made("themes", anna, carol)
    with anna:
        pg = anna.ws.scalar("SELECT passage_id FROM passages ORDER BY passage_id")
    with carol, carol.ws.connect() as cx:
        cx.execute("INSERT INTO theme_members(run_id, theme_id, passage_id, similarity) VALUES (?, 0, ?, 0.5)", (key, pg))
        cx.execute("INSERT INTO tasks(task_id, kind, model, payload_json, status) VALUES (?, 'theme', 'm', '{\"theme_id\": 0}', 'done')",
                   (f"theme:{key}:0",))
        cx.execute("INSERT INTO results(task_id, attempt, kind, raw_json, valid) VALUES (?, 1, 'theme', '{}', 1)", (f"theme:{key}:0",))
    _name_theme(carol, key, "c1")
    dan = newcomer()
    dan.bring_in(carol.send())
    _name_theme(anna, key, "a1")
    dan.bring_in(anna.send())
    assert _held(dan, "themes", key) == ("a1", {"c1": "Carol"})
    hers = _beside(dan, "themes", key, "c1")
    with dan:
        q = dan.ws.query
        assert [tuple(r) for r in q("SELECT run_id, passage_id FROM theme_members")] == [(hers, pg)]
        assert [r[0] for r in q("SELECT task_id FROM tasks WHERE kind='theme'")] == [f"theme:{hers}:0"]
        assert [r[0] for r in q("SELECT task_id FROM results WHERE kind='theme'")] == [f"theme:{hers}:0"]
        assert not [r for r in q("SELECT run_id FROM themes WHERE run_id NOT IN (SELECT run_id FROM theme_runs)")]


def _busy(p, cid: str, pg: str, on: bool) -> None:
    """A further round of a part of a check waits for Claude Code, or no longer does."""
    from enlens_claims import tasks

    tid = f"check:{cid}:r2"
    with p, p.ws.connect() as cx:
        if on:
            tasks._insert_task(cx, tid, "check", "opus", {"subject_id": cid, "passages": [{"passage_id": pg}]})
        cx.execute("UPDATE tasks SET queued=?, status=? WHERE task_id=?", (int(on), "pending" if on else "done", tid))


@pytest.mark.parametrize("stood_in", [True, False])
def test_the_makers_version_waits_while_work_runs_and_takes_its_place_with_whatever_comes_next(abc, newcomer, stood_in):  # noqa: F811
    """A reading of the version in the check's place is under way here: Anna's comes in beside it. Once the reading is done, the next
    file of anyone puts it in its place: hers needs not come again."""
    anna, ben, carol = abc
    dan = newcomer()
    if stood_in:
        key, cid, pg, _ = _standing_in(anna, carol, dan)
        was = "c1"
    else:
        key = _made("check", anna, dan)
        (cid, pg), was = _excerpt(dan, key), None
    _busy(dan, cid, pg, True)
    _note(anna, key, "a1")
    rep = dan.bring_in(anna.send())
    assert _held(dan, "check", key) == (was, {"a1": "Anna"})
    if not stood_in:
        assert any(x.startswith("Still running in your copy") and "Anna's version waits beside it" in x for x in rep["lines"])
    other = ben.send()
    dan.bring_in(other)
    assert _held(dan, "check", key) == (was, {"a1": "Anna"})
    _busy(dan, cid, pg, False)
    dan.bring_in(other)
    assert _held(dan, "check", key) == ("a1", {"c1": "Carol"} if stood_in else {})


def test_through_the_shared_folder_the_makers_version_needs_no_second_file(abc, shared_dir):  # noqa: F811
    """Carol's version stood in for Anna's in Ben's copy, with a reading under way when Anna's came through the folder, which offers
    a file once. It takes its place with a later round, though Anna changed nothing."""
    anna, ben, carol = abc
    key = _made("check", anna, carol)
    _note(carol, key, "c1")
    ben.bring_in(carol.send())
    cid, pg = _excerpt(ben, key)
    _busy(ben, cid, pg, True)
    _note(anna, key, "a1")
    for p in (anna, ben):
        with p:
            folder.set_folder(p.ws, str(shared_dir))
        _round(p)
    assert _held(ben, "check", key) == ("c1", {"a1": "Anna"})
    _busy(ben, cid, pg, False)
    with anna:
        claimcheck.check_hypothesis(anna.ws, "Electrolysers create local jobs.", BaselineBackend(), "baseline", k=2)
        other = anna.ws.scalar("SELECT hyp_id FROM hypotheses WHERE hyp_id != ?", (key,))
        sharing.share(anna.ws, [{"kind": "check", "key": other}])
    _round(anna)
    _round(ben)
    assert _held(ben, "check", key) == ("a1", {"c1": "Carol"})


def test_the_makers_version_takes_its_place_where_a_document_has_another_id(abc, newcomer):  # noqa: F811
    """Dan holds a document of the check under the id of a copy: his excerpts name it so, on both versions, before and after Anna's
    takes its place."""
    anna, _ben, carol = abc
    dan = newcomer()
    with anna:
        doc, fp = anna.ws.query("SELECT doc_id, text_fp FROM documents ORDER BY doc_id")[0]
    named = f"{doc}-{(fp or '')[:6] or 'abc123'}"
    with dan, dan.ws.connect() as cx:
        for t in ("documents", "pages", "paragraphs", "headings", "passages", "blocks", "doc_tables"):
            cx.execute(f"UPDATE {t} SET doc_id=? WHERE doc_id=?", (named, doc))
        cx.execute("UPDATE passages SET passage_id=replace(passage_id, ?, ?) WHERE doc_id=?", (doc + ":", named + ":", named))
        if "passage_id" in {r[1] for r in cx.execute("PRAGMA table_info(embeddings)")}:
            cx.execute("DELETE FROM embeddings")
    key, *_ = _standing_in(anna, carol, dan)
    _note(anna, key, "a1")
    dan.bring_in(anna.send())
    hers = _beside(dan, "check", key, "c1")
    with dan:
        def docs(hid):
            return sorted((r[0], r[1].split(":")[0]) for r in dan.ws.query(
                "SELECT v.doc_id, v.passage_id FROM verifications v JOIN user_claims u ON u.claim_id=v.subject_id WHERE "
                "u.hyp_id=?", (hid,)))

        assert docs(key) == docs(hers) and all(a == b for a, b in docs(key))
        assert not [d for d, _ in docs(key) if d == doc]
    for f in (carol.send(), anna.send()):
        assert _quiet(dan.bring_in(f), "check")
    assert _held(dan, "check", key) == ("a1", {"c1": "Carol"})


@pytest.mark.parametrize("kind", KINDS)
def test_through_the_shared_folder_a_version_replaces_the_one_it_was_built_on(three, shared_dir, kind):  # noqa: F811
    """Carol has a version of her own. Anna's next one waits beside it, Ben's takes its place once he built on it, and his next
    one takes the place of that: each with a round, and a round more changes nothing."""
    anna, ben, carol, key = three(kind)
    for p in (anna, ben, carol):
        with p:
            folder.set_folder(p.ws, str(shared_dir))
    _say(carol, kind, key, "c1")
    for who, text, beside in ((anna, "a1", {"a1": "Anna"}), (ben, "b1", {"b1": "Ben"}), (ben, "b2", {"b2": "Ben"})):
        _say(who, kind, key, text)
        for p in (who, ben, carol):
            _round(p)
        assert _held(carol, kind, key) == ("c1", beside)
    for p in (anna, ben, carol):
        _round(p)
    assert _held(carol, kind, key) == ("c1", {"b2": "Ben"}) and _held(anna, kind, key) == ("a1", {"b2": "Ben", "c1": "Carol"})


def test_the_makers_next_version_is_followed_after_a_document_got_the_new_reading(abc, newcomer):  # noqa: F811
    """Dan moved a document of the check to the new reader, once Anna's version had taken the place of Carol's: both are still theirs,
    so Anna's next one takes the place of hers, and Carol's of hers."""
    from enlens_claims.sync import readings

    anna, _ben, carol = abc
    dan = newcomer()
    key, _cid, pg, _ = _standing_in(anna, carol, dan)
    _note(anna, key, "a1")
    dan.bring_in(anna.send())
    doc = pg.split(":")[0]
    with dan, dan.ws.connect() as cx:
        before = readings.unit_states(cx, doc)
        cx.execute("UPDATE documents SET text=text || ' ', text_fp=NULL WHERE doc_id=?", (doc,))
        readings.remember_move(cx, doc, before)
        assert set(_marks(cx).values()) == {anna.id, carol.id}
    _note(anna, key, "a2")
    dan.bring_in(anna.send())
    with dan, dan.ws.connect() as cx:
        assert cx.execute("SELECT note FROM hypotheses WHERE hyp_id=?", (key,)).fetchone()[0] == "a2"
    _note(carol, key, "c2")
    dan.bring_in(carol.send())
    assert _held(dan, "check", key) == ("a2", {"c2": "Carol"})


def test_a_check_of_two_parts_that_stood_in_keeps_both(abc, newcomer):  # noqa: F811
    anna, _ben, carol = abc
    dan = newcomer()
    with anna:
        key = claimcheck.check_hypothesis(anna.ws, "Desalination is cheap and electrolysers create local jobs.", BaselineBackend(),
                                          "baseline", k=2, parts=["Seawater desalination adds little to the cost of hydrogen.",
                                                                  "Electrolysers create local jobs."])
        sharing.share(anna.ws, [{"kind": "check", "key": key}])
    carol.bring_in(anna.send())
    _note(carol, key, "c1")
    dan.bring_in(carol.send())

    def parts(hid):
        return [(r[0], r[1]) for r in dan.ws.query("SELECT claim_id, text FROM user_claims WHERE hyp_id=? ORDER BY part", (hid,))]

    with dan:
        (one, _), (two, _) = was = parts(key)
        for n, cid in enumerate((one, two)):
            pg = dan.ws.scalar("SELECT passage_id FROM verifications WHERE subject_id=? ORDER BY passage_id", (cid,))
            claimcheck.set_judgement(dan.ws, cid, pg, ("supports", "refutes")[n])
    _note(anna, key, "a1")
    dan.bring_in(anna.send())
    hers = _beside(dan, "check", key, "c1")
    mark = hers[len(key):]
    with dan:
        assert parts(key) == was and parts(hers) == [(c + mark, t) for c, t in was]
        for (cid, _), said in zip(was, ("supports", "refutes")):
            for c in (cid, cid + mark):
                assert [r[0] for r in dan.ws.query("SELECT verdict FROM judgements WHERE claim_id=?", (c,))] == [said]
        assert len(claimcheck.hypothesis_result(dan.ws, hers)["parts"]) == 2


# ---- what changes a unit's rows, but is nobody's change of it ---------------------------------------------------------------
def test_a_colleagues_check_stays_theirs_when_a_codebook_renames_its_code(abc, newcomer):  # noqa: F811
    """Both copies follow a rename of the code Anna's check is tagged with. Ben changed nothing of the check: a third copy has it as
    hers, and her next version takes its place in his."""
    anna, ben, _carol = abc
    dan = newcomer()
    with anna:
        hid = claimcheck.check_hypothesis(anna.ws, CLAIM, BaselineBackend(), "baseline", k=2)
        with anna.ws.connect() as cx:
            cx.execute("UPDATE hypotheses SET framework='cb', code='jobs'")
            cx.execute("UPDATE user_claims SET framework='cb', target='jobs'")
        sharing.share(anna.ws, [{"kind": "check", "key": hid}])
    ben.bring_in(anna.send())
    for p in (anna, ben):
        with p, p.ws.connect() as cx:
            codebooks._follow_one(cx, "cb", {"op": "rename", "from": "jobs", "to": "work", "at": "2999-01-01T00:00:00+00:00"},
                                  lambda *a: "|".join(a))
    with ben, ben.ws.connect() as cx:
        assert cx.execute("SELECT code FROM hypotheses").fetchone()[0] == "work"
        assert _marks(cx) == {("check", hid): anna.id}
    dan.bring_in(ben.send())
    with dan:
        assert _marks(dan.ws._conn()) == {("check", hid): anna.id}
    _note(anna, hid, "a1")
    ben.bring_in(anna.send())
    assert _held(ben, "check", hid) == ("a1", {})


@pytest.mark.parametrize("how", ["join", "bring in"])
def test_a_check_that_read_a_document_known_only_from_the_folder_stays_its_makers(abc, tmp_path, monkeypatch, shared_dir, how):  # noqa: F811
    """Anna keeps a document's file and text out of the shared folder and shares a check that read it. Ben has the check, and
    only the folder's word on the document. In his zip, which does not hold that word, the check is still Anna's."""
    anna, ben, _carol = abc
    for p in (anna, ben):
        with p:
            folder.set_folder(p.ws, str(shared_dir))
    dan = _dan(anna, tmp_path, monkeypatch) if how == "bring in" else Person(tmp_path, "Dan", monkeypatch)
    doc = add_doc(anna, tmp_path, "interview", ai="local")
    with anna:
        folder.set_keep_out(anna.ws, True)
        hid = claimcheck.check_hypothesis(anna.ws, "The plant had trouble finding welders.", BaselineBackend(), "baseline", k=2,
                                          doc_ids=[doc])
        sharing.share(anna.ws, [{"kind": "check", "key": hid}])
    _round(anna)
    _round(ben)
    with ben:
        assert not ben.ws.scalar("SELECT COUNT(*) FROM documents WHERE doc_id=?", (doc,))
        assert _marks(ben.ws._conn())[("check", hid)] == anna.id
    if how == "join":
        join_zip(dan, ben, tmp_path / "dan-joined")
    else:
        dan.bring_in(ben.send())
    with dan:
        assert _marks(dan.ws._conn())[("check", hid)] == anna.id
        assert dan.ws.scalar("SELECT person FROM sync_from WHERE kind='check' AND key=?", (hid,)) == anna.id


# ---- whose a version is said to be, and what the report says ---------------------------------------------------------------------
@pytest.mark.parametrize("kind", KINDS)
def test_a_waiting_version_you_changed_is_named_as_yours(three, kind):
    anna, ben, carol, key = three(kind)
    _say(ben, kind, key, "b1")
    carol.bring_in(ben.send())
    hers = _beside(carol, kind, key, "b1")
    assert _held(carol, kind, key)[1] == {"b1": "Ben"}
    _say(carol, kind, hers, "c1")
    assert _held(carol, kind, key)[1] == {"c1": "you"}
    anna.bring_in(carol.send())
    assert _held(anna, kind, key)[1] == {"c1": "Carol"}
    _say(carol, kind, hers, "b1")                     # (as it came again: Ben's)
    assert _held(carol, kind, key)[1] == {"b1": "Ben"}


@pytest.mark.parametrize("says, removed", [(True, False), (True, True), (False, False)])
def test_a_copy_of_the_project_knows_whose_each_version_is_as_a_merge_does(abc, tmp_path, monkeypatch, says, removed):  # noqa: F811
    """Dan starts from Ben's zip. Ben made b1 of Carol's version, which waited beside his check: it is no word of his on the
    check; where he removed the check, it is. A zip of an ENLENS that does not say whose a version is, only names its sender."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    _note(carol, hid, "c1")
    ben.bring_in(carol.send())
    copy = _copy_of(ben, "c1")
    _note(ben, copy, "b1")
    if removed:
        with ben:
            claimcheck.delete_hypothesis(ben.ws, hid)
    zipped = ben.send() if says else _of_format_4(ben.send())
    dan = Person(tmp_path, "Dan", monkeypatch)
    with dan:
        dan.ws = bundle.import_project(zipped, tmp_path / "dan-from-ben")
        cx = dan.ws._conn()
        assert versions.marks_of(cx)[("check", copy)] == (ben.id, {"beside"} - ({"beside"} if removed else set())) if says else \
            versions.marks_of(cx)[("check", hid)] == (ben.id, {"unsaid"})


def _of_format_4(f):
    """The zip as an ENLENS writes it that does not say whose a version is."""
    out = _forge(f, f.with_name(f"older-{f.name}"), ("DELETE FROM sync_seen WHERE kind LIKE 'from:%' OR kind LIKE 'said:%'", ()))
    with zipfile.ZipFile(out) as zf:
        parts = {n: zf.read(n) for n in zf.namelist()}
    parts["bundle.json"] = json.dumps({**json.loads(parts["bundle.json"]), "sync_format": 4}).encode()
    with zipfile.ZipFile(out, "w") as zf:
        for n, data in parts.items():
            zf.writestr(n, data)
    return out


@pytest.mark.parametrize("n, lines", [(3, 3), (4, 1)])
def test_checks_that_changed_place_are_counted_when_they_are_many(abc, newcomer, n, lines):  # noqa: F811
    """A project whose every check gives way to the maker's own version is told in one line, not in one for each."""
    anna, _ben, carol = abc
    with anna:
        keys = [claimcheck.check_hypothesis(anna.ws, f"{CLAIM[:-1]} in case {i}.", BaselineBackend(), "baseline", k=1)
                for i in range(n)]
        sharing.share(anna.ws, [{"kind": "check", "key": k} for k in keys])
    carol.bring_in(anna.send())
    for k in keys:
        _note(carol, k, "c1")
        _note(anna, k, "a1")
    dan = newcomer()
    dan.bring_in(carol.send())
    rep = dan.bring_in(anna.send())
    assert len(rep["checks"]["took_place"]) == n
    said = [x for x in rep["lines"] if "is here now" in x]
    assert len(said) == lines
    if lines == 1:
        assert said == ["The maker's own version of 4 checks is here now; the version that stood in for each waits beside it."]


# ---- what a file may hold, and what is worked out once -----------------------------------------------------------------------------
@pytest.mark.parametrize("payload", [None, "null", "[]", "{}", '{"kept_out": true}', "not json", '{"passages": null}',
                                     '{"passages": 3}', '{"passages": [3, {"passage_id": 7}]}'])
def test_a_part_that_failed_with_instructions_that_say_nothing_stops_no_merge(abc, payload):  # noqa: F811
    """Anna's file holds a judgement of hers on an excerpt without its row, and a reading that failed, whose instructions name
    no excerpt. Her new version comes in, and her judgement with it."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    cid, pg = _excerpt(anna, hid)
    with anna, anna.ws.connect() as cx:
        cx.execute("INSERT INTO judgements(claim_id, passage_id, person_id, verdict, at) VALUES (?,?,?,?,?)",
                   (cid, pg, anna.id, "refutes", LATE))
        cx.execute("DELETE FROM verifications WHERE subject_id=? AND passage_id=?", (cid, pg))
        cx.execute("INSERT INTO tasks(task_id, kind, model, payload_json, status) VALUES (?, 'check', 'm', ?, 'failed')",
                   (f"check:{cid}:r2", payload))
    _note(anna, hid, "a1")
    ben.bring_in(anna.send())
    assert _held(ben, "check", hid) == ("a1", {})
    with ben:
        assert ben.ws.scalar("SELECT verdict FROM judgements WHERE claim_id=? AND passage_id=? AND person_id=?",
                             (cid, pg, anna.id)) == "refutes"


def test_a_fingerprint_worked_out_before_is_never_that_of_a_changed_unit(abc):  # noqa: F811
    """They are kept under all they are made from: after any change of a check, of a document's reading or of the columns this
    copy has, a fingerprint is what it is when nothing was kept."""
    from enlens_claims.sync import fingerprints

    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    with anna, anna.ws.connect() as cx:
        def now():
            kept = _fingerprints(cx)(versions.unit_of(cx, "check", hid), _canon(cx))
            fingerprints._SAID.clear()
            assert kept == _fingerprints(cx)(versions.unit_of(cx, "check", hid), _canon(cx))
            return kept

        met = [now()]
        for sql, differs in (
                ("UPDATE hypotheses SET note='a1'", True), ("UPDATE hypotheses SET note='a2'", True),
                ("UPDATE verifications SET quote=quote || ' '", True), ("UPDATE verifications SET start=start + 1", True),
                ("UPDATE user_claims SET rationale='why'", True), ("UPDATE documents SET text_fp='0123456789abcdef'", True),
                ("UPDATE verifications SET user_note='mine'", False), ("UPDATE tasks SET attempts=attempts + 1", False),
                ("ALTER TABLE user_claims ADD COLUMN extra TEXT DEFAULT 'x'", False),
                ("UPDATE user_claims SET extra='y'", True), ("UPDATE hypotheses SET note='a1'", True)):
            cx.execute(sql)
            met.append(now())
            assert (met[-1][0] != met[-2][0]) == differs, sql
        assert len({new for new, _old in met}) == len(met) - 3


# ---- what a colleague had from a file and wrote into the folder first ------------------------------------------------------
def _a_judgement(ben: Person, hid: str):
    cid, pg = _excerpt(ben, hid)

    def say(text: str) -> None:
        with ben:
            claimcheck.set_judgement(ben.ws, cid, pg, "supports" if text == "first" else "refutes", note=text)

    return say, "SELECT note FROM judgements WHERE person_id=?"


def _a_note(ben: Person, hid: str):
    with ben:
        doc, text = ben.ws._conn().execute("SELECT doc_id, text FROM documents ORDER BY doc_id LIMIT 1").fetchone()
        nid = notes.add(ben.ws, doc, 0, len(text.split()[0]), text="made")["note_id"]
        sharing.share(ben.ws, [{"kind": "note", "key": nid}])

    def say(text: str) -> None:
        with ben:
            notes.update(ben.ws, nid, text=text)
            with ben.ws.connect() as cx:      # (its time is to the second)
                cx.execute("UPDATE notes SET edited_at=? WHERE note_id=?", (EARLY if text == "first" else LATE, nid))

    return say, "SELECT text FROM notes WHERE person_id=?"


@pytest.mark.parametrize("what", [_a_judgement, _a_note])
def test_a_later_word_of_yours_reaches_everyone_also_when_a_colleague_wrote_it_into_the_folder_first(abc, shared_dir, what):  # noqa: F811
    """Ben sends Anna his project as a file, and her round comes before his. Carol takes Ben's later word from Ben only, so it
    still has to leave from his copy; then the copies are quiet."""
    anna, ben, carol = abc
    hid = _shared_check(anna, ben, carol)
    for p in abc:
        with p:
            folder.set_folder(p.ws, str(shared_dir))
    say, query = what(ben, hid)

    def rounds() -> None:
        for _ in range(4):
            wrote = [_round(p)["wrote"]["seq"] for p in abc]
            if not any(wrote):
                return
        raise AssertionError("the copies never go quiet")

    say("first")
    rounds()
    say("second")
    anna.bring_in(ben.send())
    rounds()
    for p in abc:
        with p:
            assert {r[0] for r in p.ws._conn().execute(query, (ben.id,))} == {"second"}, p.name
