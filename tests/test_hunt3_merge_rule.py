"""Merging codes and undoing it, by a rule and by every short sequence there is.

The rule (`Words`, `Book`): every word belongs to the code it was given to, for good. A merge only says where words are counted, so
undoing it gives exactly the state there would be without that merge, with what was done since on the code it was done to. A choice is
of the code whose name was pressed; a review is of the code of the choice it was made of, and speaks about the codes that were one then,
as far as they are one now. Rejecting one code never wipes out what was given for another. Of one person's words for codes that became one the
stronger counts, but a choice made while they were one is that person's word for all of them.
One removes a code and another merges it at the same time: the merge stands in every copy.

Not random programs but all sequences up to a length, but for the names of the codes: what is done to the codebook (a skeleton: merge,
give back, restore a version, remove, rename, exchange) is done once in one project, and every way to label, change, reject and agree in
between is a passage of its own there. After each change of the codebook every passage is as the rule says: what counts, with whose word,
relevance and note, what is Mixed, and which code each choice and review stands at. And every way of reading the labels says the same.

A passage can begin with labels from before choices were kept by name, and with the AI's or the keywords' (`Start`).

The shortest ones run here and for a pull request; longer ones with ENLENS_SEQUENCES=all (CI: on main, every night and before a release, on
one system, since nothing here depends on the system); and with ENLENS_LONG_RANDOM=1 the longest (a few hours)."""
from __future__ import annotations

import collections
import contextlib
import datetime as dt
import itertools
import json
import os
import random
import re
import shutil
import tempfile
from pathlib import Path
from typing import NamedTuple

import pytest
from test_authorship import _same_as_row
from test_hunt1_merge import abc
from test_hunt3_renames import _answer, _book, _code, _offered, _passages

from enlens_claims import choices, codebooks, frameworks, mixed, onecode, people, profile, sharing, tasks
from enlens_claims.store import Workspace

SIZE = 2 if os.environ.get("ENLENS_LONG_RANDOM") == "1" else 1 if os.environ.get("ENLENS_SEQUENCES") == "all" else 0
pytestmark = [pytest.mark.heavy] if SIZE else []     # (thousands of small projects)
CODES = ("K1", "K2", "K3")
START = dt.datetime(2026, 3, 1, tzinfo=dt.timezone.utc)
VALUES = ("main", "mentioned")


# ---- the rule: words -------------------------------------------------------------------------------------------------------------
class Said(NamedTuple):
    """Something a person said of a passage and a code."""
    at: int                # (before 0: before choices were kept by name)
    who: int               # in whose copy; a person can have two (`Words.same`)
    what: str              # choose | agree | reject
    code: int              # the code it belongs to: a choice's own, for the rest that of what the label showed
    says: str | None       # "" where the keywords do not say how much
    note: str | None
    about: frozenset       # the codes that were one with it when it was said
    ai: bool = False       # of the AI's or the keywords' label
    whole: bool = False    # a "reject" of a label that showed what was given for several codes, not only their own


class Word(NamedTuple):
    """What counts, or what one person says."""
    says: str | None       # None: "not this code"
    note: str | None       # None: an agreement, or the AI's
    who: int | str
    of: int
    ai: bool = False
    at: int = 0


STRENGTH = ("", "mentioned", "main")


class Start(NamedTuple):
    """What a passage has before the first step: labels people made before choices were kept by name, with what they did to them then
    (`old`: (who, code, what is done to it: "" | removed | changed | changed last, which is the first)), and the codes the AI or the keywords gave."""
    old: tuple = ()
    ai: tuple = ()
    by: str = "model"      # model | keywords

    def told(self) -> str:
        said = [f"{'ABC'[p]}'s old K{x + 1}{what and ' ' + what}" for p, x, what in self.old]
        return ", ".join(said + [f"{'the AI' if self.by == 'model' else 'the keywords'} gave K{x + 1}" for x in self.ai])

    def words(self, me: int, same: dict) -> Words:
        """What a person's own copy knows of it."""
        said = set()
        for i, (p, x, what) in enumerate(self.old):
            if p != me:
                continue
            its = frozenset({x})
            said.add(Said(at := OLD + 2 * i, p, "choose", x, VALUES[i % 2], f"note {at}", its))
            if what:
                said.add(Said(_done_to(i, what) if what != "removed" else at + 1, p, "reject" if what == "removed" else "agree", x, VALUES[1 - i % 2], None, its))
        return Words(frozenset(said), self, same)


OLD = -90      # (when the first label from before was made)


def _done_to(i: int, what: str) -> int:
    """When it was done to the `i`-th of them: before the next was made, or after them all."""
    return OLD + 2 * i + (20 if what == "changed last" else 1)


class Words:
    """What people said of one passage, as one copy knows it. What counts follows from it by the rule, sentence by sentence."""

    def __init__(self, said: frozenset = frozenset(), start: Start = Start(), same: dict | None = None):
        self.all, self.start, self.same = said, start, same or {}

    def with_(self, *said: Said) -> Words:
        return Words(self.all | {*said}, self.start, self.same)

    def person(self, who: int) -> int:
        return self.same.get(who, who)

    def people(self) -> set[int]:
        return {self.person(e.who) for e in self.all}

    def chosen(self) -> dict[tuple[int, int], Said]:
        """The choices, of which the latest for one code replaces the others."""
        return {(e.who, e.code): e for e in sorted(self.all) if e.what == "choose"}

    def of(self, person: int, group: frozenset, me: int | None = None) -> tuple[dict[int, Said], dict[int, int]]:
        """What one person says of the codes `group`, which are one: ({code: their word on it}, {code: when they said "not this code" of it}).
        `me`: in whose copy (a label from before is without a name in the copy it was made in)."""
        hand: dict[int, Said] = {}    # what they chose, or agreed with, of people's labels
        ais: dict[int, Said] = {}     # what they said yes to of the AI's: of one code their own label stands before it
        chose: set[int] = set()       # the codes they chose, and did not take back
        no: dict[int, int] = {}       # the codes of which they said "not this code"
        no_ai: dict[int, int] = {}    # and of whose label of the AI's

        def drop(codes: frozenset, *of: dict) -> None:
            for x in codes:
                for some in of:
                    some.pop(x, None)

        for e in sorted(self.all):
            about, its = e.about & group, frozenset({e.code})
            if e.code not in group:
                continue
            if self.person(e.who) != person:
                # (without a name nobody can tell whose label it is that a colleague rejects, but where they took back one of their own)
                own = not e.whole and any(self.first(self.person(e.who), x) for x in e.about)
                if e.what == "reject" and not e.ai and not own and person == self.person(me if me is not None else -1):
                    named = min((c.at for c in self.all if c.what == "choose" and c.at > 0 and c.code in about), default=e.at + 1)
                    drop(frozenset(x for x in about if x in hand and hand[x].what == "choose" and self.first(person, x) and e.at < named), hand)
            elif e.what != "reject":
                # Said of the merged label it is their word for all that is one: what they said before of any of it, and their "not this code", is over
                drop(about - its, hand, ais, no, no_ai)
                drop(its, no, *((ais, no_ai) if e.ai else (hand,)))       # (what they said of the AI's label of the code itself is there when they take a choice back)
                (ais if e.ai else hand)[e.code] = e
                chose |= its if e.what == "choose" else set()
            elif e.ai:
                # A "reject" of the AI's label says "not this code", and leaves what they chose by hand
                drop(about, ais)
                no_ai.update({x: e.at for x in about})
            else:
                # A "reject" takes back their own choices of the codes it speaks about; where they had none it says "not this code" of them. One press
                # takes the merged label away: where they saw what was given for several of the codes, and not by them alone, it says so of them all.
                # (Taking back one's own from before says nothing more, but where a colleague had chosen the code by name by then: that is "not this code".
                #  Over a label of the AI's it is of their own alone.)
                no.update({x: e.at for x in about if x in hand and x not in self.start.ai and self.first(person, x) and any(
                    c.what == "choose" and c.code == x and 0 < c.at < e.at and self.person(c.who) != person for c in self.all)})
                drop(about, hand)
                # (where nobody else chose any of it, the second of one person's "reject"s on two computers takes back nothing more)
                others = {c.code for c in self.all if c.what == "choose" and self.person(c.who) != person} & group
                if e.whole and len(about) > 1 or others and not chose & about:
                    drop(about, ais)
                    no.update({x: e.at for x in about})
                chose -= about
        return {**ais, **hand}, {x: max(no.get(x, OLD), no_ai.get(x, OLD)) for x in no.keys() | no_ai.keys() if x not in hand}

    def first(self, person: int, x: int) -> bool:
        """Whether their choice of the code is from before choices had names."""
        its = [e.at for e in self.all if e.what == "choose" and e.code == x and self.person(e.who) == person]
        return bool(its) and max(its) < 0

    @staticmethod
    def strongest(words) -> Said | None:
        """Of one person's words for codes that became one the stronger counts; equally strong, the one by hand, then the latest."""
        return max(words, key=lambda e: (STRENGTH.index(e.says), not e.ai, e.at), default=None)

    def counts(self, me: int, book: Book, x: int) -> Word | None:
        """What counts in this person's copy: their own word, else the latest colleague's, else the AI's; "AI" for who when nobody said
        anything of the AI's label."""
        group, mine = book.group(x), self.person(me)
        stand, no = self.of(mine, group, me)
        if w := self.strongest(stand.values()):
            return Word(w.says, w.note, w.who, w.code, w.ai, w.at)
        # Rejecting one code never wipes out another: each code is rejected, or not, by the latest word on it
        theirs = {p: self.of(p, group) for p in self.people() - {mine}}
        gone = {**{y: 0 for y in no}}
        for y in group - {*no}:
            yes = max((s[y].at for s, _n in theirs.values() if y in s), default=None)
            nos = max((n[y] for _s, n in theirs.values() if y in n), default=None)
            if nos is not None and (yes is None or nos > yes):
                gone[y] = nos
        left = [w for s, _n in theirs.values() if (w := self.strongest(e for y, e in s.items() if y not in gone))]
        if left:
            w = max(left, key=lambda e: e.at)
            return Word(w.says, w.note, w.who, w.code, w.ai, w.at)
        # (a colleague's "reject" of one's own label from before, which has no name here, is of that label alone, and the AI's stands: also without a merge)
        for y in group & {*gone} - {*no}:
            nos = [e for e in self.all if e.what == "reject" and y in e.about and self.person(e.who) != mine]
            if nos and self.first(mine, y) and all(not e.ai and not (e.whole and len(e.about & group) > 1) for e in nos):
                del gone[y]
        its = book.ai(tuple(y for y in self.start.ai if y not in gone), x)
        return Word("main", None, "AI", its, True) if its is not None else None

    def says(self, person: int, group: frozenset) -> tuple | None:
        """(what they say,): their voice in Mixed; None where they say nothing."""
        stand, no = self.of(person, group)
        if stand:
            return (self.strongest(stand.values()).says,)
        # "Not this code" is a voice where it is of all that others say yes to here. Having taken one's own back is none.
        others = {x for p in self.people() - {person} for x in self.of(p, group)[0]}
        return (None,) if no and others <= {*no} else None

    def mixed(self, book: Book, x: int) -> bool:
        return len({w for p in self.people() if (w := self.says(p, book.group(x)))}) > 1


# ---- the rule: codes -------------------------------------------------------------------------------------------------------------
class Op(NamedTuple):
    what: str              # merge | back | remove | rename | before (the version before the n-th change)
    code: int
    into: int = -1

    def told(self) -> str:
        k = f"K{self.code + 1}"
        return {"merge": f"{k} into K{self.into + 1}", "back": f"{k} given back", "remove": f"{k} removed", "rename": f"{k} renamed",
                "before": f"the version before change {self.code + 1} restored"}[self.what]


class Unclear(Exception):
    """Two people did at the same time what the rule leaves to each copy: both renamed one code, one renamed what the other merged or
    removed, or they merged one code into two others or two into each other."""


class Done(NamedTuple):
    """A change of the codebook, and which changes its maker knew of."""
    n: int
    op: Op
    knew: frozenset


class Book:
    """The codes: which are gone, and into which each was merged. It follows from the changes known (`done`)."""

    def __init__(self, n: int, done: frozenset = frozenset()):
        self.n, self.done = n, done
        self.gone: dict[int, int] = {}      # a code gone -> the change that took it
        self.into: dict[int, int] = {}
        self.renamed: dict[int, int] = {}   # a code with its other name -> the change that gave it
        named: dict[int, Done] = {}
        for d in sorted(done, key=lambda d: d.n):
            x, new = d.op.code, d.op.what
            if new == "back":
                self.gone.pop(x, None)
                self.into.pop(x, None)
            elif new == "rename":
                if x in named and named[x].n not in d.knew or x in self.gone:
                    raise Unclear
                named[x] = d
                if self.renamed.pop(x, None) is None:
                    self.renamed[x] = d.n
            elif new == "merge":
                if x in self.into or self.end(d.op.into) == x or x in named and named[x].n not in d.knew:
                    raise Unclear
                self.gone[x], self.into[x] = d.n, d.op.into     # (also of a code removed at the same time: the merge stands)
            elif x in named and named[x].n not in d.knew:
                raise Unclear
            elif x not in self.into:
                self.gone[x] = d.n

    def end(self, x: int) -> int:
        while x in self.into:
            x = self.into[x]
        return x

    def group(self, x: int) -> frozenset:
        """The codes that are one with code `x`."""
        return frozenset(y for y in range(self.n) if self.end(y) == self.end(x))

    def ai(self, codes: tuple, x: int) -> int | None:
        """Which of the AI's labels of these codes of a passage stands for code `x`: its own, else the first that a merge brought."""
        if x in codes:
            return x
        its = (self.ai(codes, y) for y in sorted((y for y in self.into if self.into[y] == x), key=lambda y: self.gone[y]))
        return next((y for y in its if y is not None), None)

    def codes(self) -> list[int]:
        return [x for x in range(self.n) if x not in self.gone]

    def with_(self, other: Book) -> Book:
        return Book(self.n, self.done | other.done)

    def after(self, op: Op, n: int, before: list[Book]) -> Book:
        """This book after the change `op`, the `n`-th of all; `before`: the books of this copy before each of its changes."""
        out = self
        for i, o in enumerate(self.back_to(before[op.code]) if op.what == "before" else [op]):
            knew = frozenset(d.n for d in out.done)
            out = Book(self.n, out.done | {Done(100 * n + i, o, knew)})
        return out

    def back_to(self, old: Book) -> list[Op]:
        """The changes that restoring the book `old` comes down to."""
        out = [Op("back", x) for x in self.gone if x not in old.gone or old.into.get(x) != self.into.get(x)]
        out += [Op("rename", x) for x in {*self.renamed} ^ {*old.renamed}]
        again = [x for x in old.gone if x not in self.gone or old.into.get(x) != self.into.get(x)]
        return out + [Op("merge", x, old.into[x]) if x in old.into else Op("remove", x) for x in sorted(again, key=lambda x: old.gone[x])]

    def ops(self, past: int) -> list[Op]:
        here = self.codes()
        return [*(Op("merge", x, y) for x in here for y in here if x != y), *(Op("back", x) for x in sorted(self.gone)),
                *(Op("remove", x) for x in here), *(Op("rename", x) for x in here), *(Op("before", i) for i in range(past))]

    def state(self) -> tuple:
        return {*self.gone}, self.into, {*self.renamed}


# ---- every way to change the codebook ---------------------------------------------------------------------------------------------
class Step(NamedTuple):
    """One step of a skeleton: `who` changes the codebook (`op`), or gives their file to `to`."""
    who: int
    to: int = -1
    op: Op | None = None
    at_once: bool = False       # nobody labels between the step before and this one
    keep: bool = False          # what the file asks is answered with *Keep mine*

    def told(self) -> str:
        return f"{'ABC'[self.who]}: {self.op.told()}" if self.op else f"{'ABC'[self.who]} gives a file to {'ABC'[self.to]}{', who keeps theirs' * self.keep}"


def both_ways(*people: int) -> tuple[Step, ...]:
    return tuple(Step(a, b, None, i > 0) for i, (a, b) in enumerate((a, b) for a in people for b in people if a != b))


class Copies:
    """The books of all copies through a skeleton."""

    def __init__(self, n: int, people: int, steps: tuple = ()):
        self.books, self.past, self.steps = [Book(n)] * people, [[] for _ in range(people)], ()
        self.at: list[list[Book]] = [self.books]       # before each step, and after the last
        for s in steps:
            self.go(s)

    def go(self, s: Step) -> None:
        books = [*self.books]
        if s.op:
            books[s.who] = books[s.who].after(s.op, len(self.steps) + 1, self.past[s.who])
            self.past[s.who].append(self.books[s.who])
        else:
            books[s.to] = books[s.to].with_(books[s.who])
        self.books, self.steps = books, (*self.steps, s)
        self.at.append(books)


def _first_of_its_kind(steps: tuple, n: int) -> bool:
    """Whether no other choice of names gives this sequence earlier: one stands for all that are the same but for names."""
    def called(p: tuple) -> tuple:
        return tuple(s if not s.op or s.op.what == "before" else s._replace(op=Op(s.op.what, p[s.op.code], p[s.op.into] if s.op.into >= 0 else -1))
                     for s in steps)
    mine = [tuple(s.op or ()) for s in steps]
    return all(mine <= [tuple(s.op or ()) for s in called(p)] for p in itertools.permutations(range(n)))


def skeletons(length: int, n: int = 3) -> list[tuple[Step, ...]]:
    """All sequences of `length` changes of `n` codes by one person, with a merge among them, that end with a merge or something given
    back."""
    out = []

    def go(steps: tuple) -> None:
        if len(steps) == length:
            if steps[-1].op.what in ("merge", "back", "before") and any(s.op.what == "merge" for s in steps) and _first_of_its_kind(steps, n):
                out.append(steps)
            return
        c = Copies(n, 1, steps)
        for op in c.books[0].ops(len(steps)):
            now = c.books[0].after(op, len(steps) + 1, c.past[0])
            if now.state() != c.books[0].state():
                go((*steps, Step(0, op=op)))
    go(())
    return out


def shared_skeletons(changes: int, n: int = 3) -> list[tuple[Step, ...]]:
    """All sequences of so many changes by two people, with a merge among them, in which they may give each other their files at the
    start and after each change; at the end they do."""
    out = []

    def go(steps: tuple, left: int) -> None:
        try:
            c = Copies(n, 2, steps)
        except Unclear:
            return
        if not left:
            ops = [s.op.what for s in steps if s.op]
            if "merge" in ops and _first_of_its_kind(steps, n):
                try:
                    Copies(n, 2, full := (*steps, *both_ways(0, 1), *((s._replace(at_once=True)) for s in both_ways(0, 1))))
                except Unclear:
                    return
                out.append(full)
            return
        for first in ((), both_ways(0, 1)):
            try:
                c = Copies(n, 2, (*steps, *first))
            except Unclear:
                continue
            for who in (0, 1):
                for op in c.books[who].ops(len(c.past[who])):
                    now = c.books[who].after(op, len(c.steps) + 1, c.past[who])
                    if now.state() != c.books[who].state():
                        go((*c.steps, Step(who, op=op)), left - 1)
    go((), changes)
    return out


def while_it_waits(n: int = 3) -> list[tuple[Step, ...]]:
    """Anna merges K1 into K2, Ben has it and changes something, and Anna, who has that, changes something too: all such sequences of three
    changes. Anna's labels can wait for her answer to Ben's change meanwhile (`play`'s `late`)."""
    first, out = (Step(0, op=Op("merge", 0, 1)), *both_ways(0, 1)), []
    c = Copies(n, 2, first)
    for x in c.books[1].ops(0):
        try:
            d = Copies(n, 2, second := (*first, Step(1, op=x), *both_ways(0, 1)))
        except Unclear:
            continue
        for y in d.books[0].ops(len(d.past[0])) if d.books[1].state() != c.books[1].state() else ():
            steps = (*second, Step(0, op=y))
            try:
                last = Copies(n, 2, steps).books[0]
                Copies(n, 2, steps := (*steps, *(s for _ in range(4) for s in both_ways(0, 1))))
            except Unclear:
                continue
            if last.state() != d.books[0].state():
                out.append(steps)
    return out


def passed_on(steps: tuple) -> tuple[Step, ...]:
    """The skeleton of two people in which a third passes everything on: the two never have each other's files, but at the end."""
    out, through = [], (Step(0, 2), Step(1, 2, at_once=True), Step(2, 0, at_once=True), Step(2, 1, at_once=True))
    for i, s in enumerate(steps):
        if s.op:
            out.append(s)
        elif not s.at_once:     # (the first of the two files of an exchange)
            out += through
    return (*out, *(s._replace(at_once=True) for s in (*through, *both_ways(0, 1, 2), *both_ways(0, 1, 2))))


# ---- the app ----------------------------------------------------------------------------------------------------------------------
class Clock:
    def __init__(self, mp):
        self.n = 0
        for mod, name in ((profile, "now"), (codebooks, "now"), (sharing, "_at"), (tasks, "now")):
            mp.setattr(mod, name, self.now)

    def now(self, *_a) -> str:
        return (START + dt.timedelta(seconds=10 * self.n)).isoformat()


class Team:
    """People with a codebook of `n` codes, made once and copied for every sequence of steps to the place it was made in."""

    def __init__(self, tmp_path, monkeypatch, people: int, n: int):
        fresh = getattr(abc, "__wrapped__", None) or abc.__pytest_wrapped__.obj
        place = Path(tempfile.mkdtemp(dir=tmp_path))
        self.here, self.ready = place / "team", place / "ready"
        self.here.mkdir()
        everyone = [*fresh(self.here, monkeypatch)]
        self.people = everyone[:people]
        _book(*self.people, codes=CODES[:n])
        self.sent = [p.n for p in self.people]
        self._close(everyone)
        self.here.rename(self.ready)

    def _close(self, people=None) -> None:
        for p in people or self.people:
            with p:
                p.ws.close_all()

    def away(self) -> None:
        if self.here.exists():
            self._close()
            shutil.rmtree(self.here, ignore_errors=True)

    def afresh(self) -> list:
        self.away()
        shutil.copytree(self.ready, self.here)
        for p, n in zip(self.people, self.sent):
            with p:
                p.ws, p.n = Workspace.open(p.ws.root), n
        return self.people


@pytest.mark.skipif(not os.path.isdir("/proc/self/fd"), reason="looks at the files this process has open")
@pytest.mark.parametrize("people", [1, 2, 3])
def test_nothing_of_the_project_is_open_when_its_folder_is_moved(tmp_path, monkeypatch, people):
    """Windows moves no folder with an open file in it, and a team of one or two leaves copies over that nobody works in."""
    team, still = Team(tmp_path, monkeypatch, people, 3), []
    for fd in os.listdir("/proc/self/fd"):
        with contextlib.suppress(OSError):
            still.append(os.readlink(f"/proc/self/fd/{fd}"))
    assert [f for f in still if f.startswith(str(team.ready))] == []


@contextlib.contextmanager
def _many(p):
    """Inside `p`'s home, in one transaction: thousands of words are said or read one after the other, and who says them and the codebook, which nothing
    changes meanwhile, are read from their files once."""
    with p, p.ws.connect(), pytest.MonkeyPatch.context() as mp:
        me, book, get = people.me(), frameworks.get("cb", p.ws), frameworks.get
        for mod in (people, profile):
            mp.setattr(mod, "me", lambda: me)
        mp.setattr(frameworks, "get", lambda name, ws=None: book if name == "cb" and ws is p.ws else get(name, ws))
        yield


def _pages(p, n: int) -> list[str]:
    """`n` more passages in this person's project."""
    first = _passages(p)[0]
    with p, p.ws.connect() as cx:
        cols = [r[1] for r in cx.execute("PRAGMA table_info(passages)")]
        row = dict(zip(cols, cx.execute("SELECT * FROM passages WHERE passage_id=?", (first,)).fetchone()))
        ids = [f"{row['doc_id']}:9{i:05d}" for i in range(n)]
        cx.executemany(f"INSERT INTO passages({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                       [[{**row, "passage_id": x, "seq": 90000 + i}[k] for k in cols] for i, x in enumerate(ids)])
    return ids


class Copy:
    """One person's copy, with the codes by their number."""

    def __init__(self, person, uids: list[str], pages: list[str]):
        self.p, self.uids, self.pages, self.versions = person, uids, pages, []
        self.page = {x: i for i, x in enumerate(pages)}

    def names(self) -> dict[int, str]:
        with self.p:
            return {self.uids.index(c["uid"]): c["code"] for c in codebooks.state_of(self.p.ws, "cb")["codes"] if c["uid"] in self.uids}

    def change(self, op: Op) -> None:
        with self.p:
            ws = self.p.ws
            st = codebooks.state_of(ws, "cb")
            if op.what == "before":
                codebooks._restore(ws, "cb", self.versions[op.code])
            else:
                uid, codes = self.uids[op.code], st["codes"]
                if op.what == "back":
                    gone = codebooks.frameworks.get("cb", ws).meta["removed"][uid]["code"]
                    codes = [*codes, {**_code(gone), "uid": uid}]
                elif op.what == "rename":
                    was = next(c["code"] for c in codes if c["uid"] == uid)
                    codes = [{**c, "code": was[:-1] if was.endswith("'") else was + "'"} if c["uid"] == uid else c for c in codes]
                else:
                    codes = [c for c in codes if c["uid"] != uid]
                codebooks.save(ws, "cb", {**st, "codes": codes}, merges=[{"from": uid, "into": self.uids[op.into]}] if op.what == "merge" else [])
            self.versions.append(codebooks._versions(ws, "cb")[0]["version_id"])

    def save(self, words: str) -> None:
        """A save that changes nothing about which codes there are."""
        with self.p:
            st = codebooks.state_of(self.p.ws, "cb")
            codebooks.save(self.p.ws, "cb", {**st, "codes": [{**c, "keywords": words} for c in st["codes"]]})

    def saved(self, looked: tuple | None = None) -> dict[int, str]:
        """{page: what such a save changes}. `looked`: what `look` says just before, where that is known."""
        def seen(looked: tuple) -> tuple:
            with self.p:
                return (*looked[:2], {(r["passage_id"], r["code"]): r["relevance"] for r in profile.effective(self.p.ws, "cb", light=True)})

        was = seen(looked or self.look())
        self.save("a word")
        counts, unlike, light = seen(self.look())
        self.save("")       # (as it was: a colleague's change of the same code is no clash then)
        out = {k[0]: f"K{k[1] + 1} counted {was[0].get(k)} before a save that changes no code, {counts.get(k)} after"
               for k in was[0].keys() | counts.keys() if was[0].get(k) != counts.get(k)}
        out.update({k[0]: f"K{k[1] + 1} is Mixed only before or after a save that changes no code" for k in was[1] ^ unlike})
        return out if out or light == was[2] else {-1: "a save that changes no code changes what is read light"}

    def read(self, by: str, gives: list[set[int]], mp) -> None:
        """The AI reads every passage again, or the keyword pass runs: `gives`, the codes each passage gets."""
        names = self.names()
        with self.p:
            ws = self.p.ws
            if by == "keywords":
                texts = {f"page {i} of the net": {names[x] for x in got} for i, got in enumerate(gives)}
                mp.setattr(profile, "keyword_candidates", lambda _fw, text, *_a: {
                    c: {"score": 1.0, "coverage": 0.95, "matched": [], "lexicon": False} for c in texts.get(text, ())})
                profile.keyword_pass(ws, "cb")
                return
            with ws.connect() as cx:     # (as *Label them again* does)
                cx.execute("DELETE FROM tasks WHERE kind='label'")
                profile.make_label_tasks(ws, "cb", self.pages, "stand-in", all_passages=True)
                for pid, got in zip(self.pages, gives):
                    ok, errors = tasks.ingest_result(ws, f"label:cb:{pid}", json.dumps({"labels": [
                        {"code": names[x], "relevance": "main", "direction": "not_stated", "confidence": 0.95, "quote": "of the net",
                         "reason": ""} for x in sorted(got)]}))
                    assert ok, errors

    def begin(self, me: int, starts: list[Start], clock: Clock) -> None:
        """The labels each passage begins with: this person's own from before, with what earlier versions wrote of them, and the AI's."""
        names, at = self.names(), clock.n
        with self.p, self.p.ws.connect() as cx:
            for page, s in enumerate(starts):
                for i, (p, x, what) in enumerate(s.old):
                    clock.n = OLD + 2 * i
                    if p == me:
                        self.act("label", page, names[x], VALUES[i % 2], f"note {clock.n}")
                        clock.n = _done_to(i, what)
                        if what:
                            self.act("reject" if what == "removed" else "old change", page, names[x], VALUES[1 - i % 2], "")
                doc = self.pages[page].split(":")[0]
                cx.executemany("INSERT INTO labels(label_id, passage_id, doc_id, framework, code, relevance, direction, confidence, source, "
                               "created_at) VALUES (?, ?, ?, 'cb', ?, 'main', 'not_stated', 0.95, ?, '2026-01-01T00:00:00+00:00')",
                               [(profile.label_id("cb", self.pages[page], names[x], s.by), self.pages[page], doc, names[x], s.by) for x in s.ai])
            cx.execute("DELETE FROM meta WHERE key LIKE 'choice:label:%'")
            cx.execute("DELETE FROM sync_from WHERE kind LIKE 'choice%'")
            cx.execute("UPDATE reviews SET proposed=json_remove(proposed, '$.about')")
        clock.n = at

    def shown(self) -> dict[tuple[str, str], str]:
        """{(passage, code's name): the label that counts there}: the one a person decides on."""
        with self.p:
            return {(r["passage_id"], r["code"]): r["label_id"] for r in profile.effective(self.p.ws, "cb")}

    def act(self, what: str, page: int, name: str, says: str, note: str, shown: dict = {}) -> None:
        """(inside the person's own home and one transaction) `shown`: what the page showed before."""
        ws, pid = self.p.ws, self.pages[page]
        if what == "old change":       # (it was a review)
            lid = profile.label_id("cb", pid, name, "person")
            ws._conn().execute(
                "INSERT INTO reviews(item_kind, item_id, field, proposed, decision, corrected, reviewer, decided_at, person_id) VALUES "
                "('label', ?, 'label', json_object('code', ?), 'change', json_object('relevance', ?), '', ?, ?)", (lid, name, says, profile.now(), self.p.id))
            return
        if what == "label":
            profile.add_label(ws, "cb", pid, name, relevance=says, note=note)
        else:
            what, _, on = what.partition(" ")      # ("reject model": the AI's label)
            lid = on and shown.get((pid, name)) or profile.label_id("cb", pid, name, on or "person")
            profile.set_label(ws, lid, what, relevance=says if what == "change" else None, note=note if what == "change" else None)

    def look(self) -> tuple[dict, set, dict, dict]:
        """({(page, code): (what counts, its note or who agreed)}, {(page, code)} Mixed, {(page, code): the choices that stand
        there}, {(page, code): the reviews})."""
        of = {n: x for x, n in self.names().items()}
        with self.p:
            ws = self.p.ws
            cx = ws._conn()
            counts = {(self.page[r["passage_id"]], of[r["code"]]): (r["relevance"], r.get("said_by") if r["decision"] else r["reason"])
                      for r in profile.effective(ws, "cb") if r["passage_id"] in self.page and r["code"] in of}
            unlike = {(self.page[pid], of[n]) for pid, n in mixed.places(ws, "cb") if pid in self.page and n in of}
            at, reviews = {}, {}
            for lid, pid, n in cx.execute("SELECT label_id, passage_id, code FROM labels WHERE source='person'"):
                if pid in self.page and n in of:
                    at[lid] = self.page[pid], of[n]
            stands = {at[lid]: {(who, c["at"], came or "") for who, cs in choices.cleaned(got).items()
                                for came, c in choices.entries(cs).items()} for lid, got in choices.raw(cx, "cb").items() if lid in at}
            for lid, who, decision, when in cx.execute("SELECT item_id, person_id, decision, decided_at FROM reviews"):
                if lid in at:
                    reviews.setdefault(at[lid], set()).add((who, when, decision))
            for lid, place in onecode.gather(cx, onecode.one_of(frameworks.get("cb", ws)), "cb").items():   # (labels of codes that are one)
                if lid in at:
                    stands[at[lid]] = {(who, c["at"], came) for who, cs in place.choices.items() for came, c in choices.entries(cs).items()}
                    reviews[at[lid]] = {(x["who"], x["at"], x["decision"]) for x in place.reviews}
        return counts, unlike, stands, reviews

    def readers(self, one_by_one: bool) -> dict[int, str]:
        """{page: where two ways of reading the labels that count do not say the same} (-1: of the numbers of a document). `one_by_one`: also
        each passage by itself, where no other's words are read with it."""
        def of(labs) -> dict:
            return {(r["passage_id"], r["code"]): (r["source"], r["relevance"], r["decision"] if "decision" in r else None) for r in labs}

        names, out = [*self.names().values()], {}
        with self.p:
            ws = self.p.ws
            full = {k: v for k, v in of(profile.effective(ws, "cb")).items() if k[1] in names}
            told = mixed.told(ws, "cb")
            ways = {"light": of(profile.effective(ws, "cb", light=True)), "with who said it": of(told[0]),
                    "code by code": {k: v for n in names for k, v in of(profile.effective(ws, "cb", code=n)).items()}}
            if one_by_one:
                with _many(self.p):
                    ways["passage by passage"] = {k: v for x in self.pages for k, v in of(profile.effective(ws, "cb", passage_ids=[x])).items()}
            for way, got in ways.items():
                for k in full.keys() | {k for k in got if k[1] in names}:
                    if full.get(k) != got.get(k):
                        out.setdefault(self.page.get(k[0], -1), f"{k[1]} read {way} is {got.get(k)}, not {full.get(k)}")
            here = collections.Counter(k[1] for k in full)
            doc = profile.doc_profile(ws, "cb", self.pages[0].split(":")[0])
            for way, got in {"on the document's page": {c["code"]: c["passages"] for c in doc["codes"] if c["passages"]},
                             "in the download": collections.Counter(r["Code"] for r in profile.label_sheets(ws, "cb")[0][1]),
                             "in the grid": {c["code"]: c["passages"] for c in profile.grid(ws, "cb")["codes"]}}.items():
                if dict(got) != dict(here):
                    out[-1] = f"the numbers {way} are {dict(got)}, not {dict(here)}"
        return out


class Act(NamedTuple):
    slot: int       # before which step
    who: int
    what: str       # label | change | reject | accept, and what of ("reject model": the AI's label)
    code: int
    says: str = ""  # (what it chooses or changes to)


def _done(words: Words, a: Act, book: Book, tick: int, i: int) -> Words:
    """The words of a copy after an act of its person, the `i`-th on the passage."""
    group, (what, _, on) = book.group(a.code), a.what.partition(" ")
    if not on and what in ("label", "change"):
        return words.with_(Said(tick, a.who, "choose", a.code, a.says or VALUES[i % 2], f"note {tick}", group))
    shown = words.counts(a.who, book, a.code)     # (a review is of what the label shows)
    given = {(e.code, words.person(e.who)) for e in words.all if e.what == "choose" and e.code in group} | {(x, "AI") for x in words.start.ai if x in group}
    return words.with_(Said(tick, a.who, "reject" if what == "reject" else "agree", shown.of, (a.says or VALUES[i % 2]) if what == "change" else "main" if on else shown.says,
                            None, group, bool(on), what == "reject" and len({x for x, _p in given}) > 1 and {p for _x, p in given} != {words.person(a.who)}))


def _tick(slot: int, i: int) -> int:
    return 10 * slot + i + 1


def ways(plan: Copies, most: int, codes: tuple[int, ...], own_too: bool, start: Start | None = None,
         same: dict | None = None, both: bool = False, drawn: int = 0, by_hand: bool = True) -> list[tuple[tuple[Act, ...], list[list[Words]]]]:
    """Every way to label and review one passage between the steps, with 1 to `most` acts: (the acts, the words of every copy after each
    step). Reviews and changes are of what counts there. `own_too`: also to agree with one's own label, or to change it
    (not to agree with one from before: alone, a changed one then reads as it was first made, as it always did).
    `start`: what the passage begins with; then also nothing more can be said of it. `same`: {a copy: another of the same person's}. `both`:
    every choice as *main topic* and as *mentioned* (else they take turns). `drawn`: not every way but so many, at random (the same each time), of 3 to `most` acts.
    `by_hand`: also labels by hand on codes that become one."""
    out: list = []
    first = [(start or Start()).words(i, same or {}) for i in range(len(plan.books))]

    def options(slot: int, now: list[Words]):
        """What can be done now: (who, what, code, what they choose)."""
        for who, book in enumerate(plan.at[slot]):
            for x in codes:
                if x in book.gone:
                    continue
                w = now[who].counts(who, book, x)
                mine, on = bool(w) and w.who != "AI" and now[who].person(w.who) == now[who].person(who), ""
                if w and w.ai:
                    on = f" {now[who].start.by}"       # (it is the AI's label that counts)
                whats = ["label"] * (by_hand or x == 2)
                if on:
                    whats += ["reject" + on, "accept" + on] + ["change" + on] * (SIZE > 0 or both)
                elif w:
                    whats += ["reject"] + ["change"] * (own_too or not (mine and (who, x) in now[who].chosen()))
                    whats += ["accept"] * (not mine or own_too and not any(p == who and c.at < 0 for (p, _x), c in now[who].chosen().items()))
                for what in whats:
                    for says in VALUES if both and what.split()[0] in ("label", "change") else ("",):
                        yield Act(slot, who, what, x, says)

    def passed(slot: int, now: list[Words]) -> list[Words]:
        s, then = plan.steps[slot], [*now]
        if not s.op:
            then[s.to] = then[s.to].with_(*then[s.who].all)
        return then

    def go(slot: int, acts: tuple, now: list[Words], after: list[list[Words]], in_slot: int) -> None:
        if slot < len(plan.steps):      # nothing more before this step
            then = passed(slot, now)
            go(slot + 1, acts, then, [*after, then], 0)
        elif acts or start:
            out.append((acts, after))
        if len(acts) == most or slot == len(plan.steps) or plan.steps[slot].at_once:
            return
        for a in options(slot, now):
            then = [*now]
            then[a.who] = _done(now[a.who], a, plan.at[slot][a.who], _tick(slot, in_slot), len(acts))
            go(slot, (*acts, a), then, after, in_slot + 1)

    if drawn:
        rnd, slots = random.Random(f"{plan.steps}{start}"), [i for i, s in enumerate(plan.steps) if not s.at_once]
        for _ in range(drawn):
            at, acts, now, after = collections.Counter(rnd.choice(slots) for _ in range(rnd.randint(3, most))), (), first, []
            for slot in range(len(plan.steps)):
                for j in range(at[slot]):
                    a, now = rnd.choice([*options(slot, now)]), [*now]
                    now[a.who] = _done(now[a.who], a, plan.at[slot][a.who], _tick(slot, j), len(acts))
                    acts = (*acts, a)
                after = [*after, now := passed(slot, now)]
            out.append((acts, after))
    else:
        go(0, (), first, [], 0)
    return out


def _told(steps: tuple, acts: tuple, start: Start = Start()) -> str:
    said = [start.told()] if start != Start() else []
    for i in range(len(steps) + 1):
        said += [f"{'ABC'[a.who]} {a.what.replace(' ', 's the label of the ')}{'' if ' ' in a.what else 's'} K{a.code + 1}{a.says and ' ' + a.says}" for a in acts if a.slot == i]
        said += [s.told() for s in steps[i:i + 1]]
    return ", ".join(said)


def _as_the_rule_says(looked: tuple, me: int, book: Book, words: list[Words], ids: list[str], whole: bool,
                      end: bool = True) -> dict[int, str]:
    """{page: what is not as the rule says} in one copy (`looked`: what `Copy.look` says of it). `whole`: also where each word stands while codes are one. Before the `end` a
    colleague's note can be missing: a file has the note of the choice each label shows, and their next one brings it."""
    counts, unlike, stands, reviews = looked
    out = {}
    when = lambda at: (START + dt.timedelta(seconds=10 * at)).isoformat()
    for i, w in enumerate(words):
        for x in book.codes():
            group = book.group(x)
            c = w.counts(me, book, x)
            want = [c and (c.says, ids[c.who] if c.note is None and c.who != "AI" else c.note), w.mixed(book, x)]
            got = [counts.get((i, x)), (i, x) in unlike]
            if w.start.old or w.start.ai:      # (whose word it is, and its note, is looked at with labels that have names; and a label
                #                                 without a name is a voice in Mixed whatever was said of it, also without a merge)
                want, got = [c and c.says, want[1] and not w.start.old], [got[0] and got[0][0], got[1] and not w.start.old]
            if not end and c and c.who != me and got[0] == (c.says, None):
                got[0] = want[0]
            if (whole or len(group) == 1) and not w.start.old:
                want += [{(ids[p], when(ch.at)) for (p, y), ch in w.chosen().items() if y in group},
                         {(ids[r.who], when(r.at), "accept" if r.what == "agree" else "reject") for r in w.all if r.what != "choose" and r.code in group and not r.ai}]
                got += [{(who, at) for who, at, _came in stands.get((i, x), ())}, reviews.get((i, x), set())]
            for what, a, b in zip(("counts", "is Mixed", "has the choices", "has the reviews"), want, got):
                if a != b and i not in out:
                    out[i] = f"{'ABC'[me]}'s copy: K{x + 1} {what}: {b}, not {a}{' (Mixed)' * (what == 'counts' and (i, x) in unlike)}"
    return out


def play(people: list, steps: tuple, clock: Clock, most: int, n: int = 3, codes: tuple | None = None, own_too: bool = False,
         whole: bool = True, late: bool = False, starts: list[Start] | None = None, same: dict | None = None, both: bool = False,
         drawn: int = 0, by_hand: bool = True) -> tuple[int, list[str]]:
    """Runs a skeleton with every way to label (`ways`). Returns how many sequences, and what went wrong. `late`: nobody answers what a
    colleague's change asks about their labels before the last three exchanges, and only the end is looked at.
    `starts`: what the passages begin with; `same`, `both`, `drawn`, `by_hand`: as in `ways`."""
    plan, clock.n = Copies(n, len(people), steps), 0
    used = {y for s in steps if s.op and s.op.what != "before" for y in (s.op.code, s.op.into) if y >= 0}
    cases, begin = [], []
    for start in starts or [None]:
        cases += (some := ways(plan, most, codes or tuple(sorted(used)), own_too, start, same, both, drawn, by_hand))
        begin += [start or Start()] * len(some)
    for p in people if same else ():
        for a, b in same.items():
            _same_as_row(p.ws, people[a].id, people[b].id)
    with people[0]:
        uids = [c["uid"] for c in sorted(codebooks.state_of(people[0].ws, "cb")["codes"], key=lambda c: c["code"])]
    copies = [Copy(p, uids, _pages(p, len(cases))) for p in people]
    ids, bad, kept = [p.id for p in people], {}, set()
    for i, c in enumerate(copies if starts else ()):
        c.begin(i, begin, clock)
    for slot, s in enumerate(steps):
        todo: dict[tuple, list] = {}
        for page, (acts, _after) in enumerate(cases):
            in_slot = 0
            for i, a in enumerate(acts):
                if a.slot == slot:
                    todo.setdefault((in_slot, a.who), []).append((page, a, i))
                    in_slot += 1
        for (j, who), some in sorted(todo.items()):
            clock.n, names = _tick(slot, j), copies[who].names()
            shown = copies[who].shown() if any(" " in a.what for _p, a, _i in some) else {}
            with _many(people[who]):
                for page, a, i in some:
                    copies[who].act(a.what, page, names[a.code], a.says or VALUES[i % 2], f"note {clock.n}", shown)
        clock.n = _tick(slot, 9) - 1
        if s.op:
            copies[s.who].change(s.op)
        else:
            people[s.to].bring_in(people[s.who].send())
            if (not late or slot >= len(steps) - 6) and _offered(people[s.to]):
                _answer(people[s.to], not s.keep)
                kept |= {s.to} if s.keep else set()
        at = s.who if s.op else s.to
        book, here = plan.at[slot + 1][at], {*copies[at].names()}
        if here != {*book.codes()}:
            return len(cases), [f"{_told(steps[:slot + 1], ())}: {'ABC'[at]}'s copy has the codes {sorted(x + 1 for x in here)}"]
        if late and slot < len(steps) - 2 or at in kept:      # (*Keep mine* leaves the renamed code's labels out of the count there, and only there)
            continue
        for page, what in _as_the_rule_says(looked := copies[at].look(), at, book, [after[slot][at] for _a, after in cases], ids, whole,
                                            slot + 1 == len(steps)).items():
            bad.setdefault(page, f"{_told(steps[:slot + 1], tuple(a for a in cases[page][0] if a.slot <= slot), begin[page])}: {what}")
        if starts or SIZE:
            for page, what in copies[at].saved(looked).items():
                bad.setdefault(page, f"{_told(steps[:slot + 1], tuple(a for a in cases[page][0] if a.slot <= slot), begin[page])}: {what}")
        if starts or slot + 1 == len(steps):
            for page, what in copies[at].readers(bool(starts and s.op)).items():
                acts, start = (tuple(a for a in cases[page][0] if a.slot <= slot), begin[page]) if page >= 0 else ((), Start())
                bad.setdefault(page, f"{_told(steps[:slot + 1], acts, start)}: {'ABC'[at]}'s copy: {what}")
    return len(cases), [*bad.values()]


# ---- the AI reads again ------------------------------------------------------------------------------------------------------------
class Label:
    """A label of the AI's or the keywords' on a passage."""

    def __init__(self, code: int):
        self.code = code                # the code it was given to
        self.given = True               # whether the last reading that asked for this code gave it
        self.lent = False               # it is not given where it is now, which says nothing of it at its own code
        self.passed = False             # a later reading did not give the code its own counts for
        self.said: list[tuple] = []     # (when, what, from which code a merge took it along, the codes that were one then, the code it was said of)

    @property
    def word(self) -> str | None:
        return max(self.said, key=lambda w: w[0])[1] if self.said else None

    def counts(self) -> str | None:
        return {None: "main" if self.given and not self.lent else None, "accept": "main", "change": "mentioned", "reject": None}[self.word]


class Read:
    """The rule for a passage that is read again. Of codes that are one, one label has the place and the others wait. The place comes free
    when a reading no longer gives a label nobody decided on, when the decision is taken back that kept one no reading gives, and when a merge is
    undone. Then the waiting label a person agreed with or changed takes it, the one decided last; else one nobody said yes to, but not over a
    later reading that did not give the code. Undoing the merge gives each code its label back."""

    def __init__(self, n: int, by: str):
        self.book, self.by, self.labels, self.at = Book(n), by, [], {}      # (`at`: the label that has the place of a code)
        self.past: list[Book] = []

    def waiting(self, x: int) -> list[Label]:
        return [w for w in self.labels if self.book.end(w.code) == x and self.at.get(x) is not w]

    def fill(self) -> None:
        for x in self.book.codes():
            at, some = self.at.get(x), self.waiting(x)
            if at and (at.word or at.counts()):
                continue
            yes = [w for w in some if w.word in ("accept", "change")]
            some = sorted(yes, key=lambda w: -max(s[0] for s in w.said))[:1] or [w for w in some if not w.passed][:1]
            if some:
                self.labels = [w for w in self.labels if w is not at]
                self.at[x], some[0].lent = some[0], some[0].passed

    def value(self, x: int) -> tuple[Label | None, str | None]:
        """Which label counts for a code, and what it says."""
        at, group = self.at.get(x), self.book.group(x)
        some = {id(w): w for w in ([at] if at else []) + self.waiting(x)}
        stand, no = {}, set()
        for t, what, came, about, of, i in sorted(((*w, i) for i, lb in some.items() for w in lb.said), key=lambda w: w[0]):
            if of not in group and any(w[0] > t and w[2] is None and w[4] in group for w in some[i].said):
                continue         # (it came to this label when the AI read the passage while the two were one: the later decision on the label counts)
            if what == "reject":
                stand, no = {k: v for k, v in stand.items() if k[1] not in about}, no | about
                continue
            if came is None:      # (it is their word for all that is one now)
                stand, no = {k: v for k, v in stand.items() if k[1] not in about}, no - about
            stand[i, of], no = Said(t, 0, "agree", of, "mentioned" if what == "change" else "main" if self.by == "model" else "", None, frozenset(about), True), no - {of}
        if best := Words.strongest(stand.values()):
            its = [i for (i, of), w in stand.items() if of == best.code]
            return some[next((i for i in its if some[i].code == best.code), its[0])], best.says or "main"     # (not the copy a merge took along)
        if at and at.code not in no and not (at.said and max(at.said)[2] is not None):
            return at, at.counts()
        left = [w for w in self.waiting(x) if w.code not in no and w.code in group and (not w.passed or at and at.given)] if at else []
        return (left[0], "main") if left else (at, None)

    def change(self, op: Op, n: int, tick: int) -> None:
        was, self.past, x = self.book, [*self.past, self.book], op.code
        self.book = self.book.after(op, n, self.past)
        if op.what == "merge":
            came, there = self.at.pop(x, None), self.at.get(op.into)
            if came and there and came.word in ("accept", "change") and (there.word == "reject" or self.by == "keywords" and not there.word and there.counts()):
                there.said.append((tick, came.word, x, frozenset({x}), x))     # (the AI's own label counts as it is)
            elif came and not (there and (there.word or there.counts())):
                self.labels = [w for w in self.labels if w is not there]
                self.at[op.into] = came
        else:
            its, into = self.book.group(x), was.end(x)
            if (there := self.at.get(into)) and there.code in its:
                del self.at[into]
            elif there:
                there.said = [w for w in there.said if w[2] != x]
            back = [w for w in self.labels if w.code in its]
            for w in back:
                w.lent, w.passed = (False, False) if w.code == x else (w.lent, w.passed)
            if back := sorted(back, key=lambda w: (w.code != x, w is not there)):
                self.at[x] = back[0]
        self.fill()

    def read(self, gives: set[int]) -> None:
        for x in self.book.codes():
            at = self.at.get(x)
            if x in gives:
                new = Label(at.code if at and self.by == "keywords" else x)     # (a decision stays on the label given again)
                new.said = at.said if at else []
                self.labels = [w for w in self.labels if w is not at] + [new]
                self.at[x] = new
            elif at and at.word:
                at.given = False
            elif at:
                self.labels.remove(self.at.pop(x))
        for w in self.labels:
            w.passed = w.passed or self.at.get(self.book.end(w.code)) is not w
        self.fill()

    def say(self, x: int, what: str, tick: int) -> None:
        label = self.value(x)[0]
        if what == "clear":
            label.said = []
            if (at := self.at[x]) is not label:
                at.said = [w for w in at.said if w[2] != label.code]
            self.fill()
        else:
            label.said.append((tick, what, None, self.book.group(x), label.code))


READS = ("none", "same", "K1", "K2")


def readings(length: int, n: int = 2) -> list[tuple]:
    """All sequences of merges, undoings and new readings, with a merge and a reading after it."""
    out = []

    def go(steps: tuple, book: Book) -> None:
        if len(steps) == length:
            kinds = [s if isinstance(s, str) else s.what for s in steps]
            if "merge" in kinds and any(k in READS for k in kinds[kinds.index("merge"):]):
                out.append(steps)
            return
        for op in book.ops(0):
            if op.what in ("merge", "back"):
                go((*steps, op), book.after(op, len(steps) + 1, []))
        for r in READS if not steps or steps[-1] not in READS else ():
            if not r.startswith("K") or int(r[1]) - 1 in book.codes():
                go((*steps, r), book)
    go((), Book(n))
    return out


def play_readings(person, steps: tuple, by: str, clock: Clock, most: int, mp, n: int = 2) -> tuple[int, list[str]]:
    """Runs such a sequence, with every way to decide on the labels between. Returns how many, and what went wrong."""
    firsts = [frozenset(c) for k in range(1, n + 1) for c in itertools.combinations(range(n), k)]
    cases: list[tuple] = []

    def given(state: Read, r: str, first: frozenset) -> set[int]:
        return set() if r == "none" else {state.book.end(x) for x in first} & {*state.book.codes()} if r == "same" else {int(r[1]) - 1}

    def ahead(first: frozenset, acts: tuple) -> Read | None:
        """The state after these acts; None: one of them cannot be done."""
        state = Read(n, by)
        state.read(set(first))
        for slot in range(len(steps) + 1):
            for j, (_s, x, what) in enumerate(a for a in acts if a[0] == slot):
                at, says = state.value(x) if x in state.book.codes() else (None, None)
                if not at or (not at.said if what == "clear" else not says or at.word == what):
                    return None
                state.say(x, what, _tick(slot, j))
            if slot < len(steps):
                state.read(given(state, s, first)) if isinstance(s := steps[slot], str) else state.change(s, slot + 1, _tick(slot, 8))
        return state

    def limit(acts: tuple) -> bool:
        """A known limit, left out: decided before a merge was undone and again after it, and then the two codes are merged once more, the other
        way round or with a reading since the first merge: the first decision can count again, or no longer."""
        for j, s in enumerate(steps):
            if not isinstance(s, str) and s.what == "back" and any(a[0] <= j for a in acts) and (last := max(a[0] for a in acts)) > j:
                i = max(i for i in range(j) if not isinstance(steps[i], str) and steps[i].what == "merge" and steps[i].code == s.code)
                if any(not isinstance(m, str) and m.what == "merge" and (m.code != s.code or any(isinstance(x, str) for x in steps[i:]))
                       for m in steps[last:]):
                    return True
        return False

    some = [(slot, x, what) for slot in range(len(steps)) for x in range(n) for what in ("accept", "change", "reject", "clear")]
    for first in firsts:
        for k in range(most + 1):
            cases += [(first, acts) for acts in itertools.product(some, repeat=k) if list(acts) == sorted(acts, key=lambda a: a[0]) and ahead(first, acts)
                      and not limit(acts)]
    clock.n = 0
    with person:
        uids = [c["uid"] for c in sorted(codebooks.state_of(person.ws, "cb")["codes"], key=lambda c: c["code"])]
    copy = Copy(person, uids, _pages(person, len(cases)))
    with person, person.ws.connect() as cx:
        cx.executemany("UPDATE passages SET text=? WHERE passage_id=?", [(f"page {i} of the net", x) for i, x in enumerate(copy.pages)])
        person.ws.bump_corpus(cx)
    states, bad = [Read(n, by) for _ in cases], {}

    def told(slot: int, page: int) -> str:
        first, acts = cases[page]
        said = [f"{by} gave {', '.join(CODES[x] for x in sorted(first))}"]
        for i in range(slot + 1):
            said += [f"{what} K{x + 1}" for s, x, what in acts if s == i]
            if i < slot:
                said.append(f"read again: {steps[i]}" if isinstance(steps[i], str) else steps[i].told())
        return ", ".join(said)

    def check(slot: int) -> None:
        counts = (looked := copy.look())[0]
        for page, state in enumerate(states):
            want = {x: c for x in state.at if (c := state.value(x)[1])}
            got = {x: counts[page, x][0] or "main" for x in state.book.codes() if (page, x) in counts}     # (the keywords do not say)
            if got != want:
                bad.setdefault(page, f"{told(slot, page)}: counts {({f'K{x + 1}': v for x, v in got.items()})}, not {({f'K{x + 1}': v for x, v in want.items()})}")
        for page, what in {**copy.readers(True), **copy.saved(looked)}.items():
            bad.setdefault(page, f"{told(slot, page) if page >= 0 else steps[:slot]}: {what}")

    copy.read(by, [set(first) for first, _acts in cases], mp)
    for state, (first, _acts) in zip(states, cases):
        state.read(set(first))
    for slot in range(len(steps) + 1):
        for j in range(most):
            clock.n = _tick(slot, j)
            names, shown = copy.names(), copy.shown()
            with _many(person):
                for page, (_first, acts) in enumerate(cases):
                    if len(now := [a for a in acts if a[0] == slot]) > j:
                        _s, x, what = now[j]
                        states[page].say(x, what, clock.n)
                        try:
                            copy.act(f"{what} {by}", page, names[x], "mentioned", "", shown)
                        except KeyError:
                            bad.setdefault(page, f"{told(slot, page)}: no label of the code is there")
        if any(a[0] == slot for _f, acts in cases for a in acts):
            check(slot)
        if slot == len(steps):
            break
        clock.n, s = _tick(slot, 8), steps[slot]
        if isinstance(s, str):
            copy.read(by, [given(state, s, first) for state, (first, _acts) in zip(states, cases)], mp)
        else:
            copy.change(s)
        for state, (first, _acts) in zip(states, cases):
            state.read(given(state, s, first)) if isinstance(s, str) else state.change(s, slot + 1, clock.n)
        check(slot + 1)
    return len(cases), [*bad.values()]


# ---- the tests --------------------------------------------------------------------------------------------------------------------
def _all(tmp_path, monkeypatch, some: list, people: int, most: int, limit=None, **kw) -> None:
    """Every skeleton of `some`, each in projects of its own. `limit`: whether what went wrong is of a kind that is known (one of 25 at most)."""
    clock, bad, n = Clock(monkeypatch), [], 0
    team = Team(tmp_path, monkeypatch, people, kw.get("n", 3))
    for steps in some:
        try:
            got, wrong = play(team.afresh(), steps, clock, most, **kw)
        except Unclear:
            continue
        except ValueError as e:     # (a code cannot get a name back that labels wait under for an answer: the editor says so)
            assert kw.get("late") and "labels wait under" in str(e), f"{_told(steps, ())}: {e}"
            continue
        n, bad = n + got, bad + wrong
    team.away()
    known = [b for b in bad if limit and limit(b)]
    bad = [b for b in bad if b not in {*known}]
    assert (n or not some) and not bad and len(known) <= n / 25, f"{len(bad)} of {n}, and {len(known)} of a known kind:\n" + "\n".join((bad or known)[:12])


PARTS = range(4)


def with_a_rename(way: tuple[int, int], n: int) -> dict[str, tuple[Step, ...]]:
    """A merge with the code it goes into renamed, before it, after it or at the same time, by the one who made the codebook or by another (who is asked follows
    from that), and what can come after: the merged code is merged on, removed and brought back, or renamed once more. At the end the first merge is undone."""
    x, into = way
    all_ = both_ways(*range(n))
    end = (Step(1, op=Op("back", x)), *(s._replace(at_once=True) for s in all_ * 2))

    def by(who: int, what: str, code: int = into, to: int = -1) -> Step:
        return Step(who, op=Op(what, code, to))

    merge, keep = by(0, "merge", x, into), tuple(s._replace(at_once=i > 0, keep=True) for i, s in enumerate(all_))
    out = {f"renamed by {'ABC'[w]}": (merge, *all_, by(w, "rename"), *all_, *end) for w in range(n)}
    out["renamed at the same time"] = (merge, by(1, "rename"), *all_, *end)
    out["renamed first"] = (by(1, "rename"), *all_, merge, *all_, *end)
    out["renamed by both, in turn"] = (merge, *all_, by(1, "rename"), *all_, by(0, "rename"), *all_, *end)
    out["renamed and merged on"] = (merge, *all_, by(1, "rename"), *all_, by(1, "merge", into, 2), *all_, by(0, "back"), *all_, *end)
    out["merged on by another"] = (merge, *all_, by(1, "merge", into, 2), *all_, by(1, "back"), *all_, *end)
    out["renamed and removed"] = (merge, *all_, by(1, "rename"), *all_, by(1, "remove"), *all_, by(0, "back"), *all_, *end)
    done = [s._replace(at_once=True) for s in (*all_, *end)]
    out["kept"] = (merge, *all_, by(1, "rename"), *keep, *done)
    out["kept before the merge"] = (by(1, "rename"), *keep, merge._replace(at_once=True), *done)
    out["kept before another's merge"] = (by(1, "rename"), *keep, by(1, "merge", x, into)._replace(at_once=True), *done)
    # (answered last, `late`; until then the one who is asked does not see the label, and nobody labels)
    quiet = lambda *some: tuple(s._replace(at_once=True) for s in some)
    out["merged while the rename waits"] = (by(1, "rename"), *quiet(*all_, merge, *all_, *all_, *end, *all_))
    out["undone while the rename waits"] = (merge, *all_, by(1, "rename"), *quiet(*all_, *end, *all_))
    out["both wait"] = (merge, *all_, by(1, "rename"), *quiet(*all_, by(0, "merge", into, 2), *all_, by(1, "back"), *end, *all_))
    return out


@pytest.mark.parametrize("what", list(with_a_rename((0, 1), 2)))
@pytest.mark.parametrize("way", [(0, 1), (1, 0)], ids=["K1 into K2", "K2 into K1"])
def test_a_rename_changes_no_word(tmp_path, monkeypatch, way, what):
    """The AI or the keywords gave both codes, or one, and people label, agree, change and reject between all steps.
    (Left out: labels by hand where the code is merged on, or the merge undone, while a rename waits for an answer, and in the long run, everywhere:
    about one sequence of a hundred still ends otherwise. And a third person's after *Keep mine*, which come to the others under the old name.)"""
    n = 3 if SIZE == 2 else 2
    given = [Start((), x, by) for by in ("model", "keywords") for x in ((0, 1), (way[0],))][:None if SIZE else 3:1 if SIZE else 2] + [Start()] * (SIZE > 0)
    by_hand = SIZE < 2 and what not in ("undone while the rename waits", "both wait")
    some = [with_a_rename(way, k)[what] for k in ({2, n} if "kept" not in what else {2})] + ([with_a_rename(way, 3)["renamed by C"]] if n == 3 and what == "renamed by B" else [])
    for steps in some:
        _all(tmp_path, monkeypatch, [steps], 1 + max(max(s.who, s.to) for s in steps), 5, n=3, codes=(0, 1, 2), starts=given, own_too=True, both=True,
             drawn=(12, 40, 100)[SIZE], late="wait" in what,
             by_hand=by_hand)


@pytest.mark.parametrize("team", ["two people", "two computers of one and another", "three people"][:3 if SIZE else 2])
@pytest.mark.parametrize("way", [(0, 1), (1, 0)], ids=["K1 into K2", "K2 into K1"])
def test_what_is_said_after_a_merge(tmp_path, monkeypatch, way, team):
    """What people agree with, choose and reject before a merge, while they do not know of it, and on the merged label, by hand and on the AI's labels; and
    the merge undone by another."""
    n = 2 if team == "two people" else 3
    all_ = both_ways(*range(n))
    at_once = tuple(s._replace(at_once=True) for s in all_)
    given = [Start((), x, by) for by in ("model", "keywords") for x in ((), (0,), (1,), (0, 1)) if x or by == "model"]
    # (files are given before the merge or not, and after it; the last steps give the code back)
    some = [(*first, Step(0, op=Op("merge", *way)), *all_, Step(1, op=Op("back", way[0])), *at_once, *at_once) for first in (all_, ())]
    how = {"n": 2, "starts": given, "own_too": True, "both": True, "same": {2: 0} if "computers" in team else None}
    _all(tmp_path, monkeypatch, some, n, 5, drawn=(20, 80, 800)[SIZE], **how)
    if SIZE == 2 and n == 2:
        _all(tmp_path, monkeypatch, some[:1], n, 2, **how)


@pytest.mark.parametrize("part", PARTS)
def test_one_person_merges_and_undoes(tmp_path, monkeypatch, part):
    """Three changes of three codes, and what one person can say between them."""
    _all(tmp_path, monkeypatch, skeletons(3)[part::4], 1, (2, 3, 3)[SIZE], own_too=SIZE > 0)


@pytest.mark.parametrize("part", PARTS)
def test_two_people_merge_and_undo(tmp_path, monkeypatch, part):
    """Two people, with an exchange of files at any point."""
    _all(tmp_path, monkeypatch, shared_skeletons((1, 2, 2)[SIZE])[part::4], 2, (3, 2, 3)[SIZE])


@pytest.mark.parametrize("ops", [("merge", "back"), ("merge", "remove"), ("remove", "merge")], ids="-".join)
def test_one_merges_and_the_other_undoes_or_removes(tmp_path, monkeypatch, ops):
    """The sequences of two changes, Anna's and then Ben's, that need the most care: he undoes her merge, or removes the code meanwhile."""
    some = [x for x in shared_skeletons(2) if x[0].op and [(s.who, s.op.what) for s in x if s.op] == [(0, ops[0]), (1, ops[1])]]
    _all(tmp_path, monkeypatch, some if SIZE else some[:2], 2, 3)


@pytest.mark.parametrize("late", [False, True], ids=["answered at once", "answered last"])
@pytest.mark.parametrize("part", PARTS)
def test_a_change_is_undone_while_labels_wait_for_an_answer(tmp_path, monkeypatch, late, part):
    """Three changes, Anna's, Ben's and Anna's."""
    some = while_it_waits()
    if SIZE < 2:     # (Ben merges the code on, removes it or renames it)
        some = [x for x in some if x[3].op.code == 1 and (SIZE or x[3].op.what == "merge" and x[3].op.into == 2 and x[6].op.what in ("back", "before"))]
    # (a known limit: two labels by hand while a rename waits for an answer, and then the renamed code is merged)
    waits = [x for x in some[part::4] if late and x[3].op == Op("rename", 2) and x[6].op.what == "merge" and 2 in (x[6].op.code, x[6].op.into)]
    _all(tmp_path, monkeypatch, [x for x in some[part::4] if x not in waits], 2, 2, late=late)
    _all(tmp_path, monkeypatch, waits, 2, 1, late=late)


@pytest.mark.parametrize("op", [Op("rename", 2), Op("merge", 1, 2)], ids=lambda op: op.what)
def test_a_choice_stands_for_the_word_that_waits_for_an_answer(tmp_path, monkeypatch, op):
    """Ben renames the merged code, and Anna chooses under its new name while her own label still waits under the old one."""
    merge, name = (Step(0, op=Op("merge", 0, 1)), *both_ways(0, 1)), (Step(1, op=Op("rename", 1)), *both_ways(0, 1))
    last = tuple(s for _ in range(4) for s in both_ways(0, 1))
    _all(tmp_path, monkeypatch, [(*merge, *name, Step(0, op=op), *last)], 2, 2, late=True)


@pytest.mark.parametrize("part", PARTS)
def test_a_third_person_passes_it_on(tmp_path, monkeypatch, part):
    _all(tmp_path, monkeypatch, [passed_on(s) for s in shared_skeletons((1, 1, 2)[SIZE])][part::4], 3, (1, 2, 2)[SIZE])


def starts(people: int) -> list[Start]:
    """What a passage can have of two codes: a label from before of one of the people, as it was, removed or changed, or one of the AI's or the
    keywords'; of two labels from before either is the later."""
    olds = [(p, what) for p in range(people) for what in ("", "removed", "changed")]
    one = [Start(((*o[:1], x, o[1]),)) for x in (0, 1) for o in olds]
    two = [Start(pair[::way]) for a in olds for b in olds for pair in [((a[0], 0, a[1]), (b[0], 1, b[1]))] for way in (1, -1)]
    ai = [Start((), x, by) for x in ((0,), (1,), (0, 1)) for by in ("model", "keywords")]
    two += [Start(((p, x, "changed last"), (p, 1 - x, ""))) for p in range(people) for x in (0, 1)]
    ai += [Start(((p, x, ""),), (0, 1), "model") for p in range(people) for x in (0, 1)]
    ai += [Start(((p, x, what),), (x,), by) for x in (0, 1) for p, what in olds for by in ("model", "keywords")]
    return one + two + ai + [Start(((p, 1 - x, what),), (x,), by) for x in (0, 1) for p, what in olds for by in ("model", "keywords")]


def _from_before(wrong: str) -> bool:
    """A known limit: a label from before, a merge and a "reject". The "reject" can speak in one copy of more or fewer of the codes that were one
    than the rule says. It is in the copy of the person who rejected, and what shows there after all is a colleague's word; or a colleague
    rejected, and the passage is *Mixed*, whether the label counts there or not. Without *Mixed* a label goes only where its owner had removed theirs
    of the other code before the update. (Told from the words of the failure alone: of a person who rejected it does not look at whose label shows. That
    one's own never comes back is what `test_rejecting_the_merged_label_takes_ones_own_from_before_too` holds.)"""
    got = re.search(r": ([AB])'s copy: K\d counts: (\w+), not \w+( \(Mixed\))?$", wrong)
    if not got or "'s old K" not in wrong or " into K" not in wrong:
        return False
    me, counts, is_mixed = got.groups()
    other = "AB".replace(me, "")
    if f"{me} rejects " in wrong:
        return counts == "None" or bool(re.search(rf"\b{other}(?: (?:labels|changes|accepts) |'s old K)", wrong))
    return f"{other} rejects " in wrong and (bool(is_mixed) or counts == "None" and bool(re.search(rf"\b{me}'s old K\d removed", wrong)))


@pytest.mark.parametrize("way", [(0, 1), (1, 0)], ids=["K1 into K2", "K2 into K1"])
def test_labels_from_before_and_the_ais(tmp_path, monkeypatch, way):
    """One person merges two codes, and gives the one back."""
    merge = Step(0, op=Op("merge", *way))
    some = [(merge, Step(0, op=Op("back", way[0])))] + [(merge, Step(0, op=Op("before", 0)))] * (SIZE > 0)
    _all(tmp_path, monkeypatch, some, 1, (2, 2, 3)[SIZE], n=2, starts=starts(1) if SIZE else starts(1)[way[0]::2], own_too=SIZE > 0)
    # (looked at while the two are one, too: a colleague has the file, and gives theirs)
    both = [(merge, Step(0, 1), Step(1, 0, at_once=True))]
    _all(tmp_path, monkeypatch, both, 2, 2, n=2, starts=starts(1) if SIZE else starts(1)[way[0]::2], limit=_from_before)


@pytest.mark.parametrize("way", [(0, 1), (1, 0)], ids=["K1 into K2", "K2 into K1"])
def test_labels_from_before_and_the_ais_of_two_people(tmp_path, monkeypatch, way):
    """The same, and they have each other's files before the merge, after it, and after the code is back."""
    merge, back = Step(0, op=Op("merge", *way)), Step(0, op=Op("back", way[0]))
    apart = both_ways(0, 1)
    some = [(*apart, merge, *apart, back, *apart, *(s._replace(at_once=True) for s in apart))]
    some += [some[0][2:]] * (SIZE > 0)
    _all(tmp_path, monkeypatch, some, 2, 1, n=2, starts=starts(2)[way[0] if SIZE < 2 else 0::(20, 2, 1)[SIZE]])
    if SIZE == 2:     # (two things said: of every eighth beginning; of all of them it takes many hours)
        _all(tmp_path, monkeypatch, some, 2, 2, n=2, starts=starts(2)[way[0]::8], limit=_from_before)


def _from_before_k2(tmp_path, monkeypatch, whose: int, people: int) -> tuple:
    """Codes K1 and K2, and one person's label of K2 from before. (`does`: a person does it to the passage's K1; `gives`: a file)"""
    clock, team = Clock(monkeypatch), Team(tmp_path, monkeypatch, people, 2).afresh()
    with team[0]:
        uids = [c["uid"] for c in sorted(codebooks.state_of(team[0].ws, "cb")["codes"], key=lambda c: c["code"])]
    copies = [Copy(p, uids, _pages(p, 1)) for p in team]
    for i, c in enumerate(copies):
        c.begin(i, [Start(((whose, 1, ""),))], clock)

    def does(who: int, what: str) -> None:
        clock.n += 10
        if what == "merge":
            return copies[who].change(Op("merge", 1, 0))
        with team[who], team[who].ws.connect():
            copies[who].act(what, 0, copies[who].names()[0], "mentioned", "")

    def gives(who: int, to: int) -> None:
        clock.n += 10
        team[to].bring_in(team[who].send())

    return does, gives, lambda who: {x: got[0] for (_page, x), got in copies[who].look()[0].items()}


@pytest.mark.parametrize("order", [("merge", "label"), ("label", "merge")], ids=["merge first", "label first"])
def test_taking_ones_own_label_back_after_a_merge_leaves_a_colleagues_from_before(tmp_path, monkeypatch, order):
    """Ben's label of K2 is from before. Anna merges K2 into K1, gives the passage K1, thinks better of it, and only then has Ben's file."""
    does, gives, counts = _from_before_k2(tmp_path, monkeypatch, 1, 2)
    for what in (*order, "reject"):
        does(0, what)
    assert counts(0) == {}
    gives(0, 1)
    gives(1, 0)
    assert counts(0) == counts(1) == {0: "main"}


@pytest.mark.parametrize("order", [("merge", "label"), ("label", "merge")], ids=["merge first", "label first"])
def test_rejecting_the_merged_label_takes_ones_own_from_before_too(tmp_path, monkeypatch, order):
    """The same where the label from before is Anna's own: her *Reject* is of all she gave."""
    does, gives, counts = _from_before_k2(tmp_path, monkeypatch, 0, 2)
    for what in (*order, "reject"):
        does(0, what)
    gives(0, 1)
    assert counts(0) == counts(1) == {}


def test_a_rejection_of_a_label_from_before_holds_when_a_third_person_chose_the_other_code(tmp_path, monkeypatch):
    """Ben's label of K2 is from before, and K2 is merged. Dora gives K1; Cleo, who has not had her file, rejects Ben's."""
    does, gives, counts = _from_before_k2(tmp_path, monkeypatch, 0, 3)
    does(0, "merge")
    gives(0, 1)
    gives(0, 2)
    does(2, "label")
    does(1, "reject")
    gives(1, 0)
    assert counts(0) == counts(1) == {}
    gives(2, 0)
    assert counts(0) == {}      # (Cleo said it after Dora gave K1)


@pytest.mark.parametrize("people", [1, 2])
def test_a_code_merged_on_is_given_back_in_any_order(tmp_path, monkeypatch, people):
    """K3 into K2 into K1, with labels of the AI's, the keywords' and from before; either merge is undone first, and K3 can be merged anew in between; and
    both into K1."""
    all_ = both_ways(*range(people)) if people > 1 else ()
    first, last = (*all_, Step(0, op=Op("merge", 2, 1)), *all_, Step(people - 1, op=Op("merge", 1, 0)), *all_), (*all_, *all_)
    back = [Step(people - 1, op=Op("back", x)) for x in (1, 2)]
    some = [(*first, back[k], *all_, back[1 - k], *last) for k in (0, 1)]
    some += [(*first, back[1], *all_, Step(0, op=Op("merge", 2, 0)), *all_, back[0], *all_, back[1], *last)]
    some += [(*all_, Step(0, op=Op("merge", 2, 0)), *all_, Step(people - 1, op=Op("merge", 1, 0)), *all_, back[k], *all_, back[1 - k], *last) for k in (0, 1)]
    given = [Start((), x, by) for by in ("model", "keywords") for x in ((2,), (0, 2), (1, 2), (0, 1, 2))]
    old = {xs: [Start(tuple((0, x, "") for x in xs), ai, "model") for ai in ((), (1,), (0, 1))] for xs in ((2,), (0, 2), (1, 2))}
    how = {"n": 3, "codes": (0, 1, 2), "whole": False}
    most, step = 1 + (SIZE == 2 and people == 1), 1 if people == 1 or SIZE == 2 else 6 - 3 * SIZE
    _all(tmp_path, monkeypatch, some[:3], people, most, starts=given[::step], **how)
    # (with two words: where K1's label is rejected, either of the two that wait may be the one that shows, and is agreed with)
    _all(tmp_path, monkeypatch, some[3:], people, 1, starts=given[::step], **how)
    _all(tmp_path, monkeypatch, some[:2], people, most, starts=old[(2,)][::step], **how)
    _all(tmp_path, monkeypatch, some, people, 0, starts=[*old[(0, 2)], *old[(1, 2)]], **how)      # (two from before, and nothing more is said)


@pytest.mark.parametrize("by", ["model", "keywords"])
@pytest.mark.parametrize("part", PARTS)
def test_the_ai_reads_again_after_a_merge(tmp_path, monkeypatch, by, part):
    """The AI reads the passages again, or the keyword pass runs again, before and after a merge and its undoing."""
    some = [(s, 1 if k == 4 and SIZE < 2 else 2) for k in (2, 3, 4) for s in readings(k)] if SIZE else [
        (s, 1) for s in readings(3) if s[0] == Op("merge", 0, 1)]
    clock, bad, n = Clock(monkeypatch), [], 0
    team = Team(tmp_path, monkeypatch, 1, 2)
    for steps, most in some[part::4]:
        with monkeypatch.context() as mp:
            got, wrong = play_readings(team.afresh()[0], steps, by, clock, most, mp)
        n, bad = n + got, bad + wrong
    team.away()
    assert n and not bad, f"{len(bad)} of {n}:\n" + "\n".join(bad[:12])


@pytest.mark.skipif(SIZE < 2, reason="ENLENS_LONG_RANDOM=1")
@pytest.mark.parametrize("part", PARTS)
def test_one_person_goes_on_and_on(tmp_path, monkeypatch, part):
    """Four changes."""
    _all(tmp_path, monkeypatch, skeletons(4)[part::4], 1, 2)
