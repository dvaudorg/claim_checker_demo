"""Random programs of three people, one with two computers and an account on each, who label, change, remove, clear, agree with and
correct the AI, rename, merge and unmerge codes, and exchange files by zip and folder. A small model beside them says what the
rules ask, by the codes' own ids, and reads nothing from the app. Fixed cases are in test_hunt3_who_chose.py."""
from __future__ import annotations

import datetime as dt
import os
import random

import pytest
from owner_more_helpers import join_zip
from test_authorship import _same_as_row
from test_hunt1_merge import abc  # noqa: F401  (fixture)
from test_hunt3_renames import _answer, _book, _change, _code, _made, _offered, _passages
from test_shared_folder import shared_dir  # noqa: F401  (fixture)
from test_shared_projects import Person

from enlens_claims import choices, codebooks, mixed, profile, sharing
from enlens_claims.sync import folder

LONG = os.environ.get("ENLENS_LONG_RANDOM") == "1"
SEEDS = int(os.environ.get("ENLENS_CHOICE_SEEDS") or (60 if LONG else 6 if os.environ.get("CI") else 2))   # of each kind
FIRST = int(os.environ.get("ENLENS_CHOICE_FIRST") or 0)
STEPS = 26
KINDS = {1000: ("zip",), 2000: ("zip", "old files"), 3000: ("folder",), 4000: ("zip", "codes"), 5000: ("folder", "codes"),
         6000: ("zip", "old files", "codes")}
FOUND: tuple[int, ...] = ()
WORDS = ("main", "mentioned")
START = dt.datetime(2026, 3, 1, tzinfo=dt.timezone.utc)


class Clock:
    """Every act has its own time, ten seconds after the one before; each person's computer clock is off by minutes."""

    def __init__(self, mp):
        self.n, self.off = 0, 0
        for m, name in ((profile, "now"), (codebooks, "now"), (sharing, "_at")):
            mp.setattr(m, name, self.now)

    def now(self, *_a) -> str:
        return (START + dt.timedelta(seconds=10 * self.n, minutes=self.off)).isoformat()


class Copy:
    """What one copy has heard. `choice`: {(account, page, code): (time, word)}, of each account the latest. `review`:
    {(account, page, code, "person" or "model"): [(time, decision, word)]}, those not taken back."""

    def __init__(self):
        self.choice: dict[tuple, tuple] = {}
        self.review: dict[tuple, list] = {}
        self.took_back: set[tuple] = set()      # (account, page, code, source, time) of reviews cleared

    def hear(self, other: "Copy") -> None:
        for k, v in other.choice.items():
            self.choice[k] = max(self.choice.get(k, v), v)
        self.took_back |= other.took_back
        for k in {*self.review, *other.review}:
            both = {*self.review.get(k, ()), *other.review.get(k, ())}
            self.review[k] = sorted(x for x in both if (*k, x[0]) not in self.took_back)


class Team:
    def __init__(self, people_: list[Person], seed: int, mp, shared):
        self.people, self.rnd, self.log = people_, random.Random(seed), []
        self.does, self.clock = KINDS[seed // 1000 * 1000], Clock(mp)
        self.human = {p.id: p.name.split("'")[0] for p in people_}
        off = {h: self.rnd.choice((0, 0, -40, 25)) for h in dict.fromkeys(self.human.values())}
        self.off = {p.name: off[self.human[p.id]] for p in people_}
        anna = people_[0]
        _book(anna, *people_[1:], codes=("K1", "K2", "K3"))
        self.pages = _passages(anna)[:2]
        self.ai: dict[tuple, str] = {}
        with anna:
            self.uid = {c["code"]: c["uid"] for c in codebooks.state_of(anna.ws, "cb")["codes"]}
        self.names = {u: n for n, u in self.uid.items()}        # the codebook's last version: code -> its name
        self.into: dict[str, str] = {}                          # a code merged away -> the one it went into
        self.version, self.has = 0, {p.name: 0 for p in people_}
        self.merged = False                                     # (a merge was ever made)
        for i, pas in enumerate(self.pages):
            for n, u in self.uid.items():
                if self.rnd.random() < .5:
                    self.ai[i, u] = "main"
                    for p in people_:
                        _made(p, n, pas=pas, at="2026-01-01T00:00:00+00:00")
        self.heard = {p.name: Copy() for p in people_}
        self.files: list[tuple] = []
        self.in_folder: dict[str, tuple] = {}
        for p in people_:
            _same_as_row(p.ws, people_[3].id, people_[1].id)
            if "folder" in self.does:
                with p:
                    folder.set_folder(p.ws, str(shared))

    # ---- what the rules say
    def own_label(self, c: Copy, who: set[str], page: int, code: str) -> tuple:
        """What these accounts last said on the person's label, and whether it is a choice of theirs that still stands."""
        acts = [(t, "choose", w, a) for (a, i, u), (t, w) in c.choice.items() if a in who and (i, u) == (page, code)]
        for (a, i, u, source), got in c.review.items():
            if a in who and (i, u, source) == (page, code, "person"):
                acts += [(t, d, w, a) for t, d, w in got]
        now, own = None, False
        acts.sort(key=lambda x: x[3], reverse=True)      # (two accounts within one second: the first by its id stands)
        for t, d, w, a in sorted(acts, key=lambda x: (x[0], x[1] == "choose")):
            if d == "choose":
                now, own = (t, a, w), True
            elif d == "reject":
                now, own = (None, False) if own else ((t, a, None), False)
            else:
                now = (t, a, w)
        return now

    def accounts(self, human: str) -> set[str]:
        return {a for a, h in self.human.items() if h == human}

    def next_time(self, c: Copy, p, page: int, code: str, review: bool = False) -> str:
        """The time of a choice made now: by this computer's clock, but later than this person's last word on the code, and than the
        choice the label showed, whoever's (a `review` of the AI's label: than their own words)."""
        mine = self.accounts(self.human[p.id])
        of = {a: v[0] for (a, i, u), v in c.choice.items() if (i, u) == (page, code)}
        shows = {a: t for a, t in of.items() if a in mine} or {} if review else {a: t for a, t in of.items() if a in mine} or {
            a: t for a, t in of.items() if (w := self.own_label(c, {a}, page, code)) is None or w[2]} or of
        said = [t for k, got in c.review.items() if k[0] in mine and k[1:3] == (page, code) for t, *_x in got]
        old = max([*said, *shows.values()], default="")
        now = self.clock.now()
        return now if now > old else (dt.datetime.fromisoformat(old) + dt.timedelta(seconds=1)).isoformat()

    def word(self, c: Copy, human: str, page: int, code: str) -> tuple | None:
        """(time, account, word or None for "not this code") of a person on a passage and a code. Their own label comes first;
        rejecting it takes it back; rejecting somebody else's, or the AI's, says "not this code"."""
        now = self.own_label(c, self.accounts(human), page, code)
        ai = [(t, d, w, a) for (a, i, u, source), got in c.review.items()
              if (self.human[a], i, u, source) == (human, page, code, "model") for t, d, w in got]
        if now and now[2]:
            return now
        t, _d, w, a = max(ai, default=(None, None, None, None))
        last = (t, a, w) if t else None
        return max((x for x in (now, last) if x), key=lambda x: x[0], default=None)

    def counts(self, c: Copy, me: Person, page: int, code: str) -> str | None:
        mine = self.word(c, self.human[me.id], page, code)
        if mine is None:
            others = [w for h in set(self.human.values()) - {self.human[me.id]} if (w := self.word(c, h, page, code))]
            mine = max(others, key=lambda w: (w[0], [-ord(x) for x in w[1]]), default=None)
        return mine[2] if mine else self.ai.get((page, code))

    def mixed(self, c: Copy, page: int, code: str) -> bool:
        """Whether two people's words on the passage and the code differ ("not this code" is a word)."""
        return len({w[2] for h in set(self.human.values()) if (w := self.word(c, h, page, code))}) > 1

    # ---- one act
    def step(self) -> None:
        p = self.rnd.choice(self.people)
        self.clock.n, self.clock.off = self.clock.n + 1, self.off[p.name]
        what = self.rnd.choice(("label", "label", "person", "person", "model", "older", "exchange", "exchange", "exchange") +
                               (("codes",) if "codes" in self.does else ()))
        getattr(self, what)(p)

    def lid(self, p, i: int, u: str, source: str) -> str | None:
        """The label of the code on the page in this copy, when the copy has it under the code's present name."""
        with p:
            name = next((c["code"] for c in codebooks.state_of(p.ws, "cb")["codes"] if c["uid"] == u), None)
            lid = profile.label_id("cb", self.pages[i], name, source) if name else None
            return lid if lid and p.ws.scalar("SELECT 1 FROM labels WHERE label_id=?", (lid,)) else None

    def label(self, p) -> None:
        i = self.rnd.randrange(2)
        with p:
            name, u = self.rnd.choice(sorted((c["code"], c["uid"]) for c in codebooks.state_of(p.ws, "cb")["codes"]))
            w = self.rnd.choice(WORDS)
            profile.add_label(p.ws, "cb", self.pages[i], name, relevance=w)
        self.chose(p, i, u, w)

    def chose(self, p, i: int, u: str, w: str) -> None:
        c = self.heard[p.name]
        when = self.next_time(c, p, i, u)
        if self.merged:     # (later than the label it is said of, which can be one that came along from the code merged away)
            with p, p.ws.connect() as cx:
                when = max(when, choices.read(cx, "cb", self.lid(p, i, u, "person"))[p.id]["at"])
        c.choice[p.id, i, u] = at = (when, w)
        self.log.append((at[0], p.name, "chooses", i, self.names.get(u, u), w))

    def older(self, p) -> None:
        """This person sets a label of their own again with an older ENLENS on the same project: it writes the label's row alone."""
        c = self.heard[p.name]
        mine = [(i, u) for (a, i, u) in c.choice if a == p.id]
        if not mine or self.merged:
            return
        (i, u), w = self.rnd.choice(mine), self.rnd.choice(WORDS)
        lid = self.lid(p, i, u, "person")
        with p, p.ws.connect() as cx:
            cx.execute("UPDATE labels SET relevance=?, created_at=?, quote=NULL, merged_from=NULL WHERE label_id=?",
                       (w, self.next_time(c, p, i, u), lid))
        with p, p.ws.connect() as cx:       # (written down when the next choice meets it: here at once, to be looked at)
            row = choices.label_row(cx, lid)
            had = choices.read(cx, "cb", lid)
            choices.write(cx, "cb", lid, had, choices.with_row(had, row, p.id))
        self.chose(p, i, u, w)

    def person(self, p) -> None:
        self.decide(p, "person", self.rnd.choice(("change", "change", "reject", "reject", "accept", "clear")))

    def model(self, p) -> None:
        self.decide(p, "model", self.rnd.choice(("change", "reject", "accept", "clear")))

    def decide(self, p, source: str, d: str) -> None:
        i, u = self.rnd.randrange(2), self.rnd.choice(list(self.uid.values()))    # (in their order at the start: a seed is the same program again)
        lid = self.lid(p, i, u, source)
        c = self.heard[p.name]
        k = (p.id, i, u, source)
        if lid is None or self.merged and d != "change" or d == "accept" and source == "person" and self.counts(c, p, i, u) is None:
            return      # (after a merge the reviews of two labels can stand for one: test_hunt3_renames_random.py)
        if d in ("accept", "reject") and source == "person":
            with p:      # (nobody agrees with, or removes, a label the page does not show: the AI's counts there, or none)
                if lid not in {r["label_id"] for r in profile.effective(p.ws, "cb")}:
                    return
        w = self.rnd.choice(WORDS) if d == "change" else None
        says = {"accept": self.counts(c, p, i, u) if source == "person" else self.ai.get((i, u)), "change": w}.get(d)
        with p:
            profile.set_label(p.ws, lid, d, relevance=w)
        if d == "change" and source == "person":
            self.chose(p, i, u, w)
        elif d == "clear":
            c.took_back |= {(*k, t) for t, *_x in c.review.pop(k, ())}
        else:
            c.review.setdefault(k, []).append((self.next_time(c, p, i, u, review=source == "model"), d, says))
        if (d, source) != ("change", "person"):
            self.log.append((self.clock.now(), p.name, d, source, i, self.names.get(u, u), says))

    def codes(self, p) -> None:
        """One change of the codebook, in a copy that has its last version."""
        if self.has[p.name] != self.version or _offered(p):
            return
        op = self.rnd.choice(("rename", "swap", "merge", "undo"))
        have = [u for u in self.uid.values() if u in self.names]
        if op == "rename":
            u, to = self.rnd.choice(have), f"N{self.version}"
            _change(p, {self.names[u]: to})
            self.names[u] = to
        elif op == "swap" and len(have) > 1:
            a, b = self.rnd.sample(have, 2)
            _change(p, {self.names[a]: self.names[b], self.names[b]: self.names[a]})
            self.names[a], self.names[b] = self.names[b], self.names[a]
        elif op == "merge" and len(have) > 1 and not self.merged and set(self.has.values()) == {self.version}:
            # (names swapped and then merged before anybody heard: test_hunt3_renames.py, two known faults)
            a, b = self.rnd.sample(have, 2)
            _change(p, merge=(self.names[a], self.names[b]))
            self.into[a], self.merged = b, True
            self.gone = self.names.pop(a)
        elif op == "undo" and self.into:
            (a, _b), = self.into.items()
            if self.gone in self.names.values():
                return
            with p:
                st = codebooks.state_of(p.ws, "cb")
                codebooks.save(p.ws, "cb", {**st, "codes": st["codes"] + [{**_code(self.gone), "uid": a}]})
            self.names[a] = self.gone
            self.into.clear()
        else:
            return
        self.version += 1
        self.has[p.name] = self.version
        self.log.append((self.clock.now(), p.name, op, dict(self.names)))

    def exchange(self, p) -> None:
        if "folder" in self.does:
            return self.round(p)
        if "old files" in self.does and self.files and self.rnd.random() < .5:
            return self.take(p, self.rnd.choice(self.files))
        self.take(self.rnd.choice([q for q in self.people if q is not p]), self.send(p))

    def send(self, p) -> tuple:
        c = Copy()
        c.hear(self.heard[p.name])
        self.files.append((p, p.send(), c, self.has[p.name], len(self.files)))
        return self.files[-1]

    def take(self, q, f: tuple) -> None:
        p, path, c, version, n = f
        if q is p:
            return
        self.clock.off = self.off[q.name]
        q.bring_in(path)
        if _offered(q):
            _answer(q, True)
        self.heard[q.name].hear(c)
        self.has[q.name] = max(self.has[q.name], version)
        self.log.append((q.name, "takes", n, "of", p.name))
        self.look(q)

    def round(self, p) -> None:
        self.clock.off = self.off[p.name]
        with p:
            got = folder.sync_now(p.ws)
        assert not [x for x in got["problems"] if x["kind"] != "documents"], self.told()
        if _offered(p):
            _answer(p, True)
        for name, (c, version) in self.in_folder.items():
            if name != p.name:
                self.heard[p.name].hear(c)
                self.has[p.name] = max(self.has[p.name], version)
        c = Copy()
        c.hear(self.heard[p.name])
        self.in_folder[p.name] = (c, self.has[p.name])
        self.log.append((p.name, "folder"))
        self.look(p)

    # ---- what is so
    def told(self) -> str:
        return "\n" + "\n".join(map(str, self.log))

    def held(self, p) -> dict[tuple, tuple]:
        """{(account, page, the name of the code): (time, word)} of every choice in the copy."""
        with p:
            out = {}
            for lid, cs in choices.raw(p.ws._conn(), "cb").items():
                pas, code = p.ws.query("SELECT passage_id, code FROM labels WHERE label_id=?", (lid,))[0]
                for who, c in choices.cleaned(cs).items():
                    assert c["how"] == "own", self.told()
                    out[who, self.pages.index(pas), code] = (c["at"], c["v"][0])
            return out

    def look(self, p) -> None:
        """After every exchange: who holds which word, and, where nobody has reviewed anything, what counts."""
        c = self.heard[p.name]
        with p:
            names = {x["uid"]: x["code"] for x in codebooks.state_of(p.ws, "cb")["codes"]}
        held = self.held(p)
        if self.merged:                 # (of a code merged into another a word can wait under its own name, or go along)
            known = {(a, i, v) for (a, i, _u), v in c.choice.items()}
            assert {(a, i, v) for (a, i, _n), v in held.items()} <= known, f"{p.name}: somebody's word{self.told()}"
            alone = {k: v for k, v in c.choice.items() if len({u for a, i, u in c.choice if i == k[1]}) == 1}
            assert {(a, i, v) for (a, i, _u), v in alone.items()} <= {(a, i, v) for (a, i, _n), v in held.items()}, \
                f"{p.name}: a word is lost{self.told()}"
            return
        want = {(a, i, names[u]): v for (a, i, u), v in c.choice.items()}
        assert held == want, f"{p.name}: who holds which word\n{held}\n{want}{self.told()}"
        found = self.are_mixed(p)
        for (i, u), w in self.counted(p, names).items():
            if not [k for k in c.review if k[1:3] == (i, u) and c.review[k]] and not [k for k in c.took_back if k[1:3] == (i, u)]:
                assert w == self.counts(c, p, i, u), f"{p.name}: {i} {names[u]} counts {w}{self.told()}"
                assert ((self.pages[i], names[u]) in found) == self.mixed(c, i, u), f"{p.name}: {i} {names[u]} Mixed?{self.told()}"

    def are_mixed(self, p) -> set[tuple]:
        """The passages and codes that are Mixed; the document's page, the codebook's and the exports name the same ones."""
        with p:
            found = mixed.places(p.ws, "cb")
            docs = {k[0].split(":")[0] for k in found} | {x.split(":")[0] for x in self.pages}
            pages = [profile.doc_profile(p.ws, "cb", d) for d in sorted(docs)]
            rows = profile.labels_table(p.ws, "cb") + profile.labels_table(p.ws, "cb", counted=False)
            listed = mixed.listing(p.ws, "cb")
        assert {(x["passage_id"], c["code"]) for g in pages for c in g["codes"] for x in c["items"] if x["mixed"]} == set(found)
        assert sum(g["mixed"] for g in pages) == listed["count"] == len(listed["items"]) == len(found), self.told()
        assert sum(1 for r in rows if r["Colleagues' choices"]) == len(found), self.told()
        return set(found)

    def counted(self, p, names: dict[str, str]) -> dict[tuple, str | None]:
        with p:
            got = {(r["passage_id"], r["code"]): r["relevance"] for r in profile.effective(p.ws, "cb")}
        return {(i, u): got.get((pas, n)) for i, pas in enumerate(self.pages) for u, n in names.items()}

    def finish(self) -> None:
        for _ in range(3):
            for p in self.people:
                self.clock.n += 1
                if "folder" in self.does:
                    self.round(p)
                    continue
                f = self.send(p)
                for q in self.people:
                    self.take(q, f)
        whole = Copy()
        for c in self.heard.values():
            whole.hear(c)
        for p in self.people:
            self.clock.off = self.off[p.name]
            self.look(p)
            with p:
                names = {x["uid"]: x["code"] for x in codebooks.state_of(p.ws, "cb")["codes"]}
            assert names == self.names, self.told()
            found = self.are_mixed(p)
            for (i, u), w in self.counted(p, names).items():
                if self.into and u in (*self.into, *self.into.values()) or self.merged and any(
                        k[1] == i and k[2] != u for k in whole.choice):
                    continue
                assert w == self.counts(whole, p, i, u), f"{p.name}: {i} {names[u]} counts {w}{self.told()}"
                assert ((self.pages[i], names[u]) in found) == self.mixed(whole, i, u), f"{p.name}: {i} {names[u]} Mixed?{self.told()}"


@pytest.fixture
def four(abc, tmp_path, monkeypatch):  # noqa: F811
    """Anna, Ben, Carol, and the account Ben has on his other computer."""
    more = Person(tmp_path, "Ben's laptop", monkeypatch)
    join_zip(more, abc[0], tmp_path / "laptop-project")
    return [*abc, more]


@pytest.mark.parametrize("seed", [*FOUND, *(kind + FIRST + i for kind in KINDS for i in range(SEEDS))])
def test_each_persons_word_is_theirs_in_every_copy(four, monkeypatch, shared_dir, seed):  # noqa: F811
    team = Team(four, seed, monkeypatch, shared_dir)
    for _ in range(STEPS):
        team.step()
    team.finish()
