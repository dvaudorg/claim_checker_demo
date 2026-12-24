"""Codebooks in a merge (0.18: split out of sync.py): which of the colleague's codebooks come in, which bring yours up
to date, which are merged code by code and which are kept beside yours, and how labels follow a codebook's renames and
merges afterwards.

`CodebookRules` is a part of `merge._Merge`: its methods use the merge's state (the two copies, the names of
codebooks that differ, the files to copy once the database is merged).

0.18: a codebook both copies changed since they last exchanged it is merged code by code, with the codebook editor's
model (codebooks.py: each code has a stable id, renames and merges are events, removed codes keep their definitions).
Each exchange writes down the state of every code (`sync_seen`, kind "code", key `<codebook>/<code id>`), so for each
code:

- the same in both: nothing to do;
- changed on one side only (the other side's state is one this side had): the newer version, from either side;
- changed on both sides: yours stays, and the colleague's version is kept beside it in the side file (`clashes`), so
  nothing is lost: the editor shows it, and `codebooks.settle_clash` keeps one of the two;
- new on one side: it comes in; removed or merged away on one side, unchanged on the other: it goes (its labels wait
  under *Removed codes*, or follow the merge); removed here but changed there since: it stays removed, and their
  version is kept as a clash;
- the codebook's own settings (its title, what a code is called) are one more such unit (`<codebook>/~`);
- renames and merges of either side are kept in order, so the labels of both follow them (`codebooks.follow_here`).

Hunt phase 2 (S5, S6, N1, N2): a state this copy has *had* is written down as such (`sync_seen`) only when the merged
codebook holds all of theirs; a state it only *met* (their wording of a code both changed, a code they removed) goes
under `meta` key `codebook_met:<name>`, which is never sent, so the colleague does not take it for one this copy has
had and does not replace its own wording with it. A codebook is brought up to date whole only when nothing of this
copy's is missing from theirs (`_older_whole`); a codebook brought up to date whole keeps the version it had in
*History*. The states of a codebook that came in or was merged are written down at once (`run`), so a change made
right after is told from a change of both. Opposite merges are judged for each side by that side's own events, and a
ring of merges is closed by undoing the one that closes it (`opposite_merges`).

A codebook of the same name made separately in each copy (no state in common) is not merged: it is kept beside yours
as a sync-clash copy, as before 0.18.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from pathlib import Path
from typing import Any

from ..codebooks import _next_stamp
from ..frameworks import name_key
from .fingerprints import HEAD, _codebook_fp, _home_codebooks, code_fp, codebook_state, head_fp


def _event_order(e: dict) -> tuple:
    """Where a codebook's event (a rename, a merge of codes) goes among the others: by its time, its number, then its
    id, so two copies holding the same events order them alike (the time is to the second; a number that is not one
    counts as 0)."""
    try:
        seq = int(e.get("seq") or 0)
    except (TypeError, ValueError):
        seq = 0
    return str(e.get("at") or ""), seq, str(e.get("id") or "")


def opposite_merges(events: list[dict], settled: bool = False) -> list[tuple[dict, dict]]:
    """Hunt phase 1.5 (wave 4 review): two merges of the same two codes into each other (one copy merged A into B, a
    colleague B into A): [(the merge that stands, the one undone)], the earlier standing (`_event_order`, the same in
    every copy), each pair once and only while no undo of it is in the list (`settled`: those too). Kept, both took
    every label of the two codes out of the codebook: after one exchange each way it held neither code.

    Hunt phase 2: also a ring of three or more (A into B, B into C, C into A): the merge that closes the ring (the
    last of them) is undone; the merge given with it is the one that took its target away."""
    merges = sorted((e for e in events if isinstance(e, dict) and e.get("op") == "merge" and e.get("uid")
                     and e.get("into_uid") and e.get("id")), key=_event_order)
    undone = set() if settled else {e.get("undoes") for e in events if isinstance(e, dict) and e.get("op") == "unmerge"}
    stands: dict[str, dict] = {}  # a code -> the merge that stands and took it away
    out = []
    for e in merges:
        if e["id"] in undone:
            continue
        at, met = e["into_uid"], set()
        while at in stands and at not in met:  # where its target has gone by the merges that stand
            met.add(at)
            at = stands[at]["into_uid"]
        if at == e["uid"] and e["into_uid"] in stands:
            out.append((stands[e["into_uid"]], e))  # back at its own code: it closes a ring
        else:
            stands.setdefault(e["uid"], e)
    return out


def out_of_rings(removed: dict[str, dict], names: dict[str, str], events: list[dict]) -> dict[str, dict]:
    """The codes removed here (`removed`), without a ring: a code can be merged into two others, in two copies, and one of those
    into it in a third; then each is noted as merged into the other, and neither is a code any more. The earliest merge of the
    list that leads out of the ring holds then, in every copy. `names`: {code: its name} of the codebook."""
    def end(u: str) -> str | None:
        seen: set[str] = set()
        while u not in names and (removed.get(u) or {}).get("merged_into_uid"):
            if u in seen:
                return None
            seen.add(u)
            u = removed[u]["merged_into_uid"]
        return u

    undone = {e.get("undoes") for e in events if e.get("op") == "unmerge"}
    out = removed
    for e in sorted((e for e in events if e.get("op") == "merge" and e.get("id") not in undone), key=_event_order):
        u, into = e.get("uid"), e.get("into_uid")
        if u in out and into and end(u) is None and end(into) is not None:
            removed = out = {**out, u: {**out[u], "merged_into": names.get(into) or str((out.get(into) or {}).get("code") or e["to"]),
                                        "merged_into_uid": into}}
    return out


def undone_by_hand(events: list[dict], heard: set) -> set[str]:
    """The codes a merge took away and someone brought back themselves (*Bring it back*, or an earlier version restored),
    which a copy that knows only the changes `heard` has not learned. Its codebook lacks the code by the merge alone."""
    last: dict[str, dict] = {}
    for e in sorted((e for e in events if e.get("op") in ("merge", "unmerge") and e.get("uid")), key=_event_order):
        last[e["uid"]] = e
    return {uid for uid, e in last.items() if e["op"] == "unmerge" and not e.get("undoes") and e.get("id") not in heard}


def undo_event(later: dict) -> dict:
    """The event that undoes merge `later` (see `opposite_merges`): its code comes back with the labels it gave; the
    same id in every copy."""
    try:
        seq = int(later.get("seq") or 0) + 1
    except (TypeError, ValueError):
        seq = 1
    return {"op": "unmerge", "from": later["to"], "to": later["from"], "was": later["from"], "uid": later["uid"],
            "undoes": later["id"], "id": "u" + hashlib.sha1(str(later["id"]).encode()).hexdigest()[:11],
            "at": later.get("at"), "seq": seq}


def renamed_since(new: dict, old: dict, new_meta: dict, old_meta: dict) -> bool:
    """Whether a code (`new`) is `old` renamed or reworded, once or more, by the list of changes that came with it, and nothing else
    (a merge that was undone changed nothing).
    Someone who took two renames in one file never held the state between them, so their copy does not name it."""
    def of(meta: dict) -> list[dict]:
        return sorted((e for e in (meta.get("events") or []) if isinstance(e, dict) and e.get("uid") == new["uid"]),
                      key=_event_order)

    had, at = {e.get("id") for e in of(old_meta)}, old["code"]
    since, merged = [e for e in of(new_meta) if e.get("id") not in had and e.get("op") != "reword"], False
    for e in since:
        if (e.get("was") if e.get("op") == "unmerge" else e.get("from")) != at or merged != (e.get("op") == "unmerge"):
            return False
        merged = e.get("op") == "merge"
        at = at if merged else e.get("to")
    theirs = of(new_meta)
    if merged or at != new["code"] or not had < {e.get("id") for e in theirs}:
        return False
    # its rewordings, each made from the words of the one before: one made from other words is a change of both, whichever came later
    words = {e.get("said"): e.get("says") for e in theirs if e.get("op") == "reword" and e.get("id") not in had and e.get("said")}
    if words:
        from ..codebooks import says

        now_ = says(old)
        while now_ in words:
            now_ = words.pop(now_)
        if now_ != says(new):
            return False
        new = {**new, **{k: old[k] for k in ("description", "include", "exclude")}}
    return code_fp({**new, "code": ""}, {}) == code_fp({**old, "code": ""}, {})


ALSO = "also_removed"   # of a code merged away: when somebody removed it at the same time (the merge stands, but if it is undone for another)


def _also(merged: dict, at: Any) -> dict:
    """The entry of a code merged away, which somebody removed at this time (the first of them)."""
    return {**merged, ALSO: min(x for x in (merged.get(ALSO), at) if x)} if at and isinstance(at, str) else merged


def _merge_of(uid: str, removal: dict, meta: dict) -> str | None:
    """The change of the codebook `meta` that merged code `uid` away, as `removal` says it was."""
    got = [e for e in meta.get("events") or [] if isinstance(e, dict) and e.get("op") == "merge" and e.get("uid") == uid
           and e.get("into_uid") == removal.get("merged_into_uid")] if removal.get("merged_into_uid") else []
    return max(got, key=_event_order).get("id") if got else None


def _knew(uid: str, merged: dict, merged_in: dict, removed: dict, removed_in: dict) -> bool:
    """Whether a code merged away in one codebook (`merged`: its entry of `merged_in`) was removed in the other by somebody who knew that
    merge: they undid it first."""
    e = _merge_of(uid, merged, merged_in)
    return bool(e) and not removed.get("merged_into_uid") and e in {x.get("id") for x in removed_in.get("events") or [] if isinstance(x, dict)}


def _merge_stands(uid: str, merged: dict, merged_in: dict, removed: dict, removed_in: dict) -> bool:
    """Whether it was merged in the one and removed in the other at the same time."""
    return bool(_merge_of(uid, merged, merged_in)) and not removed.get("merged_into_uid") and not _knew(uid, merged, merged_in, removed, removed_in)


def back_since(back: dict[str, dict[str, str]], heard: dict[str, dict[str, str]], uid: str, removal: dict) -> str | None:
    """Whether a code that one copy removed (`removal`: its note of it) was brought back in the other (`back`, that one's
    `codebooks.brought_back`; `heard`: the first one's): "undone", that very removal; "apart", another one, and the first copy, which
    removed the code itself before then, has not heard of it; None: no, or it was removed again since."""
    had, at = back.get(uid) or {}, str(removal.get("at") or "")
    if at in had:
        return "undone"
    fresh = [t for r, t in had.items() if r not in (heard.get(uid) or {})]
    return "apart" if fresh and at <= max(fresh) else None


def same_definition(code: dict, removed: dict) -> bool:
    """Hunt phase 2: whether a code says what the note of a code's removal says it said (`removed` of the side file:
    the definition it had when it was removed or merged away)."""
    return all(code.get(k) == removed.get(k) for k in ("code", "description", "group", "include", "exclude")) and \
        list(code.get("keywords") or []) == list(removed.get("keywords") or []) and \
        [e["quote"] for e in code.get("examples") or []] == list(removed.get("examples") or [])


def clash_name(name: str, fp: str) -> str:
    """The name a colleague's version of codebook `name` comes in under beside yours: "<name>-<6 of its fingerprint>",
    the name cut so the whole stays within a codebook name's 40 characters (`NAME_RE`): longer, the copy came in as
    files but was never listed, so it could not be opened, and their labels with it."""
    return f"{name[:40 - 7]}-{fp[:6]}"


class CodebookRules:
    def _codebooks(self, cx: sqlite3.Connection) -> None:
        """The colleague's codebooks: a new one comes in; one of yours they changed (and you did not) is brought up to
        date; one you both changed comes in beside yours as `<name>-<mark>`, and their labels with it. Only decided
        here: the files are written once the database is merged."""
        from ..frameworks import BUNDLED, NAME_RE, available

        src, dest = Path(self.inc.root) / "frameworks", Path(self.ws.root) / "frameworks"
        if not src.is_dir():
            return
        here = available(self.ws)
        seen_here, seen_there = self._seen(cx, "codebook"), self._seen(self.icx, "codebook")
        copies_here, copies_there = self._copies(cx, "codebook"), self._copies(self.icx, "codebook")

        def fp_here(name: str) -> str | None:
            return _codebook_fp(dest, name) or _codebook_fp(_home_codebooks(), name)

        for csv in sorted(src.glob("*.csv")):
            name = csv.stem
            # (hunt phase 1.5, phase 0 P1-7: a FOLDER named `x.csv` in their zip is no codebook: it has no
            # fingerprint, and naming its copy beside yours raised TypeError, which stopped the whole merge)
            if name in BUNDLED or not NAME_RE.match(name) or not csv.is_file():
                continue
            fp_in = _codebook_fp(src, name)
            if name in copies_there and name not in here:  # their copy of a codebook: perhaps your own version
                of = copies_there[name]["of"]
                if of in here and (fp_in == fp_here(of) or fp_in in seen_here.get(of, set())):
                    self.fw[name] = of
                    continue
                self._take_codebook(src, dest, name, name)
                self._mark(cx, "codebook", name, of, copies_there[name]["person_id"], copies_there[name]["at"])
                self.r["codebooks"]["clash"].append({"name": name, "of": of})
                continue
            if name not in here and fp_in not in seen_here.get(name, set()) and \
                    not (seen_here.get(name, set()) & seen_there.get(name, set())):
                from ..codebooks import name_held

                if name_held(self.ws, name, cx):
                    # a codebook of this copy was removed under the name, and its labels or versions are kept under
                    # it (codebooks.name_held); theirs, never exchanged with it, is another codebook: it comes in
                    # beside, as a codebook both made under one name does, and their labels go with it
                    new = clash_name(name, fp_in)
                    self.fw[name] = new
                    self._take_codebook(src, dest, name, new)
                    self.codebook_marks.append((new, name))
                    self._mark(cx, "codebook", new, name)
                    self.r["codebooks"]["clash"].append({"name": new, "of": name})
                    continue
            if name not in here:
                self._take_codebook(src, dest, name, name)
                self.history.add(("codebook", name))
                self.r["codebooks"]["new"].append(name)
                continue
            mine = fp_here(name)
            held = [k for k, v in copies_here.items() if v["of"] == name and _codebook_fp(dest, k) == fp_in]
            if fp_in != mine and self._undone_there(cx, dest, src, name) and self._merge_codes(cx, src, dest, name):
                continue   # (a code they brought back: their codebook can be the same as before the removal)
            if fp_in == mine or fp_in in seen_here.get(name, set()):
                self.history.add(("codebook", name))
                self._take_head(cx, src, dest, name)
                continue  # the same, or an older version of yours
            if fp_in in self._met(cx, name).get("*", set()):
                self._take_head(cx, src, dest, name)
                continue  # hunt phase 2 (S5): merged code by code before, where yours stayed: nothing new in it
            if held:  # their version is kept here already, beside yours: their labels go with it
                self.fw[name] = held[0]
                continue
            if mine in seen_there.get(name, set()) and self._older_whole(cx, src, dest, name):
                # yours is an older version of theirs (hunt phase 2, N2: the version it had is kept, as before any
                # change of a codebook: until then *History* had nothing of a codebook brought up to date whole)
                self.codebook_versions.append((dest if (dest / f"{name}.csv").is_file() else _home_codebooks(), name))
                self._removed_by_them(cx, src, name, codebook_state(self.codebook_versions[-1][0], name), codebook_state(src, name))
                self._take_codebook(src, dest, name, name)
                self.history.add(("codebook", name))
                self.r["codebooks"]["updated"].append(name)
                continue
            # 0.18: both changed a codebook they have exchanged before: code by code
            if seen_here.get(name, set()) & seen_there.get(name, set()) and self._merge_codes(cx, src, dest, name):
                continue
            new = clash_name(name, fp_in)
            self.fw[name] = new
            self._take_codebook(src, dest, name, new)
            self.codebook_marks.append((new, name))
            self._mark(cx, "codebook", new, name)
            self.r["codebooks"]["clash"].append({"name": new, "of": name})

    def _take_head(self, cx: sqlite3.Connection, src: Path, dest: Path, name: str) -> None:
        """Hunt phase 2 (S15): their codebook `name` brings no code this copy has not dealt with (it is the same, an
        older version, or one merged before), but its own settings (its title, what a code is called, whether codes
        have a direction) may be newer: then this copy's codebook takes them and nothing else. A codebook's
        fingerprint leaves the title out (a sync-clash copy has its own), so a title changed alone never arrived, in
        any of the three cases. Newer as `_merge_codes` tells it, by the states of the settings (`<name>/~`): theirs is
        not one this copy has had, and this copy's is one their copy had. Both changed them: yours stay."""
        where = dest if (dest / f"{name}.csv").is_file() else _home_codebooks()
        mine, theirs = codebook_state(where, name), codebook_state(src, name)
        if mine is None or theirs is None:
            return
        mh, th, key = head_fp(mine), head_fp(theirs), f"{name}/{HEAD}"
        newer = not (mh == th or th in self._seen(cx, "code").get(key, set()) or
                     mh not in self._seen(self.icx, "code").get(key, set()))
        m_meta, t_meta = mine.get("meta") or {}, theirs.get("meta") or {}
        m_clashes = {k: v for k, v in (m_meta.get("clashes") or {}).items() if isinstance(v, dict)}
        gone = self._retired(
            self.sender["id"], m_clashes,
            {k: v for k, v in (m_meta.get("removed") or {}).items() if isinstance(v, dict)},
            {k: v for k, v in (t_meta.get("removed") or {}).items() if isinstance(v, dict)},
            {c["uid"]: c for c in mine["codes"]}, {c["uid"]: c for c in theirs["codes"]},
            self._seen(self.icx, "code"), name, self.sent_at)  # (K5)
        if not newer and not gone:
            return
        try:
            meta = json.loads((where / f"{name}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if not isinstance(meta, dict):
            return
        if newer:
            meta.update(title=theirs["title"], label=theirs["label"])
            if theirs["directional"]:
                meta["directional"] = True
            else:
                meta.pop("directional", None)
        for u in gone:
            (meta.get("clashes") or {}).pop(u, None)
        if not meta.get("clashes"):
            meta.pop("clashes", None)
        scratch = Path(self.inc.root) / "merged-codebooks"
        scratch.mkdir(exist_ok=True)
        (scratch / f"{name}.csv").write_bytes((where / f"{name}.csv").read_bytes())
        (scratch / f"{name}.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
        self._take_codebook(scratch, dest, name, name)
        self.codebook_versions.append((where, name))
        if newer:
            self.history.add(("code", key))
        self.r["codebooks"]["updated"].append(name)

    @staticmethod
    def _met(cx: sqlite3.Connection, name: str) -> dict[str, set[str]]:
        """Hunt phase 2 (S5): what this copy met of a colleague's codebook `name` without taking it: per code id their
        versions that were kept beside yours or set aside, and under "*" their whole codebooks merged code by code
        where a code of yours stayed. In `meta` (as `codebook_followed:`): this copy's own memory, never sent. Not
        `sync_seen`: that says "a state this copy has had", and a colleague whose state is among them is brought up to
        date whole (`_codebooks`), which replaced their version of the very code that had stayed here."""
        row = cx.execute("SELECT value FROM meta WHERE key=?", (f"codebook_met:{name}",)).fetchone()
        try:
            return {k: set(v) for k, v in (json.loads(row[0]) if row else {}).items() if isinstance(v, list)}
        except (ValueError, AttributeError):
            return {}

    def _removed_by_them(self, cx: sqlite3.Connection, src: Path, name: str, mine: dict | None, theirs: dict | None,
                         met: dict[str, set[str]] | None = None) -> None:
        """The removals this copy takes from their file, noted with the state of their codebook (`_undone_there`), in `met`, or at
        once without it."""
        if mine is None or theirs is None:
            return
        gone = ((theirs.get("meta") or {}).get("removed") or {}).items()
        now_ = {f"{u} {v.get('at')} {self.sender['id']} {_codebook_fp(src, name)}" for u, v in gone
                if isinstance(v, dict) and not v.get("merged_into") and u in {c["uid"] for c in mine["codes"]}}
        got = met if met is not None else self._met(cx, name)
        if now_ - got.get("removals", set()):
            got["removals"] = got.get("removals", set()) | now_
            if met is None:
                self._write_met(cx, name, got)

    @staticmethod
    def _write_met(cx: sqlite3.Connection, name: str, met: dict[str, set[str]]) -> None:
        cx.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)",
                   (f"codebook_met:{name}", json.dumps({k: sorted(v) for k, v in sorted(met.items())})))

    def _undone_there(self, cx: sqlite3.Connection, dest: Path, src: Path, name: str) -> dict[str, str]:
        """{code: how (`back_since`)} for the codes removed here that their copy brought back. An ENLENS before this record of
        it does not say so: then a removal this copy took from the same person's file is undone when their copy has the code though
        it has had the codebook without it."""
        from ..codebooks import brought_back

        mine, theirs = codebook_state(dest if (dest / f"{name}.csv").is_file() else _home_codebooks(), name), codebook_state(src, name)
        if mine is None or theirs is None:
            return {}
        m_back, t_back = brought_back(mine["meta"]), brought_back(theirs["meta"])
        t_codes, m_codes = ({c["uid"] for c in st["codes"]} for st in (theirs, mine))
        taken: dict[tuple, set[str]] = {}
        for x in self._met(cx, name).get("removals", ()):
            uid, at, who, fp = (x.split(" ") + [""] * 4)[:4]
            taken.setdefault((uid, at, who), set()).add(fp)
        had = self._seen(self.icx, "codebook").get(name, set())
        out = {}
        for uid, v in (mine["meta"].get("removed") or {}).items():
            if isinstance(v, dict) and uid in t_codes and uid not in m_codes:
                how = back_since(t_back, m_back, uid, v) or \
                    ("undone" if taken.get((uid, str(v.get("at")), self.sender["id"]), set()) & had else None)
                if how:
                    out[uid] = how
        return out

    def _older_whole(self, cx: sqlite3.Connection, src: Path, dest: Path, name: str) -> bool:
        """Hunt phase 2 (S5): whether their version of codebook `name` may take the place of this copy's whole. Their
        copy has had this copy's state, but a codebook merged code by code there holds this copy's state among its own
        though it kept their version of a code both changed, or a code this copy removed (before hunt phase 2
        `_merge_codes` wrote it down so; a colleague's older version still does). Not whole when the two codebooks
        themselves show that something of this copy's is not in theirs:
        - theirs holds a version of a code set beside its own in this person's name (`clashes`);
        - theirs holds a code this copy removed;
        - theirs removed a code as it was not here (the definition it removed is another, and their copy never had
          the code as it is here);
        - a code, or the codebook's settings, differs, this copy changed it (it has had two states of it) and their
          copy never had it as it is here;
        - they removed a code that was merged here at the same time;
        - a code of theirs has a name that labels of another code wait under here.
        Then the two are merged code by code, where yours stays."""
        where = dest if (dest / f"{name}.csv").is_file() else _home_codebooks()
        mine, theirs = codebook_state(where, name), codebook_state(src, name)
        if mine is None or theirs is None:
            return True
        seen_here, seen_there = self._seen(cx, "code"), self._seen(self.icx, "code")
        m_meta, t_meta = mine["meta"] or {}, theirs["meta"] or {}
        if any(isinstance(c, dict) and c.get("person_id") == self.me for c in (t_meta.get("clashes") or {}).values()):
            return False
        held = self._names_held(cx, name, mine, m_meta, t_meta)
        if any(held.get(name_key(c["code"]), c["uid"]) != c["uid"] for c in theirs["codes"]):
            return False
        m_groups = {g["group"]: g["group_name"] for g in mine["groups"]}
        t_groups = {g["group"]: g["group_name"] for g in theirs["groups"]}
        t_codes = {c["uid"]: c for c in theirs["codes"]}
        t_removed = {k: v for k, v in (t_meta.get("removed") or {}).items() if isinstance(v, dict)}
        m_removed = {k: v for k, v in (m_meta.get("removed") or {}).items() if isinstance(v, dict)}
        if any(uid in t_codes or uid in t_removed and _merge_stands(uid, v, m_meta, t_removed[uid], t_meta) for uid, v in m_removed.items()):
            return False

        def key(uid: str) -> str:
            return f"{name}/{uid}"

        for c in mine["codes"]:
            uid, fp = c["uid"], code_fp(c, m_groups)
            had_there = fp in seen_there.get(key(uid), set())
            tc = t_codes.get(uid)
            if tc is None:
                if uid in t_removed and not had_there and not same_definition(c, t_removed[uid]):
                    return False
            elif code_fp(tc, t_groups) != fp and not had_there and len(seen_here.get(key(uid), set()) | {fp}) > 1:
                return False
        mh = head_fp(mine)
        if head_fp(theirs) != mh and mh not in seen_there.get(key(HEAD), set()) and \
                len(seen_here.get(key(HEAD), set()) | {mh}) > 1:
            return False
        return True

    @staticmethod
    def _retired(sender_id: str, clashes: dict, m_removed: dict, t_removed: dict, m_codes: dict, t_codes: dict,
                 seen_there: dict, name: str, sent_at: str | None = None) -> list[str]:
        """Hunt phase 2 (K5, the owner's decision of 25 November): the waiting "removed here" versions that go, as a
        question whose cause is gone goes (decision 2). Carol reworded a code this copy removed, so her wording waits
        beside the removal; Carol's own later file then holds the code removed or merged away (she took a colleague's
        merge of her wording, say), with the definition the question was about: nothing is left to ask, and the copies
        agree. Only on the file of the question's author, and only when it holds the code removed: another person's
        file never answers it, nor does Carol's while it still holds her wording. Widened (26 November): her file may
        hold the code removed with an older definition (her own copy dropped her wording, as Carol's earlier merge
        stood over it) when its own record of the code (`seen_there`) shows it once held the wording asked about; a
        file written before the rewording never retires the question. Nor does an older file of hers (K5 review, fix 1):
        the waiting entry keeps when her file that brought the wording was written (`sent`), and a file written before
        that one says nothing of what she holds now (a zip taken out of order; a shared folder's files come in order)."""
        def same(c: dict, r: dict) -> bool:
            return all(c.get(k) == r.get(k) for k in ("code", "description", "group", "include", "exclude")) \
                and list(c.get("keywords") or []) == list(r.get("keywords") or []) \
                and list(c.get("examples") or []) == list(r.get("examples") or [])

        def had(c: dict, u: str) -> bool:
            fp = code_fp({**c, "examples": [{"quote": q} for q in c.get("examples") or []]},
                         {c.get("group"): c.get("group_name", "")})
            return fp in seen_there.get(f"{name}/{u}", set())

        return [u for u, c in clashes.items()
                if c.get("removed_here") and c.get("person_id") == sender_id
                and not (sent_at and isinstance(c.get("sent"), str) and sent_at < c["sent"]) and u in m_removed and u not in m_codes
                and u not in t_codes and isinstance(t_removed.get(u), dict) and (same(c, t_removed[u]) or had(c, u))]

    def _names_held(self, cx: sqlite3.Connection, name: str, mine: dict, m_meta: dict, t_meta: dict, back: set | tuple = ()) -> dict[str, str | None]:
        """`codebooks.names_held`, by the names as they are compared. `back`: the codes removed here that come back."""
        from ..codebooks import names_held

        got = names_held(self.ws, cx, name, {c["code"]: c["uid"] for c in mine["codes"]}, m_meta or {}, t_meta or {}, back)
        return {name_key(n): u for n, u in got.items()}

    def _merge_codes(self, cx: sqlite3.Connection, src: Path, dest: Path, name: str) -> bool:
        """A codebook both copies changed, merged code by code (see the module's notes). Decided here; the merged files
        are written into the colleague's scratch copy and copied in place with the other files, once the database is
        merged, after the version before the merge is kept. False when either version cannot be read (it then comes
        in beside yours, as before 0.18)."""
        from ..codebooks import brought_back
        from ..sharing import _after

        where = dest if (dest / f"{name}.csv").is_file() else _home_codebooks()
        mine, theirs = codebook_state(where, name), codebook_state(src, name)
        if mine is None or theirs is None:
            return False
        seen_here, seen_there = self._seen(cx, "code"), self._seen(self.icx, "code")
        m_meta, t_meta = mine.pop("meta"), theirs.pop("meta")
        m_groups = {g["group"]: g["group_name"] for g in mine["groups"]}
        t_groups = {g["group"]: g["group_name"] for g in theirs["groups"]}
        m_codes = {c["uid"]: c for c in mine["codes"]}
        t_codes = {c["uid"]: c for c in theirs["codes"]}
        m_removed = {k: v for k, v in (m_meta.get("removed") or {}).items() if isinstance(v, dict)}
        t_removed = {k: v for k, v in (t_meta.get("removed") or {}).items() if isinstance(v, dict)}
        undone, apart = self._undone_there(cx, dest, src, name), set()
        held = self._names_held(cx, name, mine, m_meta, t_meta, {u for u, how in undone.items() if how == "undone"})
        clashes = {k: v for k, v in (m_meta.get("clashes") or {}).items() if isinstance(v, dict)}
        places = dict(m_meta.get("places") or {})
        who = {"person_id": self.sender["id"], "name": self.sender["name"] or "a colleague", "at": self.at,
               **({"sent": self.sent_at} if self.sent_at else {})}
        rep = {"name": name, "theirs": [], "clash": [], "added": [], "removed": [], "kept_removed": []}

        def key(uid: str) -> str:
            return f"{name}/{uid}"

        def known(fp: str, seen: dict, uid: str) -> bool:
            return fp in seen.get(key(uid), set())

        t_drafted = t_meta.get("drafted") if isinstance(t_meta.get("drafted"), dict) else {}
        # hunt phase 2 (S5): their versions of a code that this copy met in a clash before (`meta`, as
        # `codebook_followed:`; this copy's own memory, never sent): the same version makes no new clash, so an
        # answer (*Keep mine*) holds and two copies that each keep their own version go quiet
        met = self._met(cx, name)
        met_before = {k: set(v) for k, v in met.items()}
        whole = True  # whether the merged codebook holds all of theirs (no code of yours stayed against theirs)
        _CLASH = ("code", "description", "group", "include", "exclude", "keywords", "group_name", "examples")

        def meet(uid: str, tfp: str, entry: dict, back: str = "") -> bool:
            """Whether their version of the code is a clash to show now: not one met before, nor the one waiting. `back`: they
            brought the code back, which was not met before though its wording was."""
            had = clashes.get(uid)
            waiting = isinstance(had, dict) and all(had.get(k) == entry.get(k) for k in _CLASH) and \
                bool(had.get("removed_here")) == bool(entry.get("removed_here"))
            new = (back or tfp) not in met.get(uid, set()) and not waiting
            # (hunt phase 2, S19: with it, the states their copy had of the code before: an older file of theirs then
            # brings no version to show in place of the newer one that waits, or that was answered)
            met.setdefault(uid, set()).update({tfp, back or tfp, *seen_there.get(key(uid), ())})
            nonlocal whole
            whole = False
            return new

        def their_mark(uid: str) -> dict:
            """K1: the AI-draft mark of their version, kept with it in a clash (settle_clash checks it word for word)."""
            d = t_drafted.get(uid)
            return {"ai_draft": d} if isinstance(d, dict) else {}

        # two merges of the same two codes into each other, one here and one there: the earlier stands, the later is
        # undone, so its code comes back (hunt phase 1.5, wave 4 review)
        seen_ids: set = set()
        both = [e for e in [*(m_meta.get("events") or []), *(t_meta.get("events") or [])] if isinstance(e, dict)
                and not (e.get("id") in seen_ids or seen_ids.add(e.get("id")))]
        opposite = opposite_merges(both)
        # hunt phase 2 (S6): a copy that took both merges before has undone the later one already (its list holds the
        # undo); the other copy has not. The pair still decides for the side that has not undone it: the code its
        # undone merge took away comes back (`back_here`) or stays (`back_there`), and the code the standing merge
        # took away goes (`gone`). Taken only from the pairs not undone anywhere, a copy that had made the later merge
        # kept it against a colleague's settled codebook, and held no code of the two
        m_ids = {e.get("id") for e in (m_meta.get("events") or []) if isinstance(e, dict)}
        t_ids = {e.get("id") for e in (t_meta.get("events") or []) if isinstance(e, dict)}
        pairs = [(first, later, undo_event(later)["id"]) for first, later in opposite_merges(both, settled=True)]
        # (each only where the undone merge is what took the code away on that side: a code a copy removed itself stays
        # removed though it took the merge later, as any removal does; before, it came back or not by the order of the
        # files)
        def by_merge(removed: dict, later: dict) -> bool:
            return (removed.get(later["uid"]) or {}).get("merged_into_uid") == later["into_uid"]

        back_here = {later["uid"] for _first, later, undo in pairs if undo not in m_ids and later["id"] in m_ids
                     and by_merge(m_removed, later)}
        back_there = {later["uid"] for _first, later, undo in pairs if undo not in t_ids and later["id"] in t_ids
                      and by_merge(t_removed, later)}
        # (a code somebody removed while the undone merge took it away is removed still)
        for back_, removed_ in ((back_here, m_removed), (back_there, t_removed)):
            for u in [u for u in back_ if removed_[u].get(ALSO)]:
                removed_[u] = {**{k: v for k, v in removed_[u].items() if k not in (ALSO, "merged_into", "merged_into_uid")}, "at": removed_[u][ALSO]}
                back_.discard(u)
        # a merge someone undid: the code is back in every copy, as the labels it gave are
        back_here |= {u for u in undone_by_hand(both, m_ids) if (m_removed.get(u) or {}).get("merged_into")}
        back_there |= {u for u in undone_by_hand(both, t_ids) if (t_removed.get(u) or {}).get("merged_into")}
        # ... and the code the standing merge took away goes, though the undone merge (made here or there) went into it
        # and so changed it: "removed there, unchanged here" would keep it, and both codes stayed (CI, which merge
        # stood depended on the events' random ids when both were made in one second)
        gone = {first["uid"] for first, later, undo in pairs if undo not in m_ids and later["id"] in m_ids}

        def went_back(uid: str, mfp: str, tfp: str) -> bool:
            """Whether they put a code back as it was before (a restored version): each copy has had the other's state, and
            their list has every change of the code that is in this one, and more."""
            here, there = ({e.get("id") for e in (m.get("events") or []) if isinstance(e, dict) and e.get("uid") == uid}
                           for m in (m_meta, t_meta))
            return known(mfp, seen_there, uid) and known(tfp, seen_here, uid) and here < there

        # a code removed and brought back: the same as before, so only the record of it tells (`codebooks.brought_back`)
        m_back, t_back = brought_back(m_meta), brought_back(t_meta)
        for u in m_codes.keys() & t_removed.keys() - t_codes.keys():
            if how := back_since(m_back, t_back, u, t_removed[u]):
                apart.add(u)
                whole = whole and how == "undone"
        for u in m_removed.keys() & t_removed.keys():   # (it came back and was removed again: the later removal is the one that stands)
            if str(m_removed[u].get("at") or "") in t_back.get(u, {}):
                m_removed[u] = t_removed[u]
        for u in m_removed.keys() & t_removed.keys() - m_codes.keys() - t_codes.keys():
            # removed in one copy, merged in the other, at the same time: the merge stands. A removal by somebody who knew the merge is later
            if _merge_stands(u, t_removed[u], t_meta, m_removed[u], m_meta):
                rep.setdefault("merged_there", []).append({"code": m_removed[u].get("code"), "into": t_removed[u].get("merged_into")})
                m_removed[u] = _also(t_removed[u], m_removed[u].get("at"))
            elif _merge_stands(u, m_removed[u], m_meta, t_removed[u], t_meta):
                m_removed[u] = _also(m_removed[u], t_removed[u].get("at"))
            elif _knew(u, m_removed[u], m_meta, t_removed[u], t_meta):
                m_removed[u] = t_removed[u]
            elif m_removed[u].get("merged_into_uid") and m_removed[u].get("merged_into_uid") == t_removed[u].get("merged_into_uid"):
                m_removed[u] = _also(m_removed[u], t_removed[u].get(ALSO))

        out: list[dict] = []
        theirs_in: set[str] = set()  # the codes taken from their version (new there, or newer there)
        for uid, mc in m_codes.items():
            mfp = code_fp(mc, m_groups)
            tc = t_codes.get(uid)
            if tc is None and (uid in back_there or uid in apart):   # merged away there by a merge that is undone, or brought
                # back here since they removed it: it stays
                out.append(mc)
                continue
            if tc is None and uid in gone and uid in t_removed:   # merged away there by the standing merge: it goes
                m_removed[uid] = t_removed[uid]
                rep["removed"].append(mc["code"])
                continue
            if tc is None:
                # they removed or merged it, you did not change it: their copy had it as it is here, or (when their
                # copy wrote no state of it down: N1) the definition they removed is the one here
                if uid in t_removed and (known(mfp, seen_there, uid) or same_definition(mc, t_removed[uid])):
                    m_removed[uid] = t_removed[uid]
                    rep["removed"].append(mc["code"])
                    continue
                out.append(mc)  # yours alone (new here), or changed here after they removed it: it stays
                if uid in t_removed:
                    whole = False
                continue
            tfp = code_fp(tc, t_groups)
            newer = tfp != mfp and (went_back(uid, mfp, tfp) or renamed_since(tc, mc, t_meta, m_meta))
            if not newer and (tfp == mfp or known(tfp, seen_here, uid) or renamed_since(mc, tc, m_meta, t_meta)):
                out.append(mc)          # the same, or yours is newer
                self.history.add(("code", key(uid)))
            elif newer or known(mfp, seen_there, uid):  # theirs is newer
                out.append(tc)
                theirs_in.add(uid)
                places[uid] = (t_meta.get("places") or {}).get(uid) or []
                self.history.add(("code", key(uid)))
                rep["theirs"].append(tc["code"])
                if any(e.get("room") and e.get("uid") == uid and e.get("to") == tc["code"] and e.get("id") not in m_ids for e in both):
                    rep.setdefault("made_room", []).append({"from": mc["code"], "to": tc["code"]})
            else:                       # both changed it: yours stays, theirs is kept beside it
                out.append(mc)
                entry = {**{k: tc[k] for k in ("code", "description", "group", "include", "exclude", "keywords")},
                         "group_name": t_groups.get(tc["group"], ""),
                         "examples": [e["quote"] for e in tc["examples"]], **their_mark(uid), **who}
                if meet(uid, tfp, entry):
                    clashes[uid] = entry
                    rep["clash"].append(mc["code"])
        for uid, tc in t_codes.items():
            if uid in m_codes:
                continue
            if uid in m_removed and uid in back_here:   # merged away here by a merge that is undone: it comes back
                m_removed.pop(uid, None)
                out.append(tc)
                theirs_in.add(uid)
                places[uid] = (t_meta.get("places") or {}).get(uid) or []
                rep.setdefault("undone", []).append(tc["code"])
                continue
            if undone.get(uid) == "undone":   # they brought it back since it was removed here
                gone_here = str(m_removed.pop(uid).get("at") or "")
                out.append(tc)
                theirs_in.add(uid)
                places[uid] = (t_meta.get("places") or {}).get(uid) or []
                self.history.add(("code", key(uid)))
                rep.setdefault("back", []).append(tc["code"])
                t_back.setdefault(uid, {}).setdefault(gone_here, _after(gone_here, self.at))
                if (clashes.get(uid) or {}).pop("removed_here", None) and all(
                        clashes[uid].get(k) == tc[k] for k in ("code", "description", "group", "include", "exclude", "keywords")):
                    del clashes[uid]
                continue
            if uid in m_removed:  # removed (or merged away) here
                if undone.get(uid) or not known(code_fp(tc, t_groups), seen_here, uid):  # but changed, or brought back, there since:
                    # kept as a clash
                    entry = {**{k: tc[k] for k in ("code", "description", "group", "include", "exclude", "keywords")},
                             "group_name": t_groups.get(tc["group"], ""),
                             "examples": [e["quote"] for e in tc["examples"]], "removed_here": True,
                             **their_mark(uid), **who}
                    if undone.get(uid):
                        apart.add(uid)
                    if meet(uid, code_fp(tc, t_groups), entry, f"back {max(t_back[uid].values())}" if undone.get(uid) else ""):
                        clashes[uid] = entry
                        rep["kept_removed"].append(tc["code"])
                continue
            out.append(tc)  # new there
            theirs_in.add(uid)
            places[uid] = (t_meta.get("places") or {}).get(uid) or []
            self.history.add(("code", key(uid)))
            rep["added"].append(tc["code"])
        for u in self._retired(sender_id=who["person_id"], clashes=clashes, m_removed=m_removed, t_removed=t_removed,
                               m_codes=m_codes, t_codes=t_codes, seen_there=seen_there, name=name,
                               sent_at=self.sent_at):
            del clashes[u]
        # a code both removed, with another note of its removal or another version waiting: yours stays, so the
        # merged codebook does not hold all of theirs
        t_clashes = t_meta.get("clashes") if isinstance(t_meta.get("clashes"), dict) else {}
        def of(d):  # (without when each copy wrote it down, or whose file: the same note or wording)
            return {k: v for k, v in d.items() if k not in ("at", "name", "sent")} if isinstance(d, dict) else d

        if any(of(m_removed[u]) != of(t_removed[u]) or of(clashes.get(u)) != of(t_clashes.get(u))
               for u in set(m_removed) & set(t_removed) if u not in m_codes and u not in t_codes):
            whole = False
        # hunt phase 2 (S18): a code that is not in this copy's list (new there, or back from a merge that is undone)
        # stands where their list has it: after the nearest code before it there that this list holds, else first.
        # Put at the end, two copies that had merged each other's codebooks held the same codes in another order, and
        # the next exchange "brought the codebook up to date" with nothing but the order
        mine_now = [c for c in out if c["uid"] in m_codes]
        come = {c["uid"]: c for c in out if c["uid"] not in m_codes}
        if come:
            placed = [c["uid"] for c in mine_now]
            for i, uid in enumerate(t_codes):
                if uid not in come:
                    continue
                before = next((u for u in reversed(list(t_codes)[:i]) if u in placed), None)
                placed.insert(placed.index(before) + 1 if before else 0, uid)
            by_uid = {c["uid"]: c for c in out}
            out = [by_uid[u] for u in placed]
        # two codes may not share a name (labels name their code): one of theirs that came in under the name of another
        # code here, or under one that labels of a code no longer here wait under, takes a name of its own, and only
        # their labels made with it follow it there
        renamed = []
        taken = {name_key(c["code"]) for c in out if c["uid"] not in theirs_in}   # (as the editor compares names)
        for u, mc in m_codes.items():   # (a code they removed under a name that is another code's here: its labels wait under yours)
            if (v := m_removed.get(u)) and v.get("code") and not v.get("merged_into_uid") and name_key(v["code"]) in taken and \
                    not any(c["uid"] == u for c in out):
                m_removed[u], whole = {**v, "code": mc["code"]}, False
                if held.get(name_key(v["code"])) == u:
                    del held[name_key(v["code"])]
                    held[name_key(mc["code"])] = u
        for c in out:
            if c["uid"] not in theirs_in:
                continue
            if name_key(c["code"]) in taken or held.get(name_key(c["code"]), c["uid"]) != c["uid"]:
                old, n = c["code"], 1
                while name_key(c["code"]) in taken or name_key(c["code"]) in held:
                    tail = f" ({who['name']})" if n == 1 else f" ({who['name']} {n})"
                    c["code"] = old[:max(1, 40 - len(tail))].rstrip() + tail
                    n += 1
                renamed.append({"op": "rename", "from": old, "to": c["code"], "uid": c["uid"],
                                "id": uuid.uuid4().hex[:12], "at": self.at, "seq": 0, "room": True})
                rep.setdefault("renamed", []).append({"from": old, "to": c["code"], "waiting": name_key(old) not in taken})
            taken.add(name_key(c["code"]))
        for u, v in t_removed.items():   # (a code this copy never had, gone there already: labels of it can still come)
            if u not in m_codes and u not in t_codes and v.get("merged_into_uid"):
                m_removed.setdefault(u, v)
        # the codebook's own settings
        head = mine
        mh, th = head_fp(mine), head_fp(theirs)
        if th != mh and not known(th, seen_here, HEAD) and known(mh, seen_there, HEAD):
            head = theirs
            self.history.add(("code", key(HEAD)))
        elif th != mh and not known(th, seen_here, HEAD):
            whole = False  # both changed its settings: yours stay
        # the groups: yours, then theirs you do not have (a group both have keeps your name for it)
        groups = list(mine["groups"]) + [g for g in theirs["groups"] if g["group"] not in m_groups]
        events = [e for e in (m_meta.get("events") or []) if isinstance(e, dict)]
        have = {e.get("id") for e in events}
        events += [e for e in (t_meta.get("events") or []) if isinstance(e, dict) and e.get("id") not in have]
        events += [undo_event(later) for _first, later in opposite]
        events.sort(key=_event_order)
        for e in renamed:  # (after every change of the list, also once two copies' lists are sorted again)
            e["at"] = _next_stamp(events, self.at)
        events += renamed
        if opposite:
            from .. import researchlog

            for first, later in opposite:
                if (later["uid"], later["into_uid"]) != (first["into_uid"], first["uid"]):
                    # hunt phase 2: a ring of three or more merges, closed by `later`
                    researchlog.record(cx, "codebook-changed",
                                       f"Merges of codes made in different copies of the codebook "
                                       f"{researchlog.quoted(name, 60)} went round in a ring: the last of them "
                                       f"({researchlog.quoted(later['from'], 60)} into "
                                       f"{researchlog.quoted(later['to'], 60)}) is undone, so "
                                       f"{researchlog.quoted(later['from'], 60)} is a code again and holds the labels "
                                       "of the ring.", "codebook", name, name)
                    continue
                researchlog.record(cx, "codebook-changed",
                                   f"You and {who['name']} merged the codes {researchlog.quoted(first['from'], 60)} and "
                                   f"{researchlog.quoted(first['to'], 60)} into each other in the codebook "
                                   f"{researchlog.quoted(name, 60)}: the earlier merge stands "
                                   f"({researchlog.quoted(first['from'], 60)} into "
                                   f"{researchlog.quoted(first['to'], 60)}), the later is undone, so every label of the "
                                   f"two is under {researchlog.quoted(first['to'], 60)}.", "codebook", name, name)
        if renamed:  # your labels never had their name for it: the rename is followed here only by theirs
            row = cx.execute("SELECT value FROM meta WHERE key=?", (f"codebook_followed:{name}",)).fetchone()
            done = set(json.loads(row[0]) if row else [])
            cx.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)",
                       (f"codebook_followed:{name}", json.dumps(sorted(done | {e["id"] for e in renamed}))))
        uids = {c["uid"] for c in out}
        meta = {**m_meta, "title": head["title"], "label": head["label"], "editor": True, "ordered": True,
                "ids": {c["code"]: c["uid"] for c in out}, "groups": groups,
                "places": {u: v for u, v in places.items() if u in uids and v},
                "removed": out_of_rings({u: v for u, v in m_removed.items() if u not in uids}, {c["uid"]: c["code"] for c in out}, events),
                "events": events,
                "clashes": {u: v for u, v in clashes.items() if u in uids or u in m_removed}}
        back = {u: {**t_back.get(u, {}), **m_back.get(u, {})} if u not in apart else m_back.get(u) for u in {*m_back, *t_back}}
        if any(back.values()):   # (one this copy does not go by is not among those it has heard of)
            meta["brought_back"] = {u: v for u, v in sorted(back.items()) if v}
        if head["directional"]:
            meta["directional"] = True
        else:
            meta.pop("directional", None)
        if not meta["clashes"]:
            meta.pop("clashes")
        # K1: the AI-draft marks go with the codes: theirs for the codes taken from their version, yours otherwise
        drafted = {u: d for src, keep in ((m_meta, lambda u: u not in theirs_in), (t_meta, lambda u: u in theirs_in))
                   for u, d in (src.get("drafted") if isinstance(src.get("drafted"), dict) else {}).items()
                   if u in uids and keep(u)}
        if drafted:
            meta["drafted"] = drafted
        else:
            meta.pop("drafted", None)
        from .. import codebooks

        self._removed_by_them(cx, src, name, {"codes": [m_codes[u] for u in m_codes if u not in uids]}, {"meta": t_meta}, met)
        # their codebook as a whole: among the states this copy has had only when all of it is in the merged one
        if whole:
            self.history.add(("codebook", name))
        else:
            met.setdefault("*", set()).add(_codebook_fp(src, name))
        if met != met_before:
            self._write_met(cx, name, met)
        text = codebooks._csv_text(out, groups)
        try:
            same = (where / f"{name}.csv").read_text(encoding="utf-8") == text and \
                json.dumps(meta, sort_keys=True) == json.dumps(m_meta, sort_keys=True)
        except (OSError, ValueError):
            same = False
        if same:  # hunt phase 2 (S5): nothing of theirs changes this codebook: nothing is written, kept or reported
            return True
        scratch = Path(self.inc.root) / "merged-codebooks"
        scratch.mkdir(exist_ok=True)
        (scratch / f"{name}.csv").write_text(text, encoding="utf-8")
        (scratch / f"{name}.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
        self._take_codebook(scratch, dest, name, name)
        self.codebook_versions.append((where, name))
        self.r["codebooks"].setdefault("merged", []).append(rep)
        return True

    def _keep_codebook_versions(self) -> None:
        """0.18: before a codebook merged code by code is written, the version it had is kept (history.py's *Compare*
        and *Restore* of the codebook editor)."""
        from .. import codebooks

        who = self.sender["name"] or "a colleague"
        for folder, name in self.codebook_versions:
            codebooks._keep_version(folder, name, f"before bringing in {who}'s changes")

    def _take_codebook(self, src: Path, dest: Path, name: str, new: str) -> None:
        for ext in ("csv", "json"):
            if (src / f"{name}.{ext}").is_file():
                self.files.append((src / f"{name}.{ext}", dest / f"{new}.{ext}"))

    def _mark_codebook_title(self, name: str, of: str) -> None:
        """A sync-clash copy of a codebook says whose version it is in its title."""
        side = Path(self.ws.root) / "frameworks" / f"{name}.json"
        try:
            meta = json.loads(side.read_text(encoding="utf-8")) if side.is_file() else {}
        except ValueError:
            # hunt phase 1.5: a side file that does not parse is left as it came, never counted as empty: written back
            # with the title alone, the codes' ids, groups and history it may still hold were gone for good. The copy
            # keeps its own name (`<name>_<colleague>`), so it still stands apart from yours
            return
        if not isinstance(meta, dict):
            return
        meta["title"] = f"{meta.get('title') or of} ({self.sender['name'] or 'a colleague'}'s version)"
        from ..home import _write_whole

        # hunt phase 1 (files sweep): whole, as the codebooks' own files are (codebooks._write): the side file holds
        # the codes' ids, groups and history, and a write in place cut off left it empty
        _write_whole(side, json.dumps(meta, indent=2))

    def _follow_codebooks(self, cx: sqlite3.Connection) -> None:
        """0.16 (codebooks.py): labels follow a codebook's renames and merges: yours the changes your copy had not
        followed yet, theirs (in their scratch copy) those their copy had not, by its own record. Before any label is
        compared: a label's id is made of its code's name, so until both copies call a code the same, one label counts as
        two. The checks tagged with a code follow later (`_follow_checks`): theirs are told from yours by what they say."""
        from .. import codebooks, onecode
        from ..frameworks import available
        from .fingerprints import codebook_state

        here, there = Path(self.ws.root) / "frameworks", Path(self.inc.root) / "frameworks"
        taken = {Path(d).stem: Path(src) for src, d in self.files
                 if Path(d).suffix == ".json" and Path(d).parent == here}
        labelled = {r[0] for r in self.icx.execute("SELECT DISTINCT framework FROM labels") if r[0]}
        now_here = available(self.ws)
        with self.inc.connect() as icx:
            for name in sorted({self.fw.get(n, n) for n in labelled} | set(taken)):
                if name in taken:
                    try:
                        meta = json.loads(taken[name].read_text(encoding="utf-8"))
                    except (OSError, ValueError):
                        meta = {}
                else:
                    meta = (now_here[name].meta if name in now_here else {}) or {}
                if not isinstance(meta, dict):
                    continue
                self.one_here[name] = onecode.One(name, meta["ids"] if isinstance(meta.get("ids"), dict) else
                                                  now_here[name].codes if name in now_here else (), meta)
                if self.one_here[name].waits:
                    self.meta_here[name] = meta
                self.followed[name] = codebooks.follow_here(
                    cx, name, now_here.get(name), meta, sender=self.sender["id"], at_once=self._makers_word(cx, name),
                    report=self.r["codebooks"])
                theirs = self._theirs_name(name)
                if theirs in labelled:
                    unsure: list[str] = []
                    self._left_out(cx, name, codebooks.follow_there(icx, theirs, codebook_state(there, theirs), meta,
                                                                          self.sender["id"], unsure))
                    self._left_out(cx, name, unsure, "unsure")

    def _left_out(self, cx: sqlite3.Connection, name: str, labels: list[str], what: str = "left out") -> None:
        """The labels of their file that no code here can take, or (`what` "unsure") that do not say which of two codes they are of
        (`codebooks.follow_there`) are said in the report, each once: which were said is among what this copy met of the
        codebook (`_met`)."""
        met = self._met(cx, name) if labels else {}
        fresh = {f"{self.sender['id']}:{x}" for x in labels} - met.get(what, set())
        if fresh:
            met[what] = met.get(what, set()) | fresh
            self._write_met(cx, name, met)
            self.r["codebooks"].setdefault(what.replace(" ", "_"), []).append({"name": name, "labels": len(fresh)})

    def _checks_follow(self, cx: sqlite3.Connection) -> None:
        """The checks this copy had, tagged with a code, follow the changes its labels followed (`_follow_codebooks`); one
        that is as the file has it now, only those its sender's copy had not heard of."""
        from .. import codebooks
        from .fingerprints import codebook_state

        theirs = self.hyps_before & {k for kind, k in self.taken if kind == "check"}
        for name, (events, todo, names) in self.followed.items():
            codebooks._checks_follow(cx, name, events, todo, names, True, self.hyps_before - theirs)
            if theirs and todo:
                there = self._theirs_name(name)
                had = codebooks.heard_of(self.icx, there, codebook_state(Path(self.inc.root) / "frameworks", there))
                codebooks._checks_follow(cx, name, events, todo - had, names, True, theirs)

    def _makers_word(self, cx: sqlite3.Connection, name: str) -> bool:
        """Roles (the owner's decision of 2026-11-12): whether the codebook's renames and merges
        in this file move this copy's own labels at once: only when the sender made the codebook (its mark of
        sharing here names them; this file is theirs, first-hand) and this person did not. Anyone else's wait for
        this person's word (`codebooks.offers`)."""
        from .. import sharing

        sender = self.sender["id"]
        st = sharing.state(cx, "codebook", name, self.me)
        if st["owner"] is None and (row := sharing.rows(self.icx).get(("codebook", self._theirs_name(name)))):
            st = {**st, "owner": row.get("owner"), "mine": row.get("owner") == self.me}  # it comes in now
        if getattr(self, "first_hand", False) and sharing._partner(cx, self.me) == sender and \
                st["owner"] in (sender, self.me):
            return True  # this person's other account (selfsync.py): their renames are this person's own
        return not st["mine"] and st["owner"] == sender

    def _theirs_name(self, name: str) -> str:
        return {v: k for k, v in self.fw.items()}.get(name, name)
