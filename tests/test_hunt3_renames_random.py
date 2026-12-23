"""Random programs of three people who label, review, change one codebook and exchange files, held against a model of what each copy
must hold. The model is kept beside the program, by the codes' own ids: it reads nothing back from the app but the names a merge
itself had to give. Fixed cases are in test_hunt3_renames.py and test_hunt3_renames_and_back.py."""
from __future__ import annotations

import copy
import itertools
import os
import random

import pytest
from test_hunt1_merge import abc  # noqa: F401  (fixture)
from test_hunt3_renames import _answer, _book, _code, _label, _names, _Off, _offered, _open, _passages
from test_shared_folder import shared_dir  # noqa: F401  (fixture)

from enlens_claims import choices, codebooks, history, profile
from enlens_claims.sync import folder

LONG = os.environ.get("ENLENS_LONG_RANDOM") == "1"
SEEDS = int(os.environ.get("ENLENS_RENAME_SEEDS") or (50 if LONG else 4 if os.environ.get("CI") else 1))   # of each kind
FIRST = int(os.environ.get("ENLENS_RENAME_FIRST") or 0)
STEPS = 20
NAMES = ("K1", "K2", "K3", "K4", "K5")
KINDS = {   # where its seeds start: what the programs do besides labelling, reviewing, changing codes and handing each other zips
    1000: (),
    2000: ("old files", "restore", "remove"),
    3000: ("folder", "restore"),
    4000: ("folder and zip",),
    5000: ("keep mine",),
    7000: ("old files", "reject"),
    8000: ("folder and zip", "restore", "reject", "keep mine"),
}
FOUND = (1006, 1009, 1031, 1039, 1083, 1706, 3024, 3027, 3503, 4011, 4068, 5012, 5613, 5741, 7710, 8775)     # programs that once went wrong


class Team:
    """One rule keeps the codebook itself out of the question (two people who change one code at the same time each keep their own):
    it is changed only in a copy that has its last version. Whoever is asked to follow answers at once or much later."""

    def __init__(self, people_, seed: int, mp, shared):
        self.people, self.rnd, self.log = people_, random.Random(seed), []
        self.does = KINDS[seed // 1000 * 1000]
        self.clock = {p.name: _Off(mp, self.rnd.choice((-90, -5, 0, 0, 30, 90))) for p in people_}
        anna = people_[0]
        with self.clock[anna.name]:
            _book(anna, *people_[1:], codes=NAMES[:3])
        self.pages = _passages(anna)[:3]
        # the codebook's last version: the name of each code, what each code merged away went into, the codes that are gone
        self.now = {"names": {u: n for n, u in self.codes(anna).items()}, "into": {}, "gone": {}}
        self.past = [copy.deepcopy(self.now)]
        self.last, self.has, self.in_folder = 0, {p.name: 0 for p in people_}, 0
        self.made: list[tuple[int, str]] = []           # (page, code id) of every label a person made; its note says the same
        self.said: dict[tuple, str | None] = {}         # (person, that label): their last review of it
        self.chose: dict[tuple, str] = {}               # (person, that label): what they chose for it
        self.words: set[tuple] = set()                  # (person, that label, word) of every review
        self.rejected: set[tuple] = set()               # ... those rejected at any time
        self.met: set[tuple] = set()                    # labels whose code was, at any time, one with another label's on that page
        self.files, self.kept = [], False
        if self.uses_folder():
            for p in people_:
                with p:
                    folder.set_folder(p.ws, str(shared))
            for p in people_:
                self.round(p)

    def uses_folder(self) -> bool:
        return "folder" in self.does or "folder and zip" in self.does

    # ---- the copies
    def codes(self, p) -> dict[str, str]:
        with p:
            return {c["code"]: c["uid"] for c in codebooks.state_of(p.ws, "cb")["codes"]}

    def rows(self, p) -> list[tuple]:
        with p:
            return [tuple(r) for r in p.ws.query("SELECT label_id, passage_id, code, reason, merged_from FROM labels ORDER BY label_id")]

    def note(self, p, *what) -> None:
        self.log.append((p.name, *what, [(self.pages.index(r[1]), r[2], r[3], r[4]) for r in self.rows(p)]))

    def heard(self, p, version: int) -> None:
        """`p` took a file that holds this version of the codebook. A merge may have given a code the name "K3 (Ben)"."""
        self.has[p.name] = max(self.has[p.name], version)
        names = {u: n for n, u in self.codes(p).items()}
        want = self.now["names"]
        if self.has[p.name] == self.last and names != want and set(names) == set(want) and all(
                n == want[u] or n.startswith(want[u] + " (") for u, n in names.items()):
            self.changed(p, {**self.now, "names": names})

    def changed(self, p, now: dict) -> None:
        self.now = copy.deepcopy(now)
        self.past.append(copy.deepcopy(now))
        self.last += 1
        self.has[p.name] = self.last
        self.meet()

    def round(self, p) -> None:
        with p:
            out = folder.sync_now(p.ws)
        assert not [x for x in out["problems"] if x["kind"] != "documents"], self.told()
        self.in_folder = max(self.has[p.name], self.in_folder)
        self.heard(p, self.in_folder)
        self.in_folder = self.has[p.name]
        self.note(p, "folder")

    def send(self, p) -> int:
        self.files.append((p, p.send(), self.has[p.name]))
        self.log.append((p.name, "sends", len(self.files) - 1))
        return len(self.files) - 1

    def take(self, p, n: int) -> None:
        who, f, version = self.files[n]
        p.bring_in(f)
        self.heard(p, version)
        self.note(p, "takes", n, "of", who.name)

    # ---- what a label is of now
    def root(self, uid: str) -> str:
        while uid in self.now["into"]:
            uid = self.now["into"][uid]
        return uid

    def meet(self) -> None:
        for a, b in itertools.combinations(self.made, 2):
            if a[0] == b[0] and self.root(a[1]) == self.root(b[1]):
                self.met |= {a, b}

    # ---- one step
    def step(self) -> None:
        p = self.rnd.choice(self.people)
        what = self.rnd.choice(("label", "label", "review", "change", "change", "exchange", "exchange", "exchange", "answer", "open"))
        with self.clock[p.name]:
            if what == "open":
                _open(p)
            else:
                getattr(self, what)(p)

    def label(self, p) -> None:
        name, uid = self.rnd.choice(sorted(self.codes(p).items()))
        pas = self.rnd.choice(self.pages)
        it = (self.pages.index(pas), uid)
        with p:
            old = p.ws.query("SELECT reason, merged_from FROM labels WHERE label_id=?", (profile.label_id("cb", pas, name, "person"),))
        if old and (old[0][0] != "%d|%s" % it or old[0][1]):    # (a label written over is gone, as it should be)
            return
        self.chose[p.id, it] = self.rnd.choice(("main", "mentioned"))
        _label(p, name, "%d|%s" % it, self.chose[p.id, it], pas)
        if it not in self.made:
            self.made.append(it)
            self.meet()
        self.log.append((p.name, "labels", *it, name))

    def review(self, p) -> None:
        rows = self.rows(p)
        if not rows:
            return
        r = self.rnd.choice(rows)
        word = self.rnd.choice(("accept", "change", "clear") + (("reject",) if "reject" in self.does else ()))
        if r[4] and word != "clear" or r[2] not in self.codes(p) and "reject" not in self.does:
            return
        i, uid = r[3].split("|")
        it = (int(i), uid)
        if (p.id, it, word) in self.words:      # (the same word twice within one second is one word)
            return
        self.words.add((p.id, it, word))
        with p:
            # (a choice of one's own on a colleague's label does not keep their note, by which this model knows the label: it is given again)
            profile.set_label(p.ws, r[0], word, relevance="mentioned" if word == "change" else None, note=r[3] if word == "change" else None)
        if word == "change":        # (a choice of one's own, not a review)
            self.chose[p.id, it] = "mentioned"
        else:
            self.said[p.id, it] = None if word == "clear" else word
        if word == "reject":
            self.rejected.add(it)
        self.log.append((p.name, word, *it, r[2]))

    def save(self, p, codes: list[dict], merges=()) -> None:
        with p:
            codebooks.save(p.ws, "cb", {**codebooks.state_of(p.ws, "cb"), "codes": codes}, merges=list(merges))

    def change(self, p) -> None:
        if self.has[p.name] != self.last:
            return
        rnd, now = self.rnd, copy.deepcopy(self.now)
        names, into, gone = now["names"], now["into"], now["gone"]
        with p:
            cur = codebooks.state_of(p.ws, "cb")["codes"]
        by = {c["code"]: c for c in cur}
        have, free = sorted(by), [n for n in NAMES if n not in by]
        ops = ["rename", "rename", "swap", "add", "merge", "undo", "undo2", "cycle"]
        ops += ["remove"] * ("remove" in self.does) + ["restore"] * 2 * ("restore" in self.does)
        op = rnd.choice(ops)
        a = rnd.sample(have, len(have))
        uid = [by[n]["uid"] for n in a]
        try:
            if op in ("rename", "swap", "cycle"):
                to = {"rename": [rnd.choice(free)] if free and op == "rename" else [], "swap": a[1::-1] if len(a) > 1 else [],
                      "cycle": [a[1], a[2], a[0]] if len(a) > 2 else []}[op]
                for old, u, new in zip(a, uid, to):
                    by[old]["code"] = names[u] = new
                if not to:
                    return
                self.save(p, cur)
            elif op == "add" and free:
                new = rnd.choice(free)
                self.save(p, cur + [_code(new)])
                names[self.codes(p)[new]] = new
            elif op in ("merge", "remove") and len(a) > 2:
                self.save(p, [c for c in cur if c["code"] != a[0]], [{"from": uid[0], "into": uid[1]}] if op == "merge" else ())
                gone[uid[0]] = names.pop(uid[0])
                if op == "merge":
                    into[uid[0]] = uid[1]
            elif op in ("undo", "undo2"):
                pool = [u for u in gone if u in into]
                if not pool or op == "undo2" and not free:
                    return
                u = rnd.choice(pool)
                new = rnd.choice(free) if op == "undo2" else gone[u]
                if new in by:
                    return
                self.save(p, cur + [{**_code(new), "uid": u}])
                names[u] = new
                gone.pop(u)
                into.pop(u, None)
            elif op == "restore":
                now = self.restore(p)
                if not now:
                    return
            else:
                return
        except ValueError as e:      # a name that labels wait under
            self.log.append((p.name, op, "refused", str(e)[:90]))
            return
        assert {u: n for n, u in self.codes(p).items()} == now["names"], self.told()
        self.changed(p, now)
        self.note(p, op, a, now)

    def restore(self, p) -> dict | None:
        """An earlier version, where the model can say what it means: a code that comes or goes, and none that is gone another way."""
        with p:
            versions = codebooks._versions(p.ws, "cb")
            if not versions:
                return None
            v = self.rnd.choice(versions)["version_id"]
            names = {c["uid"]: c["code"] for c in codebooks._load_version(p.ws, "cb", v)[1]["codes"]}
        then = [x for x in self.past if x["names"] == names]
        if not then or any(x["into"] != then[0]["into"] for x in then) or names == self.now["names"]:
            return None
        then, now = then[0], self.now
        every = list(dict.fromkeys([*now["names"], *now["gone"]]))
        for u in every:
            was, is_ = u in then["names"], u in now["names"]
            if not was and (is_ and then["into"].get(u, u) not in {u, *then["names"]} or not is_
                            and (then["into"].get(u) != now["into"].get(u))):
                return None
        # (a code that was plainly removed and comes back does not come back in every copy: its removal was not undone by a change of
        # the list, as a merge is)
        if any(u in names and u not in now["into"] for u in now["gone"]):
            return None
        with p:
            history.restore(p.ws, "codebook", "cb", v)
        return {"names": names, "into": then["into"], "gone": {u: now["names"].get(u) or now["gone"][u] for u in every if u not in names}}

    def answer(self, p) -> None:
        if _offered(p):
            follow = not ("keep mine" in self.does and self.rnd.random() < .4)
            _answer(p, follow)
            self.kept |= not follow
            self.note(p, "follows" if follow else "keeps")

    def exchange(self, p) -> None:
        if "folder" in self.does or "folder and zip" in self.does and self.rnd.random() < .5:
            self.round(p)
        elif "old files" in self.does:
            others = [i for i, x in enumerate(self.files) if x[0] is not p]
            if self.rnd.random() < .5 or not self.files:
                self.send(p)
            elif others:
                self.take(p, self.rnd.choice(others))
        else:
            q = self.rnd.choice([q for q in self.people if q is not p])
            n = self.send(p)
            with self.clock[q.name]:
                self.take(q, n)

    # ---- the end: everyone has everything
    def everyone(self) -> None:
        if "folder" in self.does or "folder and zip" in self.does and self.rnd.random() < .5:
            for p in self.people * 2:
                with self.clock[p.name]:
                    self.round(p)
            return
        for a, b in self.rnd.sample(list(itertools.permutations(self.people, 2)), 6):
            with self.clock[a.name]:
                n = self.send(a)
            with self.clock[b.name]:
                self.take(b, n)
                if self.rnd.random() < .5:
                    self.answer(b)

    def finish(self) -> None:
        for rounds in (3, 2, 1):
            for _ in range(rounds):
                self.everyone()
            for p in self.people if rounds > 1 else ():
                with self.clock[p.name]:
                    self.answer(p)
        for p in self.people:
            self.check(p)

    def told(self) -> str:
        return "\n" + "\n".join(map(str, self.log))

    def check(self, p) -> None:
        names, rows = self.now["names"], self.rows(p)
        at = {u: n for n, u in self.codes(p).items()}
        assert at == names, f"{p.name}: the codebook{self.told()}"
        assert not _offered(p) and _names(p) == set(names.values()), self.told()
        stands = [(i, names[self.root(u)], (i, u)) for i, u in self.made if self.root(u) in names]
        no = {(i, n) for i, n, it in stands if it in self.rejected}
        with p:
            got = sorted((self.pages.index(r["passage_id"]), r["code"]) for r in profile.effective(p.ws, "cb")
                         if r["code"] in names.values())
            words = [tuple(r) for r in p.ws.query(
                "SELECT COALESCE(r.person_id, ?), l.reason, r.decision, json_extract(r.proposed, '$.merged_from'), l.label_id FROM reviews r "
                "LEFT JOIN labels l ON l.label_id=r.item_id WHERE r.item_kind='label' ORDER BY r.decided_at, r.review_id", (p.id,))]
        assert len(got) == len(set(got)), f"{p.name}: counted twice{self.told()}"
        may = {(i, n) for i, n, _it in stands}
        must = set() if self.kept else may - no       # (labels kept under an old name count nowhere, by their maker's own choice)
        assert must <= set(got) <= may, f"{p.name} counts {got}, not {sorted(may)}{self.told()}"
        # (a label kept under an old name can lack its note: that is its maker's, whose own copy has it under the new one)
        assert None not in [w[4] for w in words], f"{p.name}: a review of no label{self.told()}"
        # A label whose code was never one with another label's on that page says itself what it is of: which row it is, and whose
        # word is on it. (Of two that met, the words of one stand for both.)
        alone = [it for it in self.made if it not in self.met]
        for it in alone:
            mine = [r for r in rows if r[3] == "%d|%s" % it]
            assert mine, f"{p.name}: the label {it} is lost{self.told()}"
            if not self.kept and self.root(it[1]) in names:
                assert [r[2] for r in mine if r[2] in names.values()] == [names[self.root(it[1])]], f"{p.name}: {it}{self.told()}"
        with p:
            held = {(who, r[3]): c["v"][0] for lid, cs in choices.raw(p.ws._conn(), "cb").items() for r in rows if r[0] == lid
                    for who, c in choices.cleaned(cs).items()}
        for (who, it), word in self.chose.items():
            if it in alone:
                assert held.get((who, "%d|%s" % it)) == word, f"{p.name}: {who} chose {word} for {it}{self.told()}"
        last = {(who, note): word for who, note, word, merged, _lid in words if not merged}
        for (who, it), word in self.said.items():
            if it in alone:
                assert last.get((who, "%d|%s" % it)) == word, f"{p.name}: {who} said {word} of {it}{self.told()}"
        assert not self.now["gone"] or not [r for r in rows if r[2].startswith("~")], f"{p.name}: a made-up name{self.told()}"


def run(people_, seed: int, mp, shared) -> None:
    team = Team(people_, seed, mp, shared)
    for _ in range(STEPS):
        team.step()
    team.finish()


@pytest.mark.parametrize("seed", [*FOUND, *(kind + FIRST + i for kind in KINDS for i in range(SEEDS))])
def test_whatever_the_order_every_label_counts_once_under_its_code(abc, monkeypatch, shared_dir, seed):  # noqa: F811
    run(abc, seed, monkeypatch, shared_dir)
