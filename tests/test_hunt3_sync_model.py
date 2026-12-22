"""Random programs of a team that works on one check, or one set of themes, set against a small model of the rules that the
manual gives (docs/manual/how-two-copies-come-together.md). The model knows only what people did, never what the code says.

Anna makes the check. Three or four people then change their check or a version that waits beside it, judge an excerpt, remove
a waiting version, have work under way, and exchange files (any file, in any order) or sync through a shared folder. At the end
all work is done and everybody takes everything until nothing changes. Then, in every copy (`Team.wrong`):

- LOST: a version that no other was built on is there, unless this person removed it (nobody else's removal counts);
- TWICE: each version is there once; STALE: one that another was built on is gone, unless it is the check or this person's own;
- CHECK: the check is what the maker's check is, or this person's own change of it;
- NAME: each waiting version is named after whoever made it; BACK: a version this person removed stays away;
- WORD: each colleague's last judgement stands on every version; and the copies settle.

A program is a line of steps, so that a failing one can be kept (`KEPT`): `A!` Anna sends a file (they are numbered from 0),
`B<0` Ben takes file 0, `B=` Ben syncs with the folder, `B*` Ben changes his check, `B*c1` the version c1 that waits in his
copy, `B-c1` he removes it, `B+c1` work on it begins, `B.` his work is done, `B?c1:refutes` he judges it (`:` takes it back).
A change makes a version named after its maker's letter and the number of the change.

4 programs on this computer, 42 in CI (`CI` set), 300 with `ENLENS_LONG_RANDOM=1`; `ENLENS_SYNC_SEEDS`, `ENLENS_SYNC_STEPS`
and `ENLENS_SYNC_FIRST_SEED` set each. A failure prints the program."""
from __future__ import annotations

import json
import os
import random
import secrets
import uuid
import zipfile

import pytest

from enlens_claims import claimcheck, sharing, sync, themes
from enlens_claims.llm import BaselineBackend
from enlens_claims.sync import folder
from owner_more_helpers import join_zip, small_project
from test_authorship import _forge
from test_hunt15_merge import _theme_run
from test_owner_random import Fixed

LONG = os.environ.get("ENLENS_LONG_RANDOM") == "1"
SEEDS = int(os.environ.get("ENLENS_SYNC_SEEDS") or (300 if LONG else 42 if os.environ.get("CI") else 4))
STEPS = int(os.environ.get("ENLENS_SYNC_STEPS") or 18)
FIRST = int(os.environ.get("ENLENS_SYNC_FIRST_SEED") or 0)
NAMES = ("Anna", "Ben", "Carol", "Dave")
CLAIM = "Seawater desalination adds little to the cost of hydrogen."

# what a program is made of: how many people, and: folder (else zips), themes (else a check), wait (waiting versions are changed),
# judge, remove, work, one (Ben and Carol are one person's two accounts), old (Ben's files come from an ENLENS that gives no marks)
KINDS = [(4, "folder wait"), (3, "wait remove judge"), (4, "folder wait remove judge"), (4, "work"), (3, "folder themes wait remove"),
         (4, "wait themes"), (4, "folder judge"), (3, "judge"), (4, "folder work wait"), (4, "one judge"), (4, "folder themes work"),
         (3, "old judge"), (3, "wait work remove"), (4, "folder one wait")]


class Team:
    def __init__(self, tmp, mp, n: int, flags: str, order: str = ""):
        self.flags, self.log, self.files, self.t = set(flags.split()), [], [], 0
        ids = [f"p{i:012x}" for i in range(1, n + 1)]  # (a folder's parts are read in the order of the people's ids)
        order = order or "ABCD"[:n]
        self.p = [Fixed(tmp, x, mp, ids[order.index(x[0])]) for x in NAMES[:n]]
        self.who = {p.id: i for i, p in enumerate(self.p)}
        small_project(self.p[0], tmp / "proj0", keys=("desalination", "jobs"))
        for i, p in enumerate(self.p[1:], 1):
            join_zip(p, self.p[0], tmp / f"proj{i}")
        self.kind = "themes" if "themes" in self.flags else "check"
        a = self.p[0]
        with a:
            self.key = _theme_run(a.ws) if self.kind == "themes" else \
                claimcheck.check_hypothesis(a.ws, CLAIM, BaselineBackend(), "baseline", k=2)
            sharing.share(a.ws, [{"kind": self.kind, "key": self.key}])
            if "one" in self.flags:
                with a.ws.connect() as cx:
                    cx.execute("INSERT INTO roles(person, by, owner_seq, n, role, same_as) VALUES (?, ?, 1, 9, 'member', ?)",
                               (self.p[2].id, a.id, self.p[1].id))
        self._say(0, self.key, "a0")
        self.built_on: dict[str, str | None] = {"a0": None}
        self.author = {"a0": 0}
        self.own: dict[int, str] = {0: "a0"}      # who changed their check: what it says since
        self.removed: dict[int, set[str]] = {}
        self.word: dict[int, tuple] = {}          # each person's last judgement: (verdict, comment)
        self.tmp = tmp
        if "folder" in self.flags:
            (tmp / "team").mkdir()
            for p in self.p:
                with p:
                    folder.set_folder(p.ws, str(tmp / "team"))

    # ---- what a copy says -----------------------------------------------------------------------------------------------------
    def _say(self, i: int, key: str, text: str) -> None:
        sql = "UPDATE hypotheses SET note=? WHERE hyp_id=?" if self.kind == "check" else "UPDATE themes SET name=? WHERE run_id=?"
        with self.p[i], self.p[i].ws.connect() as cx:
            cx.execute(sql, (text, key))

    def held(self, i: int) -> dict[str, tuple[str, int | None]]:
        """{the unit: (the version it is, whose the copy says it is; None for the check)}."""
        with self.p[i]:
            cx = self.p[i].ws._conn()
            says = dict(cx.execute("SELECT hyp_id, note FROM hypotheses" if self.kind == "check" else
                                   "SELECT run_id, name FROM themes GROUP BY run_id").fetchall())
            by = {k: c["name"] for k, c in sync.copies_of(self.p[i].ws, self.kind, settled=True).items()}
        return {k: (t, None if k == self.key or k not in by else i if by[k] == "you" else NAMES.index(by[k]))
                for k, t in says.items()}

    def _unit(self, i: int, text: str) -> str:
        return next((k for k, (t, _w) in self.held(i).items() if t == text), self.key if not text else "")

    def before(self, text: str) -> set[str]:
        out: set[str] = set()
        while (text := self.built_on[text]) is not None:
            out.add(text)
        return out

    def _show(self, i: int) -> str:
        h = self.held(i)
        rest = sorted(f"{t} ({'?' if w is None else NAMES[w]})" for k, (t, w) in h.items() if k != self.key)
        return " | ".join([h.get(self.key, ("nothing", None))[0], *rest])

    # ---- the steps ------------------------------------------------------------------------------------------------------------
    def do(self, step: str):
        i, what, rest = "ABCD".index(step[0]), step[1], step[2:]
        p, rep = self.p[i], None
        if what == "!":
            f = p.send()
            if i == 1 and "old" in self.flags:
                f = _older(f)
            self.files.append((i, f))
        elif what == "<":
            rep = p.bring_in(self.files[int(rest)][1])
        elif what == "=":
            with p:
                rep = folder.sync_now(p.ws)
            assert not [x for x in rep["problems"] if x["kind"] != "documents"], rep["problems"]
        elif what == "*":
            key = self._unit(i, rest)
            was, new = self.held(i)[key][0], f"{'abcd'[i]}{len(self.author)}"
            self._say(i, key, new)
            self.built_on[new], self.author[new] = was, i
            if key == self.key:
                self.own[i] = new
        elif what == "-":
            with p:
                (claimcheck.delete_hypothesis if self.kind == "check" else themes.delete_run)(p.ws, self._unit(i, rest))
            self.removed.setdefault(i, set()).add(rest)
        elif what == "+":
            key = self._unit(i, rest)
            with p, p.ws.connect() as cx:
                part = key if self.kind == "themes" else \
                    cx.execute("SELECT claim_id FROM user_claims WHERE hyp_id=?", (key,)).fetchone()[0]
                task = f"check:{part}:r9" if self.kind == "check" else f"theme:{part}:9"
                cx.execute("INSERT OR IGNORE INTO tasks(task_id, kind, model, payload_json, status, queued) VALUES "
                           "(?, ?, 'm', '{\"passages\": []}', 'pending', 1)", (task, task.split(":")[0]))
        elif what == ".":
            with p, p.ws.connect() as cx:
                cx.execute("DELETE FROM tasks WHERE queued=1 AND status='pending'")
        elif what == "?":
            text, _, verdict = rest.partition(":")
            self.t += 1
            note = f"word {self.t}" if verdict else None
            with p:
                c, pg = p.ws._conn().execute(
                    "SELECT subject_id, passage_id FROM verifications WHERE subject_id=(SELECT claim_id FROM user_claims "
                    "WHERE hyp_id=?) ORDER BY passage_id", (self._unit(i, text),)).fetchone()
                claimcheck.set_judgement(p.ws, c, pg, verdict or None, note=note)
                with p.ws.connect() as cx:  # (one clock, that goes on)
                    cx.execute("UPDATE judgements SET at=? WHERE claim_id=? AND person_id=? AND passage_id=?",
                               (f"2026-01-01T00:{self.t // 60:02}:{self.t % 60:02}.000000+00:00", c, p.id, pg))
            self.word[i] = (verdict or None, note)
        self.log.append(f"{step:14}{self._show(i)}")
        return rep

    def random_step(self, rnd: random.Random) -> str | None:
        f, i = self.flags, rnd.randrange(len(self.p))
        me, held = "ABCD"[i], self.held(i)
        waiting = sorted(t for k, (t, _w) in held.items() if k != self.key)
        texts, x = sorted(t for t, _w in held.values()), rnd.random()
        if x < .32:
            if "wait" in f and waiting and rnd.random() < .4:
                return f"{me}*{rnd.choice(waiting)}"
            return f"{me}*" if self.key in held else None
        if x < .50 and "folder" not in f:
            return f"{me}!"
        if x < .58 and "judge" in f and held:
            return f"{me}?{rnd.choice(texts)}:{rnd.choice(['supports', 'refutes', ''])}"
        if x < .63 and "remove" in f:
            # (not the maker's, where theirs is the check: a check removed for good is no part of this model)
            gone = [t for t in waiting if self.key in held and (self.author[t] != 0 or i in self.own)]
            return f"{me}-{rnd.choice(gone)}" if gone else None
        if x < .72 and "work" in f and held:
            return f"{me}+{rnd.choice(texts)}" if rnd.random() < .6 else f"{me}."
        if "folder" in f:
            return f"{me}="
        n = rnd.randrange(len(self.files)) if rnd.random() < .5 else len(self.files) - 1
        return f"{me}<{n}" if self.files[n][0] != i else None

    def everybody_takes_everything(self, rnd: random.Random) -> bool:
        """Until nothing changes; whether it came to that."""
        self.log.append("everybody takes everything")
        n, last = range(len(self.p)), None
        if "work" in self.flags:
            for i in n:
                self.do("ABCD"[i] + ".")
        for _ in range(7):
            now = [sorted(self.held(i).items()) for i in n], [sorted(self.words(i).items(), key=str) for i in n]
            if now == last:
                return True
            last = now
            if "folder" in self.flags:
                order = [*n] * 2
                rnd.shuffle(order)
                for i in (*order, *n):
                    self.do("ABCD"[i] + "=")
                continue
            first = len(self.files)
            for i in n:
                self.do("ABCD"[i] + "!")
            order = [(i, first + j) for i in n for j in n if i != j]
            rnd.shuffle(order)
            for i, f in order:
                self.do(f"{'ABCD'[i]}<{f}")
        return False

    # ---- the rules ------------------------------------------------------------------------------------------------------------
    def words(self, i: int) -> dict[tuple[str, int], tuple]:
        """{(version, person): their judgement on it}."""
        held = self.held(i)
        with self.p[i]:
            return {(held[h][0], self.who[w]): (v, n) for h, w, v, n in self.p[i].ws._conn().execute(
                "SELECT u.hyp_id, j.person_id, j.verdict, j.note FROM judgements j JOIN user_claims u ON u.claim_id=j.claim_id")}

    def wrong(self) -> list[str]:
        bad = []
        newest = {t for t in self.author if t not in self.built_on.values()}
        for i, p in enumerate(self.p):
            held, own, gone = self.held(i), self.own.get(i), self.removed.get(i, set())
            texts, check = [t for t, _w in held.values()], held.get(self.key, ("nothing", None))[0]
            for t in sorted(newest - set(texts) - gone):
                bad.append(f"LOST: {p.name} has no {t}")
            for t in sorted({t for t in texts if texts.count(t) > 1}):
                bad.append(f"TWICE: {p.name} has {t}")
            for t in sorted(set(texts) - newest - {check}):
                if self.author[t] != i:
                    bad.append(f"STALE: {p.name} still has {t}")
            for t in sorted(set(texts) & gone):
                bad.append(f"BACK: {p.name} removed {t}")
            if check != (own or self.own[0]) and not (own and check == self.own[0] and own in self.before(check)):
                bad.append(f"CHECK: {p.name}'s is {check}, not {own or self.own[0]}")
            for k, (t, w) in held.items():
                if k != self.key and w != self.author[t]:
                    bad.append(f"NAME: {p.name} has {t} as {'no one' if w is None else NAMES[w]}'s")
            words = self.words(i)
            for j, said in self.word.items():
                for t in sorted(set(texts)) if i != j else ():
                    if words.get((t, j), (None, None)) != said:
                        bad.append(f"WORD: {p.name} has {words.get((t, j))} of {NAMES[j]} on {t}, not {said}")
        return bad


def _older(f):
    """The file, as an ENLENS version writes it that does not say whose a version is."""
    out = _forge(f, f.with_name(f"old-{f.name}"), ("DELETE FROM sync_seen WHERE kind LIKE 'from:%' OR kind LIKE 'said:%'", ()))
    with zipfile.ZipFile(out) as zf:
        parts = {n: zf.read(n) for n in zf.namelist()}
    parts["bundle.json"] = json.dumps({**json.loads(parts["bundle.json"]), "sync_format": 4}).encode()
    with zipfile.ZipFile(out, "w") as zf:
        for n, data in parts.items():
            zf.writestr(n, data)
    return out


def _seeded(mp, seed: int) -> None:
    """The ids ENLENS makes are the same in every run of a program."""
    ids = random.Random(seed)
    mp.setattr(uuid, "uuid4", lambda: uuid.UUID(int=ids.getrandbits(128), version=4))
    mp.setattr(secrets, "token_hex", lambda n=32: "%0*x" % (2 * n, ids.getrandbits(8 * n)))


def _judge(team: Team, rnd: random.Random) -> None:
    settled = team.everybody_takes_everything(rnd)
    bad = team.wrong() + ([] if settled else ["the copies do not settle"])
    if bad:
        print("\n".join(team.log))
        pytest.fail("; ".join(bad), pytrace=False)


@pytest.mark.parametrize("seed", range(FIRST, FIRST + SEEDS))
def test_a_team_at_work_on_one_check(tmp_path, monkeypatch, seed):
    n, flags = KINDS[seed % len(KINDS)]
    _seeded(monkeypatch, seed)
    rnd = random.Random(seed)
    team = Team(tmp_path, monkeypatch, n, flags, "".join(rnd.sample("ABCD"[:n], n)))
    print(f"seed {seed}: {n} people, {flags}")
    send = "=" if "folder" in team.flags else "!"
    team.do("A" + send)
    for who in "BCD"[:n - 1]:
        if rnd.random() < .5:
            team.do(who + ("=" if send == "=" else "<0"))
    for _ in range(STEPS):
        step = team.random_step(rnd)
        if step:
            team.do(step)
    _judge(team, rnd)


# programs that ended wrong once: (what it showed, people, what it is made of, the order in which a folder's parts are read, steps)
KEPT = [
    # Ben changed his own check and also the version of Carol's that waits beside it: neither was built on the other
    ("both of one persons versions stay", 3, "folder", "CAB", "A= B= C= C* C= B* B= C= B*c1 B= B* B= C= A= B="),
    # Dave joins a folder where Ben's version stands in his own part and, unchanged, in Carol's
    ("a newcomer gets each version once", 4, "folder", "CBAD", "A= B= C= B* B= C= D="),
    # Anna's file holds her version and the one that stands in for it, which was built on hers
    ("the makers version takes its place", 3, "", "", "A! C<0 C* C! A<1 B<1 A! B<2"),
    ("the makers version takes its place in a folder", 3, "folder", "CBA", "A= C= C* C= A= B= A= B="),
    ("another stand-in and a version built on the makers", 4, "", "", "A! C<0 D<0 D* C* C! A<1 D! B<2 A! B<3"),
    # Ben removes his copy of Carol's version: that is no word on what Anna gets
    ("someone elses removal of a copy", 3, "", "", "A! B<0 C<0 B* C* C! B<1 B-c2 B! A<2 A<1"),
    ("someone elses removal of a copy in a folder", 3, "folder", "BCA", "A= B= C= B* C* C= B= B-c2 B= A= C= A="),
    # Anna removes her copy of Ben's version, which Carol then changes: that is another version, and in no copy withdrawn
    ("a copy that was removed holds another version since", 3, "", "", "A! B<0 C<0 B* B! A<1 C<1 A-b1 C*b1"),
    ("the maker removes her copy of someone elses version", 3, "folder", "", "A= B= C= B* B= A= C= A-b1 A= C*b1"),
    # Anna changes the version that waits beside her check: that is not her check, whichever file comes first
    ("the makers check is what she has as the check", 3, "", "", "A! C<0 B<0 C* C! A<1 A*c1 A! B<2 A* A! B<3 B<2"),
    ("the makers check comes before the version she changed", 3, "", "", "A! C<0 C* C! A<1 A*c1 A! A* A! B<3 B<2 A* A! B<4"),
    ("a third person passes on what the maker made of a version", 4, "", "", "A! C<0 D<0 C* C! A<1 A*c1 A! D<2 D! B<3 C<2"),
    ("a version she changed where it had been removed", 3, "folder", "", "A= B= C= C* C= A= B= B-c1 A*c1"),
    # Ben, on an ENLENS that gives no marks, passes Carol's version on; then her own file comes
    ("a version gets its makers name", 3, "old", "", "A! C<0 C* C! B<1 B! A<2 A<1"),
]


@pytest.mark.parametrize("themes_", ["", "themes"])
@pytest.mark.parametrize("what, n, flags, order, steps", KEPT, ids=[k[0].replace(" ", "-") for k in KEPT])
def test_a_program_that_once_ended_wrong(tmp_path, monkeypatch, what, n, flags, order, steps, themes_):
    _seeded(monkeypatch, 0 if themes_ else 1)  # (which of two versions is met first hangs on their ids)
    team = Team(tmp_path, monkeypatch, n, f"{flags} {themes_}", order)
    for step in steps.split():
        team.do(step)
    _judge(team, random.Random(1))


@pytest.mark.parametrize("themes_", ["", "themes"])
def test_the_makers_version_waits_for_work_to_end(tmp_path, monkeypatch, themes_):
    """Carol's c1 stands in for Ben and work runs on it when Anna's a0 comes, and then Dave's d2, which was built on a0. When the
    work is done any file will do: a0 is the check."""
    _seeded(monkeypatch, 1)
    team = Team(tmp_path, monkeypatch, 4, f"work {themes_}")
    for step in "A! C<0 D<0 C* D* C! D! B<1 B+ B<0 B<2".split():
        team.do(step)
    assert team._show(1) == "c1 | a0 (Anna) | d2 (Dave)"
    for step in ("B.", "B<2"):
        team.do(step)
    assert team._show(1) == "a0 | c1 (Carol) | d2 (Dave)"
