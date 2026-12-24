"""Random programs of three people who choose, change, remove and bring back labels while the codebook's codes are renamed, swapped,
merged, given back, removed and brought back, one change after another or several at the same time. Every word (a choice) has its own
time, note and quote, and the program follows each by its code's own id: it stands once, beside its own note, under its own code or
the one that code was merged into; one's own counts in one's own copy, and what is Mixed is the same in every copy. Of one person's
words for codes that are one the stronger counts, but one said while they were one stands for the others. Left out: the same
code merged away or removed under two names, or two codes under one name, by people who had not seen each other's change (which of
them a waiting label was made for goes by that name). Fixed cases are in test_hunt3_merged_words.py."""
from __future__ import annotations

import collections
import datetime as dt
import os
import random
import uuid

import pytest
from test_hunt1_merge import abc  # noqa: F401  (fixture)
from test_hunt3_renames import _answer, _book, _change, _code, _offered, _passages

from enlens_claims import choices, codebooks, mixed, onecode, profile, sharing

LONG = os.environ.get("ENLENS_LONG_RANDOM") == "1"
SEEDS = int(os.environ.get("ENLENS_WORDS_SEEDS") or (100 if LONG else 8 if os.environ.get("CI") else 2))   # of each kind
FIRST = int(os.environ.get("ENLENS_WORDS_FIRST") or 0)
STEPS = 22
NAMES = ("K1", "K2", "K3", "K4", "K5")
KINDS = {"in turns": 10000, "at the same time": 20000}   # (whether a codebook is changed only in a copy that has its last version)
# programs that once went wrong
FOUND = (11254, 17006, 18027, 20079, 20185, 21056, 21065, 21100, 21247, 25010, 25257, 27050, 27153, 27276, 28126, 28145, 29285,
         35234)
START = dt.datetime(2026, 3, 1, tzinfo=dt.timezone.utc)


class Team:
    def __init__(self, people, seed: int, kind: str, mp):
        self.people, self.rnd, self.kind, self.log = people, random.Random(seed), kind, []
        self.n = self.off = 0
        for mod, name in ((profile, "now"), (codebooks, "now"), (sharing, "_at")):
            mp.setattr(mod, name, self.now)
        ids = random.Random(seed * 7 + 1)      # (whose id comes first settles ties)
        mp.setattr(uuid, "uuid4", lambda: uuid.UUID(int=ids.getrandbits(128), version=4))
        _book(people[0], *people[1:], codes=NAMES[:3])
        self.offs = {p.name: self.rnd.choice((0, 0, 0, -40, 25)) for p in people}
        self.pages = _passages(people[0])[:2]
        self.who = {p.id: p.name for p in people}
        self.words: dict[tuple, dict] = {}     # (person, time) -> {"uid", "page", "v", "note"}
        self.last: dict[tuple, str] = {}       # (person, page, code) -> the time of their last word on it
        self.reviewed: set[int] = set()        # the pages somebody took a label back on, or said "not this code"
        self.went: dict[str, str] = {}         # a code that somebody merged away or removed -> its name then
        self.version, self.has = 0, {p.name: 0 for p in people}
        self.uids = sorted(self.codes(people[0])[0], key=lambda u: self.codes(people[0])[0][u])

    def now(self, *_a) -> str:
        return (START + dt.timedelta(seconds=10 * self.n, minutes=self.off)).isoformat()

    def told(self) -> str:
        return "\n" + "\n".join(map(str, self.log))

    # ---- one copy
    def codes(self, p) -> tuple[dict[str, str], dict[str, dict]]:
        """({code: its name}, {code removed: the note of it})."""
        with p:
            st = codebooks.state_of(p.ws, "cb")
            return {c["uid"]: c["code"] for c in st["codes"]}, codebooks.frameworks.get("cb", p.ws).meta.get("removed") or {}

    def counting(self, p) -> dict[tuple[int, str], dict]:
        """{(page, code): the person's label that counts there}."""
        of = {n: u for u, n in self.codes(p)[0].items()}
        with p:
            return {(self.pages.index(r["passage_id"]), of[r["code"]]): r for r in profile.effective(p.ws, "cb")
                    if r["source"] == "person" and r["code"] in of and r["passage_id"] in self.pages}

    def end(self, uid: str, codes: tuple) -> str:
        """The code that labels of `uid` count for."""
        names, removed = codes
        seen = set()
        while uid not in names and uid not in seen and (removed.get(uid) or {}).get("merged_into_uid"):
            seen.add(uid)
            uid = removed[uid]["merged_into_uid"]
        return uid

    # ---- one act
    def step(self) -> None:
        p = self.rnd.choice(self.people)
        self.n, self.off = self.n + 1, self.offs[p.name]
        what = self.rnd.choice(["label"] * 4 + ["change"] * 2 + ["reject", "clear"] + ["take"] * 5 + ["code"] * 3)
        try:
            getattr(self, what)(p)
        except ValueError as e:   # (a name that labels wait under)
            self.log.append((p.name, what, "refused", str(e)[:60]))

    def said(self, p, what: str, lid: str, page: int, uid: str, v: str) -> None:
        with p:
            at = choices.read(p.ws._conn(), "cb", lid)[p.id]["at"]
            note, quote = p.ws.query("SELECT reason, quote FROM labels WHERE label_id=?", (lid,))[0]
        codes = self.codes(p)
        self.words[p.id, at] = {"uid": uid, "page": page, "v": v, "note": (note, bool(quote)),
                                "about": {u for u in self.uids if self.end(u, codes) == self.end(uid, codes)}}
        self.last[p.id, page, uid] = at
        self.log.append((p.name, what, page, self.named(p, uid), v, at[11:19]))

    def named(self, p, uid: str) -> str:
        return f"U{self.uids.index(uid) + 1} ({self.codes(p)[0].get(uid)})"

    def label(self, p) -> None:
        names, _ = self.codes(p)
        if not names:
            return
        page, uid, v = self.rnd.randrange(2), self.rnd.choice(sorted(names)), self.rnd.choice(("main", "mentioned"))
        with p:
            text = p.ws.scalar("SELECT text FROM passages WHERE passage_id=?", (self.pages[page],)).split()
            lid = profile.add_label(p.ws, "cb", self.pages[page], names[uid], relevance=v, note=f"why {p.name} {self.n}",
                                    quote=" ".join(text[:3 + self.n % 4]))
        self.said(p, "labels", lid, page, uid, v)

    def change(self, p) -> None:
        if rows := self.counting(p):
            (page, uid), v = self.rnd.choice(sorted(rows)), self.rnd.choice(("main", "mentioned"))
            lid = rows[page, uid]["label_id"]
            with p:
                profile.set_label(p.ws, lid, "change", relevance=v)
            self.said(p, "changes", lid, page, uid, v)

    def reject(self, p) -> None:
        if rows := self.counting(p):
            page, uid = self.rnd.choice(sorted(rows))
            with p:
                profile.set_label(p.ws, rows[page, uid]["label_id"], "reject")
            self.reviewed.add(page)
            self.log.append((p.name, "removes", page, self.named(p, uid)))

    def clear(self, p) -> None:
        with p:
            gone = sorted(r[0] for r in p.ws.query("SELECT DISTINCT item_id FROM reviews WHERE item_kind='label' AND person_id=?", (p.id,)))
            if gone:
                profile.set_label(p.ws, lid := self.rnd.choice(gone), "clear")
                self.log.append((p.name, "undoes a removal", p.ws.scalar("SELECT code FROM labels WHERE label_id=?", (lid,))))

    def take(self, p) -> None:
        a = self.rnd.choice([q for q in self.people if q is not p])
        self.hand(a, p, self.kind == "in turns" or self.rnd.random() < .7)

    def hand(self, a, p, answer: bool = True) -> None:
        self.off = self.offs[a.name]
        f = a.send()
        self.off = self.offs[p.name]
        p.bring_in(f)
        if answer and _offered(p):
            _answer(p, True)
        self.has[p.name] = max(self.has[p.name], self.has[a.name])
        self.log.append((p.name, "takes the file of", a.name))
        self.look(p)

    def code(self, p) -> None:
        if self.kind == "in turns" and (self.has[p.name] != self.version or _offered(p)):
            return
        names, removed = self.codes(p)
        op = self.rnd.choice(("rename", "swap", "merge", "undo", "remove", "back"))
        have, free = self.rnd.sample(sorted(names), len(names)), [n for n in NAMES if n not in names.values()]
        if op in ("undo", "back"):
            gone = sorted(u for u, v in removed.items() if u not in names and bool(v.get("merged_into_uid")) == (op == "undo"))
            if not gone:
                return
            have = [self.rnd.choice(gone)]
            name = removed[have[0]]["code"]
            name = name if name not in names.values() else self.rnd.choice(free)
            with p:
                st = codebooks.state_of(p.ws, "cb")
                codebooks.save(p.ws, "cb", {**st, "codes": st["codes"] + [{**_code(name), "uid": have[0]}]})
        elif not have or op in ("merge", "remove") and self.kind != "in turns" and self.unclear(have[0], names[have[0]]):
            return
        elif op == "rename" and free:
            _change(p, {names[have[0]]: self.rnd.choice(free)})
        elif len(have) < 2 or op == "rename":
            return
        elif op == "swap":
            _change(p, {names[have[0]]: names[have[1]], names[have[1]]: names[have[0]]})
        elif op == "merge":
            _change(p, merge=(names[have[0]], names[have[1]]))
        else:
            _change(p, drop=(names[have[0]],))
        self.version += 1
        self.has[p.name] = self.version
        self.log.append((p.name, op, *(f"{self.uids.index(u) + 1} {names.get(u)}" for u in have[:2]), self.codes(p)[0]))
        self.look(p)

    def unclear(self, uid: str, name: str) -> bool:
        return self.went.setdefault(uid, name) != name or any(n == name for u, n in self.went.items() if u != uid)

    # ---- what must hold in any copy at any time
    def held(self, p) -> list[tuple[dict, str, str, dict]]:
        """[(label row, person, the code merged away it was made for or "", the choice)] of every choice in the copy; one at a label that
        waits for the code its own was merged into, as the label it counts with."""
        with p:
            rows = {r["label_id"]: dict(r) for r in p.ws.query("SELECT * FROM labels WHERE source='person'")}
            stored = choices.raw(p.ws._conn(), "cb")
            one = onecode.one_of(codebooks.frameworks.get("cb", p.ws))
            beside = {r["label_id"]: (rows[lid], one.waits[r["code"]][0]) for lid, at in onecode.gather(p.ws._conn(), one, "cb").items()
                      for r in at.labels if r["label_id"] != lid}
        assert not stored.keys() - rows.keys(), f"{p.name}: choices of a label that is gone{self.told()}"
        out = {}
        for lid, cs in stored.items():
            row, mark = beside.get(lid, (rows[lid], ""))
            out.update({(row["label_id"], who, came or mark, e["at"]): (row, who, came or mark, e) for who, c in choices.cleaned(cs).items()
                        for came, e in choices.entries(c).items()})
        return [*out.values()]

    def look(self, p) -> dict[tuple, str]:
        """Returns {a word: the code it stands under}, of those under a code the codebook has."""
        codes = names, _removed = self.codes(p)
        of, at, bad = {n: u for u, n in names.items()}, collections.defaultdict(list), []
        for row, who, came, c in self.held(p):
            u, w = of.get(row["code"]), self.words.get((who, c["at"]))
            if not w or c["how"] != "own" or (w["v"], self.pages[w["page"]]) != (c["v"][0], row["passage_id"]):
                bad.append(f"no word of {self.who.get(who, 'nobody')}'s: {c}")
            elif u:
                at[who, c["at"]].append(u)
                if u != self.end(w["uid"], codes) or bool(came) != (u != w["uid"]):
                    bad.append(f"{self.who[who]} {c['at'][11:19]} stands under {row['code']}, from {came!r}")
        bad += [f"{self.who[k[0]]} {k[1][11:19]} stands twice" for k, us in at.items() if len(us) > 1]
        with p:
            for r in p.ws.query("SELECT code, created_at, reason FROM labels WHERE source='person'"):
                if r["reason"] and not any(k[1] == r["created_at"] and w["note"][0] == r["reason"] for k, w in self.words.items()):
                    bad.append(f"the note {r['reason']!r} stands beside another word")
        mine = {(c["at"], w["uid"]) for _r, who, _x, c in self.held(p) if who == p.id and (w := self.words.get((who, c["at"])))}
        bad += [f"their own word of {t[11:19]} is lost" for (who, _page, uid), t in self.last.items() if who == p.id and (t, uid) not in mine]
        assert not bad, f"{p.name}: {bad}{self.told()}"
        return {k: us[0] for k, us in at.items()}

    # ---- and at the end
    def finish(self) -> None:
        for _ in range(4):
            self.n += 1
            for a in self.people:
                for p in self.people:
                    if a is not p:
                        self.hand(a, p)
        codes = {p.name: self.codes(p) for p in self.people}
        fate = {u: {self.end(u, c) if self.end(u, c) in c[0] else None for c in codes.values()} for u in self.uids}
        same = {u for u, ends in fate.items() if len(ends) == 1}     # (what two people did at the same time can leave each their own)
        whole = {u for u in self.uids if not any(fate[x] & fate[u] - {None} for x in self.uids if x not in same)} & same
        voices = {}
        for p in self.people:
            stands, counting, (names, _r) = self.look(p), self.counting(p), codes[p.name]
            there = {(who, c["at"]) for _row, who, _came, c in self.held(p)}
            for (who, page, uid), t in self.last.items():
                if uid in same and None not in fate[uid]:   # (one taken back stays with the code merged away)
                    assert (who, t) in there and (page in self.reviewed or stands.get((who, t)) in fate[uid]), \
                        f"{p.name}: {self.who[who]} {t[11:19]} is lost{self.told()}"
            with p:
                found = mixed.places(p.ws, "cb")
            for page in range(2):
                for u in sorted(whole & names.keys()):
                    each: dict[str, list] = {}
                    for (who, at_page, uid), t in self.last.items():
                        if at_page == page and self.end(uid, codes[p.name]) == u:
                            each.setdefault(who, []).append((t, self.words[who, t]))
                    said = {}
                    for who, its in each.items():
                        its = [x for x in its if not any(t > x[0] and x[1]["uid"] in w["about"] for t, w in its)]
                        t, w = max(its, key=lambda x: (x[1]["v"] == "main", x[0]))
                        said[who] = t, w["v"], w["note"]
                    got = counting.get((page, u))
                    if page not in self.reviewed:
                        want = said.get(p.id) or max(said.values(), default=None)
                        assert (got and got["relevance"]) == (want and want[1]), f"{p.name}: {page} {names[u]}, not {want}{self.told()}"
                        assert not got or (got["reason"], bool(got["quote"])) == want[2], f"{p.name}: {names[u]} {got}{self.told()}"
                        assert ((self.pages[page], names[u]) in found) == (len({w[1] for w in said.values()}) > 1), \
                            f"{p.name}: {page} {names[u]} Mixed?{self.told()}"
                    voices.setdefault((page, u), {})[p.name] = sorted((w["who"], w["says"]) for w in found.get((self.pages[page], names[u]), []))
        assert not [k for k, v in voices.items() if len({repr(x) for x in v.values()}) > 1], f"{voices}{self.told()}"


@pytest.mark.random
@pytest.mark.parametrize("kind,seed", [(kind, n) for kind, first in KINDS.items() for n in (
    *(x for x in FOUND if (x < 20000) == (first < 20000)), *range(first + FIRST, first + FIRST + SEEDS))])
def test_every_word_stands_once_under_its_own_code_and_ones_own_counts(abc, monkeypatch, kind, seed):  # noqa: F811
    team = Team(list(abc), seed, kind, monkeypatch)
    for _ in range(STEPS):
        team.step()
    team.finish()
