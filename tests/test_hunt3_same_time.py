"""Two people change the codebook at the same time, before either has the other's file. Every label counts under its own code in every
copy, by the name the code has there: when one renames a code the other reworded, when two codes get one name, when both rename one
code, when one merges what the other keeps. And a label nobody can place is said."""
from __future__ import annotations

import datetime as dt
import itertools
import json
import os
import random
from contextlib import contextmanager

import pytest
from test_hunt1_merge import abc  # noqa: F401  (fixture)
from test_hunt3_renames import _answer, _book, _change, _counted, _label, _names, _offered, _passages, _rows, give  # noqa: F401
from test_shared_folder import shared_dir  # noqa: F401  (fixture)

from enlens_claims import codebooks, profile, sharing

THREE = ("K1", "K2", "K3")


@contextmanager
def _clock(minutes: int, acts: int = 0):
    """A computer whose clock is so many minutes ahead. `acts`: how many were done before this one, each of which took ten seconds
    (else a whole program happens within one, and of two words of a person's no one can say which is the later)."""
    with pytest.MonkeyPatch.context() as m:
        for mod, name in ((profile, "now"), (codebooks, "now"), (sharing, "_at")):
            m.setattr(mod, name, lambda *a, f=getattr(mod, name): (dt.datetime.fromisoformat(f(*a)) + dt.timedelta(
                minutes=minutes, seconds=10 * acts)).isoformat())
        yield


def _under(p) -> dict[str, list[str]]:
    """{code: the notes of the labels that stand under it}, for the codes the codebook has."""
    out = {c: [] for c in _names(p)}
    for code, note in _rows(p):
        if code in out:
            out[code].append(note)
    return out


def _to_and_fro(give, a, b, times: int = 2) -> None:  # noqa: F811
    for _ in range(times):
        for x, y in ((a, b), (b, a)):
            give(x, y)
            if _offered(y):
                _answer(y, True)


# ---- one renames a code, the other rewords it ------------------------------------------------------------------------------------
@pytest.mark.parametrize("keep", ["mine", "theirs"])
@pytest.mark.parametrize("maker_renames", [True, False])
def test_a_code_one_renames_and_the_other_rewords_keeps_its_labels(abc, give, maker_renames, keep):  # noqa: F811
    anna, ben, _carol = abc
    _book(anna, ben, codes=THREE)
    renames, rewords = (anna, ben) if maker_renames else (ben, anna)
    for i, pas in enumerate(_passages(rewords)[:3]):
        _label(rewords, "K3", str(i), pas=pas)
    give(rewords, renames)
    _change(rewords, reword="K3")
    _change(renames, {"K3": "K5"})
    give(renames, rewords)
    assert _offered(rewords) == []
    assert _under(rewords) == {"K1": [], "K2": [], "K3": ["0", "1", "2"]} and len(_counted(rewords)) == 3
    with rewords:
        clash, = codebooks.clashes(rewords.ws, "cb")
        codebooks.settle_clash(rewords.ws, "cb", clash["uid"], keep)
    name = "K3" if keep == "mine" else "K5"
    assert _under(rewords) == {"K1": [], "K2": [], name: ["0", "1", "2"]}
    _to_and_fro(give, rewords, renames)
    assert _under(rewords) == {"K1": [], "K2": [], name: ["0", "1", "2"]} and len(_counted(rewords)) == 3
    assert _under(renames) == {"K1": [], "K2": [], "K5": ["0", "1", "2"]} and len(_counted(renames)) == 3


def test_a_label_given_after_the_rename_counts_in_the_copy_that_kept_its_name(abc, give):  # noqa: F811
    anna, ben, _carol = abc
    _book(anna, ben, codes=THREE)
    _change(ben, reword="K3")
    _change(anna, {"K3": "K5"})
    _label(anna, "K5", "hers", pas=_passages(anna)[0])
    _label(ben, "K3", "his", pas=_passages(ben)[1])
    _to_and_fro(give, anna, ben)
    assert _under(ben) == {"K1": [], "K2": [], "K3": ["hers", "his"]}
    assert _under(anna) == {"K1": [], "K2": [], "K5": ["hers", "his"]}


def test_a_code_both_rename_counts_everyones_labels_under_each_ones_name(abc, give):  # noqa: F811
    anna, ben, _carol = abc
    _book(anna, ben, codes=THREE)
    _change(anna, {"K3": "K5"})
    _change(ben, {"K3": "K6"})
    _label(anna, "K5", "hers", pas=_passages(anna)[0])
    _label(ben, "K6", "his", pas=_passages(ben)[1])
    _to_and_fro(give, anna, ben)
    assert _under(anna) == {"K1": [], "K2": [], "K5": ["hers", "his"]}
    assert _under(ben) == {"K1": [], "K2": [], "K6": ["hers", "his"]}


@pytest.mark.parametrize("maker_merges", [True, False])
def test_a_code_one_merges_away_and_the_other_rewords(abc, give, maker_merges):  # noqa: F811
    """It stays a code in the copy that reworded it, with its labels; in the other they count for the code it was merged into."""
    anna, ben, _carol = abc
    _book(anna, ben, codes=THREE)
    merges, rewords = (anna, ben) if maker_merges else (ben, anna)
    _label(rewords, "K1", "one", pas=_passages(rewords)[0])
    give(rewords, merges)
    _label(merges, "K1", "two", pas=_passages(merges)[1])
    _change(rewords, reword="K1")
    _change(merges, merge=("K1", "K2"))
    _to_and_fro(give, merges, rewords)
    assert _under(merges) == {"K2": ["one", "two"], "K3": []}
    assert _under(rewords) == {"K1": ["one", "two"], "K2": [], "K3": []}


def test_a_code_each_merges_into_another_one(abc, give):  # noqa: F811
    """Each copy keeps its own merge, and counts everyone's labels of the code there."""
    anna, ben, _carol = abc
    _book(anna, ben, codes=THREE)
    _label(anna, "K1", "hers", pas=_passages(anna)[0])
    _label(ben, "K1", "his", pas=_passages(ben)[1])
    _change(anna, merge=("K1", "K2"))
    _change(ben, merge=("K1", "K3"))
    _to_and_fro(give, anna, ben)
    assert _under(anna) == {"K2": ["hers", "his"], "K3": []}
    assert _under(ben) == {"K2": [], "K3": ["hers", "his"]}


# ---- two codes, one name ---------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("minutes", [(0, 0), (90, 0), (0, 90)], ids=["clocks alike", "Anna's ahead", "Ben's ahead"])
@pytest.mark.parametrize("annas,bens", [(None, None), ("K1", None), (None, "K2"), ("K1", "K2")],
                         ids=["both add", "Ben adds", "Anna adds", "both rename"])
@pytest.mark.parametrize("ben_first", [True, False], ids=["Ben sends first", "Anna sends first"])
def test_two_codes_given_one_name_at_the_same_time_each_keep_their_labels(abc, ben_first, annas, bens, minutes):  # noqa: F811
    """Each makes a code K9, by adding it (None) or by renaming one; one passage has a label of each."""
    anna, ben, _carol = abc
    _book(anna, ben, codes=THREE)
    pas = _passages(anna)
    for p, was, at, mark, mins in ((anna, annas, 0, "hers", minutes[0]), (ben, bens, 1, "his", minutes[1])):
        with _clock(mins):
            _change(p, {was: "K9"}) if was else _change(p, new=["K9"])
            _label(p, "K9", mark, pas=pas[at])
            _label(p, "K9", mark, pas=pas[2])
    first, second = ((ben, minutes[1]), (anna, minutes[0])) if ben_first else ((anna, minutes[0]), (ben, minutes[1]))
    # (who takes the other's file first keeps the plain name)
    names = {"hers": "K9", "his": "K9 (Ben)"} if ben_first else {"hers": "K9 (Anna)", "his": "K9"}
    left = {c for c in THREE if c not in (annas, bens)}
    want = {**{c: [] for c in left}, names["hers"]: ["hers"] * 2, names["his"]: ["his"] * 2}
    counts = sorted([(pas[0], names["hers"]), (pas[2], names["hers"]), (pas[1], names["his"]), (pas[2], names["his"])])
    for n in range(2):
        for (a, ma), (b, mb) in ((first, second), (second, first)):
            with _clock(ma):
                f = a.send()
            with _clock(mb):
                b.bring_in(f)
            assert (_under(b), _counted(b)) == (want, counts), f"{b.name}, exchange {n}"
    assert (_under(first[0]), _under(second[0])) == (want, want)


@pytest.mark.parametrize("names", [{"K1": "K3", "K3": "K1"}, {"K1": "K3", "K3": "K9"}], ids=["swap", "two renames"])
@pytest.mark.parametrize("anna_first", [True, False], ids=["Anna sends first", "Ben sends first"])
def test_a_label_waiting_after_a_merge_does_not_count_for_a_code_given_that_name(abc, give, names, anna_first):  # noqa: F811
    """A passage has both codes when one is merged into the other: it counts once, and the merged code's label waits. A
    colleague gave that code's name to another one meanwhile, which nobody gave the passage."""
    anna, ben, _carol = abc
    _book(anna, ben, codes=THREE)
    pas = _passages(anna)[1]
    _label(anna, "K2", "two", pas=pas)
    _label(anna, "K3", "three", pas=pas)
    give(anna, ben)
    _change(anna, merge=("K3", "K2"))
    _change(ben, names)
    _to_and_fro(give, *((anna, ben) if anna_first else (ben, anna)))
    assert _counted(anna) == [(pas, "K2")]
    assert _counted(ben) == sorted([(pas, "K2"), (pas, names["K3"])])   # (the code Ben changed stays one in Ben's copy)


# ---- a label that cannot be placed -------------------------------------------------------------------------------------------------
def test_a_label_no_code_here_can_take_is_said_once(abc):  # noqa: F811
    """Ben removed K1 and calls K2 by that name now. Anna's label of the old K1 has no place in his copy, and he is told; once
    Anna's copy knows of the change, it comes in under *Removed codes*."""
    anna, ben, _carol = abc
    _book(anna, ben, codes=THREE)
    _label(anna, "K1", "hers")
    _change(ben, drop=("K1",))
    _change(ben, {"K2": "K1"})
    f = anna.send()

    def said(lines):
        return [x for x in lines if "could not be placed" in x]

    lines = said(ben.bring_in(f)["lines"])
    assert len(lines) == 1 and lines[0].startswith("1 label in Anna's file for the codebook “cb” could not be placed")
    assert _rows(ben) == []
    _change(ben, reword="K3")
    assert said(ben.bring_in(f)["lines"]) == []
    for a, b in ((ben, anna), (anna, ben)):
        assert said(b.bring_in(a.send())["lines"]) == []
    assert _rows(ben) == [("K1", "hers")] and _counted(ben) == [] and _names(ben) == {"K1 (Ben)", "K3"}


# ---- a few changes of several people, before anyone has the others' files -----------------------------------------------------------
# (0 Anna, 1 Ben, 2 Carol; a code is called by its first name; "new": the code added last; "label": which passage)
PROGRAMS = {
    "two codes swap names, one of them is merged away elsewhere": [
        (2, "label", 1, "K3"), (0, "label", 1, "K2"), (2, "merge", "K2", "K3"), (0, "rename", {"K1": "K2", "K2": "K1"})],
    "both codes of a passage are merged, and one's name goes to the other": [
        (0, "label", 0, "K2"), (2, "label", 0, "K3"), (2, "merge", "K2", "K3"), (1, "rename", {"K2": "K5", "K3": "K2"})],
    "a code takes the name of one that is merged away elsewhere": [
        (0, "rename", {"K3": "K4"}), (0, "rename", {"K1": "K3"}), (1, "label", 2, "K3"), (1, "merge", "K3", "K2"), (0, "label", 2, "K2")],
    "two swaps and a merge": [
        (2, "rename", {"K1": "K2", "K2": "K1"}), (0, "label", 0, "K1"), (2, "rename", {"K3": "K1", "K2": "K3"}),
        (2, "merge", "K2", "K1"), (0, "label", 0, "K2")],
    "a second code of one name is merged away": [
        (1, "merge", "K2", "K3"), (1, "add", "K4"), (1, "label", 1, "new"), (1, "merge", "new", "K3"), (0, "rename", {"K2": "K4"})],
    "a merge into a code that is merged away elsewhere": [
        (0, "label", 1, "K1"), (0, "merge", "K3", "K2"), (1, "merge", "K1", "K3"), (0, "add", "K3"), (0, "label", 1, "K2")],
    "three names for a code that two merge": [
        (1, "rename", {"K1": "K3", "K3": "K1"}), (0, "rename", {"K1": "K4"}), (2, "label", 0, "K1"), (2, "merge", "K1", "K3"),
        (1, "merge", "K1", "K3")],
    "a code reworded, merged away elsewhere, its name given to another": [
        (0, "label", 2, "K2"), (1, "reword", "K1"), (0, "merge", "K3", "K2"), (2, "label", 2, "K3"), (1, "reword", "K3"),
        (0, "rename", {"K2": "K1", "K1": "K2"})],
    "two codes merged into each other, one renamed, one reworded": [
        (1, "merge", "K1", "K2"), (2, "label", 2, "K1"), (2, "rename", {"K1": "K4"}), (2, "label", 2, "K2"), (0, "rename", {"K2": "K5"}),
        (2, "merge", "K2", "K1"), (0, "reword", "K1")],
    "two codes merged into each other, and a swap": [
        (2, "merge", "K1", "K2"), (2, "rename", {"K3": "K2", "K2": "K1"}), (0, "label", 2, "K1"), (0, "label", 2, "K2"),
        (0, "merge", "K2", "K1")],
    "a label given after the merge came in": [
        (0, "label", 1, "K1"), (1, "merge", "K1", "K3"), (0, "rename", {"K3": "K1", "K1": "K3"}), (1, "take", 0), (0, "label", 1, "K3")],
    "three merges, one after the other's code": [
        (0, "merge", "K2", "K1"), (1, "merge", "K2", "K3"), (1, "label", 2, "K3"), (2, "label", 2, "K2"), (1, "reword", "K1"),
        (2, "merge", "K1", "K3")],
    "a swap, then a merge, against another merge": [
        (1, "merge", "K2", "K3"), (2, "label", 1, "K3"), (0, "rename", {"K3": "K2", "K2": "K3"}), (0, "merge", "K3", "K1")],
    "a passage with both codes, merged into each other by two": [
        (0, "label", 2, "K1"), (0, "label", 2, "K2"), (1, "rename", {"K3": "K2", "K2": "K3"}), (2, "rename", {"K2": "K1", "K1": "K2"}),
        (0, "rename", {"K2": "K5"}), (2, "merge", "K2", "K1"), (0, "merge", "K1", "K2")],
    "two codes of one name merged one after the other": [
        (0, "add", "K4"), (2, "rename", {"K2": "K4"}), (0, "take", 2), (1, "take", 2), (0, "merge", "new", "K2"),
        (1, "merge", "K2", "K3"), (2, "label", 0, "K2")],
    "one label chosen for both codes, whose names change places": [
        (0, "label", 0, "K3"), (2, "merge", "K3", "K1"), (2, "label", 0, "K1"), (1, "rename", {"K3": "K1", "K1": "K3"})],
}


def _run(people, steps) -> list[str]:
    _book(people[0], *people[1:], codes=THREE)
    pas, made = _passages(people[0])[:3], {}

    def codes(p) -> dict[str, str]:
        with p:
            return {c["uid"]: c["code"] for c in codebooks.state_of(p.ws, "cb")["codes"]}

    ids = {n: u for u, n in codes(people[0]).items()}
    for who, what, *a in steps:
        p, at = people[who], codes(people[who])
        if what == "label":
            note = f"{a[0]}|{ids[a[1]]}"
            _label(p, at[ids[a[1]]], note, pas=pas[a[0]])
            made[note] = pas[a[0]]
        elif what == "take":
            p.bring_in(people[a[0]].send())
        elif what == "add":
            _change(p, new=[a[0]])
            ids["new"] = next(u for u in codes(p) if u not in at)
        elif what == "rename":
            _change(p, {at[ids[c]]: n for c, n in a[0].items()})
        elif what == "merge":
            _change(p, merge=(at[ids[a[0]]], at[ids[a[1]]]))
        else:
            _change(p, reword=at[ids[a[0]]])
    for _ in range(3):
        for a in people:
            for b in people:
                if a is not b:
                    b.bring_in(a.send())
                    if _offered(b):
                        _answer(b, True)
    return [x for p in people for x in _faults(p, made)]


@pytest.mark.parametrize("what", PROGRAMS)
def test_every_label_counts_under_its_own_code_after(abc, what):  # noqa: F811
    assert _run(list(abc), PROGRAMS[what]) == []


def test_labels_that_can_be_of_either_of_two_codes_are_said_once(abc):  # noqa: F811
    """Ben merged K1 into K3. Anna gave a passage that code, calls it K2 and the other one K1, and merges that one into K3. In Ben's
    copy both are merged away as K1, into K3: when his file comes back, her label does not say which of the two it is of."""
    anna, ben, carol = abc
    _book(anna, ben, carol, codes=THREE)
    _change(ben, merge=("K1", "K3"))
    _label(anna, "K1", "hers")
    _change(anna, {"K1": "K2", "K2": "K1"})
    _change(anna, merge=("K1", "K3"))

    def said(p, f):
        return [x for x in p.bring_in(f)["lines"] if "may count for the wrong code" in x]

    assert said(ben, anna.send()) == []
    f = ben.send()
    assert [x.startswith("1 label in Ben's file for the codebook “cb” may count for the wrong code") for x in said(anna, f)] == [True]
    assert said(anna, f) == [] and ("K2", "hers") in _rows(anna) and (_passages(anna)[0], "K2") in _counted(anna)


# ---- one change after another, through a third copy ----------------------------------------------------------------------------------
@pytest.mark.parametrize("twice", ["renamed", "renamed and reworded"])
def test_a_newer_file_passed_on_by_a_third_person_is_no_change_of_both(abc, give, twice):  # noqa: F811
    """Anna gives three codes each other's names, twice. Carol has the first change from Anna and the second from Ben: she changed
    nothing, so it is brought up to date, with nothing to decide and no name in brackets."""
    anna, ben, carol = abc
    _book(anna, ben, carol, codes=THREE)
    _label(anna, "K1", "one")
    _change(anna, {"K3": "K1", "K2": "K4", "K1": "K5"}, reword="K4" if "reworded" in twice else None)
    give(anna, carol)
    _change(anna, {"K5": "K2", "K1": "K4", "K4": "K5"}, reword="K4" if "reworded" in twice else None)
    give(anna, ben)
    give(ben, carol)
    with carol:
        assert codebooks.clashes(carol.ws, "cb") == []
    assert _names(carol) == {"K2", "K4", "K5"} and _under(carol) == {"K2": ["one"], "K4": [], "K5": []}


@pytest.mark.parametrize("renames", [False, True])
def test_the_later_of_two_rewordings_does_not_replace_the_earlier(abc, renames):  # noqa: F811
    """Anna rewords a code, and an hour later Ben does, without her file. His copy then has both changes in its list, and his is the
    last; but he made it from the words before hers. Each keeps their own, and is shown the other's."""
    anna, ben, _carol = abc
    _book(anna, ben, codes=THREE)
    _change(anna, reword="K1")
    with _clock(60):
        _change(ben, {"K1": "K9"} if renames else None, reword="K9" if renames else "K1")
    ben.bring_in(anna.send())
    anna.bring_in(ben.send())
    for p, other in ((anna, ben), (ben, anna)):
        with p:
            code = next(c for c in codebooks.state_of(p.ws, "cb")["codes"] if c["code"] in ("K1", "K9"))
            clash, = codebooks.clashes(p.ws, "cb")
        assert f"{p.name}'s words" in code["description"] and f"{other.name}'s words" in json.dumps(clash)


# ---- a colleague's name that labels wait under here ------------------------------------------------------------------------------------
def _waiting_under_k5(ben, reword: bool) -> None:
    """Ben removed his code K5, whose label waits under that name."""
    _change(ben, new=["K5"])
    _label(ben, "K5", "his", pas=_passages(ben)[2])
    _change(ben, drop=("K5",))
    _label(ben, "K3", "three", pas=_passages(ben)[0])
    if reword:
        _change(ben, reword="K3")


def test_a_code_that_gets_a_name_in_brackets_is_said(abc):  # noqa: F811
    anna, ben, _carol = abc
    _book(anna, ben, codes=THREE)
    _waiting_under_k5(ben, reword=False)
    _change(anna, {"K3": "K5"})
    f = anna.send()

    def said(lines):
        return [x for x in lines if "“K5 (Anna)”" in x]

    line, = said(ben.bring_in(f)["lines"])
    assert "Anna's code “K5” is called “K5 (Anna)” here" in line and "wait under its name" in line
    assert _names(ben) == {"K1", "K2", "K5 (Anna)"} and _under(ben)["K5 (Anna)"] == ["three"]
    assert said(ben.bring_in(f)["lines"]) == []   # (once)


def test_theirs_can_be_kept_when_labels_wait_under_its_name(abc, give):  # noqa: F811
    anna, ben, _carol = abc
    _book(anna, ben, codes=THREE)
    _waiting_under_k5(ben, reword=True)
    _change(anna, {"K3": "K5"})
    give(anna, ben)
    with ben:
        clash, = codebooks.clashes(ben.ws, "cb")
        codebooks.settle_clash(ben.ws, "cb", clash["uid"], "theirs")
        assert codebooks.clashes(ben.ws, "cb") == []
    assert _under(ben) == {"K1": [], "K2": [], "K5 (Anna)": ["three"]} and ("K5", "his") in _rows(ben)
    assert _counted(ben) == [(_passages(ben)[0], "K5 (Anna)")]


# ---- random programs ---------------------------------------------------------------------------------------------------------------
def _faults(p, made: dict[str, str]) -> list[str]:
    """What is wrong with the labels of copy `p`; `made`: {a label's note, "<passage>|<code id>": its passage}."""
    with p:
        st = codebooks.state_of(p.ws, "cb")
        removed = codebooks.frameworks.get("cb", p.ws).meta.get("removed") or {}
    name, whose = {c["uid"]: c["code"] for c in st["codes"]}, {c["code"]: c["uid"] for c in st["codes"]}

    def now_of(uid: str) -> str:
        seen = set()
        while uid not in name and uid not in seen and (removed.get(uid) or {}).get("merged_into_uid"):
            seen.add(uid)
            uid = removed[uid]["merged_into_uid"]
        return uid

    ends = {note: now_of(note.split("|")[1]) for note in made}
    lost = [f"{p.name}: the code of {note} is merged away into no code" for note, u in ends.items() if u not in name]
    want = {(made[note], name[u]) for note, u in ends.items() if u in name}
    out = lost + [f"{p.name}: counts {x} wrongly" for x in set(_counted(p)) - want]
    out += [f"{p.name}: does not count {x}" for x in want - set(_counted(p))]
    return out + [f"{p.name}: {note} stands under {code}" for code, note in _rows(p)
                  if code in whose and "|" in note and whose[code] != now_of(note.split("|")[1])]   # (the words of a label can wait
    # for its author's own file: then it says only that it is there)


def _program(people, seed: int) -> list[str]:
    rnd = random.Random(seed)
    _book(people[0], *people[1:], codes=THREE)
    clocks = {p.name: rnd.choice((-90, 0, 0, 30)) for p in people}
    pas, made, names = _passages(people[0])[:3], {}, ("K1", "K2", "K3", "K4", "K5")
    acts = itertools.count(1)

    def take(a, b):
        with _clock(clocks[a.name], next(acts)):
            f = a.send()
        with _clock(clocks[b.name], next(acts)):
            b.bring_in(f)
            if _offered(b) and rnd.random() < .7:
                _answer(b, True)

    for _ in range(16):
        p = rnd.choice(people)
        with p:
            ids = {c["code"]: c["uid"] for c in codebooks.state_of(p.ws, "cb")["codes"]}
        have = rnd.sample(sorted(ids), len(ids))
        free = [n for n in names if n not in ids]
        what = rnd.choice(("label", "label", "label", "take", "take", "take", "rename", "swap", "add", "merge", "reword"))
        with _clock(clocks[p.name], next(acts)):
            try:
                if what == "label":
                    x = rnd.choice(pas)
                    note = f"{pas.index(x)}|{ids[have[0]]}"
                    if (x, have[0]) not in _counted(p):   # (else the passage has it by another label: that one's words stay)
                        _label(p, have[0], note, pas=x)
                        made[note] = x
                elif what == "take":
                    take(rnd.choice([q for q in people if q is not p]), p)
                elif what == "rename" and free:
                    _change(p, {have[0]: rnd.choice(free)})
                elif what == "swap" and len(have) > 1:
                    _change(p, {have[0]: have[1], have[1]: have[0]})
                elif what == "add" and free:
                    _change(p, new=[rnd.choice(free)])
                elif what == "merge" and len(have) > 2:
                    _change(p, merge=(have[0], have[1]))
                elif what == "reword":
                    _change(p, reword=have[0])
            except ValueError:   # (a name that labels wait under)
                pass
    for _ in range(4):
        for a in people:
            for b in people:
                if a is not b:
                    take(a, b)
        for p in people:
            if _offered(p):
                with _clock(clocks[p.name], next(acts)):
                    _answer(p, True)
    return [x for p in people for x in _faults(p, made)]


LONG = os.environ.get("ENLENS_LONG_RANDOM") == "1"
SEEDS = int(os.environ.get("ENLENS_RENAME_SEEDS") or (40 if LONG else 12 if os.environ.get("CI") else 2))
FIRST = int(os.environ.get("ENLENS_RENAME_FIRST") or 0)

# Seeds that show a known limit (docs/manual/how-two-copies-come-together.md): after several changes to one
# codebook at the same time, a label can end under the wrong code. When it is fixed the seed passes and its mark must go.
KNOWN = (9, 15, 27)


def _seeds():
    for s in range(FIRST, FIRST + SEEDS):
        if s in KNOWN:
            yield pytest.param(s, marks=pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
                "Known limit: after several changes to one codebook at the same time, a label can end under the wrong code")))
        else:
            yield s


@pytest.mark.random
@pytest.mark.parametrize("seed", list(_seeds()))
def test_random_changes_at_the_same_time(abc, seed):  # noqa: F811
    assert _program(list(abc), seed) == []
