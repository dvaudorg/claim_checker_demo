"""Work done once: what a page, a press or a download looks at grows with what it shows, not with the project. Each test counts
looks (rows read, calls), never seconds, and holds the answer to the plain way of working it out."""
from __future__ import annotations

import io
import random
from array import array
from collections import Counter

import pytest
from test_hunt1_merge import abc  # noqa: F401  (fixture)
from test_hunt3_renames import _book, _passages
from test_hunt3_who_chose import MAIN, _label, ticks  # noqa: F401  (ticks: a fixture)

from enlens_claims import choices, claimcheck, concordance, conceptmap, mixed, profile, searchindex, terms, textutil


def _counted(monkeypatch, module, name: str) -> list:
    """Every answer of a function from now on, in a list."""
    real, got = getattr(module, name), []

    def counted(*a, **k):
        got.append(real(*a, **k))
        return got[-1]

    monkeypatch.setattr(module, name, counted)
    return got


# ---------------------------------------------------------------------------------------------
# downloads
# ---------------------------------------------------------------------------------------------
def test_a_row_of_an_excel_file_is_written_without_looking_at_the_rows_before_it(monkeypatch):
    from openpyxl import load_workbook
    from openpyxl.worksheet.worksheet import Worksheet

    looks, real = [], Worksheet.max_row
    monkeypatch.setattr(Worksheet, "max_row", property(lambda s: looks.append(1) or real.fget(s)))
    rows = [{"Quote": q, "n": i} for i, q in enumerate(["=1+1", "#N/A", "plain", "", None, "+3"] * 20)]
    out = io.BytesIO()
    claimcheck.write_xlsx(rows, out)
    assert len(looks) < 10
    monkeypatch.undo()
    cells = list(load_workbook(out).active.iter_rows(min_row=2))
    assert [(r[0].value, r[1].value) for r in cells] == [(x["Quote"] or None, x["n"]) for x in rows]
    assert {r[0].data_type for r in cells if r[0].value} == {"s"}   # (text, never a formula)


def test_the_key_terms_of_a_document_take_apart_only_the_terms_that_come_near_the_page():
    split = []

    class Stems(str):
        def split(self, *a):
            split.append(self)
            return str.split(self, *a)

    class Ws:
        def _conn(self):
            return self

        def execute(self, sql, args=()):
            return [(f"t{i}",) for i in range(300) for _ in range(300 - i)]

    info = {f"t{i}": (f"term {i:03d}", Stems(f"term{i}"), 1) for i in range(300)}
    got = terms.key_terms(Ws(), doc_id="d", n=5, _docs=10, _info=info)
    assert [t["term_id"] for t in got] == [f"t{i}" for i in range(5)] and [t["mentions"] for t in got] == [300, 299, 298, 297, 296]
    assert set(got[0]) == {"term_id", "label", "mentions", "score"} and len(split) == 5


# ---------------------------------------------------------------------------------------------
# labels
# ---------------------------------------------------------------------------------------------
@pytest.fixture
def labelled(abc):  # noqa: F811
    """Ben agrees with every label Anna gave to every passage."""
    anna, ben, carol = abc
    _book(anna, ben, carol)
    for i in range(len(_passages(anna))):
        for code in ("K1", "K2"):
            _label(anna, MAIN, code=code, pas=i)
    ben.bring_in(anna.send())
    with ben:
        for lid in [r[0] for r in ben.ws.query("SELECT label_id FROM labels WHERE framework='cb' ORDER BY label_id")]:
            profile.set_label(ben.ws, lid, "accept")
    return ben


def test_a_press_on_a_label_reads_the_reviews_of_its_passage_only(labelled, monkeypatch):
    with labelled as p:
        lid = p.ws.scalar("SELECT label_id FROM labels WHERE framework='cb' ORDER BY label_id LIMIT 1")
        read = _counted(monkeypatch, profile, "_reviews")
        profile.set_label(p.ws, lid, "accept")
        assert read and all(set(r) <= {lid} for r in read)
        whole = {r["label_id"]: r for r in profile.effective(p.ws, "cb")}
        for pid in _passages(p):   # and what counts is the same, asked for one passage or for all
            assert {r["label_id"]: r for r in profile.effective(p.ws, "cb", passage_ids=[pid])} == {
                k: r for k, r in whole.items() if r["passage_id"] == pid}


def test_a_documents_codes_read_the_reviews_of_that_document_only(labelled, monkeypatch):
    with labelled as p:
        docs = {r[0] for r in p.ws.query("SELECT DISTINCT doc_id FROM labels WHERE framework='cb'")}
        assert len(docs) > 1
        for d in docs:
            read = _counted(monkeypatch, profile, "_reviews")
            profile.doc_profile(p.ws, "cb", d)
            its = {r[0] for r in p.ws.query("SELECT label_id FROM labels WHERE framework='cb' AND doc_id=?", (d,))}
            assert read and all(set(r) == its for r in read)
            monkeypatch.undo()


def test_where_everybody_agrees_nobodys_word_is_worked_out(labelled, monkeypatch):
    with labelled as p:
        asked = _counted(monkeypatch, choices, "voices")
        assert mixed.places(p.ws, "cb") == {} and not asked
        lid = p.ws.scalar("SELECT label_id FROM labels WHERE framework='cb' ORDER BY label_id LIMIT 1")
        profile.set_label(p.ws, lid, "change", relevance="mentioned")
        assert len(mixed.places(p.ws, "cb")) == 1 and len(asked) == 1


def _all(cs, reviews):
    return mixed.choices.mixed(choices.voices(cs, reviews, lambda p: p))


def test_the_look_that_finds_everybody_agrees_is_never_wrong():
    """Against the words of everybody, over made-up choices and reviews: where `_all_agree` says yes, nothing is Mixed."""
    rng, yes = random.Random(5), 0
    says = [["main", "not_stated"], ["mentioned", "not_stated"], ["main", "helps"], [None, None]]
    for _ in range(4000):
        few = rng.sample(says, rng.choice((1, 1, 2)))
        cs = {p: {"v": rng.choice(few), "at": f"2026-01-0{rng.randrange(1, 9)}", "how": rng.choice(("own", "copy"))}
              for p in rng.sample(("", "a", "b", "c"), rng.randrange(1, 4))}
        row = {"relevance": (v := rng.choice(list(cs.values()))["v"])[0], "direction": v[1]}
        on: dict = {}
        for _ in range(rng.randrange(1, 4)):
            seen = rng.choice(few)
            x = {"decision": rng.choice(("accept", "accept", "accept", "reject", "change")), "who": rng.choice("abc"),
                 "at": f"2026-01-0{rng.randrange(1, 9)}", "note": None, "proposed": {"relevance": seen[0], "direction": seen[1]}}
            x["corrected"] = {"relevance": "main"} if x["decision"] == "change" else None
            on.setdefault(rng.choice(("person", "model", "p1")), []).append({**x, "stored": mixed._as_stored(x["proposed"])})
        if mixed._all_agree(row, {p: choices.dumps(c) for p, c in cs.items()}, on):
            yes += 1
            assert not _all(cs, on), (cs, on)
    assert yes > 200


# ---------------------------------------------------------------------------------------------
# words
# ---------------------------------------------------------------------------------------------
def test_each_kind_of_character_is_normalised_once(monkeypatch):
    asked = _counted(monkeypatch, textutil, "_norm_cluster")
    text = "Caf\u00e9 e\u0301t\u00e9 \u2026 \ufb01nal  words, " * 50
    norm, starts, ends = textutil._normalise_spans(text)
    assert len(asked) <= len(set(text)) + 50   # (and each letter with a mark of its own beside it)
    assert norm.startswith("caf\u00e9 \u00e9t\u00e9 ... final words, caf") and len(norm) == len(starts) == len(ends)
    assert text[starts[5]:ends[5]] == "e\u0301"


def test_a_search_for_words_takes_only_those_words_of_a_passage(loaded, monkeypatch):
    whole = {}
    for q in ("water hydrogen", '"water stress" jobs'):
        whole[q] = [(x["passage_id"], x["start"], x["end"]) for x in concordance.search(loaded, q)["lines"]]
        assert whole[q]
    concordance._KEPT.clear()
    got = _counted(monkeypatch, concordance, "token_spans")
    r = concordance.search(loaded, "water hydrogen")
    split = [t for ts in got[1:-len(r["other_forms"]) or None] for t in ts]   # (the first: the search's own words)
    assert len(split) == r["total"] and [(x["passage_id"], x["start"], x["end"]) for x in r["lines"]] == whole["water hydrogen"]


def test_the_index_of_words_takes_in_each_documents_words_in_one_pass(tmp_path, monkeypatch):
    from enlens_claims.store import Workspace

    ws = Workspace.create(tmp_path / "p")
    words = ["water", "power", "grid", "jobs", "export", "hydrogen", "region"]
    rng = random.Random(2)
    with ws.connect() as cx:   # two documents whose passages come between each other, and one with a part left out
        for d in ("a", "b", "c"):
            cx.execute("INSERT INTO documents(doc_id, title) VALUES (?, ?)", (d, d))
        for i in range(30):
            d = "c" if i > 22 else "ab"[i % 2]
            cx.execute("INSERT INTO passages(passage_id, doc_id, seq, start, end, section, text) VALUES (?,?,?,0,0,?,?)",
                       (f"p{i:02d}", d, i, "references" if i % 7 == 0 else "body", " ".join(rng.choices(words, k=5)) + f" only{i}"))
    looks = []

    class Looked(array):
        def __getitem__(self, k):
            looks.append(k)
            return array.__getitem__(self, k)

    real = searchindex._unpack
    monkeypatch.setattr(searchindex, "_unpack", lambda blob, kind: Looked("I", real(blob, kind)) if kind == "triples" else real(blob, kind))
    for everything in (False, True):
        looks.clear()
        _rows, bm25, _pos, ids, _doc = searchindex.load(ws, everything)
        assert len(looks) == 3 * 3   # (three columns of each document)
        text = {r[0]: Counter(textutil.tokens(r[1])) for r in ws.query("SELECT passage_id, text FROM passages")}
        want: dict[str, list] = {}
        for i, pid in enumerate(ids):
            for t, n in text[pid].items():
                want.setdefault(t, []).append((i, n))
        assert {t: list(p) for t, p in bm25.postings.items()} == want
    ws.close_all()


# ---------------------------------------------------------------------------------------------
# the concept map
# ---------------------------------------------------------------------------------------------
def test_pairs_of_concepts_are_counted_from_their_passages_not_pair_by_pair(loaded):
    terms.build(loaded)
    names = [r[0] for r in loaded.query("SELECT term_id FROM terms ORDER BY term_id LIMIT 40")]
    g = conceptmap._Graph(loaded)
    nodes = sorted({g.node(t) for t in names})
    held = {n: {r[0] for t in g.terms_of(n) for r in loaded.query("SELECT passage_id FROM term_mentions WHERE term_id=?", (t,))}
            for n in nodes}
    said: list[str] = []
    with conceptmap._Scope(loaded, g, conceptmap.Filters()) as sc:
        scope = {r[0] for r in sc.cx.execute(f"SELECT passage_id FROM {conceptmap._T_PS}")}
        sc.cx.set_trace_callback(said.append)
        for least in (1, 2):
            assert sc.together(nodes, least) == {
                (i, j): n for i in range(len(nodes)) for j in range(i + 1, len(nodes))
                if (n := len(held[nodes[i]] & held[nodes[j]] & scope)) >= least}
        sc.cx.set_trace_callback(None)
    assert not any(conceptmap._T_PI.split(".")[1] in s for s in said)   # (no row for each passage of each concept)


def test_a_map_of_one_document_does_not_fetch_the_mentions_of_the_others(loaded):
    terms.build(loaded)
    g = conceptmap._Graph(loaded)
    nodes = sorted({g.node(r[0]) for r in loaded.query("SELECT term_id FROM terms ORDER BY term_id")})
    mentions = "SELECT {} FROM term_mentions m JOIN passages p ON p.passage_id=m.passage_id "
    doc = loaded.scalar(mentions.format("p.doc_id") + "GROUP BY p.doc_id ORDER BY COUNT(*) LIMIT 1")
    every, there = loaded.scalar(mentions.format("COUNT(*)")), loaded.scalar(mentions.format("COUNT(*)") + "WHERE p.doc_id=?", (doc,))
    assert 0 < there < every
    fetched = []

    class Rows:
        """A connection that notes every row it gives."""
        def __init__(self, cx):
            self.cx = cx

        def execute(self, *a):
            rows = self.cx.execute(*a).fetchall()
            fetched.extend(rows)
            return rows

        def executemany(self, *a):
            return self.cx.executemany(*a)

    with conceptmap._Scope(loaded, g, conceptmap.Filters(docs=[doc])) as sc:
        passages, real = sc.total(), sc.cx
        sc.cx = Rows(real)
        sc.together(nodes)
        sc.cx = real
    assert 0 < len(fetched) <= passages + there


def test_a_phrase_is_looked_for_only_where_its_first_word_stands(monkeypatch):
    text = "The people in the file said that the file of the archive was the Files, and a file is a file. " * 5
    looked = _counted(monkeypatch, concordance, "_phrase_at")
    for typed, exact in (('"the file"', False), ('"file of the archive"', False), ('"file"', True)):
        q = concordance.parse(typed, exact=exact)
        toks = textutil.token_spans(text, keep_stop=True)
        del looked[:]
        hits = concordance._hits_in(text, q, None)
        st, w = q.phrases[0][0]
        begins = sum(t[3] == w if exact or textutil.is_stop(w) else t[2] == st for t in toks)
        assert hits and len(looked) == begins < len(toks) / 3

