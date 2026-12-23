"""Who linked two terms, and how: each person's own link of a pair, beside the pair's one row made by hand (`concept_links`,
source "person"). Kept and merged as who chose a label is (choices.py, which says why in `meta`):

    key    choice:link:<term>|<term>|<person id>    (the nameless voice, "in this copy": an empty person id)
    value  as a label's choice; "v" is [relation, null]

- **The row follows** (`show`): your own link, else the nameless one, else the latest colleague's.
- An earlier version noted from whose file it took a link (`NOTE`). Nothing writes these notes any more; `now_said` reads them.
- A pair is named by its item's key, `<term>|<term>` (sharing.py): a term's id can hold the separator."""
from __future__ import annotations

import sqlite3
from typing import Iterable

from . import choices

HEAD = choices.HEAD + "link:"
NOTE = "row:link"
Ends = tuple[str, str]   # the two terms, the smaller id first


def key(pair: str, person: str) -> str:
    return f"{HEAD}{pair}|{person}"


def parts(k: str) -> tuple[str, str] | None:
    """(pair, person) of a key; None when it is nobody's link."""
    pair, bar, person = k[len(HEAD):].rpartition("|") if k.startswith(HEAD) else ("", "", "")
    return (pair, person) if bar and "|" in pair else None


def where(pair: str) -> tuple[str, tuple]:
    """The rows of `meta` that say who linked this pair, as a condition and its arguments."""
    head = key(pair, "")
    return "key >= ? AND key < ? AND instr(substr(key, ?), '|') = 0", (head, head[:-1] + "}", len(head) + 1)


def held(cx: sqlite3.Connection, pair: str | None = None) -> dict[str, dict[str, dict]]:
    """{pair: {person: their link}} of all pairs, or of this one."""
    sql, args = ("key >= ? AND key < ?", (HEAD, HEAD[:-1] + ";")) if pair is None else where(pair)
    out: dict[str, dict[str, dict]] = {}
    for k, v in cx.execute(f"SELECT key, value FROM meta WHERE {sql}", args):
        p, c = parts(k), choices.clean(v)
        if p and c and c["v"][0]:
            out.setdefault(p[0], {})[p[1]] = c
    return out


def rows(cx: sqlite3.Connection, ends: Ends | None = None) -> dict[str, dict]:
    """The links made by hand, by pair: all, or the one of these two terms."""
    cur = cx.execute("SELECT * FROM concept_links WHERE source='person'" + (" AND a=? AND b=?" if ends else ""), ends or ())
    names = [d[0] for d in cur.description]
    return {f"{r['a']}|{r['b']}": r for r in (dict(zip(names, x)) for x in cur)}


def with_row(cs: dict[str, dict], link: dict | None, who: str, note: str | None = None) -> dict[str, dict]:
    """The links of a pair with what its row says besides them (`choices.with_row`)."""
    if link is None or not link["relation"]:
        return cs
    return choices.with_row(cs, {"relevance": link["relation"], "direction": None, "created_at": link["created_at"], "code": None},
                            who, note)


def now_said(cx: sqlite3.Connection, me: str, ends: Ends | None = None) -> dict[str, dict[str, dict]]:
    """Everybody's link of every pair somebody linked (or of this one), as this copy knows them: those written down, with what the
    rows say besides (an older ENLENS, or a link from before these were kept)."""
    taken = {r[0]: r[1:] for r in cx.execute("SELECT key, person, at, fp FROM sync_from WHERE kind=?", (NOTE,))}
    out = held(cx, "|".join(ends) if ends else None)
    for p, link in rows(cx, ends).items():
        n = taken.get(p)
        whose = n[0] if n and n[0] and n[0] != me and n[1:] == (link["created_at"], choices.said(link["relation"])) else None
        out[p] = with_row(out.get(p, {}), link, me, whose)
    return out


def write(cx: sqlite3.Connection, pair: str, now: dict[str, dict]) -> None:
    """These are the links of the pair from now on. (What an earlier version noted of it is in them.)"""
    choices.store(cx, lambda p: key(pair, p), held(cx, pair).get(pair, {}), now)
    cx.execute("DELETE FROM sync_from WHERE kind=? AND key=?", (NOTE, pair))


def show(cx: sqlite3.Connection, ends: Ends, cs: dict[str, dict], mine: set[str], sources: Iterable[dict] = ()) -> bool:
    """Make the pair's row say the link that counts here (`sources`: rows that may hold what else it says). True when the pair had
    no link by hand before, or another relation."""
    who = choices.shown(cs, mine)
    if who is None:
        return False
    here, (relation, at) = rows(cx, ends).get("|".join(ends)), (cs[who]["v"][0], cs[who]["at"])
    if here and (here["relation"], here["created_at"]) == (relation, at):
        return False
    of = next((r for r in sources if (r["relation"], r["created_at"]) == (relation, at)), {})
    cx.execute("INSERT OR REPLACE INTO concept_links(a, b, relation, source, confidence, quote_a, quote_b, model, created_at) VALUES "
               "(?,?,?,'person',?,?,?,?,?)", (*ends, relation, of.get("confidence", 1.0), of.get("quote_a"), of.get("quote_b"),
                                              of.get("model"), at))
    return not here or here["relation"] != relation


def make(cx: sqlite3.Connection, a: str, b: str, me: str, relation: str) -> None:
    """This person links the two terms so from now on, and the nameless link ends."""
    from .people import group
    from .sharing import _after

    pair, mine = f"{a}|{b}", group(cx, me)
    cs, row = now_said(cx, me, (a, b)).get(pair, {}), rows(cx, (a, b)).get(pair)
    before = [t for p in mine for t in choices.times(cs.get(p))] + ([choices.text(row["created_at"])] if row else [])
    # (later than the link it replaces, whoever's clock stamped that one)
    at, had = _after(max(before, default=None)), cs.get(me)
    was = sorted(set(choices.times(had)) - {""}) if had and had["how"] == "own" else []
    now = {**{p: c for p, c in cs.items() if p}, me: {"v": [relation, None], "at": at, "how": "own", **({"was": was} if was else {})}}
    write(cx, pair, now)
    show(cx, (a, b), now, mine)
