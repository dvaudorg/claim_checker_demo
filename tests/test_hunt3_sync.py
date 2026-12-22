"""How two copies of a project come together: judgements on a version that goes, instructions that are empty or no JSON,
numbers that are not taken, whose each version of a check or a set of themes is, and when one takes another's place."""
from __future__ import annotations

import json
import sqlite3
import zipfile

import pytest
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
from test_shared_projects import Person

from enlens_claims import (
    bundle,
    claimcheck,
    judgements,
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
    """Carol took Ben's version as her check and changed nothing. In her file it is his, "via Carol"; once she changed it, it
    is hers; and an older ENLENS version, which does not say, sends it as her own."""
    anna, ben, carol = abc
    key = _made(kind, anna, ben, carol)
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
        assert versions.marks_of(cx) == {("check", hid): anna.id}
        before = readings.unit_states(cx, doc)
        cx.execute("UPDATE documents SET text=text || ' ', text_fp=NULL WHERE doc_id=?", (doc,))
        readings.remember_move(cx, doc, before)
        assert versions.marks_of(cx) == {("check", hid): anna.id}
    assert _noted(ben, "check", hid) == anna.id
    _note(ben, hid, "b1")                             # but his own change makes it his
    assert _noted(ben, "check", hid) is None
    with ben:
        assert versions.marks_of(ben.ws._conn()) == {("check", hid): None}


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
