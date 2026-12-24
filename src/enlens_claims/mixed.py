"""The Mixed label: where people chose differently for one code on one passage, and who chose what.

A label is Mixed when two people's words on it differ (choices.py `voices`, `differ`): one says main topic and another
mentioned, one helps and another hinders, or one chose the label and another rejected it. The AI's own label says nothing here, but
what people said of it does. A label made before names were kept is a voice without a name, "in this copy": it can be your own, so
only a colleague's word makes it Mixed. What counts in this copy is another matter (`profile.effective`), and Mixed changes no count.

One test (`places`) serves the chip, the filter, its number and the exports. It is worked out for a document's codes, a codebook's
page and the exports, never for the grid."""
from __future__ import annotations

import json
from typing import Any, Iterable

from . import choices, frameworks, onecode
from .people import group, grouped, me, names, review_key, via
from .store import Workspace

RELEVANCE = {"main": "main topic", "mentioned": "mentioned"}
DIRECTION = {"helps": "helps", "hinders": "hinders", "mixed": "helps and hinders", "not_stated": "not stated"}
NOBODY: dict = {}
_RANK = {"person": 0, "model": 1}


def _known_others(ws: Workspace, mine: set[str]) -> bool:
    return any(r[0] not in mine for r in ws.query("SELECT person_id FROM people"))


def _person_rows(ws: Workspace, framework: str, doc_ids: Iterable[str] | None) -> list[dict]:
    where, args = "", []
    if doc_ids:
        where, args = " AND l.doc_id IN (SELECT value FROM json_each(?))", [json.dumps(list(doc_ids))]
    return [dict(r) for r in ws.query(
        "SELECT l.label_id, l.passage_id, l.code, l.relevance, l.direction, l.quote, l.start, l.end, l.created_at, l.merged_from "
        "FROM labels l JOIN passages p ON p.passage_id=l.passage_id WHERE l.framework=? AND l.source='person' AND "
        "p.section='body'" + where, [framework, *args])]


def _what(stored: str) -> str:
    """What a stored choice says, as its text has it (choices.py `dumps`)."""
    return stored.partition('"v":')[2].partition("]")[0]


def _as_stored(r: dict) -> str:
    """The same (`_what`) of the relevance and direction of a row or of what a review had before it."""
    return json.dumps([r.get("relevance"), r.get("direction")], separators=(",", ":"), ensure_ascii=False, default=str).partition("]")[0]


def _all_agree(row: dict | None, held: dict[str, str], on: dict[str, list[dict]]) -> bool:
    """Whether everybody says the same on a place at first sight: each review agrees with the label as its choices have it. By far the
    most, and nothing more of them is worked out (`choices.voices` would say the same of each)."""
    one = {_what(v) for v in held.values()}
    if row:
        one.add(_as_stored(row))
    for rs in on.values():
        for x in rs:
            if x["decision"] != "accept" or x["corrected"]:
                return False
            one.add(x["stored"])
    return len(one) == 1


class Read:
    """What a page or a file reads once for everything it works out about who chose what: the reviews (`profile._reviews`), the
    people's labels and their choices as they are stored. Made for one answer and let go with it."""

    def __init__(self, ws: Workspace, framework: str, doc_ids: Iterable[str] | None = None):
        from .profile import _reviews

        self.reviews = _reviews(ws, [r[0] for r in ws.query("SELECT label_id FROM labels WHERE framework=? AND doc_id IN (SELECT "
                                                            "value FROM json_each(?))", (framework, json.dumps(list(doc_ids))))]
                                if doc_ids else None)
        self.rows = {(r["passage_id"], r["code"]): r for r in _person_rows(ws, framework, doc_ids)}
        self.stored = choices.raw(ws._conn(), framework, [r["label_id"] for r in self.rows.values()] if doc_ids else None) \
            if self.rows else {}
        try:
            self.one = onecode.one_of(frameworks.get(framework, ws))
        except ValueError:
            self.one = None
        self.places = onecode.gather(ws._conn(), self.one, framework, self.reviews, self.stored,
                                     " AND l.doc_id IN (SELECT value FROM json_each(?))" if doc_ids else "",
                                     [json.dumps(list(doc_ids))] if doc_ids else []) if self.one and self.rows else {}


def places(ws: Workspace, framework: str, doc_ids: list[str] | None = None, read: Read | None = None
           ) -> dict[tuple[str, str], list[dict]]:
    """{(passage, code): everybody's words (`choices.voices`)} of the labels that are Mixed. `read`: of the same documents."""
    from .profile import _proposed

    cx, mine, of = ws._conn(), me(), grouped(ws._conn())
    read = read or Read(ws, framework, doc_ids)
    reviews, rows, stored = read.reviews, read.rows, read.stored
    if not reviews and not stored:
        return {}
    fw = frameworks.get(framework, ws)
    said: dict[tuple[str, str], dict[str, list[dict]]] = {}
    seen: dict[tuple, dict] = {}
    where, args = "", []
    if doc_ids:
        where, args = " AND l.doc_id IN (SELECT value FROM json_each(?))", [json.dumps(list(doc_ids))]
    merged = {c: read.one.keys(c) for c in read.one.merged} if read.one else {}
    has: dict[tuple[str, str], dict[str, str]] = {}
    since = {c: read.one.since(c) for c in merged}
    for r in ws.query("SELECT l.label_id, l.passage_id, l.code, l.source, l.merged_from FROM json_each(?) j CROSS JOIN labels l ON "
                      "l.label_id=j.value CROSS JOIN passages p ON p.passage_id=l.passage_id WHERE l.framework=? AND p.section='body'" + where,
                      [json.dumps(list(reviews)), framework, *args]) if reviews else ():
        kind = r["source"] if r["source"] in ("person", "model") else "p1"
        came = r["merged_from"] if kind != "person" and r["code"] in merged else None
        its = []
        if kind != "person" and r["code"] in merged:     # (of which of the codes that are one it is)
            has.setdefault((r["passage_id"], r["code"]), {})[kind] = came or ""
        for x in reviews[r["label_id"]]:   # (thousands of reviews say the same few things: each is read once)
            at = choices.text(x["at"]) if kind != "person" and r["code"] in merged and '"about"' not in (x["proposed"] or "") else ""
            if (say := (kind, r["code"], came, x["proposed"], at)) not in seen:
                seen[say] = {"proposed": (p := _proposed(x)), "stored": _as_stored(p), **(
                    choices.about_codes(p, read.one.keys(r["code"]) if read.one else None) if kind == "person" else
                    onecode.about_label(p, merged[r["code"]], came, at, since[r["code"]]) if r["code"] in merged else {})}
            its.append({**x, **seen[say]})
        said.setdefault((r["passage_id"], r["code"]), {})[kind] = its
    waits = onecode.decided(cx, read.one, framework, where, args) if merged else {}
    has.update({k: d.its for k, d in waits.items()})
    for k, d in waits.items():
        said[k] = d.among(said.get(k, NOBODY), mine, of)
    taken = choices.taken_from(cx, mine)
    out = {}
    for k in {**rows, **said}:
        row, on = rows.get(k), said.get(k, NOBODY)
        if k[1] not in fw.codes:
            continue
        if row and (at := read.places.get(row["label_id"])):   # (labels of codes that are one now)
            words = choices.voices(at.choices, {**on, **({"person": at.reviews} if at.reviews else {})}, of, has.get(k))
            if choices.mixed(words, fw.directional, lambda p: of(p) == of(mine)):
                out[k] = words
            continue
        held = stored.get(row["label_id"], NOBODY) if row else NOBODY
        if not on and (not held or len({_what(v) for v in held.values()}) == 1 and choices.names(held, row["created_at"])):
            continue   # (nobody but the label's own voice, or everybody says the same)
        if on and k not in waits and _all_agree(row, held, on):
            continue
        cs = choices.with_row(choices.cleaned(held), row, mine, taken(row)) if row else {}
        words = choices.voices(cs, on, of, has.get(k))
        if choices.mixed(words, fw.directional, lambda p: of(p) == of(mine)):
            out[k] = words
    return out


def told(ws: Workspace, framework: str, doc_ids: list[str] | None = None) -> tuple[list[dict], dict, "Teller"]:
    """What a page or a file of labels shows, worked out together: the labels that count (`profile.effective`), the Mixed ones
    (`places`) and who says so."""
    from .profile import effective

    read = Read(ws, framework, doc_ids)
    return effective(ws, framework, doc_ids=doc_ids, said=read), places(ws, framework, doc_ids, read), Teller(ws, framework, read)


def counting(words: list[dict], mine: str, of) -> dict:
    """Whose word counts here, of the words on a place: yours, else the nameless one, else the latest colleague's."""
    yours = [w for w in words if w["who"] and of(w["who"]) == of(mine)]
    if yours:
        return yours[0]
    at = max(w["at"] for w in words)
    return next((w for w in words if not w["who"]), None) or min((w for w in words if w["at"] == at), key=lambda w: w["who"])


class Teller:
    """Says who chose what in names: "you", a colleague's name, or whose copy a label without a name stood in; and through whose
    file a colleague's word came, until their own file brings it."""

    def __init__(self, ws: Workspace, framework: str, read: Read | None = None):
        self.ws, self.framework, self.read, cx = ws, framework, read, ws._conn()
        self.me, self.of, self.name, self._via = me(), grouped(cx), names(ws), via(cx)
        self._places: dict[str, onecode.Place] = read.places if read else {}
        self.alone = not _known_others(ws, group(cx, self.me))

    def mine(self, who: str) -> bool:
        return bool(who) and self.of(who) == self.of(self.me)

    def person(self, who: str, copy: bool = False) -> dict:
        """{"id", "me", "name", "copy"}: `copy`: the label stood in that person's copy and names nobody. A label without a name in a
        project nobody else has worked on is yours."""
        yours = self.mine(who) or not who and self.alone
        return {"id": who or None, "me": yours, "name": "you" if yours else self.name.get(who, "a colleague") if who else None,
                "copy": copy or not who and not self.alone}

    def through(self, kind: str, key: str) -> str | None:
        p = self._via.get((kind, key))
        return self.name.get(p, "a colleague") if p else None

    def voices(self, words: list[dict], label_id: str | None) -> list[dict]:
        """The words on a Mixed label as the page shows them: yours first, then by name, the one without a name last."""
        out = []
        for w in words:
            p = self.person(w["who"], bool(w.get("copy")))
            if p["me"] or not w["who"]:
                by = None
            elif w.get("row"):
                by = self.through("review", review_key({**dict(w["row"]), "item_kind": "label"}))
            else:
                at = self._places.get(label_id or "")
                by = next((x for r in (at.labels if at else [{"label_id": label_id or ""}])
                           if (x := self.through("choice", choices.key(self.framework, r["label_id"], w["who"])))), None)
            out.append({**p, "relevance": w["says"][0] if w["says"] else None, "direction": w["says"][1] if w["says"] else None,
                        "rejected": w["says"] is None, "via": by})
        return sorted(out, key=lambda v: (not v["me"], v["name"] is None, (v["name"] or "").lower()))

    def added(self, labs: list[dict]) -> None:
        """Give each person's label among `labs` (`profile.effective`) "added_by" (`person`), whose choice it is that is shown, and
        "chosen_by", whose word it is that counts: another's where somebody agreed with a choice that has changed since."""
        own = [r for r in labs if r["source"] == "person"]
        if not own:
            return
        cx = self.ws._conn()
        stored = self.read.stored if self.read else choices.raw(cx, self.framework, [r["label_id"] for r in own])
        if not self.read and self.framework:
            try:
                self._places = onecode.gather(cx, onecode.one_of(frameworks.get(self.framework, self.ws)), self.framework, where=(
                    " AND l.passage_id IN (SELECT value FROM json_each(?))"), args=[json.dumps(sorted({r["passage_id"] for r in own}))])
            except ValueError:
                pass
        taken, yours, named = choices.taken_from(cx, self.me), group(cx, self.me), {}
        for r in own:
            at, held = self._places.get(r["label_id"]), stored.get(r["label_id"]) or {}
            if not at and not r.get("said_by") and (who := choices.named(held, r["created_at"], yours)):   # (by far the most)
                r["added_by"] = r["chosen_by"] = named.get(who) or named.setdefault(who, self.person(who))
                continue
            cs = at.choices if at else choices.cleaned(held)
            if r.get("said_by") is not None and not r.get("decision"):
                who = r["said_by"]
            else:
                who = next((p for p, c in sorted(cs.items(), key=lambda x: not self.mine(x[0])) if c["at"] == r["created_at"]), None)
                if who is None:   # (nobody chose it by name, or an older ENLENS wrote it: a newer word of yours, if you had chosen)
                    who = self.me if self.me in cs and cs[self.me]["how"] == "own" else taken(r) or ""
                    cs = cs if who in cs else {who: {"how": "copy"}}
            r["added_by"] = r["chosen_by"] = self.person(who, bool(who) and cs.get(who, {}).get("how") == "copy")
            if r.get("said_by") and r.get("decision") and who in cs and cs[who].get("v") not in (None, [r["relevance"], r["direction"]]):
                r["chosen_by"] = self.person(r["said_by"])


def who_text(p: dict) -> str:
    """A person of `Teller.person` in words: "you", "Ben", "in Ben's copy", "in this copy"."""
    return p["name"] if not p["copy"] else f"in {p['name']}'s copy" if p["name"] else "in this copy"


def words(v: dict, directional: bool = True) -> str:
    """What one voice says: "mentioned, hinders", or "not this code"."""
    if v["rejected"]:
        return "not this code"
    said = [RELEVANCE.get(v["relevance"] or "", "")]
    if directional and v["direction"] and v["direction"] != "not_stated":
        said.append(DIRECTION.get(v["direction"], v["direction"]))
    return ", ".join(x for x in said if x) or "agrees with the label"


def colleagues(said: list[dict], directional: bool = True) -> str:
    """The exports' column: what everybody but you chose, "Ben: mentioned; Carol: not this code"."""
    return "; ".join(f"{who_text(v)}: {words(v, directional)}" for v in said if not v["me"])


def rejected_here(ws: Workspace, framework: str, found: dict[tuple[str, str], list[dict]], labs: list[dict]) -> list[dict]:
    """The Mixed labels that do not count in this copy (you, or the latest colleague, rejected them), as rows like
    `profile.effective`'s: a person's label where there is one, else the AI's, else the keyword pass's."""
    counted = {(r["passage_id"], r["code"]) for r in labs}
    lack = {k for k in found if k not in counted}
    if not lack:
        return []
    best: dict[tuple[str, str], dict] = {}
    for r in ws.query("SELECT l.*, p.seq, p.start AS pstart FROM labels l JOIN passages p ON p.passage_id=l.passage_id WHERE "
                      "l.framework=? AND l.passage_id IN (SELECT value FROM json_each(?))",
                      (framework, json.dumps(sorted({k[0] for k in lack})))):
        k = (r["passage_id"], r["code"])
        if k in lack and (k not in best or _RANK.get(r["source"], 2) < _RANK.get(best[k]["source"], 2)):
            best[k] = dict(r)
    of, mine = grouped(ws._conn()), me()
    for k, r in best.items():
        w = counting(found[k], mine, of)
        r.update(decision=w["decision"], person_note=w["note"], decided_by=w["who"] if w["decision"] else None, counts=False)
    return list(best.values())


def listing(ws: Workspace, framework: str) -> dict[str, Any]:
    """The Mixed labels of a whole codebook, for its page: {"count", "items": [...]}, in the codebook's order of codes."""
    from .claimcheck import locate
    from .profile import effective

    read = Read(ws, framework)
    found = places(ws, framework, read=read)
    if not found:
        return {"count": 0, "items": []}
    fw, teller = frameworks.get(framework, ws), Teller(ws, framework, read)
    ids = sorted({k[0] for k in found})
    labs = [r for i in range(0, len(ids), 500) for r in effective(ws, framework, passage_ids=ids[i:i + 500], said=read)
            if (r["passage_id"], r["code"]) in found]
    labs += rejected_here(ws, framework, found, labs)
    where = locate(ws, [(r["label_id"], r["passage_id"], r["start"]) for r in labs])
    titles = {r["doc_id"]: r["title"] or "" for r in ws.query("SELECT doc_id, title FROM documents")}
    text = {r["passage_id"]: r["text"] for r in ws.query("SELECT passage_id, text FROM passages WHERE passage_id IN (SELECT value "
                                                         "FROM json_each(?))", (json.dumps(ids),))}
    own = {k: r["label_id"] for k, r in read.rows.items()}
    order = {c.code: i for i, c in enumerate(fw.sorted_codes())}
    items = [{"label_id": r["label_id"], "code": r["code"], "doc_id": r["doc_id"], "title": titles.get(r["doc_id"], ""),
              "location": (where.get(r["label_id"]) or {}).get("location") or "", "quote": r["quote"],
              "text": None if r["quote"] else " ".join((text.get(r["passage_id"]) or "").split())[:200],
              "counts": r.get("counts", True),
              "mixed": teller.voices(found[r["passage_id"], r["code"]], own.get((r["passage_id"], r["code"])))}
             for r in sorted(labs, key=lambda r: (order.get(r["code"], 10 ** 6), titles.get(r["doc_id"], "").lower(), r["seq"]))]
    return {"count": len(items), "items": items, "directional": fw.directional}
