"""What the Search page and the concept pages count and say they found."""
from __future__ import annotations

import random
from itertools import combinations, product
from types import SimpleNamespace

import pytest
from concept_corpus import write

from enlens_claims import codebooks, conceptpaths, concordance, embed, ingest, profile, terms
from enlens_claims.gui.api_explore import ExploreApi
from enlens_claims.search import passage_index
from enlens_claims.store import Workspace

PAD = " The ministry keeps a long list of partners, sites and permits, reviewed every year by its own staff." * 3


@pytest.fixture
def project(tmp_path):
    made = []

    def make(*texts: str, pad: str = PAD) -> Workspace:
        d = tmp_path / f"docs{len(made)}"
        d.mkdir()
        for i, t in enumerate(texts):
            (d / f"{i}.txt").write_text(t + pad, encoding="utf-8")
        ws = Workspace.create(tmp_path / f"ws{len(made)}")
        ingest.ingest(ws, [d])
        made.append(ws)
        return ws

    yield make
    for ws in made:
        ws.close_all()


# ---- search ---------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("word", ["these", "there", "where", "while", "does", "therefore"])
def test_a_common_word_alone_is_found(project, word):
    """"is" is found when searched alone, by reading every passage. The stem of "these" ("thes") is no stop word, so the
    index was asked for it, and the index holds no stop words."""
    ws = project("There is a port where these ships wait, while nobody does a thing; therefore it is slow.")
    assert concordance.search(ws, "is")["total"] == 2
    r = concordance.search(ws, word)
    assert r["total"] == 1 and r["other_forms"] == []   # (not "thesis", for "these")


def test_only_common_words_alone_read_every_passage(project):
    ws = project("These ships carry hydrogen to the port.", "Nobody in the town reads a thesis about these birds.")
    idx = passage_index(ws)

    def read(q, mode="any"):
        return len(concordance._candidates(idx, concordance.parse(q, mode)))

    assert len(idx.ids) == 2 and read("these") == read('"in the"') == read("in the", "phrase") == 2
    for mode in concordance.MODES:
        assert read("these hydrogen", mode) == read('"to the port"', mode) == read('"in the" hydrogen', mode) == 1, mode


@pytest.mark.parametrize("q, mode", [("not only", "phrase"), ('"not only"', "any")])
def test_a_phrase_of_common_words_is_found(project, q, mode):
    ws = project("Hydrogen is not only cheap, it is also clean.")
    assert [x["node"] for x in concordance.search(ws, q, mode=mode)["lines"]] == ["not only"]


@pytest.mark.parametrize("q", ['hydrogen "green hydrogen"', '"green hydrogen" "green hydrogens"'])
def test_a_place_found_twice_counts_once(project, q):
    ws = project("The port sells green hydrogen to ships.")
    r = concordance.search(ws, q)
    assert (r["total"], r["per_doc"][0]["hits"]) == (1, 1)


def test_places_that_only_overlap_count_apart(project):
    ws = project("The port sells into a green hydrogen economy; hydrogen is dear.")
    r = concordance.search(ws, '"green hydrogen" "hydrogen economy" hydrogen')
    assert sorted(x["node"] for x in r["lines"]) == ["green hydrogen", "hydrogen", "hydrogen economy"]


def test_all_the_words_means_every_phrase(project):
    """The passage has "green" and "hydrogen", but nowhere "green hydrogen"."""
    ws = project("A fuel cell runs on hydrogen in a building painted green.")
    assert concordance.search(ws, '"green hydrogen"', mode="all")["total"] == 0
    assert concordance.search(ws, '"fuel cell" "green hydrogen"', mode="all")["total"] == 0
    both = project("A fuel cell runs on green hydrogen.")
    assert concordance.search(both, '"fuel cell" "green hydrogen"', mode="all")["total"] == 2


def test_near_does_not_depend_on_the_order_typed(project):
    """Beta and gamma are 8 words apart: not within 4 words of each other."""
    ws = project("Beta one two three alpha four five six gamma.")
    got = {q: concordance.search(ws, q, mode="near", near=4)["total"]
           for q in ("beta alpha gamma", "gamma alpha beta", "alpha beta gamma")}
    assert got == {"beta alpha gamma": 0, "gamma alpha beta": 0, "alpha beta gamma": 0}


def test_near_finds_the_shortest_stretches_that_hold_every_word():
    """Against every choice of one place for each word (or phrase) of short made-up texts."""
    rnd = random.Random(7)
    for _ in range(400):
        text = [rnd.choice("abcx") for _ in range(rnd.randint(1, 12))]
        near = rnd.randint(1, 4)
        items = [[(i, i) for i, t in enumerate(text) if t == w] for w in "ab"[:rnd.randint(1, 2)]]
        items.append([(i, i + 1) for i in range(len(text) - 1) if text[i:i + 2] == ["c", "a"]] if rnd.random() < .5 else
                     [(i, i) for i, t in enumerate(text) if t == "c"])
        rnd.shuffle(items)
        fits = {(min(a for a, _b in ch), max(b for _a, b in ch)) for ch in product(*items)
                if all(y[0] - x[1] <= near for x in ch for y in ch)}
        want = sorted(f for f in fits if not any(o != f and f[0] <= o[0] and o[1] <= f[1] for o in fits))
        assert sorted(concordance._near_spans(items, near)) == want, (text, near, items)


def test_a_word_beside_a_phrase_is_near_it(project):
    ws = project("The port sells green hydrogen tankers.")
    assert concordance.search(ws, "hydrogen tankers", mode="near", near=1)["total"] == 1
    assert concordance.search(ws, '"green hydrogen" tankers', mode="near", near=1)["total"] == 1


def test_a_form_already_searched_is_not_offered_as_left_out(project):
    ws = project("Commuters like commuting by train.")
    assert [f["word"] for f in concordance.search(ws, "commuting")["other_forms"]] == ["commuters"]
    r = concordance.search(ws, "commuting commuters")
    assert r["total"] == 2 and r["other_forms"] == []
    # inside a phrase it is not searched for by itself
    r = concordance.search(ws, 'commuting "commuters like"')
    assert [f["word"] for f in r["other_forms"]] == ["commuters"]


def test_words_nearby_are_not_counted_more_often_than_they_occur(project):
    ws = project("Severe water stress and severe water stress.")
    w = next(w for w in concordance.collocates(ws, "water stress", min_count=1)["words"] if w["word"] == "severe")
    assert w["corpus"] == 2
    assert w["count"] == 2
    apart = project("Severe water. The clerk wrote down every single request before anybody left. Water, severe.")
    w = next(w for w in concordance.collocates(apart, "water", min_count=1)["words"] if w["word"] == "severe")
    assert (w["count"], w["corpus"]) == (2, 2)


class _Emb:
    model = "hash-embed"

    def embed(self, texts):
        return [[1.0, float(len(t) % 7)] for t in texts]


def test_search_by_meaning_keeps_to_the_code_asked_for(loaded):
    codebooks.create(loaded, "water", "Water", "project", "csv", {"csv": "code,description\nA,Water use\nB,Birds\n"})
    pids = [r[0] for r in loaded.query("SELECT passage_id FROM passages WHERE section='body' ORDER BY passage_id")]
    profile.add_label(loaded, "water", pids[0], "A")
    emb = _Emb()
    embed.build(loaded, emb)
    here = SimpleNamespace(app=SimpleNamespace(ws=lambda name: loaded, _embedder_for=lambda ws: emb))
    here._search_args = lambda q: ExploreApi._search_args(here, q)

    def found(**q):
        got = ExploreApi.get_search(here, "P", {"q": ["water"], "mode": ["meaning"], "limit": ["30"], **q})
        return {p["passage_id"] for p in got["passages"]}

    assert found(code=["water:A"]) == {pids[0]}
    assert found(code=["water:B"]) == set()          # a code no passage has
    assert found() == set(pids[:30]) or len(found()) == 30


# ---- concepts -------------------------------------------------------------------------------------------------------
TALK = "The council met in the hall to discuss roads, schools and the library. " * 9


def test_a_path_from_a_common_concept_is_found_as_the_way_back_is(project):
    """Desalination is mentioned with hydrogen three times in five, but 30 rarer words always are: hydrogen's 25
    strongest neighbours leave desalination out, desalination's hold hydrogen."""
    rare = [a + b for a in ("bal", "cor", "dun", "fen", "gim", "hol") for b in ("tark", "merin", "vost", "lupar", "zind")]
    paras = [f"Hydrogen; {n}. {TALK}" for n in rare] + [f"Hydrogen; desalination. {TALK}"] * 3 + \
        [f"Desalination. {TALK}"] * 2 + [TALK] * 60
    ws = project(*(f"Report {n}\n\n" + "\n\n".join(paras) for n in ("one", "two", "three")), pad="")
    terms.build(ws)
    h, d = terms.find_term(ws, "hydrogen"), terms.find_term(ws, "desalination")
    back = conceptpaths.paths(ws, d, h)["paths"]
    assert len(back[0]["steps"]) == 1 and len(back[0]["steps"][0]["bridges"]) == 3
    there = conceptpaths.paths(ws, h, d)["paths"]
    assert there and len(there[0]["steps"]) == 1


def test_every_path_is_the_way_back_turned_round(tmp_path, monkeypatch):
    ws = Workspace.create(tmp_path / "ws")
    ingest.ingest(ws, [write(tmp_path / "docs")["solar"].parent])
    terms.build(ws)
    monkeypatch.setattr(conceptpaths, "NEIGHBOURS", 4)

    def chains(a, b, turned=False):
        return [(p["cost"], [(s["from"]["node"], s["to"]["node"])[::-1 if turned else 1] + (s["pmi"],)
                             for s in p["steps"]][::-1 if turned else 1]) for p in conceptpaths.paths(ws, a, b)["paths"]]

    ids = [r[0] for r in ws.query("SELECT term_id FROM terms ORDER BY tf DESC, term_id LIMIT 14")]
    several = 0
    for a, b in combinations(ids, 2):
        there = chains(a, b)
        assert there == chains(b, a, turned=True), (a, b)
        several += len(there) > 1
    assert several > 3
    ws.close_all()


def test_a_neighbour_written_with_its_abbreviation_is_not_counted_twice(project):
    """The concept's two wordings stand in the same 18 passages: 18, not 36."""
    paras = [f"Electrolysers; proton exchange membrane (PEM). {TALK}"] * 6 + [f"Electrolysers. {TALK}"] * 3 + [TALK] * 5
    ws = project(*(f"Paper {n}\n\n" + "\n\n".join(paras) for n in ("one", "two", "three")), pad="")
    terms.build(ws)
    e = terms.find_term(ws, "electrolysers")
    g = conceptpaths._Graph(ws)
    pem = g.node(terms.find_term(ws, "proton exchange membrane"))
    assert len(g.terms_of(pem)) == 2 and g.neighbours(e)[pem] > 0.5
    docs = [r[0] for r in ws.query("SELECT doc_id FROM documents")]
    seen = conceptpaths.compare_groups(ws, e, {"A": docs, "B": docs[:1]})["groups"][0]["neighbours"]
    assert {n["node"]: n["pmi"] for n in seen}[pem] == round(g.neighbours(e)[pem], 2)
