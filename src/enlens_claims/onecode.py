"""Codes that are one by a merge, and what people said of them.

A merge changes no word (choices.py): it says where words are counted. Where a passage has a label of the code merged away and one of the
code it went into, both stay as they are. The first waits under a name of its own, and what was said on either counts for the code that
is left: it is put together when it is read (`gather`). So every word stands once, at the code it was given to, and undoing the merge
finds it there. Where the passage has no label of the code that is left, the label goes there, and each choice says which code it was made
for (`choices.entries`), each review which codes it speaks about (`choices.about_codes`)."""
from __future__ import annotations

import json
from typing import Any, Iterable

from . import choices, frameworks


class One:
    """Which codes of a codebook are one, as its files say (`codes`: its codes' names, `meta`: its side file)."""

    def __init__(self, name: str, codes, meta: dict):
        from . import codebooks

        ids = meta.get("ids") or {}
        self.of = {str(c): str(ids[c]) if codebooks._UID.fullmatch(str(ids.get(c) or "")) else codebooks.default_uid(name, c) for c in codes}   # name -> id
        here = {u: c for c, u in self.of.items()}
        removed = {u: v for u, v in (meta.get("removed") or {}).items() if isinstance(v, dict) and v.get("code") and u not in here}
        gone = {u: v for u, v in removed.items() if v.get("merged_into_uid")}
        self.merged: dict[str, dict[str, str]] = {}        # a code's name -> {the id of each code merged into it: the name that one had}
        self.waits: dict[str, tuple[str, str]] = {}        # the name labels wait under -> (the name their code had, the name of the code left)
        for u, name_ in codebooks._wait_under(meta, gone).items() if gone else ():
            into = here.get(codebooks._standing_uid(gone[u]["merged_into_uid"], here, removed))
            if into is not None:
                self.merged.setdefault(into, {})[u] = str(gone[u]["code"])
                self.waits[name_] = str(gone[u]["code"]), into

    def keys(self, code: str) -> dict[str, str]:
        """{id: what `choices.entries` calls it on a label of `code`} of the codes that are one with it."""
        return {**self.merged.get(code, {}), **({self.of[code]: ""} if code in self.of else {})}

    def about(self, code: str, came: str) -> list[str]:
        """What a review made now of a choice of `code` says it speaks about (`choices.about_codes`): first the code of that choice
        (`came`, as `choices.entries` calls it), then those that are one with it."""
        keys = self.keys(code)
        first = next((u for u, k in keys.items() if k == came), self.of.get(code))
        return [first, *sorted(keys.keys() - {first})] if first else []


def one_of(fw: frameworks.Framework) -> One:
    return One(fw.name, fw.codes, fw.meta or {})


class Place:
    """A passage with labels of several codes that are one: `row`, the label of the code that is left, showing the choice to show;
    `choices` and `reviews` (as `choices.word` reads them) of all of them; `labels`: their rows."""

    __slots__ = ("row", "choices", "reviews", "labels")

    def __init__(self, row: dict, cs: dict[str, dict], reviews: list[dict], labels: list[dict]):
        self.row, self.choices, self.reviews, self.labels = row, cs, reviews, labels


def gather(cx, one: One, framework: str, reviews: dict[str, list[dict]] | None = None, stored: dict[str, dict[str, str]] | None = None,
           where: str = "", args: Iterable[Any] = ()) -> dict[str, Place]:
    """{label: `Place`} of the people's labels of codes that others were merged into, where labels of those wait. `reviews`, `stored`: where
    the caller has read them (`profile._reviews`, `choices.raw`) of all these labels; `where`: which labels (of the table `l`)."""
    if not one.waits:
        return {}
    names, args = sorted(one.waits), list(args)

    def rows(sql: str, a: list) -> list[dict]:
        cur = cx.execute(sql, a)
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]

    # (`+`: of one passage by its own index, not by way of all labels that wait under the name)
    by = "+l.code" if "l.passage_id" in where else "l.code"
    waiting = rows(f"SELECT l.* FROM labels l WHERE l.framework=? AND l.source='person' AND {by} IN ({','.join('?' * len(names))}){where} "
                   "ORDER BY l.label_id", [framework, *names, *args])
    if not waiting:
        return {}
    from .people import group, grouped, me
    from .profile import _proposed, label_id, reviews_by_label

    beside: dict[str, list[dict]] = {}
    for r in waiting:
        beside.setdefault(label_id(framework, r["passage_id"], one.waits[r["code"]][1], "person"), []).append(r)
    left = {r["label_id"]: r for r in rows("SELECT l.* FROM json_each(?) j CROSS JOIN labels l ON l.label_id=j.value", [json.dumps(list(beside))])}
    ids = [*left, *(r["label_id"] for r in waiting)]
    stored = choices.raw(cx, framework, ids) if stored is None else stored
    reviews = reviews_by_label(cx, ids) if reviews is None else reviews
    mine, of = me(), grouped(cx)
    yours, taken = group(cx, mine), choices.taken_from(cx, mine)
    out, by_code = {}, {}
    for lid, row in left.items():
        labels = [row, *beside[lid]]
        cs: dict[str, dict] = {}
        said: list[dict] = []
        met = set()   # (a file can bring a label that waits in its copy and stands here with this one already: a word counts once)
        if (keys := by_code.get(row["code"])) is None:
            keys = by_code[row["code"]] = one.keys(row["code"])
        for r in labels:
            its = choices.cleaned(stored.get(r["label_id"]))
            its = choices.with_row_here(cx, its, r, mine, taken(r))
            mark = "" if r is row else one.waits[r["code"]][0]
            its = {p: choices.came_as(c, lambda x, mark=mark: x or mark) for p, c in its.items()} if mark else its
            for p, c in its.items():
                cs[p] = choices.one(cs, p, c, two=True)
            if on := reviews.get(r["label_id"]):
                here = {mark, *(came for c in its.values() for came in choices.entries(c))}
                for x in on:
                    x = {**x, "proposed": _proposed(x)}
                    about = choices.about_codes(x["proposed"], keys)
                    word = x["who"], x["at"], x["decision"], mark if about["of"] is None else about["of"]
                    if word in met:
                        continue
                    met.add(word)
                    said.append({**x, **(about if about["about"] is not None else {"of": mark if here == {mark} else None, "about": here})})
        cs = choices.settled(cs)
        said.sort(key=lambda x: (of(x["who"]) == of(mine), choices.text(x["at"])))
        who = choices.showing(cs, said, yours, of)
        out[lid] = Place(_showing(cx, framework, row, cs[who], who, labels), cs, said, labels)
    return out


def about_label(proposed: dict, keys: dict[str, str], came: str | None) -> dict:
    """What a review of the AI's or the keywords' label says of the codes it speaks about (`choices.about_codes`). One that does not say it
    speaks about the code of the label: that of a merged code (`came`, its `merged_from`), or of the code left."""
    if len(keys) < 2:
        return {"of": None, "about": None}
    got = choices.about_codes(proposed, keys)
    of = proposed.get("merged_from") or came or ""
    return got if got["about"] is not None else {"of": of, "about": {of}}


def rejected(cx, one: One, framework: str, places: Iterable[tuple[str, str]]) -> dict[tuple[str, str], dict[str, set[str]]]:
    """{(passage, code): {person: the codes merged into it of which they rejected the AI's or the keywords' label that waits}}
    (as `choices.entries` names them)."""
    from .people import grouped
    from .profile import label_id, reviews_by_label

    waits: dict[str, list[tuple[str, str]]] = {}
    for name, (mark, into) in one.waits.items():
        waits.setdefault(into, []).append((name, mark))
    ids = {label_id(framework, pid, name, s): (pid, code, mark) for pid, code in places for name, mark in waits.get(code, ()) for s in ("model", "both")}
    out: dict[tuple[str, str], dict[str, set[str]]] = {}
    of = grouped(cx)
    for lid, on in (reviews_by_label(cx, list(ids)) if ids else {}).items():
        pid, code, mark = ids[lid]
        for who, x in {of(x["who"]): x for x in on}.items():   # (each person's last)
            if x["decision"] == "reject":
                out.setdefault((pid, code), {}).setdefault(who, set()).add(mark)
    return out


def reviews_of(cx, lid: str, me: str, keys: dict[str, str] | None = None) -> list[dict]:
    """The reviews of a label as `choices.word` reads them. `keys`: which code each id is on this label (onecode.py)."""
    return [{"decision": r[0], "who": r[1] or me, "at": r[2], "proposed": None, "corrected": None, "note": None, **choices.about_codes(r[3], keys)}
            for r in cx.execute("SELECT decision, person_id, decided_at, proposed FROM reviews WHERE item_kind='label' AND item_id=? "
                                "ORDER BY decided_at, review_id", (lid,))]


def beside(cx, one: One, framework: str, passage_id: str, code: str) -> list[str]:
    """The people's labels of a passage that wait and count for `code` (`gather`)."""
    names = [w for w, (_mark, into) in one.waits.items() if into == code]
    return [r[0] for r in cx.execute("SELECT label_id FROM labels WHERE framework=? AND passage_id=? AND source='person' AND code IN (SELECT "
                                     "value FROM json_each(?)) ORDER BY label_id", (framework, passage_id, json.dumps(names)))] if names else []


def details(cx, framework: str, labels: list[dict], who: str, v: list, at: str) -> dict | None:
    """The row, or the note of one, that showed this person's choice (its quote, place and reason), among these labels."""
    for r in labels:
        if r["created_at"] == at and [r["relevance"], r["direction"]] == v and not choices.bare(r):
            return r
    for r in labels:
        got = choices.notes(cx, framework, r["label_id"]).get(who, {}).get(at)
        if got and [got["relevance"], got["direction"]] == v:
            return got
    return None


def _showing(cx, framework: str, row: dict, c: dict, who: str, labels: list[dict]) -> dict:
    """The label's row as it shows the choice `c`."""
    if row["created_at"] == c["at"] and [row["relevance"], row["direction"]] == c["v"] and not choices.bare(row):
        return row
    got = details(cx, framework, labels, who, c["v"], c["at"]) or {}
    return {**row, "relevance": c["v"][0], "direction": c["v"][1], "created_at": c["at"], "merged_from": c.get("from") or row["merged_from"],
            **{d: got.get(d) for d in choices.DETAILS}, "page": got.get("page", row["page"])}
