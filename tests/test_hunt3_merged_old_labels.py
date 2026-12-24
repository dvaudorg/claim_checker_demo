"""Merging codes where a passage has labels from before choices were kept by name, or the AI's and the keywords' labels beside a person's:
the passage keeps the code while one of its labels stands, every page says the same, and undoing the merge gives everything back."""
from __future__ import annotations

import pytest
from test_hunt1_merge import abc  # noqa: F401  (fixture)
from test_hunt3_merged_words import _back, _exchange, _mixed, _reject, clock  # noqa: F401  (`clock`: a fixture for every test)
from test_hunt3_renames import _book, _change, _label, _made, _names, _passages, give  # noqa: F401
from test_shared_folder import shared_dir  # noqa: F401  (fixture)

from enlens_claims import mixed, profile

TWO = ("K1", "K2")


def _forget_names(p) -> None:
    """The labels of this copy are from before choices were kept by name, and its reviews do not say which codes they speak about."""
    with p, p.ws.connect() as cx:
        cx.execute("DELETE FROM meta WHERE key LIKE 'choice:label:%'")
        cx.execute("UPDATE reviews SET proposed=json_remove(proposed, '$.about')")


def _counts(p) -> dict[str, str]:
    """{code: relevance} of what counts on the passage; every way to read it says the same."""
    names, pid = _names(p), _passages(p)[0]
    with p:
        ways = [profile.effective(p.ws, "cb"), profile.effective(p.ws, "cb", light=True), profile.effective(p.ws, "cb", passage_ids=[pid]),
                [r for n in names for r in profile.effective(p.ws, "cb", code=n)], mixed.told(p.ws, "cb")[0]]
        sheet = {r["Code"] for r in profile.label_sheets(p.ws, "cb")[0][1]}
    said = [{r["code"]: r["relevance"] for r in labs if r["code"] in names} for labs in ways]
    assert all(x == said[0] for x in said) and sheet == {*said[0]}, (said, sheet)
    return said[0]


@pytest.mark.parametrize("into", ["K1", "K2"])
def test_an_old_label_stands_when_a_new_one_beside_it_is_taken_back(abc, into):  # noqa: F811
    """Anna's label of K1 is from before. She labels the passage K2, takes that back, and merges the two: it has the code still."""
    anna = abc[0]
    _book(anna, codes=TWO)
    _label(anna, "K1", "the old one", "main")
    _forget_names(anna)
    _label(anna, "K2", "a new one", "mentioned")
    _reject(anna, "K2")
    assert _counts(anna) == {"K1": "main"}
    _change(anna, merge=(gone := "K2" if into == "K1" else "K1", into))
    assert _counts(anna) == {into: "main"}
    _back(anna, gone)
    assert _counts(anna) == {"K1": "main"}


@pytest.mark.parametrize("into", ["K1", "K2"])
@pytest.mark.parametrize("removed, counts", [("K1", "mentioned"), ("K2", "main"), (None, "mentioned")])
def test_of_two_old_labels_the_one_that_stands_or_the_later_counts(abc, into, removed, counts):  # noqa: F811
    anna = abc[0]
    _book(anna, codes=TWO)
    _label(anna, "K1", "first", "main")
    _label(anna, "K2", "second", "mentioned")
    if removed:
        _reject(anna, removed)
    _forget_names(anna)
    before = _counts(anna)
    _change(anna, merge=(gone := "K2" if into == "K1" else "K1", into))
    assert _counts(anna) == {into: counts}
    _back(anna, gone)
    assert _counts(anna) == before


@pytest.mark.parametrize("into", ["K1", "K2"])
@pytest.mark.parametrize("source", ["model", "keywords"])
@pytest.mark.parametrize("when", ["before the update", "after it"])
def test_rejecting_the_ais_label_of_one_code_leaves_a_colleagues_own_of_the_other(abc, give, into, source, when):  # noqa: F811
    """The AI gave K1, which Ben rejects, and Anna chose K2 by hand. In every copy the merged code counts, and nobody disagrees."""
    anna, ben, _carol = abc
    _book(*abc, codes=TWO)
    for p in abc:
        _made(p, "K1", source, at="2026-01-01T00:00:00+00:00")
    with ben:
        profile.set_label(ben.ws, ben.ws.scalar("SELECT label_id FROM labels WHERE source=?", (source,)), "reject")
    if when == "before the update":
        _forget_names(ben)
    _label(anna, "K2", "by hand", "mentioned")
    _exchange(give, abc)
    assert _counts(ben) == {"K2": "mentioned"}
    before = [_counts(p) for p in abc]
    _change(anna, merge=(gone := "K2" if into == "K1" else "K1", into))
    _exchange(give, abc)
    assert [_counts(p) for p in abc] == [{into: "mentioned"}] * 3
    assert [_mixed(p) for p in abc] == [[]] * 3
    _back(anna, gone)
    _exchange(give, abc)
    assert [_counts(p) for p in abc] == before


@pytest.mark.parametrize("into", ["K1", "K2"])
def test_not_this_code_takes_ones_own_old_label_away_after_the_merge_too(abc, give, into):  # noqa: F811
    """Anna's K2 is from before, and so is Ben's K1. Ben labels K2 as well, and she says that it is not K2: after the merge his K1 counts."""
    anna, ben, _carol = abc
    _book(*abc, codes=TWO)
    _label(ben, "K1", "his, from before", "main")
    _label(anna, "K2", "hers, from before", "mentioned")
    for p in (anna, ben):
        _forget_names(p)
    _label(ben, "K2", "a new one", "main")
    _exchange(give, abc, 1)
    _reject(anna, "K2")
    assert _counts(anna) == {"K1": "main"}
    _change(anna, merge=("K2" if into == "K1" else "K1", into))
    assert _counts(anna) == {into: "main"}


@pytest.mark.parametrize("into", ["K1", "K2"])
@pytest.mark.parametrize("sources", [("model", "model"), ("model", "keywords")], ids="-".join)
def test_who_rejected_the_ais_labels_of_both_codes_rejected_the_merged_one(abc, give, into, sources):  # noqa: F811
    anna, ben, _carol = abc
    _book(*abc, codes=TWO)
    lids = [[_made(p, code, source, at="2026-01-01T00:00:00+00:00") for code, source in zip(TWO, sources)] for p in abc][1]
    for lid in lids:
        with ben:
            profile.set_label(ben.ws, lid, "reject")
    _label(anna, "K2", "by hand", "mentioned")
    _exchange(give, abc)
    assert _counts(ben) == {}
    _change(anna, merge=("K2" if into == "K1" else "K1", into))
    _exchange(give, abc)
    assert [_counts(p) for p in abc] == [{into: "mentioned"}, {}, {into: "mentioned"}]
    assert [_mixed(p) for p in abc] == [[into]] * 3


@pytest.mark.parametrize("into", ["K1", "K2"])
@pytest.mark.parametrize("source", ["model", "keywords"])
def test_agreeing_with_the_ais_label_stands_beside_rejecting_the_other_code(abc, give, into, source):  # noqa: F811
    """Anna agrees that the passage is K1, as the AI says, and then takes her own K2 from before away: it is K1 in every copy, before and
    after the two are one."""
    anna, *_others = abc
    _book(*abc, codes=TWO)
    lid = [_made(p, "K1", source, at="2026-01-01T00:00:00+00:00") for p in abc][0]
    _label(anna, "K2", "the old one", "mentioned")
    _forget_names(anna)
    with anna:
        profile.set_label(anna.ws, lid, "accept")
    _reject(anna, "K2")
    _exchange(give, abc)
    assert [_counts(p) for p in abc] == [{"K1": "main"}] * 3
    _change(anna, merge=("K2" if into == "K1" else "K1", into))
    _exchange(give, abc)
    assert [_counts(p) for p in abc] == [{into: "main"}] * 3 and [_mixed(p) for p in abc] == [[]] * 3


@pytest.mark.parametrize("into", ["K1", "K2"])
def test_the_ai_gave_both_codes_and_one_was_rejected(abc, into):  # noqa: F811
    """What counts today: rejecting the AI's label of the code that stays rejects the merged one; of the code that goes it says nothing."""
    anna = abc[0]
    _book(anna, codes=TWO)
    _made(anna, "K1")
    lid = _made(anna, "K2")
    with anna:
        profile.set_label(anna.ws, lid, "reject")
    _change(anna, merge=(gone := "K2" if into == "K1" else "K1", into))
    assert _counts(anna) == ({} if into == "K2" else {"K1": "main"})
    _back(anna, gone)
    assert _counts(anna) == {"K1": "main"}


@pytest.mark.parametrize("source", ["model", "keywords"])
@pytest.mark.parametrize("when", ["before the update", "after it"])
def test_taking_ones_own_old_label_away_leaves_the_ais_in_every_copy(abc, give, source, when):  # noqa: F811
    """Anna gave K1 by hand before choices had names, and takes that back; the AI gave it too. Then K1 and K2 are merged and undone."""
    anna, *_rest = abc
    _book(*abc, codes=TWO)
    for p in abc:
        _made(p, "K1", source, at="2026-01-01T00:00:00+00:00")
    _label(anna, "K1", "hers", "mentioned")
    if when == "before the update":
        _reject(anna, "K1")
    _forget_names(anna)
    if when == "after it":
        _reject(anna, "K1")
    assert _counts(anna)
    _exchange(give, abc)
    assert [sorted(_counts(p)) for p in abc] == [["K1"]] * 3 and [_mixed(p) for p in abc] == [[]] * 3
    _change(anna, merge=("K1", "K2"))
    _exchange(give, abc)
    assert [sorted(_counts(p)) for p in abc] == [["K2"]] * 3 and [_mixed(p) for p in abc] == [[]] * 3
    _back(anna, "K1")
    _exchange(give, abc)
    assert [sorted(_counts(p)) for p in abc] == [["K1"]] * 3


def test_rejecting_a_colleagues_old_label_is_still_not_this_code(abc, give):  # noqa: F811
    """The AI gave K1 and Anna did by hand, before choices had names. Ben rejects hers: Carol does not count the passage, and all see it Mixed."""
    anna, ben, _carol = abc
    _book(*abc, codes=TWO)
    for p in abc:
        _made(p, "K1", "model", at="2026-01-01T00:00:00+00:00")
    _label(anna, "K1", "hers", "mentioned")
    _forget_names(anna)
    _exchange(give, abc)
    _reject(ben, "K1")
    _exchange(give, abc)
    assert [_counts(p) for p in abc][1:] == [{}, {}] and [_mixed(p) for p in abc] == [["K1"]] * 3


def test_who_took_their_old_label_away_and_rejected_the_ais_rejected_it(abc, give):  # noqa: F811
    anna, *_rest = abc
    _book(*abc, codes=TWO)
    for p in abc:
        _made(p, "K1", "model", at="2026-01-01T00:00:00+00:00")
    _label(anna, "K1", "hers", "mentioned")
    with anna:
        profile.set_label(anna.ws, profile.label_id("cb", _passages(anna)[0], "K1", "model"), "reject")
    _reject(anna, "K1")
    _forget_names(anna)
    _exchange(give, abc)
    assert [_counts(p) for p in abc] == [{}] * 3
