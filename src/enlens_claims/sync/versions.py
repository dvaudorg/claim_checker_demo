"""Whose version of a check or a set of themes a unit is.

A copy says it of every version it took and did not change since, so that a third person knows whose work it passes on:
a row of `sync_seen`, kind `from:check` or `from:themes`, key the unit's, fingerprint `<state>=<person>`: "this state of
this unit is this person's, as I took it". Written in the merge that takes the version (`VersionRules._taken_from`), with
the item's other rows (sharing.rows_of) it travels; ENLENS versions that do not know the kind pass over it. The row
counts only while the unit is in that state (`marks_of`):

- the unit under the check's own id, no mark: the sender's own version;
- a sync-clash copy, no mark at all: from an older ENLENS version. The copy's name says whose it is, but its keeper may
  have changed it: `sure` is False;
- a mark for another state: whoever holds the unit changed it since, so it is theirs.

What this copy itself took, and whose it is, stands in its own notes, never sent: `sync_from` (kind `check` or `themes`,
the state and the person whose version it is) and, when it came through someone else's file, `sync_via` (kind
`<kind>-copy`).
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from .. import people
from ..store import now
from .fingerprints import _canon, _check_unit, _fingerprints, _themes_unit

FROM = "from:"
KINDS = ("check", "themes")


def unit_of(cx: sqlite3.Connection, kind: str, key: str) -> dict[str, list[dict]]:
    return _check_unit(cx, key) if kind == "check" else _themes_unit(cx, key)


def keys_of(cx: sqlite3.Connection, kind: str) -> list[str]:
    return [r[0] for r in cx.execute("SELECT hyp_id FROM hypotheses" if kind == "check" else
                                     "SELECT run_id FROM theme_runs")]


@dataclass
class Version:
    """A version of a check or a set of themes in a colleague's file."""

    author: str    # whose state it is
    relayed: bool  # it came through someone else's file, not its author's own
    sure: bool     # the file says whose it is, or it is the sender's own (not: an older ENLENS version's copy)


def marks_of(cx: sqlite3.Connection) -> dict[tuple[str, str], str | None]:
    """{(kind, key): whose version it is} of the units with a mark, by the names and the readings of this very database;
    None: the unit was changed since it was taken."""
    rows: dict[tuple[str, str], list[tuple[str, str]]] = {}
    for kind, key, fp in cx.execute("SELECT kind, key, fp FROM sync_seen WHERE kind IN (?, ?)",
                                    tuple(FROM + k for k in KINDS)):
        state, _, person = fp.partition("=") if isinstance(fp, str) else ("", "", "")
        if isinstance(key, str) and state and people.ID_RE.fullmatch(person) and person != people.UNKNOWN:
            rows.setdefault((kind[len(FROM):], key), []).append((state, person))
    if not rows:
        return {}
    canon, fps = _canon(cx), _fingerprints(cx)
    out: dict[tuple[str, str], str | None] = {}
    for (kind, key), said in rows.items():
        states = fps(unit_of(cx, kind, key), canon)
        out[(kind, key)] = min((p for s, p in said if s in states), default=None)
    return out


def version_of(marks: dict[tuple[str, str], str | None], kind: str, key: str, sender: str,
               copy_of: str | None = None) -> Version:
    """Whose the unit `key` of a file is (`marks`: `marks_of` the file; `copy_of`: the person a sync-clash copy is named
    after, None for the unit under the check's own id)."""
    if marks.get((kind, key)):
        author = marks[(kind, key)]
        return Version(author, author != sender, True)
    if copy_of is not None and (kind, key) not in marks:
        return Version(copy_of, True, False)
    return Version(sender, False, True)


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
    mark = f"{fp}={v.author}" if v.sure and v.author != people.UNKNOWN else ""
    cx.execute("DELETE FROM sync_seen WHERE kind=? AND key=? AND fp != ?", (FROM + kind, key, mark))
    if mark:
        cx.execute("INSERT OR IGNORE INTO sync_seen(kind, key, fp) VALUES (?,?,?)", (FROM + kind, key, mark))


def taken_with_the_project(cx: sqlite3.Connection, sender: str) -> None:
    """A copy made from a colleague's file: every check and set of themes in it that this person did not make was taken
    from that file, as the file says whose it is."""
    marks, canon, fps, at = marks_of(cx), _canon(cx), _fingerprints(cx), now()
    for kind in KINDS:
        mine = {r[0] for r in cx.execute("SELECT key FROM shares WHERE kind=? AND owner=?", (kind, people.me()))}
        copies = dict(cx.execute("SELECT key, person_id FROM sync_copies WHERE kind=?", (kind,)).fetchall())
        for key in keys_of(cx, kind):
            v = version_of(marks, kind, key, sender, copies.get(key))
            if key not in mine and v.author != people.me():
                note_taken(cx, kind, key, fps(unit_of(cx, kind, key), canon)[0], v, sender, at)


def moved(cx: sqlite3.Connection, kind: str, key: str, was: str, now_: str) -> None:
    """*Read with the new reader* moved a unit that was as it was taken: it still is, in its new state."""
    cx.execute("UPDATE sync_from SET fp=? WHERE kind=? AND key=? AND fp=?", (now_, kind, key, was))
    for (fp,) in cx.execute("SELECT fp FROM sync_seen WHERE kind=? AND key=? AND substr(fp, 1, ?)=?",
                            (FROM + kind, key, len(was) + 1, was + "=")).fetchall():
        cx.execute("UPDATE OR REPLACE sync_seen SET fp=? WHERE kind=? AND key=? AND fp=?",
                   (now_ + fp[len(was):], FROM + kind, key, fp))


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

    def _taken_from(self, cx: sqlite3.Connection) -> None:
        """The state of each unit taken in this merge, as this copy holds it now, and whose it is: while it stays so, it
        is that person's version here and, for a third person, in what this copy sends."""
        canon, fps = _canon(cx), _fingerprints(cx)
        for (kind, key), v in self.taken.items():
            unit = unit_of(cx, kind, key)
            if unit["hypotheses" if kind == "check" else "theme_runs"]:
                note_taken(cx, kind, key, fps(unit, canon)[0], v, self.sender["id"], self.at)
