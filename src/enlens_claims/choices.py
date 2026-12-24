"""Who chose what: each person's own choice of a label (its relevance and direction), beside the label's one row.

A person's label is one row for everybody (`profile.label_id`). What each person chose for it is kept here, one row of
`meta` per person and label, because an older ENLENS leaves alone what it does not know in `meta`, never sends it, and
would break the shared folder over a table it does not know (tests/test_older_versions.py). Nothing else reads or writes
these rows but this module (and bibchoices.py, for decisions on the bibliography, and linkchoices.py, for links between
terms); how they leave a copy is in sharing.py (`rows_of`, `strip`, `ProjectRows`).

    key    choice:label:<codebook>|<label id>|<person id>    (the nameless voice, "in this copy": an empty person id)
    value  {"v": [relevance, direction], "at": when, "how": "own" | "copy", "was": [...], "from": code}

- "own": the person chose it. "copy": a label without a name on it that stood in that person's copy (made before choices
  were written down, or with an older ENLENS): "in Ben's copy".
- `was`: when the person made their own earlier choices of this label. A row or a nameless choice with such a time is that
  person's older word, wherever it is met.
- `from`: the code the label was merged away from, when the choice was made for that code: undoing the merge gives back
  these choices and no others.
- `more`: what the person chose for the other codes that are one with this one by merges: [[from ("" for this code itself),
  [relevance, direction], when, [...], how], ...], at most one for each code (`entries`, `together`). The stronger of a person's
  choices for the codes merged is their word (`best`); the others wait here, so that undoing a merge gives each code what it had.
- `over`: when the person said what this choice stands for as well: their words on other codes that were one with this one when it was
  made. As long as they are one, it is this person's word for all of them, also where it is the weaker.
- **Never a quote, a place or a reason:** an older ENLENS hands `meta` on whole in a zip of a whole project. They stay on the
  label's row, which goes with what its item allows.

**The row follows from the choices** (`shown`): your own, else the nameless one, else the latest colleague's. It carries that
choice's time (`created_at`) and its quote. A row whose time and values are no choice's was written by an older ENLENS, or
before choices were kept: `with_row` says whose word it then is. Until another choice meets it nothing is written for it.

The quote, the place and the reason of a choice the row does not show stand in this copy's own notes (`sync_from`, kind `SAID`,
by the choice's key), as far as this copy has seen them. They come back when the row shows that choice again (`put_row`), and say
where the choice goes when the document is read again. A colleague's file never holds these notes.

**What counts** (`verdict`) is each person's word: the latest of their choice and their reviews. See there. Where codes were merged and
the passage had both, the choices of each stay at their own label, and are put together when they are read (onecode.py)."""
from __future__ import annotations

import datetime as _dt
import json
import sqlite3
from operator import itemgetter
from typing import Any, Callable, Iterable

HEAD = "choice:"
LABEL = HEAD + "label:"
VIA = "choice"          # `sync_via`: a choice that came through someone else's file, by its key here
DETAILS = ("quote", "start", "end", "page", "reason")   # what of a label only its row holds
SAID = "choice:said"    # `sync_from`: the quote, place and reason of a choice the label's row does not show
_NOTE = "row:label"     # `sync_from`: from whose file an earlier version took a label, with its time and what it said


def key(framework: str, label_id: str, person: str) -> str:
    return f"{LABEL}{framework}|{label_id}|{person}"


def parts(k: str) -> tuple[str, str, str] | None:
    """(codebook, label id, person) of a key; None when it is no label's choice."""
    got = k[len(LABEL):].split("|") if k.startswith(LABEL) else []
    return (got[0], got[1], got[2]) if len(got) == 3 else None


def _range(head: str) -> tuple[str, str]:
    """The keys that begin with `head`, as a range of the table's key."""
    return head, head[:-1] + chr(ord(head[-1]) + 1)


def of_codebook(framework: str) -> tuple[str, str]:
    return _range(f"{LABEL}{framework}|")


def codebooks(cx: sqlite3.Connection) -> set[str]:
    """The codebooks that somebody's choice names."""
    return {p[0] for (k,) in cx.execute("SELECT key FROM meta WHERE key >= ? AND key < ?", _range(LABEL)) if (p := parts(k))}


def kept(cx: sqlite3.Connection, framework: str) -> bool:
    """Whether anybody's choice of a label of this codebook is written down."""
    return cx.execute("SELECT 1 FROM meta WHERE key >= ? AND key < ? LIMIT 1", of_codebook(framework)).fetchone() is not None


def clean(raw: Any) -> dict | None:
    """A choice as this module writes it; None for anything else (a file can hold anything)."""
    try:
        return _clean(json.loads(raw))
    except (TypeError, ValueError):
        return None


def _clean(c: Any) -> dict | None:
    if not isinstance(c, dict) or not isinstance(c.get("at"), str) or c.get("how") not in ("own", "copy"):
        return None
    v = c.get("v")
    if not isinstance(v, list) or len(v) != 2 or any(x is not None and not isinstance(x, str) for x in v):
        return None
    out = {"v": v, "at": c["at"], "how": c["how"]}
    was = sorted({x for x in c.get("was") or () if isinstance(x, str) and x}) if isinstance(c.get("was"), list) else []
    if was and c["how"] == "own":
        out["was"] = was
    if isinstance(c.get("from"), str) and c["from"]:
        out["from"] = c["from"]
    if isinstance(c.get("over"), list) and (over := sorted({x for x in c["over"] if isinstance(x, str) and x})):
        out["over"] = over
    if isinstance(c.get("more"), list):
        its = {out.get("from", ""): out}
        for x in c["more"]:
            if isinstance(x, list) and len(x) in (5, 6) and isinstance(x[0], str) and x[0] not in its and (
                    e := _clean({"v": x[1], "at": x[2], "was": x[3], "how": x[4], "from": x[0], "over": x[5] if len(x) > 5 else None})):
                its[x[0]] = e
        out = together(its)
    return out


# ---------------------------------------------------------------------------------------------
# one person's choices for codes that were merged
# ---------------------------------------------------------------------------------------------
def entries(c: dict | None) -> dict[str, dict]:
    """{the code it was made for, by the name that code was merged away under ("": the code the label stands under): the choice}
    of one person's choices of a label."""
    if not c:
        return {}
    out = {c.get("from", ""): (first := c.copy())}
    if "more" not in c:
        return out
    del first["more"]
    for came, v, at, was, how, *over in c["more"]:
        out[came] = {"v": v, "at": at, "how": how, **({"was": was} if was else {}), **({"from": came} if came else {}), **({"over": over[0]} if over else {})}
    return out


def _rank(c: dict) -> tuple:
    """Which of two choices of one person for one code stands: their own over one that only stood in their copy, then the later, then (so that no
    order of files decides) by what they say."""
    return c["how"] == "own", c["at"], ["" if y is None else y for y in c["v"]]


_STRONG = {"main": 2, "mentioned": 1}


def strength(v: list | None) -> int:
    """How much a choice says: main topic is more than mentioned."""
    return _STRONG.get(v[0] or "", 0) if v else 0


def together(its: dict[str, dict]) -> dict:
    """One person's choices for the codes merged (`entries`) as one: the one that counts, with the others in `more`. That is
    not one that another stands for (`over`), then the stronger, then as for one code (`_rank`)."""
    if len(its) == 1:
        return next(iter(its.values()))
    over = {t for c in its.values() if "over" in c for t in c["over"]}
    most = [(c["at"] not in over, _STRONG.get(c["v"][0] or "", 0), x) for x, c in its.items()]
    first = max(most)
    if sum(x[:2] == first[:2] for x in most) > 1:
        first = max((x for x in most if x[:2] == first[:2]), key=lambda x: (*_rank(its[x[2]]), x[2]))
    first = first[2]
    more = [[x, c["v"], c["at"], c.get("was", []), c["how"], *([c["over"]] if "over" in c else [])] for x, c in sorted(its.items()) if x != first]
    return {**its[first], **({"more": more} if more else {})}


def came_as(c: dict, name: Callable[[str], str]) -> dict:
    """A person's choices with each one's code (`entries`) called `name(it)`; two that then are for one code are one."""
    out: dict[str, dict] = {}
    for x, e in entries(c).items():
        to = name(x)
        e = {**{k: v for k, v in e.items() if k != "from"}, **({"from": to} if to else {})}
        out[to] = _one_word(out[to], e) if to in out else e
    return together(out)


def parted(c: dict, froms: Iterable[str]) -> tuple[dict | None, dict | None]:
    """A person's choices apart: those made for the codes `froms`, and the rest."""
    its = entries(c)
    a, b = {x: e for x, e in its.items() if x in froms}, {x: e for x, e in its.items() if x not in froms}
    return together(a) if a else None, together(b) if b else None


def mark(cs: dict[str, dict]) -> str | None:
    """A code that choices of the label were merged away from (`labels.merged_from`), if any were: of the one shown first."""
    tops = [c["from"] for _p, c in sorted(cs.items()) if c.get("from")]
    return tops[0] if tops else min((x for c in cs.values() for x in entries(c) if x), default=None)


def raw(cx: sqlite3.Connection, framework: str, label_ids: Iterable[str] | None = None) -> dict[str, dict[str, str]]:
    """{label id: {person: the choice as it is stored}} of a codebook, or of these labels of it."""
    out: dict[str, dict[str, str]] = {}
    if label_ids is None:
        got = cx.execute("SELECT key, value FROM meta WHERE key >= ? AND key < ?", of_codebook(framework)).fetchall()
    else:
        got = cx.execute("SELECT m.key, m.value FROM json_each(?) j CROSS JOIN meta m ON m.key >= j.value || '|' AND "
                         "m.key < j.value || '}'", (json.dumps([f"{LABEL}{framework}|{x}" for x in set(label_ids)]),)).fetchall()
    n, last, its = len(of_codebook(framework)[0]), None, {}
    for k, v in got:   # (tens of thousands: a label's choices come one after the other)
        lid, bar, person = k[n:].partition("|")
        if bar and "|" not in person:
            if lid != last:
                last, its = lid, out.setdefault(lid, {})
            its[person] = v
    return out


def names(stored: dict[str, str], at: Any, people: Iterable[str] | None = None) -> bool:
    """Whether somebody's own choice (one of these people's), as stored, is the one a row made at `at` shows: a look at the text
    alone, for the many labels where nothing more is asked."""
    stamp = f'"at":"{at}","how":"own"'
    if people is None:
        return any(p and stamp in v for p, v in stored.items())
    return any(p and stamp in stored.get(p, "") for p in people)


def named(stored: dict[str, str], at: Any, first: Iterable[str] = ()) -> str | None:
    """Whose own choice a row made at `at` shows (`first`: these people's before another's), by the same look (`names`)."""
    stamp = f'"at":"{at}","how":"own"'
    got = [p for p, v in stored.items() if p and stamp in v]
    return min(got, key=lambda p: (p not in first, p)) if len(got) > 1 else got[0] if got else None


def cleaned(stored: dict[str, str] | None) -> dict[str, dict]:
    return {p: c for p, v in (stored or {}).items() if (c := clean(v)) is not None}


def read(cx: sqlite3.Connection, framework: str, label_id: str) -> dict[str, dict]:
    """{person: choice} of one label."""
    return cleaned(raw(cx, framework, [label_id]).get(label_id))


def dumps(c: dict) -> str:
    return json.dumps(c, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def write(cx: sqlite3.Connection, framework: str, label_id: str, was: dict[str, dict], now: dict[str, dict]) -> None:
    """Bring the choices of a label from `was` (as read) to `now`."""
    store(cx, lambda p: key(framework, label_id, p), was, now)


def store(cx: sqlite3.Connection, key_of: Callable[[str], str], was: dict[str, dict], now: dict[str, dict]) -> None:
    """The same, of whatever people choose (bibchoices.py): `key_of` gives a person's key."""
    if was == now:
        return
    if gone := [(key_of(p),) for p in was if p not in now]:
        cx.executemany("DELETE FROM meta WHERE key=?", gone)
        cx.executemany("DELETE FROM sync_via WHERE kind='choice' AND key=?", gone)
        cx.executemany(f"DELETE FROM sync_from WHERE kind='{SAID}' AND (key=? OR key >= ? AND key < ?)", [(k, k + "|", k + "}") for (k,) in gone])
    cx.executemany("INSERT OR REPLACE INTO meta(key, value) VALUES (?, ?)",
                   [(key_of(p), dumps(c)) for p, c in now.items() if was.get(p) != c])


# ---------------------------------------------------------------------------------------------
# times
# ---------------------------------------------------------------------------------------------
def text(at: Any) -> str:
    """A time as it can be compared: one that is no text is none."""
    return at if isinstance(at, str) else ""


def later(at: str, than: Iterable[Any]) -> str:
    """`at`, or a second after the latest of `than` when that is not earlier (to the second, as every label's time is: the
    codebook's changes are compared with them). So each word of a person is later than their word before it."""
    old = max((x for x in than if isinstance(x, str) and x), default="")
    if old and at <= old:
        try:
            return (_dt.datetime.fromisoformat(old) + _dt.timedelta(seconds=1)).replace(microsecond=0).isoformat()
        except (ValueError, OverflowError):
            pass
    return at


def times(c: dict | None) -> list[str]:
    """When a person made this choice, and every one before it, for any of the codes merged."""
    if not c:
        return []
    out = [c["at"], *c.get("was", ())]
    return out + [t for x in c["more"] for t in (x[2], *x[3])] if "more" in c else out


# ---------------------------------------------------------------------------------------------
# the row and its choices
# ---------------------------------------------------------------------------------------------
def explained(cs: dict[str, dict], v: list, at: str) -> bool:
    """Whether a row that says `v`, made at `at`, is one of these choices, or an older word of one of their people."""
    return any((c["at"] == at and c["v"] == v) or at in times(c)[1:] for c in cs.values())


def with_row(cs: dict[str, dict], row: dict, who: str, note: str | None = None) -> dict[str, dict]:
    """The choices of a label with what its row says besides them. `who`: whose copy the row is in. A row no choice explains
    is a newer word of theirs where they had chosen before (with an older ENLENS since), else a label without a name.
    `note`: from whose file an earlier version noted it took the row (`taken_from`): it then stood in that person's copy."""
    v, at = [row["relevance"], row["direction"]], text(row["created_at"])
    if explained(cs, v, at) or (cs and not at):
        return cs
    mine = cs.get(who)
    made: dict = {"v": v, "at": at}
    if row.get("merged_from") and row["merged_from"] != row["code"]:   # (else it waits beside the one its code went into)
        made["from"] = row["merged_from"]
    if mine and mine["how"] == "own":
        if at < mine["at"]:
            return cs
        if at == mine["at"]:   # (set twice within a second)
            made["at"] = later(at, [at])
        its = entries(mine)
        before = its.pop(made.get("from", ""), None)
        its[made.get("from", "")] = {**made, "how": "own", **({"was": sorted(times(before))} if before else {})}
        return {**cs, who: together(its)}
    voice = note or ""
    if voice in cs and (cs[voice]["how"] == "own" or cs[voice]["at"] >= at):
        return cs
    return {**cs, voice: {**made, "how": "copy"}}


def with_row_here(cx: sqlite3.Connection, cs: dict[str, dict], row: dict, me: str, note: str | None = None) -> dict[str, dict]:
    """The same, of a row in the copy `cx` (of `me`): one that shows a word somebody said at another label of the passage is no label
    without a name. (A file can bring one's word under a code's new name while that change waits here for an answer, or a label that
    waits after its word went along to the code merged into.)"""
    out = with_row(cs, row, me, note)
    if out is cs or not any(c["how"] == "copy" and p not in cs for p, c in out.items()):
        return out
    return cs if beside(cx, row) else out


def beside(cx: sqlite3.Connection, row: dict) -> list[tuple[str, str]]:
    """Where somebody said the word this row shows at other labels of the passage (`with_row_here`): [(the name the label stands under, the
    code merged away that the word was said of, or "")]. Two people can have said the same within one second."""
    v, at, head = [row["relevance"], row["direction"]], text(row["created_at"]), f"{LABEL}{row['framework']}|"
    some = cx.execute("SELECT l.code, m.value FROM labels a JOIN labels l ON l.passage_id=a.passage_id AND l.framework=a.framework AND "
                      "l.source='person' AND l.label_id<>a.label_id CROSS JOIN meta m ON m.key >= ? || l.label_id || '|' AND "
                      "m.key < ? || l.label_id || '}' WHERE a.label_id=?", (head, head, row["label_id"]))
    return [(code, came) for code, x in some for came, e in entries(clean(x)).items() if e["how"] == "own" and explained({"": e}, v, at)]


def said(*values: Any) -> str:
    """What a row says, as one short word for a note."""
    import hashlib

    return hashlib.sha1(json.dumps([None if v is None else str(v) for v in values]).encode("utf-8")).hexdigest()[:16]


def taken_from(cx: sqlite3.Connection, me: str) -> Callable[[dict], str | None]:
    """An earlier version noted from whose file this copy took a label (`sync_from`). Returns whom, for a row that is still
    what it was then. Nothing writes such notes any more."""
    notes = {r[0]: r[1:] for r in cx.execute("SELECT key, person, at, fp FROM sync_from WHERE kind=?", (_NOTE,))}

    def of(row: dict) -> str | None:
        n = notes.get(row["label_id"])
        if n is None or not n[0] or n[0] == me or n[1] != row["created_at"] or \
                n[2] != said(*(row[c] for c in ("relevance", "direction", "quote", "start", "end"))):
            return None
        return n[0]

    return of


def one(cs: dict[str, dict], person: str, c: dict, two: bool = False) -> dict:
    """What stands of two choices of a person: of each code merged the one `_rank` puts first, and of those the first is their
    word (`together`). `two`: the two were made for two codes, whatever their times say."""
    a = cs.get(person)
    if a is None or a == c:
        return c
    if a.get("from") == c.get("from") and "more" not in a and "more" not in c:
        return _one_word(a, c)
    here, there = entries(a), entries(c)
    for x, y in ((here, there), (there, here)) if not two else ():   # (one word that the one says the code of, and the other does not)
        if (e := x.get("")) and "" not in y:
            came = next((k for k, o in sorted(y.items()) if k not in x and (o["at"], o["v"]) == (e["at"], e["v"])), None)
            if came:
                x[came] = {**x.pop(""), "from": came}
    return together({k: _one_word(here[k], there[k]) if k in here and k in there else here.get(k) or there[k]
                     for k in {*here, *there}})


def _one_word(a: dict, b: dict) -> dict:
    """The one of a person's two choices for one code that stands. Their own earlier times are kept from both."""
    w, lo = (a, b) if _rank(a) >= _rank(b) else (b, a)
    out = {k: x for k, x in w.items() if k != "was"}
    was = set(w.get("was", ()))
    if w["how"] == "own" and lo["how"] == "own":
        was = {*was, *times(lo)} - {w["at"]}
    if (lo["at"], lo["v"]) == (w["at"], w["v"]) and "over" in lo:      # (one word, which an older ENLENS or another merge brought without it)
        out["over"] = sorted({*w.get("over", ()), *lo["over"]})
    return {**out, "was": sorted(was)} if was else out


def settled(cs: dict[str, dict]) -> dict[str, dict]:
    """Without the nameless ones that somebody chose by name: a copy that took Ben's label with an older ENLENS holds his word,
    not one of its own."""
    if not any(c["how"] == "copy" or "more" in c and any(x[4] == "copy" for x in c["more"]) for c in cs.values()):
        return cs
    its = {p: entries(c) for p, c in cs.items()}
    named_ = [e for x in its.values() for e in x.values() if e["how"] == "own"]
    own, was = {(e["at"], *e["v"]) for e in named_}, {t for e in named_ for t in e.get("was", ())}
    left = {p: {k: e for k, e in x.items() if e["how"] == "own" or not ((e["at"], *e["v"]) in own or e["at"] in was)}
            for p, x in its.items()}
    return {p: together(x) for p, x in left.items() if x}


def shown(cs: dict[str, dict], mine: set[str], stands: Callable[[str], bool] = lambda p: True) -> str | None:
    """Whose choice the row shows: your own (`mine`: your ids; the later one), else the nameless one, else the latest
    colleague's, one they have not taken back (`stands`) before one they have; at a tie the first by their id."""
    def last(ps: list[str]) -> str:
        at = max(cs[p]["at"] for p in ps)
        return min(p for p in ps if cs[p]["at"] == at)

    own = [p for p in cs if p in mine and cs[p]["how"] == "own"]
    if own:
        its = {x for p in own for x in entries(cs[p])}
        some = [*own, *([""] if "" in cs and cs[""].get("from", "") not in its else [])]
        if len({cs[p].get("from", "") for p in some}) > 1:   # (one person's words for codes that are one: two accounts, or one from before names)
            over = {t for p in some for t in cs[p].get("over", ())}
            some = [p for p in some if cs[p]["at"] not in over] or some
            most = max(strength(cs[p]["v"]) for p in some)
            own = [p for p in some if strength(cs[p]["v"]) == most]
        return last(own)
    if "" in cs:
        return ""
    for some in ([p for p in cs if p in mine], [p for p in cs if stands(p)], list(cs)):
        if some:
            return last(some)
    return None


def showing(cs: dict[str, dict], reviews: list[dict], mine: set[str], group_of: Callable[[str], str]) -> str | None:
    """Whose choice the row shows (`shown`) once the reviews of the label are known: a choice its person took back, yours
    included, gives way to one that stands."""
    said: dict[str, bool] = {}

    def stands(p: str) -> bool:
        if cs[p]["how"] != "own":
            return True
        g = group_of(p)
        if g not in said:
            w = word(cs, reviews, {x for x in [*cs, *(r["who"] for r in reviews)] if x and group_of(x) == g})
            said[g] = bool(w and w["says"])
        return said[g]

    if not reviews or not any(map(stands, cs)):
        return shown(cs, mine)
    return shown(cs, {p for p in mine if p not in cs or stands(p)}, stands)


def bare(row: dict) -> bool:
    """Whether a row holds neither a quote nor a reason (`put_row` made it, for a choice no row at hand showed)."""
    return row["quote"] is None and not row["reason"]


def of_row(cs: dict[str, dict], row: dict, first: Iterable[str] = ()) -> str | None:
    """Whose choice a row shows, by its time and what it says (`first`: these people's before another's)."""
    v, first = [row["relevance"], row["direction"]], set(first)
    return min((p for p, c in cs.items() if c["at"] == row["created_at"] and c["v"] == v), key=lambda p: (p not in first, p), default=None)


def remember(cx: sqlite3.Connection, framework: str, label_id: str, person: str, row: dict) -> None:
    """Note the quote, place and reason of this person's choice, which `row` shows and the label's row will not."""
    remember_many(cx, [(key(framework, label_id, person), person, row)])


def note_shown(cx: sqlite3.Connection, framework: str, label_id: str, cs: dict[str, dict], row: dict, but: str | None = None) -> None:
    """The same of every choice of `cs` that `row` shows (`but`: not of this person's word, which the label's row shows still)."""
    remember_many(cx, as_notes(framework, label_id, cs, row, but))


def as_notes(framework: str, label_id: str, cs: dict[str, dict], row: dict, but: str | None = None) -> list[tuple[str, str, dict]]:
    return [(k, p, row) for p, c in cs.items() for k, e, first in _its_keys(framework, label_id, p, c)
            if e["at"] == row["created_at"] and e["v"] == [row["relevance"], row["direction"]] and not (first and p == but)]


def _its_keys(framework: str, label_id: str, person: str, c: dict) -> list[tuple[str, dict, bool]]:
    """[(the key its note goes by, the choice, whether it is their word)] of one person's choices for the codes merged."""
    k, first = key(framework, label_id, person), c.get("from", "")
    return [(f"{k}|{came}" if came else k, e, came == first) for came, e in entries(c).items()]


def notes(cx: sqlite3.Connection, framework: str, label_id: str) -> dict[str, dict[str, dict]]:
    """{person: {time: what the row showing their choice of then said}}, as far as noted, of a label."""
    out: dict[str, dict[str, dict]] = {}
    n = len(key(framework, label_id, ""))
    for k, said_, at in cx.execute("SELECT key, fp, at FROM sync_from WHERE kind=? AND key >= ? AND key < ?",
                                   (SAID, *_range(key(framework, label_id, "")))):
        out.setdefault(k[n:].partition("|")[0], {})[at] = _as_noted(said_, at)
    return out


def lay(cx: sqlite3.Connection, framework: str, label_id: str, cs: dict[str, dict], *known: dict[str, dict[str, dict]]) -> None:
    """The notes `known` (`notes`) of these choices are this label's."""
    got = [(k, p, x) for p, c in cs.items() for k, e, _first in _its_keys(framework, label_id, p, c) for some in known
           if (x := some.get(p, {}).get(e["at"])) and [x["relevance"], x["direction"]] == e["v"]]
    if got:
        remember_many(cx, got)


def _as_noted(said_: str, at: str) -> dict:
    return {**dict(zip(("relevance", "direction", *DETAILS), json.loads(said_))), "created_at": at}


def _noted(row: dict) -> str:
    return json.dumps([row["relevance"], row["direction"], *(row[d] for d in DETAILS)], ensure_ascii=False)


def remember_many(cx: sqlite3.Connection, notes: Iterable[tuple[str, str, dict]]) -> None:
    """The same for many: (the choice's key, its person, the row that shows it)."""
    cx.executemany(_REMEMBER, [note_of(k, p, row)[1] for k, p, row in notes if not bare(row)])


_REMEMBER = (f"INSERT INTO sync_from(kind, key, fp, person, at) VALUES ('{SAID}', ?, ?, ?, ?) ON CONFLICT(kind, key) DO UPDATE SET "
             "fp=excluded.fp, person=excluded.person, at=excluded.at WHERE fp IS NOT excluded.fp OR at IS NOT excluded.at")


def note_of(k: str, person: str, row: dict) -> tuple[str, tuple]:
    """The statement that notes it (`remember_many`), for a plan carried out later (reread.py)."""
    return _REMEMBER, (k, _noted(row), person, row["created_at"])


def remembered(cx: sqlite3.Connection, framework: str) -> dict[str, dict[str, dict[str, dict]]]:
    """{label id: `notes`} of a codebook: what the row showing a choice said ("relevance", "direction", "created_at" and `DETAILS`), by its
    person and time."""
    out: dict[str, dict[str, dict[str, dict]]] = {}
    for k, said_, at in cx.execute("SELECT key, fp, at FROM sync_from WHERE kind=? AND key >= ? AND key < ?", (SAID, *of_codebook(framework))):
        got = k[len(LABEL):].split("|")
        if len(got) >= 3:
            out.setdefault(got[1], {}).setdefault(got[2], {})[at] = _as_noted(said_, at)
    return out


def put_row(cx: sqlite3.Connection, row: dict, cs: dict[str, dict], person: str, sources: Iterable[dict] = ()) -> bool:
    """Make a label's row show the choice of `person`; its quote, place and reason come from the one of `sources` (rows) that
    showed this choice, or from what is noted of it (`remember`), and are empty when none is. What the row showed before is noted.
    True when what the row says changed."""
    c = cs[person]
    # (never cleared here: a label that waits beside the one its code was merged into is marked too, and says so by its row)
    marks = c.get("from") or row.get("merged_from") or mark(cs)
    same = row["created_at"] == c["at"] and [row["relevance"], row["direction"]] == c["v"]
    full = min((s for s in sources if s["created_at"] == c["at"] and [s["relevance"], s["direction"]] == c["v"]), key=bare, default=None)
    if (full is None or bare(full)) and not (same and not bare(row)):
        got = notes(cx, row["framework"], row["label_id"]).get(person, {}).get(c["at"])
        if got and [got["relevance"], got["direction"]] == c["v"]:
            full = got
    if same and not (full and bare(row) and not bare(full)):
        if marks != row.get("merged_from"):
            cx.execute("UPDATE labels SET merged_from=? WHERE label_id=?", (marks, row["label_id"]))
        return False
    if not same:
        note_shown(cx, row["framework"], row["label_id"], cs, row, but=person)
    got = {d: full[d] if full else None for d in DETAILS}
    if not full:
        got["page"] = row["page"]
    cx.execute(f"UPDATE labels SET relevance=?, direction=?, created_at=?, merged_from=?, {', '.join(d + '=?' for d in DETAILS)} "
               "WHERE label_id=?", (*c["v"], c["at"], marks, *got.values(), row["label_id"]))
    return True


def label_row(cx: sqlite3.Connection, label_id: str) -> dict | None:
    cur = cx.execute("SELECT * FROM labels WHERE label_id=?", (label_id,))
    r = cur.fetchone()
    return dict(zip([d[0] for d in cur.description], r)) if r else None


def choose(cx: sqlite3.Connection, framework: str, label_id: str, me: str, v: list, at: str, over: Iterable[str] = ()) -> dict[str, dict]:
    """This person chooses `v` for a label: their word from now on, and the nameless one's end. `over`: when they said what they said of other
    codes that are one with its code now (`profile.said_beside`). Returns all its choices; the caller writes the row. What an older ENLENS did to the row since is written down first."""
    had = read(cx, framework, label_id)
    row = label_row(cx, label_id)
    if row is None and had:   # (left by an older ENLENS, of a label it renamed or removed)
        mend(cx, framework)
        write(cx, framework, label_id, read(cx, framework, label_id), {})
        had = {}
    cs = with_row_here(cx, had, row, me, taken_from(cx, me)(row)) if row else had
    # (what they chose, or had without a name, for the codes merged into this one is those codes' still)
    its = {x: e for p in ("", me) for x, e in entries(cs.get(p)).items() if x or p}
    before = its.pop("", None)
    was = sorted({*times(before)} - {at}) if before and before["how"] == "own" else []
    over = sorted({*over, *(e["at"] for e in its.values())} - {at, ""})
    now = {**{p: c for p, c in cs.items() if p}, me: together({**its, "": {
        "v": v, "at": at, "how": "own", **({"was": was} if was else {}), **({"over": over} if over else {})}})}
    write(cx, framework, label_id, had, now)
    if row:
        note_shown(cx, framework, label_id, now, row, but=me)   # (it comes back when this choice is taken back)
    cx.execute("DELETE FROM sync_from WHERE kind=? AND key=?", (_NOTE, label_id))
    return now


# ---------------------------------------------------------------------------------------------
# a label's key changes
# ---------------------------------------------------------------------------------------------
def move(cx: sqlite3.Connection, framework: str, old: str, new: str, merged: str = "", back: str = "",
         froms: Iterable[str] | None = None, met: bool = False) -> None:
    """The choices of label `old` are those of `new` from now on; where both had some (`met`: two labels became one), each
    person's later one stands. `merged`: by the merge of this code; `back`: by undoing the merge of this code. `froms`: only the
    choices made for these codes go, and the others stay under `old`."""
    stored = raw(cx, framework, [old]).get(old, {})
    a = cleaned(stored)
    if new != old and not (met or merged or back or froms) and len(a) == len(stored) and all(c["how"] == "own" for c in a.values()):
        # (a rename, of thousands of labels: they go as they are, in place of any that a label gone from there left)
        (lo, hi), there = _range(key(framework, old, "")), _range(key(framework, new, ""))
        rest = (("sync_via", "choice"), ("sync_from", SAID))
        if cx.execute("DELETE FROM meta WHERE key >= ? AND key < ?", there).rowcount:
            for table, kind in rest:
                cx.execute(f"DELETE FROM {table} WHERE kind=? AND key >= ? AND key < ?", (kind, *there))
        if a:
            cut = len(lo) + 1
            cx.execute("UPDATE meta SET key=? || substr(key, ?) WHERE key >= ? AND key < ?", (there[0], cut, lo, hi))
            for table, kind in rest:
                cx.execute(f"UPDATE {table} SET key=? || substr(key, ?) WHERE kind=? AND key >= ? AND key < ?", (there[0], cut, kind, lo, hi))
        return
    b = read(cx, framework, new) if new != old else {}
    if not a and not b:
        return
    go, stay = a, {}
    if froms is not None:
        apart = {p: parted(c, froms) for p, c in a.items()}
        go, stay = ({p: x[i] for p, x in apart.items() if x[i]} for i in (0, 1))
    to = dict(b) if met else {}
    for p, c in go.items():
        if merged:
            c = came_as(c, lambda x: x or merged)
        elif back:
            c = came_as(c, lambda x: "" if x == back else x)
        to[p] = one(to, p, c, two=bool(merged))
    known = notes(cx, framework, old), notes(cx, framework, new)
    if new == old:   # (the code it went to has its name by now)
        write(cx, framework, old, a, to)
        lay(cx, framework, old, to, *known)
        return
    via = {r[0]: r[1:] for p in go for r in cx.execute(
        "SELECT key, author, via, at FROM sync_via WHERE kind='choice' AND key=?", (key(framework, old, p),))}
    to = settled(to)
    write(cx, framework, old, a, stay)
    write(cx, framework, new, b, to)
    lay(cx, framework, old, stay, *known)
    lay(cx, framework, new, to, *known)
    for k, v in via.items():
        p = parts(k)[2]
        if p not in b or to.get(p) != b[p]:
            cx.execute("INSERT OR REPLACE INTO sync_via(kind, key, author, via, at) VALUES ('choice', ?, ?, ?, ?)",
                       (key(framework, new, p), *v))


def merged_from(cx: sqlite3.Connection, framework: str) -> dict[str, set[str]]:
    """{label id: the codes its choices were merged away from}."""
    out: dict[str, set[str]] = {}
    for k, v in cx.execute("SELECT key, value FROM meta WHERE key >= ? AND key < ? AND (instr(value, '\"from\"') > 0 OR "
                           "instr(value, '\"more\"') > 0)", of_codebook(framework)):
        p, c = parts(k), clean(v)
        if p and c and (came := {x for x in entries(c) if x}):
            out.setdefault(p[1], set()).update(came)
    return out


def drop(cx: sqlite3.Connection, framework: str, label_id: str) -> None:
    write(cx, framework, label_id, read(cx, framework, label_id), {})


def mend(cx: sqlite3.Connection, framework: str | None = None) -> None:
    """An older ENLENS that renames a code, or reads a document again, gives a label another key and leaves its choices under
    the old one. They go back to their label, known by the time and values of the one its row shows; choices of a label that is
    gone (its document was removed) go."""
    lo, hi = of_codebook(framework) if framework else _range(LABEL)
    rest = "substr(key, instr(key, '|') + 1)"   # (from the label's id on)
    lost = {p[:2] for (k,) in cx.execute(
        f"SELECT key FROM meta WHERE key >= ? AND key < ? AND NOT EXISTS (SELECT 1 FROM labels WHERE label_id = "
        f"substr({rest}, 1, instr({rest}, '|') - 1) AND source='person')", (lo, hi)) if (p := parts(k))}
    if not lost:
        return
    kept = {p[:2] for (k,) in cx.execute("SELECT key FROM meta WHERE key >= ? AND key < ?", (lo, hi)) if (p := parts(k))}
    rows: dict[tuple, list[tuple]] = {}
    for fw, lid, at, rel, di, mf in cx.execute("SELECT framework, label_id, created_at, relevance, direction, CASE WHEN "
                                               "merged_from IS NOT code THEN merged_from END FROM labels WHERE source='person'"):
        if (fw, lid) not in kept:
            rows.setdefault((fw, at, rel, di), []).append((lid, mf))
    fits: dict[str, list[tuple]] = {}   # a label without choices -> the lost ones that fit it
    for fw, lid in lost:
        at = {(fw, c["at"], *c["v"]) for c in read(cx, fw, lid).values()}
        for new, mf in {x for a in at for x in rows.get(a, ())}:
            fits.setdefault(new, []).append((fw, lid, mf))
    taken = [x[0][:2] for x in fits.values() if len(x) == 1]
    for new, found in fits.items():
        fw, lid, mf = found[0]
        if len(found) == 1 and taken.count((fw, lid)) == 1:
            move(cx, fw, lid, new, merged=mf or "")
            lost.discard((fw, lid))
    for fw, lid in lost:
        drop(cx, fw, lid)


# ---------------------------------------------------------------------------------------------
# whose word counts
# ---------------------------------------------------------------------------------------------
def as_chosen(v: list, at: str, who: str, over: Iterable[str] = ()) -> dict:
    """The word (`word`) a choice is."""
    return {"says": v, "at": at, "who": who, "of": at, "decision": None, "note": None, **({"over": over} if over else {})}


def _stands_for(a: dict, b: dict) -> bool:
    """Whether a person's word `a` was said when its code was one with that of their earlier word `b`, and so stands for it too: a choice says
    when they said the words it stands for (`over`), a review which codes it speaks about (`about`)."""
    return a is not b and a["came"] != b["came"] and (
        b["at"] in a.get("over", ()) or b["of"] in a.get("over", ()) and b["at"] < a["at"] or b["came"] in (a.get("about") or ()) and b.get("last", b["at"]) < a.get("last", a["at"]))


def best(words: list[dict]) -> dict:
    """Which of one person's words for codes that are one counts (each with "came", its code): not one that another stands for, then the stronger,
    then a choice of their own before what they said of the AI's label (it has a "kind"), then the later (at a tie the last given)."""
    if len(words) < 2:
        return words[0]
    left = [b for b in words if not any(_stands_for(a, b) for a in words)] or words
    return max(enumerate(left), key=lambda x: (strength(x[1]["says"]), "kind" not in x[1], x[1].get("last", x[1]["at"]), x[0]))[1]


_BY_WHO, _BY_TIME = itemgetter(2), itemgetter(0, 1)


def heard(cs: dict[str, dict], reviews: list[dict], people: set[str]) -> tuple[dict[str, dict], set[str], dict | None]:
    """What stands of one person's words on their own kind of label (`word`): ({code, as `entries` names it: their word on it, the latest
    last}, the codes they said "not this code" of, by which review)."""
    events: list[tuple] = []
    for p in people:
        if p in cs:
            for came, c in entries(cs[p]).items():
                if c["how"] == "own":
                    events += [(t, 1, p, came, None) for t in c.get("was", ())] + [(c["at"], 1, p, came, c)]
    events += [(text(r["at"]), 0, r["who"], None, r) for r in reviews if r["who"] in people]
    stand: dict[str, dict] = {}
    chosen: set[str] = set()
    no: set[str] = set()
    by = None
    if len(events) > 1:
        events.sort(key=_BY_WHO, reverse=True)   # (at a tie the first by their id stands, as in `shown`)
        events.sort(key=_BY_TIME)
    for at, is_choice, who, came, x in events:
        if is_choice:
            stand.pop(came, None)
            chosen.add(came)
            no.discard(came)
            if x:
                stand[came] = as_chosen(x["v"], at, who, x.get("over", ()))
            continue
        if (about := x.get("about")) is None:
            about = {"", *(came for c in cs.values() for came in entries(c))}
        if x["decision"] == "reject":
            # (nobody else's is there: a second "reject" took it back on another computer of theirs)
            if not chosen & about and not (cs and all(p in people and c["how"] == "own" for p, c in cs.items())):
                no |= about
                by = x
            chosen -= about
            stand = {k: w for k, w in stand.items() if k not in about}
            continue
        # (said of what they had before them, which on a computer of theirs can be other than their latest choice elsewhere)
        of = x["of"] if x.get("of") is not None else next(reversed(stand), "")
        had = stand.pop(of, None)
        stand[of] = {**reviewed(x, None if x["proposed"] else had and had["says"]), "of": had and had["of"], "about": x.get("about")}
        no.discard(of)
    return stand, no, by


def word(cs: dict[str, dict], reviews: list[dict], people: set[str], but: set[str] | frozenset = frozenset()) -> dict | None:
    """One person's word on their own kind of label (a person's), of their choice and their reviews of it (`people`: their ids;
    `reviews`: those of the label, each {"who", "decision", "corrected", "proposed", "at", "note"}, and which of the codes merged it
    speaks about, `about_codes`): the latest that stands.

    {"says": [relevance, direction], or None for "not this code"; "at"; "who"; "of": the time of the choice it rests on, if
    any; "came": the code it is on, as `entries` names it; "decision", "note": of the review it is, if it is one}. None: no word. Rejecting a label takes back one's own choices of the
    codes the review speaks about; where one has none it says "not this code" of them, which rejects the label unless others chose
    another of the codes merged. `but`: words on these codes are not counted."""
    return _word(heard(cs, reviews, people), cs, people, but)


def _its_own(cs: dict[str, dict], people: set[str], r: dict) -> bool:
    """Whether a "reject" was of the label without a name that this person had themselves, which says nothing of anybody else's: it is known as the one
    in their copy, and it stood in no other. (In several copies it can be anybody's, and then it is "not this code".)"""
    return any(e["how"] == "copy" and (r.get("about") is None or came in r["about"]) and not any(
        came in (its := entries(x)) and its[came]["at"] == e["at"] for q, x in cs.items() if q not in people)
        for p in people if p in cs for came, e in entries(cs[p]).items())


def _word(got: tuple[dict[str, dict], set[str], dict | None], cs: dict[str, dict], people: set[str],
          but: set[str] | frozenset = frozenset()) -> dict | None:
    stand, no, by = got
    left = [{**w, "came": came} for came, w in stand.items() if came not in but]
    if left:
        return best(left)
    if not no or not by:
        return None
    return {**reviewed(by), "of": None, "alone": _its_own(cs, people, by)} if _others(cs, people) <= no else None


def _others(cs: dict[str, dict], people: set[str]) -> set[str]:
    """The codes that somebody else than these people chose, or somebody without a name."""
    return {came for p, c in cs.items() for came, e in entries(c).items() if p not in people or e["how"] == "copy"}


def stands(cs: dict[str, dict], reviews: list[dict], p: str, group_of: Callable[[str], str]) -> bool:
    """Whether this person's choice of the label is still their word: they took it back in none of the reviews."""
    c = cs.get(p)
    if not p or not c or c["how"] != "own" or not reviews:
        return True
    w = word(cs, reviews, {x for x in [*cs, *(r["who"] for r in reviews)] if x and group_of(x) == group_of(p)})
    return bool(w and w["says"])


def about_codes(proposed: Any, keys: dict[str, str] | None) -> dict:
    """What a review says of the codes it speaks about, for `word`: {"of": the one of the choice it was made of, "about": all that were
    one with that then}, by the names `entries` has them; None for a review that does not say (of the whole label then: an older ENLENS
    wrote it). `proposed`: as stored or read; `keys`: {code's id: its name in `entries`} of the codes the label holds."""
    if isinstance(proposed, str):
        try:
            proposed = json.loads(proposed)
        except ValueError:
            proposed = None
    ids = proposed.get("about") if isinstance(proposed, dict) else None
    if not isinstance(ids, list) or not ids or keys is None:
        return {"of": None, "about": None}
    about = {keys[str(x)] for x in ids if str(x) in keys}   # (none: a codebook that came in under another name has its codes under other ids)
    return {"of": keys.get(str(ids[0]), str(ids[0])), "about": about} if about or not keys else {"of": None, "about": None}


def reviewed(r: dict, base: list | None = None) -> dict:
    """The word a review is: what its person had before them (`proposed`), as they corrected it; or "not this code"."""
    says = None
    if r["decision"] != "reject":
        seen, fixed = r["proposed"] or {}, r["corrected"] or {}
        b = base or [seen.get("relevance"), seen.get("direction")]
        says = [fixed.get("relevance") or b[0], fixed.get("direction") or b[1]]
    return {"says": says, "at": text(r["at"]), "who": r["who"], "of": None, "decision": r["decision"], "note": r["note"],
            "row": r.get("row")}


def nameless(cs: dict[str, dict], reviews: list[dict], people: set[str], voice: str = "", but: set[str] | frozenset = frozenset()) -> dict | None:
    """What the nameless choice says, read as before choices were kept: as the last review of it left it. A review made after
    somebody had chosen by name is about that choice, not about this one. `people`: whose it is taken to be; `but`: as `word`'s."""
    its = [w for came, e in entries(cs.get(voice)).items()
           if e["how"] == "copy" and came not in but and (w := _left(cs, reviews, people, voice, came, e))]
    return best(sorted(its, key=lambda w: w["came"])) if its else None


def _left(cs: dict[str, dict], reviews: list[dict], people: set[str], voice: str, came: str, c: dict) -> dict | None:
    """The same of its choice `c` for one of the codes that are one ("last": when these people made it, or changed or agreed with it)."""
    named = min((min(times(e)) for x in cs.values() for k, e in entries(x).items() if k == came and e["how"] == "own"), default=None)
    out = {**as_chosen(c["v"], c["at"], voice, c.get("over", ())), "came": came, "last": c["at"]}
    for r in reversed(reviews):
        if (named is None or text(r["at"]) < named) and (r.get("about") is None or came in r["about"]):
            if r["decision"] == "reject":
                return None
            return {**out, "says": reviewed(r, c["v"])["says"] if r["decision"] == "change" else c["v"],
                    "decision": r["decision"], "note": r["note"], "last": text(r["at"]) if r["who"] in people else c["at"],
                    "about": r.get("about") if r["who"] in people else None}
    return out


def humans(cs: dict[str, dict], reviews: dict[str, list[dict]], group_of: Callable[[str], str]) -> set[str]:
    """Everybody who chose a label of the passage and the code, or reviewed one (the ids of `group_of`)."""
    return {group_of(p) for p in [*cs, *(r["who"] for rs in reviews.values() for r in rs)] if p}


def _elsewhere(reviews: dict[str, list[dict]], g: str, group_of: Callable[[str], str]) -> tuple[str, dict] | None:
    """A person's last review of the AI's label, else of the keywords' where the AI gives none, and of which."""
    for kind in ("model", "p1"):
        if kind in reviews:
            got = [r for r in reviews[kind] if group_of(r["who"]) == g]
            return (kind, got[-1]) if got else None
    return None


def rejects(reviews: dict[str, list[dict]]) -> bool:
    """Whether somebody rejected the AI's or the keywords' label (`verdict`'s `reviews`)."""
    return any(r["decision"] == "reject" for kind in ("model", "p1") for r in reviews.get(kind, ()))


def _on_the_ais(reviews: dict[str, list[dict]], its: dict[str, str], g: str, group_of: Callable[[str], str],
                hand: tuple) -> tuple[dict[str, dict], set[str], dict | None]:
    """What a person says of the AI's and the keywords' labels of codes that are one (`its`: {kind: the code of the label that has the
    place}; the reviews of those that wait are among `reviews`, each with its "label"), beside their own words (`hand`, as `heard` gives
    them): ({code: the word they agreed with or changed}, the codes they rejected, their last review)."""
    kind = next((k for k in ("model", "p1") if k in its and k in reviews), None)
    stand: dict[str, dict] = {}
    no: set[str] = set()
    last = None
    for k, r in sorted(((k, r) for k in its for r in reviews.get(k, ()) if group_of(r["who"]) == g), key=lambda x: text(x[1]["at"])):
        last = r
        if r["decision"] == "reject":
            stand, no = {x: w for x, w in stand.items() if x not in r["about"]}, no | r["about"]
        else:
            if (had := stand.get(r["of"])) and (had["label"] and r["proposed"].get("merged_from") or k != kind and had["kind"] == kind):
                continue    # (a merge took the same decision along to the label there, or it is the keywords' where the AI gives the code too)
            stand[r["of"]] = {**reviewed(r), "came": r["of"], "about": r["about"], "label": r.get("label"), "kind": k}
            no.discard(r["of"])
    at = its.get(kind or "")
    # (where nobody rejected the AI's label that has the place, having agreed with one that waits changes nothing: it counts as it is)
    if kind == "model" and at not in no and at not in stand and not hand[0] and not any(
            r["decision"] == "reject" and at in r["about"] for r in reviews[kind]):
        stand = {}
    # (their own label of a code stands before their review of the AI's, and "not this code" of it, said later, before it too)
    said, denied, by = hand
    return {x: w for x, w in stand.items() if x not in said and not (x in denied and by and text(by["at"]) > w["at"])}, no, last


def _rejected(reviews: dict[str, list[dict]], g: str, group_of: Callable[[str], str]) -> set[str]:
    """The codes merged of which a person rejected the AI's or the keywords' label."""
    out: set[str] = set()
    for kind in ("model", "p1"):
        got = [r for r in reviews.get(kind, ()) if group_of(r["who"]) == g]
        if got and got[-1]["decision"] == "reject":
            out |= got[-1].get("about") or set()
    return out


def _apart(r: dict, no: set[str]) -> bool:
    """Whether a review agrees with the AI's or the keywords' label of a code merged that the same person's "not this code" (`no`) is not of."""
    return r["decision"] != "reject" and r.get("about") is not None and not r["about"] <= no


def _leaves(r: dict, others: set[str], no: set[str]) -> bool:
    """Whether a review of the AI's or the keywords' label rejects that label alone: it is of the codes it speaks about (`about`; None:
    of all), and not of another one merged with them that somebody chose by hand. `no`: the codes the same person rejected of people's labels."""
    return r["decision"] == "reject" and r.get("about") is not None and not others <= r["about"] | no


def says(cs: dict[str, dict], reviews: dict[str, list[dict]], g: str, group_of: Callable[[str], str], but: set[str] | frozenset = frozenset(),
         held: dict[str, str] | None = None) -> tuple[str, dict] | None:
    """What one person says of the passage and the code, and on which label (arguments as `verdict`'s): their own label, else
    the later of their reviews (`but`: as `word`'s); a label that stood in their copy where they said nothing by name (the word has "copy" then)."""
    on = reviews.get("person", [])
    people = {p for p in [*cs, *(r["who"] for r in on)] if p and group_of(p) == g}
    said = heard(cs, on, people)
    got = _word(said, cs, people, but)
    if got is None or got["says"] and any("more" in cs[p] for p in people if p in cs):
        its = [r for r in on if r["who"] in people]     # (of two codes they can have taken one back)
        copies = [w for p in people if p in cs for came, e in entries(cs[p]).items()
                  if e["how"] == "copy" and came not in {*but, *said[1]} and (w := _left(cs, its, people, p, came, e))]
        last = best(sorted(copies, key=lambda w: (w["last"], w["who"]))) if copies else None
        if last and (got is None or last["came"] != got["came"] and best([last, got]) is last):   # (else the stronger of two codes')
            got = {**last, "copy": True}
    if held:     # (of the AI's labels of codes that are one)
        yes, denied, _last = _on_the_ais(reviews, held, g, group_of, said)
        if yes:
            hand = [{**w, "came": x} for x, w in said[0].items() if x not in but] + [got] * bool(got and got.get("copy"))
            w = best([*hand, *(w for w in yes.values() if not hand or w["came"] not in but)])
            return ("person" if w in hand else w["kind"]), w
        if not any(held[k] in denied for k in held if k in reviews):
            reviews = {"person": on}
    ai = _elsewhere(reviews, g, group_of)
    if ai:
        got = None if got and not got["says"] and (got["alone"] or _apart(ai[1], said[1])) else got
        ai = None if _leaves(ai[1], _others(cs, people), said[1] | (denied if held else _rejected(reviews, g, group_of))) else (ai[0], reviewed(ai[1]))
    both = [x for x in (got and ("person", got), ai) if x]
    if not both:
        return None
    return both[0] if got and got["says"] else max(both, key=lambda x: x[1]["at"])


def voices(cs: dict[str, dict], reviews: dict[str, list[dict]], group_of: Callable[[str], str], its: dict[str, str] | None = None) -> list[dict]:
    """Everybody's word on a passage and a code (`says`), the nameless one's among them (its "who" is empty)."""
    out = []
    for g in sorted(humans(cs, reviews, group_of)):
        # (an agreement with the keywords' label stays one's word when the AI gives the label too)
        w = says(cs, reviews, g, group_of, held=its) or says(cs, {k: rs for k, rs in reviews.items() if k != "model"}, g, group_of, held=its)
        if w:
            out.append(w[1])
    if "" in cs:
        out.append(as_chosen(cs[""]["v"], cs[""]["at"], ""))
    return out


def differ(a: list | None, b: list | None, directional: bool = True) -> bool:
    """Whether two words on a passage and a code disagree: one is "not this code", or both name a relevance, or a direction, and
    not the same. A direction that is not stated disagrees with none."""
    if a is None or b is None:
        return (a is None) != (b is None)
    if a[0] and b[0] and a[0] != b[0]:
        return True
    stated = [x[1] for x in (a, b) if x[1] and x[1] != "not_stated"]
    return directional and len(stated) == 2 and stated[0] != stated[1]


def mixed(words: list[dict], directional: bool = True, mine: Callable[[str], bool] = lambda p: False) -> bool:
    """Whether people chose differently (`voices`). A word of yours (`mine`) never disagrees with the one without a name: that one
    may be yours too."""
    def one_person(a: dict, b: dict) -> bool:
        return any(not x["who"] and y["who"] and mine(y["who"]) for x, y in ((a, b), (b, a)))

    return any(differ(a["says"], b["says"], directional) and not one_person(a, b) for i, a in enumerate(words) for b in words[i + 1:])


def verdict(cs: dict[str, dict], reviews: dict[str, list[dict]], me: str, group_of: Callable[[str], str],
            its: dict[str, str] | None = None) -> tuple[str, dict | None]:
    """Which word counts for a passage and a code of which somebody chose a person's label by name. `reviews`: those of the
    person's label ("person"), of the AI's ("model") and of the keyword pass's ("p1"), in the order they count; a kind the
    passage has no label of is left out. `group_of`: a person's two accounts are one person. `its`: where somebody
    decided on the AI's or the keywords' label of a code that is one with this one and waits, those decisions are among `reviews`
    (`onecode.decided`), and this says of which code the label is that has the place, for each kind.

    Returns (which label, the word): "person", "model" or "p1" with the word that counts on it; "" with None: the passage does
    not have the code; "rest" with None: the person's label says nothing here, and the AI's and the keywords' count as they do
    without it.

    Your word, else the nameless one, else the latest colleague's; then the AI's and the keywords' labels. One person's own
    label stands before their reviews of the AI's or the keywords' label of the same code, as it always did."""
    on, mine = reviews.get("person", []), group_of(me)

    def ids(g: str) -> set[str]:
        return {p for p in [*cs, *(r["who"] for r in on)] if p and group_of(p) == g}

    yours = ids(mine)
    got = heard(cs, on, yours)
    w, other = _word(got, cs, yours), _elsewhere(reviews, mine, group_of)
    yes, denied, other_ = _on_the_ais(reviews, its, mine, group_of, got) if its else ({}, set(), None)
    if yes:      # (what they said of the AI's labels of several codes, beside what they chose themselves)
        n = nameless(cs, on, yours, but=got[1]) if "" in cs else None
        hand = [{**x, "came": came} for came, x in got[0].items()] + [n] * bool(n and n["came"] not in got[0])
        w = best([*hand, *yes.values()])
        if w in yes.values():
            return w["kind"], w
        return "person", w
    if its:
        other = (_elsewhere(reviews, mine, group_of) or ("", None))[0], other_
        other = other if other[1] and any(its[k] in denied for k in its if k in reviews) else None
    if w and w["says"]:
        if "" in cs and (n := nameless(cs, on, yours, but=got[1])) and n["came"] != w["came"] and best([n, w]) is n:
            return "person", n   # (for two codes that are one: the stronger one)
        return "person", w
    if w:   # "not this code": of a colleague's label it is about the passage; of a nameless one (shown first), about that alone
        about = "" not in cs and any(group_of(p) != mine for p in cs)
        return ("rest", None) if not about or (other and (text(other[1]["at"]) > w["at"] or _apart(other[1], got[1]))) else ("", None)
    for voice in ("", *sorted(p for p in yours if p in cs)):
        n = nameless(cs, on, yours, voice, got[1])
        if n:
            return "person", n
    no = got[1]     # (the codes this person rejected here, where others chose another one too)
    if other:       # (the AI's label is as they left it, and says nothing of another code that a colleague chose by hand)
        no = no | (denied if its else _rejected(reviews, mine, group_of))
        if not _leaves(other[1], _others(cs, yours), no):
            return "" if its else "rest", None
        reviews = {"person": on}
    # (who took their own label without a name back said nothing against another's, nor against the AI's: as in their own copy)
    others = [x for g in humans(cs, reviews, group_of) - {mine} if (x := says(cs, reviews, g, group_of, no, its)) and not x[1].get("alone")]
    if its and others and not any(x[1]["says"] for x in others) and any(x[0] != "person" for x in others):
        return "", None
    if not others or not any(cs) and not any(x[1]["says"] for x in others):     # (a label without a name, rejected: the AI's is not)
        return "rest", None
    at = max(x[1]["at"] for x in others)
    kind, w = min((x for x in others if x[1]["at"] == at), key=lambda x: x[1]["who"])
    if kind == "person" and w["says"]:
        agreed = [r for r in reviews.get("p1", []) if group_of(r["who"]) == mine]
        if agreed and agreed[-1]["decision"] in ("accept", "change"):   # (you said it applies, before the AI gave the label too)
            return "p1", reviewed(agreed[-1])
    return (kind, w) if w["says"] else ("", None)
