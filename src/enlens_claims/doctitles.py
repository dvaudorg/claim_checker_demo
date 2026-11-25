"""Hunt phase 2 (F5): titles a person gave documents, in what an older version wrote.

From this version on, an entry of the research log names a document by its id (`researchlog.Doc`) and a codebook's
group and example name one by `doc_id` and `project`; what is stored holds the title the document has outside the
copy of whoever renamed it. Before, the words held the person's own title. This module converts what an older version
wrote, in three places: the person's own copy (once, at opening: `migrate`), a whole copy brought in by a colleague (a
file of a version not yet updated: `sync/merge.py`), and a copy a colleague makes of the whole project
(`bundle._forget_folder`, which opens the copy first).

A title is found only where it names a document the database says was renamed: the entry's subject, the ids in its
data, the documents of the theory codebook an entry made. Nothing else is changed: a code, a theme or a group a person
named by hand that happens to be called like a document is left alone.
"""
from __future__ import annotations

import csv
import io
import json
import re
import sqlite3
from pathlib import Path
from typing import Any

from .researchlog import MAX_TEXT, quoted

DONE = "doc_refs_done"  # `meta` key: the one-time conversion of this copy has been made
_SEG = re.compile(r"“([^“”]*)”")


def _norm(t: str | None) -> str:
    """A title as `researchlog.quoted` puts it in a sentence (spaces tidied, no full stop at its end)."""
    s = " ".join((t or "").split())
    return s[:-1] if s.endswith(".") and not s.endswith("..") else s


def history(cx: sqlite3.Connection) -> dict[str, dict]:
    """{doc_id: {"shared": the title it has outside the copy of its person, "own": [the titles they gave it]}} of the
    documents the database says were renamed: those with a title of their own now, and those whose notes of a rename
    (`document-title`) say so (given back, replaced, removed since). Empty for a database with none."""
    own: dict[str, list[str]] = {}
    first: dict[str, str] = {}
    try:
        notes = cx.execute("SELECT subject_id, data_json FROM research_log WHERE kind='document-title' AND "
                           "subject_kind='document' ORDER BY at, rowid").fetchall()
        here = {r[0]: r[1:] for r in cx.execute("SELECT doc_id, title, file_title, own_title FROM documents")}
    except sqlite3.Error:  # a database of an older version, or not a project's
        return {}
    for doc, raw in notes:
        try:
            d = json.loads(raw) if raw else {}
        except ValueError:
            continue
        if not isinstance(d, dict):
            continue
        titles = own.setdefault(doc, [])
        if d.get("named") and isinstance(d.get("title"), str):
            titles.append(d["title"])
            if isinstance(d.get("was"), str):
                first.setdefault(doc, d["was"])
        elif isinstance(d.get("was"), str):
            titles.append(d["was"])
    for doc, (title, _file, mine) in here.items():
        if mine:
            own.setdefault(doc, []).append(title or mine)
    out: dict[str, dict] = {}
    works = None
    removed = {}
    try:
        removed = {k: t for k, t in cx.execute("SELECT key, title FROM sync_removed WHERE kind='document'")}
    except sqlite3.Error:
        pass
    for doc, titles in own.items():
        if doc in here:
            title, file_title, mine = here[doc]
            if mine:
                from .bibliography import work_titles
                from .sharing import shared_title

                works = works if works is not None else work_titles(cx)
                shared = shared_title(title, file_title, mine, works.get(doc))
            else:
                shared = title
        else:
            shared = removed.get(doc) or first.get(doc)
        titles = [t for t in dict.fromkeys(titles) if t and _norm(t) != _norm(shared)]
        if shared and titles:
            out[doc] = {"shared": shared, "own": titles}
    return out


def theory_documents(roots: list[Path], project: str | None) -> dict[str, list[str]]:
    """{codebook name: the ids of the theory documents it was made from} of the codebooks in the folders `roots` that
    were made in the project `project`."""
    out: dict[str, list[str]] = {}
    for root in roots:
        for f in sorted(Path(root).glob("*.json")) if Path(root).is_dir() else []:
            meta = _meta(f)
            th = meta.get("theory") if isinstance(meta, dict) else None
            if isinstance(th, dict) and th.get("project") == project and isinstance(th.get("docs"), list):
                out[f.stem] = [d for d in th["docs"] if isinstance(d, str)]
    return out


def _meta(f: Path) -> dict:
    try:
        m = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return m if isinstance(m, dict) else {}


def _docs_of(r: dict, data: Any, theory: dict[str, list[str]]) -> list[str]:
    """The documents an entry names: its subject, the ids in its data, and the documents its codebook was made from."""
    out: list[str] = []
    if r.get("subject_kind") == "document" and isinstance(r.get("subject_id"), str):
        out.append(r["subject_id"])
    if isinstance(data, dict):
        for k in ("doc", "doc_id"):
            if isinstance(data.get(k), str):
                out.append(data[k])
        for k in ("documents", "doc_ids"):
            for d in data.get(k) if isinstance(data.get(k), list) else []:
                d = d.get("doc_id") if isinstance(d, dict) else d
                if isinstance(d, str):
                    out.append(d)
    if r.get("kind") == "codebook-added" and r.get("subject_kind") == "codebook":
        out += theory.get(r.get("subject_id") or "", [])
    return list(dict.fromkeys(out))


def _swap(text: str, docs: list[str], hist: dict[str, dict]) -> tuple[str, list[list]]:
    """`text` with each quoted title of the documents `docs` (whole, or cut short as `quoted` cuts it) as the shared
    one, and the spans of those: [start, end, doc_id, n]."""
    out, refs, at, used = [], [], 0, 0
    known: dict[str, list[str]] = {}
    for d in docs:
        for t in hist[d]["own"]:
            known.setdefault(_norm(t), []).append(d)
    seen: set[str] = set()  # (two documents with one title, or a cut title that begins two: each one in turn)
    for m in _SEG.finditer(text):
        seg = m.group(1)
        found = known.get(seg, [])
        n = 120
        if not found and seg.endswith("…") and len(seg) > 1:
            cut = seg[:-1]
            found = [x for t, xs in known.items() if t.startswith(cut) and len(t) >= len(cut) for x in xs]
            n = len(seg)
        d = next((x for x in found if x not in seen), found[0] if found else None)
        seen.add(d) if d else None
        if d is None:
            continue
        new = quoted(hist[d]["shared"], n)
        out.append(text[used:m.start()])
        at += m.start() - used
        refs.append([at, at + len(new), d, n])
        out.append(new)
        at += len(new)
        used = m.end()
    out.append(text[used:])
    return "".join(out), refs


def _deep(v: Any, names: dict[str, str]) -> Any:
    if isinstance(v, str):
        return names.get(v, v)
    if isinstance(v, dict):
        return {k: _deep(x, names) for k, x in v.items()}
    if isinstance(v, list):
        return [_deep(x, names) for x in v]
    return v


def convert_row(r: dict, hist: dict[str, dict], theory: dict[str, list[str]] | None = None) -> dict | None:
    """The columns (`text`, `title`, `data_json`, `doc_refs`) a research log row of an older version should have, or
    None when it needs none: a row with `doc_refs`, a person's own entry, one about this copy only, or one that names no
    document the database says was renamed."""
    from .sharing import LOCAL_LOG_KINDS

    if r.get("doc_refs") is not None or r.get("kind") == "entry" or r.get("kind") in LOCAL_LOG_KINDS or not hist:
        return None
    raw = r.get("data_json")
    try:
        data = json.loads(raw) if raw else None
    except ValueError:
        data = None
    docs = [d for d in _docs_of(r, data, theory or {}) if d in hist]
    if not docs:
        return None
    text, refs = _swap(r.get("text") or "", docs, hist)
    names = {t: hist[d]["shared"] for d in reversed(docs) for t in hist[d]["own"]}
    title = r.get("title")
    if r.get("subject_kind") == "document" and r.get("subject_id") in hist and title:
        title = names.get(title, title)
    if data is not None:
        data = _deep(data, names)
    return {"text": text[:MAX_TEXT], "title": title,
            "data_json": json.dumps(data, ensure_ascii=False) if data is not None else raw,
            "doc_refs": json.dumps([x for x in refs if x[1] <= MAX_TEXT])}


def convert_rows(rows: list[dict], hist: dict[str, dict], theory: dict[str, list[str]] | None = None) -> list[dict]:
    """`rows` (research log rows) with `convert_row`'s columns put in."""
    out = []
    for r in rows:
        c = convert_row(r, hist, theory)
        out.append({**r, **c} if c else r)
    return out


# ---------------------------------------------------------------------------------------------
# codebooks
# ---------------------------------------------------------------------------------------------
def convert_codebook(csv_text: str, meta: dict, project: str | None, hist: dict[str, dict]) -> tuple[str, dict] | None:
    """A codebook of an older version, with the title of a theory document it holds as the shared one: its groups
    (named after the documents it was made from, now linked to them by `doc_id` and `project`) and the places of its
    examples. None when nothing changes."""
    if not hist or not isinstance(meta, dict):
        return None
    changed = False
    meta = json.loads(json.dumps(meta))
    names: dict[str, str] = {}
    th = meta.get("theory") if isinstance(meta.get("theory"), dict) else {}
    theory = [d for d in th.get("docs") or [] if isinstance(d, str)] if th.get("project") == project else []
    free = [d for d in theory if d in hist]
    for g in meta.get("groups") or []:
        if not isinstance(g, dict) or g.get("doc_id") or not isinstance(g.get("group_name"), str) \
                or not g["group_name"]:
            continue  # (not what ENLENS writes: left as it is, and the rest of the file is still tidied)
        name = _norm(g["group_name"])
        d = next((x for x in free if any(_norm(t) == name for t in hist[x]["own"])), None)
        if d is not None:
            free.remove(d)
            names[g["group_name"]] = hist[d]["shared"]
            g.update(group_name=hist[d]["shared"][:120], doc_id=d, project=project)
            changed = True
    for places in (meta.get("places") or {}).values():
        for p in places if isinstance(places, list) else []:
            d = p.get("doc_id") if isinstance(p, dict) else None
            if isinstance(d, str) and d in hist and p.get("project") == project and isinstance(p.get("title"), str) \
                    and any(_norm(t) == _norm(p["title"]) for t in hist[d]["own"]):
                p["title"] = hist[d]["shared"]
                changed = True
    if names:
        rows = list(csv.reader(io.StringIO(csv_text)))
        if rows and "group_name" in rows[0]:
            i = rows[0].index("group_name")
            for row in rows[1:]:
                if len(row) > i and row[i] in names:
                    row[i] = names[row[i]][:120]
            buf = io.StringIO()
            csv.writer(buf, lineterminator="\n").writerows(rows)
            csv_text = buf.getvalue()
    return (csv_text, meta) if changed else None


def migrate_codebooks(roots: list[Path], project: str | None, hist: dict[str, dict]) -> int:
    """`convert_codebook` for the codebooks kept in the folders `roots`, in place. Returns how many were changed."""
    from . import codebooks

    n = 0
    for root in roots:
        root = Path(root)
        for f in sorted(root.glob("*.json")) if root.is_dir() else []:
            csv_p = f.with_suffix(".csv")
            if not csv_p.is_file():
                continue
            try:
                got = convert_codebook(csv_p.read_text(encoding="utf-8"), _meta(f), project, hist)
            except (OSError, AttributeError, TypeError):  # (not read, or a side file ENLENS did not write: left as it is)
                continue
            if got:
                codebooks._write(root, f.stem, got[0], got[1])
                n += 1
    return n


def migrate_versions(roots: list[Path], project: str | None, hist: dict[str, dict]) -> int:
    """`convert_codebook` for the versions the codebooks in the folders `roots` kept (`history/<name>/<version>.json`,
    which hold the file's text and its side file), in place, as written. Returns how many were changed."""
    n = 0
    for root in roots:
        top = Path(root) / "history"
        for f in sorted(top.rglob("c*.json")) if top.is_dir() else []:
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
                got = convert_codebook(d.get("csv") or "", d.get("meta") or {}, project, hist) \
                    if isinstance(d, dict) and isinstance(d.get("csv"), str) else None
                if got:
                    f.write_text(json.dumps({**d, "csv": got[0], "meta": got[1]}, ensure_ascii=False), encoding="utf-8")
                    n += 1
            except (OSError, ValueError, AttributeError, TypeError):  # (as above: left as it is)
                continue
    return n


def migrate(ws) -> int:
    """The one-time conversion of this copy (the person's own, at opening; a colleague's copy of a whole project, before
    its titles are forgotten): the entries of the research log, and the codebooks kept with the project and with all
    projects, that hold a title the person gave a document now hold the title it has outside their copy, with the
    spans and links that fill theirs in again. Display is unchanged. Silent: no entry, no version. Returns how many rows
    and files were changed."""
    from . import codebooks

    if ws.meta(DONE):
        return 0
    n = 0
    with ws.connect() as cx:
        hist = history(cx)
        if hist:
            roots = [Path(ws.root) / "frameworks"]
            try:
                roots.append(codebooks._home_folder())
            except Exception:  # noqa: BLE001 - no home folder here: only the project's
                pass
            theory = theory_documents(roots, ws.project_uid())
            ids = "|".join(re.escape(d) for d in hist)
            near = re.compile(ids)
            cur = cx.execute("SELECT rowid AS rid, * FROM research_log WHERE doc_refs IS NULL AND kind != 'entry'")
            cols = [c[0] for c in cur.description]
            for r in cur.fetchall():
                r = dict(zip(cols, r))
                if not (r.get("subject_id") in hist or near.search(r.get("data_json") or "")
                        or r.get("subject_id") in theory):
                    continue
                c = convert_row(r, hist, theory)
                if c:
                    cx.execute("UPDATE research_log SET text=?, title=?, data_json=?, doc_refs=? WHERE rowid=?",
                               (c["text"], c["title"], c["data_json"], c["doc_refs"], r["rid"]))
                    n += 1
            n += migrate_codebooks([Path(ws.root) / "frameworks"], ws.project_uid(), hist)
            home = roots[1:]
            n += migrate_codebooks(home, ws.project_uid(), hist)
            n += migrate_versions(roots, ws.project_uid(), hist)  # (a version is sent and restored like the file)
        ws.set_meta(DONE, "1", cx)
    return n
