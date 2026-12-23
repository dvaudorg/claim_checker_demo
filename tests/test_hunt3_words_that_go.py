"""What the app writes about an item says its first words (*Shared the research log entry “…”*). Those words leave this copy only while
colleagues may have the item: not once it was removed from everybody's copies, nor when it was removed before it was ever sent. In
the zip of what is shared and in the shared folder, from the author's copy and from a colleague's."""
from __future__ import annotations

import io
import json
import sqlite3
import subprocess
import zipfile
from pathlib import Path

import pytest
from _fakedom import NODE
from test_hunt1_merge import abc  # noqa: F401  (fixture)
from test_hunt3_removed_notes import WORDS, _has, _make, _remove, _unshare
from test_shared_folder import _round, shared_dir  # noqa: F401  (fixture)

from enlens_claims import bundle, codebooks, notes, researchlog, sharing
from enlens_claims.sync import folder

SECRET = "Geheimwort"


def _inside(data: bytes):
    """Every file of a zip, and of the zips in it."""
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        for n in zf.namelist():
            got = zf.read(n)
            if zipfile.is_zipfile(io.BytesIO(got)):
                yield from _inside(got)
            else:
                yield n, got


def _zip(p) -> bytes:
    with p:
        p.n += 1
        out = p.files / f"{p.name}-shared-{p.n}.zip"
        bundle.export_project(p.ws, out, scope="shared")
    return out.read_bytes()


def _leaves(p, shared_dir=None) -> list[tuple[str, bytes]]:  # noqa: F811
    """The files that leave copy `p`: in a zip of what is shared, or (with `shared_dir`) all that lies in the shared folder."""
    if shared_dir is None:
        return list(_inside(_zip(p)))
    _round(p)
    out = []
    for f in sorted(Path(shared_dir).rglob("*")):
        if f.is_file():
            data = f.read_bytes()
            out += list(_inside(data)) if zipfile.is_zipfile(io.BytesIO(data)) else [(f.name, data)]
    return out


def _said_of(files, key: str, tmp_path) -> list[str]:
    """What the app's entries, marks and notes of removal in `files` say in words of item `key`."""
    out = []
    for n, (name, data) in enumerate(files):
        if name.endswith(".sqlite"):
            f = tmp_path / f"look-{n}.sqlite"
            f.write_bytes(data)
            cx = sqlite3.connect(f)
            out += [r[0] for r in cx.execute("SELECT text FROM research_log WHERE subject_id=? OR data_json LIKE ?", (key, f"%{key}%"))]
            for t in ("shares", "sync_removed"):
                if cx.execute("SELECT 1 FROM sqlite_master WHERE name=?", (t,)).fetchone():
                    out += [r[0] for r in cx.execute(f"SELECT title FROM {t} WHERE key=? AND title IS NOT NULL", (key,))]
            cx.close()
            f.unlink()
    return out


@pytest.fixture(params=["zip", "folder"])
def way(request, abc, shared_dir):  # noqa: F811
    """(give(a, b), the files that leave a copy)"""
    anna, ben, _carol = abc
    if request.param == "zip":
        def give(a, b):
            f = b.files / f"from-{a.name}-{a.n}.zip"
            f.write_bytes(_zip(a))
            b.bring_in(f)
        return give, _leaves
    for p in (anna, ben):
        with p:
            folder.set_folder(p.ws, str(shared_dir))
    return (lambda a, b: (_round(a), _round(b))), (lambda p: _leaves(p, shared_dir))


@pytest.mark.parametrize("sent", [True, False], ids=["sent before", "never sent"])
@pytest.mark.parametrize("together", [False, True], ids=["alone", "shared with another"])
@pytest.mark.parametrize("colleagues", [True, None], ids=["ticked", "nobody chose"])
@pytest.mark.parametrize("kind", ["note", "log"])
def test_nothing_the_app_wrote_of_a_removed_item_leaves(abc, way, tmp_path, kind, colleagues, together, sent):  # noqa: F811
    anna, ben, _carol = abc
    give, leaves = way
    key = _make(anna, kind, shared=not together)
    if together:
        with anna:
            other = researchlog.add(anna.ws, "Another entry")["entry_id"]
            sharing.share(anna.ws, [{"kind": kind, "key": key}, {"kind": "log", "key": other}])
    if sent:
        give(anna, ben)
        assert _has(ben, kind, key)
    _remove(anna, kind, key, colleagues)
    assert _said_of(leaves(anna), key, tmp_path) == []
    give(anna, ben)
    assert not _has(ben, kind, key)
    assert _said_of(leaves(ben), key, tmp_path) == []
    with ben:   # (nor does the log of a colleague's own copy keep them; it still says that something was shared)
        lines = ben.ws.query("SELECT text, title FROM research_log WHERE kind='shared' AND (subject_id=? OR data_json LIKE ?)",
                             (key, f"%{key}%"))
        assert len(lines) == sent
        assert all("(removed since)" in t and WORDS[:20] not in t and title is None for t, title in lines)
        assert not together or all("Another entry" in t for t, _title in lines)
        assert not ben.ws.scalar("SELECT title FROM shares WHERE key=?", (key,))


def test_an_entrys_words_are_in_no_byte_of_what_leaves(abc, way):  # noqa: F811
    anna, ben, _carol = abc
    give, leaves = way
    with anna:
        key = researchlog.add(anna.ws, SECRET + " in an entry")["entry_id"]
        sharing.share(anna.ws, [{"kind": "log", "key": key}])
    _remove(anna, "log", key, True)
    for p in (anna, ben):
        assert [n for n, data in leaves(p) if SECRET.encode() in data] == []
        give(anna, ben)


@pytest.mark.parametrize("together", [False, True], ids=["alone", "shared with another"])
@pytest.mark.parametrize("sent", [True, False], ids=["sent before", "never sent"])
def test_an_entry_that_was_edited_leaves_with_the_words_it_has(abc, way, sent, together):  # noqa: F811
    anna, ben, _carol = abc
    give, leaves = way
    with anna:
        key = researchlog.add(anna.ws, SECRET + " in an entry")["entry_id"]
        other = researchlog.add(anna.ws, "Another entry")["entry_id"]
        sharing.share(anna.ws, [{"kind": "log", "key": k} for k in (key, other)[:1 + together]])
    gone = []
    if sent:
        give(anna, ben)
        gone = [data for _n, data in leaves(anna)]   # (what lies in the shared folder already left with the words of then)
    with anna:
        researchlog.update(anna.ws, key, text="Plain words")
    give(anna, ben)
    for p in (anna, ben):
        assert [n for n, data in leaves(p) if SECRET.encode() in data and data not in gone] == []
        with p:
            said, = p.ws.query("SELECT text, title FROM research_log WHERE kind='shared' AND data_json LIKE ?", (f"%{key}%",))
        assert "“Plain words”" in said[0] and said[1] == (None if together else "Plain words")
        assert ("“Another entry”" in said[0]) == together


def test_the_removal_by_an_earlier_version_keeps_its_words_here(abc, way, tmp_path):  # noqa: F811
    """An earlier ENLENS wrote the first words in the note of removal and left them in the mark."""
    anna, _ben, _carol = abc
    key = _make(anna, "log")
    _remove(anna, "log", key, True)
    with anna, anna.ws.connect() as cx:
        cx.execute("UPDATE sync_removed SET title=? WHERE key=?", (SECRET, key))
        cx.execute("UPDATE shares SET title=? WHERE key=?", (SECRET, key))
    files = way[1](anna)
    assert _said_of(files, key, tmp_path) == [] and not [n for n, data in files if SECRET.encode() in data]


@pytest.mark.parametrize("kind, state", [("log", "private"), ("log", "taken back"), ("check", "private"), ("check", "taken back"),
                                         ("codebook", "taken back")])   # (a codebook made in a team's project is shared)
def test_an_item_that_is_not_shared_is_named_nowhere(abc, way, kind, state):  # noqa: F811
    from enlens_claims import claimcheck
    from enlens_claims.llm import BaselineBackend

    anna = abc[0]
    with anna:
        if kind == "log":
            key = researchlog.add(anna.ws, SECRET)["entry_id"]
        elif kind == "check":
            key = claimcheck.check_hypothesis(anna.ws, SECRET + " harms the desalination plant.", BaselineBackend(), "baseline", k=2)
        else:
            key = codebooks.create(anna.ws, "hidden", SECRET, "project", "fresh")["name"]
            st = codebooks.state_of(anna.ws, key)
            codebooks.save(anna.ws, key, {**st, "codes": [{"code": SECRET + str(i), "description": "About it", "group": "", "include": "",
                                                          "exclude": "", "keywords": "", "examples": []} for i in range(2)]})
        if state != "private":
            sharing.share(anna.ws, [{"kind": kind, "key": key}])
    if state != "private":
        _unshare(anna, kind, key)
    assert [n for n, data in way[1](anna) if SECRET.encode() in data] == []


def test_the_concepts_the_ai_drafted_from_a_document_stay_in_this_copy(abc, way):  # noqa: F811
    """They are a draft of the person's own until there is a codebook of them; the entry says how many there were."""
    anna = abc[0]
    with anna, anna.ws.connect() as cx:
        doc = cx.execute("SELECT doc_id FROM documents LIMIT 1").fetchone()[0]
        researchlog.record(cx, "codebook-drafted", "The AI read a theory document and drafted 1 concept.", "document", doc, "T",
                           data={"concepts": [SECRET], "parts": 1})
    files = way[1](anna)
    assert [n for n, data in files if SECRET.encode() in data] == []
    assert any(b"drafted 1 concept" in data for _n, data in files)


def test_a_default_codebook_that_was_taken_back_is_not_named(abc, way):  # noqa: F811
    from enlens_claims.teamcodebooks import DEFAULT

    anna = abc[0]
    with anna:
        codebooks.create(anna.ws, "hidden", SECRET, "project", "fresh")
        sharing.share(anna.ws, [{"kind": "codebook", "key": "hidden"}])
        with anna.ws.connect() as cx:
            researchlog.record(cx, "owner", f"Made “{SECRET}” this project's default codebook.", data={"setting": DEFAULT,
                                                                                                     "name": "hidden"})
    assert any(SECRET.encode() in data for _n, data in way[1](anna))
    _unshare(anna, "codebook", "hidden")
    assert [n for n, data in way[1](anna) if SECRET.encode() in data] == []


def test_an_entry_that_is_shared_still_says_so(abc, way, tmp_path):  # noqa: F811
    anna = abc[0]
    key = _make(anna, "log")
    assert any("Shared the research log entry" in x for x in _said_of(way[1](anna), key, tmp_path))
    with anna:
        assert json.loads(anna.ws.scalar("SELECT data_json FROM research_log WHERE kind='shared'"))["items"]


def test_a_line_about_several_notes_loses_only_the_removed_ones_words(abc, way):  # noqa: F811
    anna, ben, _carol = abc
    give = way[0]
    with anna:
        doc = anna.ws.scalar("SELECT doc_id FROM documents WHERE length(text) > 60 ORDER BY doc_id LIMIT 1")
        a, b = (notes.add(anna.ws, doc, *span, text=words)["note_id"] for span, words in (((0, 12), "Alpha; one"), ((15, 30), "Beta two")))
        sharing.share(anna.ws, [{"kind": "note", "key": a}, {"kind": "note", "key": b}])
    give(anna, ben)

    def line(p):
        with p:
            return [r[0] for r in p.ws.query("SELECT text FROM research_log WHERE kind='shared' AND data_json LIKE ?", (f"%{a}%",))]

    assert line(ben) == ["Shared 2 notes: “Desalination”; “for hydrogen export”."]
    _remove(anna, "note", a, True)
    for _ in range(2):   # (a second file changes nothing more)
        give(anna, ben)
        assert line(ben) == ["Shared 2 notes: (removed since); “for hydrogen export”."]
    assert line(anna) == ["Shared 2 notes: “Desalination”; “for hydrogen export”."]   # (your own log is yours)


@pytest.mark.skipif(not NODE, reason="node is not installed")
def test_removing_a_highlight_asks_about_a_highlight(tmp_path):
    js = (Path(sharing.__file__).parent / "gui/static/views/notes.js").read_text(encoding="utf-8")
    fn = js[js.index("export async function removeNote"):]
    probe = tmp_path / "ask.mjs"
    probe.write_text("const asked = [], shortTitle = (x) => x, confirmRemove = async (x) => { asked.push(x); return null; };\n"
                     + fn[:fn.index("\n}\n") + 3].replace("export ", "")
                     + "await removeNote({ note_id: 'n', text: 'x' }); await removeNote({ note_id: 'n', text: '' });\n"
                       "console.log(JSON.stringify(asked.map((x) => x.title)));\n", encoding="utf-8")
    out = subprocess.run([NODE, str(probe)], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == ["Remove this note?", "Remove this highlight?"]
