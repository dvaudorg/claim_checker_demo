"""The research log (0.16, roadmap F4): a dated record of what was decided in a project.

The app writes an entry by itself when something is decided: documents added or removed, who may read a document
with AI, a document read again with the new reader, a hypothesis checked or a check removed, themes found, removed,
renamed or merged, a codebook made, changed, moved or removed, a note used as evidence, an earlier version restored,
a colleague's work brought in. A person adds entries of their own (field notes, decisions, reasons), and can say *why*
next to any entry of theirs. It is a record for reflexivity in qualitative work and an audit trail: the app's entries
cannot be removed, only a person's own entries can.

Each entry names who made it (people.py), and what it is about (`subject_kind`, `subject_id`, `title` as it was then,
so the entry still reads well once the thing is gone). An entry about a change keeps the state before it
(`version_id`, history.py): *Compare* and *Restore* start from the log.

Entries travel with the project: a colleague's entries come in when their work is brought in (sync.py), yours stay
as you wrote them, and an entry you removed does not come back.
"""
from __future__ import annotations

import json
import re
import sqlite3
import uuid
from typing import Any

from . import __version__
from .store import Workspace, now

# what an entry is about, in groups for the page's filter: {kind: group}
GROUPS = {
    "entry": "entries",
    "documents-added": "documents", "document-removed": "documents", "ai-access": "documents", "reread": "documents",
    "check-added": "checks", "check-removed": "checks", "evidence-added": "checks", "verdict-moved": "checks",
    "check-setting": "checks",  # 0.19.0 (K3): non-scientific documents counted in one check, or not
    "document-suggestion": "documents",  # 0.19.0 (K3): a suggestion from the bibliography declined
    "themes-found": "themes", "themes-removed": "themes", "theme-removed": "themes", "theme-restored": "themes",
    "theme-renamed": "themes", "theme-merged": "themes", "theme-separated": "themes",
    "codebook-added": "codebooks", "codebook-changed": "codebooks", "codebook-removed": "codebooks",
    "codebook-moved": "codebooks", "codebook-copied": "codebooks",
    "codebook-drafted": "codebooks",  # 0.18.4 (K2 part 2): the AI drafted a theory document's concepts
    "glossary-words": "themes",
    "restored": "history",
    "sync": "together",
    "shared": "together", "unshared": "together",  # 0.18 (sharing.py)
    # 0.18 L2 (ownership.py): a change proposed to the owner, the owner's word on it, and who the owner is
    "proposal": "together", "proposal-accepted": "together", "proposal-declined": "together",
    "proposal-taken-back": "together", "owner": "together",
}
# A person's entry (kind "entry") is in "entries" when you wrote it and in "colleagues" when a colleague did (their
# entries come in with their work, sync.py): GROUPS names the kind's group as written; _view and entries() split it.
OWN, COLLEAGUES = "entries", "colleagues"
GROUP_NAMES = {OWN: "Your own entries", COLLEAGUES: "Your colleagues’ entries", "documents": "Documents",
               "checks": "Checks", "themes": "Themes", "codebooks": "Codebooks", "history": "Restored versions",
               "together": "Work together"}
# the downloads go to other people, for whom "Your own" is wrong: a person's entry is an "Entry" there, and the Who
# column says whose
FILE_GROUP_NAMES = {**GROUP_NAMES, OWN: "Entry", COLLEAGUES: "Entry"}
MAX_TEXT = 10000
MAX_WHY = 2000
_ID = re.compile(r"e[0-9a-f]{16}")


def _new_id() -> str:
    return "e" + uuid.uuid4().hex[:16]


def _me() -> str:
    from .people import me

    return me()


class Doc:
    """hunt phase 2 (F5): a document named in an entry's words (`text`): by its id, and `n`, how long its title may be
    in the sentence (`quoted`). `title` is the title to use when this copy holds no such document."""
    __slots__ = ("doc_id", "n", "title")

    def __init__(self, doc_id: str, n: int = 120, title: str | None = None):
        self.doc_id, self.n, self.title = doc_id, n, title


class Said:
    """An entry's words as parts: text, and `Doc`s (`text`). `record` writes the words with the title each document
    has outside the copy of whoever renamed it (`sharing.shared_titles`) and marks where each one stands (`doc_refs`)."""
    __slots__ = ("parts",)

    def __init__(self, parts: tuple):
        self.parts = parts


def text(*parts: "str | Doc") -> Said:
    """The words of an entry that names documents: `text("Removed the document ", Doc(doc_id), ".")`."""
    return Said(parts)


def _said(cx: sqlite3.Connection, said: Said) -> tuple[str, list[list], dict[str, str | None]]:
    from .sharing import shared_titles

    out = shared_titles(cx, {p.doc_id for p in said.parts if isinstance(p, Doc)})
    words, refs, at = [], [], 0
    for p in said.parts:
        if isinstance(p, Doc):
            q = quoted(out.get(p.doc_id) or p.title, p.n)
            refs.append([at, at + len(q), p.doc_id, p.n])
            p = q
        words.append(p)
        at += len(p)
    return "".join(words), refs, out


def record(cx: sqlite3.Connection, kind: str, text: "str | Said", subject_kind: str | None = None,
           subject_id: str | None = None, title: str | None = None, data: Any = None, version_id: str | None = None,
           why: str | None = None, person_id: str | None = None, at: str | None = None) -> str:
    """Write an entry in the transaction `cx` (it is part of the change it records: undone with it). Returns its id.

    hunt phase 2 (F5): an app's entry names a document by the title it has outside the copy of a person who renamed it
    (`sharing.shared_title`), so what is stored holds no title a person gave; `doc_refs` marks each span of the words
    that names a document, and what is shown fills in this copy's title (`_fill`). The entries a person writes
    (kind "entry") and those about this copy only (`sharing.LOCAL_LOG_KINDS`) are stored as they are."""
    from .sharing import LOCAL_LOG_KINDS, shared_titles

    eid = _new_id()
    refs = None
    if isinstance(text, Said):
        text, refs, out = _said(cx, text)
    else:
        out = {}
    if kind != "entry" and kind not in LOCAL_LOG_KINDS:
        if subject_kind == "document" and isinstance(subject_id, str):
            out = out if subject_id in out else {**out, **shared_titles(cx, {subject_id})}
            title = out.get(subject_id) or title
            refs = refs or []
        data = _data_titles(cx, data)
    text = (text or "")[:MAX_TEXT]
    refs = None if refs is None else [r for r in refs if r[1] <= len(text)]
    cx.execute("INSERT INTO research_log(entry_id, at, person_id, kind, subject_kind, subject_id, title, text, why, "
               "version_id, data_json, app_version, doc_refs) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
               (eid, at or now(), person_id or _me(), kind, subject_kind, subject_id, (title or None) and title[:300],
                text, ((why or "").strip()[:MAX_WHY] or None), version_id,
                json.dumps(data, ensure_ascii=False) if data is not None else None, __version__,
                None if refs is None else json.dumps(refs)))
    return eid


def _data_titles(cx: sqlite3.Connection, data: Any) -> Any:
    """An entry's data with the shared title in each of its `documents` (`{"doc_id", "title"}`)."""
    docs = data.get("documents") if isinstance(data, dict) else None
    if not isinstance(docs, list):
        return data
    from .sharing import shared_titles

    out = shared_titles(cx, {d["doc_id"] for d in docs if isinstance(d, dict) and isinstance(d.get("doc_id"), str)})
    return {**data, "documents": [dict(d, title=out[d["doc_id"]]) if isinstance(d, dict) and d.get("doc_id") in out
                                  and "title" in d else d for d in docs]}


def _fill(d: dict, titles: dict[str, str | None]) -> None:
    """hunt phase 2 (F5): in the entry `d` (a row), each span `doc_refs` marks that is still a quoted string takes the
    title the document has in this copy (`titles`), and so does the subject's title. A span that is not one (out of
    range, not around a quoted string, overlapping, not of the right kind) is ignored; a document this copy does not
    hold keeps the title stored."""
    raw = d.pop("doc_refs", None)
    if raw is None:
        return
    words = d.get("text") or ""
    try:
        refs = json.loads(raw)
    except (TypeError, ValueError):
        refs = []
    ok = []
    for r in refs if isinstance(refs, list) else []:
        if (isinstance(r, list) and len(r) == 4 and all(isinstance(x, int) and not isinstance(x, bool) for x in
                                                         (r[0], r[1], r[3])) and isinstance(r[2], str)
                and 0 <= r[0] < r[1] <= len(words) and words[r[0]] == "“" and words[r[1] - 1] == "”"
                and 0 < r[3] <= MAX_TEXT):
            ok.append(r)
    stop = len(words) + 1
    for start, end, doc, n in sorted(ok, reverse=True):
        if end > stop or not titles.get(doc):
            continue
        words = words[:start] + quoted(titles[doc], n) + words[end:]
        stop = start
    d["text"] = words
    sid = d.get("subject_id")
    if d.get("subject_kind") == "document" and sid in titles and titles[sid]:
        d["title"] = titles[sid]


def access_words(level: str | None, many: bool = False) -> str:
    """Who may read documents with AI, in the words of a log entry."""
    it = "them" if many else "it"
    return {"cloud": f"Claude may read {it}", "local": f"only a local AI may read {it}",
            "none": f"no AI may read {it}"}.get(level or "", str(level))


def day(at: str | None) -> str:
    """A date in an entry's words: "9 Nov 2026"."""
    try:
        import datetime as _dt

        d = _dt.date.fromisoformat((at or "")[:10])
        return f"{d.day} {d.strftime('%b')} {d.year}"
    except ValueError:
        return (at or "")[:10]


def quoted(s: str | None, n: int = 120) -> str:
    """A title or a hypothesis in an entry's sentence: in quotes, cut short, without its own full stop (the sentence
    has one)."""
    s = " ".join((s or "").split())
    if s.endswith(".") and not s.endswith(".."):
        s = s[:-1]
    return f"“{s[:n - 1] + '…' if len(s) > n else s}”"


# ---------------------------------------------------------------------------------------------
# a person's own entries, and their reasons
# ---------------------------------------------------------------------------------------------
def add(ws: Workspace, text: str, subject_kind: str | None = None, subject_id: str | None = None,
        title: str | None = None) -> dict:
    """A person's own entry (a field note, a decision, a reason)."""
    text = (text or "").strip()
    if not text:
        raise ValueError("Write the entry first.")
    if len(text) > MAX_TEXT:
        raise ValueError(f"Keep an entry under {MAX_TEXT:,} characters.")
    with ws.connect() as cx:
        eid = record(cx, "entry", text, subject_kind, subject_id, title)
    return entry(ws, eid)


def _own(cx: sqlite3.Connection, entry_id: str) -> sqlite3.Row:
    row = cx.execute("SELECT * FROM research_log WHERE entry_id=?", (entry_id,)).fetchone()
    if row is None:
        raise KeyError(entry_id)
    if row["person_id"] != _me():
        from .sharing import _partner

        if row["person_id"] is None or row["person_id"] != _partner(cx, _me()):  # (your other account's: yours too)
            raise PermissionError("This entry is a colleague's: only they can change it.")
    return row


def update(ws: Workspace, entry_id: str, text: str | None = None, why: str | None = None) -> dict:
    """Change your own entry's words (`text`), or say why next to any entry of yours (`why`; "" takes it away)."""
    with ws.connect() as cx:
        row = _own(cx, entry_id)
        sets, args = [], []
        if text is not None:
            if row["kind"] != "entry":
                raise ValueError("The app's own entries keep their words; say why beside them instead.")
            t = text.strip()
            if not t:
                raise ValueError("An entry cannot be empty: remove it instead.")
            sets.append("text=?")
            args.append(t[:MAX_TEXT])
        if why is not None:
            sets.append("why=?")
            args.append(why.strip()[:MAX_WHY] or None)
        if sets:
            cx.execute(f"UPDATE research_log SET {', '.join(sets)}, edited_at=? WHERE entry_id=?",
                       (*args, now(), entry_id))
    return entry(ws, entry_id)


def remove(ws: Workspace, entry_id: str) -> None:
    """Remove one of your own entries. The app's entries stay: they are the record of what happened."""
    with ws.connect() as cx:
        row = _own(cx, entry_id)
        if row["kind"] != "entry":
            raise ValueError("The app's own entries are the record of what happened and cannot be removed.")
        cx.execute("DELETE FROM research_log WHERE entry_id=?", (entry_id,))
        # not brought back by a colleague's copy of the project (sync.py)
        cx.execute("INSERT OR REPLACE INTO sync_removed(kind, key, title, at, person_id) VALUES ('log', ?, ?, ?, ?)",
                   (entry_id, (row["text"] or "")[:80], now(), row["person_id"]))


# ---------------------------------------------------------------------------------------------
# reading the log
# ---------------------------------------------------------------------------------------------
def _titles_here(ws: Workspace, rows) -> dict[str, str | None]:
    """{doc_id: the title in this copy} of the documents, read once for a page of entries that have spans. A document
    removed from this copy keeps the last title its person gave it, from their notes of the renames (`document-title`):
    the entries about it read as they did. Only this person's own notes count (a colleague's, merged by a version that
    sent them, gives nothing: a note without a person is taken for this person's, as `bundle` takes it)."""
    if not any(r["doc_refs"] for r in rows):
        return {}
    out: dict[str, str | None] = {}
    for sid, raw in ws.query("SELECT subject_id, data_json FROM research_log WHERE kind='document-title' AND "
                             "subject_kind='document' AND (person_id IS NULL OR person_id=?) ORDER BY at, rowid",
                             (_me(),)):
        try:
            d = json.loads(raw) if raw else {}
        except ValueError:
            continue
        if isinstance(d, dict) and d.get("named") and isinstance(d.get("title"), str) and d["title"]:
            out[sid] = d["title"]
        else:
            out.pop(sid, None)  # (given back: the title it has is the one it had)
    out.update({r[0]: r[1] for r in ws.query("SELECT doc_id, title FROM documents")})
    return out


def _view(r: sqlite3.Row | dict, names: dict[str, str], me: str, versions: set[str], also: str | None = None,
          titles: dict[str, str | None] | None = None) -> dict:
    d = dict(r)
    if "doc_refs" in d:
        _fill(d, titles or {})
    data = d.pop("data_json", None)
    d["data"] = json.loads(data) if data else None
    d["mine"] = d["person_id"] == me or (also is not None and d["person_id"] == also)  # (also: your other account's)
    d["group"] = _group(d["kind"], d["mine"])
    d["who"] = names.get(d["person_id"] or "", "a colleague")
    d["can_edit"] = d["mine"] and d["kind"] == "entry"
    d["can_why"] = d["mine"]
    d["has_version"] = bool(d.get("version_id")) and d["version_id"] in versions
    return d


def _group(kind: str, mine: bool) -> str:
    g = GROUPS.get(kind, "other")
    return COLLEAGUES if g == OWN and not mine else g


def _versions_present(ws: Workspace, ids: list[str]) -> set[str]:
    from . import history

    return history.present(ws, ids)


def entry(ws: Workspace, entry_id: str) -> dict:
    from .people import names

    rows = ws.query("SELECT * FROM research_log WHERE entry_id=?", (entry_id,))
    if not rows:
        raise KeyError(entry_id)
    from .sharing import _partner

    return _view(rows[0], names(ws), _me(), _versions_present(ws, [rows[0]["version_id"] or ""]),
                 _partner(ws._conn(), _me()), _titles_here(ws, rows))


def entries(ws: Workspace, group: str | None = None, q: str | None = None, subject_kind: str | None = None,
            subject_id: str | None = None, offset: int = 0, limit: int | None = 200, oldest_first: bool = False) -> dict:
    """The log, newest first: {entries, total, groups: {group: count}}. `group` keeps one group ("entries": the
    entries you wrote, "colleagues": those your colleagues wrote, "documents", ...), `q` entries whose words, title or
    reason contain it, `subject_*` those about one thing. `limit` None: every entry (the downloads; a page asks for at
    most 2,000 at a time)."""
    from .people import names

    me = _me()
    where, args = [], []
    if group:
        kinds = [k for k, g in GROUPS.items() if g == (OWN if group == COLLEAGUES else group)]
        if not kinds:
            raise ValueError(f"Unknown group {group!r}.")
        where.append(f"kind IN ({','.join('?' * len(kinds))})")
        args += kinds
        if group == OWN:
            where.append("person_id=?")
            args.append(me)
        elif group == COLLEAGUES:
            where.append("(person_id IS NULL OR person_id<>?)")
            args.append(me)
    if subject_kind:
        where.append("subject_kind=?")
        args.append(subject_kind)
    if subject_id:
        where.append("subject_id=?")
        args.append(subject_id)
    sql_where = ("WHERE " + " AND ".join(where)) if where else ""
    order = "ASC" if oldest_first else "DESC"
    first = max(0, int(offset))
    most = None if limit is None else max(1, min(int(limit), 2000))
    if q and q.strip():
        # the words are looked for here, not by the database: its lower() and LIKE know the letters a to z only,
        # so "Életminőség" was not found by "életminőség"
        word = q.strip().casefold()
        # (hunt phase 2, F5: in the words as shown, with this copy's titles of the documents they name)
        rows = ws.query(f"SELECT * FROM research_log {sql_where} ORDER BY at {order}, rowid {order}", args)
        here = _titles_here(ws, rows)

        def shown(r) -> dict:
            d = dict(r)
            _fill(d, here)
            return d

        rows = [r for r in rows if any(word in (shown(r)[c] or "").casefold() for c in ("text", "title", "why"))]
        total = len(rows)
        rows = rows[first:] if most is None else rows[first:first + most]
    else:
        total = int(ws.scalar(f"SELECT COUNT(*) FROM research_log {sql_where}", args) or 0)
        rows = ws.query(f"SELECT * FROM research_log {sql_where} ORDER BY at {order}, rowid {order} LIMIT ? OFFSET ?",
                        (*args, -1 if most is None else most, first))
    counts: dict[str, int] = {}
    for kind, mine, n in ws.query("SELECT kind, COALESCE(person_id=?, 0), COUNT(*) FROM research_log "
                                  "GROUP BY kind, COALESCE(person_id=?, 0)", (me, me)):
        g = _group(kind, bool(mine))
        counts[g] = counts.get(g, 0) + n
    versions = _versions_present(ws, [r["version_id"] for r in rows if r["version_id"]])
    nm = names(ws)
    from .sharing import _partner

    also = _partner(ws._conn(), me)
    titles = _titles_here(ws, rows)
    return {"entries": [_view(r, nm, me, versions, also, titles) for r in rows], "total": total, "groups": counts,
            "group_names": GROUP_NAMES}


def table(ws: Workspace) -> list[dict]:
    """Every entry, oldest first, as rows for a spreadsheet."""
    out = []
    for e in entries(ws, limit=None, oldest_first=True)["entries"]:  # every entry: 2,000 was all a download held
        out.append({"When (UTC)": e["at"], "Who": e["who"], "What": FILE_GROUP_NAMES.get(e["group"], e["group"]),
                    "Entry": e["text"], "About": e["title"] or "", "Why": e["why"] or "",
                    "ENLENS version": e.get("app_version") or ""})
    return out


def markdown(ws: Workspace, project: str) -> str:
    """The log as a Markdown file, oldest first, a heading per day: for a thesis appendix or an audit."""
    lines = [f"# Research log: {project}", "", f"Written by ENLENS {__version__} on {now()[:10]}. Times are UTC.", ""]
    day = None
    for e in entries(ws, limit=None, oldest_first=True)["entries"]:
        d = (e["at"] or "")[:10]
        if d != day:
            day = d
            lines += [f"## {d}", ""]
        who = "" if e["mine"] else f" ({e['who']})"
        text = " ".join(e["text"].split()) if e["kind"] != "entry" else e["text"].strip().replace("\n", "\n  ")
        lines.append(f"- **{(e['at'] or '')[11:16]}**{who} {text}")
        if e["why"]:
            lines.append(f"  *Why:* {' '.join(e['why'].split())}")
    if day is None:
        lines.append("Nothing in the log yet.")
    return "\n".join(lines).rstrip() + "\n"


# ---------------------------------------------------------------------------------------------
# a colleague's entries (sync.py)
# ---------------------------------------------------------------------------------------------
def merge(cx: sqlite3.Connection, rows: list[dict], fix, sender: str | None = None, report: dict | None = None,
          first_hand: bool = False) -> int:
    """Bring in a colleague's entries: those not here come in (unless removed here); one of theirs they changed since
    (a later `edited_at`) is brought up to date. Yours are never changed. `fix(row) -> row` rewrites the ids of a
    merge (documents, checks). Returns how many came in or changed.

    Roles (DESIGN-roles §4.8), with `sender` (who sent the file): a row of a third person comes in labelled "via" the
    sender (`sync_via`); it brings up to date only a row that came relayed itself; its author's own row takes its
    place whatever its time. Without `sender`: as before."""
    me = _me()
    # who removed each entry noted as removed: only its author's removal keeps an entry out (as for notes,
    # notes.merge; hunt phase 1, MERGE-6). A note of removal without a name (from before 0.14) still keeps it out
    gone = {r[0]: r[1] for r in cx.execute("SELECT key, person_id FROM sync_removed WHERE kind='log'")}
    from .sync.common import removed_also

    also = removed_also(cx, "log")  # a second person's removal of an entry not held here (hunt phase 1.5, MERGE-6)
    cols = [r[1] for r in cx.execute("PRAGMA table_info(research_log)")]
    via_here: set[str] = set()
    if sender:
        from .people import first_hand as _first_hand, note_via, relayed

        via_here = relayed(cx, "log")
    from .sharing import _partner

    pair = first_hand and bool(sender) and _partner(cx, me) == sender  # (your other account's own file)
    n = 0
    for r in rows:
        if not isinstance(r.get("entry_id"), str) or not _ID.fullmatch(r["entry_id"]):
            continue
        if r["entry_id"] in gone and (gone[r["entry_id"]] is None or not r.get("person_id")
                                      or gone[r["entry_id"]] == r.get("person_id")):
            continue
        if (r["entry_id"], r.get("person_id")) in also:
            continue
        r = fix(r)
        if r is None:
            continue
        have = cx.execute("SELECT person_id, edited_at, text, doc_refs, kind, subject_kind, subject_id, at, title, "
                          "data_json FROM research_log WHERE entry_id=?", (r["entry_id"],)).fetchone()
        use = [c for c in cols if c in r]
        if have is None and r.get("person_id") == me:
            # nothing in a colleague's file is written in your name: an entry of yours that is not here is one
            # you removed, or one the file made up
            continue
        third = bool(sender) and bool(r.get("person_id")) and r["person_id"] != sender
        if have is None:
            if third:
                note_via(cx, "log", r["entry_id"], r["person_id"], sender)
                if report is not None:
                    report["via"] = report.get("via", 0) + 1
            cx.execute(f"INSERT INTO research_log({','.join(use)}) VALUES ({','.join('?' * len(use))})",
                       [r[c] for c in use])
            n += 1
        elif pair and have[0] == me and r.get("person_id") == me and (r.get("edited_at") or "") > (have[1] or ""):
            # your other account changed one of yours (both send their private work: sync/selfsync.py)
            sets = [c for c in use if c != "entry_id"]
            cx.execute(f"UPDATE research_log SET {', '.join(c + '=?' for c in sets)} WHERE entry_id=?",
                       [*(r[c] for c in sets), r["entry_id"]])
            n += 1
        elif have[0] != me and have[0] == r.get("person_id") and (
                (r.get("edited_at") or "") > (have[1] or "") or (sender and not third and r["entry_id"] in via_here)):
            if third and r["entry_id"] not in via_here:
                continue  # relayed: never in place of the author's own row
            if sender and not third and r["entry_id"] in via_here:
                _first_hand(cx, "log", [r["entry_id"]])
            elif third:
                note_via(cx, "log", r["entry_id"], r["person_id"], sender)
            sets = [c for c in use if c != "entry_id"]
            cx.execute(f"UPDATE research_log SET {', '.join(c + '=?' for c in sets)} WHERE entry_id=?",
                       [*(r[c] for c in sets), r["entry_id"]])
            n += 1
        elif have[0] != me and have[0] == r.get("person_id") and not third and _corrects(have, r):
            # hunt phase 2 (F5): the author's own row, now with spans, for the copy of it that came from an older version
            # of theirs with a title of their own in its words
            sets = [c for c in use if c in ("text", "title", "data_json", "doc_refs")]
            cx.execute(f"UPDATE research_log SET {', '.join(c + '=?' for c in sets)} WHERE entry_id=?",
                       [*(r[c] for c in sets), r["entry_id"]])
            n += 1
    return n


def _corrects(have, r: dict) -> bool:
    """hunt phase 2 (F5): whether the row `r` (its author's) is the row `have` (the copy here, with no spans) corrected:
    the same entry (kind, subject, time) whose words differ only inside the spans `r` marks, where the copy here has
    quoted words, and whose title and data are the same once the title in the words is the one the spans give
    (`doctitles.convert_row`: the subject's title, and a string of the data, that is a title whole)."""
    if have[3] is not None or not isinstance(r.get("doc_refs"), str):
        return False
    if (have[4], have[5], have[6], have[7]) != (r.get("kind"), r.get("subject_kind"), r.get("subject_id"), r.get("at")):
        return False
    new, old = r.get("text") or "", have[2] or ""
    try:
        refs = json.loads(r["doc_refs"])
    except ValueError:
        return False
    spans, at = [], 0
    for x in sorted(refs) if isinstance(refs, list) and all(isinstance(y, list) and len(y) == 4 and isinstance(y[0], int)
                                                           and isinstance(y[1], int) for y in refs) else []:
        if not (at <= x[0] < x[1] <= len(new) and new[x[0]] == "“" and new[x[1] - 1] == "”"):
            return False
        spans.append((x[0], x[1]))
        at = x[1]
    if not spans or len(spans) != len(refs):
        return False
    pattern, at = "", 0
    for a, z in spans:
        pattern += re.escape(new[at:a]) + "(“[^“”]*”)"
        at = z
    got = re.fullmatch(pattern + re.escape(new[at:]), old, re.S)
    if got is None:
        return False
    # a title the words name is the same title in the column and in the data when it prints as the span does
    # (`quoted(x, n)`: cut short, without a closing full stop), the copy's own title there, the span's title in `r`
    marks = [(was, new[a:z], refs_n) for was, (a, z), refs_n in zip(got.groups(), spans, (x[3] for x in sorted(refs)))]

    def same(x, y) -> bool:
        if isinstance(x, str) and isinstance(y, str):
            return x == y or any(isinstance(n, int) and quoted(x, n) == was and quoted(y, n) == span
                                 for was, span, n in marks)
        if isinstance(x, dict) and isinstance(y, dict):
            return x.keys() == y.keys() and all(same(x[k], y[k]) for k in x)
        if isinstance(x, list) and isinstance(y, list):
            return len(x) == len(y) and all(map(same, x, y))
        return x == y

    title, data = have[8], have[9]
    ok = (title or None) == (r.get("title") or None) or \
        (have[5] == "document" and same(title or "", r.get("title") or ""))
    try:
        return ok and same(json.loads(data or "null"), json.loads(r.get("data_json") or "null"))
    except ValueError:
        return ok and data == r.get("data_json")
