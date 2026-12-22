"""Who decided what of the bibliography: each person's own decision on a work and a document, beside the pair's one row
(`bib_links`). Kept and merged as who chose a label is (choices.py, which says why in `meta`):

    key    choice:bib:<work>|<document>|<person id>    (the nameless voice, "in this copy": an empty person id)
    value  as a label's choice; "v" is ["confirmed" | "rejected" | null, null], null for a decision taken back

- **Clear takes back your own decision only,** in every copy. It stays written down as taken back, with the times of your
  earlier ones, so that no older file brings one of them back.
- **The row follows** (`show`): your decision, else the nameless one, else the latest colleague's; without any, the pair is what
  the matching finds (`bibliography.match`).
- An earlier version noted from whose file it took a decision (`row:biblink`), and that one was cleared here
  (`row:biblink:cleared`). Nothing writes these notes any more; `settle` and `now_said` read them."""
from __future__ import annotations

import sqlite3
from typing import Callable, Iterable

from . import choices

HEAD = choices.HEAD + "bib:"
DECIDED = ("confirmed", "rejected")
NOTE, CLEARED = "row:biblink", "row:biblink:cleared"
Pair = tuple[str, str]   # (the work's key, the document)


def key(pair: Pair, person: str) -> str:
    return f"{HEAD}{pair[0]}|{pair[1]}|{person}"


def parts(k: str) -> tuple[Pair, str] | None:
    """((work, document), person) of a key; None when it is no decision. (A work's key can hold the separator: read from the end.)"""
    got = k[len(HEAD):].rsplit("|", 2) if k.startswith(HEAD) else []
    return ((got[0], got[1]), got[2]) if len(got) == 3 else None


def all_keys() -> tuple[str, str]:
    """The keys of every decision, as a range."""
    return HEAD, HEAD[:-1] + ";"


def held(cx: sqlite3.Connection, pair: Pair | None = None) -> dict[Pair, dict[str, dict]]:
    """{pair: {person: their decision}} of all pairs, or of this one."""
    lo, hi = (key(pair, ""), key(pair, "~")) if pair else all_keys()
    out: dict[Pair, dict[str, dict]] = {}
    for k, v in cx.execute("SELECT key, value FROM meta WHERE key >= ? AND key < ?", (lo, hi)):
        p, c = parts(k), choices.clean(v)
        if p and c and (pair is None or p[0] == pair) and c["v"][0] in (*DECIDED, None):
            out.setdefault(p[0], {})[p[1]] = c
    return out


def write(cx: sqlite3.Connection, pair: Pair, was: dict[str, dict], now: dict[str, dict]) -> None:
    choices.store(cx, lambda p: key(pair, p), was, now)


def links(cx: sqlite3.Connection, pair: Pair | None = None) -> dict[Pair, dict]:
    """The rows of `bib_links`, by pair."""
    cur = cx.execute("SELECT * FROM bib_links" + (" WHERE item_key=? AND doc_id=?" if pair else ""), pair or ())
    names = [d[0] for d in cur.description]
    return {(r["item_key"], r["doc_id"]): r for r in (dict(zip(names, x)) for x in cur)}


def with_row(cs: dict[str, dict], link: dict | None, who: str, note: str | None = None) -> dict[str, dict]:
    """The decisions on a pair with what its row says besides them (`choices.with_row`). `note`: from whose file the row was
    taken. A row that stands although its person took their decision back names nobody."""
    if link is None or link["status"] not in DECIDED:
        return cs
    row = {"relevance": link["status"], "direction": None, "created_at": link["decided_at"], "code": None}
    mine = cs.get(who)
    if not (mine and mine["how"] == "own" and (note or not mine["v"][0])):
        return choices.with_row(cs, row, who, note)
    if choices.explained(cs, [link["status"], None], choices.text(link["decided_at"])):
        return cs
    if not note and choices.text(link["decided_at"]) <= mine["at"]:
        return cs   # (older than the decision that was taken back)
    return {**choices.with_row({p: c for p, c in cs.items() if p != who}, row, who, note), who: mine}


def _notes(cx: sqlite3.Connection, me: str) -> tuple[Callable[[Pair, dict | None], str | None], dict[Pair, str]]:
    """What an earlier version noted: from whose file it took a row that is still what it was then, and the times of the
    decisions cleared here that were nobody else's."""
    taken = {r[0]: r[1:] for r in cx.execute("SELECT key, person, at, fp FROM sync_from WHERE kind=?", (NOTE,))}

    def whose(pair: Pair, link: dict | None) -> str | None:
        n = taken.get(f"{pair[0]}|{pair[1]}")
        if not n or not link or not n[0] or n[0] == me or n[1] != link["decided_at"] or n[2] != choices.said(link["status"]):
            return None
        return n[0]

    cleared = {}
    for k, at in cx.execute("SELECT key, at FROM sync_from WHERE kind=?", (CLEARED,)):
        n = taken.get(k)
        if "|" in k and choices.text(at) and not (n and n[0] and n[0] != me and n[1] == at):
            cleared[tuple(k.rsplit("|", 1))] = at
    return whose, cleared


def now_said(cx: sqlite3.Connection, me: str) -> dict[Pair, dict[str, dict]]:
    """Everybody's decisions on every pair somebody decided on, as this copy knows them: those written down, with what the rows
    say besides (an older ENLENS, or a decision from before these were kept)."""
    whose, _cleared = _notes(cx, me)
    out, rows = held(cx), links(cx)
    for pair, link in rows.items():
        if link["status"] in DECIDED:
            out[pair] = with_row(out.get(pair, {}), link, me, whose(pair, link))
    return out


def of_pair(cx: sqlite3.Connection, pair: Pair, me: str) -> dict[str, dict]:
    whose, _cleared = _notes(cx, me)
    link = links(cx, pair).get(pair)
    return with_row(held(cx, pair).get(pair, {}), link, me, whose(pair, link))


def settle(cx: sqlite3.Connection, me: str) -> None:
    """Write down what an older ENLENS did to this copy since: a decision it cleared is taken back; a work it gave another key
    takes its decisions along; those on a work or a document that is gone go. Before a merge and before this copy sends."""
    from .people import group, grouped

    kept, (_whose, cleared), of = held(cx), _notes(cx, me), grouped(cx)
    if not kept and not cleared:
        return
    rows = links(cx)
    works, docs = ({r[0] for r in cx.execute(q)} for q in ("SELECT item_key FROM bib_items", "SELECT doc_id FROM documents"))
    decided = {p: r for p, r in rows.items() if r["status"] in DECIDED}

    def back(pair: Pair, cs: dict[str, dict], mine: dict) -> None:   # (then the nameless decision counts, or a colleague's)
        write(cx, pair, cs, {**cs, me: mine})
        show(cx, pair, {**cs, me: mine}, group(cx, me))

    for pair, at in cleared.items():
        cs = kept.get(pair, {})
        if pair not in decided and me not in cs and pair[0] in works and pair[1] in docs:
            back(pair, cs, taken_back(cs.get(me), choices.later(at, [at]), [at]))
        cx.execute("DELETE FROM sync_from WHERE kind=? AND key=?", (CLEARED, f"{pair[0]}|{pair[1]}"))
    for pair, cs in kept.items():
        if pair[1] not in docs:
            write(cx, pair, cs, {})
        elif pair[0] not in works:
            fits = [p for p, r in decided.items() if p[1] == pair[1] and p not in kept and
                    any(c["at"] == r["decided_at"] and c["v"][0] == r["status"] for c in cs.values())]
            write(cx, pair, cs, {})
            if len(fits) == 1:
                write(cx, fits[0], {}, cs)
        elif pair not in decided and (c := cs.get(me)) and c["how"] == "own" and shown(cs, {me}, of) == me:
            back(pair, cs, taken_back(c, choices.later(c["at"], [c["at"]])))


def taken_back(c: dict | None, at: str, was: Iterable[str] = ()) -> dict:
    """The person's decision `c` taken back at `at`."""
    own = choices.times(c) if c and c["how"] == "own" else []
    was = sorted({*own, *was} - {at})
    return {"v": [None, None], "at": at, "how": "own", **({"was": was} if was else {})}


def decide(cx: sqlite3.Connection, pair: Pair, me: str, status: str | None, at: str, mine: set[str]) -> bool:
    """This person's decision on a pair from now on (None: they take theirs back), and the nameless one's end (after
    `settle`). Returns whether the row has gone (then `bibliography.match` finds what the pair is)."""
    from .people import grouped

    cs, had = of_pair(cx, pair, me), held(cx, pair).get(pair, {})
    link = links(cx, pair).get(pair)
    if status is None and not any(not p or p in mine for p in standing(cs, grouped(cx))):
        return False   # (only a colleague's stands: there is nothing of yours to take back)
    before = [t for p in mine for t in choices.times(cs.get(p))]
    if link and link["status"] in DECIDED:   # (later than the decision it is said of, whatever the two computers' clocks say)
        before.append(link["decided_at"])
    at = choices.later(at, before)
    c = taken_back(cs.get(me), at)
    now = {**{p: x for p, x in cs.items() if p}, me: {**c, "v": [status, None]}}
    write(cx, pair, had, now)
    cx.execute("DELETE FROM sync_from WHERE kind IN (?, ?) AND key=?", (NOTE, CLEARED, f"{pair[0]}|{pair[1]}"))
    return show(cx, pair, now, mine)


def standing(cs: dict[str, dict], group_of: Callable[[str], str]) -> dict[str, dict]:
    """The decisions that stand, one for each human: the last word of a person's two accounts, and none where that takes back."""
    out: dict[str, dict] = {}
    for g in sorted({group_of(p) for p in cs if p}):
        own = [p for p in sorted(cs) if p and group_of(p) == g and cs[p]["how"] == "own"]
        some = own or [p for p in sorted(cs) if p and group_of(p) == g]
        p = max(some, key=lambda p: cs[p]["at"])
        if cs[p]["v"][0]:
            out[p] = cs[p]
    return {**out, "": cs[""]} if "" in cs else out


def shown(cs: dict[str, dict], mine: set[str], group_of: Callable[[str], str]) -> str | None:
    """Whose decision counts here: yours, else the nameless one, else the latest colleague's; None when none stands."""
    return choices.shown(standing(cs, group_of), mine)


def show(cx: sqlite3.Connection, pair: Pair, cs: dict[str, dict], mine: set[str], sources: Iterable[dict] = ()) -> bool:
    """Make the pair's row say the decision that counts here. How the pair was found stays (`sources`: the row in a file, for a
    pair without one here). Returns whether a decision went without another in its place."""
    from .people import grouped

    who, link = shown(cs, mine, grouped(cx)), links(cx, pair).get(pair)
    if who is None:
        if link and link["status"] in DECIDED:
            cx.execute("DELETE FROM bib_links WHERE item_key=? AND doc_id=?", pair)
            return True
        return False
    status, at = cs[who]["v"][0], cs[who]["at"]
    if not link or (link["status"], link["decided_at"]) != (status, at):
        how = link or next(iter(sources), None) or {}
        cx.execute("INSERT OR REPLACE INTO bib_links(item_key, doc_id, status, method, score, evidence_json, decided_at) VALUES "
                   "(?,?,?,?,1.0,?,?)", (*pair, status, how.get("method") or "person", how.get("evidence_json"), at))
    return False


def move(cx: sqlite3.Connection, old: Pair, new: Pair) -> None:
    """The decisions on a work whose key changed go along, where nobody decided under the new key."""
    a = held(cx, old).get(old, {})
    if a and not held(cx, new):
        write(cx, new, {}, a)
    write(cx, old, a, {})


def forget_gone(cx: sqlite3.Connection) -> None:
    """The decisions on works or documents that are not here any more go."""
    works, docs = ({r[0] for r in cx.execute(q)} for q in ("SELECT item_key FROM bib_items", "SELECT doc_id FROM documents"))
    for pair, cs in held(cx).items():
        if pair[0] not in works or pair[1] not in docs:
            write(cx, pair, cs, {})


def forget_all(cx: sqlite3.Connection) -> None:
    for pair, cs in held(cx).items():
        write(cx, pair, cs, {})
    cx.execute("DELETE FROM sync_from WHERE kind IN (?, ?)", (NOTE, CLEARED))


def voices(cs: dict[str, dict], group_of: Callable[[str], str]) -> list[dict]:
    """Everybody's decision on a pair, as `choices.voices` gives those on a label: "says" is ["confirmed" | "rejected", None]."""
    return [{**choices.as_chosen(c["v"], c["at"], p), "copy": c["how"] == "copy" and bool(p)} for p, c in
            standing(cs, group_of).items()]
