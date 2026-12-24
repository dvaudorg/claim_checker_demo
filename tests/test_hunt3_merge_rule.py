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

Here the shortest ones run, in CI longer ones, and with ENLENS_LONG_RANDOM=1 the longest (an hour)."""
from __future__ import annotations

import collections
import datetime as dt
import itertools
import json
import os
import shutil
from typing import NamedTuple

import pytest
from test_hunt1_merge import abc
from test_hunt3_renames import _answer, _book, _code, _offered, _passages

from enlens_claims import choices, codebooks, frameworks, mixed, onecode, profile, sharing, tasks

SIZE = 2 if os.environ.get("ENLENS_LONG_RANDOM") == "1" else 1 if os.environ.get("CI") else 0
pytestmark = [pytest.mark.heavy] if SIZE else []     # (thousands of small projects)
CODES = ("K1", "K2", "K3")
START = dt.datetime(2026, 3, 1, tzinfo=dt.timezone.utc)
VALUES = ("main", "mentioned")


# ---- the rule: words -------------------------------------------------------------------------------------------------------------
class Choice(NamedTuple):
    at: int
    says: str
    note: str
    about: frozenset = frozenset()      # the codes that were one with it when it was made


class Review(NamedTuple):
    who: str
    at: int
    decision: str          # accept | reject
    says: str              # what it agreed with
    of: int                # the code of the choice it was made of, or of the AI's label
    about: frozenset       # the codes that were one with it then
    ai: bool = False       # of the AI's or the keywords' label


class Word(NamedTuple):
    """What one person says of a passage and a code."""
    at: int
    says: str | None       # None: "not this code"
    note: str | None       # None: it is an agreement
    who: str
    of: int = -1           # the code it was said of
    about: frozenset = frozenset()
    ai: bool = False       # it is a decision on the AI's or the keywords' label


def strongest(words) -> Word | None:
    """Of one person's words for codes that are one: a later one that was said when they were one stands for the others, of the rest
    the stronger counts (one that agrees with a keyword label does not say how much), of two as strong their own choice before what they said
    of the AI's label, then the later."""
    words = [w for w in words if not any(w.of in o.about and o.of != w.of and o.at > w.at for o in words)]
    return max(words, key=lambda w: (("", "mentioned", "main").index(w.says), not w.ai, w.at), default=None)


class Start(NamedTuple):
    """What a passage has before the first step: labels people made before choices were kept by name, with what they did to them then
    (`old`: (who, code, what is done to it: "" | removed | changed | changed last, which is the first)), and the codes the AI or the keywords gave."""
    old: tuple = ()
    ai: tuple = ()
    by: str = "model"      # model | keywords

    def told(self) -> str:
        said = [f"{'ABC'[p]}'s old K{x + 1}{what and ' ' + what}" for p, x, what in self.old]
        return ", ".join(said + [f"{'the AI' if self.by == 'model' else 'the keywords'} gave K{x + 1}" for x in self.ai])

    def words(self, me: int) -> Words:
        """What a person's own copy knows of it."""
        w = Words(start=self)
        for i, (p, x, what) in enumerate(self.old):
            if p != me:
                continue
            w.chosen[p, x] = Choice(at := OLD + 2 * i, VALUES[i % 2], f"note {at}")
            if what == "removed":
                w.reviews |= {Review(p, at + 1, "reject", VALUES[i % 2], x, frozenset({x}))}
            elif what:
                w.reviews |= {Review(p, _done_to(i, what), "accept", VALUES[1 - i % 2], x, frozenset({x}))}
        return w


OLD = -90      # (when the first label from before was made)


def _done_to(i: int, what: str) -> int:
    """When it was done to the `i`-th of them: before the next was made, or after them all."""
    return OLD + 2 * i + (20 if what == "changed last" else 1)


class Words:
    """What people said of one passage, as one copy knows it."""

    def __init__(self, chosen: dict | None = None, reviews: frozenset = frozenset(), start: Start = Start()):
        self.chosen: dict[tuple[str, int], Choice] = chosen or {}
        self.reviews, self.start = reviews, start

    def with_(self, other: Words) -> Words:
        out = dict(self.chosen)
        for k, c in other.chosen.items():
            out[k] = max(out.get(k, c), c)
        return Words(out, self.reviews | other.reviews, self.start)

    def said(self, who: str, group: frozenset, here: bool = False) -> tuple[dict[int, Word], frozenset, int]:
        """One person's words on people's labels of codes that are one: ({code: their word} of those
        that stand, the codes they said "not this code" of, when). `here`: in their own copy, where a label from before is without a name: a
        colleague's "reject" of it holds too, where they said nothing of it themselves."""
        events = [(c.at, x, c) for (p, x), c in self.chosen.items() if p == who and x in group]
        events += [(r.at, r.of, r) for r in self.reviews if r.who == who and r.of in group and not r.ai]
        stand, chosen, no, when = {}, set(), frozenset(), 0
        its = {(p, c.at > 0) for (p, x), c in self.chosen.items() if x in group}
        alone = (who, True) in its and all(p == who for p, _named in its)     # (nobody else's is there that it could be said of)
        for at, x, e in sorted(events, key=lambda e: e[0]):
            if isinstance(e, Choice) or e.decision == "accept":
                stand[x], no = Word(at, e.says, e.note if isinstance(e, Choice) else None, who, x, e.about), no - {x}
                chosen |= {x} if isinstance(e, Choice) and at > 0 else set()
                continue
            if not chosen & e.about and not alone:       # (it takes back a choice of one's own, or it says "not this code")
                no, when = no | e.about & group, at
            stand, chosen = {k: v for k, v in stand.items() if k not in e.about}, chosen - e.about
        for x in [x for x, w in stand.items() if here and w.at < 0]:
            named = min((c.at for (_p, y), c in self.chosen.items() if y == x and c.at > 0), default=None)     # (then a review is of that choice)
            by = max((r for r in self.reviews if not r.ai and x in r.about and r.of in group and (named is None or r.at < named)), default=None,
                     key=lambda r: (r.who == who, r.at))
            if by and by.decision == "reject":
                del stand[x]
        return stand, no, when

    def others(self, who: str, group: frozenset) -> set[int]:
        """The codes that somebody else chose, or somebody before choices had names."""
        return {x for (p, x), c in self.chosen.items() if (p != who or c.at < 0) and x in group}

    def on_the_ais(self, who: str, group: frozenset) -> tuple[list[Word], frozenset, int]:
        """The same of the AI's labels of those codes: what they agreed with or changed, the codes they rejected, when."""
        stand, no, when = {}, frozenset(), 0
        for r in sorted((r for r in self.reviews if r.ai and r.who == who and r.of in group), key=lambda r: r.at):
            if r.decision == "reject":
                stand, no, when = {x: w for x, w in stand.items() if x not in r.about}, no | r.about & group, r.at
            else:
                stand[r.of], no = Word(r.at, r.says, None, who, r.of, r.about, True), no - {r.of}
        return [*stand.values()], no, when

    def of_the_ai(self, who: str, book: Book, x: int) -> Word | None:
        """A person's word on the AI's labels that count for the code `x`."""
        group, its = book.group(x), book.ai(self.start.ai, x)
        some, no, when = self.on_the_ais(who, group)
        # (where nobody rejected the one that stands for the code, having agreed with another waits: the AI's own label counts as it is)
        if self.start.by == "model" and its not in no and not any(w.of == its for w in some) and not self.said(who, group)[0] and not any(
                r.ai and r.decision == "reject" and its in r.about for r in self.reviews):
            some = []
        return strongest(some) or (Word(when, None, None, who, its, no, True) if its in no else None)

    def word(self, who: str, book: Book, x: int, but: frozenset = frozenset(), hand: bool = False, here: bool = False) -> Word | None:
        """What they say; None: nothing. `but`: not counting words on these codes. `hand`: not that they rejected the AI's label."""
        group = book.group(x)
        stand, no, when = self.said(who, group, here)
        r, was = self.of_the_ai(who, book, x), self.on_the_ais(who, group)[1]
        yes = [w for y, w in stand.items() if y not in but]
        if r and r.says and not (r.of in no and when > r.at):    # (their own label stands before what they said of the AI's of the same code)
            yes += [w for w in self.on_the_ais(who, group)[0] if w.of not in stand and w.of not in but and not (w.of in no and when > w.at)] if yes else [r]
        if yes:
            return strongest(yes)
        got = [Word(when, None, None, who, -1, no)] if no and self.others(who, group) <= no and not (r and r.says and not r.about <= no) else []
        if r and not r.says and not hand and self.others(who, group) <= no | was:     # (another code that somebody chose stands)
            got.append(r)
        if r and len(got) > 1 and self.took_back(who, group):
            got = got[1:]        # (what they said of the AI's label is more than having taken their own back)
        return max(got, default=None, key=lambda w: w.at)

    def took_back(self, who: str, group: frozenset) -> bool:
        """Whether their last "not this code" was of their own label from before, which says nothing of anybody else's."""
        r = max((r for r in self.reviews if r.who == who and r.of in group and not r.ai and r.decision == "reject"), default=None, key=lambda r: r.at)
        return bool(r) and any(p == who and c.at < 0 and x in r.about for (p, x), c in self.chosen.items())

    def people(self) -> set[str]:
        return {p for p, _x in self.chosen} | {r.who for r in self.reviews}

    def counts(self, me: str, book: Book, x: int) -> Word | None:
        """The word that counts in this person's copy; "AI" for who when nobody said anything of the AI's label. Where that is none, somebody
        rejected one of the codes that are one, and what stands for another of them without the merge counts."""
        if w := self.together(me, book, x):
            return w
        its = book.ai(self.start.ai, x)
        left = [w for y in sorted(book.group(x), key=lambda y: (y != its, y != x, y)) if (w := self.only(y).together(me, Book(book.n), y))]
        left = [w for w in left if w.who == me] and [strongest(w for w in left if w.who == me)] or left
        return max(left, key=lambda w: (w.who == me, w.who != "AI", w.at if w.who != "AI" else 0), default=None)

    def only(self, x: int) -> Words:
        """What was said of this code alone: as it would be without any merge."""
        its = frozenset({x})
        return Words({k: c._replace(about=its) for k, c in self.chosen.items() if k[1] == x}, frozenset(
            r._replace(of=x, about=its) for r in self.reviews if (r.of == x if r.decision != "reject" else x in r.about)),
            self.start._replace(ai=tuple(y for y in self.start.ai if y == x)))

    def together(self, me: str, book: Book, x: int) -> Word | None:
        """The same, of the codes that are one as one."""
        group = book.group(x)
        w, r = self.word(me, book, x, hand=True, here=True), self.of_the_ai(me, book, x)
        if w and w.says:
            return w
        if w and not (r and r.at > w.at) and any(p != me for p, y in self.chosen if y in group) and not self.nameless(me, group):
            return None
        no = self.said(me, group)[1]
        if not w:
            no |= self.on_the_ais(me, group)[1] if r else frozenset()
            heard = [w for p in self.people() - {me} if (w := self.word(p, book, x, no, hand=bool(r))) and not (r and w.ai) and (
                w.says or w.at != self.said(p, group)[2] or not self.took_back(p, group))]
            alone = all(p == me and c.at < 0 for (p, y), c in self.chosen.items() if y in group) and bool(self.others(me, group))
            if heard and (w := max(heard, key=lambda w: w.at)) and (w.says or not r and not alone):   # (`alone`: nobody chose by name)
                return w if w.says else None
        if (its := book.ai(self.start.ai, x)) is None:
            return None
        said = r or max((a for p in self.people() if (a := self.of_the_ai(p, book, x))), default=None, key=lambda r: r.at)
        return None if said and not said.says else said or Word(0, "main", None, "AI", its, frozenset({its}), True)

    def nameless(self, me: str, group: frozenset) -> bool:
        return any(p == me and x in group and c.at < 0 for (p, x), c in self.chosen.items())

    def mixed(self, book: Book, x: int) -> bool:
        return len({w.says for p in self.people() if (w := self.word(p, book, x))}) > 1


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

    def told(self) -> str:
        return f"{'ABC'[self.who]}: {self.op.told()}" if self.op else f"{'ABC'[self.who]} gives a file to {'ABC'[self.to]}"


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

    def saved(self) -> dict[int, str]:
        """{page: what such a save changes}."""
        def seen() -> tuple:
            with self.p:
                return (*self.look()[:2], {(r["passage_id"], r["code"]): r["relevance"] for r in profile.effective(self.p.ws, "cb", light=True)})

        was = seen()
        self.save("a word")
        counts, unlike, light = seen()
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


def _done(words: Words, a: Act, book: Book, tick: int, i: int) -> Words:
    """The words of a copy after an act of its person, the `i`-th on the passage."""
    group, (what, _, on) = book.group(a.code), a.what.partition(" ")
    if not on and what in ("label", "change"):
        return words.with_(Words({(a.who, a.code): Choice(tick, VALUES[i % 2], f"note {tick}", group)}))
    shown = words.counts(a.who, book, a.code)     # (a review is of what the label shows)
    said = Review(a.who, tick, "reject" if what == "reject" else "accept", VALUES[i % 2] if what == "change" else shown.says, shown.of, group, bool(on))
    return Words(words.chosen, words.reviews | {said}, words.start)


def _tick(slot: int, i: int) -> int:
    return 10 * slot + i + 1


def ways(plan: Copies, most: int, codes: tuple[int, ...], own_too: bool, start: Start | None = None) -> list[tuple[tuple[Act, ...], list[list[Words]]]]:
    """Every way to label and review one passage between the steps, with 1 to `most` acts: (the acts, the words of every copy after each
    step). Reviews and changes are of what counts there. `own_too`: also to agree with one's own label, or to change it
    (not to agree with one from before: alone, a changed one then reads as it was first made, as it always did).
    `start`: what the passage begins with; then also nothing more can be said of it."""
    out = []

    def go(slot: int, acts: tuple, now: list[Words], after: list[list[Words]], in_slot: int) -> None:
        books = plan.at[slot]
        if slot < len(plan.steps):      # nothing more before this step
            s, then = plan.steps[slot], [*now]
            if not s.op:
                then[s.to] = then[s.to].with_(then[s.who])
            go(slot + 1, acts, then, [*after, then], 0)
        elif acts or start:
            out.append((acts, after))
        if len(acts) == most or slot == len(plan.steps) or plan.steps[slot].at_once:
            return
        for who, book in enumerate(books):
            for x in codes:
                if x in book.gone:
                    continue
                w = now[who].counts(who, book, x)
                mine, on = bool(w) and w.who == who, ""
                if w and w.ai:
                    on = f" {now[who].start.by}"       # (it is the AI's label that counts)
                whats = ["label"]
                if on:
                    whats += ["reject" + on, "accept" + on] + ["change" + on] * (SIZE > 0)
                elif w:
                    whats += ["reject"] + ["change"] * (own_too or not (mine and (who, x) in now[who].chosen))
                    whats += ["accept"] * (not mine or own_too and not any(p == who and c.at < 0 for (p, _x), c in now[who].chosen.items()))
                for what in whats:
                    a = Act(slot, who, what, x)
                    then = [*now]
                    then[who] = _done(now[who], a, book, _tick(slot, in_slot), len(acts))
                    go(slot, (*acts, a), then, after, in_slot + 1)
    go(0, (), [(start or Start()).words(i) for i in range(len(plan.books))], [], 0)
    return out


def _told(steps: tuple, acts: tuple, start: Start = Start()) -> str:
    said = [start.told()] if start != Start() else []
    for i in range(len(steps) + 1):
        said += [f"{'ABC'[a.who]} {a.what.replace(' ', 's the label of the ')}{'' if ' ' in a.what else 's'} K{a.code + 1}" for a in acts if a.slot == i]
        said += [s.told() for s in steps[i:i + 1]]
    return ", ".join(said)


def _as_the_rule_says(copy: Copy, me: int, book: Book, words: list[Words], ids: list[str], whole: bool,
                      end: bool = True) -> dict[int, str]:
    """{page: what is not as the rule says} in one copy. `whole`: also where each word stands while codes are one. Before the `end` a
    colleague's note can be missing: a file has the note of the choice each label shows, and their next one brings it."""
    counts, unlike, stands, reviews = copy.look()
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
                want += [{(ids[p], when(ch.at)) for (p, y), ch in w.chosen.items() if y in group},
                         {(ids[r.who], when(r.at), r.decision) for r in w.reviews if r.of in group and not r.ai}]
                got += [{(who, at) for who, at, _came in stands.get((i, x), ())}, reviews.get((i, x), set())]
            for what, a, b in zip(("counts", "is Mixed", "has the choices", "has the reviews"), want, got):
                if a != b and i not in out:
                    out[i] = f"{'ABC'[me]}'s copy: K{x + 1} {what}: {b}, not {a}"
    return out


def play(people: list, steps: tuple, clock: Clock, most: int, n: int = 3, codes: tuple | None = None, own_too: bool = False,
         whole: bool = True, late: bool = False, starts: list[Start] | None = None) -> tuple[int, list[str]]:
    """Runs a skeleton with every way to label (`ways`). Returns how many sequences, and what went wrong. `late`: nobody answers what a
    colleague's change asks about their labels before the last three exchanges, and only the end is looked at.
    `starts`: what the passages begin with."""
    plan, clock.n = Copies(n, len(people), steps), 0
    used = {y for s in steps if s.op and s.op.what != "before" for y in (s.op.code, s.op.into) if y >= 0}
    cases, begin = [], []
    for start in starts or [None]:
        cases += (some := ways(plan, most, codes or tuple(sorted(used)), own_too, start))
        begin += [start or Start()] * len(some)
    _book(*people, codes=CODES[:n])
    with people[0]:
        uids = [c["uid"] for c in sorted(codebooks.state_of(people[0].ws, "cb")["codes"], key=lambda c: c["code"])]
    copies = [Copy(p, uids, _pages(p, len(cases))) for p in people]
    ids, bad = [p.id for p in people], {}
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
            with people[who], people[who].ws.connect():
                for page, a, i in some:
                    copies[who].act(a.what, page, names[a.code], VALUES[i % 2], f"note {clock.n}", shown)
        clock.n = _tick(slot, 9) - 1
        if s.op:
            copies[s.who].change(s.op)
        else:
            people[s.to].bring_in(people[s.who].send())
            if (not late or slot >= len(steps) - 6) and _offered(people[s.to]):
                _answer(people[s.to], True)
        at = s.who if s.op else s.to
        book, here = plan.at[slot + 1][at], {*copies[at].names()}
        if here != {*book.codes()}:
            return len(cases), [f"{_told(steps[:slot + 1], ())}: {'ABC'[at]}'s copy has the codes {sorted(x + 1 for x in here)}"]
        if late and slot < len(steps) - 2:
            continue
        for page, what in _as_the_rule_says(copies[at], at, book, [after[slot][at] for _a, after in cases], ids, whole,
                                            slot + 1 == len(steps)).items():
            bad.setdefault(page, f"{_told(steps[:slot + 1], tuple(a for a in cases[page][0] if a.slot <= slot), begin[page])}: {what}")
        if starts or SIZE:
            for page, what in copies[at].saved().items():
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
            if came is None:      # (it is their latest word on that code)
                stand = {k: v for k, v in stand.items() if k[1] != of}
            if what == "reject":
                stand, no = {k: v for k, v in stand.items() if k[1] not in about}, no | about
            else:
                stand[i, of], no = Word(t, "mentioned" if what == "change" else "main" if self.by == "model" else "", None, "", of, frozenset(about)), no - {of}
        if at and at.code not in no and not any(i == id(at) for i, _of in stand) and not (at.said and max(at.said)[2] is not None):
            return at, at.counts()
        if best := strongest(stand.values()):
            its = [i for (i, of), w in stand.items() if of == best.of]
            return some[next((i for i in its if some[i].code == best.of), its[0])], best.says or "main"     # (not the copy a merge took along)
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

    some = [(slot, x, what) for slot in range(len(steps)) for x in range(n) for what in ("accept", "change", "reject", "clear")]
    for first in firsts:
        for k in range(most + 1):
            cases += [(first, acts) for acts in itertools.product(some, repeat=k) if list(acts) == sorted(acts, key=lambda a: a[0]) and ahead(first, acts)]
    clock.n = 0
    _book(person, codes=CODES[:n])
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
        counts = copy.look()[0]
        for page, state in enumerate(states):
            want = {x: c for x in state.at if (c := state.value(x)[1])}
            got = {x: counts[page, x][0] or "main" for x in state.book.codes() if (page, x) in counts}     # (the keywords do not say)
            if got != want:
                bad.setdefault(page, f"{told(slot, page)}: counts {({f'K{x + 1}': v for x, v in got.items()})}, not {({f'K{x + 1}': v for x, v in want.items()})}")
        for page, what in {**copy.readers(True), **copy.saved()}.items():
            bad.setdefault(page, f"{told(slot, page) if page >= 0 else steps[:slot]}: {what}")

    copy.read(by, [set(first) for first, _acts in cases], mp)
    for state, (first, _acts) in zip(states, cases):
        state.read(set(first))
    for slot in range(len(steps) + 1):
        for j in range(most):
            clock.n = _tick(slot, j)
            names, shown = copy.names(), copy.shown()
            with person, person.ws.connect():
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
def _all(tmp_path, monkeypatch, some: list, people: int, most: int, **kw) -> None:
    """Every skeleton of `some`, each in projects of its own."""
    clock, bad, n = Clock(monkeypatch), [], 0
    fresh = getattr(abc, "__wrapped__", None) or abc.__pytest_wrapped__.obj
    for i, steps in enumerate(some):
        (at := tmp_path / f"s{i}").mkdir()
        try:
            got, wrong = play(list(fresh(at, monkeypatch))[:people], steps, clock, most, **kw)
        except Unclear:
            continue
        except ValueError as e:     # (a code cannot get a name back that labels wait under for an answer: the editor says so)
            assert kw.get("late") and "labels wait under" in str(e), f"{_told(steps, ())}: {e}"
            continue
        finally:
            shutil.rmtree(at, ignore_errors=True)
        n, bad = n + got, bad + wrong
    assert (n or not some) and not bad, f"{len(bad)} of {n}:\n" + "\n".join(bad[:12])


PARTS = range(4)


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
    _all(tmp_path, monkeypatch, some[part::4], 2, 2, late=late)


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


@pytest.mark.parametrize("way", [(0, 1), (1, 0)], ids=["K1 into K2", "K2 into K1"])
def test_labels_from_before_and_the_ais(tmp_path, monkeypatch, way):
    """One person merges two codes, and gives the one back."""
    merge = Step(0, op=Op("merge", *way))
    some = [(merge, Step(0, op=Op("back", way[0])))] + [(merge, Step(0, op=Op("before", 0)))] * (SIZE > 0)
    _all(tmp_path, monkeypatch, some, 1, (2, 2, 3)[SIZE], n=2, starts=starts(1) if SIZE else starts(1)[way[0]::2], own_too=SIZE > 0)


@pytest.mark.parametrize("way", [(0, 1), (1, 0)], ids=["K1 into K2", "K2 into K1"])
def test_labels_from_before_and_the_ais_of_two_people(tmp_path, monkeypatch, way):
    """The same, and they have each other's files before the merge, after it, and after the code is back."""
    merge, back = Step(0, op=Op("merge", *way)), Step(0, op=Op("back", way[0]))
    apart = both_ways(0, 1)
    some = [(*apart, merge, *apart, back, *apart, *(s._replace(at_once=True) for s in apart))]
    some += [some[0][2:]] * (SIZE > 0)
    _all(tmp_path, monkeypatch, some, 2, (1, 1, 2)[SIZE], n=2, starts=starts(2) if SIZE == 2 else starts(2)[way[0]::(20, 2)[SIZE]])


@pytest.mark.parametrize("by", ["model", "keywords"])
@pytest.mark.parametrize("part", PARTS)
def test_the_ai_reads_again_after_a_merge(tmp_path, monkeypatch, by, part):
    """The AI reads the passages again, or the keyword pass runs again, before and after a merge and its undoing."""
    some = [(s, 1 if k == 4 and SIZE < 2 else 2) for k in (2, 3, 4) for s in readings(k)] if SIZE else [
        (s, 1) for s in readings(3) if s[0] == Op("merge", 0, 1)]
    clock, bad, n = Clock(monkeypatch), [], 0
    fresh = getattr(abc, "__wrapped__", None) or abc.__pytest_wrapped__.obj
    for i, (steps, most) in enumerate(some[part::4]):
        (at := tmp_path / f"s{i}").mkdir()
        with monkeypatch.context() as mp:
            got, wrong = play_readings(next(iter(fresh(at, monkeypatch))), steps, by, clock, most, mp)
        shutil.rmtree(at, ignore_errors=True)
        n, bad = n + got, bad + wrong
    assert n and not bad, f"{len(bad)} of {n}:\n" + "\n".join(bad[:12])


@pytest.mark.skipif(SIZE < 2, reason="ENLENS_LONG_RANDOM=1")
@pytest.mark.parametrize("part", PARTS)
def test_one_person_goes_on_and_on(tmp_path, monkeypatch, part):
    """Four changes."""
    _all(tmp_path, monkeypatch, skeletons(4)[part::4], 1, 2)
