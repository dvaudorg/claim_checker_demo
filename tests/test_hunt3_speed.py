"""Work done once: what a page, a press or a download looks at grows with what it shows, not with the project. Each test counts
looks (rows read, calls), never seconds, and holds the answer to the plain way of working it out."""
from __future__ import annotations

import io

from enlens_claims import claimcheck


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
