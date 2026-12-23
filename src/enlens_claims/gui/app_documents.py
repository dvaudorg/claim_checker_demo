"""A project's documents in the app: the list, the text with its blocks, what is left out or read, and adding sources.

Split out of server.py: `App` takes this class as a base; the public methods are the same."""
from __future__ import annotations

import bisect
import json
import re
from collections import Counter
from pathlib import Path

from .api_common import UPLOAD_BATCH_MAX, ApiError, Job, _body_text, _path_text, page_images_available, reading_report
from .. import access, bibliography, embed, home, ingest, sync
from ..llm import BackendError
from ..sources import document_overview
from ..store import now as _now


class DocumentsMixin:
    def documents(self, name: str) -> dict:
        ws = self.ws(name)
        s = self.settings()
        docs = document_overview(ws)
        acc = access.documents_view(ws)  # 0.11: who may read each one with AI, and how much Claude has read
        cites = bibliography.doc_citations(ws)  # 0.13: the work of the bibliography each document is
        clash = sync.copies_of(ws, "document")  # 0.14: a colleague's reading of a file you have too
        for d in docs:
            d.update(acc.get(d["doc_id"], {}))
            d["bib"] = cites.get(d["doc_id"])
            d["clash"] = clash.get(d["doc_id"])
        # 0.18 (L2): a document that is only proposed to the owner (or that the owner declined) says so: `proposal`
        # {"state": "proposed" | "declined" | "waiting", "text"} or None
        from .. import ownership

        waits = ownership.document_marks(ws)
        for d in docs:
            d["proposal"] = waits.get(d["doc_id"])
        return {"documents": docs, "ai_access": access.project_info(ws), "new_reader": ingest.READER,  # 0.15.7
                "restricted_model": home.restricted_choice(s),
                "search": embed.status(ws, s.get("embed_model"),
                                       home.make_embedder(s))}

    def document(self, name: str, doc_id: str, offset: int, limit: int, view: str = "") -> dict:
        ws = self.ws(name)
        d = ws.query("SELECT doc_id, title, file_title, path, kind, n_pages, n_chars, doi, added_at, "
                     "COALESCE(reader, 1) AS reader, reading_json, own_title FROM documents WHERE doc_id=?", (doc_id,))
        if not d:
            raise ApiError(404, "No such document.")
        out = dict(d[0])
        # 0.15: how the document was read (the reading report, A5) and whether it has the new reader's blocks
        out["reading"] = reading_report(ws, doc_id, out.pop("reading_json"), out["reader"])
        out["new_reader"] = ingest.READER
        # 0.19: its languages (a document in two: keep one), and whether the new reader would read it otherwise
        from .. import languages

        langs = languages.summary(ws, doc_id)   # (never waits for other work on the project)
        kept = languages.kept_language({r[0]: 1 for r in ws.query(
            "SELECT fp FROM block_choices WHERE doc_id=? AND fp LIKE 'lang:%'", (doc_id,))})
        out["languages"] = dict(langs or {}, kept=kept,
                                names={c: languages.name(c) for c in ((langs or {}).get("shares") or {})})
        out["new_reader_changes"] = languages.new_reader_changes(out["reader"], langs, out["kind"])
        out["file_title"] = bibliography.file_title(d[0])  # 0.13.3: the title read from the file, if replaced
        out["named"] = bool(out.pop("own_title"))  # 0.19.1: a title the person gave it
        out["file"] = re.sub(r".*[/\\]", "", out.pop("path") or "")
        out["total_passages"] = int(ws.scalar("SELECT COUNT(*) FROM passages WHERE doc_id=?", (doc_id,)) or 0)
        # the blocks view (the document viewer) reads by page or paragraph and never the passages (0.11.1)
        out["passages"] = [] if view == "blocks" else [dict(r) for r in ws.query(
            "SELECT passage_id, seq, page, section, start, end, text FROM passages WHERE doc_id=? ORDER BY seq LIMIT ? OFFSET ?",
            (doc_id, max(1, min(limit, 200)), max(0, offset)))]
        out["offset"] = offset
        out["bib"] = bibliography.doc_citations(ws).get(doc_id)  # 0.13
        info = self.original(ws, doc_id)
        out["original"] = {"available": info["available"], "reason": info["reason"], "name": info["name"]}
        out["page_images"] = bool(info["available"] and out["kind"] == "pdf" and page_images_available())
        out["tables"] = int(ws.scalar("SELECT COUNT(*) FROM doc_tables WHERE doc_id=?", (doc_id,)) or 0)
        out["paragraphs"] = int(ws.scalar("SELECT COUNT(*) FROM paragraphs WHERE doc_id=?", (doc_id,)) or 0)
        out.update(DocumentsMixin.reading_now(ws, doc_id))
        if view == "blocks":  # the document as a reader cites it: by page, or by paragraph for files without pages
            out["blocks"], out["total_blocks"] = self.blocks(ws, doc_id, offset, limit)
        return out

    @staticmethod
    def original(ws, doc_id: str) -> dict:
        from ..sources import original_file

        try:
            return original_file(ws, doc_id)
        except KeyError:
            raise ApiError(404, "No such document.") from None

    @staticmethod
    def blocks(ws, doc_id: str, offset: int, limit: int) -> tuple[list[dict], int]:
        """The document as a reader cites it: by paragraph within each page for PDFs added from 0.6 on ("Page 2,
        paragraph 3"), by page for older ones, by paragraph for files without pages. Each block lists its headings
        (offsets local to the block's text), to show them as headings."""
        text = ws.scalar("SELECT text FROM documents WHERE doc_id=?", (doc_id,)) or ""
        if ws.scalar("SELECT 1 FROM blocks WHERE doc_id=? LIMIT 1", (doc_id,)):
            return DocumentsMixin.reading_blocks(ws, doc_id, text, offset, limit)
        pages = ws.query("SELECT page, start, end FROM pages WHERE doc_id=? ORDER BY page", (doc_id,))
        paras = ws.query("SELECT start, page FROM paragraphs WHERE doc_id=? ORDER BY n", (doc_id,))
        heads = [(r["start"], r["end"]) for r in ws.query("SELECT start, end FROM headings WHERE doc_id=? ORDER BY start",
                                                           (doc_id,))]

        spans: list[tuple[str, int, int | None, int | None, int, int]] = []  # label, n, page, paragraph, start, end
        if pages:
            by_page: dict[int, list[int]] = {}
            for r in paras:
                if r["page"] is not None:
                    by_page.setdefault(r["page"], []).append(r["start"])
            for r in pages:
                starts = sorted(by_page.get(r["page"], []))
                if not starts:
                    spans.append((f"Page {r['page']}", r["page"], r["page"], None, r["start"], r["end"]))
                    continue
                bounds = [r["start"]] + starts[1:] + [r["end"]]
                for j in range(len(starts)):
                    spans.append((f"Page {r['page']}, paragraph {j + 1}", 0, r["page"], j + 1, bounds[j], bounds[j + 1]))
        else:
            starts = [r["start"] for r in paras]
            bounds = ([0] + starts[1:] + [len(text)]) if starts else []
            spans = ([(f"Paragraph {i}", i, None, i, bounds[i - 1], bounds[i]) for i in range(1, len(starts) + 1)]
                     or [("The whole text", 1, None, None, 0, len(text))])
        spans = [(lab, n or i, pg, pa, a, b) for i, (lab, n, pg, pa, a, b) in enumerate(spans, 1)]
        chosen = spans[max(0, offset):max(0, offset) + max(1, min(limit, 500))]
        out = []
        for lab, n, pg, pa, s0, e0 in chosen:
            raw = text[s0:e0]
            lead = len(raw) - len(raw.lstrip())
            body = raw.strip()
            hs = [{"at": h0 - s0 - lead, "end": min(h1, e0) - s0 - lead, "text": text[h0:h1]}
                  for h0, h1 in heads if s0 <= h0 < e0 and h0 - s0 - lead >= 0]
            out.append({"label": lab, "n": n, "page": pg, "paragraph": pa, "start": s0 + lead, "end": s0 + lead + len(body),
                        "text": body, "headings": hs})
        return out, len(spans)

    @staticmethod
    def reading_now(ws, doc_id: str) -> dict:
        """0.15: a document's reading as it stands now (Restore and Leave out change it): what is left out, by kind,
        and the passages read. 0.16: also sent back by Restore, Leave out and the text's start and end, so the
        reading view shows them without being drawn again."""
        left_out = {r[0]: r[1] for r in ws.query("SELECT kind, COUNT(*) FROM blocks WHERE doc_id=? AND included=0 "
                                                  "GROUP BY kind ORDER BY COUNT(*) DESC", (doc_id,))}
        read = int(ws.scalar("SELECT COUNT(*) FROM passages WHERE doc_id=? AND section='body'", (doc_id,)) or 0)
        every = int(ws.scalar("SELECT COUNT(*) FROM passages WHERE doc_id=?", (doc_id,)) or 0)
        return {"left_out": left_out, "passages_read": read, "passages_all": every}

    @staticmethod
    def reading_blocks(ws, doc_id: str, text: str, offset: int, limit: int,
                       only: set[int] | None = None) -> tuple[list[dict], int]:
        """0.15 (A4): a document read by the new reader, block by block in reading order: what each block is
        (a heading, a paragraph, a caption, a table, a running head...), whether searches, codes, themes and checks
        read it, a table's rows, and its box on the page. Paragraphs are numbered per page as quotes are cited.
        0.16: `only`: just these blocks (by n), wherever they are in the document (offset and limit aside)."""
        from .. import reader as reader2

        rows = ws.query("SELECT n, page, start, end, kind, included, x0, y0, x1, y1 FROM blocks WHERE doc_id=? "
                        "ORDER BY n", (doc_id,))
        tables = {r["block"]: r for r in ws.query("SELECT n, block, caption, rows_json FROM doc_tables WHERE doc_id=?",
                                                  (doc_id,))}
        paras: dict[int | None, list[int]] = {}
        for r in ws.query("SELECT start, page FROM paragraphs WHERE doc_id=? ORDER BY start", (doc_id,)):
            paras.setdefault(r["page"], []).append(r["start"])
        first = max(0, offset)
        chosen = ([(i, r) for i, r in enumerate(rows) if r["n"] in only] if only is not None
                  else list(enumerate(rows[first:first + max(1, min(limit, 1000))], first)))
        # 0.15.1: how many other blocks look the same (a running head, a page number: "All like this"), and where the
        # person said the text starts and ends
        shapes = DocumentsMixin.block_shapes(text, rows)
        alike = Counter(x for x in shapes if x)
        fps = [reader2.block_fp(text[r["start"]:r["end"]]) for r in rows]
        choices = {r["fp"]: r["included"] for r in ws.query("SELECT fp, included FROM block_choices WHERE doc_id=?",
                                                             (doc_id,))}
        marks = {side: reader2.bound_index(choices, side, fps) for side in reader2.BOUNDS}
        together = DocumentsMixin.passage_runs(ws, doc_id, rows)
        # 0.19: the language the person keeps of a document in two: which blocks that leaves out
        from .. import languages

        kept = languages.kept_language(choices)
        lang_of: list = [None] * len(rows)
        if kept:
            items = [(text[r["start"]:r["end"]], r["kind"]) for r in rows]
            two = languages.survey(items)["two"]
            if two and kept in two:
                lang_of = languages.block_languages(items, two)
        out = []
        for idx, r in chosen:
            kind, pg = r["kind"], r["page"]
            starts = paras.get(pg, [])
            para = sum(1 for s0 in starts if s0 <= r["start"]) if kind in reader2.INCLUDED else None
            joined = False
            if r["start"] in starts:  # a paragraph begins here
                label = f"Page {pg}, paragraph {para}" if pg else f"Paragraph {para}"
            elif kind in reader2.INCLUDED:
                label, joined = "", True  # the paragraph above goes on (under its heading, or across a column)
            elif kind == "furniture":
                label = reader2.furniture_label(text[r["start"]:r["end"]])
            else:
                label = reader2.KIND_LABEL.get(kind) or reader2.KIND_TEXT.get(kind, kind).capitalize()
            hidden = kind == "figure" and reader2.figure_key(pg, (r["x0"], r["y0"], r["x1"], r["y1"])) in choices
            b = {"n": r["n"], "label": label, "page": pg, "paragraph": para, "kind": kind,
                 "kind_text": reader2.KIND_TEXT.get(kind, kind), "included": bool(r["included"]),
                 "start": r["start"], "end": r["end"], "text": text[r["start"]:r["end"]],
                 "headings": [{"at": 0, "end": r["end"] - r["start"], "text": text[r["start"]:r["end"]]}]
                 if kind in ("heading", "title") else [],
                 "changed": bool(r["included"]) != (kind in reader2.INCLUDED) or fps[idx] in choices or hidden,
                 "hidden": hidden, "joined": joined,
                 "box": [r["x0"], r["y0"], r["x1"], r["y1"]] if r["x0"] is not None else None,
                 "alike": alike[shapes[idx]] - 1 if shapes[idx] else 0,
                 "together": together[idx],
                 "share": round(idx / max(1, len(rows) - 1), 3),
                 "bound": next((side for side, at in marks.items() if at == idx), None)}
            lg = lang_of[idx]
            if lg is not None and lg not in (languages.MIXED, kept) and not r["included"] and fps[idx] not in choices:
                b["lang_out"] = {"language": languages.name(lg), "kept": languages.name(kept)}
            t = tables.get(r["n"])
            if t is not None:
                b["table"] = {"n": t["n"], "caption": t["caption"], "rows": json.loads(t["rows_json"] or "[]")}
            out.append(b)
        return out, len(rows)

    @staticmethod
    def passage_runs(ws, doc_id: str, rows) -> list[int]:
        """How many other blocks *Leave out* or *Restore* on each block (`rows`, in order) takes with it: those that
        share a passage with it, as `set_block` finds them (a heading with the text under it, short lines put
        together). A web page's menu of short lines read as headings can share one passage with its first paragraph:
        the button says so before it is pressed. Blocks out of order: 0 for each (not worth a slow count)."""
        starts = [r["start"] for r in rows]
        ends = [r["end"] for r in rows]
        if not rows or any(x > y for x, y in zip(starts, starts[1:])) or any(x > y for x, y in zip(ends, ends[1:])):
            return [0] * len(rows)
        lo, hi = list(range(len(rows))), list(range(1, len(rows) + 1))
        for p in ws.query("SELECT start, end FROM passages WHERE doc_id=?", (doc_id,)):
            i, j = bisect.bisect_right(ends, p["start"]), bisect.bisect_left(starts, p["end"])
            for k in range(i, j):   # the blocks this passage touches: one run
                lo[k], hi[k] = min(lo[k], i), max(hi[k], j)
        return [hi[k] - lo[k] - 1 for k in range(len(rows))]

    @staticmethod
    def block_shapes(text: str, rows) -> list[str | None]:
        """0.15.1: each block's shape for *All like this*: short blocks only (running heads, page numbers, labels),
        their numbers aside ("TIS final pgs 12" and "TIS final pgs 13" look the same)."""
        from .. import reader3

        out: list[str | None] = []
        for r in rows:
            t = text[r["start"]:r["end"]]
            out.append(reader3.shape(t) if 0 < len(t.strip()) <= 200 else None)
        return out

    def set_block(self, name: str, doc_id: str, n: int, included: bool, alike: bool = False) -> dict:
        """0.15 (A4): *Restore* or *Leave out* a block. Blocks that share a passage (a heading and its paragraph,
        short paragraphs put together) go together; the choice is kept by the blocks' text, so it holds when the
        document is read again. 0.15.1: with `alike`, every block that looks the same (`block_shapes`) too."""
        from .. import people
        from .. import reader as reader2

        ws = self.ws(name)
        with ws.connect() as cx:
            text = cx.execute("SELECT text FROM documents WHERE doc_id=?", (doc_id,)).fetchone()
            row = cx.execute("SELECT start, end FROM blocks WHERE doc_id=? AND n=?", (doc_id, n)).fetchone()
            if not text or not row:
                raise ApiError(404, "No such block in this document.")
            # 2026-11-15: a reader-5 figure is never read: Leave out folds its picture away (an advert, a logo),
            # Restore shows it again; what searches, codes, themes and checks read does not change (no corpus bump)
            fig = cx.execute("SELECT page, x0, y0, x1, y1 FROM blocks WHERE doc_id=? AND n=? AND kind='figure'",
                             (doc_id, n)).fetchone()
            key = reader2.figure_key(fig[0], fig[1:]) if fig else None
            if key:
                cx.execute("DELETE FROM block_choices WHERE doc_id=? AND fp=?", (doc_id, key))
                if not included:
                    cx.execute("INSERT INTO block_choices(doc_id, fp, included, kind, person_id, at) "
                               "VALUES (?,?,0,'figure',?,?)", (doc_id, key, people.me(), _now()))
        if key:
            blocks, _total = DocumentsMixin.reading_blocks(ws, doc_id, text[0], 0, 0, only={n})
            return {"blocks": blocks, "group": [n], "together": 1, "alike": 1, "figure": True,
                    "doc": DocumentsMixin.reading_now(ws, doc_id)}
        with ws.connect() as cx:
            text = text[0]
            targets = [tuple(row)]
            if alike:
                rows = [dict(zip(("n", "start", "end"), r)) for r in
                        cx.execute("SELECT n, start, end FROM blocks WHERE doc_id=? ORDER BY n", (doc_id,))]
                shapes = DocumentsMixin.block_shapes(text, rows)
                mine = next((shapes[i] for i, r in enumerate(rows) if r["n"] == n), None)
                if mine:
                    targets = [(r["start"], r["end"]) for r, sh in zip(rows, shapes) if sh == mine]
            group = []
            seen: set[int] = set()
            for a, z in targets:
                # the passages this block is in, and every block in those passages
                ps = cx.execute("SELECT start, end FROM passages WHERE doc_id=? AND start < ? AND end > ?",
                                (doc_id, z, a)).fetchall()
                lo, hi = min([a] + [p[0] for p in ps]), max([z] + [p[1] for p in ps])
                for g in cx.execute("SELECT n, start, end, kind FROM blocks WHERE doc_id=? AND start < ? AND end > ? "
                                    "ORDER BY n", (doc_id, hi, lo)).fetchall():
                    if g[0] not in seen:
                        seen.add(g[0])
                        group.append(g)
            # 0.15.1: what each block would be without a choice of its own: its kind, and where the person said the
            # text starts and ends (a paragraph restored after the end needs a choice of its own)
            all_rows = cx.execute("SELECT n, start, end, kind FROM blocks WHERE doc_id=? ORDER BY n", (doc_id,)).fetchall()
            # (0.19: and the language the person keeps, so a block of the other language restored keeps its choice)
            marks = {r[0]: r[1] for r in cx.execute("SELECT fp, included FROM block_choices WHERE doc_id=? AND "
                                                    "(fp LIKE 'start:%' OR fp LIKE 'end:%' OR fp LIKE 'lang:%')",
                                                    (doc_id,))}
            plain = dict(zip((r[0] for r in all_rows),
                             reader2.choose_inclusion([(text[r[1]:r[2]], r[3]) for r in all_rows], marks)))
            fps = set()
            for gn, ga, gz, kind in group:
                fp = reader2.block_fp(text[ga:gz])
                fps.add(fp)
                if bool(included) == bool(plain.get(gn, kind in reader2.INCLUDED)):
                    cx.execute("DELETE FROM block_choices WHERE doc_id=? AND fp=?", (doc_id, fp))
                else:
                    cx.execute("INSERT OR REPLACE INTO block_choices(doc_id, fp, included, kind, person_id, at) "
                               "VALUES (?,?,?,?,?,?)", (doc_id, fp, 1 if included else 0, kind, people.me(), _now()))
            moved = reader2.apply_choices(cx, doc_id)
            ws.bump_corpus(cx)
        mine = {g[0] for g in group}
        # 0.16: each block as it is now, wherever it is in the document (the first 1000 only before), and the
        # reading's figures, so the reading view shows the change where it happened instead of drawing itself again.
        # A choice is kept by the block's words, so blocks elsewhere with the same words change with it (a title
        # repeated on every page): they are sent too, with those whose mark ("left out by you") changed
        same = {r[0] for r in all_rows if reader2.block_fp(text[r[1]:r[2]]) in fps}
        blocks, _total = DocumentsMixin.reading_blocks(ws, doc_id, text, 0, 0, only=mine | set(moved) | same)
        return {"blocks": blocks, "group": sorted(mine), "together": len(mine), "alike": len(targets),
                "doc": DocumentsMixin.reading_now(ws, doc_id)}

    def set_language(self, name: str, doc_id: str, keep: str | None) -> dict:
        """0.19: keep one language of a document in two (a side-by-side translation): the blocks of the other
        language are left out of searches, codes, themes and checks (None: both count again). Kept as the block
        choice `lang:<code>`, so it holds when the document is read again and travels as *Leave out* does; a block
        the person restored or left out themselves keeps their choice."""
        from .. import languages, people, researchlog
        from .. import reader as reader2

        ws = self.ws(name)
        with ws.connect() as cx:
            row = cx.execute("SELECT title FROM documents WHERE doc_id=?", (doc_id,)).fetchone()
            if row is None:
                raise ApiError(404, "No such document.")
            langs = languages.summary_for(cx, doc_id)
            if langs is None:
                raise ApiError(404, "This document has no blocks to mark (it was read before 0.15).")
            two = langs.get("two") or []
            if keep is not None and keep not in two:
                raise ApiError(400, "This document is not in that language and another: there is nothing to keep."
                               if not two else f"keep must be one of {', '.join(two)}, or null.")
            was = languages.kept_language({r[0]: 1 for r in cx.execute(
                "SELECT fp FROM block_choices WHERE doc_id=? AND fp LIKE 'lang:%'", (doc_id,))})
            before = {r[0]: r[1] for r in cx.execute("SELECT n, included FROM blocks WHERE doc_id=?", (doc_id,))}
            cx.execute("DELETE FROM block_choices WHERE doc_id=? AND fp LIKE 'lang:%'", (doc_id,))
            if keep is not None:
                cx.execute("INSERT INTO block_choices(doc_id, fp, included, kind, person_id, at) VALUES (?,?,1,'lang',?,?)",
                           (doc_id, languages.key(keep), people.me(), _now()))
            reader2.apply_choices(cx, doc_id)
            after = {r[0]: r[1] for r in cx.execute("SELECT n, included FROM blocks WHERE doc_id=?", (doc_id,))}
            changed = [k for k, v in after.items() if before.get(k) != v]
            if keep != was:
                ws.bump_corpus(cx)
                other = next((c for c in two if c != keep), None)
                text = (f"Kept only the {languages.name(keep)} of this document in two languages: its "
                        f"{languages.name(other)} is left out of searches, codes, themes and checks."
                        if keep else "Both languages of this document count again.")
                researchlog.record(cx, "document-language", text, "document", doc_id, row[0],
                                   data={"keep": keep, "was": was, "blocks": len(changed)})
            text_all = cx.execute("SELECT text FROM documents WHERE doc_id=?", (doc_id,)).fetchone()[0] or ""
        blocks, _total = DocumentsMixin.reading_blocks(ws, doc_id, text_all, 0, 0, only=set(changed))
        return {"keep": keep, "changed": len(changed), "left_out": sum(1 for k in changed if not after[k]),
                "restored": sum(1 for k in changed if after[k]), "languages": langs, "blocks": blocks,
                "doc": DocumentsMixin.reading_now(ws, doc_id)}

    def set_bound(self, name: str, doc_id: str, side: str, n: int | None) -> dict:
        """0.15.1: *Text starts here* or *Text ends here* at block n (None: no longer). What comes before the start,
        or after the end, is left out of searches, codes, themes and checks; a block the person restored there still
        counts. Kept by the block's words, so it holds when the document is read again."""
        from .. import people
        from .. import reader as reader2

        if side not in reader2.BOUNDS:
            raise ApiError(400, "side must be start or end.")
        ws = self.ws(name)
        with ws.connect() as cx:
            text = cx.execute("SELECT text FROM documents WHERE doc_id=?", (doc_id,)).fetchone()
            rows = cx.execute("SELECT n, start, end FROM blocks WHERE doc_id=? ORDER BY n", (doc_id,)).fetchall()
            if not text or not rows:
                raise ApiError(404, "This document has no blocks to mark (it was read before 0.15).")
            text = text[0]
            idx = next((i for i, r in enumerate(rows) if r[0] == n), None) if n is not None else None
            if n is not None and idx is None:
                raise ApiError(404, "No such block in this document.")
            fps = [reader2.block_fp(text[a:z]) for _n, a, z in rows]
            other = {r[0]: r[1] for r in cx.execute("SELECT fp, included FROM block_choices WHERE doc_id=? AND fp LIKE ?",
                                                    (doc_id, ("end" if side == "start" else "start") + ":%"))}
            at_other = reader2.bound_index(other, "end" if side == "start" else "start", fps)
            if idx is not None and at_other is not None and ((side == "start" and idx > at_other)
                                                             or (side == "end" and idx < at_other)):
                raise ApiError(400, "The text cannot start after it ends: move or undo the other mark first.")
            before = {r[0]: r[1] for r in cx.execute("SELECT n, included FROM blocks WHERE doc_id=?", (doc_id,))}
            mine = {r[0]: r[1] for r in cx.execute("SELECT fp, included FROM block_choices WHERE doc_id=? AND fp LIKE ?",
                                                   (doc_id, side + ":%"))}
            was = reader2.bound_index(mine, side, fps)   # where this mark was (its block changes too)
            cx.execute("DELETE FROM block_choices WHERE doc_id=? AND fp LIKE ?", (doc_id, side + ":%"))
            if idx is not None:
                cx.execute("INSERT OR REPLACE INTO block_choices(doc_id, fp, included, kind, person_id, at) "
                           "VALUES (?,?,?,?,?,?)", (doc_id, reader2.bound_key(side, fps, idx), 0, "bound", people.me(), _now()))
            reader2.apply_choices(cx, doc_id)
            after = {r[0]: r[1] for r in cx.execute("SELECT n, included FROM blocks WHERE doc_id=?", (doc_id,))}
            ws.bump_corpus(cx)
        changed = [k for k, v in after.items() if before.get(k) != v]
        # 0.16: the blocks as they are now (those that changed and those that carry or carried the mark), and the
        # reading's figures, so the reading view shows the change in place
        marked = {rows[i][0] for i in (was, idx) if i is not None}
        blocks, _total = DocumentsMixin.reading_blocks(ws, doc_id, text, 0, 0, only=set(changed) | marked)
        return {"side": side, "block": n, "changed": len(changed),
                "left_out": sum(1 for k in changed if not after[k]), "restored": sum(1 for k in changed if after[k]),
                "blocks": blocks, "doc": DocumentsMixin.reading_now(ws, doc_id)}

    def start_ingest(self, name: str, body: dict, paths: list[Path] | None = None, title: str = "Adding sources",
                     own_access: str | None = None) -> Job:
        """Add documents: an upload batch, a folder or file path typed by the person, or (0.13) the files the
        bibliography has for works without a document (`paths`). Who may read them with AI follows the one rule of
        every route that adds documents (`ingest.adding_access`); `own_access` (a quick look) is the documents' own
        setting, chosen by the app, and the project's default stays unchosen, so keeping it still asks."""
        ws = self.ws(name)
        inputs: list[Path] = list(paths or [])
        if body.get("batch"):
            batch = re.sub(r"[^A-Za-z0-9_-]", "", str(body["batch"]))
            folder = ws.root / "uploads" / batch
            if len(batch) > UPLOAD_BATCH_MAX or not folder.is_dir():   # (no upload makes a longer one: post_upload)
                raise ApiError(400, "Nothing was uploaded in that batch.")
            inputs.append(folder)
        if body.get("path"):
            p = Path(_path_text(str(body["path"]))).expanduser()
            if not p.exists():
                raise ApiError(400, f"Nothing at {p}. Give the full path of a folder, a zip or a file on this computer.")
            inputs.append(p)
        if not inputs:
            raise ApiError(400, "Upload files or give a folder path first.")
        exclude = str(body.get("exclude") or "").split() or None
        s = self.settings()
        # 0.11: "Who may read these documents with AI?" Hunt phase 1.5 (the owner's rule): documents never become
        # readable by an AI through silence. Without an answer, a project whose default was never chosen is refused in
        # words (the Documents page asks first, with nothing preselected; a request without `ai_access` took "Claude
        # may read it"); with a chosen default, it applies. Earlier documents that follow an unchosen default keep
        # following it: the answer is the new documents' own, and the result says how many follow it (`note`)
        if own_access is not None:
            plan = {"ai_access": own_access, "set_default": False, "earlier": 0}
        else:
            try:
                plan = ingest.adding_access(ws, _body_text(body, "ai_access") or None)
            except ingest.AccessChoice as e:
                raise ApiError(400, f"{e} (In a request: ai_access, one of cloud, local, none.)") from None
            except ValueError as e:
                raise ApiError(400, str(e)) from None
        level = plan["ai_access"]
        note = str(body.get("ai_note") or "").strip() or None

        def run(job: Job):
            job.progress = {"done": 0, "total": 0, "file": ""}

            def prog(i, n, fname):
                job.progress = {"done": i, "total": n, "file": fname}

            before = {r[0] for r in ws.query("SELECT doc_id FROM documents")}
            stats = ingest.ingest(ws, inputs, exclude=exclude, progress=prog, should_stop=job.cancel.is_set,
                                  ocr=ingest.OcrOptions(s.get("ocr", "auto"), s.get("ocr_lang") or "eng"),
                                  ai_access=level, ai_note=note, set_default=plan["set_default"])
            if plan["earlier"]:
                stats["note"] = ingest.earlier_words(ws, plan["earlier"])
            stats["documents_added"] = [d for d in document_overview(ws) if d["doc_id"] not in before]
            if own_access is not None:   # hunt phase 1.5: the app's stand-in, which the person's answer replaces
                access.mark_standin(ws, [d["doc_id"] for d in stats["documents_added"]])
            emb = home.make_embedder(s)
            if emb is not None and stats["added"] and not job.cancel.is_set():
                job.progress = {"done": 0, "total": 0, "file": "", "phase": "embedding"}
                try:
                    r = embed.build(ws, emb, progress=lambda d, n: job.progress.update(done=d, total=n),
                                    should_stop=job.cancel.is_set)
                    stats["semantic_index"] = r
                except BackendError as e:
                    stats["semantic_index_error"] = str(e)
            if stats["added"] and not job.cancel.is_set():
                self._after_adding(ws, job, stats, [d["doc_id"] for d in stats["documents_added"]], s)
            if stats["added"] and bibliography.has(ws):  # 0.13: which works of the bibliography the new ones are
                try:
                    bibliography.match(ws)
                    stats["bibliography"] = bibliography.new_links(ws, {d["doc_id"] for d in stats["documents_added"]})
                except Exception as e:  # noqa: BLE001 - the documents are added; the links can be made again
                    stats["bibliography_error"] = str(e)
            return stats

        job = self.jobs.start("ingest", title, name, run, uses_model=False)
        # hunt phase 1.5: documents only a local AI or no AI may read: a notification of this job does not show its
        # error, which can name their files (`Job.note_title`)
        if (level or access.default(ws)) in ("local", "none"):
            job.note_title = title
        return job
