"""A codebook profile of any document (F2): which codes it addresses, how much, and where, each label with its reason.

Two passes, the second optional:

1. Keywords and meaning (no model, seconds). For every body passage, candidate codes come from
   - the keyword match of `Framework.scores` (BM25 on the code texts plus the lexicon of common phrasings), with
     the words the passage shares with the code text ("matched words"), and
   - when the project has embeddings, the cosine between the passage's vector and each code's vector. Code texts
     are embedded once per framework and model (`code_vectors`). A code is a meaning candidate for a passage when
     the passage is unusually close to it (MEANING_Z standard deviations above the code's mean over the corpus)
     and among the passage's closest codes.
   A code found both ways is marked "keywords and meaning agree". The strongest candidates form the provisional
   profile at once; up to MAX_CANDIDATES go to the model pass.
2. The model pass (`label` tasks, prompt label-v1): one passage (with the passage before it as context) and its
   candidates. The model says which codes apply, as the main topic or a mention, in which direction where the
   codebook has one, with a quote checked against the passage and a reason of at most 200 characters.
   Task ids are `label:<framework>:<passage_id>`, so a stopped job resumes and a re-run reads nothing twice.

What counts for a passage (`effective`): the model's labels once the passage was read by the model, otherwise the
provisional ones of pass 1; a person's decisions (reviews, item_kind 'label') and labels of their own always win. Where
several people chose, each person's own word is told apart and yours comes first (choices.py `verdict`).
"""
from __future__ import annotations

import hashlib
import heapq
import json
import statistics
from collections import Counter, defaultdict
from operator import itemgetter
from typing import Callable, Iterable

from . import __version__, choices, frameworks, mixed, onecode
from . import providers
from .people import group, grouped, me, mine_sql, review_key
from .store import Workspace, now
from .textutil import STOPWORDS, _TOKEN_RE, fast_normalise, stem

MAX_CANDIDATES = 8
KEYWORD_FLOOR = 0.2       # share of a code text's (idf-weighted) words a passage must have to be a candidate
PROVISIONAL = 0.6         # ... to count in the provisional profile on keywords alone
MEANING_Z = 2.0           # how unusual the closeness of a passage to a code must be (z-score over the corpus)
MEANING_TOP = 5           # ... and the code among the passage's closest codes
SOURCES = ("keywords", "meaning", "both", "model", "person")
RELEVANCE = ("main", "mentioned")
DIRECTIONS = ("helps", "hinders", "mixed", "not_stated")


# 0.15: a label row as this module writes it, with the ENLENS version that made it (the table may have more columns:
# an add-on's); named, so a column added later does not break the writes
_LABEL_COLS = ("label_id, passage_id, doc_id, framework, code, relevance, direction, confidence, quote, start, end, page, "
               "source, model, prompt_version, reason, matched_json, score, similarity, task_id, created_at")
_INSERT_LABEL = f"INSERT OR REPLACE INTO labels({_LABEL_COLS}, app_version) VALUES ({','.join('?' * 22)})"


def _h(*parts: str) -> str:
    return hashlib.sha1("|".join(parts).encode()).hexdigest()[:12]


def label_id(framework: str, passage_id: str, code: str, source: str) -> str:
    kind = "p1" if source in ("keywords", "meaning", "both") else source
    return "l" + _h(framework, passage_id, code, kind)


# ---------------------------------------------------------------------------------------------
# pass 1: keywords and meaning
# ---------------------------------------------------------------------------------------------
def _coverage(fw: frameworks.Framework, code: str, have: set[str], idf: dict[str, float],
              totals: dict | None = None, words: bool = True) -> tuple[float, list[str] | set[str]]:
    """The share of a code text's words (weighted by how rare they are in the corpus) that a passage has, and the
    words shared (sorted; with `words` False, the set as found, for a caller that sorts only the ones it keeps).
    `totals` caches each code's denominator and word weights for one pass (0.11.1: a module-wide cache keyed by the
    idf dict's address kept the denominators of an earlier corpus once the index was rebuilt)."""
    want = fw.code_stems(code)
    if not want:
        return 0.0, []
    got = totals.get(code) if totals is not None else None
    if got is None:
        weight = {t: idf.get(t, 1.0) for t in want}
        got = (sum(idf.get(t, 1.0) for t in want) or 1.0, weight)
        if totals is not None:
            totals[code] = got
    total, weight = got
    shared = want & have
    cov = sum(weight[t] for t in shared) / total   # the same weights added in the same order as before
    return cov, (sorted(shared) if words else shared)


def code_vectors(ws: Workspace, fw: frameworks.Framework, embedder) -> dict[str, list[float]] | None:
    """The vector of every code's text for this embedding model (made once, kept in `code_vectors`)."""
    from .embed import _unit, prefixes, withheld_codes

    _q, dprefix = prefixes(embedder.model)
    have = {r["code"]: (r["text_hash"], bytes(r["vec"])) for r in ws.query(
        "SELECT code, text_hash, vec FROM code_vectors WHERE model=? AND framework=?", (embedder.model, fw.name))}
    todo, every = [], []
    for c in fw.sorted_codes():
        th = _h(fw.code_text(c.code))
        every.append((c.code, f"{fw.label} {c.code}: {fw.code_text(c.code)}"))
        if have.get(c.code, ("", b""))[0] != th:
            todo.append((c.code, th, every[-1][1]))
            have.pop(c.code, None)   # hunt phase 1.5 (review): never matched by the meaning of its old text
    # hunt phase 1.5: text an embedding server on another computer may not have stays here: that code is matched by
    # its words only (its vector, from a server on this computer or from before, is not used either)
    held = withheld_codes(ws, fw, embedder, every)
    todo = [x for x in todo if x[0] not in held]
    for c in held:
        have.pop(c, None)
    for i in range(0, len(todo), 32):
        chunk = todo[i:i + 32]
        vecs = embedder.embed([dprefix + t for _c, _h2, t in chunk])
        with ws.connect() as cx:
            cx.executemany("INSERT OR REPLACE INTO code_vectors VALUES (?,?,?,?,?)",
                           [(embedder.model, fw.name, c, th, _unit(v).tobytes()) for (c, th, _t), v in zip(chunk, vecs)])
        for (c, th, _t), v in zip(chunk, vecs):
            have[c] = (th, _unit(v).tobytes())
    from array import array

    return {c: list(array("f", b)) for c, (_t, b) in have.items() if c in fw.codes}


def _words(text: str) -> tuple[list[str], dict[str, str]]:
    """`tokens(text)` and `surface_words(text)` from one reading of the text: the same words, stop words and stems.
    0.16: the keyword pass normalised and split each passage twice for them."""
    toks: list[str] = []
    surface: dict[str, str] = {}
    for w in _TOKEN_RE.findall(fast_normalise(text)):
        if len(w) > 1 and w not in STOPWORDS:
            s = stem(w)
            toks.append(s)
            surface.setdefault(s, w)
    return toks, surface


def _meaning_candidates(ws: Workspace, fw, embedder, pids: list[str]) -> dict[str, list[tuple[str, float]]]:
    """{passage_id: [(code, cosine)]} for the passages unusually close to a code (see MEANING_Z, MEANING_TOP)."""
    from . import embed

    vs = embed.vectors(ws, embedder.model)
    if vs is None:
        return {}
    cv = code_vectors(ws, fw, embedder)
    if not cv:
        return {}
    codes = sorted(cv)
    try:
        import numpy as np
    except ImportError:
        if len(vs.ids) * len(codes) > 2_000_000:
            return {}  # too slow without numpy: keywords only (pip install 'enlens-claims[fast]')
        np = None
    want = set(pids)
    out: dict[str, list[tuple[str, float]]] = defaultdict(list)
    if np is not None:
        cm = np.asarray([cv[c] for c in codes], dtype=np.float32)
        if cm.shape[1] != vs.matrix.shape[1]:
            return {}
        sims = vs.matrix @ cm.T                      # passages × codes
        mean, sd = sims.mean(axis=0), sims.std(axis=0) + 1e-6
        z = (sims - mean) / sd
        order = np.argsort(-sims, axis=1)[:, :MEANING_TOP]
        for i, pid in enumerate(vs.ids):
            if pid not in want:
                continue
            for j in order[i]:
                if z[i, j] >= MEANING_Z:
                    out[pid].append((codes[int(j)], round(float(sims[i, j]), 4)))
        return out
    cols = {c: vs.similarities(cv[c]) for c in codes}
    stats = {c: (statistics.fmean(v), statistics.pstdev(v) + 1e-6) for c, v in cols.items()}
    for i, pid in enumerate(vs.ids):
        if pid not in want:
            continue
        row = sorted(((cols[c][i], c) for c in codes), reverse=True)[:MEANING_TOP]
        for s, c in row:
            if (s - stats[c][0]) / stats[c][1] >= MEANING_Z:
                out[pid].append((c, round(s, 4)))
    return out


def keyword_candidates(fw: frameworks.Framework, text: str, idf: dict[str, float], totals: dict,
                       toks: list[str] | None = None) -> dict[str, dict]:
    """The codes the keyword pass finds in one passage's text, before meaning is added: {code: {score, coverage,
    matched, lexicon}}. 0.16: one function for the keyword pass and the codebook editor's *Try it* (codebooks.py)."""
    if toks is None:
        toks, _words_of = _words(text)
    have = set(toks)
    lex_hits = fw.lexicon_hits(text) if fw.lexicon else set()
    scores = fw.scores(text, toks, lex_hits)  # the phrasings matched once, not twice (0.11.1)
    cands: dict[str, dict] = {}
    # the best scores only, in the order a full sort gave them (`nlargest` is that sort's first n, ties included)
    for code, sc in heapq.nlargest(MAX_CANDIDATES * 3, scores.items(), key=itemgetter(1)):
        cov, shared = _coverage(fw, code, have, idf, totals, words=False)
        lexicon = code in lex_hits
        if cov < KEYWORD_FLOOR and not lexicon:
            continue
        cands[code] = {"score": round(sc, 3), "coverage": round(cov, 3), "matched": sorted(shared), "lexicon": lexicon}
    return cands


def rank_candidates(cands: dict[str, dict]) -> list[tuple[str, dict]]:
    """A passage's candidates, best first, as the keyword pass keeps them (the first MAX_CANDIDATES)."""
    return sorted(cands.items(), key=lambda x: (-(("similarity" in x[1]) and (x[1]["coverage"] > 0 or x[1]["lexicon"])),
                                                -max(x[1]["coverage"], 0.6 if x[1]["lexicon"] else 0),
                                                -x[1].get("similarity", 0), x[0]))


def keyword_pass(ws: Workspace, framework: str = "sdg", embedder=None, doc_ids: list[str] | None = None,
                 progress: Callable[[int, int], None] | None = None) -> dict:
    """Pass 1 for every body passage (or those of `doc_ids`): store the candidates as labels with source keywords,
    meaning or both. Deterministic and quick; earlier pass-1 labels of these passages are replaced (a person's
    decisions on them are kept: label ids do not change)."""
    from .search import passage_index

    from .docrole import theory_docs

    fw = frameworks.get(framework, ws)
    idx = passage_index(ws)
    only = set(doc_ids) if doc_ids else None
    theory = theory_docs(ws._conn())  # 0.18.1 (K2): theory documents are never labelled with a codebook
    rows = idx.read([i for i, d in enumerate(idx.doc_of) if (only is None or d in only) and d not in theory])
    idf = idx.bm25.idf
    meaning = _meaning_candidates(ws, fw, embedder, [r["passage_id"] for r in rows]) if embedder is not None else {}
    out_rows = []
    stamp = now()
    totals: dict[str, float] = {}
    for n, r in enumerate(rows, 1):
        toks, words = _words(r["text"])
        cands = keyword_candidates(fw, r["text"], idf, totals, toks)
        for code, sim in meaning.get(r["passage_id"], []):
            cands.setdefault(code, {"score": 0.0, "coverage": 0.0, "matched": [], "lexicon": False})["similarity"] = sim
        ranked = rank_candidates(cands)[:MAX_CANDIDATES]
        surface = words if ranked else {}
        for code, c in ranked:
            kw = c["coverage"] > 0 or c["lexicon"]
            source = "both" if kw and "similarity" in c else "keywords" if kw else "meaning"
            conf = max(c["coverage"], 0.6 if c["lexicon"] else 0.0)
            if source == "both":
                conf = max(conf, 0.7)
            elif source == "meaning":
                conf = 0.5
            matched = [surface.get(s, s) for s in c["matched"]]
            reason = (("matched words: " + ", ".join(matched)) if matched else
                      ("a common phrasing of this code" if c["lexicon"] else ""))
            if "similarity" in c:
                reason = (reason + "; " if reason else "") + f"close in meaning (similarity {c['similarity']:.2f})"
            out_rows.append((label_id(fw.name, r["passage_id"], code, source), r["passage_id"], r["doc_id"], fw.name,
                             code, None, None, round(conf, 3), None, None, None, r["page"], source, None, None,
                             reason[:200], json.dumps(matched, ensure_ascii=False), c["score"], c.get("similarity"),
                             None, stamp))
        if progress and n % 500 == 0:
            progress(n, len(rows))
    pids = [r["passage_id"] for r in rows]
    known = set(fw.codes)
    made = {r[0] for r in out_rows}
    with ws.connect() as cx:
        # bug hunt, phase 2 (C3): earlier pass-1 rows of these passages are replaced, except a row a person decided on (it is
        # theirs: as below for a theory document, and as reread.py keeps it) and a row of a code the codebook no longer
        # has (this pass makes none: a removed code's labels wait under Removed codes, a merged code's wait to come back)
        marks: dict[str, str] = {}   # bug hunt, phase 2 (SUSPECT-C4): a row a merge put in a code, made again by this pass, keeps its mark
        for i in range(0, len(pids), 500):
            chunk = pids[i:i + 500]
            marks.update({lid: mf for lid, mf in cx.execute(
                f"SELECT label_id, merged_from FROM labels WHERE framework=? AND source IN ('keywords','meaning','both') AND "
                f"merged_from IS NOT NULL AND passage_id IN ({','.join('?' * len(chunk))})", (fw.name, *chunk))})
            gone_ids = [lid for lid, code in cx.execute(
                f"SELECT label_id, code FROM labels WHERE framework=? AND source IN ('keywords','meaning','both') AND "
                f"passage_id IN ({','.join('?' * len(chunk))}) AND label_id NOT IN (SELECT item_id FROM reviews WHERE "
                "item_kind='label')", (fw.name, *chunk)) if code in known]
            cx.executemany("DELETE FROM labels WHERE label_id=?", [(x,) for x in gone_ids])
            # bug hunt, phase 2 (CR-1): the rows a person decided on that this pass does not make again are kept, marked: they
            # count only while that decision says the label applies
            cx.executemany("UPDATE labels SET superseded_at=COALESCE(superseded_at, ?) WHERE label_id=?",
                           [(stamp, lid) for lid, code in cx.execute(
                               f"SELECT label_id, code FROM labels WHERE framework=? AND source IN ('keywords','meaning',"
                               f"'both') AND passage_id IN ({','.join('?' * len(chunk))})", (fw.name, *chunk)).fetchall()
                            if code in known and lid not in made])
        # a document marked as theory after an earlier pass: its candidates of that pass go too (they counted on the
        # Profile page after the pass was made again "without it", as docrole.impact says it can be); one a person
        # accepted or changed is theirs and stays
        gone = sorted(d for d in theory if only is None or d in only)
        for i in range(0, len(gone), 500):
            chunk = gone[i:i + 500]
            cx.execute(f"DELETE FROM labels WHERE framework=? AND source IN ('keywords','meaning','both') AND doc_id IN "
                       f"({','.join('?' * len(chunk))}) AND label_id NOT IN (SELECT item_id FROM reviews WHERE "
                       "item_kind='label')", (fw.name, *chunk))
        cx.executemany(_INSERT_LABEL, [(*r, __version__) for r in out_rows])
        cx.executemany("UPDATE labels SET merged_from=? WHERE label_id=?", [(mf, lid) for lid, mf in marks.items() if lid in made])
        meta = ws.meta("profile_pass1") or {}
        had = meta.get(fw.name) or {}
        meta[fw.name] = {"at": stamp, "whole": stamp if only is None else had.get("whole") or had.get("at"),   # (the last over every document)
                         "corpus_version": ws.corpus_version(), "passages": len(rows),
                         "meaning_model": getattr(embedder, "model", None) if meaning else None,
                         "codes_fp": codes_fp(fw)}
        ws.set_meta("profile_pass1", meta, cx)
        _place_free(cx, fw)
    return {"framework": fw.name, "passages": len(rows), "candidates": len(out_rows),
            "with_candidates": len({x[1] for x in out_rows}), "meaning": bool(meaning)}


def pass1_status(ws: Workspace, framework: str) -> dict:
    m = (ws.meta("profile_pass1") or {}).get(framework)
    changed = False
    if m and m.get("codes_fp"):  # 0.16: the codebook's codes or their words changed since (a pass before 0.16 has none)
        try:
            changed = codes_fp(frameworks.get(framework, ws)) != m["codes_fp"]
        except ValueError:
            changed = False
    return {"done": m is not None, "stale": bool(m) and m.get("corpus_version") != ws.corpus_version(), **(m or {}),
            "codebook_changed": changed}


def ensure_pass1(ws: Workspace, framework: str, embedder=None) -> dict:
    if not framework:   # (`frameworks.get("")` is None on purpose, for the callers that look for a codebook)
        raise ValueError("Choose a codebook.")
    st = pass1_status(ws, framework)
    if st["done"] and not st["stale"] and (embedder is None or st.get("meaning_model") == getattr(embedder, "model", None)
                                           or st.get("meaning_model") is not None):
        return st
    keyword_pass(ws, framework, embedder)
    return pass1_status(ws, framework)


# ---------------------------------------------------------------------------------------------
# the model pass
# ---------------------------------------------------------------------------------------------
def candidates_of(ws: Workspace, framework: str, passage_id: str, known: set | None = None) -> list[dict]:
    # bug hunt, phase 2 (CR-5): only the codes the codebook has (rows of a removed code stay but are no candidate, and must not
    # take a place among the eight a task shows)
    known = set(frameworks.get(framework, ws).codes) if known is None else known
    rows = ws.query("SELECT code, confidence, source, similarity FROM labels WHERE framework=? AND passage_id=? AND "
                    "source IN ('keywords','meaning','both') AND superseded_at IS NULL ORDER BY confidence DESC, code",
                    (framework, passage_id))   # (CR-1: a row the pass no longer makes is no candidate)
    return [dict(r) for r in rows if r["code"] in known]


def label_plan(ws: Workspace, framework: str = "sdg", doc_ids: list[str] | None = None, all_passages: bool = False,
               limit: int | None = None, passage_ids: list[str] | None = None) -> dict:
    """What a model pass would read: the passages (with at least one candidate unless `all_passages`) not read yet,
    and how long it is likely to take (from this project's recent label tasks, or the model test)."""
    st = pass1_status(ws, framework)
    from .docrole import labelled_sql   # 0.19.0 (N3): a working document is labelled too; theory never

    sql = (f"SELECT p.passage_id FROM passages p WHERE p.section='body' AND {labelled_sql('p.doc_id')}" +
           (f" AND p.doc_id IN ({','.join('?' * len(doc_ids))})" if doc_ids else "") + " ORDER BY p.doc_id, p.seq")
    pids = [r[0] for r in ws.query(sql, doc_ids or [])]
    if passage_ids is not None:  # 0.16: only these (a code's passages labelled with its earlier wording)
        only = set(passage_ids)
        pids = [p for p in pids if p in only]
    # bug hunt, phase 2 (C3): a passage has a candidate only for a code the codebook still has (rows of a removed code stay)
    known = set(frameworks.get(framework, ws).codes)
    with_cands = {r[0] for r in ws.query("SELECT DISTINCT passage_id, code FROM labels WHERE framework=? AND source IN "
                                         "('keywords','meaning','both') AND superseded_at IS NULL", (framework,)) if r[1] in known}
    # passages named one by one (*Label them again*: a code's passages the AI labelled with its earlier wording) are read
    # whether or not the keyword pass found a candidate in them: one the AI labelled in a run of every passage was
    # otherwise never read again, its task taken back all the same
    chosen = pids if all_passages or passage_ids is not None else [p for p in pids if p in with_cands]
    head = f"label:{framework}:"
    done = {r[0][len(head):] for r in ws.query(
        "SELECT task_id FROM tasks WHERE kind='label' AND status='done' AND substr(task_id, 1, ?) = ?",
        (len(f"label:{framework}:"), f"label:{framework}:"))}
    todo = [p for p in chosen if p not in done]
    # 0.11: passages of documents marked No AI are never read by a model; those marked Only a local AI are read by
    # the local model (or skipped without one: see run_labels)
    from . import access

    lv = access.levels(ws)
    doc_of = access.doc_of_passages(ws._conn(), todo) if todo else {}
    no_ai = [p for p in todo if lv.get(doc_of.get(p), "none") == "none"]
    local = [p for p in todo if lv.get(doc_of.get(p)) == "local"]
    todo = [p for p in todo if p not in set(no_ai)]
    if limit:
        todo = todo[:int(limit)]
    return {"framework": framework, "passages": len(pids), "with_candidates": len([p for p in pids if p in with_cands]),
            "already_read": len([p for p in chosen if p in done]), "to_read": len(todo), "passage_ids": todo,
            "pass1": st, "no_ai": len(no_ai), "local": len(set(local) & set(todo))}


def make_label_tasks(ws: Workspace, framework: str, passage_ids: list[str], model: str,
                     all_passages: bool = False) -> int:
    """`label` tasks for these passages (each with its candidates, up to MAX_CANDIDATES)."""
    from .tasks import _insert_task, replace_task

    from .codebooks import _events

    fw = frameworks.get(framework, ws)
    events_known = _events(fw.meta or {})
    rewords_known = [e["id"] for e in (fw.meta or {}).get("events") or []
                     if isinstance(e, dict) and e.get("op") == "reword" and e.get("id")]
    n = 0
    with ws.connect() as cx:
        for pid in passage_ids:
            r = cx.execute("SELECT p.*, d.title, q.text AS prev FROM passages p JOIN documents d ON d.doc_id=p.doc_id "
                           "LEFT JOIN passages q ON q.doc_id=p.doc_id AND q.seq=p.seq - 1 WHERE p.passage_id=?",
                           (pid,)).fetchone()
            if r is None:
                continue
            # a passage asked again (*Label them again* took its task back) is shown the codes the AI gave it before,
            # first: with no keyword candidate it was shown no code at all, so never the code's new wording
            had = [r[0] for r in cx.execute("SELECT DISTINCT code FROM labels WHERE framework=? AND passage_id=? AND "
                                            "source='model' ORDER BY code", (fw.name, pid)) if r[0] in fw.codes]
            cands = list(dict.fromkeys(had + [c["code"] for c in candidates_of(ws, fw.name, pid, set(fw.codes))]))
            cands = cands[:MAX_CANDIDATES]
            if not cands and all_passages:
                cands = [c["code"] for c in fw.suggest(r["text"], MAX_CANDIDATES)]
            payload = {"framework": fw.name, "framework_title": fw.title, "code_label": fw.label,
                       "directional": fw.directional, "passage_id": pid, "doc_id": r["doc_id"], "title": r["title"],
                       "page": r["page"], "text": r["text"], "context": (r["prev"] or "")[-500:],
                       "candidates": [{"code": c, "description": fw.codes[c].description,
                                       # 0.16: when to use the code and when not, only when the codebook says
                                       **({"include": fw.codes[c].include} if fw.codes[c].include else {}),
                                       **({"exclude": fw.codes[c].exclude} if fw.codes[c].exclude else {})}
                                      for c in cands if c in fw.codes],
                       # the codebook's renames and merges this question already shows (`_as_asked`): by their ids, as
                       # times to the second (and a colleague's own clock) cannot tell a change just before it from one
                       # just after. Not in the prompt, so not in the task's id or its kept answer's key either
                       "codebook_events": [e["id"] for e in events_known],
                       # hunt phase 1.5: likewise the changes of wording it already shows, so `codebooks.stale` tells a
                       # label made from an earlier wording by what its question showed, not by times to the second
                       "codebook_rewords": rewords_known}
            tid = f"label:{fw.name}:{pid}"
            if _failed_on_the_codebook(cx, tid):
                # its answers were refused because the codebook changed under it (before answers with the names a
                # task was shown were taken: `_as_asked`), or it was removed meanwhile: asked again, as the codebook
                # is now, rather than left failed for good (a later run never asks a failed task again)
                replace_task(cx, tid, "label", model, payload)
                cx.execute("UPDATE tasks SET created_at=? WHERE task_id=?", (now(), tid))
                n += 1
                continue
            n += _insert_task(cx, tid, "label", model, payload)
    return n


def _failed_on_the_codebook(cx, task_id: str) -> bool:
    """Whether a label task failed because of its codebook (perhaps among other problems): its last answer was refused
    for a code the codebook did not know (renamed, merged or removed while the task waited), or for the codebook
    itself (removed while it waited)."""
    t = cx.execute("SELECT status FROM tasks WHERE task_id=?", (task_id,)).fetchone()
    if t is None or t[0] != "failed":
        return False
    r = cx.execute("SELECT errors_json FROM results WHERE task_id=? ORDER BY attempt DESC LIMIT 1", (task_id,)).fetchone()
    try:
        errs = json.loads(r[0]) if r and r[0] else []
    except ValueError:
        return False
    return any(isinstance(e, str) and (": unknown code " in e or _CHANGED_SINCE in e or
                                       e.startswith("Unknown framework ")) for e in errs)


_CHANGED_SINCE = "was renamed or merged since this task was made"


def store_labels(cx, t, payload: dict, obj: dict, model: str) -> tuple[bool, list[str]]:
    """The handler of a `label` answer: every code must exist in the framework, every quote must be found in the
    passage; otherwise the answer is retried with the problems listed."""
    from .schema import LabelOut
    from .textutil import find_quote

    out = LabelOut.model_validate(obj)
    fw = frameworks.get(payload["framework"], _WsShim(cx))
    text = payload["text"]
    errors: list[str] = []
    rows = []
    seen = set()
    from .tasks import doc_span

    base = cx.execute("SELECT start, page FROM passages WHERE passage_id=?", (payload["passage_id"],)).fetchone()
    p_page = base["page"] if base else payload.get("page")
    as_asked = _as_asked(fw, payload, str(_get(t, "created_at") or ""))
    # each label's code: the code a name the task was shown has become since (renamed, merged, removed), else the code
    # of that name in the codebook now
    got = []
    unsure = []
    for i, lb in enumerate(out.labels):
        then = as_asked(lb.code)
        if then == "unsure":
            unsure.append(f"labels[{i}]: the code {lb.code!r} {_CHANGED_SINCE} (or as it was made), and this answer "
                          "cannot say which code it means")
            then = None
        got.append((lb, *then, True) if then else (lb, fw.normalise(lb.code), None, False))
    if unsure:
        return False, unsure
    named = {code for _lb, code, merged, _m in got if code and merged is None}
    merged_into: dict[str, str] = {}   # a label that went into a code by a merge: {its row's code: the name it had}
    mapped_seen: set[str] = set()
    for i, (lb, code, merged, mapped) in enumerate(got):
        if not code:
            errors.append(f"labels[{i}]: unknown code {lb.code!r} in {fw.title}; use a code exactly as listed")
            continue
        if merged is not None and (code in named or code in seen):
            # the passage has the code it was merged into already: this one stays under its own name, marked, as a
            # label a merge finds there does (codebooks._follow_one), and waits under Removed codes
            code = merged
        elif code in seen and (mapped or code in mapped_seen):
            continue   # one code, named once as the task showed it and once as it is called now: one label
        if code in seen:
            errors.append(f"labels[{i}]: the code {code} is listed twice; give one label per code")
            continue
        seen.add(code)
        if mapped:
            mapped_seen.add(code)
        if merged is not None:
            merged_into[code] = merged
        hit = find_quote(text, lb.quote)
        if not hit:
            errors.append(f"labels[{i}]: quote not found in the passage: {lb.quote[:80]!r}")
            continue
        direction = lb.direction if payload.get("directional") else "not_stated"
        # 0.15: a passage of an earlier reading (a task kept by Read with the new reader) is placed in the new text
        start, end = doc_span(cx, payload["passage_id"], text, hit[0], hit[1])
        rows.append((label_id(fw.name, payload["passage_id"], code, "model"), payload["passage_id"], payload["doc_id"],
                     fw.name, code, lb.relevance, direction, lb.confidence, text[hit[0]:hit[1]], start, end, p_page,
                     "model", model, t["prompt_version"], lb.reason, None, None, None, t["task_id"], now()))
    if errors:
        return False, errors
    # 0.16: a label of a code the codebook no longer has (removed, or kept under its name by a merge) waits for its
    # code (codebooks.py): the new answer replaces the task's labels of the codebook's codes only. Bug hunt, phase 2 (C2):
    # and only those nobody decided on, or that this answer gives again (the same id: the decision stays on it). A label a
    # person agreed with, changed or rejected stays as it is when the AI no longer gives it ("your labels always count";
    # a rejection keeps holding where it was)
    new_ids = {r[0] for r in rows}
    decided = {r[0] for r in cx.execute(
        "SELECT DISTINCT item_id FROM reviews WHERE item_kind='label' AND item_id IN "
        "(SELECT label_id FROM labels WHERE task_id=? AND source='model')", (t["task_id"],))}
    for lid, code in cx.execute("SELECT label_id, code FROM labels WHERE task_id=? AND source='model'",
                                (t["task_id"],)).fetchall():
        if code in fw.codes and (lid in new_ids or lid not in decided):
            cx.execute("DELETE FROM labels WHERE label_id=?", (lid,))
        elif code in fw.codes:   # bug hunt, phase 2 (CR-1): kept for the person's decision, which the AI no longer backs: marked
            cx.execute("UPDATE labels SET superseded_at=COALESCE(superseded_at, ?) WHERE label_id=?", (now(), lid))
    keep = {r[0] for r in cx.execute("SELECT label_id FROM labels WHERE task_id=?", (t["task_id"],))}
    rows = [r for r in rows if r[0] not in keep]
    cx.executemany(_INSERT_LABEL, [(*r, __version__) for r in rows])
    for r in rows:   # (as a merge marks the labels it moves: restoring the codebook from before it gives them back)
        if r[4] in merged_into:
            cx.execute("UPDATE labels SET merged_from=? WHERE label_id=?", (merged_into[r[4]], r[0]))
    _place_free(cx, fw, payload["passage_id"], new_ids)
    return True, []


def _place_free(cx, fw: frameworks.Framework, passage: str = "", given: set | None = None) -> None:
    """A label can be gone, or a decision that kept one: a label that waited for its place takes it (codebooks.py `_take_up`)."""
    if (fw.meta or {}).get("removed"):
        from . import codebooks

        codebooks._take_up(cx, fw.name, fw.codes, fw.meta, leave=codebooks._waits(cx, fw.name)[1] or (), passage=passage, given=given)


def _get(t, key: str):
    try:
        return t[key]
    except (KeyError, IndexError):
        return None


def _as_asked(fw: frameworks.Framework, payload: dict, asked_at: str) -> Callable[[str], tuple | str | None]:
    """A label task shows the codebook's codes as they were when it was made, and a queue for Claude Code can wait
    for hours: an answer naming a code by the name it was shown lands where the codebook's changes since have taken
    that code, as the labels made before them were moved (codebooks.follow). Returns `resolve(name)`: (the code now,
    the name it had when it was merged into it, or None), or None for a name the task was not shown or that no change
    since touched (it is then read as a code of the codebook now). Only the names the task showed, and only the changes
    made since it was made (a later code may have taken an old name: it keeps its own). A code removed since keeps its
    name: its label waits under Removed codes with the code's other labels.

    "Since" is the changes the task does not know (`codebook_events`, the ids it was made with). A task made before
    they were kept is never guessed for: only changes dated strictly after it count, and an answer whose name was
    changed since and is a code's name now as well gives "unsure" (refused, as before: a wrong code is worse)."""
    shown = [c.get("code") for c in payload.get("candidates") or [] if isinstance(c, dict) and c.get("code")]
    meta = fw.meta or {}
    known = payload.get("codebook_events")
    if not shown or (known is None and not asked_at):
        return lambda name: None
    from .codebooks import _events, checked_events

    ok = checked_events(_events(meta))[0]
    if isinstance(known, list):
        ids = set(known)
        since = [e for e in ok if e["id"] not in ids]
    else:
        since = [e for e in ok if str(e.get("at") or "") > asked_at]

    def resolve(name: str) -> tuple | None:
        name = str(name or "").strip()
        hit = name if name in shown else next((s for s in shown if frameworks.name_key(s) == frameworks.name_key(name)),
                                              None)
        if hit is None:
            return None
        # bug hunt, phase 2 (SUSPECT-C5): keep the path of merges, not only the last name, so an unmerge in the middle of a chain
        # gives the label the code it stood in then (and `merged` stays the first code, as `labels.merged_from` keeps it)
        cur, path = hit, []          # path: the codes a label of `hit` went through by merges, first first
        for e in since:
            if e["op"] == "rename" and e["from"] == cur:
                cur = e["to"]
            elif e["op"] == "merge" and e["from"] == cur:
                path.append(cur)
                cur = e["to"]
            elif e["op"] == "unmerge" and e["from"] == cur and e.get("was") in path:
                cur, path = e["to"], path[:path.index(e["was"])]
        merged = path[0] if path else None
        if cur == hit and cur in fw.codes:
            return None
        if not isinstance(known, list) and fw.normalise(name):
            return "unsure"   # a task of before: the name is a code's now too, and its time cannot say which
        if not isinstance(known, list) and cur == hit and any(
                e["op"] in ("rename", "merge") and e["from"] == hit and str(e.get("at") or "") == asked_at for e in ok):
            # hunt phase 1.5: a task of before, its code renamed or merged in the second it was asked: its time cannot
            # say whether it showed the name before the change or after, so it is refused and asked again (never
            # guessed); it was stored as a REMOVED code's label, under a name no code had any more, for good
            return "unsure"
        if cur in fw.codes:
            return cur, merged
        return cur, None   # removed since it was asked: its label waits for it under Removed codes

    return resolve


class _WsShim:
    """frameworks.get needs a project folder for project codebooks; inside a handler only the connection is at hand."""

    def __init__(self, cx):
        path = cx.execute("PRAGMA database_list").fetchone()[2]
        from pathlib import Path

        self.root = Path(path).parent


def run_labels(ws: Workspace, framework: str, backend, model: str, doc_ids: list[str] | None = None,
               all_passages: bool = False, limit: int | None = None, progress: Callable | None = None,
               should_stop: Callable[[], bool] | None = None, passage_ids: list[str] | None = None,
               force: bool = False) -> dict:
    """The model pass as a job: make the tasks, answer them one by one (resumable), record the run. `passage_ids`:
    only these passages (0.16).

    0.19.4: the passages of documents marked Only a local AI are read first, by the local model, while Claude Code
    takes its own from the queue. When the local model cannot start (too little memory free: `llm.MemoryShort`, or it
    cannot be reached), those passages wait and the others are read all the same: the result says how many wait and
    why (`local_waiting`, `memory_short`, `local_problem`). `force` starts the local model even when this computer
    seems to have too little memory free for it (the person chose "Start it anyway").

    0.19.13: in a job of the app, when Claude reads passages too, the local model's passages wait for its own Start
    (the job's local gate) and are then read beside Claude's; a memory refusal waits for Start again (Start it
    anyway) instead of ending the local part."""
    from . import runs, tasks
    from .llm import BackendError, MemoryShort

    from . import access

    plan = label_plan(ws, framework, doc_ids, all_passages, limit, passage_ids)
    known_codes = set(frameworks.get(framework, ws).codes)
    readers = access.Readers(backend, model, should_stop=should_stop, check_memory=False if force else None)
    if force and readers.gate is not None:
        readers.gate.open(force=True)  # 0.19.13: "Start it anyway" is the local model's own Start
    dflt = access.default(ws)
    lv = access.levels(ws, provider=readers.provider)   # for the main model's provider (providers.py)
    doc_of = access.doc_of_passages(ws._conn(), plan["passage_ids"]) if plan["passage_ids"] else {}
    reader_of = {}
    skipped = 0
    for pid in plan["passage_ids"]:  # 0.11: each passage is read by a model its document's setting allows
        got = readers.for_level(lv.get(doc_of.get(pid), "none"))
        if got is None:
            skipped += 1
        else:
            reader_of[pid] = got
    plan["passage_ids"] = [p for p in plan["passage_ids"] if p in reader_of]
    # the local model's passages first: it reads here while Claude Code answers its own from the queue
    by_local = {p for p, got in reader_of.items() if got[0] is not backend}
    plan["passage_ids"].sort(key=lambda p: p not in by_local)
    local_off: str | None = None   # why the local model reads nothing more in this run
    local_said = False             # whether the page was told the local model has ended
    make_label_tasks(ws, framework, plan["passage_ids"], model, all_passages)
    run_id = runs.start(ws, "label", framework, backend, model, len(plan["passage_ids"]))
    done = failed = 0
    change = {"confirmed": 0, "not_confirmed": 0, "added": 0}   # the keyword codes against the AI's, passage by passage
    # 0.19.13: in a job of the app the local model's passages wait for its own Start (when Claude reads others too),
    # and are read beside Claude's by the job's local gate once it is pressed
    gated = bool(by_local) and readers.defers()
    has_cloud = any(p not in by_local for p in plan["passage_ids"])
    total = len(plan["passage_ids"])
    seen = [0]
    moved_away = [0]   # passages whose document was read with the new reader during the run
    withdrawn = [0]    # bug hunt, phase 2 (SUSPECT-Q6): passages whose waiting task was taken out of the queue before it was answered
    import threading
    import time

    from . import taskqueue

    tally = threading.Lock()   # the counts, kept by the job's thread and the local gate's worker

    def one(pid: str) -> None:
        nonlocal skipped, local_off, local_said, done, failed
        if should_stop and should_stop():
            return
        tid = f"label:{framework}:{pid}"
        with tally:
            seen[0] += 1
        if progress:
            progress(min(seen[0], total), total)
        t0 = time.time()
        # hunt phase 1.5: its document was read with the new reader meanwhile (a round of the shared folder moves an
        # accepted reading beside a run): the move asked this task again for the new passages (reread.py), so there is
        # nothing to read here, and nothing may be written for an old passage id (it now names other text)
        if not ws.scalar("SELECT 1 FROM tasks WHERE task_id=?", (tid,)):
            with tally:
                moved_away[0] += 1
            return
        with ws.connect() as cx:
            if access.recheck(cx, tid, dflt) is None:
                with tally:
                    skipped += 1
                return
        got = readers.for_task(ws, tid)
        if got is None:
            with tally:
                skipped += 1
            return
        local = got[0] is not backend
        if local and local_off:
            return  # waits for the local model, as the passages before it
        if not local and by_local and not local_said and not gated:
            local_said = True
            readers.local_ended(readers.memory_short or local_off)  # its passages came first: its panel says it has ended
        try:
            ok, _errs = tasks.run_one(ws, tid, got[0], got[1])
        except KeyError:
            if ws.scalar("SELECT 1 FROM tasks WHERE task_id=?", (tid,)):
                raise
            with tally:   # (moved while the model read it: its answer is not stored, as above)
                moved_away[0] += 1
            return
        except MemoryShort as e:
            readers.memory_short = e
            if not gated:  # with the gate, it waits for Start (or Start it anyway) and is read again then
                local_off = str(e)
            with tally:
                seen[0] -= 1
            return
        except BackendError as e:
            if not local or readers.stopped():
                raise
            readers.local_problem = local_off = str(e)
            return
        if not ok and _errs == [taskqueue.WITHDRAWN]:   # taken out of the queue (Remove, `enlens queue withdraw`): not read, said so
            with tally:
                withdrawn[0] += 1
            return
        if getattr(backend, "name", "") not in providers.AGENT_ROUTES:  # by queue the connector measures (waiting is not reading)
            runs.timing(ws, "label", runs._routed(backend, "label", model), time.time() - t0)
        if ok:
            cand = {c["code"] for c in candidates_of(ws, framework, pid)}
            got = {r[0] for r in ws.query("SELECT code FROM labels WHERE framework=? AND passage_id=? AND source='model'",
                                          (framework, pid)) if r[0] in known_codes}   # (CR-5: a removed code's waiting label is not "added")
        with tally:
            if local:
                readers.read += 1
            done += ok
            failed += not ok
            if ok:
                change["confirmed"] += len(cand & got)
                change["not_confirmed"] += len(cand - got)
                change["added"] += len(got - cand)

    try:
        for pid in plan["passage_ids"]:
            if should_stop and should_stop():
                break
            if gated and pid in by_local:
                readers.later(lambda pid=pid: one(pid), noun="passage", mixed=has_cloud, ws=ws)
                continue
            one(pid)
        if gated:
            readers.drain()
        if getattr(getattr(backend, "router", None), "route", "") == "local" and not (should_stop and should_stop()):
            tasks.run_stepups(ws, backend, ["label"], should_stop)  # the stronger model once, after the small one
        if by_local and not local_said:
            readers.local_ended(readers.memory_short or local_off)
    finally:   # also when the model failed (the job then ends with its error)
        with tally:   # (the local gate's worker may be at an answer still)
            runs.finish(ws, run_id, done + failed)
    readers.free_memory()  # a large local model lets go of its memory once it has read
    waiting = 0
    if local_off or (gated and (readers.memory_short or (should_stop and should_stop()))):
        head = f"label:{framework}:"
        waiting = int(ws.scalar(
            f"SELECT COUNT(*) FROM tasks WHERE task_id IN ({','.join('?' * len(by_local))}) AND status != 'done'",
            [head + p for p in by_local]) or 0) if by_local else 0
    local_model = readers._local[1] if readers._local and by_local else None
    return {"framework": framework, "read": done, "failed": failed, "planned": len(plan["passage_ids"]),
            "stopped": bool(should_stop and should_stop()), "changes": change,
            # hunt phase 1.5: passages not read because their document was read again meanwhile (asked again for the
            # new reading's passages, by the next run)
            "read_again_meanwhile": moved_away[0], "withdrawn": withdrawn[0],
            "skipped_restricted": skipped + plan.get("no_ai", 0),
            "local_read": readers.read, "local_waiting": waiting, "local_model": local_model,
            "memory_short": str(readers.memory_short) if readers.memory_short else None,
            # 0.19.4: the numbers, so the local panel writes its one sentence (need and free, in bytes)
            "memory": ({"need": readers.memory_short.need, "free": readers.memory_short.free, "short": True}
                       if readers.memory_short else None),
            "local_problem": None if readers.memory_short else (local_off or None)}


# ---------------------------------------------------------------------------------------------
# what counts, and the views built on it
# ---------------------------------------------------------------------------------------------
def _reviews(ws: Workspace, labels: Iterable[str] | None = None, mine: str = "") -> dict[str, list[dict]]:
    return reviews_by_label(ws._conn(), labels, mine)


def reviews_by_label(cx, labels: Iterable[str] | None = None, mine: str = "") -> dict[str, list[dict]]:
    """{label id: its reviews, in the order they count}: the last counts, and yours (of either of your accounts) come after a
    colleague's (0.14). `labels`: of these only; `mine`: `me()`, where the caller has it."""
    out: dict[str, list[dict]] = {}
    mine, of = mine or me(), grouped(cx)
    yours: dict[str, list[dict]] = {}
    # (`CROSS JOIN`: from the labels asked for to their reviews, by the index of a review's item)
    only, args = ("", ()) if labels is None else ("json_each(?) j CROSS JOIN ", (json.dumps(sorted(set(labels))),))
    for r in cx.execute(f"SELECT item_id, field, decision, corrected, proposed, note, person_id, decided_at FROM {only}reviews "
                        f"WHERE item_kind='label'{' AND item_id=j.value' if only else ''} ORDER BY decided_at, review_id", args).fetchall():
        who = r["person_id"] or mine   # (from before 0.14: yours)
        x = {"decision": r["decision"], "corrected": json.loads(r["corrected"]) if r["corrected"] else None,
             "proposed": r["proposed"], "note": r["note"], "who": who, "at": r["decided_at"], "row": r}
        (yours if of(who) == of(mine) else out).setdefault(r["item_id"], []).append(x)
    for lid, got in yours.items():
        out.setdefault(lid, []).extend(got)
    return out


def _decisions(ws: Workspace) -> dict[str, dict]:
    """{label id: the review of it that counts}."""
    return {lid: got[-1] for lid, got in _reviews(ws).items()}


def _proposed(r: dict) -> dict:
    """What a review's label said when it was reviewed, where the reviewer was."""
    if isinstance(r["proposed"], dict):
        return r["proposed"]
    try:
        got = json.loads(r["proposed"] or "null")
    except (TypeError, ValueError):
        got = None
    return got if isinstance(got, dict) else {}


def _verdicts(ws: Workspace, framework: str, rows: list[dict], reviews: dict[str, list[dict]],
              stored: dict[str, dict[str, str]] | None = None, one: onecode.One | None = None,
              places_: dict[str, onecode.Place] | None = None, mine: str = "",
              waits: dict[tuple, onecode.Decided] | None = None) -> dict[tuple, tuple]:
    """{(passage, code): (which of its labels counts, by whose word)} (`choices.verdict`), where somebody chose a person's label
    by name and somebody reviewed one of the labels there. Everywhere else a person's row says what counts by itself
    (`choices.shown`). `one`, `places_`, `waits`: the codes that are one by merges, what was put together of their labels, and where somebody
    decided on an AI's or a keyword label that waits (`onecode.decided`)."""
    cx, places_, waits = ws._conn(), places_ or {}, waits or {}
    # (where somebody decided on an AI's or a keyword label of a code that others were merged into: it can be of another of them than their own label)
    both = {*waits, *((r["passage_id"], r["code"]) for r in rows if r["code"] in one.merged and r["source"] != "person" and r["label_id"] in reviews)
            } if one and one.merged else set()
    if not both and (not reviews or not places_ and not choices.kept(cx, framework)):
        return {}
    places = {(r["passage_id"], r["code"]) for r in rows if r["label_id"] in reviews} | waits.keys()
    own = {(r["passage_id"], r["code"]): r for r in rows if r["source"] == "person" and (r["passage_id"], r["code"]) in places}
    if not own and not waits:
        return {}
    mine = mine or me()
    chosen = choices.raw(cx, framework, [r["label_id"] for r in own.values()]) if stored is None else stored
    if not chosen and not places_ and not both:     # (what was put together has the choices of all its labels)
        return {}
    if any("created_at" not in r for r in own.values()):   # (`_LIGHT`)
        more = {r[0]: r for r in cx.execute("SELECT label_id, created_at, merged_from FROM labels WHERE label_id IN (SELECT value "
                                            "FROM json_each(?))", (json.dumps([r["label_id"] for r in own.values()]),))}
        own = {k: {"created_at": more[r["label_id"]][1], "merged_from": more[r["label_id"]][2], **r} for k, r in own.items()}
    of, yours, out = grouped(cx), group(cx, mine), {}
    several: dict[tuple, dict] = {k: {} for k in waits}
    for k, r in own.items():
        if at := places_.get(r["label_id"]):
            several[k] = at.choices
            continue
        stored = chosen.get(r["label_id"], {})
        if k not in both and choices.names(stored, r["created_at"], yours) and not any(x["who"] in yours for x in reviews.get(r["label_id"], ())):
            out[k] = "person", choices.as_chosen([r["relevance"], r["direction"]], r["created_at"], mine)
            continue   # (your own label, as its row has it, whatever others said of it)
        cs = choices.cleaned(stored)
        if cs := choices.with_row(cs, r, mine) if cs or k in both else cs:
            several[k] = cs
    kinds: dict[tuple, dict[str, list[dict]]] = {k: {} for k, cs in several.items()
                                                 if any(cs) or k in both or own[k]["label_id"] in places_}   # (a nameless choice alone: as before)
    # (a review of the AI's or the keywords' label of a code that others were merged into: which of them it is of)
    merged = {c: one.keys(c) for c in one.merged} if one and kinds else {}
    ais = [r["label_id"] for r in rows if r["code"] in merged and r["source"] != "person" and r["label_id"] in reviews
           and (r["passage_id"], r["code"]) in kinds] if merged else []
    since = {c: one.since(c) for c in merged}
    came = dict(cx.execute("SELECT label_id, merged_from FROM labels WHERE label_id IN (SELECT value FROM json_each(?))",
                           (json.dumps(ais),))) if ais else {}
    for r in rows if kinds else ():
        if (at := kinds.get((r["passage_id"], r["code"]))) is not None:
            kind = r["source"] if r["source"] in ("person", "model") else "p1"
            on = places_[r["label_id"]].reviews if r["label_id"] in places_ else reviews.get(r["label_id"], ())
            at[kind] = [{**x, "proposed": (p := _proposed(x)), **(
                {"about": x["about"], "of": x["of"]} if "about" in x else choices.about_codes(p, one.keys(r["code"]) if one else None)
                if kind == "person" else onecode.about_label(p, merged[r["code"]], came[r["label_id"]], choices.text(x["at"]), since[r["code"]])
                if r["label_id"] in came else {})} for x in on]
    has: dict[tuple, dict[str, str]] = {}      # (the AI's and the keywords' labels of codes that are one: of which each is)
    for r in rows if ais else ():
        if r["label_id"] in came:
            has.setdefault((r["passage_id"], r["code"]), {})["model" if r["source"] == "model" else "p1"] = came[r["label_id"]] or ""
    for k, at in kinds.items():
        d = waits.get(k)
        out[k] = choices.verdict(several[k], d.among(at, mine, of) if d else at, mine, of, d.its if d else has.get(k))
    return out


# 0.16: what `effective(light=True)` reads of each label: what the rule needs and what the grid and the counts show
_LIGHT = ("l.label_id, l.passage_id, l.doc_id, l.code, l.source, l.confidence, l.relevance, l.direction, "
          "l.superseded_at")


def effective(ws: Workspace, framework: str, doc_ids: list[str] | None = None, passage_ids: list[str] | None = None,
              provisional: bool = True, code: str | None = None, light: bool = False,
              said: mixed.Read | None = None) -> list[dict]:
    """The labels that count: per passage, the model's once the model read it, else the strong pass-1 candidates
    (when `provisional`); a person's rejection removes a label, a change replaces its fields, their own labels add,
    and a keyword label a person accepted or changed stays whether or not the model read the passage.
    `code` keeps the query to one code (the rule per passage and code is the same, so nothing else changes).
    0.16: `light` reads only the fields of `_LIGHT` (the same labels, for the grid and the counts: a quicker page).
    `said`: the reviews and choices where the caller has read them (of these documents at least)."""
    # bug hunt, phase 2 (C1): only labels on passages that are still body text count; a block left out takes its passage's
    # labels out of every count (the rows and the person's decisions stay: Restore gives them back)
    where, args = ["l.framework=?", "p.section='body'"], [framework]
    if doc_ids:
        where.append(f"l.doc_id IN ({','.join('?' * len(doc_ids))})")
        args += list(doc_ids)
    if passage_ids:
        where.append(f"l.passage_id IN ({','.join('?' * len(passage_ids))})")
        args += list(passage_ids)
    some, n = "".join(f" AND {x}" for x in where[2:]), len(args)
    if code:
        where.append("l.code=?")
        args.append(code)
    try:
        fw = frameworks.get(framework, ws)
    except ValueError:
        fw = None
    one = onecode.one_of(fw) if fw else None
    if one and one.waits:   # (they count with the label they wait beside: `places_`)
        where.append(f"l.code NOT IN ({','.join('?' * len(one.waits))})")
        args += list(one.waits)
    cols = _LIGHT if light else "l.*, p.seq, p.start AS pstart"
    rows = [dict(r) for r in ws.query(f"SELECT {cols} FROM labels l JOIN passages p ON "
                                      f"p.passage_id=l.passage_id WHERE {' AND '.join(where)}", args)]
    head = f"label:{framework}:"
    read = {r[0][len(head):] for r in ws.query(
        "SELECT task_id FROM tasks WHERE kind='label' AND status='done' AND substr(task_id, 1, ?) = ?",
        (len(f"label:{framework}:"), f"label:{framework}:"))}
    # (one passage's labels, as each press on a label asks for, read the reviews of those labels, not the project's)
    reviews = said.reviews if said else _reviews(ws, [r["label_id"] for r in rows] if doc_ids or passage_ids or code else None)
    places_ = {} if one is None else said.places if said else onecode.gather(ws._conn(), one, framework, where=some, args=args[1:n])
    if places_:   # (labels of codes that are one now count together, as the label of the code that is left)
        reviews = {**reviews, **{lid: at.reviews for lid, at in places_.items() if at.reviews}}
        for r in rows:
            if at := places_.get(r["label_id"]):
                r.update({k: v for k, v in at.row.items() if k in r or k in ("created_at", "merged_from")})
    dec = {lid: got[-1] for lid, got in reviews.items()}
    waits = onecode.decided(ws._conn(), one, framework, some, args[1:n]) if one and one.waits else {}
    if code:
        waits = {k: d for k, d in waits.items() if k[1] == code}
    verdicts = _verdicts(ws, framework, rows, reviews, said.stored if said else None, one, places_, waits=waits)
    mine, of = me(), grouped(ws._conn())
    beside = {word["label"]: k for k, (_which, word) in verdicts.items() if word and word.get("label")} if waits else {}
    for r in ws.query(f"SELECT {cols} FROM labels l JOIN passages p ON p.passage_id=l.passage_id WHERE l.label_id IN (SELECT value FROM json_each(?))",
                      (json.dumps(list(beside)),)) if beside else ():     # (an AI's label that waits is the one that counts)
        rows.append({**dict(r), "code": beside[r["label_id"]][1]})
    out = []
    for r in rows:
        d = dec.get(r["label_id"])
        which, word = verdicts.get((r["passage_id"], r["code"]), (None, None)) if verdicts else (None, None)
        if which is not None and which != "rest":
            if which == (r["source"] if r["source"] in ("person", "model") else "p1") and (
                    r["label_id"] == word["label"] if word.get("label") else r["label_id"] not in beside):
                out.append(_as_said(r, _agreed_with(r, word, places_) if places_ else word, read, lambda r, w: _details_of(ws, framework, r, w, places_)))
            continue
        if which == "rest" and r["source"] == "person":
            continue
        r["decision"] = d["decision"] if d else None
        r["person_note"] = d["note"] if d else None
        r["decided_by"] = d["who"] if d else None
        if d and d["decision"] == "reject":
            continue
        # bug hunt, phase 2 (CR-1): a label the AI's latest answer or the keyword pass no longer gives is kept only for the
        # person's decision: it counts while that decision says it applies, and not once the decision is taken back
        if r.get("superseded_at") and not (d and d["decision"] in ("accept", "change")):
            continue
        if d and d["decision"] == "change" and d["corrected"]:
            for k in ("relevance", "direction"):
                if d["corrected"].get(k):
                    r[k] = d["corrected"][k]
        elif d and d["decision"] == "accept" and r["source"] == "model" and of(d["who"]) != of(mine):
            # a colleague agreed with what the AI said in their copy, which can be other than what it says here
            r.update({k: v for k, v in _proposed(d).items() if k in ("relevance", "direction") and v})
        if r["source"] == "person":
            out.append(r)
        elif r["source"] == "model":
            out.append(r)
        elif d and d["decision"] in ("accept", "change"):
            # 0.14.3: a keyword label a person accepted or changed counts whether or not the AI has read the passage
            # ("your labels always count"); it was dropped once the AI had read it
            r["provisional"] = r["passage_id"] not in read
            out.append(r)
        elif r["passage_id"] not in read and provisional and (
                r["source"] == "both" or (r["confidence"] or 0) >= PROVISIONAL):
            r["provisional"] = True
            out.append(r)
    # one label per passage and code: a person's, then the model's, then pass 1
    rank = {"person": 0, "model": 1, "both": 2, "keywords": 3, "meaning": 4}
    best: dict[tuple, dict] = {}
    for r in out:
        k = (r["passage_id"], r["code"])
        # (hunt phase 1.5: a source this version does not know, a label from a colleague's newer ENLENS, ranks last;
        # it raised KeyError and every page of labels failed)
        if k not in best or rank.get(r["source"], len(rank)) < rank.get(best[k]["source"], len(rank)):
            best[k] = r
    if one and one.waits:   # (a "reject" of one code takes no other away that was merged with it)
        lack = {(r["passage_id"], r["code"]) for r in rows if r["code"] in one.merged and (r["label_id"] in reviews or (r["passage_id"], r["code"]) in waits)
                } - best.keys()
        ais = {(r["passage_id"], r["code"]) for r in rows if r["source"] != "person"} if lack and places_ else set()
        lack -= {k for r in rows if (at := places_.get(r["label_id"])) and (k := (r["passage_id"], r["code"])) in lack and k not in ais and _of_everything(
            at, mine, of)} if places_ else set()
        best.update(_each_alone(ws, fw, one, lack, cols, rows, reviews, places_, waits, read, provisional) if lack else {})
    # 0.16 (K1): the labels of a code taken out of the codebook wait (codebooks.removed_codes): they do not count
    return [r for r in best.values() if fw is None or r["code"] in fw.codes]


def _of_everything(at: onecode.Place, mine: str, of: Callable[[str], str]) -> bool:
    """Whether your last word is a "reject" of every code that anybody chose here: then none of them counts by itself either."""
    x = at.reviews[-1] if at.reviews else None
    return bool(x) and x["decision"] == "reject" and of(x["who"]) == of(mine) and x["about"] is not None and all(
        came in x["about"] and (e["how"] == "copy" or of(p) != of(mine) or e["at"] < choices.text(x["at"]))
        for p, c in at.choices.items() for came, e in choices.entries(c).items())


def _each_alone(ws: Workspace, fw: frameworks.Framework, one: onecode.One, lack: set[tuple[str, str]], cols: str, rows: list[dict],
                reviews: dict[str, list[dict]], places_: dict[str, onecode.Place], waits: dict[tuple, onecode.Decided], read: set[str],
                provisional: bool) -> dict[tuple, dict]:
    """{(passage, code): the label that counts} where the codes that are one by merges count for nothing together (`lack`), and one of them does by
    itself: each is asked as it would be without the merge, with what was said of it. Rejecting one code takes no other away."""
    cx, mine, of = ws._conn(), me(), grouped(ws._conn())
    taken = choices.taken_from(cx, mine)
    here: dict[tuple, list[dict]] = {k: [] for k in lack}
    pids = json.dumps(sorted({k[0] for k in lack}))
    for r in ws.query(f"SELECT {cols}, l.merged_from AS its FROM labels l JOIN passages p ON p.passage_id=l.passage_id WHERE l.framework=? AND l.source<>'person' "
                      "AND l.passage_id IN (SELECT value FROM json_each(?)) AND +l.code IN (SELECT value FROM json_each(?))",
                      (fw.name, pids, json.dumps([*one.waits, *{k[1] for k in lack}]))):
        came, into = one.waits.get(r["code"], (None, r["code"]))
        if (k := (r["passage_id"], into)) in here:
            r = dict(r)
            at = r.pop("its")
            here[k].append({**r, "code": into, "under": r["code"], "came": at or "" if came is None else came, "waits": came is not None})
    own = {(r["passage_id"], r["code"]): r for r in rows if r["source"] == "person" and (r["passage_id"], r["code"]) in lack}
    out = {}
    stored = choices.raw(cx, fw.name, [r["label_id"] for r in own.values() if r["label_id"] not in places_])
    for k, ais in here.items():
        if not ais and (row := own.get(k)) and row["label_id"] not in places_ and _of_one_code(stored.get(row["label_id"]), row):
            continue
        keys, since = one.keys(k[1]), one.since(k[1])
        said: dict[str, list[dict]] = {"person": []}
        cs: dict[str, dict] = {}
        if row := own.get(k):
            if at := places_.get(row["label_id"]):
                cs, said["person"] = at.choices, at.reviews
            else:
                full = choices.label_row(cx, row["label_id"])
                cs = choices.with_row(choices.cleaned(stored.get(row["label_id"])), full, mine, taken(full))
                said["person"] = [{**x, "proposed": (p := _proposed(x)), **choices.about_codes(p, keys)} for x in reviews.get(row["label_id"], ())]
        all_ = {x for c in cs.values() for x in choices.entries(c)}
        for r in ais:
            kind = "model" if r["source"] == "model" else "p1"
            said.setdefault(kind, [])
            if not r["waits"]:
                said[kind] += [{**x, "proposed": (p := _proposed(x)), **onecode.about_label(p, keys, r["came"], choices.text(x["at"]), since)}
                               for x in reviews.get(r["label_id"], ())]
        if d := waits.get(k):
            said = d.among(said, mine, of)
        found = []
        for came in sorted(keys.values(), key=lambda x: (not any(r["came"] == x and not r["waits"] for r in ais), x)):
            def about(x: dict) -> bool:
                return came in (x["about"] if x["about"] is not None else all_) if x["decision"] == "reject" or x["of"] is None else x["of"] == came

            alone = {kind: [{**x, "about": None, "of": None} for x in on if about(x)] for kind, on in said.items()
                     if kind == "person" or any(r["came"] == came and kind == ("model" if r["source"] == "model" else "p1") for r in ais)}
            its = {p: {x: v for x, v in e.items() if x != "from"} for p, c in cs.items() if (e := choices.entries(c).get(came))}
            which, word = choices.verdict(its, alone, mine, of) if its else ("rest", None)
            if which == "person":
                found.append((_whose(word, mine, of), choices.strength(word["says"]), _as_said(dict(own[k]), _agreed_with(own[k], {**word, "came": came}, places_), read, lambda r, w: _details_of(
                    ws, fw.name, r, w, places_))))
                continue
            for r in ais if which else ():
                kind = "model" if r["source"] == "model" else "p1"
                if r["came"] != came or which not in ("rest", kind):
                    continue
                x = next(iter(alone[kind][-1:]), None)
                yes = word or (choices.reviewed(x) if x and x["decision"] != "reject" else None)
                if x and not yes or not yes and (r["superseded_at"] or r["waits"] and _not_given(cx, fw.name, one, r, ais) or kind == "p1" and (
                        r["passage_id"] in read or not provisional or r["source"] != "both" and (r["confidence"] or 0) < PROVISIONAL)):
                    continue
                r = {x: v for x, v in r.items() if x not in ("waits", "under")}
                if yes:
                    r = _as_said({**r, "created_at": r.get("created_at") or ""}, {**yes, "came": came}, read, lambda r, w: None) if yes["says"][0] else {
                        **r, "decision": yes["decision"], "person_note": yes["note"], "decided_by": yes["who"]}
                else:
                    r.update({"decision": None, "person_note": None, "decided_by": None}, **({"provisional": True} if kind == "p1" else {}))
                found.append((_whose(yes, mine, of) if yes else ((3, "") if kind == "model" else (4, "")), 0, r))
        if found:
            first = min(x[0][0] for x in found)
            some = [x for x in found if x[0][0] == first]
            out[k] = max(some, key=lambda x: x[1] if first < 2 else x[0][1] if first == 2 else 0)[2]
    return out


def _of_one_code(stored: dict[str, str] | None, row: dict) -> bool:
    """Whether the choices of a label are all for one code, and its row shows one of them: by itself it is what it is with the others."""
    its = choices.cleaned(stored)
    return len({x for c in its.values() for x in choices.entries(c)}) == 1 and any((c["at"], c["v"]) == (row.get("created_at"), [
        row["relevance"], row["direction"]]) for c in its.values())


def _whose(word: dict, mine: str, of: Callable[[str], str]) -> tuple[int, str]:
    """Whose word counts first: yours, one without a name, a colleague's by its time."""
    return (0 if of(word["who"]) == of(mine) else 2) if word["who"] else 1, word["at"]


def _not_given(cx, framework: str, one: onecode.One, r: dict, there: list[dict]) -> bool:
    """Whether a reading since the merge gives neither this label that waits nor the one that has its place."""
    from .codebooks import _read_since

    at = next((x for x in there if not x["waits"] and (x["source"] == "model") == (r["source"] == "model")), None)
    return bool(at and at["superseded_at"]) and _read_since(cx, framework, r["passage_id"], "model" if r["source"] == "model" else "both", choices.text(
        cx.execute("SELECT created_at FROM labels WHERE label_id=?", (r["label_id"],)).fetchone()[0]), one.when[r["under"]])


def _details_of(ws: Workspace, framework: str, r: dict, word: dict, places_: dict[str, onecode.Place]) -> dict | None:
    """The quote, place and reason of the choice a word rests on, where this copy has them and the label shows another choice."""
    at = places_.get(r["label_id"])
    return onecode.details(ws._conn(), framework, at.labels if at else [r], word.get("by", word["who"]), word["says"], word["of"]) if word["of"] else None


def _agreed_with(r: dict, word: dict, places_: dict[str, onecode.Place]) -> dict:
    """Where codes are one, a word that agrees with somebody's choice for one of them rests on that choice ("of", "by" whom): the label can show
    one for another code, with another quote."""
    if word["decision"] != "accept" or word["of"] or not (at := places_.get(r["label_id"])):
        return word
    its = [(e["at"], p) for p, c in at.choices.items() for came, e in choices.entries(c).items()
           if came == word.get("came", "") and e["v"] == word["says"] and e["at"] <= word["at"]]
    return {**word, "of": max(its)[0], "by": max(its)[1]} if its else word


def _as_said(r: dict, word: dict, read: set[str], details: Callable[[dict, dict], dict | None]) -> dict:
    """A label as the word that counts has it. The row's quote and reason are of the choice the row shows: another's word does
    not get them, but its own (`details`)."""
    changed = word["decision"] and word["says"] != [r["relevance"], r["direction"]] and r.get("created_at", "") > word["at"]
    r["relevance"], r["direction"] = word["says"]
    r["decision"], r["person_note"] = word["decision"], word["note"]
    r["said_by"], r["decided_by"] = word["who"], word["who"] if word["decision"] else None
    if word.get("came"):   # (the code merged into this one that it is a word on)
        r["came"] = word["came"]
    if "quote" in r and (word["of"] and word["of"] != r["created_at"] or changed):   # (`changed`: since it was agreed with)
        got = details(r, word) if not changed else None
        r.update({k: got[k] if got else None for k in ("quote", "start", "end", "reason")}, **({"page": got["page"]} if got else {}))
    if r["source"] not in ("person", "model"):
        r["provisional"] = r["passage_id"] not in read
    return r


def codes_fp(fw: frameworks.Framework) -> str:
    """0.16: a fingerprint of the words each code is matched by, so the Profile page can say when the codebook changed
    since its keyword pass."""
    return _h(*(f"{c.code}\x00{fw.code_text(c.code)}" for c in fw.sorted_codes()))


def passages_with_code(ws: Workspace, framework: str, code: str) -> set[str]:
    fw = frameworks.get(framework, ws)
    c = (fw.normalise(code) if fw else code) or code
    return {r["passage_id"] for r in effective(ws, framework, code=c)}  # one code's labels only (0.11.1)


def doc_profile(ws: Workspace, framework: str, doc_id: str) -> dict:
    """One document's codes, ranked by the number of passages and their share of the document, each with where it
    occurs (pages, or the position for documents without pages) and its labelled passages."""
    from .claimcheck import locate

    fw = frameworks.get(framework, ws)
    d = ws.query("SELECT doc_id, title, n_pages, n_chars FROM documents WHERE doc_id=?", (doc_id,))
    if not d:
        raise KeyError(doc_id)
    d = dict(d[0])
    n_body = int(ws.scalar("SELECT COUNT(*) FROM passages WHERE doc_id=? AND section='body'", (doc_id,)) or 0)
    labs, found, teller = mixed.told(ws, framework, [doc_id])
    labs += mixed.rejected_here(ws, framework, found, labs)
    teller.added(labs)
    own = {(r["passage_id"], r["code"]): r["label_id"] for r in labs if r["source"] == "person"}
    where = locate(ws, [(r["label_id"], r["passage_id"], r["start"]) for r in labs])
    by_code: dict[str, list] = defaultdict(list)
    for r in labs:
        by_code[r["code"]].append(r)
    codes = []
    for code, rs in by_code.items():
        counted = [r for r in rs if r.get("counts", True)]   # (a Mixed label rejected here is listed and does not count)
        passages = {r["passage_id"] for r in counted}
        items = []
        for r in sorted(rs, key=lambda r: (r["seq"], r["start"] or 0)):
            loc = where.get(r["label_id"]) or {}
            items.append({"label_id": r["label_id"], "passage_id": r["passage_id"], "page": r["page"],
                          "location": loc.get("location") or "", "position_pct": loc.get("position_pct"),
                          "source": r["source"], "provisional": bool(r.get("provisional")), "relevance": r["relevance"],
                          "direction": r["direction"], "confidence": r["confidence"], "quote": r["quote"],
                          "start": r["start"], "end": r["end"], "reason": reason_of(r) or None,
                          "matched": json.loads(r["matched_json"] or "[]"), "similarity": r["similarity"],
                          "model": r["model"], "decision": r.get("decision"), "note": r.get("person_note"),
                          "decided_by": teller.person(r["decided_by"]) if r.get("decided_by") else None,
                          "added_by": r.get("added_by"), "chosen_by": r.get("chosen_by"), "counts": r.get("counts", True),
                          "mixed": teller.voices(found[r["passage_id"], code], own.get((r["passage_id"], code)))
                          if (r["passage_id"], code) in found else None})
        codes.append({"code": code, "description": fw.codes[code].description if code in fw.codes else "",
                      "group": fw.codes[code].group if code in fw.codes else "",
                      "group_name": fw.codes[code].group_name if code in fw.codes else "",
                      "passages": len(passages), "share": round(len(passages) / n_body, 4) if n_body else 0,
                      "main": sum(1 for r in counted if r["relevance"] == "main"), "mixed": sum(1 for x in items if x["mixed"]),
                      "pages": sorted({r["page"] for r in rs if r["page"]}),
                      "positions": sorted({(where.get(r["label_id"]) or {}).get("position_pct") or 0 for r in rs}),
                      "items": items})
    codes.sort(key=lambda c: (-c["passages"], c["code"]))
    # a label task's id is its passage's ("label:<framework>:<doc_id>:<seq>", a tombstone "<doc_id>:r1-<seq>" after
    # a new reading): the document's tasks are a range of the ids' index, and only theirs are parsed (every label
    # task of the project was)
    head = f"label:{framework}:{doc_id}:"
    # (`+kind`, `+status`: not the index of kinds, which a project without statistics would choose)
    read = int(ws.scalar("SELECT COUNT(*) FROM tasks WHERE task_id >= ? AND task_id < ? AND +kind='label' AND "
                         "+status='done' AND json_extract(payload_json, '$.doc_id') = ?",
                         (head, head[:-1] + ";", doc_id)) or 0)
    return {"doc_id": doc_id, "title": d["title"], "framework": fw.name, "framework_title": fw.title,
            "code_label": fw.label, "directional": fw.directional, "n_pages": d["n_pages"], "passages": n_body,
            "read_by_model": read, "codes": codes, "mixed": len(found), "pass1": pass1_status(ws, framework)}


def grid(ws: Workspace, framework: str, doc_ids: list[str] | None = None, level: str = "code",
         labs: list[dict] | None = None) -> dict:
    """Documents × codes: in each cell the number of passages of the document with that code (`level` "group":
    codes added up by their group, the 17 goals for the SDG targets). 0.16: `labs`, the labels that count for these
    documents when already known (`effective(..., light=True)`), so the profile page works them out once. 0.19.0
    (N3): a working document has its own row, marked `"working": true`, after the corpus's, and is never added into a
    code's `passages` or `documents`."""
    fw = frameworks.get(framework, ws)
    if labs is None:
        labs = effective(ws, framework, doc_ids=doc_ids, light=True)
    titles = {r["doc_id"]: r["title"] or "" for r in ws.query("SELECT doc_id, title FROM documents")}
    from .docrole import working_docs

    working = working_docs(ws._conn())   # 0.19.0 (N3): their own rows, never in the codes' totals
    cells: dict[str, dict[str, set]] = defaultdict(lambda: defaultdict(set))
    for r in labs:
        key = r["code"]
        if level == "group" and key in fw.codes:
            key = fw.codes[key].group or key
        cells[r["doc_id"]][key].add(r["passage_id"])
    place: dict[str, int] = {}   # each code's place in the codebook's order (the first, as list.index found it)
    if level != "group":
        for i, c in enumerate(fw.sorted_codes()):
            place.setdefault(c.code, i)
    cols = sorted({k for row in cells.values() for k in row},
                  key=lambda k: frameworks._natural(k) if level == "group" else
                  (place[k] if k in fw.codes else 10 ** 6))
    # the corpus's documents first, most coded first; a working document's row after them (N3)
    docs = sorted(cells, key=lambda d: (d in working, -sum(len(v) for v in cells[d].values()), titles.get(d, "").lower()))
    corpus = [d for d in docs if d not in working]
    names = {}
    for c in cols:
        if level == "group":
            g = next((x for x in fw.codes.values() if x.group == c), None)
            names[c] = g.group_name if g else c
        else:
            names[c] = fw.codes[c].description if c in fw.codes else c
    totals = {c: sum(len(cells[d].get(c, ())) for d in corpus) for c in cols}
    return {"framework": fw.name, "framework_title": fw.title, "code_label": fw.label, "level": level,
            "codes": [{"code": c, "description": names[c], "passages": totals[c],
                       "documents": sum(1 for d in corpus if cells[d].get(c))} for c in cols],
            "documents": [{"doc_id": d, "title": titles.get(d, ""), "passages": len({p for v in cells[d].values() for p in v}),
                           **({"working": True} if d in working else {})} for d in docs],
            "cells": {d: {c: len(v) for c, v in row.items()} for d, row in cells.items()},
            "provisional": any(r.get("provisional") for r in labs), "labels": len(labs)}


def grid_table(g: dict) -> list[dict]:
    rows = []
    for d in g["documents"]:
        # 0.19.0 (N3): a working document's row says so, so a column's sum in a spreadsheet is not taken for the corpus's
        row = {"Document": (d["title"] or d["doc_id"]) + (" (your working document, not in the totals)"
                                                          if d.get("working") else "")}
        for c in g["codes"]:
            desc = " ".join((c.get("description") or "").split())
            head = f'{c["code"]} {desc[:40].rstrip()}{"…" if len(desc) > 40 else ""}'.strip()
            row[head] = g["cells"].get(d["doc_id"], {}).get(c["code"], "") or ""
        rows.append(row)
    return rows


def labels_table(ws: Workspace, framework: str, doc_ids: list[str] | None = None, counted: bool = True,
                 told: tuple | None = None) -> list[dict]:
    """Every label that counts, with its quote, its reason or matched words (F6), who labelled it and, where it is Mixed, what your
    colleagues chose, for the Excel download. `counted=False`: instead the Mixed labels that do not count in this copy, because
    you (or the latest colleague) rejected them. `told`: `mixed.told` of the same, for the two tables of one download."""
    from .claimcheck import locate

    fw = frameworks.get(framework, ws)
    labs, found, teller = told or mixed.told(ws, framework, doc_ids)
    if not counted:
        labs = mixed.rejected_here(ws, framework, found, labs)
    teller.added(labs)
    titles = {r["doc_id"]: r["title"] or "" for r in ws.query("SELECT doc_id, title FROM documents")}
    where = locate(ws, [(r["label_id"], r["passage_id"], r["start"]) for r in labs])
    src = {"keywords": "keywords (no model)", "meaning": "meaning (no model)",
           "both": "keywords and meaning agree (no model)", "model": "the AI"}
    out = []
    for r in sorted(labs, key=lambda r: (titles.get(r["doc_id"], ""), r["seq"], r["code"])):
        matched = json.loads(r["matched_json"] or "[]")
        by = r.get("chosen_by")
        yours = not r.get("decided_by") or teller.mine(r["decided_by"])
        whose = "" if yours else f" ({teller.person(r['decided_by'])['name']})"   # (a colleague's decision is not yours)
        out.append({"Document": titles.get(r["doc_id"], ""), "Where": (where.get(r["label_id"]) or {}).get("location", ""),
                    "Code": r["code"], "Code text": fw.codes[r["code"]].description if r["code"] in fw.codes else "",
                    "Relevance": mixed.RELEVANCE.get(r["relevance"] or "", "") if counted else "",
                    "Direction": mixed.DIRECTION.get(r["direction"] or "", "") if counted else "",
                    "Labelled by": (mixed.who_text(by) if by else src.get(r["source"], r["source"])) +
                    (" (provisional)" if r.get("provisional") else ""),
                    "Colleagues' choices": mixed.colleagues(teller.voices(found[r["passage_id"], r["code"]], r["label_id"]),
                                                            fw.directional) if (r["passage_id"], r["code"]) in found else "",
                    "Certainty": r["confidence"] if r["confidence"] is not None else "",
                    "Quote": r["quote"] or "", "Reason": reason_of(r),
                    "Matched words": ", ".join(matched), "Similarity": r["similarity"] or "",
                    "Your decision": (r.get("decision") or "") + (whose if r.get("decision") else ""),
                    "Your note": (r.get("person_note") or "") + (whose if r.get("person_note") else ""),
                    "AI model": r["model"] or "", "Prompt": r["prompt_version"] or ""})
    return out


def label_sheets(ws: Workspace, framework: str, doc_ids: list[str] | None = None) -> list[tuple[str, list[dict]]]:
    """The sheets of the labels in a download: those that count, and, when there are any, the Mixed ones that do not."""
    told = mixed.told(ws, framework, doc_ids)
    out = [("Labels", labels_table(ws, framework, doc_ids, told=told))]
    rest = labels_table(ws, framework, doc_ids, counted=False, told=told)
    return out + ([("Mixed, not counted here", rest)] if rest else [])


ADDED = "added by you"   # what stands as the reason of a person's label they gave none for


def reason_of(r: dict) -> str:
    """A label's reason, as it can be shown: a colleague's label without one does not say "added by you"."""
    by = r.get("added_by")
    return "" if r["reason"] == ADDED and by and not by["me"] else r["reason"] or ""


def set_label(ws: Workspace, label_id_: str, decision: str, relevance: str | None = None,
              direction: str | None = None, note: str | None = None, reviewer: str = "") -> None:
    """A person's verdict on a label: agree (accept), change its relevance or direction, or reject it."""
    if decision not in ("accept", "reject", "change", "clear"):
        raise ValueError("decision must be accept, change, reject or clear.")
    if relevance is not None and relevance not in RELEVANCE:
        raise ValueError(f"relevance must be one of {', '.join(RELEVANCE)}.")
    if direction is not None and direction not in DIRECTIONS:
        raise ValueError(f"direction must be one of {', '.join(DIRECTIONS)}.")
    with ws.connect() as cx:
        row = choices.label_row(cx, label_id_)
        if row is None:
            raise KeyError(label_id_)
        mine, one, also, about = me(), None, [], []   # (`also`: the labels that count with this one, `about`: the codes this is a word on)
        if row["source"] == "person":   # what is agreed with, changed or rejected is what it says here
            try:
                one = onecode.one_of(fw := frameworks.get(row["framework"], ws))
            except ValueError:
                pass
            also = onecode.beside(cx, one, row["framework"], row["passage_id"], row["code"]) if one else []
            if decision != "clear":
                row, came = _shown(ws, cx, one, row, also, mine)
                about = one.about(row["code"], came) if one else []
        elif decision != "clear":     # (of the AI's label of a code that others were merged into, or of one that waits there and counts)
            if one := _merged(ws, row):
                came, into = one.waits.get(row["code"], (row["merged_from"] or "", row["code"]))
                about, row = one.about(into, came), {**row, "code": into}
        if decision == "clear":  # 0.14: your own verdicts; a colleague's stay theirs (and yours stay taken back)
            from .people import forget_reviews

            is_mine, margs = mine_sql(mine)
            forget_reviews(cx, review_ids=[r[0] for x in (label_id_, *also) for r in cx.execute(
                f"SELECT review_id FROM reviews WHERE item_kind='label' AND item_id=? AND {is_mine}", (x, *margs))])
            _show_again(cx, row, one, mine)
            if row["source"] != "person" and (one := _merged(ws, row)):
                if beside := one.waits.get(row["code"]):    # (the merge can have taken the same decision along to the label there)
                    from .codebooks import _uncarry_decision

                    _uncarry_decision(cx, label_id(row["framework"], row["passage_id"], beside[1], row["source"]), beside[0])
                _place_free(cx, frameworks.get(row["framework"], ws), row["passage_id"])
            return
        if decision == "change" and row["source"] == "person":   # your own word on a person's label is a choice, not a review
            _choose(cx, row, relevance, direction, note, also, mine, said_beside(
                cx, fw, one, row["passage_id"], row["code"], also, group(cx, mine)) if one and row["code"] in one.merged else ())
            return
        corrected = json.dumps({k: v for k, v in (("relevance", relevance), ("direction", direction)) if v}) \
            if decision == "change" else None
        proposed = json.dumps({"code": row["code"], "relevance": row["relevance"], "direction": row["direction"],
                               "confidence": row["confidence"], "source": row["source"], "about": about})
        # (a word on a person's label is later than that label, whatever the two computers' clocks say)
        at = choices.later(next_word(cx, row["framework"], row["passage_id"], row["code"], group(cx, mine), also),
                           [row["created_at"]] if row["source"] == "person" else ())
        said = {"item_kind": "label", "item_id": label_id_, "field": "label", "decision": decision, "corrected": corrected,
                "person_id": mine}
        while cx.execute("SELECT 1 FROM sync_removed WHERE kind='review' AND key=?", (review_key({**said, "decided_at": at}),)).fetchone():
            at = choices.later(at, [at])   # (the same word taken back within this second: a colleague's copy would drop this one too)
        cx.execute("INSERT INTO reviews(item_kind, item_id, field, proposed, decision, corrected, reviewer, note, "
                   "decided_at, person_id) VALUES ('label', ?, 'label', ?, ?, ?, ?, ?, ?, ?)",
                   (label_id_, proposed, decision, corrected, reviewer, (note or "").strip()[:2000] or None, at, mine))
        _show_again(cx, row, one, mine)


def _merged(ws: Workspace, row: dict) -> onecode.One | None:
    """The codes that are one, where others were merged into the code of this label."""
    try:   # (asked at every decision on a label of the AI's: a codebook of the project without a merge is told by its file)
        with open(f"{ws.root}/frameworks/{row['framework']}.json", "rb") as f:
            if b'"merged_into_uid"' not in f.read():
                return None
    except OSError:
        pass
    try:
        one = onecode.one_of(frameworks.get(row["framework"], ws))
    except ValueError:
        return None
    return one if row["code"] in one.merged or row["code"] in one.waits else None


def _shown(ws: Workspace, cx, one: onecode.One | None, row: dict, also: list[str], mine: str) -> tuple[dict, str]:
    """A person's label as it shows here, with the labels that count with it (onecode.py: `also`), and the code of the choice it shows
    (as `choices.entries` names it). `mine`: `me()`."""
    fw, yours = row["framework"], group(cx, mine)
    at = onecode.gather(cx, one, fw, where=" AND l.passage_id=?", args=[row["passage_id"]]).get(row["label_id"]) if one and also else None
    cs = at.choices if at else choices.with_row(choices.read(cx, fw, row["label_id"]), row, mine, choices.taken_from(cx, mine)(row))
    row = {**row, **at.row} if at else row
    came = cs[p].get("from", "") if (p := choices.of_row(cs, row, yours)) is not None else ""
    rows = [row, *(r for s in ("model", "both") if (r := choices.label_row(cx, label_id(fw, row["passage_id"], row["code"], s))))]
    reviews = _reviews(ws, [*(r["label_id"] for r in rows), *also], mine)
    if at and at.reviews:
        reviews[row["label_id"]] = at.reviews
    if not reviews:   # (nobody reviewed it: it is what the row shows)
        return row, came
    which, word = _verdicts(ws, fw, rows, reviews, None, one, {row["label_id"]: at} if at else None, mine).get(
        (row["passage_id"], row["code"]), (None, None))
    if which == "person":
        return {**row, "relevance": word["says"][0], "direction": word["says"][1]}, word.get("came", "")
    if which is None and (said := reviews.get(row["label_id"])) and said[-1]["decision"] == "change":   # (nobody chose it by name)
        row = {**row, **{k: v for k, v in (said[-1]["corrected"] or {}).items() if k in ("relevance", "direction") and v}}
    return row, came


def _show_again(cx, row: dict, one: onecode.One | None = None, mine: str = "") -> None:
    """After a decision on a person's label: a choice taken back gives the row back to one that stands, with its quote, place and
    note, and one that stands again has it back."""
    if row["source"] != "person" or not (had := choices.read(cx, row["framework"], row["label_id"])):
        return
    mine, row = mine or me(), choices.label_row(cx, row["label_id"])
    cs = choices.with_row(had, row, mine, choices.taken_from(cx, mine)(row))
    said = onecode.reviews_of(cx, row["label_id"], mine, one.keys(row["code"]) if one else None)
    choices.write(cx, row["framework"], row["label_id"], had, cs)
    choices.put_row(cx, row, cs, choices.showing(cs, said, group(cx, mine), grouped(cx)), [row])


def next_word(cx, framework: str, passage_id: str, code: str, yours: set[str] | None = None, also: Iterable[str] = ()) -> str:
    """The time of a word this person says now on a code of a passage: later than their last word on it, on any of its labels
    (also within one second), so that of one person's words the latest is always known. `yours`: this person's ids, when known.
    `also`: more people's labels that count for the code (`onecode.beside`)."""
    yours = yours or group(cx, me())
    # what they said under the code's earlier name, which waits for their answer, is an earlier word on it too
    also = [*also, *(r[0] for r in cx.execute(
        "SELECT l.label_id FROM labels l CROSS JOIN meta m ON m.key=? WHERE l.framework=? AND l.passage_id=? AND l.source='person' AND l.code<>? "
        "AND json_extract(m.value, '$.labels.\"' || l.label_id || '\"') IS NOT NULL", (f"codebook_offers:{framework}", framework, passage_id, code)))]
    lids = {s: label_id(framework, passage_id, code, s) for s in ("person", "model", "both")}
    said = [r[1] for r in cx.execute("SELECT person_id, decided_at FROM reviews WHERE item_kind='label' AND item_id IN "
                                     "(SELECT value FROM json_each(?))", (json.dumps([*lids.values(), *also]),)) if not r[0] or r[0] in yours]
    for x in (lids["person"], *also):
        for p, c in choices.read(cx, framework, x).items():
            if p in yours:
                said += choices.times(c)
    return choices.later(now(), said)


def said_beside(cx, fw: frameworks.Framework | None, one: onecode.One | None, passage_id: str, code: str, also: Iterable[str], yours: set[str]) -> set[str]:
    """When this person said what they said on the labels that count with the one they choose now (`onecode.beside`): it stands for that as well."""
    if not one or code not in one.merged:
        return set()
    from .codebooks import OFFER, _events, _json_of

    framework = fw.name
    if asked := (_json_of(cx, f"{OFFER}:{framework}") or {}).get("labels"):     # (theirs that wait for their answer under the code's earlier name too)
        ids = {e["id"] for e in _events(fw.meta or {}) if e.get("uid") in one.keys(code)}
        also = [*also, *(r[0] for r in cx.execute("SELECT label_id FROM labels WHERE framework=? AND passage_id=? AND source='person'",
                                                  (framework, passage_id)) if asked.get(r[0]) in ids)]
    out = {t for x in also for p, c in choices.read(cx, framework, x).items() if p in yours for t in choices.times(c)}
    for x in also:      # (one without a name is theirs too)
        row = choices.label_row(cx, x)
        out |= {choices.text(row["created_at"]) for _ in (1,) if row}
    return out | {choices.text(r[0]) for x in also for r in cx.execute("SELECT decided_at FROM reviews WHERE item_kind='label' AND item_id=? AND "
                                                                    "decision<>'reject' AND person_id IN (SELECT value FROM json_each(?))",
                                                                    (x, json.dumps(sorted(yours))))}


def _choose(cx, row: dict, relevance: str | None, direction: str | None, note: str | None,
            also: Iterable[str], mine: str, over: Iterable[str]) -> None:
    """This person's own choice for a person's label (`row`: as it shows, `_shown`), whoever's it is: what it says to them, with what
    they changed. Its quote and place stay; a colleague's note does not. `also`: the labels that count with it; `over`: `said_beside`."""
    lid, yours = row["label_id"], group(cx, mine)
    v = [relevance or row["relevance"], direction or row["direction"]]
    at = choices.later(next_word(cx, row["framework"], row["passage_id"], row["code"], yours, also), [row["created_at"]])
    theirs = any(e["at"] == row["created_at"] and p and p not in yours for x in (lid, *also)
                 for p, c in choices.read(cx, row["framework"], x).items() for e in choices.entries(c).values())
    cs = choices.choose(cx, row["framework"], lid, mine, v, at, over)
    marks = choices.mark(cs)
    reason = (note or "").strip()[:200] or (ADDED if theirs else "")   # (a colleague's note is not yours)
    cx.execute(f"UPDATE labels SET relevance=?, direction=?, created_at=?, merged_from=?, {', '.join(d + '=?' for d in choices.DETAILS)} "
               "WHERE label_id=?", (*v, at, marks, *(reason or row[d] if d == "reason" else row[d] for d in choices.DETAILS), lid))


def add_label(ws: Workspace, framework: str, passage_id: str, code: str, quote: str | None = None,
              relevance: str = "main", direction: str = "not_stated", note: str | None = None,
              start: int | None = None) -> str:
    """A label of a person's own (it always counts). `start`: where in the document the quote was selected (hunt
    phase 1): words that stand twice in the passage are labelled where they were selected, as notes are; without it
    (other callers, an older page) the quote's first place in the passage, as before."""
    from .notes import find as find_near
    from .textutil import find_selection

    fw = frameworks.get(framework, ws)
    c = fw.normalise(code)
    if not c:
        raise ValueError(f"Unknown {fw.label} {code!r} in {fw.title}.")
    p = ws.query("SELECT * FROM passages WHERE passage_id=?", (passage_id,))
    if not p:
        raise KeyError(passage_id)
    p = p[0]
    if p["section"] != "body":   # bug hunt, phase 2 (SUSPECT-C3): text left out, a reference list or unreadable text is not read
        raise ValueError("This text is left out of what is read: restore it to code it.")
    q = s = e = None
    if quote:
        try:
            near = int(start) - p["start"] if start is not None else None
        except (TypeError, ValueError):
            near = None
        hit = find_near(p["text"], quote, near, selected=True) if near is not None and 0 <= near <= len(p["text"]) else None
        hit = hit or find_selection(p["text"], quote)  # 0.14.3: a selection cutting a word is widened to whole words
        if not hit:
            raise ValueError("The quote must be text from this passage.")
        q, s, e = p["text"][hit[0]:hit[1]], p["start"] + hit[0], p["start"] + hit[1]
    lid = label_id(fw.name, passage_id, c, "person")
    with ws.connect() as cx:
        # made again (another relevance, direction or quote), it is later than the row it replaces also within one second,
        # and than this person's last word: a colleague's copy takes the later one (choices.py)
        old = cx.execute("SELECT created_at FROM labels WHERE label_id=?", (lid,)).fetchone()
        also = onecode.beside(cx, one := onecode.one_of(fw), fw.name, passage_id, c)
        at = choices.later(next_word(cx, fw.name, passage_id, c, also=also), old or ())
        v = [relevance, direction if fw.directional else "not_stated"]
        cs = choices.choose(cx, fw.name, lid, me(), v, at, said_beside(cx, fw, one, passage_id, c, also, group(cx, me())))
        cx.execute(_INSERT_LABEL,
                   (lid, passage_id, p["doc_id"], fw.name, c, *v, 1.0, q, s, e, p["page"], "person", None, None,
                    (note or "").strip()[:200] or ADDED, None, None, None, None, at, __version__))
        marks = choices.mark(cs)
        if marks:   # (a colleague's choice for a code merged into this one: undoing the merge gives it back)
            cx.execute("UPDATE labels SET merged_from=? WHERE label_id=?", (marks, lid))
    return lid


def calibration(ws: Workspace, framework: str | None = None) -> dict:
    """How often a person agreed with the model's labels, by the model's certainty (as for hypothesis grades)."""
    from .claimcheck import CALIBRATION_BINS

    dec = _decisions(ws)
    rows = []
    sql = "SELECT label_id, confidence FROM labels WHERE source='model'" + (" AND framework=?" if framework else "")
    for r in ws.query(sql, (framework,) if framework else ()):
        d = dec.get(r["label_id"])
        if d and d["decision"] in ("accept", "reject", "change") and r["confidence"] is not None:
            rows.append((float(r["confidence"]), d["decision"] != "reject"))
    edges = list(CALIBRATION_BINS) + [1.0000001]
    bins = [{"from": a, "to": min(1.0, b), "judged": 0, "agreed": 0, "rate": None} for a, b in zip(edges, edges[1:])]
    for c, ok in rows:
        for b, hi in zip(bins, edges[1:]):
            if b["from"] <= c < hi:
                b["judged"] += 1
                b["agreed"] += ok
                break
    for b in bins:
        b["rate"] = round(b["agreed"] / b["judged"], 3) if b["judged"] else None
    return {"bins": bins, "total": len(rows), "agreed": sum(ok for _c, ok in rows)}


# ---------------------------------------------------------------------------------------------
# reproducibility: label a sample again and compare (nothing is stored)
# ---------------------------------------------------------------------------------------------
def compare_sample(ws: Workspace, framework: str, backend, model: str, n: int = 50, seed: int = 0,
                   progress: Callable | None = None, should_stop: Callable[[], bool] | None = None) -> dict:
    """Label a sample of passages the model already labelled again with this model and these settings, without
    storing anything, and report the agreement with the earlier labels: kappa on "code present" over the candidate
    codes of each passage, and the share of passages with exactly the same codes.

    With Claude Code (0.8.1) the sample waits in the queue of a scratch copy of the project, on `model`, and the
    copy is removed afterwards (taskqueue.answer_on_copy): the project itself is not touched either way."""
    import random

    from . import prompts
    from .tasks import parse_json

    rows = ws.query("SELECT * FROM tasks WHERE kind='label' AND status='done' AND substr(task_id, 1, ?) = ? "
                    "ORDER BY task_id", (len(f"label:{framework}:"), f"label:{framework}:"))
    from . import access

    if getattr(backend, "name", "") not in providers.AGENT_ROUTES:  # by queue, answer_on_copy leaves restricted ones out
        rows = [r for r in rows if access.may_read(ws, json.loads(r["payload_json"]), backend)]
    rng = random.Random(seed)
    sample = rng.sample(list(rows), min(n, len(rows)))
    if not sample:
        raise ValueError("No passage has model labels yet: there is nothing to compare with.")
    fw = frameworks.get(framework, ws)
    pairs = []
    same = 0
    compared = 0
    errors = 0
    queued = None
    if getattr(backend, "name", "") in providers.AGENT_ROUTES:
        from .taskqueue import answer_on_copy

        queued, _secs = answer_on_copy(ws, [(t["task_id"], "label", json.loads(t["payload_json"]), model)
                                            for t in sample], backend, f"compare labels {model}",
                                       should_stop=should_stop)
    for i, t in enumerate(sample, 1):
        if should_stop and should_stop():
            break
        if progress:
            progress(i, len(sample))
        payload = json.loads(t["payload_json"])
        before = {r["code"] for r in ws.query("SELECT code FROM labels WHERE task_id=? AND source='model'",
                                              (t["task_id"],))}
        try:
            if queued is not None:
                raw = queued.get(t["task_id"])
                if raw is None:
                    raise ValueError("not answered")
            else:
                access.sending(ws, payload, backend, "label (compare labels)", t["task_id"])
                raw = backend.complete("label", prompts.system_prompt("label"),
                                       prompts.user_prompt("label", payload), model, payload)
            obj = parse_json(raw)
        except Exception:
            errors += 1
            continue
        now_codes = set()
        for lb in obj.get("labels") or []:
            c = fw.normalise(lb.get("code")) if isinstance(lb, dict) else None
            if c:
                now_codes.add(c)
        universe = {c["code"] for c in payload.get("candidates", [])} | before | now_codes
        for c in universe:
            pairs.append((c in before, c in now_codes))
        same += before == now_codes
        compared += 1
    from .analysis import _prf

    tp = sum(a and b for a, b in pairs)
    fp = sum((not a) and b for a, b in pairs)
    fn = sum(a and not b for a, b in pairs)
    tn = len(pairs) - tp - fp - fn
    return {"framework": framework, "model": model, "compared": compared, "errors": errors,
            "kappa": _prf(tp, fp, fn, tn)["kappa"] if pairs else None,
            "same_codes": round(same / compared, 3) if compared else None}


def recall_at_candidates(ws: Workspace, framework: str, gold: dict[str, set[str]]) -> dict:
    """How often pass 1 has a person's codes among its candidates (this recall bounds the model pass)."""
    hit = total = 0
    per_passage = 0
    for pid, codes in gold.items():
        cands = {c["code"] for c in candidates_of(ws, framework, pid)}
        total += len(codes)
        hit += len(codes & cands)
        per_passage += bool(codes) and codes <= cands
    return {"codes": total, "found": hit, "recall": round(hit / total, 3) if total else None,
            "passages_all_found": round(per_passage / len(gold), 3) if gold else None}


def stats(ws: Workspace, framework: str, labs: list[dict] | None = None) -> dict:
    """How many labels count, in how many documents and passages, by where they come from. 0.16: `labs`, the labels
    that count in the whole project when already known (see `grid`)."""
    if labs is None:
        labs = effective(ws, framework, light=True)
    from .docrole import working_docs

    working = working_docs(ws._conn())   # 0.19.0 (N3): a working document's codes are never the corpus's
    if working:
        labs = [r for r in labs if r["doc_id"] not in working]
    return {"labels": len(labs), "documents": len({r["doc_id"] for r in labs}),
            "passages": len({r["passage_id"] for r in labs}),
            "by_source": dict(Counter(r["source"] for r in labs)), "pass1": pass1_status(ws, framework)}
