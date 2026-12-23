"""The merge of a colleague's copy of a project into this one (0.18: split out of sync.py; the rules are in the
package's notes, `enlens_claims.sync`). `_Merge(ws, inc, info).run()` merges the copy `inc` (a project opened from
the colleague's file) into `ws` in one transaction, and returns the report."""
from __future__ import annotations

import json
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from .. import bibchoices, choices, codebooks, people, sharing
from ..reread import is_tombstone
from ..store import Workspace, now
from .codebook_merge import CodebookRules
from .common import (ALSO_REMOVED, DOC_ID, ID_COLS, LOCAL_ONLY, OWN_RULES, READING_TABLES, UNFINISHED, _TEXT_COLS,
                     KEPT_OUT, _TOKEN, _cols, _pk, _rows, _sha, _tokens, base_id, text_fps)
from .fingerprints import (_canon, _fingerprints, _plain, _running, being_chosen, named_as,
                           record_seen, roots, task_passages)
from .formats import MARKS
from .owner_merge import OwnerRules
from .readings import ReadingRules
from .share_merge import ShareRules
from .standins import StandInRules
from .versions import (FROM, KINDS, PLACED, SAID, Version, VersionRules, flags_of, keys_of, marks_of, taken_with_the_project,
                       unit_of, version_of)
from .report import canon_blocks, counting_change, counting_said, marks_due, summary

# Second review of the merge (S8): a link between two terms made by hand is one row with no name on it (a person's label and a
# decision on a work and a document too: who chose is in choices.py and bibchoices.py, and has rules of its own). This copy
# notes from whose file it took such a row, with the stamp and what the row said then (`sync_from`, its own notes, never
# sent; the kind below, key the row's). The rule: a row made or changed in this copy (no note, or the row no longer is what
# the note says) is never replaced by a colleague's file; a row taken from a sender is brought up to date only by a file of
# that same sender in which the row's stamp is later. The stamps compared are then always two of one sender's files, and
# within one copy a row's stamp only grows (`sharing._after`), so two computers' clocks are never set against each other
ROW_LINK = "row:link"


def _said(*values: Any) -> str:
    """What a row says, as one short word for a note."""
    import hashlib

    return hashlib.sha1(json.dumps([None if v is None else str(v) for v in values]).encode("utf-8")).hexdigest()[:16]


def rows_taken_from(cx: sqlite3.Connection, sender: str, says: bool = True) -> None:
    """A copy made from a colleague's file (bundle.py) holds every such row as that colleague's file had it: taken
    from them, so that their later change of one reaches this copy. `says`: their ENLENS version writes whose each
    version of a check is."""
    if not people.ID_RE.fullmatch(sender or "") or sender == people.me():
        return
    rows = [(ROW_LINK, f"{r[0]}|{r[1]}", _said(r[2]), sender, r[3]) for r in cx.execute(
        "SELECT a, b, relation, created_at FROM concept_links WHERE source='person'")]
    cx.executemany("INSERT OR REPLACE INTO sync_from(kind, key, fp, person, at) VALUES (?,?,?,?,?)",
                   [r for r in rows if isinstance(r[4], str) and r[4]])  # (R3-8: a stamp that is not text: no note)
    mine = people.group(cx, people.me())
    for r in _rows(cx, "SELECT * FROM labels WHERE source='person'"):   # a label without a name stood in their copy
        had = choices.read(cx, r["framework"], r["label_id"])
        cs = _in_their_copy(choices.with_row(had, r, sender), sender)
        choices.write(cx, r["framework"], r["label_id"], had, cs)
        choices.put_row(cx, r, cs, choices.shown(cs, mine), [r])
    for pair, said in bibchoices.now_said(cx, sender).items():
        cs = _in_their_copy(said, sender)
        bibchoices.write(cx, pair, bibchoices.held(cx, pair).get(pair, {}), cs)
        bibchoices.show(cx, pair, cs, mine)
    taken_with_the_project(cx, sender, says)


def _in_their_copy(cs: dict[str, dict], sender: str) -> dict[str, dict]:
    """The choices of a label in the sender's file: the nameless one is what stood in their copy."""
    out = {p: c for p, c in cs.items() if p}
    if "" in cs and out.get(sender, {}).get("how") != "own":
        out[sender] = choices.one(out, sender, cs[""])
    return choices.settled(out)


def _one_choice(a: dict, b: dict) -> bool:
    """Whether two choices of one person are the same one, or an earlier and a later word of it."""
    return a["at"] in choices.times(b) or b["at"] in choices.times(a)


def _second(at: str | None) -> datetime | None:
    """A time as this app writes it (to the second or finer), to the second, comparable; None when it is not one."""
    try:
        t = datetime.fromisoformat(at or "")
    except ValueError:
        return None
    return (t if t.tzinfo else t.replace(tzinfo=timezone.utc)).replace(microsecond=0)


_JUDGEMENT = ["claim_id", "passage_id", "person_id", "verdict", "note", "at", "quote", "start", "end"]


def _judged(t: tuple, by: str | None) -> tuple:
    """A judgement (`_JUDGEMENT`) to compare with another of the same person on the same excerpt: (row, rank, who
    relayed it)."""
    return t, (by is None, t[5] or "", t[3] is None and t[4] is None), by


def _over(a: tuple, b: tuple) -> bool:
    """Whether the judgement `a` (`_judged`) is in force over `b`: the person's own over a relayed one whatever its
    time, then the later one, then, at the same time, a take-back, then (so that no order of files decides) by what
    the rows say."""
    def content(t: tuple) -> tuple:  # (only at a tie of everything else: rare, so worked out only then)
        return tuple(("", "") if x is None else (type(x).__name__, str(x)) for x in t[3:])

    if a[1] != b[1]:
        return a[1] > b[1]
    return a[0][3:] != b[0][3:] and content(a[0]) > content(b[0])


class _Merge(CodebookRules, ReadingRules, ShareRules, OwnerRules, VersionRules, StandInRules):
    def __init__(self, ws: Workspace, inc: Workspace, info: dict):
        self.ws, self.inc = ws, inc
        self.icx = inc._conn()
        sender = info.get("from") or {}
        self.sender = {"id": sender.get("id") if people.ID_RE.fullmatch(sender.get("id") or "") else people.UNKNOWN,
                       "name": (sender.get("name") or "").strip()}
        self.me = people.me()
        self.at = now()
        # when the sender wrote this file (a zip says; a shared folder's bundles come in order, so it says nothing):
        # only ever set against another file of the same sender (`_retired`)
        self.sent_at = info.get("sent_at") if isinstance(info.get("sent_at"), str) else None
        self.ids: dict[str, str] = {}      # an incoming id -> its id here, where they differ
        self.fw: dict[str, str] = {}       # an incoming codebook name -> its name here, where they differ
        self.docs: dict[str, str] = {}     # every incoming document kept -> its id here
        self.skip_docs: set[str] = set()   # incoming documents not brought in (removed here, or not a document id)
        self.new_docs: list[str] = []      # incoming ids of the documents that come in now
        self.claims: set[str] = set()      # checks' parts whose judgements to bring in (ids here)
        self.history: set[tuple[str, str]] = set()  # codebooks whose states in the colleague's copy become this copy's
        self.files: list[tuple[Path, Path]] = []    # files to copy once the database is merged (source, destination)
        self.codebook_marks: list[tuple[str, str]] = []  # sync-clash copies of codebooks made here (name, of)
        self.codebook_versions: list[tuple[Path, str]] = []  # 0.18: codebooks merged code by code (folder, name)
        # 0.16: per codebook here, the renames and merges this merge brought (codebook_merge.py `_follow_codebooks`)
        self.followed: dict[str, tuple[list[dict], set, dict]] = {}
        self.codes_here: dict[str, set[str]] = {}   # the codes each of them has here now
        self.hyps_before: set[str] = set()          # 0.16: the checks this copy had before the merge
        self.before_move: dict[tuple[str, str], tuple[str, str]] = {}  # 0.18: their units' states before readings.py
        self.format_in = int(info.get("sync_format") or 1)  # 0.18: the sync format of their file (formats.py)
        # 16 November 2026: the file is known to be the sender's own (a storage space checks each file's signature
        # against its part's member; a private bundle, sync/selfsync.py): only then may this person's other account
        # replace their own work here. A zip, or a plain shared folder, says who sent it without proof
        self.first_hand = bool(info.get("first_hand"))
        self.items_before: set[tuple[str, str]] = set()     # 0.18: the items this copy held before (share_merge.py)
        self.placed_there: dict[tuple[str, str], dict[str, str]] = {}  # 0.18: their `placed:` states (readings.py)
        self.lossy_move = False  # 0.18: a result of theirs found no place on your reading (readings.py)
        self.payloads_here: dict[str, str] = {}  # 0.18: this copy's task payloads of units replaced (sync/folder.py)
        # 0.18 (the shared folder, sync/folder.py): their documents known only by a stub, {doc_id: stub}: no reading of
        # them came (this copy has the same reading, they keep the file out of the folder, or they removed it), only
        # what names them, so checks that read them are compared by content
        self.stubs: dict[str, dict] = {k: v for k, v in (info.get("stubs") or {}).items() if isinstance(v, dict)}
        self.stubs_new: set[str] = set()  # those this copy had not heard of before
        # 0.18 L2 (owner_merge.py): how far the sender followed the owner on each document's AI setting, and the
        # documents this merge must not bring back (the owner removed or declined them)
        self.canon_ai: dict = {k: v for k, v in (info.get("canon_ai") or {}).items()}
        self.canon_budget: dict = dict(info.get("canon_budget") or {})
        self.not_wanted: set[str] = set()
        self.taken: dict[tuple[str, str], Version] = {}  # the units taken from the file in this merge (versions.py)
        self.marks: dict[tuple[str, str], str | None] = {}  # whose version each unit of the file is, by its marks
        # hunt phase 2, review (S4): the parts of sync-clash copies merged away in this merge -> the part of the unit
        # that took their place (ids here), so what the file says people decided on them is not left out
        self.merged: dict[str, str] = {}
        self.label_rows: dict[str, dict] = {}   # the people's labels of the file, by their ids here (`_who_chose`)
        self.gave_way: dict[str, dict[str, set[str]]] = {}   # what met on this copy's reading (reread.py `_Plan`), by the file's ids
        self.label_at: dict[str, tuple] = {}   # the people's labels of documents read again: (codebook, code, document)
        self.label_skip: dict[str, dict[str, str]] = {}   # what a file says of them that stands at another label here
        self.label_new: set[str] = set()        # those this copy did not have
        self.label_look: set[str] = set()       # those whose choices, or whose people's reviews, are not what they were
        self.counting: list[dict] = []  # K3 (DEC-1): checks whose exception their version changed here (report.py)
        self.r = {"from": self.sender, "project": info.get("name"), "version": info.get("version"), "at": self.at,
                  "documents": {"new": [], "clash": [], "removed_here": [], "removed_there": [],
                                "not_wanted": [],  # 0.18 L2: the owner removed it from the project, or declined it
                                "other_reading": [],  # 0.18: their reading placed on yours (readings.py)
                                "not_here": []},  # 0.18: theirs, kept out of the shared folder, not here yet
                  "checks": {"new": 0, "updated": 0, "same": 0, "yours_newer": 0, "clash": [], "running": [],
                             "running_here": [], "removed_here": [], "removed_there": []},
                  "themes": {"new": 0, "updated": 0, "clash": [], "removed_here": 0, "running_here": []},
                  "codebooks": {"new": [], "updated": [], "clash": [], "merged": [],  # 0.18: merged code by code
                                "skipped_events": 0,  # roles (H8): renames and merges that do not fit the list
                                "offered": []},       # roles (H8): codebooks whose changes wait for your word
                  "judgements": 0,
                  "judgements_elsewhere": 0,  # F4b: colleagues' judgements brought up to date on other versions here
                  "reviews": 0, "labels": 0, "labels_kept_yours": 0, "links": 0, "other_rows": 0,
                  "log": 0, "notes": 0,
                  "via": 0,  # roles (§4.8): rows of a third person taken, or brought up to date, from this file
                  "held_back": 0,  # roles (§4.8): removals of a third person's rows, relayed: not applied
                  "shares": {"shared": [], "withdrawn": [], "withheld": []},  # 0.18 (share_merge.py)
                  "bibliography": None, "ai_access": []}
        self.unlinked = False   # a decision of the bibliography went, and no other took its place

    # ---- ids --------------------------------------------------------------------------------
    def _id(self, col: str, value: Any) -> Any:
        if not isinstance(value, str) or not value:
            return value
        if col == "framework":
            return self.fw.get(value, value)
        if col in ("task_id", "item_id") and value.startswith("label:") and self.fw:
            kind, fw, rest = (value.split(":", 2) + ["", ""])[:3]
            value = f"{kind}:{self.fw.get(fw, fw)}:{rest}"
        if col in ID_COLS:
            return _tokens(value, self.ids)
        return value

    def _row(self, r: dict, cols: list[str]) -> tuple:
        if not self.ids and not self.fw:
            return tuple(r.get(c) for c in cols)
        return tuple(r.get(c) if c in _TEXT_COLS else self._id(c, r.get(c)) for c in cols)

    def _took_row(self, cx: sqlite3.Connection, kind: str, key: str, stamp: str | None, said: str) -> None:
        """Note that the row `key` is here as the sender's file has it (the rule at `ROW_LINK`, above)."""
        if self.sender["id"] == people.UNKNOWN or not isinstance(stamp, str) or not stamp:
            # no one to follow, or no stamp to follow them by (third review, R3-8: one that is not text, in a
            # colleague's file, is no stamp: noted, it stopped every later file of theirs): as made here
            cx.execute("DELETE FROM sync_from WHERE kind=? AND key=?", (kind, key))
            return
        cx.execute("INSERT OR REPLACE INTO sync_from(kind, key, fp, person, at) VALUES (?,?,?,?,?)",
                   (kind, key, said, self.sender["id"], stamp))

    def _as_taken(self, cx: sqlite3.Connection, kind: str, key: str, stamp_here: str | None, said_here: str,
                  stamp_in: str | None) -> str | None:
        """From whom this copy took the row `key`, when the row is still exactly what it was then and the stamp in
        the file is later than the one it was taken with; else None. Third review (R3-3, R3-8): a stamp that is not
        text (in a note, in the row here or in the file) is no stamp, and never raises."""
        n = cx.execute("SELECT person, at, fp FROM sync_from WHERE kind=? AND key=?", (kind, key)).fetchone()
        if n is None or not isinstance(n[1], str) or not n[1] or not isinstance(stamp_in, str):
            return None
        return n[0] if n[1] == stamp_here and n[2] == said_here and stamp_in > n[1] else None

    def _insert(self, cx: sqlite3.Connection, table: str, rows: list[dict], verb: str = "OR IGNORE",
                fix=None) -> int:
        if not rows:
            return 0
        here = _cols(cx, table)
        cols = [c for c in here if c in rows[0]]
        vals = []
        for r in rows:
            t = self._row(r, cols)
            if fix:
                t = fix(dict(zip(cols, t)))
                if t is None:
                    continue
                t = tuple(t[c] for c in cols)
            vals.append(t)
        sql = f"INSERT {verb} INTO {table}({','.join(cols)}) VALUES ({','.join('?' * len(cols))})"
        # the statement's own rows (`rowcount`), not `total_changes`: that counts what triggers write too (the shared
        # folder's change counters, sync/changes.py, an add-on's own)
        return max(cx.executemany(sql, vals).rowcount, 0)

    def _doc_ok(self, r: dict) -> bool:
        """A row of the incoming copy about a document that is not brought in (removed here) stays out."""
        d = r.get("doc_id")
        if d and d in self.skip_docs:
            return False
        p = r.get("passage_id")
        return not (isinstance(p, str) and p.split(":", 1)[0] in self.skip_docs)

    @staticmethod
    def _seen(cx: sqlite3.Connection, kind: str) -> dict[str, set[str]]:
        out: dict[str, set[str]] = {}
        for k, fp in cx.execute("SELECT key, fp FROM sync_seen WHERE kind=?", (kind,)).fetchall():
            # (hunt phase 2, review M2: a row without a fingerprint, or with one that is no text, in a colleague's
            # file is no state: sorted with the others it stopped the merge, and every later file of theirs)
            if isinstance(k, str) and isinstance(fp, str) and fp:
                out.setdefault(k, set()).add(fp)
        return out

    @staticmethod
    def _copies(cx: sqlite3.Connection, kind: str) -> dict[str, dict]:
        return {r[0]: {"of": r[1], "person_id": r[2], "at": r[3]} for r in
                cx.execute("SELECT key, of_key, person_id, at FROM sync_copies WHERE kind=?", (kind,)).fetchall()}

    def _mark(self, cx: sqlite3.Connection, kind: str, key: str, of: str, person_id: str | None = None,
              at: str | None = None) -> None:
        cx.execute("INSERT OR REPLACE INTO sync_copies(kind, key, of_key, person_id, at) VALUES (?,?,?,?,?)",
                   (kind, key, of, person_id or self.sender["id"], at or self.at))

    # ---- the steps --------------------------------------------------------------------------
    def run(self) -> dict:
        with self.inc.connect() as icx:
            people.adopt(icx, self.sender["id"])  # what the sender decided before 0.14 is theirs
            choices.mend(icx)                     # (an older ENLENS renamed a code there: before anything looks a label up)
            text_fps(icx, again=True)             # worked out here: what the file says about itself is not trusted
            for d, stub in self.stubs.items():    # 0.18: no text of these came: what the folder says is all there is
                icx.execute("UPDATE documents SET text_fp=? WHERE doc_id=?", (stub.get("text_fp"), d))
        with self.ws.connect() as cx:
            self._cx, self._dflt = cx, None      # what a task of theirs may hand to an AI here (`_access_here`)
            choices.mend(cx)
            bibchoices.settle(cx, self.me)
            people.adopt(cx, self.me)            # and what you decided before 0.14 is yours
            if self.stubs:
                self._remember_stubs(cx)         # 0.18: before anything is compared (fingerprints._canon reads them)
            self.hyps_before = {r[0] for r in cx.execute("SELECT hyp_id FROM hypotheses")}
            canon_before = canon_blocks(cx)       # K3 (DEC-1): to know the documents' marks this merge changes
            self._withhold(cx)                    # 0.18: what its owner took back and you do not have stays out
            self._ownership(cx)                   # 0.18 L2: the owner, proposals, decisions (before the documents)
            self.marks = marks_of(self.icx)       # (by the file's own readings: before they are placed on these)
            self._other_readings(cx)              # 0.18: first, so the rest finds one reading of each document
            self._codebooks(cx)
            self._documents(cx)
            if self.new_docs:  # 0.18: one a colleague keeps out of the shared folder is as strict here (folder.py)
                from .folder import hold_settings

                hold_settings(self.ws, cx, [self.docs[i] for i in self.new_docs])
                self._came_from(cx)               # 0.18 L2: they are the sender's additions, not this person's
            self._document_files(cx)
            self._follow_codebooks(cx)            # (before any label or review is compared)
            self._ai_work(cx)
            self._checks(cx)
            self._judgements(cx)
            self._themes(cx)
            self._reviews(cx)
            self._taken_back(cx)
            self._show_choices(cx)
            links = self._links(cx)
            self._group_names(cx)
            self._bibliography(cx)
            self._log_and_notes(cx)
            self._checks_follow(cx)
            self._decided_labels(cx)
            self._other_tables(cx)
            self._removed(cx)
            self._share_marks(cx)                 # 0.18: who shared what, by the owner's word
            sharing.words_as_now(cx)
            self._people(cx)
            due = marks_due(cx, canon_before, {self.docs[i] for i in self.new_docs})
            if due:  # applied by `ownership.settle` after the merge; said then (report.py `tell_marks`)
                self.r["documents"]["marks_due"] = due
            # the states the colleague's copy had of the codebooks this copy now holds as they do (not of a clash)
            cx.executemany("INSERT OR IGNORE INTO sync_seen(kind, key, fp) VALUES (?,?,?)",
                           [(r["kind"], r["key"], r["fp"]) for r in _rows(self.icx, "SELECT * FROM sync_seen")
                            if (r["kind"], r["key"]) in self.history])
            if self.new_docs:
                self.ws.bump_corpus(cx)
            from ..access import relabel

            relabel(cx)
            self._taken_from(cx)                  # roles (H5): after every row of the units is in place
            for kind in KINDS:                    # the maker's version is the check (standins.py): on this copy's rows alone
                self._settle(cx, kind)
            record_seen(self.ws, cx)
            # last, so a failure undoes the merge: the files of new documents and codebooks
            self._keep_codebook_versions()
            for src, dest in self.files:
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dest)
            for name, of in self.codebook_marks:
                self._mark_codebook_title(name, of)
            # hunt phase 2 (N1): `record_seen` above ran before these files were here, so a codebook that came in or
            # was merged now had no state written down until this copy next sent: changed before that, the colleague's
            # copy could not tell "only they changed it" from "both did" (a clash of a code one person changed; a
            # removal that never arrived)
            from .fingerprints import _codebook_rows

            here_cb = Path(self.ws.root) / "frameworks"
            for name in sorted({Path(d).stem for _src, d in self.files if Path(d).suffix == ".csv"
                                and Path(d).parent == here_cb}):
                cx.executemany("INSERT OR IGNORE INTO sync_seen(kind, key, fp) VALUES (?,?,?)",
                               _codebook_rows(self.ws, name))
        if links:
            from .. import terms

            if terms.status(self.ws)["built"]:
                terms.rebuild_concepts(self.ws)
        if self.unlinked:   # a decision taken back: what the matching finds of the work and the document counts again
            from ..bibliography import match

            match(self.ws)
        if self.counting:  # worked out here, after the merge: answers are computed when they are read
            said = counting_said(self.ws, self.counting, self.sender)
            if said:
                self.r["checks"]["counting"] = said
        for kind in ("checks", "themes"):
            for x in self.r[kind].get("built_on", []):
                x["by"] = people.names(self.ws).get(x["on"])
            for x in self.r[kind].get("took_place", []):
                x.update({k: people.names(self.ws).get(x[k]) for k in ("maker", "other")})
        self.r["lines"] = summary(self.r)
        return self.r

    # documents ---------------------------------------------------------------------------------
    def _remember_stubs(self, cx: sqlite3.Connection) -> None:
        """0.18: what the shared folder says of each of their documents, kept here (`sync_folder_docs`): a document this
        copy does not hold is then still named by its content (fingerprints._canon), and its file can be fetched once it
        arrives. A document they removed is named by the note of its removal there: nothing to keep."""
        from ..access import RANK

        known = {r[0]: (r[1], r[2]) for r in cx.execute("SELECT doc_id, ai_access, ai_by FROM sync_folder_docs")}
        sender = self.sender["id"]

        def level(d: str, s: dict) -> tuple[str, str | None]:
            """(who may read it with AI, who said so): the strictest word heard stands until whoever said it says
            otherwise (their own later stub). A copy that passes on what it heard (`heard`) says nothing of the
            setting: a document kept out of the folder is then at least for a local AI only."""
            have, by = known.get(d, (None, None))
            first_hand = not s.get("heard")
            said = (s.get("ai_access") if first_hand else "local" if s.get("kept_out") else None) or "cloud"
            if have not in RANK or RANK.get(said, 2) >= RANK[have] or (first_hand and by == sender):
                return (said if said in RANK else "none"), (sender if first_hand else by)
            return have, by

        rows = [(d, s.get("text_fp"), s.get("sha1"), s.get("title"), s.get("reading"), s.get("file"), s.get("name"),
                 int(bool(s.get("kept_out"))), sender, self.at, *level(d, s))
                for d, s in self.stubs.items() if not s.get("removed") and DOC_ID.fullmatch(str(d))]
        cx.executemany("INSERT OR REPLACE INTO sync_folder_docs(doc_id, text_fp, sha1, title, reading, file, name, "
                       "kept_out, person_id, at, ai_access, ai_by) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", rows)
        self.stubs_new = {r[0] for r in rows} - set(known)

    def _documents(self, cx: sqlite3.Connection) -> None:
        from .. import access

        here = text_fps(cx)
        by_content = {(base_id(d), fp): d for d, fp in here.items()}
        removed = {r[0] for r in cx.execute("SELECT key FROM sync_removed WHERE kind='document'")}
        removed_here_by_me = {r[0] for r in cx.execute("SELECT key FROM sync_removed WHERE kind='document' AND "
                                                       "person_id=?", (self.me,))}
        removed |= self.not_wanted  # 0.18 L2: what the owner removed or declined does not come back either
        sha_here = {r[0] for r in cx.execute("SELECT sha1 FROM documents")}
        inc_docs = _rows(self.icx, "SELECT * FROM documents ORDER BY doc_id")
        inc_levels = access.levels(self.icx, budget=False)
        levels_here = access.levels(cx, budget=False)
        default_here = access._default_from_cx(cx)
        # every id held here (or removed here: restoring it makes its folder again) or coming in now, as a file system
        # that ignores case sees it
        folded = {d.casefold() for d in (*here, *removed)}
        for d in inc_docs:
            iid, fp, title = d["doc_id"], d["text_fp"], d["title"] or "untitled"
            if not isinstance(iid, str) or not DOC_ID.fullmatch(iid):  # never a path, whatever the file says
                self.skip_docs.add(str(iid))
                continue
            stub = self.stubs.get(iid)
            if stub is not None and stub.get("removed"):  # 0.18: one they removed, named by a check of theirs
                self.skip_docs.add(iid)
                continue
            key = (base_id(iid), fp)
            if key in by_content:
                local = by_content[key]
            elif iid in removed or base_id(iid) in removed:
                self.skip_docs.add(iid)
                if stub is None:  # a stub only names it: you heard of its removal when it was removed
                    # 0.18 L2: not one this person removed, but one the owner removed or did not accept
                    owners = iid in self.not_wanted and iid not in removed_here_by_me
                    self.r["documents"]["not_wanted" if owners else "removed_here"].append(title)
                continue
            elif iid not in here:
                local = iid
            else:  # the same file, read into other text: the colleague's reading is a document of its own
                local = f"{base_id(iid)}-{fp[:6]}"
                if local in removed:  # 0.14.3: that reading was here and you removed it: it does not come back
                    self.skip_docs.add(iid)
                    self.ids[iid] = local  # their checks still name it as it was here (a removed document)
                    self.r["documents"]["removed_here"].append(title)
                    continue
            if not DOC_ID.fullmatch(local):
                self.skip_docs.add(iid)
                continue
            if local not in here and local.casefold() in folded:
                # another document's id in other capitals (this app's ids are lower case; only a changed file has
                # these): its originals folder would be that document's on a file system that ignores case (macOS,
                # Windows), and its file would replace that one (hunt phase 1, MERGE-7). Not brought in
                self.skip_docs.add(iid)
                continue
            folded.add(local.casefold())
            if stub is not None and local not in here:
                # 0.18: no reading of it came (they keep the file out of the shared folder): it stays out until you
                # add the file yourself; what of theirs names it keeps its excerpts as records
                self.skip_docs.add(iid)
                if local != iid:
                    self.ids[iid] = local
                if iid in self.stubs_new:
                    self.r["documents"]["not_here"].append({"title": title, "doc_id": iid,
                                                            "kept_out": bool(stub.get("kept_out"))})
                continue
            self.docs[iid] = local
            if local != iid:
                self.ids[iid] = local
            if local in here:
                self._stricter(cx, local, inc_levels.get(iid), d, title)
                continue
            # a document new to this copy: no less strict than the setting for new documents here, nor than your
            # setting of the same file (when this is another reading of it)
            self.new_docs.append(iid)
            original = base_id(iid) if base_id(iid) in here else None
            theirs = inc_levels.get(iid) or "cloud"
            level = access.most([theirs, default_here] + ([levels_here.get(original)] if original else []))
            # 0.18.1 (K2): the role is read from this copy's own block choices (docrole.sync_role, below), never
            # taken from the sender's column: a Member's theory mark is only a proposal (review 6)
            row = dict(d, doc_id=local, ai_access=level, ai_budget=d.get("ai_budget"), path=None)
            if "role" in row:
                row["role"] = None
            if "nonscientific" in row:  # 0.18.6: the Non-scientific mark too (docrole.py)
                row["nonscientific"] = None
            if "ai_providers" in row:  # I7 stage 3: which cloud providers may read it is each person's own consent
                row["ai_providers"] = None  # (teamproviders.py): this copy's project choice applies, never theirs
            if row.get("own_title"):
                # hunt phase 2 (S2): a title a person gave it is in their copy only (the manual, Rename): here it has
                # the title it would have without (`sharing.titles_out`: its work's in the sender's bibliography, else
                # the one read from the file; a copy of this version never sends one)
                row.update(sharing.titles_out(row, self._works().get(iid)))
                title = row["title"] or "untitled"
            if row["sha1"] in sha_here:  # the file is here already (another reading of it): sha1 is unique
                row["sha1"] = f"{(row['sha1'] or '').split('~')[0]}~{fp[:6]}"
            sha_here.add(row["sha1"])
            self._insert(cx, "documents", [row], verb="OR REPLACE")
            if level != theirs:
                self.r["ai_access"].append({"title": title, "doc_id": local, "theirs": theirs, "now": level,
                                            "why": "yours" if original and level == levels_here.get(original)
                                            else "default", "claude_read_there": self._read_there(iid)})
            if original:
                self._mark(cx, "document", local, original)
                self.r["documents"]["clash"].append({"title": title, "doc_id": local})
            else:
                self.r["documents"]["new"].append(title)
            for table in READING_TABLES:
                if table in ("blocks", "doc_tables") and not self.icx.execute(
                        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone():
                    continue  # 0.15: a colleague's copy from before 0.15 has no blocks
                self._insert(cx, table, _rows(self.icx, f"SELECT * FROM {table} WHERE doc_id=?", (iid,)))
            from ..docrole import sync_role

            sync_role(cx, local)

    def _works(self) -> dict[str, str]:
        """The titles of the works the sender's documents are linked to (`bibliography.work_titles`), read once."""
        if getattr(self, "_work_titles", None) is None:
            from ..bibliography import work_titles

            try:
                self._work_titles = work_titles(self.icx)
            except sqlite3.Error:  # a copy without a bibliography
                self._work_titles = {}
        return self._work_titles

    def _read_there(self, iid: str) -> int:
        return self.icx.execute("SELECT COUNT(DISTINCT passage_id) FROM ai_sent WHERE doc_id=?", (iid,)).fetchone()[0]

    def _stricter(self, cx: sqlite3.Connection, local: str, theirs: str | None, d: dict, title: str) -> None:
        """A document both copies have: the stricter AI setting of the two, and the smaller share Claude may read."""
        from .. import access
        from ..ownership import is_cap

        yours = access.levels(cx, [local], budget=False).get(local) or "cloud"
        theirs = theirs or "cloud"
        if access.RANK[theirs] > access.RANK[yours] and self._stale(cx, local, theirs, d["doc_id"]):
            pass  # 0.18 L2: only the setting the owner has loosened since, in a copy that has not followed it yet
        elif access.RANK[theirs] > access.RANK[yours]:
            cx.execute("UPDATE documents SET ai_access=? WHERE doc_id=?", (theirs, local))
            read = cx.execute("SELECT COUNT(DISTINCT passage_id) FROM ai_sent WHERE doc_id=?", (local,)).fetchone()[0]
            self.r["ai_access"].append({"title": title, "doc_id": local, "yours": yours, "theirs": theirs,
                                        "now": theirs, "why": "theirs", "claude_read_here": read})
        elif access.RANK[yours] > access.RANK[theirs]:
            read = self._read_there(d["doc_id"])
            if read:
                self.r["ai_access"].append({"title": title, "doc_id": local, "yours": yours, "theirs": theirs,
                                            "now": yours, "why": "yours", "claude_read_there": read})
        cap = d.get("ai_budget")
        here = cx.execute("SELECT ai_budget FROM documents WHERE doc_id=?", (local,)).fetchone()[0]
        if cap is not None and is_cap(cap) and (here is None or cap < here) and not self._stale_cap(cx, local, cap, d["doc_id"]):
            cx.execute("UPDATE documents SET ai_budget=? WHERE doc_id=?", (cap, local))

    def _stale(self, cx: sqlite3.Connection, local: str, theirs: str, iid: str) -> bool:
        from ..ownership import stale_strict

        return stale_strict(cx, local, theirs, self._their_n(iid, "ai"))

    def _stale_cap(self, cx: sqlite3.Connection, local: str, theirs: float, iid: str) -> bool:
        """Only the cap the project has raised since, in a copy that has not followed it yet."""
        from ..ownership import stale_budget

        return stale_budget(cx, local, theirs, self._their_n(iid, "budget"))

    def _document_files(self, cx: sqlite3.Connection) -> None:
        """The original file of each new document, copied into this project (originals/<doc_id>/) when it is in the
        colleague's file and is the file the document was read from; another reading of a file that is here already
        points at that file."""
        from ..ingest import _sha1

        root, src_root = Path(self.ws.root).resolve(), Path(self.inc.root).resolve()
        for iid in self.new_docs:
            local = self.docs[iid]
            (sha,) = cx.execute("SELECT sha1 FROM documents WHERE doc_id=?", (local,)).fetchone()
            plain = (sha or "").split("~")[0]
            other = cx.execute("SELECT path FROM documents WHERE sha1=? AND doc_id != ?", (plain, local)).fetchone()
            if other and other[0] and Path(other[0]).is_file():
                cx.execute("UPDATE documents SET path=? WHERE doc_id=?", (other[0], local))
                continue
            (src,) = self.icx.execute("SELECT path FROM documents WHERE doc_id=?", (iid,)).fetchone()
            f = Path(src).resolve() if src else None
            # only a file that came in the colleague's zip, and only the file the document was read from
            if not f or not f.is_file() or not f.is_relative_to(src_root) or _sha1(f) != plain:
                continue  # the text is here; the original file is not
            dest = (root / "originals" / local / f.name).resolve()
            if not dest.is_relative_to(root / "originals"):
                continue  # never outside the project's originals
            if dest.exists() and _sha1(dest) != plain:
                continue  # never over another file that is here already (MERGE-7: on a case-blind file system)
            self.files.append((f, dest))
            cx.execute("UPDATE documents SET path=? WHERE doc_id=?", (str(dest), local))

    # AI work per document ---------------------------------------------------------------------
    def _ai_work(self, cx: sqlite3.Connection) -> None:
        """Labels, reference chains and the tasks that made them, for documents this copy has: a person's own labels
        always; AI work on a document (per codebook) only where this copy has none."""
        from ..profile import label_id

        have_model = {(r[0], r[1]) for r in cx.execute("SELECT DISTINCT doc_id, framework FROM labels WHERE "
                                                       "source='model'")}
        have_mentions = {r[0] for r in cx.execute("SELECT DISTINCT doc_id FROM mentions")}
        kept: set[tuple[str, str]] = set()
        rows = []
        for r in _rows(self.icx, "SELECT * FROM labels WHERE source IN ('model', 'person')"):
            if not self._doc_ok(r) or r["doc_id"] not in self.docs:
                continue
            local = (self.docs[r["doc_id"]], self.fw.get(r["framework"], r["framework"]))
            if r["source"] == "model" and local in have_model:
                kept.add(local)
                continue
            rows.append(r)

        there = {label_id(self.fw.get(r["framework"], r["framework"]), self._id("passage_id", r["passage_id"]), r["code"], "person"):
                 (r["framework"], r["label_id"]) for r in rows if r["source"] == "person"}
        had: dict[str, dict] = {}   # the labels of the file that people here have too, as they are here
        for (fw,) in cx.execute("SELECT DISTINCT framework FROM labels WHERE source='person'").fetchall() if there else ():
            had.update((r["label_id"], dict(r)) for r in _rows(cx, "SELECT * FROM labels WHERE source='person' AND framework=?",
                                                               (fw,)) if r["label_id"] in there)
        theirs: list[dict] = []

        def fix(t: dict) -> dict:
            # a label's id is made of its passage and codebook: worked out again where their names here differ
            new = label_id(t["framework"], t["passage_id"], t["code"], t["source"])
            if new != t["label_id"]:
                self.ids[t["label_id"]] = new
                t["label_id"] = new
            if t["source"] == "person":
                theirs.append(dict(t))
                if t["label_id"] in had:
                    return None
            return t

        self.r["labels"] = self._insert(cx, "labels", rows, fix=fix)
        self._who_chose(cx, theirs, had, there)
        self.r["labels_kept_yours"] = len(kept)
        mentions = [r for r in _rows(self.icx, "SELECT * FROM mentions")
                    if self._doc_ok(r) and r["doc_id"] in self.docs and self.docs[r["doc_id"]] not in have_mentions]
        self._insert(cx, "mentions", mentions)
        # the tasks behind them (and every other finished task outside checks and theme runs): how each answer was made
        from ..sharing import ITEM_TASK_KINDS, LOCAL_TASK_KINDS

        skipped = (*ITEM_TASK_KINDS, *LOCAL_TASK_KINDS)
        tasks = [t for t in _rows(self.icx, f"SELECT * FROM tasks WHERE status NOT IN ({','.join('?' * len(UNFINISHED))}) "
                                            f"AND kind NOT IN ({','.join('?' * len(skipped))})",
                                  (*UNFINISHED, *skipped))
                 if not any(x in self.skip_docs for x in _TOKEN.findall(t["task_id"]))]
        added = {self._id("task_id", t["task_id"]) for t in tasks}
        self._insert(cx, "tasks", [dict(t, queued=0, claimed_by=None, access=None) for t in tasks],
                     fix=self._access_here)
        if added:
            self._insert(cx, "results", [r for r in _rows(self.icx, "SELECT * FROM results")
                                         if self._id("task_id", r["task_id"]) in added])
        sent = [r for r in _rows(self.icx, "SELECT * FROM ai_sent") if self._doc_ok(r) and r["doc_id"] in self.docs]
        have = {tuple(r) for r in cx.execute("SELECT passage_id, task_id, route, sent_at FROM ai_sent")}

        def fix_sent(t: dict) -> dict | None:
            if (t["passage_id"], t["task_id"], t["route"], t["sent_at"]) in have:
                return None
            # I7 stage 3 (the AI log): a row in this person's name comes from this copy only; one a file brings that
            # this copy does not hold still counts as read (the cap), but names nobody
            if t.get("person_id") is not None and t.get("person_id") == self.me:
                t["person_id"] = None
            return t

        self._insert(cx, "ai_sent", sent, verb="", fix=fix_sent)

    def _who_chose(self, cx: sqlite3.Connection, rows: list[dict], had: dict[str, dict], there: dict[str, tuple[str, str]]) -> None:
        """Who chose each person's label of the file (`rows`, by their ids here; `there`: their codebook and id in the file)
        joins who chose it here (`had`: the row as it was here). One rule: of one person's choices the later stands, whoever's
        file brings it (choices.py `one`), so every order of files ends the same. What a file says in this person's own name
        is not taken, but where this copy knows nothing of them: then it stood here once (its document was removed and came
        again), and comes back without a name. Which choice the row shows is settled last (`_show_choices`)."""
        sender, me = self.sender["id"], self.me
        self.label_rows = {t["label_id"]: t for t in rows}   # (for their quotes)
        self.label_new = {t["label_id"] for t in rows} - set(had)
        inc = {fw: choices.raw(self.icx, fw) for fw in {fw for fw, _lid in there.values()}}
        here = {fw: choices.raw(cx, fw) for fw in {t["framework"] for t in rows}}
        taken = choices.taken_from(cx, me)
        via: list[tuple[str, str]] = []
        own: list[str] = []
        mine: dict[str, dict[Any, set[str]]] = {}   # codebook -> what this person chose here, and when before, and for which labels

        def doc_of(lid: str) -> str | None:
            return (cx.execute("SELECT doc_id FROM labels WHERE label_id=?", (lid,)).fetchone() or (None,))[0]

        def elsewhere(fw: str, lid: str, c: dict) -> bool:
            """Whether this choice stands here at another label, or is an older word of one there: after a merge of two codes, or its
            undoing, a colleague's copy can hold it under the other code, also as it was before this person's last word."""
            if fw not in mine:
                mine[fw] = {}
                for x, cs in here[fw].items():
                    for y in choices.entries(choices.cleaned({me: cs[me]}).get(me)).values() if me in cs else ():
                        mine[fw].setdefault((y["at"], *y["v"]), set()).add(x)
                        for at in y.get("was", ()):
                            mine[fw].setdefault(at, set()).add(x)
            if mine[fw].get((c["at"], *c["v"]), set()) - {lid}:
                return True
            older = mine[fw].get(c["at"], set()) - {lid}   # (only its time is known: of the same document)
            return bool(older) and doc_of(lid) in map(doc_of, older)

        skip, moved = self.label_skip, self._where_they_stand(cx, rows, had, there, inc, here, taken)
        for t in rows:
            fw, lid, row = t["framework"], t["label_id"], had.get(t["label_id"])
            in_file, held = inc[there[lid][0]].get(there[lid][1], {}), here[fw].get(lid, {})
            own.append(choices.key(fw, lid, sender))
            if row and in_file == held and all(row[c] == t[c] for c in ("created_at", "relevance", "direction")) and (
                    not choices.bare(row) or choices.bare(t)) and (
                    choices.names(held, row["created_at"]) if held else taken(row) is None):
                continue   # the same in both (without a name in both, there is nothing to tell apart)
            was = choices.cleaned(held)
            to = dict(choices.with_row_here(cx, was, row, me, taken(row))) if row else {}
            got = _in_their_copy(choices.with_row(choices.cleaned(in_file), t, sender), sender)
            got = {p: c for p, c in got.items() if p not in skip.get(lid, ())}
            if sender != me and (c := got.pop(me, None)):
                unknown = {x: {**{k: v for k, v in e.items() if k != "was"}, "how": "copy"} for x, e in choices.entries(c).items()
                           if not elsewhere(fw, lid, e)} if me not in to and (
                    "" not in to or to[""]["at"] in choices.times(c)[1:]) else {}
                if unknown:
                    to[""] = choices.together(unknown)
            before = dict(to)
            gave_way = self.gave_way.get(there[lid][1], {})
            for p, c in got.items():
                if people.ID_RE.fullmatch(p):
                    if p in to and to[p]["at"] in gave_way.get(p, ()):   # (the file has both, and says which of them stands)
                        del to[p]
                    to[p] = choices.one(to, p, c)
            to = choices.settled(to)
            if not to and lid in skip:   # (all it says stands at another label)
                choices.write(cx, fw, lid, was, to)
                moved.setdefault(lid, next(iter(skip[lid].values()), ""))
                continue
            if not to and lid in self.label_new and t["code"] not in self.codes_here.get(fw, {t["code"]}):   # (all it says is this
                # person's, and stands here at the label of the code its own was merged into: undoing the merge gives it back from there)
                cx.execute("DELETE FROM labels WHERE label_id=?", (lid,))
                self.label_new.discard(lid)
                self.label_rows.pop(lid, None)
                self.r["labels"] -= 1
                continue
            if held or any(to):
                choices.write(cx, fw, lid, was, to)
                self.label_look.add(lid)
            for p in got:
                if p in to and p != sender and to[p] != before.get(p):
                    via.append((choices.key(fw, lid, p), p))
        for lid, to_ in moved.items():   # nobody's any more: what people said of it goes where the choice went
            fw = self.label_at[lid][0]
            if choices.raw(cx, fw, [lid]).get(lid):
                continue
            if to_ and cx.execute("SELECT 1 FROM labels WHERE label_id=?", (to_,)).fetchone():
                codebooks._Marks(cx).move(lid, to_, note="new", met=True)
                self.label_look.add(to_)
            cx.execute("DELETE FROM labels WHERE label_id=?", (lid,))
            self.label_look.discard(lid)
            if lid in self.label_new:
                self.r["labels"] -= 1
        people.first_hand(cx, choices.VIA, own)
        for k, author in via:
            people.note_via(cx, choices.VIA, k, author, sender)

    def _where_they_stand(self, cx: sqlite3.Connection, rows: list[dict], had: dict, there: dict, inc: dict, here: dict,
                          taken: Callable[[dict], str | None]) -> dict[str, str]:
        """A document read again: a label of the older reading can have become two, and a copy that has not seen a colleague's
        quote cannot know in which of the two their choice belongs. So one choice can stand at one label here and at another in
        the file. A person's own file says where theirs stands; of a third person's, the place that comes with a quote, else the
        one here. Choices are one when their person, codebook, code and document are, and the time of the one is a time of the
        other (`choices.times`).

        What stands elsewhere now leaves its label here at once. Returns the labels that nobody holds any more, each with the one
        its choice went to; `label_skip` is what not to take from the file ({label: {person: the label it stands at}})."""
        skip = self.label_skip
        moved: dict[str, str] = {}
        again = {self.docs[r[0]] for r in self.icx.execute("SELECT doc_id FROM documents WHERE COALESCE(old_fps, '[]') != '[]'")
                 if r[0] in self.docs} if any(c[1] == "old_fps" for c in self.icx.execute("PRAGMA table_info(documents)")) else set()
        again |= {r[0] for r in cx.execute("SELECT doc_id FROM documents WHERE COALESCE(old_fps, '[]') != '[]'")}
        rows = [t for t in rows if t["doc_id"] in again and not is_tombstone(t["passage_id"])]
        if not rows:
            return moved
        sender, me = self.sender["id"], self.me
        ours: dict[tuple, dict[str, dict]] = {}     # (codebook, code, document) -> person -> {label: (choice, with its quote)}
        theirs: dict[tuple, dict[str, dict]] = {}
        known: dict[str, dict] = {}
        for r in _rows(cx, "SELECT * FROM labels WHERE source='person' AND doc_id IN (SELECT value FROM json_each(?))",
                       (json.dumps(sorted({t["doc_id"] for t in rows})),)):
            fw, lid = r["framework"], r["label_id"]
            self.label_at[lid] = at = (fw, r["code"], r["doc_id"])
            if is_tombstone(r["passage_id"]) or fw not in here or lid in there and lid not in had:   # (the last came in just now)
                continue
            if fw not in known:
                known[fw] = choices.remembered(cx, fw)
            cs = choices.with_row(choices.cleaned(here[fw].get(lid)), r, me, taken(r))
            shows, noted = choices.of_row(cs, r, [me]), known[fw].get(lid, {})
            for p, c in cs.items():
                sure = p == shows and not choices.bare(r) or p in noted and noted[p]["created_at"] == c["at"]
                ours.setdefault(at, {}).setdefault(p, {})[lid] = (c, sure)
        for t in rows:
            fw, lid = t["framework"], t["label_id"]
            self.label_at[lid] = at = (fw, t["code"], t["doc_id"])
            cs = _in_their_copy(choices.with_row(choices.cleaned(inc[there[lid][0]].get(there[lid][1], {})), t, sender), sender)
            shows = choices.of_row(cs, t, [sender])
            for p, c in cs.items():
                theirs.setdefault(at, {}).setdefault(p, {})[lid] = (c, p == shows and not choices.bare(t))
        newer: dict[str, dict[str, dict]] = {}
        leave: dict[str, dict[str, str]] = {}       # label here -> person -> the label their choice stands at
        for at, by in theirs.items():
            for p, in_file in by.items():
                mine = p == me and sender != me
                held = {**ours.get(at, {}).get("", {}), **ours.get(at, {}).get(me, {})} if mine else ours.get(at, {}).get(p, {})
                for x, (c, sure) in in_file.items():
                    if x in held and not mine and _one_choice(c, held[x][0]):
                        continue
                    for y, (h, known_) in held.items():   # (also where another choice of theirs stands at x here)
                        if y == x or not _one_choice(c, h):
                            continue
                        if mine:
                            skip.setdefault(x, {})[p] = y
                        elif y in in_file and (h["at"] in choices.times(in_file[y][0]) or p != sender and not sure):
                            continue
                        elif c["at"] >= h["at"] and (sure or not known_ and (p == sender or c["at"] > h["at"])):
                            leave.setdefault(y, {})[p] = x
                        else:
                            skip.setdefault(x, {})[p] = y
                            if c["at"] > h["at"]:    # (a newer word, of which the file does not know the place)
                                newer.setdefault(y, {})[p] = c
        for lid in {**leave, **newer}:
            row, gone = had.get(lid) or choices.label_row(cx, lid), leave.get(lid, {})
            fw = row["framework"]
            was = choices.cleaned(here[fw].get(lid))
            cs = {p: c for p, c in choices.with_row(was, row, me, taken(row)).items() if p not in gone}
            for p, c in newer.get(lid, {}).items():
                if p in cs:
                    cs[p] = choices.one(cs, p, c)
                    if p != sender:
                        people.note_via(cx, choices.VIA, choices.key(fw, lid, p), p, sender)
            choices.write(cx, fw, lid, was, cs)
            here[fw][lid] = {p: choices.dumps(c) for p, c in cs.items()}
            if cs:
                choices.put_row(cx, row, cs, choices.shown(cs, people.group(cx, me)))
                self.label_look.add(lid)
                if lid in had:
                    had[lid] = choices.label_row(cx, lid)
            else:
                moved[lid] = next(iter(gone.values()))
                had.pop(lid, None)
        return moved

    def _taken_back(self, cx: sqlite3.Connection) -> None:
        """A choice that went along to the code merged into (codebooks.py `_say_along`) while its own label waits is taken back
        with it: the person's word on the label that waits can come in later, or have been here before a third person's file
        brings the choice along again."""
        gone = {(fw, r[0]): {} for fw, codes in self.codes_here.items() for r in cx.execute(
            "SELECT passage_id FROM labels WHERE source='person' AND framework=? AND code NOT IN (SELECT value FROM json_each(?))",
            (fw, json.dumps(sorted(codes))))}
        for r in _rows(cx, "SELECT label_id, framework, passage_id, code FROM labels WHERE source='person'") if gone else ():
            if (at := gone.get((r["framework"], r["passage_id"]))) is not None:
                at[r["code"]] = r["label_id"]
        of = people.grouped(cx) if gone else None

        def stands(fw: str, lid: str, reviews: list[dict], p: str, e: dict) -> bool:
            """Whether the choice `e` of this person is still their word after the reviews of the label that waits (which can have
            an older one of theirs: they chose again after taking that back)."""
            cs = choices.read(cx, fw, lid)
            return choices.stands({**cs, p: choices.one(cs, p, choices.came_as(e, lambda x: ""))}, reviews, p, of)

        for (fw, _pid), at in gone.items():
            if not self.label_look & set(at.values()):
                continue
            waits = {c: lid for c, lid in at.items() if c not in self.codes_here[fw]}
            said = {c: got for c, lid in waits.items() if (got := codebooks._reviews_of(cx, lid, self.me))}
            if not said:
                continue
            for code, lid in at.items():
                had = {} if code in waits else choices.read(cx, fw, lid)
                to = dict(had)
                for p, c in had.items():
                    back = {x for x, e in choices.entries(c).items() if x in said and not stands(fw, waits[x], said[x], p, e)} if p else set()
                    if back:
                        to[p] = choices.parted(c, back)[1]
                        if not to[p]:
                            del to[p]
                if to and to != had:   # (what nobody else says stays with the word that takes it back)
                    choices.write(cx, fw, lid, had, to)
                    cx.execute("UPDATE labels SET merged_from=? WHERE label_id=?", (choices.mark(to), lid))
                    self.label_look.add(lid)

    def _show_choices(self, cx: sqlite3.Connection) -> None:
        """Each person's label shows the choice it is to show here (choices.py `shown`), once the file's choices and reviews
        are in: a colleague's review can take back a choice of theirs."""
        mine, taken = people.group(cx, self.me), choices.taken_from(cx, self.me)
        look = [r for r in _rows(cx, "SELECT * FROM labels WHERE source='person'") if r["label_id"] in self.label_look]
        reviews: dict[str, list[dict]] = {}
        for r in cx.execute(f"SELECT item_id, decision, person_id, decided_at, {choices.SAID_OF} FROM reviews WHERE item_kind='label' ORDER BY "
                            "decided_at, review_id") if look else ():
            reviews.setdefault(r[0], []).append({"decision": r[1], "who": r[2] or self.me, "at": r[3], "proposed": None,
                                                 "corrected": None, "note": None, "of": r[4]})
        stored, of = {fw: choices.raw(cx, fw) for fw in {r["framework"] for r in look}}, people.grouped(cx)
        notes: list[tuple[str, str, dict]] = []   # (the quote of a choice in the file that the row here does not show)
        for row in look:
            fw, lid = row["framework"], row["label_id"]
            had = choices.cleaned(stored[fw].get(lid))
            if not had:
                continue
            # (what the row of a label of the file said here is among its choices already: `_who_chose`)
            cs, said = had if lid in self.label_rows else choices.with_row(had, row, self.me, taken(row)), reviews.get(lid, [])
            choices.write(cx, fw, lid, had, cs)
            who = choices.showing(cs, said, mine, of)
            if (t := self.label_rows.get(lid)) and (whose := choices.of_row(cs, t, [self.sender["id"]])) not in (None, who):
                notes.append((choices.key(fw, lid, whose), whose, t))
            if choices.put_row(cx, row, cs, who, [row, *([self.label_rows[lid]] if lid in self.label_rows else [])]) and \
                    lid not in self.label_new and cs[who]["v"] != [row["relevance"], row["direction"]]:
                self.r["labels"] += 1
        choices.remember_many(cx, notes)

    def _decided_labels(self, cx: sqlite3.Connection) -> None:
        """Bug hunt, phase 2 (CR-7, SUSPECT-C1): a label of the AI's or of the keyword pass that someone decided on (a
        review here names it, this person's or one that came in) and that this copy does not hold comes in from the
        file, whatever AI or keyword work this copy has: else a colleague's agreement waits on an id with no row
        here, and the same label counts in one copy and not in the other.

        Looked up last, once the reviews are in, and from what is missing HERE. Both copies' labels have followed the
        codebook's renames and merges by then (`_follow_codebooks`), so nothing comes in for a decision whose label this copy
        holds, but while a rename waits for this person's word: *Follow* then joins the two."""
        from ..profile import label_id

        lack = {r[0] for r in cx.execute("SELECT DISTINCT item_id FROM reviews WHERE item_kind='label' AND item_id "
                                         "NOT IN (SELECT label_id FROM labels)")}
        if not lack:
            return
        rows = []
        for r in _rows(self.icx, "SELECT * FROM labels WHERE source IN ('model', 'keywords', 'meaning', 'both')"):
            if not self._doc_ok(r) or r["doc_id"] not in self.docs:
                continue
            fw = self.fw.get(r["framework"], r["framework"])
            if label_id(fw, self._id("passage_id", r["passage_id"]), r["code"], r["source"]) in lack:
                rows.append(r)

        def fix(t: dict) -> dict:
            t["label_id"] = label_id(t["framework"], t["passage_id"], t["code"], t["source"])
            return t

        self.r["labels"] += self._insert(cx, "labels", rows, fix=fix)

    # checks and theme runs --------------------------------------------------------------------
    def _kept(self, cx: sqlite3.Connection, kind: str) -> dict:
        """What this copy holds of one kind (KINDS): which units, which of them are sync-clash copies and of what, whose
        version each is and whether it came through someone else's file, and what each has been (versions.py)."""
        canon, fps = _canon(cx), _fingerprints(cx)
        copies, root = self._copies(cx, kind), roots(cx, kind)
        here = set(keys_of(cx, kind))
        took = {r[0]: (r[1], r[2]) for r in cx.execute("SELECT key, fp, person FROM sync_from WHERE kind=?", (kind,))}
        via = {r[0]: r[1] for r in cx.execute("SELECT key, author FROM sync_via WHERE kind=?", (kind + "-copy",))}
        for ck, c in copies.items():
            if root[ck] != c["of"]:  # hunt phase 2 (S9): a copy of a copy kept here is a version of the root
                cx.execute("UPDATE sync_copies SET of_key=? WHERE kind=? AND key=?", (root[ck], kind, ck))
                c["of"] = root[ck]
            # review S5: a copy that an earlier version brought up to date with another person's version kept the
            # first person's name. Where it still holds, unchanged, the state it took from that other person's own
            # file (`sync_from` says so), it is named after them
            if ck in here and ck in took and ck not in via and took[ck][1] and took[ck][1] != c["person_id"] and \
                    fps(unit_of(cx, kind, ck), canon)[0] == took[ck][0]:
                cx.execute("UPDATE sync_copies SET person_id=? WHERE kind=? AND key=?", (took[ck][1], kind, ck))
                c["person_id"] = took[ck][1]
        placed = {k: dict(s.split("=", 1) for s in states if "=" in s) for k, states in
                  self._seen(cx, PLACED + kind).items()}
        return {"here": here, "copies": copies, "seen": self._seen(cx, kind), "said": self._seen(cx, SAID + kind),
                "placed": placed, "flags": flags_of(cx, kind), "via": via, "took": took,
                "gone": {r[0] for r in cx.execute("SELECT key FROM sync_removed WHERE kind=?", (kind,))},
                "canon_here": canon, "fps": fps, "rep": self.r["checks" if kind == "check" else "themes"]}

    def _units(self, cx: sqlite3.Connection, kind: str) -> None:
        """Checks (kind "check") or theme runs ("themes"), one by one, those of the file that stand under the check's own
        id and its sync-clash copies alike. versions.py says whose version each is, and which of two is the newer:
        - new here: it comes in;
        - its maker's newer version takes the place of the one here (standins.py);
        - anyone else's, and one that is not newer than an edit made here, is kept beside it as a sync-clash copy
          `<id>-<mark>`, made once: it takes the place of the versions kept there that it was built on (`_follow`), and
          this copy holds each version once, and none that another version it holds has replaced (`_tidy`, `_merge_away`);
        - the same, or an older version of one here: nothing comes in but what people decided on it;
        - removed here, or a check still running there: not brought in;
        - 0.14.3: yours is older but still running here (work waiting for Claude Code, or being answered): yours stays
          as it is, theirs waits beside it, and the report says so (replacing it deleted that work, and the helper's
          answers then failed)."""
        st = self._kept(cx, kind)
        fps, here, copies_here, rep, canon_here = st["fps"], st["here"], st["copies"], st["rep"], st["canon_here"]
        canon_in = _canon(self.icx)
        # 0.19.0rc2: a document this copy keeps out (removed here: it cannot follow a colleague's newer reading of it)
        # is named in their version as this copy last read it. Another reading of a document this person removed is
        # no change of a check; named by their reading, every version of a check with an excerpt on it differed from
        # this copy's, and each round made a sync-clash copy of the last copy, without end
        held = {r[0] for r in cx.execute("SELECT doc_id FROM documents")}
        kept_out = {r[0] for r in cx.execute("SELECT key FROM sync_removed WHERE kind='document' AND fp IS NOT NULL")}
        canon_in = {**canon_in, **{d: canon_here[d] for d in kept_out - held if d in canon_here}}
        # what was removed keeps it out, unless the removal is known to be someone else's than its owner's (and not
        # this person's): a colleague who removed their own copy of another person's check or set of themes, a copy
        # this one did not hold yet, kept the owner's own from coming here at all (hunt phase 1, the sweep after
        # MERGE-6; as `_removed_by_owner` says, such a removal decides nothing). Without a known owner (made before
        # 0.18) or a name on the removal (before 0.14): kept out, as before
        owners = {k: o for k, o in cx.execute("SELECT key, owner FROM shares WHERE kind=?", (kind,)) if o}
        if self.icx.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='shares'").fetchone():
            for k, o in self.icx.execute("SELECT key, owner FROM shares WHERE kind=?", (kind,)).fetchall():
                if o:
                    owners.setdefault(k, o)
        seen_there, said_there = self._seen(self.icx, kind), self._seen(self.icx, SAID + kind)
        copies_there, root_there = self._copies(self.icx, kind), roots(self.icx, kind)
        if kind == "check":
            keys = self.icx.execute("SELECT hyp_id, text, queue FROM hypotheses ORDER BY created_at").fetchall()
        else:
            keys = [(r[0], None, None) for r in self.icx.execute("SELECT run_id FROM theme_runs ORDER BY created_at")]
        # A sync-clash copy is no one's but its keeper's: that a colleague removed theirs (they compared the two, and were
        # done with it) says nothing of the version, which this copy may never have had. `units`: the checks, or sets of
        # themes, that this copy or the file knows, so that a removed copy is known by the unit it was a version of
        units = here | set(owners) | set(root_there.values()) | {c["of"] for c in copies_here.values()} | {
            r[0] for r in keys}
        me = people.group(cx, self.me)

        def counts(k: str, by: str | None) -> bool:
            if any(k[:i] in units for i, x in enumerate(k) if x == "-"):  # (an id of a unit may hold a dash itself)
                return not by or by in me
            return not by or by == self.me or k not in owners or owners[k] == by

        removed = {k for k, by in cx.execute("SELECT key, person_id FROM sync_removed WHERE kind=?", (kind,)) if counts(k, by)}
        st |= {"canon_in": canon_in, "removed": removed}
        # (the checks the sender removed; a copy of one that they kept is no version beside theirs)
        gone_there = {r[0] for r in self.icx.execute("SELECT key FROM sync_removed WHERE kind=? AND person_id=?",
                                                     (kind, self.sender["id"]))}

        def held_copies(key: str) -> list[str]:
            return sorted(ck for ck, c in copies_here.items() if c["of"] == key and ck in here)

        for key, text, queue in keys:
            unit = unit_of(self.icx, kind, key)
            if kind == "themes":
                unit["theme_members"] = [m for m in unit["theme_members"] if self._doc_ok(m)]
            if queue == "waiting" or any(t["status"] in UNFINISHED for t in unit["tasks"]) or kind == "check" and being_chosen(unit):
                if kind == "check":
                    rep["running"].append(text)
                continue  # still running (a run still being named) in the sender's copy: it comes with a later file
            base = root_there.get(key, key)  # (of their sync-clash copy: what it is a version of)
            v = version_of(self.marks, kind, key, self.sender["id"], copies_there[key]["person_id"] if key in copies_there else None,
                           says=self.format_in >= MARKS, beside=base not in gone_there)
            v.history = seen_there.get(key, set()) | said_there.get(key, set())
            v.says(fps, unit, canon_in, key, base, self.placed_there.get((kind, key), {}), self.before_move.get((kind, key), ()))
            if key in removed and base == key:  # (of a copy, `_follow` says whether it still is the version removed here)
                # removed here. When you kept their version of it instead (a sync-clash copy), that copy follows theirs
                if held_copies(key):
                    self._follow(cx, kind, unit, key, key, st, v)
                elif kind == "check":
                    rep["removed_here"].append(text)
                else:
                    rep["removed_here"] += 1
                continue
            at = copies_there[key]["at"] if key in copies_there else None
            if base == key and key not in here:
                self._put(cx, kind, unit)
                here.add(key)
                self._became(cx, kind, key, unit, key, st, v)
                rep["new"] += 1
                self._tidy(cx, kind, key, st, v)  # (a third person's file may have brought versions to wait here before)
                continue
            if base != key and (base not in here or base in copies_here):
                if not v.states & st["seen"].get(base, set()):  # (a version you had and removed does not come back)
                    self._follow(cx, kind, unit, key, base, st, v, text=text, new=base not in removed, at=at)
                continue
            mine, c, maker, stand_in = self._check_here(cx, kind, base, st)
            makers = self._makers(cx, v, maker)
            how = self._to_check(cx, v, c, maker, stand_in)
            if how is None and kind == "check" and self._made_elsewhere(cx, base, mine, v):
                how = "newer"
            if how in ("same", "older"):
                if kind == "check":
                    rep["same" if how == "same" else "yours_newer"] += 1
                # hunt phase 2 (S17): an older version of theirs, while their own newer one is kept beside yours:
                # what the file says people decided on it goes to that copy, as when the copy's own record names
                # the version (`_follow`, "an older file"). Sent to your check, an older file added a judgement
                # there that the newer file had put on the copy
                theirs = [ck for ck in held_copies(base) if copies_here[ck]["person_id"] == v.author
                          and ck not in st["via"]] if how == "older" else []
                self._route_to(unit, key, base, theirs[0] if theirs else base)
                if how == "older" and stand_in and not v.relayed and not self._one_person(cx, v.author, c.author):
                    rep.setdefault("built_on", []).append({"text": text, "on": c.author})
                if how == "same" and v.sure:
                    # their maker's version, by the maker's own file or by a mark: it is the maker's from then on (no
                    # one else's file that says the same changes that back). Their own file: no longer relayed
                    one = self._one_person(cx, v.author, c.author)
                    if makers and not one or one and not v.relayed and (c.relayed or v.aside != c.aside) or \
                            not one and c.unsaid and not v.unsaid:
                        self._takes(kind, base, v)
                        st["took"][base] = (fps(mine, canon_here)[0], v.author)
                        self._known_as(st, base, v)
                    # what it was before, by its author's own word only: another's file lists what they made of it too
                    if not v.relayed and (makers or one):
                        self._remembers(cx, kind, base, st, v.states | v.history, set())
                self._tidy(cx, kind, base, st, v, linked=how == "older")
                continue
            if how == "waits":
                self._route_to(unit, key, base, base)
                continue
            # 0.18 (readings.py): a version that lost places when it was placed on your reading never replaces yours
            # (which has them): it comes in beside yours
            pre, must = self.before_move.get((kind, key)), stand_in and makers and v.sure
            if how == "newer" and self.lossy_move and pre and pre[2] not in named_as(fps, unit, canon_in, key, base):
                how = None
            if how == "newer" and _running(mine):  # 0.14.3: a round of it runs here: it stays, theirs waits beside it
                rep["running_here"].append(text if kind == "check" else key)
                how, must = None, makers or maker is None
            if how == "newer":
                from .. import history as versions

                versions.snapshot(self.ws, cx, kind, base,
                                  f"before bringing in {self.sender['name'] or 'a colleague'}'s version")
                if kind == "check":
                    self._note_counting(mine, unit, base, text)
                self._replace(cx, kind, mine, unit, key, base, base, st, v, c.states)
                self._became(cx, kind, base, unit, key, st, v)
                rep["updated"] += 1
                self._tidy(cx, kind, base, st, v)
                continue
            self._follow(cx, kind, unit, key, base, st, v, text=text, new=True, at=at, must=must)

    def _made_elsewhere(self, cx: sqlite3.Connection, key: str, mine: dict, v: Version) -> bool:
        """Whether the check here is this person's own as another computer of theirs was still making it (`check_ends.cut_off_in`),
        and `v` is what it became there: that takes its place, as a colleague's finished check does. Not once it was run again here."""
        from ..check_ends import ELSEWHERE

        return being_chosen(mine) and self._one_person(cx, v.author, self.me) and \
            cx.execute("DELETE FROM meta WHERE key=?", (ELSEWHERE + key,)).rowcount > 0

    def _became(self, cx: sqlite3.Connection, kind: str, key: str, unit: dict, iid: str, st: dict, v: Version) -> None:
        """The unit `key` under the check's own id is `v` now (in their file: `unit`, `iid`), and has been what it was."""
        self._takes(kind, key, v)
        self._remembers(cx, kind, key, st, v.states | v.history, set())
        self._placed(cx, kind, key, named_as(st["fps"], unit, st["canon_in"], iid, key),
                     self.before_move.get((kind, iid), ())[2:] or None)
        st["took"][key] = (st["fps"](unit_of(cx, kind, key), st["canon_here"])[0], v.author)
        self._known_as(st, key, v)

    def _replace(self, cx: sqlite3.Connection, kind: str, was: dict, unit: dict, key: str, base: str, to: str, st: dict,
                 v: Version, states: set[str]) -> None:
        """Their unit `key`, the version `v` of `base`, takes the place of the unit `to` here (`was`: its rows, `states`:
        what it says). A part its author removed since goes with what was decided on it. Where `v` was not built on the
        version that goes (its author's own word took the place of what someone else passed on), what the unit has been
        is forgotten: kept, it said that `v` was built on it, and the author's own file, which holds both, then brought
        the one that went to nobody."""
        if not states & v.history:
            for k in (kind, SAID + kind):
                cx.execute("DELETE FROM sync_seen WHERE kind=? AND key=?", (k, to))
            st["seen"].pop(to, None)
            st["said"].pop(to, None)
        self._drop(cx, kind, was)
        self._route_to(unit, key, base, to)
        self._put(cx, kind, unit)
        for c in was.get("user_claims", []):
            if not cx.execute("SELECT 1 FROM user_claims WHERE claim_id=?", (c["claim_id"],)).fetchone():
                self._forget_judgements(cx, c["claim_id"])

    def _follow(self, cx: sqlite3.Connection, kind: str, unit: dict, key: str, base: str, st: dict, v: Version,
                text: str | None = None, new: bool = False, at: str | None = None, must: bool = False) -> None:
        """The version `v` of `base` (in their file the unit `key`: `base` itself, or a sync-clash copy of it) is set
        against every version kept beside `base` here (`_between`). It takes the place of those it is newer than;
        where one says the same, is later or waits for its author's own file, only what people decided on `v` goes to
        that one; else, with `new`, it comes in as a copy of its own (one you removed does not come back). A copy with
        work under way stays as it is, with `v` beside it. `must`: the maker's, whose place another's version or work
        under way holds: it comes in also when a third person's was built on it."""
        fps, here, copies_here, rep = st["fps"], st["here"], st["copies"], st["rep"]
        ids = [key] + [c["claim_id"] for c in unit.get("user_claims", [])]
        plain = _plain(ids, key, base)
        fp_in = named_as(fps, unit, st["canon_in"], key, base)
        found: dict[str | None, list[str]] = {}
        versions: dict[str, Version] = {}
        for ck in sorted(ck for ck, c in copies_here.items() if c["of"] == base and ck in here):
            c, versions[ck] = self._version_here(cx, kind, ck, st)
            how = self._to_waiting(cx, kind, ck, st, v, versions[ck])
            if must and how == "older" and not self._one_person(cx, v.author, versions[ck].author):
                how = None
            found.setdefault(None if how == "newer" and _running(c) else how, []).append(ck)
        same, stale, older = found.get("same", []), found.get("newer", []), found.get("older", [])

        def one(ck: str, w: Version) -> bool:
            return self._one_person(cx, versions[ck].author, w.author)

        def takes(ck: str) -> None:
            """The copy `ck` holds `v` now."""
            cx.execute("DELETE FROM sync_seen WHERE kind=? AND key=?", (SAID + kind, ck))
            st["said"].pop(ck, None)
            self._remembers(cx, kind, ck, st, v.states, v.history - v.states if v.sure else set())
            self._placed(cx, kind, ck, fp_in, self.before_move.get((kind, key), ())[2:] or None)
            self._takes(kind, ck, v)
            st["took"].pop(ck, None)
            self._known_as(st, ck, v)

        if same or older:
            keep = (same or older)[0]
            self._route_to(unit, key, base, keep)
            if same:
                self._remembers(cx, kind, keep, st, v.states, v.history - v.states if v.sure and one(keep, v) else set())
                w = versions[keep]
                if one(keep, v) and not v.relayed and not w.changed and (w.relayed or v.aside != w.aside):
                    self._takes(kind, keep, v)  # their own file: no longer relayed
                    self._known_as(st, keep, v)
                elif v.sure and not one(keep, v) and (
                        self._one_person(cx, v.author, self._maker(cx, kind, base)) or w.unsaid and not v.unsaid):
                    # what the check's maker says is the maker's, whoever says it too; and a version that came without
                    # a word on whose it is has the name of whoever sent it until a file says whose it is
                    self._takes(kind, keep, v)
                    self._mark(cx, kind, keep, base, v.author, copies_here[keep]["at"])
                    copies_here[keep]["person_id"] = v.author
                    st["took"].pop(keep, None)
                    self._known_as(st, keep, v)
            elif not v.relayed and not one(keep, v) and not versions[keep].changed:
                rep.setdefault("built_on", []).append({"text": text, "on": versions[keep].author})
            for ck in same[1:] + stale:
                self._merge_away(cx, kind, ck, keep, base, st, ck in same and one(ck, versions[keep]))
            return
        if found.get("waits"):
            self._route_to(unit, key, base, found["waits"][0])
            return
        if stale:
            follow = stale[0]
            was = unit_of(cx, kind, follow)
            if kind == "check":
                self._note_counting(was, unit, follow, text, beside=base)
            self._replace(cx, kind, was, unit, key, base, follow, st, v, versions[follow].states)
            takes(follow)
            if copies_here[follow]["person_id"] != v.author:
                self._mark(cx, kind, follow, base, v.author)
                copies_here[follow] = {**copies_here[follow], "person_id": v.author, "at": self.at}
            for ck in stale[1:]:
                self._merge_away(cx, kind, ck, follow, base, st, False)
            rep["updated"] += 1
            return
        if not new:
            return
        # a copy of this unit that you removed held this very version, now or earlier (its own record of its states
        # stays when it is removed), or it is an older one of the person whose version you removed: it does not come
        # back, under whatever id, until they change it again
        for rk in st["removed"]:
            if rk not in here and rk.startswith(base + "-"):
                tag = rk[len(base) + 1:]
                as_rk = fps(unit, {**st["canon_in"], **{i: f"{plain.get(i, i)}-{tag}" for i in ids}})
                if (v.states | set(as_rk)) & st["seen"].get(rk, set()):
                    return
                whose = st["took"][rk][1] if rk in st["took"] else st["via"].get(rk)
                if v.states & st["said"].get(rk, set()) and self._one_person(cx, whose, v.author):
                    return
        # the copy's mark is made from the fingerprint 0.14.0 to 0.14.2 made, so every version marks it alike; their
        # own copy of it keeps the id it has there
        copy_id = f"{base}-{fp_in[1][:6]}"
        tail = key[len(base) + 1:] if key.startswith(base + "-") else ""
        if tail and "-" not in tail and key not in here:
            copy_id = key
        n = 0
        while copy_id in here and (copy_id in st["took"] or (kind, copy_id) in self.taken) or \
                copy_id in st["removed"] and st["seen"].get(copy_id):
            # (it held this version once and another since, or you removed it while it held another: `v` is neither)
            copy_id, n = f"{base}-{_sha(fp_in[1], v.author, *([n] if n else []))[:6]}", n + 1
        if copy_id in st["removed"]:
            return  # you removed their version of it: it does not come back (until they change it again)
        if copy_id in here:
            # a copy made from this very version (its mark) that holds another since: an older version of that copy
            # (made before copies remembered their versions): the copy stays as it is
            if copy_id in copies_here:
                self._route_to(unit, key, base, copy_id)
            return
        if kind == "check" and base in here:
            self._note_counting(unit_of(cx, kind, base), unit, copy_id, text, beside=base)
        self._route_to(unit, key, base, copy_id)
        self._put(cx, kind, unit)
        self._mark(cx, kind, copy_id, base, v.author, at)
        here.add(copy_id)
        copies_here[copy_id] = {"of": base, "person_id": v.author, "at": at or self.at}
        for i in ids:  # (a copy merged away earlier in this merge had this id: its parts are parts again)
            self.merged.pop(f"{plain.get(i, i)}-{copy_id[len(base) + 1:]}", None)
        takes(copy_id)
        rep["clash"].append({"hyp_id" if kind == "check" else "run_id": copy_id, "of": base, "text": text})

    def _tidy(self, cx: sqlite3.Connection, kind: str, key: str, st: dict, v: Version, linked: bool = False) -> None:
        """`key` itself says what `v` says: the versions kept beside it that say the same, or that `v` is newer than, go;
        a copy with work under way stays. `linked`: `key` is a later version than `v`, and only those `v` was built on
        go."""
        for ck in sorted(ck for ck, c in st["copies"].items() if c["of"] == key and ck in st["here"]):
            c, w = self._version_here(cx, kind, ck, st)
            how = self._to_waiting(cx, kind, ck, st, v, w)
            if how in ("same", "newer") and not _running(c) and not (linked and not w.states & v.history):
                self._merge_away(cx, kind, ck, key, key, st, how == "same" and self._one_person(cx, v.author, w.author))

    @staticmethod
    def _forget_judgements(cx: sqlite3.Connection, claim_id: str) -> None:
        cx.execute("DELETE FROM judgements WHERE claim_id=?", (claim_id,))
        cx.execute("DELETE FROM sync_via WHERE kind='judgement' AND substr(key, 1, ?) = ?", (len(claim_id) + 1, claim_id + "|"))

    def _merge_away(self, cx: sqlite3.Connection, kind: str, ck: str, into: str, base: str, st: dict,
                    states: bool) -> None:
        """The sync-clash copy `ck` of `base` is no longer needed (`into`, `base` itself or another copy
        of it, says the same or is a newer version of it). Its rows go; what people decided on its excerpts goes to
        `into`'s (of two judgements of one person the one in force stays: `_over`), and with `states` (both say the same
        and are one author's) so do the states it remembered. Not a removal: nothing is noted in `sync_removed`.

        A part of the copy that `into` does not have (its author removed the part since) goes with what
        was decided on it, as when a part is removed (judgements.delete_claim), at once and with its relayed marks;
        and `self.merged` says where each part went, for what this same file says people decided on the copy."""
        c = unit_of(cx, kind, ck)
        cids = [x["claim_id"] for x in c.get("user_claims", [])]
        plain = _plain([ck] + cids, ck, base)
        tag = into[len(base) + 1:] if into != base else ""
        there = {i: (f"{plain.get(i, i)}-{tag}" if tag else plain.get(i, i)) for i in [ck] + cids}
        # what this merge already sent to the copy (their unit that stood for it) goes on to `into`
        self.ids.update({k: there[v] for k, v in self.ids.items() if v in there})
        self.merged.update({k: there[v] for k, v in self.merged.items() if v in there})
        if kind == "check":
            for old in cids:
                to = there[old]
                if to != old and cx.execute("SELECT 1 FROM user_claims WHERE claim_id=?", (to,)).fetchone():
                    self.merged[old] = to
                    via = people.via(cx)

                    def judged(claim: str) -> dict[tuple[str, str], tuple]:
                        return {(t[1], t[2]): _judged(tuple(t), via.get(("judgement", f"{claim}|{t[1]}|{t[2]}")))
                                for t in cx.execute(f"SELECT {','.join(_JUDGEMENT)} FROM judgements WHERE claim_id=?",
                                                    (claim,))}

                    there_now = judged(to)
                    for (pg, who), j in judged(old).items():
                        k_old, k_new = (f"{c_}|{pg}|{who}" for c_ in (old, to))
                        if (pg, who) not in there_now or _over(j, there_now[(pg, who)]):
                            cx.execute("DELETE FROM judgements WHERE claim_id=? AND passage_id=? AND person_id=?",
                                       (to, pg, who))
                            cx.execute("UPDATE judgements SET claim_id=? WHERE claim_id=? AND passage_id=? AND "
                                       "person_id=?", (to, old, pg, who))
                            cx.execute("DELETE FROM sync_via WHERE kind='judgement' AND key=?", (k_new,))
                            cx.execute("UPDATE sync_via SET key=? WHERE kind='judgement' AND key=?", (k_new, k_old))
                    self.claims.add(to)
                self._forget_judgements(cx, old)
            self.claims -= set(cids)
        self._drop(cx, kind, c)
        if states:
            held, said = st["seen"].get(ck, set()), st["said"].get(ck, set())
            self._remembers(cx, kind, into, st, *((held, said) if into != base else (held | said, set())))
        for table, col in (("sync_copies", "key"), ("shares", "key"), ("sync_from", "key"), ("sync_seen", "key")):
            cx.execute(f"DELETE FROM {table} WHERE kind=? AND {col}=?", (kind, ck))
        cx.execute("DELETE FROM sync_seen WHERE kind IN (?, ?, ?) AND key=?", (PLACED + kind, FROM + kind, SAID + kind, ck))
        cx.execute("DELETE FROM sync_via WHERE kind=? AND key=?", (kind + "-copy", ck))
        st["said"].pop(ck, None)
        st["here"].discard(ck)
        st["copies"].pop(ck, None)
        st["via"].pop(ck, None)
        st["flags"].pop(ck, None)
        st["took"].pop(ck, None)
        self.taken.pop((kind, ck), None)

    def _note_counting(self, was: dict, unit: dict, here: str, text: str | None, beside: str | None = None) -> None:
        """K3 (DEC-1): their version of a check (`here` in this copy; `beside`: kept beside this copy's check of that
        id) counts the non-scientific documents where the version it replaces here did not, or the other way round."""
        change = counting_change(was, unit)
        if change is not None:
            self.counting.append({**change, "hyp_id": here, "text": text or change["text"], "beside": beside})

    def _route_to(self, unit: dict, key: str, base: str, to: str) -> None:
        """Their unit `key`, a version of `base` (`base` itself in their file, or their sync-clash copy of it), stands
        for `to` here (`base`, or a sync-clash copy of it kept here): its ids are rewritten to `to`'s, so what people
        decided on it goes there."""
        ids = [key] + [c["claim_id"] for c in unit.get("user_claims", [])]
        plain = _plain(ids, key, base)
        tag = to[len(base) + 1:] if to != base else ""
        mp = {i: (f"{plain.get(i, i)}-{tag}" if tag else plain.get(i, i)) for i in ids}
        mp = {i: v for i, v in mp.items() if i != v}
        self.ids |= mp
        # (review: also when `key` is `to`, a copy both hold under one id: left out, no judgement of the file on such
        # a copy came in at all)
        self.claims |= {mp.get(c["claim_id"], c["claim_id"]) for c in unit.get("user_claims", [])}

    def _put(self, cx: sqlite3.Connection, kind: str, unit: dict[str, list[dict]]) -> None:
        tasks_ = [dict(t, queued=0, claimed_by=None, claimed_at=None, access=None) for t in unit["tasks"]]
        if kind == "check":
            from ..tasks import _h

            # an excerpt's id is made of the task that read it and its passage (tasks.py): made again from their
            # names here, so a later reading of it (a stronger model) finds the same row
            tids = [t["task_id"] for t in unit["tasks"]]
            made: dict[str, str] = {}  # an id made here -> the excerpt of theirs it was made for
            # (those whose passage keeps its name here first: they keep the id it makes)
            for v in sorted(unit["verifications"], key=lambda v: (self._id("passage_id", v["passage_id"]) !=
                                                                  v["passage_id"], v["ver_id"])):
                hit = next((t for t in tids if f"v{_h(t, v['passage_id'])}" == v["ver_id"]), None)
                new = f"v{_h(self._id('task_id', hit), self._id('passage_id', v['passage_id']))}" if hit else \
                    (v["ver_id"] if self._id("subject_id", v["subject_id"]) == v["subject_id"]
                     else f"{v['ver_id']}-{_sha(self._id('subject_id', v['subject_id']))[:6]}")
                if made.get(new, v["ver_id"]) != v["ver_id"]:
                    # 0.18: two excerpts of theirs that only the naming here makes one (a document and its sync-clash
                    # copy that hold the same text, one document here) stay two, as in their copy: one row would make
                    # this copy's version of the check differ from theirs, and it would go back as a newer one
                    new = f"{new}-{_sha(v['passage_id'])[:6]}"
                made[new] = v["ver_id"]
                if new != v["ver_id"]:
                    self.ids[v["ver_id"]] = new
            for table in ("hypotheses", "user_claims", "verifications", "second_opinions"):
                self._insert(cx, table, unit[table], verb="OR REPLACE")
            self.claims |= {self._id("claim_id", c["claim_id"]) for c in unit["user_claims"]}
        else:
            for table in ("theme_runs", "themes", "theme_members"):
                self._insert(cx, table, unit[table], verb="OR REPLACE")
        self._insert(cx, "tasks", tasks_, verb="OR REPLACE", fix=lambda t: self._access_here(self._payload_here(t)))
        self._insert(cx, "results", unit["results"], verb="OR REPLACE")

    def _access_here(self, t: dict) -> dict:
        """Who may read what a task of theirs hands to the AI, as this copy says: worked out from its payload (named as
        here) and this copy's settings, never taken from the sender. Their copy may let Claude read a document this
        copy keeps for No AI, and an answered task is not relabelled when a setting changes, so *Ask a stronger
        model* would otherwise send its passages to Claude here. A payload that cannot be read, is empty or says only
        that its text was taken out names no document to go by: it stays here (`none`)."""
        from ..access import _default_from_cx, label_payload

        if self._dflt is None:
            self._dflt = _default_from_cx(self._cx)
        try:
            payload = json.loads(t.get("payload_json") or "null")
            lv = label_payload(self._cx, payload, dflt=self._dflt) if payload and payload != KEPT_OUT else "none"
        except (ValueError, TypeError):
            lv = "none"
        return dict(t, access=lv)

    def _payload_here(self, t: dict) -> dict:
        """0.18: a task of theirs whose payload came without the text of a document kept out of the shared folder
        (sync/folder.py) keeps this copy's own payload, with the text, when this copy has the task."""
        # (a payload that came as nothing counts too: a folder written before a payload that was not JSON went as a
        # marker had it so, and it must not take the words this copy holds)
        if t.get("payload_json") is None or '"kept_out": true' in t["payload_json"]:
            here = self.payloads_here.get(t["task_id"])
            if here:
                t = dict(t, payload_json=here)
        return t

    def _drop(self, cx: sqlite3.Connection, kind: str, unit: dict[str, list[dict]]) -> None:
        self.payloads_here.update({t["task_id"]: t["payload_json"] for t in unit["tasks"] if t.get("payload_json")})
        if kind == "check":
            cids = [c["claim_id"] for c in unit["user_claims"]]
            q = ",".join("?" * len(cids))
            if cids:
                cx.execute(f"DELETE FROM verifications WHERE subject_kind='user_claim' AND subject_id IN ({q})", cids)
                cx.execute(f"DELETE FROM second_opinions WHERE subject_id IN ({q})", cids)
                cx.execute(f"DELETE FROM user_claims WHERE claim_id IN ({q})", cids)
            cx.execute("DELETE FROM hypotheses WHERE hyp_id=?", (unit["hypotheses"][0]["hyp_id"],))
        else:
            rid = unit["theme_runs"][0]["run_id"]
            for t in ("theme_members", "themes", "theme_runs"):
                cx.execute(f"DELETE FROM {t} WHERE run_id=?", (rid,))
        for t in unit["tasks"]:
            cx.execute("DELETE FROM results WHERE task_id=?", (t["task_id"],))
            cx.execute("DELETE FROM tasks WHERE task_id=?", (t["task_id"],))

    def _checks(self, cx: sqlite3.Connection) -> None:
        self._units(cx, "check")
        for r in _rows(self.icx, "SELECT key, title FROM sync_removed WHERE kind='check'"):
            if cx.execute("SELECT 1 FROM hypotheses WHERE hyp_id=?", (r["key"],)).fetchone():
                self.r["checks"]["removed_there"].append(r["title"])

    def _themes(self, cx: sqlite3.Connection) -> None:
        self._units(cx, "themes")  # theme edits (reviews) are kept under the run's settings, not its id

    # judgements -----------------------------------------------------------------------------
    def _judgements(self, cx: sqlite3.Connection) -> None:
        """Each person's judgements of the excerpts of the checks this copy has: a newer one of the same person
        replaces theirs (a judgement taken back is a row without a verdict, so it is not brought back); then the one
        in force is worked out again (yours first). A row under this copy's own name never comes in (roles-p1, review
        L2: 0.14.3 took one that takes a judgement back; since a second computer is its own person, nothing honest
        writes under this id elsewhere, and a move keeps the id but the old computer stops). One that says other than
        this copy does, and is not older than its own, is recorded in `sync_refused` (DESIGN-roles §4.10).

        Roles (DESIGN-roles §4.8): a judgement of a third person (not the sender's) is relayed. It comes in when this
        copy has none of that person on that excerpt, labelled "via" the sender; it brings up to date only a row that
        came relayed itself, and never one that came from its author. The author's own row takes the place of a
        relayed one whatever its time (the relayed one is the word of whoever relayed it).

        F4b (hunt phase 2): a person's judgement belongs to the excerpt, whatever the version of the check. A
        colleague's newest row for an excerpt, a take-back included, then applies to every version of that check this
        copy holds that has the excerpt (`_by_excerpt`); this person's own rows (and those of their other account, by
        the owner's `same_as`) are not."""
        rows = [r for r in _rows(self.icx, "SELECT * FROM judgements") if self._part(r["claim_id"]) in self.claims]
        excerpt_of = self._excerpts(cx)
        if self.sender["id"] != self.me:
            self._refused_mine(cx, rows, excerpt_of)
        rows = [r for r in rows if r["person_id"] != self.me]
        cols = _JUDGEMENT
        sender = self.sender["id"]
        here = {(r[0], r[1], r[2]) for r in cx.execute("SELECT claim_id, passage_id, person_id FROM judgements")}
        via_here = people.relayed(cx, "judgement")
        first, relayed, gone = [], [], []
        for r in rows:
            t = self._row(r, cols)
            t = (self.merged.get(t[0], t[0]), *t[1:])
            key = f"{t[0]}|{t[1]}|{t[2]}"
            if t[2] == sender or t[2] == self.me:
                first.append(t)
                if key in via_here:  # the author's own row: in place of what was relayed, whatever its time
                    gone.append(key)
            elif (t[0], t[1], t[2]) not in here or key in via_here:
                relayed.append((key, t))
            # else: relayed, and this copy has the author's own row: left as it is
        if gone:
            for key in gone:
                c, p, who = key.split("|", 2)
                cx.execute("DELETE FROM judgements WHERE claim_id=? AND passage_id=? AND person_id=?", (c, p, who))
            people.first_hand(cx, "judgement", gone)
        upsert = (f"INSERT INTO judgements({','.join(cols)}) VALUES ({','.join('?' * len(cols))}) "
                  "ON CONFLICT(claim_id, passage_id, person_id) DO UPDATE SET verdict=excluded.verdict, "
                  "note=excluded.note, at=excluded.at, quote=excluded.quote, start=excluded.start, end=excluded.end "
                  "WHERE excluded.at > judgements.at OR (excluded.at = judgements.at AND excluded.verdict IS NULL "
                  "AND excluded.note IS NULL AND (judgements.verdict IS NOT NULL OR judgements.note IS NOT NULL))")
        # the rows of the file that changed a row here -> whether relayed (the statement's own rows, not what
        # triggers write, as in `_insert`)
        came: dict[tuple[str, str, str], bool] = {}
        for t in first:
            if cx.execute(upsert, t).rowcount > 0:
                came[t[:3]] = False
        for key, t in relayed:
            if cx.execute(upsert, t).rowcount > 0:
                came[t[:3]] = True
                people.note_via(cx, "judgement", key, t[2], sender)
        self._rows_to_judge(cx)
        written = self._by_excerpt(cx, excerpt_of, [(t, None) for t in first] + [(t, sender) for _k, t in relayed])
        # the report counts what this copy holds now: a row of the file that `_by_excerpt` then replaced (by the row in
        # force on another version of the excerpt) is counted with those, not as come in
        kept = [v for k, v in came.items() if k not in written]
        self.r["judgements"] = len(kept)
        self.r["via"] += sum(kept)
        self.r["judgements_elsewhere"] = len(written)
        people.refresh(cx, self.claims | {k[0] for k in written}, self.me)

    def _rows_to_judge(self, cx: sqlite3.Connection) -> None:
        """A colleague judged an excerpt nobody read, of a part that was stopped, failed or is not answered yet: their copy
        made its row then (`judgements._row_for_unread`), and the check itself is the same, so its rows do not come in
        with it (`fingerprints._for_a_judgement`). This copy makes its own."""
        from ..claimcheck import _unread_row
        from ..tasks import check_task_ids_sql

        parts = sorted(self.claims)
        for i in range(0, len(parts), 500):
            q = ",".join("?" * len(parts[i:i + 500]))
            for c, pg in cx.execute(
                    f"SELECT DISTINCT claim_id, passage_id FROM judgements j WHERE claim_id IN ({q}) AND (verdict IS NOT NULL "
                    "OR note IS NOT NULL) AND NOT EXISTS (SELECT 1 FROM verifications v WHERE v.subject_kind='user_claim' AND "
                    "v.subject_id=j.claim_id AND v.passage_id=j.passage_id)", parts[i:i + 500]).fetchall():
                cond, args = check_task_ids_sql(c)
                for tid, pl in cx.execute(f"SELECT task_id, payload_json FROM tasks WHERE +kind='check' AND status != 'done' "
                                          f"AND {cond}", args).fetchall():
                    p = next((p for p in task_passages(pl) if p.get("passage_id") == pg), None)
                    if p is not None and isinstance(p.get("doc_id"), str):
                        _unread_row(cx, tid, c, p)
                        break

    def _part(self, claim_id: Any) -> Any:
        """The file's part's id here; of a copy merged away in this merge, the part that took its place (review S4)."""
        c = self._id("claim_id", claim_id)
        return self.merged.get(c, c)

    def _refused_mine(self, cx: sqlite3.Connection, rows: list[dict], excerpt_of: dict[str, tuple[str, str]]) -> None:
        """A row under this copy's own id in the sender's file that says other than this copy does, and is not older
        than this person's own word on the excerpt, is recorded in `sync_refused` (it never comes in: `_judgements`).
        F4b: a judgement belongs to the excerpt, so the colleague's copy holds this person's row on every version of
        the check it has; this person's own word is then their rows (a take-back included) on any version of that
        excerpt here. Not refused: one that says what a row of theirs says, or is older than one of theirs (their own
        later change or take-back). Still refused: one that says something else, and is as new as or newer than all
        of theirs, or one on an excerpt where they hold nothing (unless they removed that version: below)."""
        from ..ownership import record_refused

        rows = [r for r in rows if r["person_id"] == self.me]
        if not rows:
            return
        word: dict[tuple[str, str, str], list[tuple]] = {}  # (check, part, passage) -> this person's rows on it
        for c, pg, v, n, at in cx.execute("SELECT claim_id, passage_id, verdict, note, at FROM judgements WHERE "
                                          "person_id=?", (self.me,)):
            word.setdefault((*excerpt_of.get(c, (c, c)), pg), []).append((v, n, at or ""))
        removed = [(k, _second(at)) for k, at in cx.execute("SELECT key, at FROM sync_removed WHERE kind='check' AND "
                                                            "person_id=?", (self.me,))]
        for r in rows:
            c, pg = self._part(r["claim_id"]), self._id("passage_id", r["passage_id"])
            ex = excerpt_of.get(c, (c, c))
            said, at = (r["verdict"], r["note"]), r["at"] or ""
            if any((v, n) == said or at_ > at for v, n, at_ in word.get((*ex, pg), ())):
                continue
            # this person removed one of the versions of this check (the check itself or any clash copy of it) at or
            # after this row was made: removing it removed their judgements on it, so the colleague's copy, which held
            # them, sends them back. The row may sit on a version they kept (it is said by the excerpt, not by the
            # version): what the removal covers is their earlier word on that check, not a row someone else wrote under
            # their name: it is not taken (no row under this id ever is) and not recorded. One made after the removal
            # is still recorded. (A removal's time is to the second, a judgement's finer)
            made = _second(at)
            if made is not None and any((k == ex[0] or k.startswith(ex[0] + "-")) and when is not None and made <= when
                                        for k, when in removed):
                continue
            record_refused(cx, "judgement", f"{c}|{pg}", {**r, "claim_id": c, "passage_id": pg},
                           self.sender["id"], None)

    @staticmethod
    def _excerpts(cx: sqlite3.Connection) -> dict[str, tuple[str, str]]:
        """F4b: each check's part here -> (the check it is a version of, the part's id in that check): a sync-clash
        copy `<id>-<mark>` names its parts `<part>-<mark>` (`_plain`), so a part of every version of a check is one
        part."""
        copies = dict(cx.execute("SELECT key, of_key FROM sync_copies WHERE kind='check'").fetchall())
        out: dict[str, tuple[str, str]] = {}
        for cid, hid in cx.execute("SELECT claim_id, hyp_id FROM user_claims").fetchall():
            base, met = hid or cid, set()
            while base in copies and base not in met:   # (a copy of a copy stands for the check at the root)
                met.add(base)
                base = copies[base]
            out[cid] = (base, _plain([cid], hid, base).get(cid, cid) if hid else cid)
        return out

    def _by_excerpt(self, cx: sqlite3.Connection, excerpt_of: dict[str, tuple[str, str]],
                    came: list[tuple[tuple, str | None]]) -> set[tuple[str, str, str]]:
        """F4b (hunt phase 2): a person's judgement belongs to the excerpt, whatever the version of the check. For
        every check this merge touched, each colleague's row in force for an excerpt (of all the rows of theirs on that
        excerpt of any version here, and those of the file, `came`: (row, who relayed it)) is written onto every
        version here that has the excerpt (and onto any other row of theirs on it). Which row is in force: `_over`. A
        take-back so takes the judgement off every version that holds it. A row written takes its source's "via"
        (`sync_via`).
        Your own rows are neither read nor written here: those under this copy's id, and (as `people.refresh` and
        `sharing` count them yours) those of your other account (the owner's `same_as`), which otherwise come in as
        a colleague's. Returns the rows written, (part, passage, person)."""
        roots = {excerpt_of[c][0] for c in self.claims if c in excerpt_of}
        parts = sorted(c for c, ex in excerpt_of.items() if ex[0] in roots)
        if not parts:
            return set()
        yours = people.group(cx, self.me)
        cols = _JUDGEMENT
        via = dict(cx.execute("SELECT key, via FROM sync_via WHERE kind='judgement'").fetchall())

        here: dict[tuple[str, str, str], tuple] = {}  # (part, passage, person) -> (row, rank, via)
        held: dict[tuple[str, str, str], set[str]] = {}  # (check, part, passage) -> the versions' parts that have it
        best: dict[tuple, tuple] = {}  # (check, part, passage, person) -> the (row, rank, via) in force
        rows_of: dict[tuple, list[str]] = {}  # (check, part, passage, person) -> the parts with a row of theirs
        q_yours = ",".join("?" * len(yours))
        for i in range(0, len(parts), 500):
            chunk = parts[i:i + 500]
            q = ",".join("?" * len(chunk))
            for r in cx.execute(f"SELECT {','.join(cols)} FROM judgements WHERE claim_id IN ({q}) AND person_id NOT "
                                f"IN ({q_yours})", (*chunk, *yours)):
                t = tuple(r)
                by = via.get(f"{t[0]}|{t[1]}|{t[2]}")
                here[t[:3]] = x = _judged(t, by)
                g = (*excerpt_of[t[0]], t[1], t[2])
                rows_of.setdefault(g, []).append(t[0])
                if g not in best or _over(x, best[g]):
                    best[g] = x
            for c, pg in cx.execute(f"SELECT subject_id, passage_id FROM verifications WHERE subject_kind='user_claim' "
                                    f"AND subject_id IN ({q})", chunk):
                held.setdefault((*excerpt_of[c], pg), set()).add(c)
        for t, by in came:
            if t[2] in yours or t[0] not in excerpt_of or excerpt_of[t[0]][0] not in roots:
                continue
            x, g = _judged(t, by), (*excerpt_of[t[0]], t[1], t[2])
            if g not in best or _over(x, best[g]):
                best[g] = x
        written: set[tuple[str, str, str]] = set()
        insert = f"INSERT OR REPLACE INTO judgements({','.join(cols)}) VALUES ({','.join('?' * len(cols))})"
        for g, x in best.items():
            t, _rk, by = x
            pg, who = g[2], g[3]
            take_back = t[3] is None and t[4] is None
            for c in held.get(g[:3], set()).union(rows_of.get(g, ())):
                k = (c, pg, who)
                y = here.get(k)
                if (y is not None and not _over(x, y)) or (y is None and take_back):
                    continue  # (a take-back goes only where there is something of theirs to take back)
                cx.execute(insert, (c, *t[1:]))
                if by is None:
                    people.first_hand(cx, "judgement", ["|".join(k)])
                else:
                    people.note_via(cx, "judgement", "|".join(k), who, by)
                written.add(k)
        return written

    # reviews, links between terms, the bibliography -------------------------------------------
    def _reviews(self, cx: sqlite3.Connection) -> None:
        """Every person's reviews (of labels, links, themes, the SDG pack's claims): a log, so a review that is not
        here yet is added; which one counts is decided when they are read (yours first, people.review_order). A
        review its author took back (*Clear*, *Undo*) is noted as removed: it is not brought back, and it goes from
        the other copies too.

        Roles (§4.8): a review of a third person comes in labelled "via" the sender, until its author's own file
        brings it; that a third person took one back is applied only from their own file (relayed, it is held back
        and counted)."""
        sender = self.sender["id"]
        gone_here = {r[0] for r in cx.execute("SELECT key FROM sync_removed WHERE kind='review'")}
        held_rows = _rows(cx, "SELECT * FROM reviews")
        have = {people.review_key(dict(r)) for r in held_rows}
        # each review held here by its key, with the person who wrote it (one without a name is this copy's own,
        # from before 0.14: people.review_order): a note that names a review by its key alone is read by these
        held = {people.review_key(dict(r)): {c: (r.get(c) if c != "person_id" else r.get(c) or self.me)
                                             for c in people.REVIEW_KEY} for r in held_rows}
        # a label of a document read again can stand at one passage here and at another there (`_where_they_stand`): the same
        # review of it is told by its person, time and decision, and stands where its author's own file has it
        def act(x: dict) -> tuple:
            return (x["person_id"] or self.me, x["field"], x["decision"], x["corrected"], x["decided_at"], *self.label_at[x["item_id"]])

        def here_at(x: dict) -> dict:
            """The review `x` of the file at the label its person's choice stands at here."""
            to = self.label_skip.get(x["item_id"], {}).get(x["person_id"])
            return {**x, "item_id": to} if to and x["item_kind"] == "label" else x

        acts: dict[tuple, dict[str, dict]] = {}
        for x in held_rows if self.label_at else ():
            if x["item_kind"] == "label" and x["item_id"] in self.label_at:
                acts.setdefault(act(x), {})[x["item_id"]] = x
        in_file: dict[tuple, set[str]] = {}
        for r in _rows(self.icx, "SELECT * FROM reviews WHERE item_kind='label'") if acts else ():
            named = here_at({**r, "item_id": self._id("item_id", r["item_id"]), "person_id": r["person_id"] or sender})
            if named["item_id"] in self.label_at:
                in_file.setdefault(act(named), set()).add(named["item_id"])
        for r in _rows(self.icx, "SELECT * FROM sync_removed WHERE kind='review'"):
            try:  # the review's own fields, named as here (a label's id may differ in this copy)
                f = json.loads(r["title"] or "")
            except ValueError:
                f = None
            if isinstance(f, dict):
                f = here_at({c: self._id(c, f.get(c)) for c in people.REVIEW_KEY})
                key = people.review_key(f)
                if key not in have and f["item_id"] in self.label_at and (at := acts.get(act(f))):
                    f = {**f, "item_id": next(iter(at))}
                    key = people.review_key(f)
            else:
                # a note without the review's fields (the app always writes them: people.forget_reviews): whose review
                # it takes back is the review held here under that key. Taken as it came, it removed any review with
                # that key, this person's own included (hunt phase 1, MERGE-2); one not held here takes nothing back
                key = r["key"]
                f = held.get(key)
                if f is None:
                    continue
            if key in gone_here:
                continue
            # relayed (or a note that one person took back another's review): not applied. Never one in this
            # person's own name: their reviews are taken back here, by them, and from nowhere else (ownership.py,
            # "What a file cannot do", 3)
            if r["person_id"] != sender or r["person_id"] == self.me or f.get("person_id") not in (None, sender):
                if key in have:
                    self.r["held_back"] += 1
                continue
            people.forget_reviews(cx, reviews=[f], at=r["at"], person_id=r["person_id"])
            self.label_look.add(f.get("item_id"))
            gone_here.add(key)
            have.discard(key)
            people.first_hand(cx, "review", [key])  # gone, whoever had relayed it
        via_here = people.relayed(cx, "review")
        # what each person decided of each item, as this copy holds it from that person's own file: a relayed review
        # never comes in beside it. Reviews are a log whose latest row counts (profile._decisions), so a relayed one,
        # dated later, overruled the author's own decision, and the author's own files never ended it (hunt phase 1,
        # MERGE-5); judgements keep to the same rule (`_judgements`)
        def item(x: dict) -> tuple:
            return x.get("item_kind"), x.get("item_id"), x.get("field")

        held_rows = _rows(cx, "SELECT * FROM reviews")
        first_hand_of = {(*item(x), x.get("person_id") or self.me) for x in held_rows
                         if people.review_key(x) not in via_here}
        rows, own, relayed = [], [], []
        theirs: set[str] = set()      # the sender's own reviews in their file, and the items they are of
        their_items: set[tuple] = set()
        for r in _rows(self.icx, "SELECT * FROM reviews ORDER BY review_id"):
            r.pop("review_id", None)
            r["person_id"] = r.get("person_id") or self.sender["id"]
            if r["person_id"] == self.me:
                continue  # 0.14.3: yours are here already (or you took them back): a file cannot add one in your name
            named = here_at({c: self._id(c, v) for c, v in r.items()})
            r["item_id"] = named["item_id"]
            k = people.review_key(named)
            if acts and named["item_kind"] == "label" and named["item_id"] in self.label_at:
                here = acts.get(act(named), {})
                at_other = [y for lid, y in here.items() if lid not in in_file[act(named)]] if named["item_id"] not in here else []
                if at_other and r["person_id"] != sender:
                    continue
                for y in at_other:
                    cx.execute("DELETE FROM reviews WHERE review_id=?", (y["review_id"],))
                    people.first_hand(cx, "review", [people.review_key({**y, "person_id": y["person_id"] or self.me})])
                    self.label_look.add(y["item_id"])
            if r["person_id"] == sender:
                theirs.add(k)
                their_items.add(item(named))
                if k in via_here:
                    own.append(k)
            elif (*item(named), r["person_id"]) in first_hand_of:
                continue  # relayed, and this copy has the author's own word on it: left as it is
            if k not in have and k not in gone_here:
                have.add(k)
                rows.append(r)
                if r["person_id"] != sender:
                    relayed.append((k, r["person_id"]))
        # the author's own file ends what was relayed in their name of the items it holds: a relayed review it does not
        # hold is the word of whoever relayed it (as a relayed judgement gives way to the author's own row)
        ended = [x["review_id"] for x in held_rows if x.get("person_id") == sender and item(x) in their_items
                 and people.review_key(x) in via_here and people.review_key(x) not in theirs]
        for rid in ended:
            cx.execute("DELETE FROM reviews WHERE review_id=?", (rid,))
        self.label_look |= {self._id("item_id", r["item_id"]) for r in rows} | {x["item_id"] for x in held_rows
                                                                                if x["review_id"] in ended}
        self.r["reviews"] = self._insert(cx, "reviews", rows, verb="")
        for k, author in relayed:
            people.note_via(cx, "review", k, author, sender)
        self.r["via"] += len(relayed)
        people.first_hand(cx, "review", own + [people.review_key(x) for x in held_rows if x["review_id"] in ended])

    def _links(self, cx: sqlite3.Connection) -> int:
        """Links between terms: one this copy does not hold comes in; yours are kept.

        Hunt phase 2 (S10): a link a person made by hand (source "person": one row for a pair, with the time it was
        made) that they made again with another relation takes the place of the one this copy took from them.
        Second review (S8): by the rule at `ROW_LINK`, not by the link's mark of sharing (the mark stays its first
        owner's when you make the link again yourself): only a link this copy took from this sender and did not make
        again, only by their later stamp (an older file puts nothing back), and never over a link made here.
        Third review (R3-1): and from the link's owner's own file (its mark of sharing here names the sender), when
        the link here is still exactly as this copy took it, from whomever: a link that came through a third
        person's file followed that person only, and its owner's own later change never arrived."""
        from .. import sharing

        rows = _rows(self.icx, "SELECT * FROM concept_links")
        had = {(r[0], r[1]) for r in cx.execute("SELECT a, b FROM concept_links WHERE source='person'")}
        n = self._insert(cx, "concept_links", rows)
        for r in rows:
            if r.get("source") != "person":
                continue
            key = f"{r['a']}|{r['b']}"
            h = cx.execute("SELECT relation, created_at FROM concept_links WHERE a=? AND b=? AND source='person'",
                           (r["a"], r["b"])).fetchone()
            if h is None:
                continue
            if (r["a"], r["b"]) not in had:
                if (h[0], h[1]) == (r["relation"], r.get("created_at")):  # new here: taken from the sender
                    self._took_row(cx, ROW_LINK, key, h[1], _said(h[0]))
                continue
            via = self._as_taken(cx, ROW_LINK, key, h[1], _said(h[0]), r.get("created_at"))
            if via is None:
                continue
            if via != self.sender["id"]:
                mark = sharing.state(cx, "link", key, self.me)
                if mark["mine"] or mark["owner"] != self.sender["id"]:
                    continue
            cx.execute("UPDATE concept_links SET relation=?, confidence=?, quote_a=?, quote_b=?, model=?, created_at=? "
                       "WHERE a=? AND b=? AND source='person'",
                       (r["relation"], r.get("confidence"), r.get("quote_a"), r.get("quote_b"), r.get("model"),
                        r["created_at"], r["a"], r["b"]))
            self._took_row(cx, ROW_LINK, key, r["created_at"], _said(r["relation"]))
            had.add((r["a"], r["b"]))
            if h[0] != r["relation"]:
                n += 1
        self.r["links"] = n
        return n

    def _group_names(self, cx: sqlite3.Connection) -> None:
        """D1, the last part: the names of the concept map's groups (groupnames.merge has the rules). A quote comes in
        only for a document this copy holds, under its id here."""
        from .. import groupnames

        there = {r[0] for r in self.icx.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "concept_group_names" not in there:
            return
        names = _rows(self.icx, "SELECT * FROM concept_group_names")
        quotes = _rows(self.icx, "SELECT * FROM concept_group_quotes") if "concept_group_quotes" in there else []
        removed = _rows(self.icx, "SELECT * FROM sync_removed WHERE kind=?", (groupnames.REMOVED,))

        def doc_here(q: dict) -> dict | None:
            if not self._doc_ok(q):
                return None
            cols = list(q)
            q = dict(zip(cols, self._row(q, cols)))
            d = self.docs.get(q.get("doc_id"), q.get("doc_id"))
            if not cx.execute("SELECT 1 FROM passages WHERE passage_id=? AND doc_id=?", (q.get("passage_id"),
                                                                                         d)).fetchone():
                return None
            return {**q, "doc_id": d}

        self.r["group_names"] = groupnames.merge(cx, names, quotes, removed, self.sender["id"], self.me, doc_here)

    def _bibliography(self, cx: sqlite3.Connection) -> None:
        theirs = self.inc.meta("bibliography")
        if not theirs:
            return
        mine = self.ws.meta("bibliography")
        same = mine and all(mine.get(k) == theirs.get(k) for k in ("kind", "library", "collection", "format"))
        if mine and not same:
            self.r["bibliography"] = "kept_yours"
            return
        # a work's attachments without where they are on the sender's computer (as `sharing.without_paths` sends them):
        # a path in a colleague's file may name a file of this one, which *Add the files the bibliography has* would
        # then add to the project
        from ..sharing import without_paths

        self._insert(cx, "bib_items", [dict(r, files_json=without_paths(r.get("files_json")))
                                       for r in _rows(self.icx, "SELECT * FROM bib_items")])
        here = bibchoices.links(cx)
        there = {(k[0], self.docs[k[1]]): r for k, r in bibchoices.links(self.icx).items() if k[1] in self.docs}
        self._insert(cx, "bib_links", [r for k, r in there.items() if k not in here and r["status"] not in bibchoices.DECIDED])
        self._who_decided(cx, {k: r for k, r in there.items() if r["status"] in bibchoices.DECIDED})
        if not mine:
            self.ws.set_meta("bibliography", theirs, cx)
        self.r["bibliography"] = "merged" if mine else "new"

    def _who_decided(self, cx: sqlite3.Connection, there: dict[tuple, dict]) -> None:
        """Who decided what of the bibliography in the file joins who decided it here, by the rule for labels (`_who_chose`): of
        one person's decisions the later stands, one taken back included, whoever's file brings it. `there`: the file's rows that are
        decided, by their documents here."""
        sender, me = self.sender["id"], self.me
        works = {r[0] for r in cx.execute("SELECT item_key FROM bib_items")}
        inc = {(k[0], self.docs[k[1]]): cs for k, cs in bibchoices.held(self.icx).items() if k[1] in self.docs}
        held, known = bibchoices.held(cx), bibchoices.now_said(cx, me)
        mine = people.group(cx, me)
        via: list[tuple[str, str]] = []
        own: list[str] = []
        for pair in {**there, **inc}:
            if pair[0] not in works:
                continue
            got = _in_their_copy(bibchoices.with_row(inc.get(pair, {}), there.get(pair), sender), sender)
            to = dict(known.get(pair, {}))
            if sender != me and (c := got.pop(me, None)) and c["v"][0] and me not in to and (
                    "" not in to or to[""]["at"] in c.get("was", ())):
                to[""] = {**{k: x for k, x in c.items() if k != "was"}, "how": "copy"}   # (known nowhere here: its document came again)
            before = dict(to)
            for p, c in got.items():
                if people.ID_RE.fullmatch(p):
                    to[p] = choices.one(to, p, c)
            to = choices.settled(to)
            bibchoices.write(cx, pair, held.get(pair, {}), to)
            cx.execute("DELETE FROM sync_from WHERE kind=? AND key=?", (bibchoices.NOTE, f"{pair[0]}|{pair[1]}"))
            own.append(bibchoices.key(pair, sender))
            via += [(bibchoices.key(pair, p), p) for p in got if p in to and p != sender and to[p] != before.get(p)]
            if bibchoices.show(cx, pair, to, mine, [there[pair]] if pair in there else ()):
                self.unlinked = True
        people.first_hand(cx, choices.VIA, own)
        for k, author in via:
            people.note_via(cx, choices.VIA, k, author, sender)

    def _log_and_notes(self, cx: sqlite3.Connection) -> None:
        """0.16: the colleague's research log entries and notes: theirs come in (or are brought up to date), yours stay as
        they are, and what you removed stays removed."""
        from .. import notes, researchlog

        def fix(r: dict) -> dict | None:
            if not self._doc_ok(r):
                return None
            cols = list(r)
            return dict(zip(cols, self._row(r, cols)))

        here = {r[0] for r in cx.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        there = {r[0] for r in self.icx.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "research_log" in there and "research_log" in here:
            # hunt phase 2 (F5): a note of a rename (`document-title`) is about the renamer's copy only
            # (`sharing.LOCAL_LOG_KINDS`): a whole copy sent to a colleague holds it, and does not bring it in
            log = [r for r in _rows(self.icx, "SELECT * FROM research_log ORDER BY at") if r["kind"] != "document-title"]
            self.r["log"] = researchlog.merge(cx, log, fix, self.sender["id"], self.r, first_hand=self.first_hand)
        if "notes" in there and "notes" in here:
            self.r["notes"] = notes.merge(cx, _rows(self.icx, "SELECT * FROM notes"), fix, self.sender["id"], self.r,
                                          first_hand=self.first_hand)
        # a note or an entry its own author removed in their copy goes here too (and stays gone). Roles (§4.8): only
        # from the author's own file; relayed, the removal is held back (and counted when it would have removed a row)
        for r in _rows(self.icx, "SELECT * FROM sync_removed WHERE kind IN ('note', 'log')"):
            table, col = ("notes", "note_id") if r["kind"] == "note" else ("research_log", "entry_id")
            if table not in here:
                continue
            row = cx.execute(f"SELECT person_id FROM {table} WHERE {col}=?", (r["key"],)).fetchone()
            if r["person_id"] == self.me:
                continue  # this person's own removals are made here, never taken from a file (ownership.py, rule 3)
            if r["person_id"] != self.sender["id"]:
                if row is not None and row[0] != self.me and row[0] == r["person_id"]:
                    self.r["held_back"] += 1
                continue
            if row is not None and row[0] != self.me and row[0] == r["person_id"]:
                cx.execute(f"DELETE FROM {table} WHERE {col}=?", (r["key"],))
                people.first_hand(cx, r["kind"], [r["key"]])  # gone, whoever had relayed it
                # its author's removal, proven by the row it removed: in place of a note of removal that someone
                # else wrote of it before (that one kept out only a row of theirs: notes.merge, researchlog.merge)
                cx.execute("INSERT OR REPLACE INTO sync_removed(kind, key, title, at, person_id) VALUES (?,?,?,?,?)",
                           (r["kind"], r["key"], r["title"], r["at"], r["person_id"]))
            elif row is None:
                # one not held here: noted under the name of whoever removed it, so it keeps out only a row of theirs
                # (notes.merge and researchlog.merge read the name; hunt phase 1, MERGE-6)
                held = cx.execute("SELECT person_id FROM sync_removed WHERE kind=? AND key=?",
                                  (r["kind"], r["key"])).fetchone()
                if held is None:
                    cx.execute("INSERT INTO sync_removed(kind, key, title, at, person_id) VALUES (?,?,?,?,?)",
                               (r["kind"], r["key"], r["title"], r["at"], r["person_id"]))
                elif held[0] and r["person_id"] and held[0] != r["person_id"]:
                    # someone else said first that they removed it: this one is kept beside it, so the author's own
                    # removal keeps the note out whichever came first (hunt phase 1.5, MERGE-6; common.ALSO_REMOVED)
                    cx.execute("INSERT OR IGNORE INTO sync_removed(kind, key, title, at, person_id) VALUES (?,?,?,?,?)",
                               (ALSO_REMOVED[r["kind"]], f"{r['key']}|{r['person_id']}", None, r["at"],
                                r["person_id"]))

    def _other_tables(self, cx: sqlite3.Connection) -> None:
        """The SDG pack's tables, an add-on's, the record of model runs: rows not here yet come in (yours are kept)."""
        here = {r[0] for r in cx.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        n = 0
        for (table,) in self.icx.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall():
            if table in LOCAL_ONLY or table in OWN_RULES or table not in here or table.startswith("sqlite_"):
                continue
            rows = [r for r in _rows(self.icx, f"SELECT * FROM {table}") if self._doc_ok(r)]
            if _pk(cx, table):
                n += self._insert(cx, table, rows)
            else:
                cols = [c for c in _cols(cx, table) if rows and c in rows[0]]
                have = {tuple(r) for r in cx.execute(f"SELECT {','.join(cols)} FROM {table}")} if cols else set()
                # a row that differs from every row here is added, unless a UNIQUE column says it is the same one
                # (yours stays, as in a table with a key): without OR IGNORE that stopped the whole merge
                n += self._insert(cx, table, rows, fix=lambda t: None if tuple(t[c] for c in cols) in have else t)
        # the SDG pack's verifications (of VCA claims) are rows of a shared table: those not here yet
        n += self._insert(cx, "verifications", [r for r in _rows(self.icx, "SELECT * FROM verifications WHERE "
                                                                           "subject_kind != 'user_claim'")
                                                 if self._doc_ok(r)])
        self.r["other_rows"] = n

    def _removed(self, cx: sqlite3.Connection) -> None:
        """What the colleague removed from their copy stays in yours (it is listed); what you do not have is noted as
        removed, so it does not come back with someone else's work either. A note in this copy's own name that this
        copy does not hold is not taken: it would make this copy remove the document as its person's own word (in an
        Owner's or a Co-owner's copy, from the project). It is recorded, as a row in this copy's name (roles-p1,
        review H3; DESIGN-roles §4.10). So whoever the file says sent it: in a zip, `bundle.json` "from" proves
        nothing, and a file that said it was this person's own took the note as their word (hunt phase 1, MERGE-1).
        This person's own honest backup loses nothing by it: its notes in their name are held here already."""
        from ..ownership import record_refused

        have_docs = {r[0] for r in cx.execute("SELECT doc_id FROM documents")}
        have_runs = {r[0] for r in cx.execute("SELECT run_id FROM theme_runs")}
        mine = {(r[0], r[1]) for r in cx.execute("SELECT kind, key FROM sync_removed WHERE person_id=?", (self.me,))}
        for r in _rows(self.icx, "SELECT * FROM sync_removed WHERE kind IN ('document', 'check', 'themes')"):
            key = r["key"]
            if r["person_id"] == self.me:
                if (r["kind"], key) not in mine:
                    record_refused(cx, "removal", f"{r['kind']}|{key}", r, self.sender["id"], None)
                continue
            present = key in have_docs if r["kind"] == "document" else \
                bool(cx.execute("SELECT 1 FROM hypotheses WHERE hyp_id=?", (key,)).fetchone()) if r["kind"] == "check" \
                else key in have_runs
            if present:
                if r["kind"] == "document":
                    self.r["documents"]["removed_there"].append(r["title"] or key)
                    why = self._removal_kind(cx, key)  # 0.18 L2: what the removal is in a project with an owner
                    if why:
                        self.r["documents"].setdefault("removals", {}).setdefault(why, []).append(r["title"] or key)
            else:
                cx.execute("INSERT OR IGNORE INTO sync_removed(kind, key, title, at, person_id, fp) VALUES (?,?,?,?,?,?)",
                           (r["kind"], key, r["title"], r["at"], r["person_id"], r.get("fp")))

    def _via_proposal(self, cx: sqlite3.Connection, p: dict, new: bool) -> None:
        """Roles (§4.8), called from owner_merge.py: a proposal of a third person that comes in now is labelled "via"
        the sender; its maker's own file ends the label."""
        sender = self.sender["id"]
        if p.get("by") == sender:
            people.first_hand(cx, "proposal", [p["id"]])
        elif new and p.get("by"):
            people.note_via(cx, "proposal", p["id"], p["by"], sender)
            self.r["via"] += 1

    def _people(self, cx: sqlite3.Connection) -> None:
        """Names: a person's name from their own file; from another's only when this copy knows no name for them
        (roles, §4.8)."""
        known = {r[0] for r in cx.execute("SELECT person_id FROM people WHERE COALESCE(name, '') != ''")}
        sender = self.sender["id"]
        rows = _rows(self.icx, "SELECT * FROM people")
        # hunt phase 2 (S14): the sender's name from their own file, unless the file is an older one than the file
        # this copy has their name from: an older file put the older name back. A file says when its sender last
        # noted their own name (their row of `people`, by their clock); this copy keeps the latest it took
        # (`sync_from`, kind "name": its own note, never sent). A file that does not say counts as older once one did
        stamp = next((r.get("seen_at") for r in rows if r["person_id"] == sender), None)
        if not isinstance(stamp, str):  # (third review, R3-3: a stamp that is not text is no stamp)
            stamp = None
        had = cx.execute("SELECT at FROM sync_from WHERE kind='name' AND key=?", (sender,)).fetchone()
        newer = not (had and isinstance(had[0], str) and had[0]) or bool(stamp and stamp > had[0])
        for r in rows:
            if r["person_id"] == self.me:
                continue
            if r["person_id"] == sender:
                if newer:
                    people.remember(cx, sender, r["name"])
            elif r["person_id"] not in known:
                people.remember(cx, r["person_id"], r["name"])
        if sender != self.me and newer:
            people.remember(cx, sender, self.sender["name"])
            if stamp and sender != people.UNKNOWN:
                cx.execute("INSERT OR REPLACE INTO sync_from(kind, key, fp, person, at) VALUES ('name', ?, ?, ?, ?)",
                           (sender, self.sender["name"], sender, stamp))

