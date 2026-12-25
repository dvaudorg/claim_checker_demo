"""Codes that are one by a merge, and what people said of them.

A merge changes no word (choices.py): it says where words are counted. Where a passage has a label of the code merged away and one of the
code it went into, both stay as they are. The first waits under a name of its own, and what was said on either counts for the code that
is left: it is put together when it is read (`gather`). So every word stands once, at the code it was given to, and undoing the merge
finds it there. Where the passage has no label of the code that is left, the label goes there, and each choice says which code it was made
for (`choices.entries`), each review which codes it speaks about (`choices.about_codes`)."""
from __future__ import annotations

import json
from typing import Any, Callable, Iterable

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
        self.when = {name_: str(gone[u].get("at") or "") for u, name_ in codebooks._wait_under(meta, gone).items()} if self.waits else {}   # (merged then)
        self._gone = gone

    def since(self, code: str) -> dict[str, str]:
        """{code, as `choices.entries` calls it on a label of `code`: since when it is one with that code}."""
        out = {"": ""}
        for u, came in self.merged.get(code, {}).items():
            at, x = "", u
            while x in self._gone and x != self.of.get(code):     # (merged into another that was merged on later)
                at, x = max(at, str(self._gone[x].get("at") or "")), str(self._gone[x]["merged_into_uid"])
            out[came] = at
        return out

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
    out, by_code, since = {}, {}, {}
    for lid, row in left.items():
        labels = [row, *beside[lid]]
        cs: dict[str, dict] = {}
        said: list[dict] = []
        met = set()   # (a file can bring a label that waits in its copy and stands here with this one already: a word counts once)
        if (keys := by_code.get(row["code"])) is None:
            keys = by_code[row["code"]] = one.keys(row["code"])
            since[row["code"]] = one.since(row["code"])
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
                    if about["about"] is None and "about" not in x["proposed"] and here == {mark} and (
                            more := joined(mark, choices.text(x["at"]), since[row["code"]])):     # (an older ENLENS: of the merged label)
                        about = {"of": mark, "about": here | more}
                    word = x["who"], x["at"], x["decision"], mark if about["of"] is None else about["of"]
                    if word in met:
                        continue
                    met.add(word)
                    said.append({**x, **(about if about["about"] is not None else {"of": mark if here == {mark} else None, "about": here})})
        cs = {p: _of_all(c, since[row["code"]]) for p, c in choices.settled(cs).items()}
        said.sort(key=lambda x: (of(x["who"]) == of(mine), choices.text(x["at"])))
        who = choices.showing(cs, said, yours, of)
        out[lid] = Place(_showing(cx, framework, row, cs[who], who, labels), cs, said, labels)
    return out


def _of_all(c: dict, since: dict[str, str]) -> dict:
    """A person's choices, where one without a name was made (with an older ENLENS) when its code was one with others: it stands for those."""
    if "more" not in c or c["how"] != "copy" and not any(x[4] == "copy" for x in c["more"]):
        return c
    its, found = choices.entries(c), False
    for x, e in its.items():
        if e["how"] == "copy" and "over" not in e and x in since and e["at"] > since[x] and (over := sorted(
                y for y in joined(x, e["at"], since) if y != x and y in its and its[y]["at"] < e["at"])):
            e["over"], found = over, True
    return choices.together(its) if found else c


def about_label(proposed: dict, keys: dict[str, str], came: str | None, at: str = "", since: dict[str, str] | None = None) -> dict:
    """What a review of the AI's or the keywords' label says of the codes it speaks about (`choices.about_codes`). One that does not say it
    speaks about the code of the label: that of a merged code (`came`, its `merged_from`), or of the code left. One that an older ENLENS made
    (`at`) when others were one with that code already (`since`, `One.since`) speaks about those too: it was made of the merged label."""
    if len(keys) < 2:
        return {"of": None, "about": None}
    got = choices.about_codes(proposed, keys)
    if got["about"] is not None:
        return got
    of = proposed.get("merged_from") or came or ""
    return {"of": of, "about": {of} | (joined(of, at, since) if since and "about" not in proposed and not proposed.get("merged_from") else set())}


def joined(of: str, at: str, since: dict[str, str]) -> set[str]:
    """The codes that were one with the code `of` at that time."""
    return {x for x, t in since.items() if at > max(t, since.get(of, ""))} if of in since else set()


def decided(cx, one: One, framework: str, where: str = "", args: Iterable[Any] = ()) -> dict[str, tuple[str, str]]:
    """{label: (passage, the code left)} of the AI's and the keywords' labels that wait, where somebody decided on them. `where`: which labels (of
    the table `l`)."""
    if not one.waits:
        return {}
    names = sorted(one.waits)
    by = "+l.code" if "l.passage_id" in where else "l.code"
    return {r[0]: (r[1], one.waits[r[2]][1]) for r in cx.execute(
        f"SELECT l.label_id, l.passage_id, l.code FROM labels l WHERE l.framework=? AND {by} IN ({','.join('?' * len(names))}){where} AND "
        "l.source<>'person' AND EXISTS (SELECT 1 FROM reviews r WHERE r.item_kind='label' AND r.item_id=l.label_id)", [framework, *names, *args])}


def ais(cx, one: One, framework: str, places: Iterable[tuple[str, str]], cols: str = "l.label_id, l.passage_id, l.code, l.source, l.superseded_at"
        ) -> dict[tuple[str, str], list[dict]]:
    """{(passage, code): the AI's and the keywords' labels there of that code and of those that are one with it}, for these places: rows of `cols`
    (of the tables `l` and `p`), with "came", the code of each as `choices.entries` has it, and "under", the name it waits under ("": it has the place)."""
    out: dict[tuple[str, str], list[dict]] = {k: [] for k in places}
    if not out:
        return out
    cur = cx.execute(f"SELECT {cols}, l.merged_from AS its FROM labels l JOIN passages p ON p.passage_id=l.passage_id WHERE l.framework=? AND "
                     "l.source<>'person' AND l.passage_id IN (SELECT value FROM json_each(?)) AND +l.code IN (SELECT value FROM json_each(?))",
                     (framework, json.dumps(sorted({k[0] for k in out})), json.dumps([*one.waits, *{k[1] for k in out}])))
    names = [d[0] for d in cur.description]
    for row in cur:
        r = dict(zip(names, row))
        its, under = r.pop("its"), r["code"] if r["code"] in one.waits else ""
        came, r["code"] = one.waits[under] if under else ("", r["code"])
        came = its or came      # (one that a merge had brought to the code it waits under is of the code it came from)
        if (k := (r["passage_id"], r["code"])) in out:
            out[k].append({**r, "came": came, "under": under})
    return out


def kind_of(r: dict) -> str:
    return r["source"] if r["source"] in KINDS else "p1"


def of_ais(one: One, code: str, labels: list[dict], reviews: dict[str, list[dict]]) -> tuple[dict[str, list[dict]], dict[str, set[str]]]:
    """Of the labels of one place (`ais`): ({kind: their `reviews`, each with the codes it speaks about and its "label" where that waits}, {a
    code: the kinds of label it has})."""
    from .profile import _proposed

    said: dict[str, list[dict]] = {}
    has: dict[str, set[str]] = {}
    for r in labels:
        has.setdefault(r["came"], set()).update({kind := kind_of(r)} | ({STANDS} if kind == "model" and not r["superseded_at"] else set()))
        if on := reviews.get(r["label_id"]):
            keys, since = one.keys(code), one.since(code)
            said.setdefault(kind, []).extend({**x, "proposed": (p := _proposed(x)), **about_label(p, keys, r["came"], choices.text(x["at"]), since), **(
                {"label": r["label_id"]} if r["under"] else {})} for x in on)
    return said, has


KINDS = ("person", "model", "p1")       # whose label it is that something is said of: a person's, the AI's, the keywords'
STANDS = "stands"       # (among the kinds of label a code has: the AI's latest reading gives it)


class _Said:
    """What one person says of a passage and of codes that are one: `words`, those that stand, of their choices, their agreements and the
    label without a name (`choices.word`, each with "came", its code, and "kind", whose label it is on); `no`, {a code they said "not this
    code" of: when}; `denied`, {(a code, "model" or "p1"): when} of the AI's and the keywords' labels; `by`, the review that said it last."""

    __slots__ = ("words", "no", "denied", "by")

    def __init__(self, cs: dict[str, dict], reviews: dict[str, list[dict]], people: set[str], voices: list[str], ais: dict[str, set[str]], on: list[dict]):
        """`people`: their ids; `voices`: whose labels without a name are theirs; `on`: the reviews that can speak of those (`choices.against`); `ais`: {a code: the kinds of label it has of the AI's and the keywords'}."""
        events: list[tuple] = []
        for p in people & cs.keys():
            for came, c in choices.entries(cs[p]).items():
                if c["how"] == "own":
                    events += [(t, 1, p, came, None, "person") for t in c.get("was", ())] + [(c["at"], 1, p, came, c, "person")]
        events += [(choices.text(r["at"]), 0, r["who"], None, r, kind) for kind in KINDS for r in reviews.get(kind, ()) if r["who"] in people]
        events.sort(key=lambda e: e[2], reverse=True)       # (at a tie the first by their id stands)
        events.sort(key=lambda e: e[:2])
        hand: dict[str, dict] = {}          # {a code: their word on a person's label of it}
        yes: dict[str, dict] = {}           # {a code: their word on the AI's or the keywords'}: their own stands before it
        low: dict[str, dict] = {}           # {a code: their word on the keywords', which the AI's label of that code stands before}
        no: dict[str, str] = {}
        denied: dict[str, str] = {}
        no_ai: dict[str, dict[str, str]] = {}          # ("not this code" of the AI's label itself, or the keywords')
        chosen: set[str] = set()
        every = {came for c in cs.values() for came in choices.entries(c)} or {""}
        own_only = bool(cs) and all(p in people and c["how"] == "own" for p, c in cs.items())
        self.by = None
        # (a merge took such a decision along to the label there: it was said once, when it was said of the label that waits)
        first = {(x["who"], x["of"], x["decision"]) for kind in KINDS[1:] for x in reviews.get(kind, ()) if x.get("label") and not x["proposed"].get("merged_from")}

        def over(codes: Iterable[str], *of: dict) -> None:
            for y in codes:
                for some in of:
                    some.pop(y, None)

        for at, is_choice, who, came, x, kind in events:
            if is_choice:       # (what they said of the AI's label of the code itself is there again when they take the choice back)
                about = {came, *(x.get("over", ()) if x else ())}
                over(about - {came}, hand, yes, low, no, denied, no_ai)
                over((came,), hand, no, denied)
                over([y for some in (hand, yes, low) for y, w in some.items() if y != came and w["at"] in about], hand, yes, low)
                chosen.add(came)
                if x:
                    hand[came] = {**choices.as_chosen(x["v"], at, who, x.get("over", ())), "came": came, "kind": "person", "about": about}
                continue
            about = every if x.get("about") is None else x["about"]
            if x["decision"] != "reject":       # (said of the merged label it is their word for all that is one)
                mine = {"person": hand, "model": yes, "p1": low}[kind]
                of = x["of"] if x.get("of") is not None else next(reversed(mine), "")
                had = mine.get(of)
                if kind != "person" and x["proposed"].get("merged_from") and (had and had.get("label") or (who, of, x["decision"]) in first):
                    continue    # (a merge took the same decision along to the label there)
                over(about - {of} if x.get("about") is not None else (), hand, yes, low, no, denied, no_ai)
                over((of,), mine, no, denied)
                if kind != "person":
                    no_ai.get(of, {}).pop(kind, None)
                word = choices.reviewed(x, None if x["proposed"] else had and had["says"])
                mine[of] = {**word, "of": had["of"] if had and kind == "person" else None, "came": of, "kind": kind, "about": about, "label": x.get("label")}
            elif kind == "person":
                # one's own choices are taken back; where one had none it is "not this code", and also where the label showed what was given
                # for several codes (one's own label without a name, taken away, says nothing of anybody else's)
                all_ = x.get("all") and len(about) > 1
                if all_ or not chosen & about and not own_only and not choices._its_own(cs, {*people, *voices}, x):
                    self.by = x
                    over(about, yes, low)
                    no.update(dict.fromkeys(about, at))
                    # (of a label without a name it is about that alone, and the AI's stands)
                    denied.update({y: at for y in about if all_ or y not in choices.entries(cs.get(""))})
                over(about, hand)
                chosen -= about
            else:
                of_it = {y for y in about if kind == "model" or "model" not in ais.get(y, ())}      # (the keywords' label is not the AI's)
                over(about, *((yes, low) if x.get("all") and len(about) > 1 else (yes,) if kind == "model" else (low,)))
                for y in about:     # (where the AI is asked again its label can stand beside the keywords': each is rejected by itself)
                    no_ai[y] = {**no_ai.get(y, {}), **dict.fromkeys(KINDS[1:] if x.get("all") and len(about) > 1 else (kind,), at)}
                self.by = x if of_it else self.by
        for p in voices:        # (a label without a name is as one of their own, until they choose the code by name)
            for came, e in choices.entries(cs.get(p)).items():
                if e["how"] == "copy" and came not in no and came not in hand and (w := choices._left(cs, on, people, p, came, e)):
                    hand[came] = {**w, "kind": "person", **({"copy": True} if p else {})}
        self.denied = {(y, kind): at for y in denied.keys() | no_ai.keys() if y not in hand for kind in KINDS[1:]
                       if (at := max(denied.get(y, ""), no_ai.get(y, {}).get(kind, "")))}
        self.no = {y: at for y in no.keys() | no_ai.keys() if y not in hand and y not in low and (at := max([no.get(y, ""), *(
            at for kind, at in no_ai.get(y, {}).items() if kind == "model" or "model" not in ais.get(y, ()))]))}
        self.words = [*hand.values(), *(w for y, w in {**low, **yes}.items() if y not in hand)]

    def word(self, gone: Callable[[dict], bool] = lambda w: False) -> dict | None:
        left = [w for w in self.words if not gone(w)]
        return choices.best(left) if left else None


def _everybody(cs: dict[str, dict], reviews: dict[str, list[dict]], group_of: Callable[[str], str], ais: dict[str, set[str]], me: str,
               named: bool = False) -> dict[str, _Said]:
    """{a person: `_Said`}, in the copy of `me`, whose the label without a name is taken to be (`named`: but it is nobody's word)."""
    people: dict[str, set[str]] = {group_of(me): {me}}
    for p in [*cs, *(r["who"] for rs in reviews.values() for r in rs)]:
        if p:
            people.setdefault(group_of(p), set()).add(p)
    on = reviews.get("person", [])
    out = {g: _Said(cs, reviews, ids, [""] * (g == group_of(me)) + sorted(ids), ais, choices.against(cs, on, ids, me, group_of)) for g, ids in people.items()}
    if named and "" in cs:
        out[group_of(me)].words = [w for w in out[group_of(me)].words if w["who"]]
    return out


def counted(cs: dict[str, dict], reviews: dict[str, list[dict]], me: str, group_of: Callable[[str], str], ais: dict[str, set[str]]) -> tuple[dict | None, set[tuple[str, str]]]:
    """Whose word counts for a passage and codes that are one: (the word, "kind" says of whose label it is; None: nobody's, then the AI's and the
    keywords' labels count, but not these, {(a code, whose label: "model" or "p1")}, which were rejected). Your word, else the latest colleague's, of the codes you did not
    say "not this code" of. Rejecting one code never takes away what was given for another."""
    all_ = _everybody(cs, reviews, group_of, ais, me)
    mine = all_.pop(group_of(me))
    if (w := mine.word()) and w["kind"] != "p1":
        return w, set()

    def last(which: str) -> dict:
        out: dict = {}
        for s in all_.values():
            for x, at in (((w["came"], w.get("last", w["at"])) for w in s.words if which == "words" or w["kind"] != "p1") if "words" in which else getattr(s, which).items()):
                out[x] = max(at, out.get(x, ""))
        return out

    yes, of_ai, no, denied = last("words"), last("words but of p1"), last("no"), last("denied")
    gone = {x for x, at in no.items() if at > yes.get(x, "")} | mine.no.keys()
    gone_ais = {x for x, at in denied.items() if at > (of_ai if x[1] == "model" else yes).get(x[0], "")} | mine.denied.keys()
    # (who said no after somebody had chosen the code by hand said it of the passage: neither the AI's nor the keywords' label counts then)
    gone_ais |= {(w["came"], kind) for s in all_.values() for w in s.words if w["kind"] == "person" and w["came"] in gone - mine.no.keys() for kind in KINDS[1:]}
    # (the AI's label of a code stands before what anybody said of the keywords' label of it, unless it was rejected)
    ai = {y for y, kinds in ais.items() if STANDS in kinds} | {w["came"] for s in (mine, *all_.values()) for w in s.words if w["kind"] == "model"}
    ai -= {y for y, kind in gone_ais if kind == "model"}
    if w := mine.word(lambda w: w["kind"] == "p1" and w["came"] in ai):
        return w, set()
    left = [w for s in all_.values() if (w := s.word(lambda w: w["came"] in gone if w["kind"] == "person" else (
        (w["came"], w["kind"]) in gone_ais or w["kind"] == "p1" and w["came"] in ai)))]
    if left:
        at = max(w["at"] for w in left)
        return min((w for w in left if w["at"] == at), key=lambda w: w["who"]), set()
    return None, gone_ais


def voices(cs: dict[str, dict], reviews: dict[str, list[dict]], group_of: Callable[[str], str], ais: dict[str, set[str]], me: str) -> list[dict]:
    """Everybody's word on a passage and codes that are one in the copy of `me`, as `choices.voices` for one code. "Not this code" is one where it is of all the
    codes that others chose, or agreed with."""
    all_, out = _everybody(cs, reviews, group_of, ais, me, named=True), []
    copied = {x for x, e in choices.entries(cs.get("")).items() if e["how"] == "copy"}
    for g, s in sorted(all_.items()):
        if w := s.word():
            out.append(w)
        elif s.by and not ({w["came"] for h, o in all_.items() if h != g for w in o.words} | copied) - s.no.keys():
            out.append(choices.reviewed(s.by))
    return out + choices.unnamed(cs, reviews, group_of, me)


def reviews_of(cx, lid: str, me: str, keys: dict[str, str] | None = None) -> list[dict]:
    """The reviews of a label as `choices.word` reads them. `keys`: which code each id is on this label (onecode.py)."""
    return [{"decision": r[0], "who": r[1] or me, "at": r[2], "proposed": None, "corrected": None, "note": None, **choices.about_codes(r[3], keys)}
            for r in cx.execute("SELECT decision, person_id, decided_at, proposed FROM reviews WHERE item_kind='label' AND item_id=? "
                                "ORDER BY decided_at, review_id", (lid,))]


def beside(cx, one: One, framework: str, passage_id: str, code: str, everybodys: bool = False) -> list[str]:
    """The people's labels of a passage that wait and count for `code` (`gather`); `everybodys`: the AI's and the keywords' too."""
    names = [w for w, (_mark, into) in one.waits.items() if into == code]
    whose = "" if everybodys else " AND source='person'"
    return [r[0] for r in cx.execute(f"SELECT label_id FROM labels WHERE framework=? AND passage_id=?{whose} AND +code "
                                     "IN (SELECT value FROM json_each(?)) ORDER BY label_id", (framework, passage_id, json.dumps(names)))] if names else []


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
