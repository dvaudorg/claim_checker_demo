"""Work done once: what a page, a press or a download looks at grows with what it shows, not with the project. Each test counts
looks (rows read, calls), never seconds, and holds the answer to the plain way of working it out."""
from __future__ import annotations

import io

import pytest
from test_hunt1_merge import abc  # noqa: F401  (fixture)
from test_hunt3_renames import _book, _passages
from test_hunt3_who_chose import MAIN, _label, ticks  # noqa: F401  (ticks: a fixture)

from enlens_claims import claimcheck, profile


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
