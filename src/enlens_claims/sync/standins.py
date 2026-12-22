"""Which version of a check or a set of themes is "the check" here, and which wait beside it.

The unit under the check's own id is its maker's version, or this person's own edit. While no version of the maker's is
here, the first colleague's version stands in for it. Every other version waits beside it, as a sync-clash copy.

A version that comes in is set against that unit first (`_to_check`), then against those that wait (`merge._follow`).
One of the maker's that finds a stand-in, or work under way, in its place comes in beside it. `_settle`, near the end of
every merge, then puts it in its place. It works on what this copy holds alone, never on the file: so it also finishes
what waited for work to end, and mends what an earlier version left, whoever's file is brought in.

So once a version of the maker's is here, the same files end the same in any order.
"""
from __future__ import annotations

import sqlite3

from .. import people
from ..store import DOC_MARK
from ..tasks import _h
from .common import ID_COLS, _rows, _sha, _tokens
from .fingerprints import _plain, _running, check_tasks, themes_tasks
from .versions import FROM, PLACED, SAID, Version, _mark, moved, unit_of

# the rows of a unit that hold its ids: (table, the column that says whose they are, its values)
_CHECK_ROWS = (("hypotheses", "hyp_id"), ("user_claims", "hyp_id"), ("verifications", "subject_id"),
               ("second_opinions", "subject_id"), ("judgements", "claim_id"))
_THEMES_ROWS = (("theme_runs", "run_id"), ("themes", "run_id"), ("theme_members", "run_id"))


def _give_ids(cx: sqlite3.Connection, table: str, where: str, args: tuple, mp: dict[str, str]) -> None:
    """The rows of `table` name the ids of `mp` as it says."""
    for r in _rows(cx, f"SELECT rowid AS _row, * FROM {table} WHERE {where}", args):
        new = {c: _tokens(v, mp) for c, v in r.items() if c in ID_COLS and isinstance(v, str)}
        new = {c: v for c, v in new.items() if v != r[c]}
        if new:
            cx.execute(f"UPDATE {table} SET {', '.join(c + '=?' for c in new)} WHERE rowid=?", (*new.values(), r["_row"]))


def rename(cx: sqlite3.Connection, kind: str, key: str, to: str, mp: dict[str, str]) -> None:
    """The unit `key` of this copy is `to` from now on (`mp`: its own ids -> their new ones), with everything that hangs
    on them: excerpts, judgements, tasks and answers, whose version it is and what it was. Its earlier versions
    (history.py) and the research log's entries stay with the id: they are about the check."""
    q = ",".join("?" * len(mp))
    where, args = check_tasks(key, list(mp)) if kind == "check" else themes_tasks(key)  # (a check of one part: both have one id)
    tids = [r[0] for r in cx.execute(f"SELECT task_id FROM tasks WHERE {where}", tuple(args))]
    if kind == "check":
        # an excerpt's id is made of the task that read it and its passage (tasks.py): made again, so that a later
        # reading of it finds the same row; one of no task here gets the mark `merge._put` gives it, or loses it
        for ver, part, pg in cx.execute(f"SELECT ver_id, subject_id, passage_id FROM verifications WHERE subject_id IN ({q})",
                                        tuple(mp)).fetchall():
            by = next((t for t in tids if ver.startswith(f"v{_h(t, pg or '')}")), None)
            if by:
                was = f"v{_h(by, pg or '')}"
                new = f"v{_h(_tokens(by, mp), pg or '')}{ver[len(was):]}"
            else:
                new = ver.removesuffix("-" + _sha(part)[:6]) + ("" if part.startswith(mp[part]) else "-" + _sha(mp[part])[:6])
            if new != ver:
                cx.execute("UPDATE verifications SET ver_id=? WHERE ver_id=?", (new, ver))
        for (k,) in cx.execute("SELECT key FROM sync_via WHERE kind='judgement'").fetchall():
            claim, _, rest = k.partition("|")
            if claim in mp:
                cx.execute("UPDATE sync_via SET key=? WHERE kind='judgement' AND key=?", (f"{mp[claim]}|{rest}", k))
    for table, col in _CHECK_ROWS if kind == "check" else _THEMES_ROWS:
        _give_ids(cx, table, f"{col} IN ({q})", tuple(mp), mp)
    for t in tids:
        for table in ("results", "ai_sent", "tasks"):
            _give_ids(cx, table, "task_id=?", (t,), mp)
        cx.execute("UPDATE OR REPLACE meta SET key=? WHERE key=?", (DOC_MARK + _tokens(t, mp), DOC_MARK + t))
    for mark in ("h:", "r:"):
        cx.execute("UPDATE OR REPLACE meta SET key=? WHERE key=?", (DOC_MARK + mark + to, DOC_MARK + mark + key))
    for k in (kind, FROM + kind, SAID + kind, PLACED + kind):
        cx.execute("UPDATE OR REPLACE sync_seen SET key=? WHERE kind=? AND key=?", (to, k, key))
    cx.execute("UPDATE OR REPLACE sync_from SET key=? WHERE kind=? AND key=?", (to, kind, key))
    cx.execute("UPDATE OR REPLACE sync_via SET key=? WHERE kind=? AND key=?", (to, kind + "-copy", key))


class StandInRules:
    """A part of `merge._Merge`."""

    def _check_here(self, cx: sqlite3.Connection, kind: str, key: str, st: dict) -> tuple[dict, Version, str | None, bool]:
        """(the unit under the check's own id, the version it is, who made the check, whether it is a stand-in). One
        without a note, or changed since it was taken, is this person's own edit."""
        unit, note, maker = unit_of(cx, kind, key), st["took"].get(key), self._maker(cx, kind, key)
        taken = note is not None and note[0] in st["fps"](unit, st["canon_here"]) and note[1] != self.me
        flags = st["flags"].get(key, ()) if taken else ()
        v = Version(note[1] if taken else self.me, taken and key in st["via"], True, changed=not taken,
                    aside="beside" in flags, unsaid="unsaid" in flags,
                    history=st["seen"].get(key, set()) | st["said"].get(key, set()))
        v.says(st["fps"], unit, st["canon_here"], key, key, st["placed"].get(key, {}))
        return unit, v, maker, bool(taken and maker and not self._makers(cx, v, maker))

    def _makers(self, cx: sqlite3.Connection, v: Version, maker: str | None) -> bool:
        """Whether `v` is the maker's word on the check: not what they made of a version that waits beside it."""
        return self._one_person(cx, v.author, maker) and not v.aside

    def _to_check(self, cx: sqlite3.Connection, v: Version, c: Version, maker: str | None, stand_in: bool) -> str | None:
        """What an incoming version `v` is to `c`, the unit under the check's own id: "same", "newer" (it takes its
        place), "older" (nothing comes in), "waits" (as in `_between`), or None: it comes in beside it.

        Only the maker's own version ever takes the place of the maker's, or of this person's edit, and only when it was
        built on it. A stand-in is a version like those that wait (`_between`), but the maker's comes in whatever the
        stand-in says of it (`_settle` puts it in its place). Where no one knows who made the check, whoever's version was
        built on the one here takes its place."""
        if v.now & c.now:
            return "same"
        makers = self._makers(cx, v, maker)
        if stand_in:
            return None if makers else self._between(cx, v, c)
        newer = bool(v.sure and c.states & v.history and (maker is None or makers) and self._may_replace(cx, v, c, maker))
        if newer and makers and not v.relayed and not c.changed:
            return "newer"  # (before "older": when its maker went back to an earlier version, their own file counts)
        if v.states & c.history:
            return "older"
        return "newer" if newer else None

    def _may_replace(self, cx: sqlite3.Connection, v: Version, c: Version, maker: str | None) -> bool:
        """Roles (H5, DESIGN-roles §4.9): a check this person made is replaced by no file, whatever it says it had (in a
        shared folder everyone has everyone's states), but by one that is known to be their other account's (both send
        their private work: selfsync.py), or while it is here as it was taken from the author of `v`."""
        from .. import sharing

        return not self._one_person(cx, maker, self.me) or not c.changed and c.author == v.author or \
            self.first_hand and sharing._partner(cx, self.me) == self.sender["id"]

    def _takes_its_place(self, cx: sqlite3.Connection, ck: str, w: Version, v: Version, maker: str | None, stand_in: bool,
                         st: dict) -> bool:
        """Whether the version `w`, which waits as `ck`, is the check, and not `v`, the one that is here as it."""
        makers = self._makers(cx, w, maker)
        if not w.sure or w.changed or not (makers or maker is None):
            return False
        if stand_in:
            return True
        if w.states & v.history or st["placed"].get(ck) or not self._may_replace(cx, w, v, maker):
            return False  # (one placed on another reading of a document may have lost places: `lossy_move`)
        # built on it, or of the maker's two accounts the one the check is noted as
        return bool(v.states & w.history) or not v.changed and w.author == maker != v.author

    def _to_waiting(self, cx: sqlite3.Connection, kind: str, ck: str, st: dict, v: Version, w: Version) -> str | None:
        """What `v` is to `w`, which waits here as `ck` (`_between`), but that a version of the maker's that waits for its
        place gives way to nothing built on it: `_settle` puts it there. Every step that takes a waiting version away asks
        this, or `_settle`, which knows it too."""
        how, key = self._between(cx, v, w), st["copies"][ck]["of"]
        if how == "newer" and key in st["here"]:
            _u, c, maker, stand_in = self._check_here(cx, kind, key, st)
            if self._takes_its_place(cx, ck, w, c, maker, stand_in, st) and not self._makers(cx, v, maker):
                return None
        return how

    def _settle(self, cx: sqlite3.Connection, kind: str) -> None:
        """The last step: a version of the maker's that waits beside a stand-in, or beside the version it was built on,
        takes its place; and of the versions that wait, those that another was built on go. What has work under way
        stays for a later merge."""
        st = self._kept(cx, kind)
        copies, here = st["copies"], st["here"]
        beside: dict[str, list[str]] = {}
        for ck in sorted(copies):
            if ck in here:
                beside.setdefault(copies[ck]["of"], []).append(ck)
        for key in sorted(k for k in beside if k in here and k not in copies):
            c, v, maker, stand_in = self._check_here(cx, kind, key, st)
            waiting = {ck: self._version_here(cx, kind, ck, st) for ck in beside[key]}
            busy = {ck for ck, (u, _w) in waiting.items() if _running(u)}

            found = [ck for ck, (_u, w) in waiting.items() if self._takes_its_place(cx, ck, w, v, maker, stand_in, st)]
            if found:
                ck = max(found, key=lambda k: (waiting[k][1].author == maker, not waiting[k][1].relayed, min(waiting[k][1].now)))
                if not _running(c) and ck not in busy:
                    self._change_places(cx, kind, key, ck, st, v, waiting.pop(ck)[1])
                    found = []
                    for other, (_u, w) in waiting.items():
                        how = self._between(cx, self._check_here(cx, kind, key, st)[1], w)
                        if how in ("same", "newer") and other not in busy:
                            self._merge_away(cx, kind, other, key, key, st, False)
            for a, (_u, w) in waiting.items():
                if a in here and a not in busy and a not in found and not w.changed:  # (`found`: they wait for their place)
                    for b, (_x, by) in waiting.items():
                        if b != a and b in here and by.sure and self._built_on(w, by) and not by.states & w.history:
                            self._merge_away(cx, kind, a, b, key, st, False)
                            break

    def _change_places(self, cx: sqlite3.Connection, kind: str, key: str, ck: str, st: dict, was: Version,
                       v: Version) -> None:
        """The version `v`, which waits as `ck`, becomes the check `key`; the one that was (`was`) waits beside it, or goes
        when `v` was built on it. Both units are this copy's: their ids are changed here, not by the merge's own map
        (`self.ids`), in which the ids of the file's unit and of this one are the same words."""
        from .. import history, sharing

        old, new = unit_of(cx, kind, key), unit_of(cx, kind, ck)
        goes = not st["placed"].get(ck) and (bool(was.states & v.history) or self._between(cx, v, was) == "newer")
        whose = "your" if v.author == self.me else f"{sharing.names_of(cx).get(v.author) or 'a colleague'}'s"
        history.snapshot(self.ws, cx, kind, key, f"before {whose} own version took its place")
        if kind == "check":  # (what was said of `ck` when it came in is said of the check now)
            self.counting = [x for x in self.counting if x["hyp_id"] != ck]
            self._note_counting(old, new, key, None)
        mark, n = _sha(st["fps"](old, st["canon_here"])[1])[:6], 0
        while any(f"{key}-{mark}" in st[of] for of in ("here", "copies", "gone")):
            n += 1
            mark = _sha(mark, was.author, n)[:6]
        beside = f"{key}-{mark}"
        old_ids = [key] + [c["claim_id"] for c in old.get("user_claims", [])]
        new_ids = [ck] + [c["claim_id"] for c in new.get("user_claims", [])]
        away = {i: f"{i}-{mark}" for i in old_ids}
        into = _plain(new_ids, ck, key)
        said_of = {ck: st["seen"].get(ck, set()) | st["said"].get(ck, set()), key: st["seen"].get(key, set()) | st["said"].get(key, set())}
        for unit, a, b, mp in ((old, key, beside, away), (new, ck, key, into)):
            before = st["fps"](unit, st["canon_here"])[0]
            rename(cx, kind, a, b, mp)
            moved(cx, kind, b, before, st["fps"](unit_of(cx, kind, b), st["canon_here"])[0])
        # the check's states are now those of the version that is it. The other keeps what it says now as its own, and what
        # came before as said of it: no version of the maker's was built on that
        cx.execute("DELETE FROM sync_seen WHERE kind IN (?, ?) AND key IN (?, ?)", (kind, SAID + kind, key, beside))
        for k in (key, beside):
            st["seen"].pop(k, None)
            st["said"].pop(k, None)
        self._remembers(cx, kind, key, st, v.states | said_of[ck], set())
        self._remembers(cx, kind, beside, st, was.states, said_of[key] - was.states)
        cx.execute("UPDATE sync_copies SET key=?, person_id=?, at=? WHERE kind=? AND key=?", (beside, was.author, self.at, kind, ck))
        cx.execute("UPDATE OR REPLACE shares SET key=? WHERE kind=? AND key=?", (beside, kind, ck))
        cx.execute("INSERT OR IGNORE INTO shares(kind, key, state, owner, title) SELECT kind, ?, 'private', owner, title FROM "
                   "shares WHERE kind=? AND key=?", (beside, kind, key))  # (never without a mark: that says it is one's own)
        st["copies"][beside] = {**st["copies"].pop(ck), "person_id": was.author, "at": self.at}
        st["here"].discard(ck)
        st["here"].add(beside)
        for name in ("via", "placed"):
            was_of, of_new = st[name].pop(key, None), st[name].pop(ck, None)
            st[name].update({k: x for k, x in ((beside, was_of), (key, of_new)) if x is not None})
        for k in (key, ck, beside):  # (their notes and marks went with them, in the states they have under these ids)
            for name, sql, args, value in (
                    ("took", "SELECT fp, person FROM sync_from WHERE kind=? AND key=?", (kind, k), tuple),
                    ("flags", "SELECT fp FROM sync_seen WHERE kind=? AND key=?", (FROM + kind, k), lambda r: _mark(r[0])[2])):
                row = cx.execute(sql, args).fetchone()
                st[name].pop(k, None)
                if row:
                    st[name][k] = value(row)
        rep = self.r["checks" if kind == "check" else "themes"]
        rep["clash"] = [x for x in rep["clash"] if x["hyp_id" if kind == "check" else "run_id"] != ck]
        if kind == "check":
            self._my_word(cx, away)
        if goes:
            self._merge_away(cx, kind, beside, key, key, st, False)
            rep["updated"] += 1
        else:
            text = new["hypotheses"][0]["text"] if kind == "check" else None
            rep.setdefault("took_place", []).append({"text": text, "maker": v.author, "other": was.author})

    def _my_word(self, cx: sqlite3.Connection, away: dict[str, str]) -> None:
        """This person judged the excerpts of the version that stood in for the check: what they said holds on the
        maker's version too, where it has the excerpt and they said nothing on it (a colleague's: `_by_excerpt`)."""
        mine = people.group(cx, self.me)
        q = ",".join("?" * len(mine))
        for part, aside in away.items():
            cx.execute("INSERT OR IGNORE INTO judgements(claim_id, passage_id, person_id, verdict, note, at, quote, start, end) "
                       "SELECT ?, passage_id, person_id, verdict, note, at, quote, start, end FROM judgements WHERE "
                       f"claim_id=? AND person_id IN ({q}) AND passage_id IN (SELECT passage_id FROM verifications WHERE "
                       "subject_kind='user_claim' AND subject_id=?)", (part, aside, *mine, part))
        people.refresh(cx, [*away, *away.values()], self.me)
