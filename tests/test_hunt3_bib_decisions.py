"""Who decided what of the bibliography (bibchoices.py): each person's decision on a work and a document is theirs, follows them in
every copy, and is taken back by them alone. Fixed cases, then random programs of four copies beside a small model."""
from __future__ import annotations

import datetime as dt
import itertools
import os
import random
import sqlite3
import zipfile

import pytest
from owner_more_helpers import join_zip
from test_authorship import _same_as_row
from test_hunt1_merge import _first_doc, abc  # noqa: F401  (abc: a fixture)
from test_shared_folder import shared_dir  # noqa: F401  (a fixture)
from test_shared_projects import Person

from enlens_claims import bibchoices, bibliography, bundle, sharing
from enlens_claims.sync import folder

SAME, DIFFERENT = "confirmed", "rejected"
START = dt.datetime(2026, 3, 1, tzinfo=dt.timezone.utc)


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    """Any two acts are ten seconds apart; `clock[0]` sets the present computer's clock off by so many minutes."""
    n, off = itertools.count(), [0]
    monkeypatch.setattr(sharing, "_at", lambda *_a: (START + dt.timedelta(seconds=10 * next(n), minutes=off[0])).isoformat())
    return off


def _works(*people, keys=("w1",)) -> None:
    for p in people:
        with p, p.ws.connect() as cx:
            p.ws.set_meta("bibliography", {"kind": "csl", "library": "x", "collection": "y", "format": "json"}, cx)
            for i, k in enumerate(keys):
                cx.execute("INSERT OR IGNORE INTO bib_items(item_key, item_type, title, seq) VALUES (?, 'book', ?, ?)",
                           (k, f"An unusual treatise number {k}", i))


def _decide(p, doc, what, key="w1") -> None:
    with p:
        bibliography.decide(p.ws, key, doc, what)


def _row(p, doc, key="w1") -> str | None:
    with p:
        return p.ws.scalar("SELECT status FROM bib_links WHERE item_key=? AND doc_id=?", (key, doc))


def _said(p, doc, key="w1") -> dict[str, str] | None:
    """Who decided what, as the page's box says it; None: not Mixed. The number of the filter is that of its rows."""
    from enlens_claims import mixed

    with p:
        v = bibliography.view(p.ws)
    assert v["counts"]["mixed"] == len(v["mixed"])
    row = next((r for r in v["mixed"] if (r["work"]["key"], r["doc"]["doc_id"]) == (key, doc)), None)
    return {mixed.who_text(x): "same" if x["same"] else "different" for x in row["mixed"]} if row else None


def _by(p, doc) -> str | None:
    from enlens_claims import mixed

    with p:
        v = bibliography.view(p.ws)
    row = next((r for r in v["linked"] + v["mixed"] if r["doc"]["doc_id"] == doc), None)
    return row and row["by"] and mixed.who_text(row["by"])


def _held(p) -> dict:
    with p:
        return bibchoices.held(p.ws._conn())


def _round(*people) -> None:
    for _ in range(2):
        for p in people:
            f = p.send()
            for q in people:
                if q is not p:
                    q.bring_in(f)


@pytest.fixture
def team(abc):  # noqa: F811
    _works(*abc)
    return *abc, _first_doc(abc[0])


def test_a_cleared_decision_goes_from_every_copy_and_no_older_file_brings_it_back(team):
    anna, ben, carol, doc = team
    _decide(anna, doc, "same")
    old = anna.send()
    ben.bring_in(old)
    from_ben = ben.send()
    carol.bring_in(from_ben)
    assert [_row(p, doc) for p in (anna, ben, carol)] == [SAME] * 3
    assert (_by(anna, doc), _by(ben, doc), _by(carol, doc)) == ("you", "Anna", "Anna")
    _decide(anna, doc, "clear")
    assert _row(anna, doc) is None
    cleared = anna.send()
    ben.bring_in(cleared)
    carol.bring_in(ben.send())        # (through Ben's file)
    assert [_row(p, doc) for p in (anna, ben, carol)] == [None] * 3
    for f in (old, from_ben):
        for p in (anna, ben, carol):
            p.bring_in(f)
    assert [_row(p, doc) for p in (anna, ben, carol)] == [None] * 3


def test_whoever_agreed_keeps_their_own_when_the_other_takes_theirs_back(team):
    anna, ben, _carol, doc = team
    _decide(anna, doc, "same")
    ben.bring_in(anna.send())
    _decide(ben, doc, "same")
    _decide(anna, doc, "clear")
    ben.bring_in(anna.send())
    assert _row(ben, doc) == SAME and _by(ben, doc) == "you"
    anna.bring_in(ben.send())
    assert _row(anna, doc) == SAME and _by(anna, doc) == "Ben"


def test_clearing_again_when_only_a_colleagues_stands_writes_nothing(team):
    anna, ben, _carol, doc = team
    _decide(anna, doc, "same")
    _decide(anna, doc, "clear")
    _decide(ben, doc, "different")
    anna.bring_in(ben.send())
    before = _held(anna)
    _decide(anna, doc, "clear")
    assert _held(anna) == before and _row(anna, doc) == DIFFERENT


def test_two_who_decide_differently_are_mixed_and_yours_counts_here(team):
    anna, ben, carol, doc = team
    _decide(anna, doc, "same")
    _decide(ben, doc, "different")
    _round(anna, ben, carol)
    assert _said(anna, doc) == {"you": "same", "Ben": "different"} and _row(anna, doc) == SAME
    assert _said(ben, doc) == {"you": "different", "Anna": "same"} and _row(ben, doc) == DIFFERENT
    assert _said(carol, doc) == {"Anna": "same", "Ben": "different"} and _row(carol, doc) == DIFFERENT      # (the later)
    _decide(carol, doc, "clear")        # nothing of hers to take back
    assert _row(carol, doc) == DIFFERENT and _held(carol) == _held(anna)
    _decide(ben, doc, "clear")
    _round(anna, ben, carol)
    assert [_row(p, doc) for p in (anna, ben, carol)] == [SAME] * 3
    assert [_said(p, doc) for p in (anna, ben, carol)] == [None] * 3


def test_a_decision_through_a_colleagues_file_says_so_until_its_own_author_sends(team):
    anna, ben, carol, doc = team
    _decide(ben, doc, "different")
    carol.bring_in(ben.send())
    _decide(anna, doc, "same")
    anna.bring_in(carol.send())
    with anna:
        row, = bibliography.view(anna.ws)["mixed"]
    assert [(v["name"], v["via"]) for v in row["mixed"]] == [("you", None), ("Ben", "Carol")]
    anna.bring_in(ben.send())
    with anna:
        row, = bibliography.view(anna.ws)["mixed"]
    assert [v["via"] for v in row["mixed"]] == [None, None]


def test_the_two_accounts_of_one_person_have_one_word_and_take_back_together(team, tmp_path, monkeypatch):
    anna, ben, carol, doc = team
    laptop = Person(tmp_path, "Ben's laptop", monkeypatch)
    join_zip(laptop, anna, tmp_path / "laptop-project")
    _works(laptop)
    everybody = (anna, ben, carol, laptop)
    for p in everybody:
        _same_as_row(p.ws, laptop.id, ben.id)
    _decide(ben, doc, "same")
    _round(*everybody)
    _decide(laptop, doc, "different")
    _round(*everybody)
    assert [_row(p, doc) for p in everybody] == [DIFFERENT] * 4 and [_said(p, doc) for p in everybody] == [None] * 4
    _decide(ben, doc, "clear")
    _round(*everybody)
    assert [_row(p, doc) for p in everybody] == [None] * 4


def test_a_decision_from_before_names_were_kept_is_a_voice_without_a_name(team):
    """Anna's copy holds a decision of an older version: in Ben's it is "in Anna's copy"; she takes it over, or clears it."""
    anna, ben, carol, doc = team
    with anna, anna.ws.connect() as cx:
        cx.execute("INSERT INTO bib_links(item_key, doc_id, status, method, decided_at) VALUES ('w1', ?, 'confirmed', 'person', "
                   "'2025-01-01T00:00:00+00:00')", (doc,))
    ben.bring_in(anna.send())
    assert _by(ben, doc) == "in Anna's copy" and _row(ben, doc) == SAME
    _decide(ben, doc, "different")
    assert _said(ben, doc) == {"you": "different", "in Anna's copy": "same"}
    anna.bring_in(ben.send())
    assert _said(anna, doc) == {"Ben": "different", "in this copy": "same"} and _row(anna, doc) == SAME
    _decide(anna, doc, "clear")
    assert _row(anna, doc) == DIFFERENT
    ben.bring_in(anna.send())
    assert _said(ben, doc) is None and _row(ben, doc) == DIFFERENT


def _old_note(p, doc, kind, person="", at="", fp="") -> None:
    with p, p.ws.connect() as cx:
        cx.execute("INSERT OR REPLACE INTO sync_from(kind, key, fp, person, at) VALUES (?,?,?,?,?)", (kind, f"w1|{doc}", fp, person, at))


def test_the_notes_of_an_earlier_version_say_whose_a_decision_is_and_what_was_cleared(team):
    """`row:biblink`: the row was taken from Ben's file. `row:biblink:cleared`: Anna cleared her own before this was kept."""
    anna, ben, carol, doc = team
    at = "2025-06-01T00:00:00+00:00"
    with anna, anna.ws.connect() as cx:
        cx.execute("INSERT INTO bib_links(item_key, doc_id, status, method, decided_at) VALUES ('w1', ?, 'confirmed', 'person', ?)",
                   (doc, at))
    _old_note(anna, doc, "row:biblink", ben.id, at, bibchoices.choices.said(SAME))
    with anna:
        row, = bibliography.view(anna.ws)["linked"]
    assert (row["by"]["id"], row["by"]["me"], row["by"]["copy"]) == (ben.id, False, True)       # (the row stood in his copy)
    _decide(anna, doc, "clear")                         # (Ben's: nothing of hers)
    assert _row(anna, doc) == SAME

    with carol, carol.ws.connect() as cx:               # Carol's copy still has what Anna decided once and cleared
        cx.execute("INSERT INTO bib_links(item_key, doc_id, status, method, decided_at) VALUES ('w1', ?, 'rejected', 'person', ?)",
                   (doc, "2025-07-01T00:00:00+00:00"))
    _old_note(carol, doc, "row:biblink", ben.id, "2025-07-01T00:00:00+00:00", bibchoices.choices.said(DIFFERENT))
    with ben, ben.ws.connect() as cx:
        bibchoices.settle(cx, ben.id)
    _old_note(ben, doc, "row:biblink:cleared", at="2025-07-01T00:00:00+00:00")
    carol.bring_in(ben.send())
    assert _row(carol, doc) is None
    with ben:
        assert not ben.ws.query("SELECT 1 FROM sync_from WHERE kind='row:biblink:cleared'")


@pytest.mark.parametrize("what", ["clear", "change"])
def test_what_an_older_enlens_did_to_the_same_project_is_your_own_word(team, what):
    anna, ben, carol, doc = team
    _decide(anna, doc, "same")
    _round(anna, ben, carol)
    with anna, anna.ws.connect() as cx:                 # as the published version does it: the row alone, and its note
        at, = cx.execute("SELECT decided_at FROM bib_links WHERE item_key='w1'").fetchone()
        cx.execute("DELETE FROM bib_links WHERE item_key='w1' AND doc_id=?", (doc,))
        if what == "clear":
            cx.execute("INSERT INTO sync_from(kind, key, fp, person, at) VALUES ('row:biblink:cleared', ?, '', '', ?)", (f"w1|{doc}", at))
        else:
            cx.execute("INSERT INTO bib_links(item_key, doc_id, status, method, decided_at) VALUES ('w1', ?, 'rejected', 'person', ?)",
                       (doc, bibchoices.choices.later(at, [at])))
    _round(anna, ben, carol)
    want = None if what == "clear" else DIFFERENT
    assert [_row(p, doc) for p in (anna, ben, carol)] == [want] * 3
    if want:
        assert (_by(anna, doc), _by(ben, doc)) == ("you", "Anna") if _said(anna, doc) else True


def test_after_an_older_enlens_cleared_yours_a_colleagues_decision_counts(team):
    anna, ben, _carol, doc = team
    _decide(anna, doc, "same")
    _decide(ben, doc, "different")
    _round(anna, ben)
    with anna, anna.ws.connect() as cx:
        cx.execute("DELETE FROM bib_links WHERE item_key='w1' AND doc_id=?", (doc,))
    _round(anna, ben)
    assert (_row(anna, doc), _row(ben, doc)) == (DIFFERENT, DIFFERENT) and _by(anna, doc) is None and _said(anna, doc) is None


def test_a_decision_taken_back_reaches_the_folder_alone(team, shared_dir):  # noqa: F811
    anna, ben, _carol, doc = team
    for p in (anna, ben):
        with p:
            folder.set_folder(p.ws, str(shared_dir))
    _decide(anna, doc, "same")
    for p in (anna, ben, anna):
        with p:
            folder.sync_now(p.ws)
    assert _row(ben, doc) == SAME and _by(ben, doc) == "Anna"
    _decide(anna, doc, "clear")
    for p in (anna, ben, anna):
        with p:
            folder.sync_now(p.ws)
    assert (_row(anna, doc), _row(ben, doc)) == (None, None)


def test_a_decision_goes_with_its_document_and_with_the_bibliography(team):
    anna, _ben, _carol, doc = team
    with anna:
        other = anna.ws.scalar("SELECT doc_id FROM documents WHERE doc_id!=?", (doc,))
    _decide(anna, doc, "same")
    _decide(anna, other, "different")
    _decide(anna, other, "clear")
    assert {k[1] for k in _held(anna)} == {doc, other}
    with anna:
        anna.ws.remove_document(doc)
    assert {k[1] for k in _held(anna)} == {other}
    with anna:
        bibliography.remove(anna.ws)
    assert _held(anna) == {}


def test_what_leaves_is_who_decided_what_and_nothing_about_a_document_that_does_not_go(team, tmp_path):
    """A decision written down for a work or a document that is not in the file stays here; one that goes says no title or words."""
    anna, _ben, _carol, doc = team
    _decide(anna, doc, "same")
    with anna, anna.ws.connect() as cx:
        for pair in (("w1", "a-document-not-here"), ("a-work-not-here", doc)):
            bibchoices.write(cx, pair, {}, {anna.id: {"v": [SAME, None], "at": START.isoformat(), "how": "own"}})
    (tmp_path / "sent").mkdir()
    with anna:
        bundle.export_project(anna.ws, tmp_path / "shared.zip", scope="shared")
    with zipfile.ZipFile(tmp_path / "shared.zip") as z:
        z.extractall(tmp_path / "sent")
    files = [f for f in (tmp_path / "sent").rglob("*") if f.is_file()]
    assert not [f for f in files if b"a-document-not-here" in f.read_bytes() or b"a-work-not-here" in f.read_bytes()]
    db, = [f for f in files if f.read_bytes()[:15] == b"SQLite format 3"]
    got = sqlite3.connect(db).execute("SELECT key, value FROM meta WHERE key LIKE 'choice:bib:%'").fetchall()
    assert [k for k, _v in got] == [bibchoices.key(("w1", doc), anna.id)] and "treatise" not in got[0][1]


def test_a_new_key_takes_everybodys_decisions_along(team):
    anna, ben, carol, doc = team

    def read(p, key: str) -> str:
        text = (f"@techreport{{{key},\n  title = {{Annual report on the tides}},\n  author = {{{{Water Board North}}}},\n"
                "  year = {2023}\n}\n")
        with p:
            _f, works = bibliography.parse_file("a.bib", text)
            bibliography.save(p.ws, works, {"kind": "file", "name": "a.bib"})
        return works[0]["key"]

    first = [read(p, "north") for p in (anna, ben, carol)][0]
    _decide(anna, doc, "same", first)
    _decide(ben, doc, "different", first)
    _decide(carol, doc, "same", first)
    _decide(carol, doc, "clear", first)
    _round(anna, ben, carol)
    before = _held(anna)[first, doc]
    second = [read(p, "WBN") for p in (anna, ben, carol)][0]
    assert second != first and _held(anna) == {(second, doc): before} and len(before) == 3
    _round(anna, ben, carol)
    assert _said(anna, doc, second) == {"you": "same", "Ben": "different"} and _held(anna) == {(second, doc): before}


def test_confirming_every_pair_is_your_decision_on_each(team):
    anna, ben, _carol, doc = team
    with anna, anna.ws.connect() as cx:
        cx.execute("INSERT OR REPLACE INTO bib_links(item_key, doc_id, status, method, score) VALUES ('w1', ?, 'probable', 'title', .9)",
                   (doc,))
    with anna:
        assert bibliography.confirm_all(anna.ws) == 1
        assert anna.ws.query("SELECT method FROM bib_links WHERE item_key='w1'")[0][0] == "title"
    ben.bring_in(anna.send())
    assert _by(ben, doc) == "Anna" and _row(ben, doc) == SAME


# ---- random programs -------------------------------------------------------------------------------------------------------
LONG = os.environ.get("ENLENS_LONG_RANDOM") == "1"
SEEDS = int(os.environ.get("ENLENS_BIB_SEEDS") or (60 if LONG else 6 if os.environ.get("CI") else 2))
KINDS = {1000: ("zip",), 2000: ("zip", "old files"), 3000: ("folder",), 4000: ("zip", "old files", "older")}


class Team:
    """The model: what each copy has heard, {(account, work): (time, status or None)}, of each account the latest word."""

    def __init__(self, people, seed, clock, shared):
        self.people, self.rnd, self.clock, self.log = people, random.Random(seed), clock, []
        self.does = KINDS[seed // 1000 * 1000]
        self.human = {p.id: p.name.split("'")[0] for p in people}
        off = {h: self.rnd.choice((0, 0, -40, 25)) for h in dict.fromkeys(self.human.values())}
        self.off = {p.name: off[self.human[p.id]] for p in people}
        self.doc = _first_doc(people[0])
        _works(*people, keys=("w1", "w2"))
        self.heard = {p.name: {} for p in people}
        self.files, self.in_folder = [], {}
        for p in people:
            _same_as_row(p.ws, people[3].id, people[1].id)
            if "folder" in self.does:
                with p:
                    folder.set_folder(p.ws, str(shared))

    def told(self) -> str:
        return "\n" + "\n".join(map(str, self.log))

    def words(self, heard: dict, work: str) -> dict[str, tuple]:
        """{human: (time, status, account)}: the last word of a person's accounts, where it takes nothing back."""
        out = {}
        for h in set(self.human.values()):
            own = [(t, a, s) for (a, w), (t, s) in heard.items() if w == work and self.human[a] == h]
            if own:
                t = max(x[0] for x in own)
                _t, a, s = min(x for x in own if x[0] == t)
                if s:
                    out[h] = (t, s, a)
        return out

    def counts(self, heard: dict, p, work: str) -> str | None:
        ws = self.words(heard, work)
        if self.human[p.id] in ws:
            return ws[self.human[p.id]][1]
        last = max((t for t, *_x in ws.values()), default=None)
        return min(((a, s) for t, s, a in ws.values() if t == last), default=(None, None))[1]

    def decide(self, p) -> None:
        work, what = self.rnd.choice(("w1", "w2")), self.rnd.choice(("same", "same", "different", "different", "clear"))
        self.clock[0], heard = self.off[p.name], self.heard[p.name]
        older = "older" in self.does and self.rnd.random() < .3 and (p.id, work) in heard and heard[p.id, work][1] and \
            self.counts(heard, p, work) == heard[p.id, work][1]
        if older:
            self.older(p, work, what)
        else:
            _decide(p, self.doc, what, work)
            if what == "clear" and self.human[p.id] not in self.words(heard, work):
                return self.look(p)
        got = _held(p)[work, self.doc][p.id]
        want = {"same": SAME, "different": DIFFERENT, "clear": None}[what]
        assert got["v"][0] == want and got["at"] > heard.get((p.id, work), ("",))[0], self.told()
        assert all(got["at"] > t for (a, w), (t, _s) in heard.items() if w == work and self.human[a] == self.human[p.id]), self.told()
        heard[p.id, work] = (got["at"], want)
        self.log.append((got["at"], p.name, "older" if older else "", what, work))
        self.look(p)

    def older(self, p, work: str, what: str) -> None:
        """The same with an older ENLENS: it writes the row alone, and when it clears, its note."""
        with p, p.ws.connect() as cx:
            at, = cx.execute("SELECT decided_at FROM bib_links WHERE item_key=? AND doc_id=?", (work, self.doc)).fetchone()
            cx.execute("DELETE FROM bib_links WHERE item_key=? AND doc_id=?", (work, self.doc))
            if what == "clear":
                cx.execute("INSERT OR REPLACE INTO sync_from(kind, key, fp, person, at) VALUES ('row:biblink:cleared', ?, '', '', ?)",
                           (f"{work}|{self.doc}", at))
            else:
                cx.execute("INSERT INTO bib_links(item_key, doc_id, status, method, decided_at) VALUES (?, ?, ?, 'person', ?)",
                           (work, self.doc, SAME if what == "same" else DIFFERENT, bibchoices.choices.later(at, [at])))
            bibchoices.settle(cx, p.id)
            for pair, cs in bibchoices.now_said(cx, p.id).items():
                bibchoices.write(cx, pair, bibchoices.held(cx, pair).get(pair, {}), cs)

    def hear(self, p, other: dict) -> None:
        mine = self.heard[p.name]
        for k, v in other.items():
            if k not in mine or v[0] > mine[k][0]:
                mine[k] = v

    def exchange(self, p) -> None:
        self.clock[0] = self.off[p.name]
        if "folder" in self.does:
            with p:
                got = folder.sync_now(p.ws)
            assert not [x for x in got["problems"] if x["kind"] != "documents"], self.told()
            for name, heard in self.in_folder.items():
                if name != p.name:
                    self.hear(p, heard)
            self.in_folder[p.name] = dict(self.heard[p.name])
            self.log.append((p.name, "folder"))
            return self.look(p)
        old = [f for f in self.files if f[0] is not p]
        if "old files" in self.does and old and self.rnd.random() < .5:
            q, f, heard = self.rnd.choice(old)
        else:
            q, f, heard = self.send(self.rnd.choice([q for q in self.people if q is not p]))
        self.take(p, q, f, heard)

    def send(self, q) -> tuple:
        self.files.append((q, q.send(), dict(self.heard[q.name])))
        return self.files[-1]

    def take(self, p, q, f, heard) -> None:
        self.clock[0] = self.off[p.name]
        p.bring_in(f)
        self.hear(p, heard)
        self.log.append((p.name, "takes from", q.name))
        self.look(p)

    def look(self, p) -> None:
        heard = self.heard[p.name]
        held = {(a, pair[0]): (c["at"], c["v"][0]) for pair, cs in _held(p).items() for a, c in cs.items()}
        assert held == heard, f"{p.name}: who holds which decision\n{held}\n{heard}{self.told()}"
        for work in ("w1", "w2"):
            words = self.words(heard, work)
            assert _row(p, self.doc, work) == self.counts(heard, p, work), f"{p.name}: {work}{self.told()}"
            said = _said(p, self.doc, work)
            differ = len({s for _t, s, _a in words.values()}) > 1
            assert (said is not None) == differ and (not said or len(said) == len(words)), f"{p.name}: {work} Mixed? {said}{self.told()}"


@pytest.mark.parametrize("seed", [k + i for k in KINDS for i in range(SEEDS)])
def test_each_persons_decision_is_theirs_in_every_copy(abc, tmp_path, monkeypatch, shared_dir, clock, seed):  # noqa: F811
    laptop = Person(tmp_path, "Ben's laptop", monkeypatch)
    join_zip(laptop, abc[0], tmp_path / "laptop-project")
    team = Team([*abc, laptop], seed, clock, shared_dir)
    for _ in range(24):
        team.rnd.choice((team.decide, team.exchange, team.exchange))(team.rnd.choice(team.people))
    for _ in range(3):
        for p in team.people:
            if "folder" in team.does:
                team.exchange(p)
                continue
            q, f, heard = team.send(p)
            for x in team.people:
                if x is not p:
                    team.take(x, q, f, heard)
    assert len({frozenset(h.items()) for h in team.heard.values()}) == 1
