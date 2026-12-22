"""Whose version of a check or a set of themes a unit is, and when one version takes the place of another.

A copy says it of every version it took and did not change since, so that a third person knows whose work it passes on:
a row of `sync_seen`, kind `from:check` or `from:themes`, key the unit's, fingerprint `<state>=<person>`: "this state of
this unit is this person's, as I took it". Written in the merge that takes the version (`VersionRules._taken_from`), with
the item's other rows (sharing.rows_of) it travels; ENLENS versions that do not know the kind pass over it. The row
counts only while the unit is in that state (`marks_of`):

- the unit under the check's own id, no mark: the sender's own version;
- a sync-clash copy, no mark at all: from an older ENLENS version. The copy's name says whose it is, but its keeper may
  have changed it: `sure` is False;
- a mark for another state: whoever holds the unit changed it since, so it is theirs.

After the person, a mark can say two things more (`FLAGS`), each a word after another "=":

- `beside`: its author made this version of one that waited beside their own check. So where they are the check's maker,
  it is not their word on the check (standins.py): it waits, as a colleague's does;
- `unsaid`: it came in a file of an older ENLENS version, which does not say whose it is. The person is who sent it, until
  a file that says whose it is brings the same version.

What this copy itself took, and whose it is, stands in its own notes, never sent: `sync_from` (kind `check` or `themes`,
the state and the person whose version it is) and, when it came through someone else's file, `sync_via` (kind
`<kind>-copy`).

A version's history is the list of states its file gives for it. This copy keeps it in two parts: what the unit here has
held (`sync_seen` under the unit's kind and key, named as the unit it is a version of), and what the file it came from
said came before (kinds `said:check`, `said:themes`: it travels too, so that a third person knows an older version as
older). A file is trusted in this: whoever sends it can say that it was built on anything.
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any

from .. import people
from ..store import now
from .fingerprints import _canon, _check_unit, _fingerprints, _themes_unit, named_as, roots

FROM, SAID, PLACED = "from:", "said:", "placed:"
FLAGS = ("beside", "unsaid")
KINDS = ("check", "themes")


def unit_of(cx: sqlite3.Connection, kind: str, key: str) -> dict[str, list[dict]]:
    return _check_unit(cx, key) if kind == "check" else _themes_unit(cx, key)


def keys_of(cx: sqlite3.Connection, kind: str) -> list[str]:
    return [r[0] for r in cx.execute("SELECT hyp_id FROM hypotheses" if kind == "check" else
                                     "SELECT run_id FROM theme_runs")]


@dataclass
class Version:
    """A version of a check or a set of themes, in a colleague's file or kept here beside the unit it is a version of."""

    author: str    # whose state it is
    relayed: bool  # it came through someone else's file, not its author's own
    sure: bool     # the file says whose it is, or it is the sender's own (not: an older ENLENS version's copy)
    now: set[str] = field(default_factory=set)      # what it says now, by this copy's reading and by the one it came with
    states: set[str] = field(default_factory=set)   # the same, by every name a file may list it under
    history: set[str] = field(default_factory=set)  # every state it is said to have had
    changed: bool = False  # kept here, and this person changed it since it was taken: their own work
    aside: bool = False    # its author made it of a version that waited beside their own check (`beside`)
    unsaid: bool = False   # an older ENLENS version sent it as the sender's own: it does not say whose it is

    def flags(self) -> list[str]:
        return [w for w, on in zip(FLAGS, (self.aside, self.unsaid)) if on]

    def says(self, fps, unit: dict, canon: dict[str, str], key: str, of: str, placed: dict[str, str],
             before: tuple[str, ...] = ()) -> Version:
        """Fill in what the unit `key`, a version of `of`, says. `placed`: {a state: the state on another reading of a
        document it was placed from}; `before`: its fingerprints before this merge placed it (readings.py)."""
        named = named_as(fps, unit, canon, key, of)
        self.now = {named[0], *before[2:3]}
        self.states = {*named, *fps(unit, canon), *before}
        for s in (self.now, self.states):
            s |= {placed[x] for x in s if x in placed}
        return self


def _mark(fp: Any) -> tuple[str, str, frozenset[str]]:
    """(the state, the person, the words after them) of a mark's fingerprint."""
    state, person, *flags = [*(fp.split("=") if isinstance(fp, str) else ()), "", ""][:4]
    return state, person, frozenset(flags) & set(FLAGS)


def flags_of(cx: sqlite3.Connection, kind: str) -> dict[str, frozenset[str]]:
    """{key: the words on the mark} of this copy's units that have a mark (each has one: `note_taken`)."""
    return {k: _mark(fp)[2] for k, fp in cx.execute("SELECT key, fp FROM sync_seen WHERE kind=?", (FROM + kind,))}


def marks_of(cx: sqlite3.Connection) -> dict[tuple[str, str], tuple[str, frozenset[str]] | None]:
    """{(kind, key): (whose version it is, the words on the mark)} of the units with a mark, by the names and the readings
    of this very database; None: the unit was changed since it was taken."""
    rows: dict[tuple[str, str], list[tuple]] = {}
    for kind, key, fp in cx.execute("SELECT kind, key, fp FROM sync_seen WHERE kind IN (?, ?)",
                                    tuple(FROM + k for k in KINDS)):
        state, person, flags = _mark(fp)
        if isinstance(key, str) and state and people.ID_RE.fullmatch(person) and person != people.UNKNOWN:
            rows.setdefault((kind[len(FROM):], key), []).append((state, person, flags))
    if not rows:
        return {}
    canon, fps = _canon(cx), _fingerprints(cx)
    out: dict[tuple[str, str], tuple[str, frozenset[str]] | None] = {}
    for (kind, key), said in rows.items():
        states = fps(unit_of(cx, kind, key), canon)
        out[(kind, key)] = min(((p, w) for s, p, w in said if s in states), key=lambda x: (x[0], sorted(x[1])), default=None)
    return out


def version_of(marks: dict, kind: str, key: str, sender: str, copy_of: str | None = None, says: bool = True,
               beside: bool = True) -> Version:
    """Whose the unit `key` of a file is (`marks`: `marks_of` the file; `copy_of`: the person a sync-clash copy is named
    after, None for the unit under the check's own id; `says`: the file's ENLENS version writes marks; `beside`: the
    sender still has the unit it is a copy of; a file of the shared folder holds only what is new)."""
    if marks.get((kind, key)):
        author, flags = marks[(kind, key)]
        return Version(author, author != sender, True, aside="beside" in flags, unsaid="unsaid" in flags)
    if copy_of is not None and (kind, key) not in marks:
        return Version(copy_of, True, False)
    return Version(sender, False, True, aside=copy_of is not None and beside, unsaid=not says and (kind, key) not in marks)


def note_taken(cx: sqlite3.Connection, kind: str, key: str, fp: str, v: Version, sender: str, at: str) -> None:
    """Write down that this copy holds `v` in the state `fp`, taken from `sender`'s file: this copy's own notes, and the
    mark that travels. One already written stays as it is."""
    if v.relayed:
        people.note_via(cx, kind + "-copy", key, v.author, sender)
    else:
        people.first_hand(cx, kind + "-copy", [key])
    if cx.execute("SELECT 1 FROM sync_from WHERE kind=? AND key=? AND fp=? AND person=?",
                  (kind, key, fp, v.author)).fetchone() is None:
        cx.execute("INSERT OR REPLACE INTO sync_from(kind, key, fp, person, at) VALUES (?,?,?,?,?)",
                   (kind, key, fp, v.author, at))
    mark = "=".join([fp, v.author, *v.flags()]) if v.sure and v.author != people.UNKNOWN else ""
    cx.execute("DELETE FROM sync_seen WHERE kind=? AND key=? AND fp != ?", (FROM + kind, key, mark))
    if mark:
        cx.execute("INSERT OR IGNORE INTO sync_seen(kind, key, fp) VALUES (?,?,?)", (FROM + kind, key, mark))


def taken_with_the_project(cx: sqlite3.Connection, sender: str, says: bool) -> None:
    """A copy made from a colleague's file: every check and set of themes in it that this person did not make was taken
    from that file, as the file says whose it is."""
    marks, canon, fps, at = marks_of(cx), _canon(cx), _fingerprints(cx), now()
    for kind in KINDS:
        mine = {r[0] for r in cx.execute("SELECT key FROM shares WHERE kind=? AND owner=?", (kind, people.me()))}
        copies, of = dict(cx.execute("SELECT key, person_id FROM sync_copies WHERE kind=?", (kind,)).fetchall()), roots(cx, kind)
        gone = {r[0] for r in cx.execute("SELECT key FROM sync_removed WHERE kind=? AND person_id=?", (kind, sender))}
        for key in keys_of(cx, kind):
            v = version_of(marks, kind, key, sender, copies.get(key), says, of.get(key, key) not in gone)
            if key not in mine and v.author != people.me():
                note_taken(cx, kind, key, fps(unit_of(cx, kind, key), canon)[0], v, sender, at)


def changed_here(cx: sqlite3.Connection, kind: str, keys: list[str]) -> set[str]:
    """Those of these units that this person changed since they took them: their own work now."""
    took = dict(cx.execute("SELECT key, fp FROM sync_from WHERE kind=?", (kind,)).fetchall())
    keys = [k for k in keys if k in took]
    if not keys:
        return set()
    canon, fps = _canon(cx), _fingerprints(cx)
    return {k for k in keys if took[k] not in fps(unit_of(cx, kind, k), canon)}


def moved(cx: sqlite3.Connection, kind: str, key: str, was: str, now_: str) -> None:
    """*Read with the new reader* moved a unit that was as it was taken: it still is, in its new state."""
    cx.execute("UPDATE sync_from SET fp=? WHERE kind=? AND key=? AND fp=?", (now_, kind, key, was))
    for (fp,) in cx.execute("SELECT fp FROM sync_seen WHERE kind=? AND key=? AND substr(fp, 1, ?)=?",
                            (FROM + kind, key, len(was) + 1, was + "=")).fetchall():
        cx.execute("UPDATE OR REPLACE sync_seen SET fp=? WHERE kind=? AND key=? AND fp=?",
                   (now_ + fp[len(was):], FROM + kind, key, fp))


@contextmanager
def as_taken(cx: sqlite3.Connection, units: list[tuple[str, str]] | None = None):
    """Around a change of the rows that is nobody's change of a check or a set of themes (a codebook renamed a code its tag
    names; a zip leaves out what this copy knows of a document from the shared folder): each unit that was as it was
    taken still is (`moved`). `units`: [(kind, key)] it can touch, None for all."""
    noted = {tuple(r) for r in cx.execute("SELECT kind, key FROM sync_from WHERE kind IN (?, ?)", KINDS)} | {
        (r[0][len(FROM):], r[1]) for r in cx.execute("SELECT DISTINCT kind, key FROM sync_seen WHERE kind IN (?, ?)",
                                                     tuple(FROM + k for k in KINDS))}
    noted = sorted(noted if units is None else noted & set(units))

    def states() -> dict[tuple[str, str], str]:
        if not noted:
            return {}
        canon, fps = _canon(cx), _fingerprints(cx)
        return {(kind, key): fps(unit_of(cx, kind, key), canon)[0] for kind, key in noted}

    before = states()
    yield
    for (kind, key), now_ in states().items():
        if now_ != before[(kind, key)]:
            moved(cx, kind, key, before[(kind, key)], now_)


def held_now(cx: sqlite3.Connection, kind: str, keys: list[str]) -> None:
    """Write down what these units say now among what they were (`fingerprints.record_seen` does it for all of them)."""
    if keys:
        canon, fps, of = _canon(cx), _fingerprints(cx), roots(cx, kind)
        cx.executemany("INSERT OR IGNORE INTO sync_seen(kind, key, fp) VALUES (?,?,?)", [
            (kind, k, f) for k in keys for f in named_as(fps, unit_of(cx, kind, k), canon, k, of.get(k, k))])


class VersionRules:
    """A part of `merge._Merge`: whose version each unit of the file is, and what this copy writes down of it."""

    def _takes(self, kind: str, key: str, v: Version) -> None:
        """This copy holds `v` as the unit `key` from now on (written down at the end: `_taken_from`)."""
        self.taken[(kind, key)] = v

    def _maker(self, cx: sqlite3.Connection, kind: str, key: str) -> str | None:
        """Who made the check or set of themes `key` (a unit's own id): as this copy knows it; one held here without a
        row is this person's own. Only of one this copy did not hold does the file say it. None: not known."""
        r = cx.execute("SELECT owner FROM shares WHERE kind=? AND key=?", (kind, key)).fetchone()
        if r is None and (kind, key) in self.items_before:
            return self.me
        if r is None and self.icx.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='shares'").fetchone():
            r = self.icx.execute("SELECT owner FROM shares WHERE kind=? AND key=?", (kind, key)).fetchone()
        return r[0] if r and r[0] and r[0] != people.UNKNOWN else None

    def _one_person(self, cx: sqlite3.Connection, a: str | None, b: str | None) -> bool:
        """Whether two ids are one human (two accounts of one person count as one); someone unknown is no one else."""
        return bool(a and b) and people.UNKNOWN not in (a, b) and (a == b or b in people.group(cx, a))

    def _version_here(self, cx: sqlite3.Connection, kind: str, ck: str, st: dict) -> tuple[dict, Version]:
        """(the sync-clash copy `ck` kept here, the version it is). One changed since it was taken is this person's own."""
        unit, note = unit_of(cx, kind, ck), st["took"].get(ck)
        changed = note is not None and note[0] not in st["fps"](unit, st["canon_here"])
        via = ck in st["via"] and not changed
        author = self.me if changed else note[1] if note else st["via"].get(ck) or st["copies"][ck]["person_id"]
        flags = () if changed else st["flags"].get(ck, ())
        v = Version(author, via, not via or ck in st["flags"], changed=changed, aside="beside" in flags,
                    unsaid="unsaid" in flags, history=st["seen"].get(ck, set()) | st["said"].get(ck, set()))
        return unit, v.says(st["fps"], unit, st["canon_here"], ck, st["copies"][ck]["of"], st["placed"].get(ck, {}))

    def _between(self, cx: sqlite3.Connection, v: Version, c: Version) -> str | None:
        """What an incoming version `v` is to a version `c` kept here (beside the check, or in its place while its
        maker's is not here), the first that holds:
        - "same": they say the same;
        - "newer": `v` was built on `c`, or is its author's next one: it takes `c`'s place, whoever wrote them;
        - "older": `c` was built on `v`, or is its author's later one: nothing comes in. Tried after "newer", so when
          someone goes back to an earlier version, each being in the other's history, the file taken last counts;
        - with no link between two versions of one person, that person's own file counts: "newer" when `v` came from it
          and `c` through someone else, "waits" (for that file) the other way round;
        - None: `v` comes in beside `c`.
        What this person changed is never replaced. A copy in the file of an older ENLENS version (not `sure`) may
        have been changed by its keeper: it replaces only what came in the same way."""
        one = self._one_person(cx, v.author, c.author)
        if v.now & c.now:
            return "same"
        if c.changed:
            return "older" if v.states & c.history else None
        if c.states & v.history and (v.sure or (one and c.relayed)):
            return "newer"
        if v.states & c.history if one else self._built_on(v, c):
            return "older"
        if one and c.relayed and not v.relayed and v.aside == c.aside:
            return "newer"
        return "waits" if one and v.relayed and not (v.sure and c.relayed) else None

    @staticmethod
    def _known_as(st: dict, key: str, v: Version) -> None:
        """What `_kept` says of the unit `key`, now that it is `v` (the rows are written at the end: `_taken_from`)."""
        for name in ("via", "flags"):
            st[name].pop(key, None)
        if v.relayed:
            st["via"][key] = v.author
        if v.sure:
            st["flags"][key] = frozenset(v.flags())

    @staticmethod
    def _built_on(v: Version, c: Version) -> bool:
        """Whether `v` brings nothing new beside `c`, another person's version that was built on it: when `c`'s history
        has its state and every state its own file gives for it. So the order of files does not show, and a file that
        knows of any other state brings `v` in; but a file that wrongly claims all of someone's history hides their
        version until they change it. The other choice is to say never: a person's own file then always brings their
        version back beside the one built on it, and only a newer one of their own replaces it."""
        return bool(v.states & c.history) and v.history - v.states <= c.history

    def _remembers(self, cx: sqlite3.Connection, kind: str, ck: str, st: dict, held: set[str], said: set[str]) -> None:
        """The copy `ck` has held these states, and its author's file said these came before."""
        for of, have, rows in (("", st["seen"], held), (SAID, st["said"], said)):
            cx.executemany("INSERT OR IGNORE INTO sync_seen(kind, key, fp) VALUES (?,?,?)",
                           [(of + kind, ck, f) for f in sorted(rows)])
            have.setdefault(ck, set()).update(rows)

    def _taken_from(self, cx: sqlite3.Connection) -> None:
        """The state of each unit taken in this merge, as this copy holds it now, and whose it is: while it stays so, it
        is that person's version here and, for a third person, in what this copy sends."""
        canon, fps = _canon(cx), _fingerprints(cx)
        for (kind, key), v in self.taken.items():
            unit = unit_of(cx, kind, key)
            if unit["hypotheses" if kind == "check" else "theme_runs"]:
                note_taken(cx, kind, key, fps(unit, canon)[0], v, self.sender["id"], self.at)
