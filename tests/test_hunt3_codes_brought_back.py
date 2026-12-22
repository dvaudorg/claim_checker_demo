"""A code somebody removed and brought back: it comes back, with its labels, in the copy of a colleague who had taken the removal, and
does not go again from the copy that brought it back. A colleague who removed it themselves keeps their removal, and is offered it."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from test_hunt1_merge import abc  # noqa: F401  (fixture)
from test_hunt3_renames import _answer, _change, _counted, _label, _names, _offered, _passages, _rows, give  # noqa: F401  (`give`: a fixture)
from test_hunt3_renames import _book as _make
from test_hunt3_renames_and_back import _back, _restore_with
from test_shared_folder import shared_dir  # noqa: F401  (fixture)

from enlens_claims import codebooks

THREE = {"K1", "K2", "K3"}


def _book(*people) -> None:
    _make(*people, codes=sorted(THREE))


def _unsaid(p) -> None:
    """The copy's codebook as an earlier ENLENS leaves it: it does not say that a code was brought back."""
    with p:
        side = Path(p.ws.root) / "frameworks" / "cb.json"
    meta = json.loads(side.read_text(encoding="utf-8"))
    del meta["brought_back"]
    side.write_text(json.dumps(meta), encoding="utf-8")


def _asked(p) -> list[tuple]:
    """The versions waiting beside this copy's: (the code's name, whether it is removed here)."""
    with p:
        return [(c["theirs"]["code"], c["removed_here"]) for c in codebooks.clashes(p.ws, "cb")]


@pytest.mark.parametrize("earlier", [False, True], ids=["", "by an earlier version"])
@pytest.mark.parametrize("changed", [False, True], ids=["", "Ben changed another code"])
@pytest.mark.parametrize("how", ["brought back", "restored", "under another name"])
@pytest.mark.parametrize("maker", [True, False], ids=["the maker's", "a colleague's"])
def test_a_code_brought_back_comes_back_in_the_copy_that_took_the_removal(abc, give, maker, how, changed, earlier):  # noqa: F811
    anna, ben, carol = abc
    _book(anna, ben, carol)
    one, other = (anna, ben) if maker else (ben, anna)
    _label(other, "K3", "a label", pas=_passages(other)[0])
    give(other, one)
    _change(one, drop=("K3",))
    give(one, other)
    assert _names(other) == {"K1", "K2"} and _counted(other) == []
    if changed:
        _change(other, reword="K1")
    if how == "restored":
        _restore_with(one, "K3")
    else:
        _back(one, "K3")
        if how == "under another name":
            _change(one, {"K3": "K7"})
    name, want = ("K7", {"K1", "K2", "K7"}) if how == "under another name" else ("K3", THREE)
    if earlier:
        _unsaid(one)
    f = one.send()
    lines = other.bring_in(f)["lines"]
    if _offered(other):   # (Ben's rename moves Anna's label once she says so)
        _answer(other, True)
    assert _names(other) == want, lines
    assert _counted(other) == [(_passages(other)[0], name)]
    assert _asked(other) == []
    if not earlier:
        for _ in range(2):
            for a, b in ((other, one), (one, carol), (other, carol), (carol, one), (one, other)):
                give(a, b)
    assert _names(one) == _names(other) == want and _asked(one) == _asked(other) == []
    assert _counted(one) == [(_passages(one)[0], name)]


def test_a_code_brought_back_does_not_go_again_with_a_colleagues_next_file(abc, give):  # noqa: F811
    """Ben, who took the removal, changes another code before he hears that Anna brought the code back."""
    anna, ben, _carol = abc
    _book(anna, ben)
    _label(ben, "K3", "his")
    give(ben, anna)
    _change(anna, drop=("K3",))
    give(anna, ben)
    _back(anna, "K3")
    _change(ben, reword="K1")
    give(ben, anna)
    assert _names(anna) == THREE and len(_counted(anna)) == 1
    give(anna, ben)
    assert _names(ben) == THREE and len(_counted(ben)) == 1


@pytest.mark.parametrize("answer", ["mine", "theirs"])
def test_a_colleague_who_removed_the_code_too_keeps_the_removal_and_is_offered_it(abc, give, answer):  # noqa: F811
    anna, ben, _carol = abc
    _book(anna, ben)
    _label(ben, "K3", "his")
    _change(ben, drop=("K3",))
    _change(anna, drop=("K3",))
    _back(anna, "K3")
    for _ in range(2):
        give(anna, ben)
        assert _names(ben) == {"K1", "K2"} and _asked(ben) == [("K3", True)]
        give(ben, anna)
        assert _names(anna) == THREE and _asked(anna) == []
    with ben:
        codebooks.settle_clash(ben.ws, "cb", codebooks.clashes(ben.ws, "cb")[0]["uid"], answer)
    for _ in range(2):
        give(ben, anna)
        give(anna, ben)
        assert _names(ben) == (THREE if answer == "theirs" else {"K1", "K2"}) and _asked(ben) == []
        assert _names(anna) == THREE and len(_counted(anna)) == 1
    assert len(_counted(ben)) == (answer == "theirs")


def test_a_code_brought_back_and_removed_again_stays_removed(abc):  # noqa: F811
    """Also when a file from between the two comes late, to a copy that took it then or not."""
    anna, ben, carol = abc
    _book(anna, ben, carol)
    _label(ben, "K3", "his")
    anna.bring_in(ben.send())
    files = []
    for n in range(3):
        _back(anna, "K3") if n == 1 else _change(anna, drop=("K3",))
        files.append(anna.send())
    for i, there in ((0, False), (1, True), (2, False), (1, False), (0, False)):
        ben.bring_in(files[i])
        assert (_names(ben) == THREE) == there
    for i in (0, 2, 1, 0):
        carol.bring_in(files[i])
        assert _names(carol) == {"K1", "K2"}
    anna.bring_in(ben.send())
    assert _names(anna) == {"K1", "K2"} and _rows(anna) == [("K3", "his")]
    _back(anna, "K3")
    for p in (ben, carol):
        p.bring_in(anna.send())
        assert _names(p) == THREE and len(_counted(p)) == 1


def test_a_later_removal_by_someone_who_had_the_code_back_goes_everywhere(abc, give):  # noqa: F811
    anna, ben, carol = abc
    _book(anna, ben, carol)
    _change(anna, drop=("K3",))
    give(anna, ben)
    _back(anna, "K3")
    give(anna, ben)
    give(anna, carol)
    _change(ben, drop=("K3",))
    give(ben, anna)
    give(ben, carol)
    assert _names(anna) == _names(ben) == _names(carol) == {"K1", "K2"}
    assert _asked(anna) == _asked(ben) == _asked(carol) == []
