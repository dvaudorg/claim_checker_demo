"""Your own codebook (0.16, roadmap K1): make and change a codebook in the app.

A codebook stays a CSV file (frameworks.py), kept with one project (`<project>/frameworks/`) or with all of them
(`<ENLENS_HOME>/frameworks/`), so it still opens in a spreadsheet. The editor writes the optional columns too
(`when_to_use`, `when_not_to_use`, `keywords`: the words it is matched by besides its description, `examples`: quotes
from the documents, one per line), and a side file `<name>.json` with what a spreadsheet cannot hold:

- `ids`: a stable id for each code, so a rename is told from a code removed and another added;
- `events`: renames, merges and changes of wording, with their time. Labels follow a rename and a merge (`follow`),
  in this project at once and in every other project that uses the codebook the next time it is opened; only labels
  made before the change move, so a later code that takes an old name keeps its own. A label moved by a merge keeps
  the code it had (`labels.merged_from`), so restoring the codebook from before the merge gives it back;
- `removed`: codes taken out, with their definitions. Their labels are not deleted: they wait under *Removed codes*
  (`removed_codes`) until the code comes back;
- `places`: where each example quote was found (the quote check: every example is words of a document);
- `groups`: the groups in their order, `ordered`: the codes keep the editor's order;
- `drafted` (K1, the optional AI part, codedefine.py): the AI's words of a code's definition, *when to use it* and
  *when not* that the person took from a draft and has not changed yet, with the model and when, so the editor marks
  them *AI draft* until they are rewritten. A field whose words changed loses its mark at the next save.

An edit changes no result by itself: labels are moved, never made or deleted. A code whose wording changed says which
of its labels the AI made with the earlier wording (`stale`) and can have only those passages labelled again
(`relabel_passages`). *Try it* (`try_codes`) counts, without AI, how many passages and documents the keyword pass
would pick for each code. Each saved change keeps the codebook as it was (`history/<name>/<version>.json` beside the
file: history.py's *Compare* and *Restore*) and goes into the research log.
"""
from __future__ import annotations

import csv
import hashlib
import io
import itertools
import json
import re
import shutil
import sqlite3
import threading
import time
import unicodedata
import uuid
from collections import Counter, OrderedDict
from pathlib import Path
from typing import Any, Callable, Iterable

from . import frameworks, history, sharing
from .frameworks import BUNDLED, NAME_RE, Code, name_key
from .review import csv_cell, csv_uncell
from .store import Workspace, now
from .textutil import fast_normalise, normalise

MAX_CODES = 5000
MAX_EXAMPLES = 8
KEEP = 200  # versions kept of each codebook
_UID = re.compile(r"k[0-9a-f]{10}")
_VID = re.compile(r"c[0-9a-f]{16}")
COLUMNS = ("code", "description", "group", "group_name", "when_to_use", "when_not_to_use", "keywords", "examples")


def _me() -> str:
    from .people import me

    return me()


def _home_folder() -> Path:
    from .home import home

    return home() / "frameworks"


def folder(ws: Workspace | None, where: str) -> Path:
    return _home_folder() if where == "home" else Path(ws.root) / "frameworks"


def locate(ws: Workspace, name: str) -> tuple[str, Path | None]:
    """Where a codebook is kept: ("project" | "home", its folder), or ("bundled", None). The project's own copy of a
    codebook comes before the one for all projects, as frameworks.available reads them."""
    if name in BUNDLED:
        return "bundled", None
    if not NAME_RE.match(name or ""):
        raise KeyError(name)
    for where in ("project", "home"):
        f = folder(ws, where)
        if (f / f"{name}.csv").is_file() or _named_as_listed(f, name):
            return where, f
    raise KeyError(name)


def _named_as_listed(f: Path, name: str) -> bool:
    """Hunt phase 1.5: a file put in a codebooks folder as `Mine.csv` is listed as "mine" (frameworks._load_file names
    a codebook by its file's name in lower case), and every change here writes `<name>.csv`: on a file system where
    case matters (Linux) the editor answered 404 for a codebook the list showed, and a save would have made a second
    file. Such a file (and its side file) is given the name it is listed under, once; True when it was. Wave 4 review:
    under `_FILES_LOCK`, as the codebook's files are written (two requests at once: the second finds it renamed), and
    never over a file already there (a `mine.json` beside `Mine.json` is kept)."""
    if not f.is_dir():
        return False
    with _FILES_LOCK:
        if (f / f"{name}.csv").is_file():
            return True   # (renamed meanwhile by another request)
        for p in f.glob("*.csv"):
            if p.stem != name and p.stem.lower() == name and p.is_file():
                try:
                    for ext in ("csv", "json"):
                        src, dst = p.with_suffix(f".{ext}"), f / f"{name}.{ext}"
                        if src.is_file() and not dst.is_file():
                            src.rename(dst)
                except OSError:   # open in a spreadsheet (Windows): it stays as it is, this time
                    return False
                return (f / f"{name}.csv").is_file()
    return False


_FILES_LOCK = threading.RLock()   # a codebook's files being written or renamed (`_write`, `_named_as_listed`)


def _meta(f: Path, name: str) -> dict:
    try:
        m = json.loads((f / f"{name}.json").read_text(encoding="utf-8"))
        return m if isinstance(m, dict) else {}
    except (OSError, ValueError):
        return {}


def default_uid(name: str, code: str) -> str:
    """The id of a code that has none written down yet: the same for the same name, so versions from before the
    editor still compare code by code."""
    return "k" + hashlib.sha1(f"{name}\0{code}".encode()).hexdigest()[:10]


DRAFT_FIELDS = ("description", "include", "exclude")


def _still_drafted(d: Any, code: dict) -> dict | None:
    """K1 (the optional AI part): of the AI's words a code took from a draft (`drafted`), those its fields still
    hold word for word, with the model and when: {"model", "at", "description"?, "include"?, "exclude"?}, or None."""
    if not isinstance(d, dict):
        return None
    out = {k: _clean_text(d.get(k), 2000 if k != "description" else 4000) for k in DRAFT_FIELDS
           if _clean_text(d.get(k), 4000) and _clean_text(d.get(k), 4000) == _clean_text(code.get(k), 4000)}
    if not out:
        return None
    # K2 (the framework draft): where the words come from ("theory": a codebook made from theory documents)
    frm = {"from": _clean_text(d.get("from"), 20)} if _clean_text(d.get("from"), 20) else {}
    return {"model": _clean_text(d.get("model"), 80), "at": _clean_text(d.get("at"), 40), **frm, **out}


def drafted_codes(ws: Workspace, name: str) -> int:
    """K1 (the audit's DEC-2): how many codes of the saved codebook still hold the AI's draft words, by the check the
    editor's *AI draft* tag uses (`_still_drafted`). A file written from the codebook (.qdc, .qdpx, CSV) does not carry
    that mark."""
    try:
        return sum(1 for c in state_of(ws, name)["codes"] if c.get("ai_draft"))
    except (KeyError, ValueError, OSError):
        return 0


def draft_note(n: int) -> str | None:
    """The one sentence said beside the editor's downloads, and by `export-qdc` and `export-qdpx`, while `n` codes still
    hold the AI's draft (codebooks.js `draftNote` says the same); None when no code does."""
    if n <= 0:
        return None
    return (f"{n} {'code still holds' if n == 1 else 'codes still hold'} the AI’s draft. A downloaded file does not carry "
            "that mark: say so to whoever you send it to.")


# ---------------------------------------------------------------------------------------------
# a codebook as the editor sees it
# ---------------------------------------------------------------------------------------------
def _links(meta: dict) -> dict[str, tuple[str, str]]:
    """{group: (doc_id, project)} of the groups made from a theory document (hunt phase 2, F5)."""
    return {str(g["group"]): (g["doc_id"], g["project"]) for g in meta.get("groups") or []
            if isinstance(g, dict) and g.get("group") is not None and isinstance(g.get("doc_id"), str)
            and isinstance(g.get("project"), str)}


def _project_of(ws: Workspace) -> str | None:
    """This project's uid, never made here (`Workspace.project_uid` writes one when there is none: not in a read)."""
    return ws.meta("project_uid") or None


def _doc_titles(ws: Workspace) -> dict[str, tuple[str | None, str | None]]:
    """hunt phase 2 (F5): {doc_id: (its title in this copy, its title outside it: `sharing.shared_title`)}."""
    from . import sharing

    cx = ws._conn()
    out = {d: (t, t) for d, t in cx.execute("SELECT doc_id, title FROM documents")}
    for d, pair in sharing.own_titles(cx).items():
        out[d] = pair
    return out


def _fill_in(places_title: str | None, place: dict, titles: dict, project: str | None) -> str | None:
    """An example's place names its document by `doc_id` and `project`: in this project, this copy's title of it."""
    d = place.get("doc_id")
    return titles[d][0] if place.get("project") == project and d in titles and titles[d][0] else places_title


def _state(name: str, codes: dict[str, Code], meta: dict, title: str, label: str, directional: bool,
           titles: dict | None = None, project: str | None = None) -> dict:
    """The editor's state. `titles` (`_doc_titles`) and `project` (hunt phase 2, F5): a group made from a theory
    document, and an example found in one, name it by id and store the title it has outside the copy of whoever renamed
    it; the state has this copy's."""
    ids = meta.get("ids") or {}
    places = meta.get("places") or {}
    drafted = meta.get("drafted") if isinstance(meta.get("drafted"), dict) else {}
    groups: list[dict] = []
    seen = set()
    links = _links(meta)
    for g in meta.get("groups") or []:
        if isinstance(g, dict) and g.get("group") is not None and g["group"] not in seen:
            seen.add(g["group"])
            groups.append({"group": str(g["group"]), "group_name": str(g.get("group_name") or "")})
    order = list(codes.values())
    if not meta.get("ordered"):
        order.sort(key=lambda c: frameworks._natural(c.code))
    out = []
    for c in order:
        if c.group not in seen:
            seen.add(c.group)
            groups.append({"group": c.group, "group_name": c.group_name})
        uid = ids.get(c.code) if _UID.fullmatch(str(ids.get(c.code) or "")) else default_uid(name, c.code)
        at = {p.get("quote"): p for p in places.get(uid, []) if isinstance(p, dict)}
        out.append({"uid": uid, "code": c.code, "description": c.description, "group": c.group,
                    "include": c.include, "exclude": c.exclude, "keywords": list(c.keywords),
                    "examples": [{"quote": q, **{k: v for k, v in (at.get(q) or {}).items() if k != "quote"}}
                                 for q in c.examples]})
        for e in out[-1]["examples"]:
            if titles and e.get("title") is not None:
                e["title"] = _fill_in(e["title"], e, titles, project)
        d = _still_drafted(drafted.get(uid), out[-1])
        if d:
            out[-1]["ai_draft"] = d
    for g in groups:  # a group's name is the one its codes carry
        names = [c.group_name for c in codes.values() if c.group == g["group"] and c.group_name]
        if names:
            g["group_name"] = names[0]
    if titles:
        for g in groups:
            link = links.get(g["group"])
            if link and link[1] == project and link[0] in titles and titles[link[0]][0]:
                g["group_name"] = titles[link[0]][0]  # (by the link alone: the stored name may be an older shared title)
    return {"name": name, "title": title, "label": label, "directional": bool(directional), "groups": groups,
            "codes": out}


def state_of(ws: Workspace, name: str) -> dict:
    fw = frameworks.get(name, ws)
    return _state(name, fw.codes, json.loads(json.dumps(fw.meta or {})), fw.title, fw.label, fw.directional,
                  _doc_titles(ws), _project_of(ws))


def load(ws: Workspace, name: str) -> dict:
    """The codebook for the editor: its state, where it is kept, how it is used here, its removed codes with their
    labels, and the codes whose wording changed since the AI labelled with them."""
    follow(ws, name)
    where, f = locate(ws, name)
    st = state_of(ws, name)
    st["where"] = where
    st["editable"] = where != "bundled"
    st["shadows_home"] = where == "project" and (_home_folder() / f"{name}.csv").is_file()
    st["in_home"] = (_home_folder() / f"{name}.csv").is_file()
    by_code = {r[0]: r[1] for r in ws.query("SELECT code, COUNT(*) FROM labels WHERE framework=? GROUP BY code", (name,))}
    st["used"] = {"labels": sum(by_code.values()), "by_code": by_code,
                  "checks": int(ws.scalar("SELECT COUNT(*) FROM hypotheses WHERE framework=?", (name,)) or 0)}
    st["removed"] = removed_codes(ws, name)
    st["stale"] = stale(ws, name)
    st["versions"] = len(_version_files(ws, name))
    st["profile_default"] = name == _profile_default(ws)
    st["clashes"] = clashes(ws, name)  # 0.18: a colleague's version of a code you both changed (sync)
    return st


def clashes(ws: Workspace, name: str) -> list[dict]:
    """0.18 (sync/codebook_merge.py): the codes you and a colleague both changed since you last exchanged the
    codebook. Yours is in the codebook; theirs waits here until you keep one of the two (`settle_clash`):
    [{"uid", "code" (yours now, or None when you removed it), "theirs": {their version}, "name", "at"}]."""
    fw = frameworks.get(name, ws)
    by_uid = {c["uid"]: c for c in state_of(ws, name)["codes"]}
    out = []
    for uid, c in ((fw.meta or {}).get("clashes") or {}).items():
        if not isinstance(c, dict):
            continue
        theirs = {k: c.get(k) for k in ("code", "description", "group", "group_name", "include", "exclude",
                                        "keywords", "examples")}
        d = _still_drafted(c.get("ai_draft"), theirs)  # K1: their words that are still the AI's
        if d:
            theirs["ai_draft"] = d
        out.append({"uid": uid, "code": (by_uid.get(uid) or {}).get("code"), "removed_here": bool(c.get("removed_here")),
                    "theirs": theirs, "person_id": c.get("person_id"), "name": c.get("name") or "a colleague",
                    "at": c.get("at")})
    return out


def settle_clash(ws: Workspace, name: str, uid: str, keep: str, why: str | None = None) -> dict:
    """0.18: keep your version of a code you and a colleague both changed (`keep` "mine": theirs is set aside), or
    theirs ("theirs": it replaces yours, or comes back when you had removed it; labels follow a new name as in any
    edit). Each is a change of the codebook: a version is kept and the research log says so. Returns the codebook."""
    from . import researchlog

    if keep not in ("mine", "theirs"):
        raise ValueError("Say which version to keep: yours or theirs.")
    where, f = locate(ws, name)
    if where == "bundled":
        raise KeyError(name)
    fw = frameworks.get(name, ws)
    clash = ((fw.meta or {}).get("clashes") or {}).get(uid)
    if not isinstance(clash, dict):
        raise KeyError(uid)
    who = clash.get("name") or "a colleague"
    if keep == "theirs":
        st = state_of(ws, name)
        theirs = {"uid": uid, "code": str(clash.get("code") or ""), "description": str(clash.get("description") or ""),
                  "group": str(clash.get("group") or ""), "include": str(clash.get("include") or ""),
                  "exclude": str(clash.get("exclude") or ""), "keywords": list(clash.get("keywords") or []),
                  "examples": [{"quote": q} for q in (clash.get("examples") or []) if isinstance(q, str)]}
        if isinstance(clash.get("ai_draft"), dict):  # K1: their AI words keep their mark (checked word for word)
            theirs["ai_draft"] = clash["ai_draft"]
        # their name can be another code's here by now, or labels of another code wait under it: then with their name beside it,
        # as a code of theirs that comes in
        gone = {str(v.get("code")): u for u, v in ((fw.meta or {}).get("removed") or {}).items() if isinstance(v, dict)}
        taken = {name_key(c["code"]) for c in st["codes"] if c["uid"] != uid} | \
            {name_key(n) for n in _waiting(ws, name, fw.codes) if gone.get(n) != uid}
        plain, n = theirs["code"], 1
        while name_key(theirs["code"]) in taken:
            tail = f" ({who})" if n == 1 else f" ({who} {n})"
            theirs["code"], n = plain[:max(1, 40 - len(tail))].rstrip() + tail, n + 1
        codes = [theirs if c["uid"] == uid else c for c in st["codes"]]
        if not any(c["uid"] == uid for c in st["codes"]):
            codes.append(theirs)  # you had removed it: it comes back as they have it
        if theirs["group"] not in {g["group"] for g in st["groups"]}:
            st["groups"].append({"group": theirs["group"], "group_name": str(clash.get("group_name") or "")})
        save(ws, name, {**st, "codes": codes}, why=why, label=f"keeping {who}'s version of a code")
    where, f = locate(ws, name)
    meta = _meta(f, name)
    (meta.get("clashes") or {}).pop(uid, None)
    if not meta.get("clashes"):
        meta.pop("clashes", None)
    vid = _keep_version(f, name, "settling a sync clash") if keep == "mine" else None
    try:
        _write(f, name, frameworks.decode((f / f"{name}.csv").read_bytes()), meta)
    except BaseException:
        _kept(f, name, vid, False)
        raise
    _kept(f, name, vid, True)
    if keep == "mine":
        with ws.connect() as cx:
            researchlog.record(cx, "codebook-changed", f"Kept your version of the code "
                                                       f"{researchlog.quoted(clash.get('code'), 60)} in the codebook "
                                                       f"{researchlog.quoted(meta.get('title') or name, 80)}; {who}'s "
                                                       "version was set aside.", "codebook", name,
                               meta.get("title") or name, version_id=vid, why=why)
    return load(ws, name)


def _profile_default(ws: Workspace) -> str:
    from .home import load_settings

    return frameworks.chosen(load_settings().get("profile_framework"), ws)


def _waiting(ws: Workspace, name: str, known) -> dict[str, int]:
    """Bug hunt, phase 2 (CR-4): {code: n} for the codes not in the codebook (`known`) that have labels waiting: n counts
    the labels that would count again when the code comes back, and those a person decided on (a rejection waits too).
    A code whose only rows are candidates that never counted (weak keyword rows, rows no answer gives any more and
    nobody decided on) waits for nothing: it is not listed, and its name is free."""
    from .profile import PROVISIONAL, _decisions

    codes = [r[0] for r in ws.query("SELECT DISTINCT code FROM labels WHERE framework=?", (name,)) if r[0] not in known]
    if not codes:
        return {}
    dec = _decisions(ws)
    out: dict[str, int] = {}
    q = ",".join("?" * len(codes))
    for lid, code, source, conf, sup in ws.query(
            f"SELECT label_id, code, source, confidence, superseded_at FROM labels WHERE framework=? AND code IN ({q})",
            (name, *codes)):
        d = (dec.get(lid) or {}).get("decision")
        if d or source == "person" or (not sup and (source == "model" or source == "both"
                                                     or (conf or 0) >= PROVISIONAL)):
            out[code] = out.get(code, 0) + 1
    return out


def removed_codes(ws: Workspace, name: str) -> list[dict]:
    """Codes this project has labels of that the codebook no longer holds: their labels wait here. With the code's
    definition when the editor removed it."""
    try:
        fw = frameworks.get(name, ws)
    except ValueError:
        return []
    meta = fw.meta or {}
    gone = {(v or {}).get("code"): (uid, v) for uid, v in (meta.get("removed") or {}).items() if isinstance(v, dict)}
    gone = {**{_left_behind(n, got[0]): got for n, got in gone.items()}, **gone}
    out = []
    # bug hunt, phase 2 (CR-4): what waits is what would count again and what a person decided on (not every keyword match)
    for code, n in sorted(_waiting(ws, name, fw.codes).items()):
        uid, v = gone.get(code, (None, {}))
        out.append({"code": code, "labels": n, "uid": uid, "description": v.get("description") or "",
                    "removed_at": v.get("at"), "definition": v or None})
        d = _still_drafted(v.get("ai_draft"), v)  # K1: brought back, the AI's words keep their mark
        if d:
            out[-1]["ai_draft"] = d
    return out


def _rewords(meta: dict) -> dict[str, list[tuple[str, str]]]:
    """{code id: [(event id, time)]}: each code's changes of wording."""
    out: dict[str, list[tuple[str, str]]] = {}
    for e in meta.get("events") or []:
        if isinstance(e, dict) and e.get("op") == "reword" and e.get("uid"):
            out.setdefault(e["uid"], []).append((str(e.get("id") or ""), str(e.get("at") or "")))
    return out


def _stale_passages(ws: Workspace, name: str, code: str, rewords: list[tuple[str, str]]) -> list[str]:
    """The passages the AI labelled with `code` from a wording earlier than its last (`rewords`: its changes of
    wording). Hunt phase 1.5: a task made since the fix says which changes of wording its question already showed
    (`codebook_rewords`, profile.make_label_tasks): one it does not name came after it. Times are to the second, and a
    reword in the second a task was asked counted as before it. A label whose task says nothing (made before, or a
    colleague's) is judged by the times, as before: by when the passage's task was made (its question holds the
    wording of then: a task that waited in the queue across a change of wording was answered from it all the same) or
    the label, whichever is earlier."""
    since = max((at for _i, at in rewords), default="")
    ids = {i for i, _at in rewords if i}
    out: dict[str, None] = {}
    for pid, sup, l_at, t_at, shown in ws.query(
            "SELECT l.passage_id, l.superseded_at, l.created_at, t.created_at, json_extract(t.payload_json, '$.codebook_rewords') "
            # bug hunt, phase 2 (C1): body text only: a passage left out is read by no labelling run, so it never clears
            "FROM labels l JOIN passages p ON p.passage_id=l.passage_id AND p.section='body' "
            "LEFT JOIN tasks t ON t.task_id=l.task_id WHERE l.framework=? AND l.code=? AND "
            "l.source='model' ORDER BY l.passage_id", (name, code)):
        try:
            shown = json.loads(shown) if shown else None
        except ValueError:
            shown = None
        # bug hunt, phase 2 (C2): asked again with every change of wording, the AI did not give this label again; the person's
        # decision keeps it (profile.store_labels), so it is not a label made with an earlier wording
        if (isinstance(shown, list) and ids and not ids - {str(x) for x in shown} and l_at and t_at and l_at < t_at
                and sup):
            continue
        # (wave 4 review: only for a label the task's CURRENT question gave; a label older than its task is the
        # answer to an earlier question of that id, made again by *Label them again*: its question is gone, so the
        # times say)
        if isinstance(shown, list) and ids and not (l_at and t_at and l_at < t_at):
            if ids - {str(x) for x in shown}:
                out[pid] = None
        elif min(t_at or l_at or "", l_at or t_at or "") < since:
            out[pid] = None
    return list(out)


def stale(ws: Workspace, name: str) -> dict[str, dict]:
    """{code: {"since", "passages"}}: codes whose wording (definition, when to use it or not) changed after the AI
    labelled passages with it, and how many such passages."""
    try:
        fw = frameworks.get(name, ws)
    except ValueError:
        return {}
    meta = fw.meta or {}
    ids = meta.get("ids") or {}
    by_uid = _rewords(meta)
    out = {}
    for code in fw.codes:
        rw = by_uid.get(ids.get(code) or default_uid(name, code))
        if not rw:
            continue
        n = len(_stale_passages(ws, name, code, rw))
        if n:
            out[code] = {"since": max(at for _i, at in rw), "passages": n}
    return out


def list_all(ws: Workspace) -> dict:
    """Every codebook this project can use, with where it is kept and how it is used here."""
    follow(ws)
    out = []
    labels = {r[0]: r[1] for r in ws.query("SELECT framework, COUNT(*) FROM labels GROUP BY framework")}
    checks = {r[0]: r[1] for r in ws.query("SELECT framework, COUNT(*) FROM hypotheses WHERE framework IS NOT NULL "
                                           "GROUP BY framework")}
    default = _profile_default(ws)
    for fw in frameworks.available(ws).values():
        info = fw.info()
        try:
            where = locate(ws, fw.name)[0]
        except KeyError:
            where = fw.source
        info.update(where=where, editable=where not in ("bundled", "origin"), labels=labels.get(fw.name, 0),
                    checks=checks.get(fw.name, 0), editor=bool((fw.meta or {}).get("editor")),
                    profile_default=fw.name == default,
                    shadows_home=where == "project" and (_home_folder() / f"{fw.name}.csv").is_file())
        out.append(info)
    return {"codebooks": out, "problems": frameworks.problems(ws)}


# ---------------------------------------------------------------------------------------------
# writing
# ---------------------------------------------------------------------------------------------
def _clean_text(v: Any, n: int = 2000) -> str:
    return " ".join(str(v or "").split())[:n]


def _clean_state(st: dict, kept: dict[str, str] | None = None, draft: bool = False) -> dict:
    """The editor's state as sent, cleaned and checked. Raises ValueError naming the problem. `kept`: the codebook's
    codes as saved ({uid: name}): two of them whose names count as one (`name_key`) but that were saved so before (a
    CSV of before this check) still save for any other change; only adding a code under such a name, or renaming one
    into it, is refused. `draft`: *Try it*, which refuses no such pair."""
    codes = []
    names: dict[str, tuple[str, str]] = {}
    groups = []
    listed: set[str] = set()
    # a group by its accent form (NFC): the group as first written. Hunt phase 1.5: not by `name_key`, which folds
    # case too: the editor lists "Water" and "water" as two groups (keyed as written), and a save folded the second
    # into the first, moving its codes without a word; a composed and a decomposed "ő" look the same, so stay one
    as_written: dict[str, str] = {}
    for g in st.get("groups") or []:
        if not isinstance(g, dict):
            continue
        key = _clean_text(g.get("group"), 60)
        if key in listed:
            continue
        listed.add(key)
        as_written.setdefault(unicodedata.normalize("NFC", key), key)
        groups.append({"group": key, "group_name": _clean_text(g.get("group_name"), 120)})
    for i, c in enumerate(st.get("codes") or [], 1):
        if not isinstance(c, dict):
            continue
        code = _clean_text(c.get("code"), 200)
        desc = _clean_text(c.get("description"), 4000)
        if not code:
            raise ValueError(f"Code {i} has no name.")
        if len(code) > 40:
            raise ValueError(f"The code name {code[:40]!r}… is longer than 40 characters: keep the name short and say "
                             "more in its definition.")
        if not desc:
            raise ValueError(f"The code {code!r} has no definition. Say in a sentence what it is about.")
        uid = str(c.get("uid") or "")
        low = name_key(code)   # "Kő" typed and "Kő" from a Mac file (decomposed) are one name, as "kő" and "Kő" are
        if low in names and not draft:
            other, other_uid = names[low]
            if not (kept and code != other and kept.get(uid) == code and kept.get(other_uid) == other):
                raise ValueError(f"Two codes are called {code!r}: give each its own name.")
        names.setdefault(low, (code, uid))
        group = _clean_text(c.get("group"), 60)
        # a group written another way only by its accent form, and not listed as it is, is the group already there,
        # as it was written (groups listed as they are stay as they are)
        if group not in listed:
            group = as_written.setdefault(unicodedata.normalize("NFC", group), group)
            if group not in listed:
                listed.add(group)
                groups.append({"group": group, "group_name": ""})
        kws = []
        for k in (c.get("keywords") or []):
            k = _clean_text(k, 80).replace(";", ",")
            if k and k not in kws:
                kws.append(k)
        exs = []
        for e in (c.get("examples") or [])[:MAX_EXAMPLES]:
            e = e if isinstance(e, dict) else {"quote": e}
            q = _clean_text(e.get("quote"), 600)
            if q and q not in [x["quote"] for x in exs]:
                exs.append({k: v for k, v in e.items() if k in ("doc_id", "title", "page", "start", "end", "project")}
                           | {"quote": q})
        codes.append({"uid": uid if _UID.fullmatch(uid) else "", "code": code, "description": desc, "group": group,
                      "include": _clean_text(c.get("include"), 2000), "exclude": _clean_text(c.get("exclude"), 2000),
                      "keywords": kws[:40], "examples": exs, "split_from": str(c.get("split_from") or "") or None})
        d = _still_drafted(c.get("ai_draft"), codes[-1])
        if d:
            codes[-1]["ai_draft"] = d
    if len(codes) > MAX_CODES:
        raise ValueError(f"A codebook can hold at most {MAX_CODES:,} codes.")
    used = {c["group"] for c in codes}
    groups = [g for g in groups if g["group"] in used or g["group_name"] or g["group"]]
    return {"title": _clean_text(st.get("title"), 200), "label": _clean_text(st.get("label"), 40) or "code",
            "directional": bool(st.get("directional")), "groups": groups, "codes": codes}


def _stored_title(place: dict, titles: dict, project: str | None) -> None:
    """An example's place as stored (hunt phase 2, F5): the title its document has outside this copy, when it is a
    document of this project that this copy holds; the title shown here is this copy's."""
    d = place.get("doc_id")
    if place.get("project") == project and d in titles and titles[d][1] and "title" in place:
        place["title"] = titles[d][1]


def _stored_groups(groups: list[dict], links: dict, cur: list[dict], titles: dict, project: str | None) -> list[dict]:
    """The groups of a save as they are stored (hunt phase 2, F5). A group made from a theory document (`links`, from
    the file) whose name is still the editor's (this copy's title of the document, or the name as the file had it)
    keeps its link and is stored with the title the document has outside this copy; one the person renamed by hand is
    stored as typed, with no link."""
    was = {g["group"]: g["group_name"] for g in cur}
    out = []
    for g in groups:
        link = links.get(g["group"])
        shown = titles.get(link[0]) if link and link[1] == project else None
        if link and shown and shown[0] and g["group_name"] == _clean_text(shown[0], 120):
            g = {**g, "group_name": _clean_text(shown[1], 120), "doc_id": link[0], "project": link[1]}
        elif link and not shown and g["group_name"] == was.get(g["group"]):
            g = {**g, "doc_id": link[0], "project": link[1]}  # (a document this copy does not hold: as the file has it)
        out.append(g)
    return out


def _csv_text(codes: list[dict], groups: list[dict]) -> str:
    gname = {g["group"]: g["group_name"] for g in groups}
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(COLUMNS)
    for c in codes:
        # 0.17.2: through csv_cell like every other CSV ENLENS writes; frameworks.parse_csv takes the apostrophe off
        w.writerow([csv_cell(x) for x in
                    (c["code"], c["description"], c["group"], gname.get(c["group"], ""), c["include"], c["exclude"],
                     "; ".join(c["keywords"]), "\n".join(e["quote"] for e in c["examples"]))])
    return buf.getvalue()


def _name_ok(name: str) -> str:
    """A codebook's name, checked before it reaches a path (it comes from a URL): else KeyError."""
    if not isinstance(name, str) or not NAME_RE.match(name):
        raise KeyError(name)
    return name


_BUSY = ("The codebook's file is open in another program (a spreadsheet?), or cannot be written: close it and save "
         "again. Nothing was changed.")


def _write(f: Path, name: str, csv_text: str, meta: dict) -> None:
    """Both files of a codebook, or neither: when the second cannot be put in place (Windows refuses while a file is
    open in a spreadsheet), the first is put back as it was."""
    with _FILES_LOCK:
        _write_files(f, name, csv_text, meta)


def _write_files(f: Path, name: str, csv_text: str, meta: dict) -> None:
    _name_ok(name)
    f.mkdir(parents=True, exist_ok=True)
    csv_p, side_p = f / f"{name}.csv", f / f"{name}.json"
    tmp = f / f".{name}.csv.part"
    side = f / f".{name}.json.part"
    old_csv = csv_p.read_bytes() if csv_p.is_file() else None
    try:
        tmp.write_text(csv_text, encoding="utf-8")
        side.write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
        tmp.replace(csv_p)
    except OSError:
        tmp.unlink(missing_ok=True)
        side.unlink(missing_ok=True)
        raise ValueError(_BUSY) from None
    try:
        side.replace(side_p)
    except OSError:
        try:
            if old_csv is None:
                csv_p.unlink(missing_ok=True)
            else:
                csv_p.write_bytes(old_csv)
        finally:
            side.unlink(missing_ok=True)
        raise ValueError(_BUSY) from None


def _version_dir(f: Path, name: str) -> Path:
    return f / "history" / name


def _keep_version(f: Path, name: str, label: str) -> str | None:
    """The codebook's files as they are now, as a version (before a change). Returns its id. The oldest beyond KEEP
    are not pruned here: only once the change is written (`_kept`), so a change that fails loses no real version."""
    csv_p = f / f"{name}.csv"
    if not csv_p.is_file():
        return None
    meta_p = f / f"{name}.json"
    vid = "c" + uuid.uuid4().hex[:16]
    d = _version_dir(f, name)
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{vid}.json").write_text(json.dumps({
        "version_id": vid, "at": now(), "ns": time.time_ns(), "person_id": _me(), "label": label[:200],
        "csv": frameworks.decode(csv_p.read_bytes()),
        "meta": json.loads(meta_p.read_text(encoding="utf-8")) if meta_p.is_file() else {}},
        ensure_ascii=False), encoding="utf-8")
    return vid


def _kept(f: Path, name: str, vid: str | None, written: bool) -> None:
    """After a change: written, the oldest versions beyond KEEP go; not written (the file is open in a spreadsheet),
    the version kept for it goes, so the history shows no change that never happened."""
    d = _version_dir(f, name)
    if not written:
        if vid:
            (d / f"{vid}.json").unlink(missing_ok=True)
        return
    for p in sorted(d.glob("c*.json"), key=_order)[:-KEEP] if d.is_dir() else []:
        p.unlink(missing_ok=True)


def _order(p: Path) -> tuple:
    """A version file's place in time: when it was made, to the nanosecond (two saves in one second keep their
    order), else the file's own time."""
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return (str(d.get("at") or ""), int(d.get("ns") or 0), p.stat().st_mtime_ns)
    except (OSError, ValueError):
        return ("", 0, 0)


def _version_files(ws: Workspace, name: str) -> list[Path]:
    _name_ok(name)
    out = []
    for where in ("project", "home"):
        d = _version_dir(folder(ws, where), name)
        if d.is_dir():
            out += [p for p in d.glob("c*.json") if _VID.fullmatch(p.stem)]
            # (before the fix in `move`, moving a codebook onto an old history of its name put its versions one
            # folder down, in `history/<name>/<name>/`: they are found there too)
            out += [p for p in (d / name).glob("c*.json") if _VID.fullmatch(p.stem)]
    return out


def versions_present(ws: Workspace, ids: list[str]) -> set[str]:
    want = {i for i in ids if _VID.fullmatch(i or "")}
    if not want:
        return set()
    found = set()
    for where in ("project", "home"):
        hist = folder(ws, where) / "history"
        if hist.is_dir():
            for p in [*hist.glob("*/c*.json"), *hist.glob("*/*/c*.json")]:   # (the second: see `_version_files`)
                if p.stem in want:
                    found.add(p.stem)
    return found


def _took_draft(new: dict, old: dict) -> str | None:
    """K1: None when this change takes no new AI draft words; else the model they come from ("" when unknown)."""
    d = new.get("ai_draft") or {}
    if not any(k in d and d[k] != (old.get("ai_draft") or {}).get(k) for k in DRAFT_FIELDS):
        return None
    return d.get("model") or ""


def _mark_of(code: dict) -> dict:
    """K1: a code's AI-draft mark, kept with it when it is removed or merged away, so it comes back marked."""
    return {"ai_draft": code["ai_draft"]} if code.get("ai_draft") else {}


def _new_uid() -> str:
    return "k" + uuid.uuid4().hex[:10]


def save(ws: Workspace, name: str, state: dict, merges: list[dict] | None = None, why: str | None = None,
         label: str = "changing the codebook", restoring: str | None = None,
         links: dict | None = None) -> dict:
    """Write the editor's state of a codebook (see the module's notes). `merges`: [{"from": uid, "into": uid}], codes
    merged into others (their labels go with them). Returns {"changes": [...], "version_id", "codebook": load()}."""
    from . import researchlog

    where, f = locate(ws, name)
    if where == "bundled":
        raise ValueError("The SDG codebooks ship with the app: make a copy to change one.")
    from .sharing import _after

    follow(ws, name)   # (what this project's labels have not followed yet comes before this change)
    cur = state_of(ws, name)
    new = _clean_state(state, kept={c["uid"]: c["code"] for c in cur["codes"]})
    fw = frameworks.get(name, ws)
    named = owners(name, fw.codes, fw.meta or {}, past=True)
    meta = json.loads(json.dumps(fw.meta or {}))
    at = now()
    cur_by_uid = {c["uid"]: c for c in cur["codes"]}
    merges = [m for m in (merges or []) if isinstance(m, dict) and m.get("from") in cur_by_uid]
    merged_into = {m["from"]: str(m.get("into") or "") for m in merges}
    removed_meta = {k: v for k, v in (meta.get("removed") or {}).items() if isinstance(v, dict)}
    back = brought_back(meta)
    events = [e for e in (meta.get("events") or []) if isinstance(e, dict)]
    new_events, changes = [], []
    orphan_codes = set(_waiting(ws, name, fw.codes))
    idle_codes = {r[0] for r in ws.query("SELECT DISTINCT code FROM labels WHERE framework=?", (name,))} - set(fw.codes) - orphan_codes

    for c in new["codes"]:
        if c["uid"] and c["uid"] not in cur_by_uid and c["uid"] not in removed_meta and not restoring:
            c["uid"] = ""  # an id the codebook never had: a new code
    new_uids = {c["uid"] for c in new["codes"] if c["uid"]}
    cur_name = {u: c["code"] for u, c in cur_by_uid.items()}
    new_name = {c["uid"]: c["code"] for c in new["codes"] if c["uid"]}
    # merges: the code it goes into must stay
    for src, dst in merged_into.items():
        if src in new_uids:
            raise ValueError(f"{cur_name[src]!r} is merged and kept at once: take one of the two back.")
        if dst not in new_uids:
            raise ValueError(f"{cur_name[src]!r} is merged into a code that is not in the codebook any more.")
    # a code may not take the name of a code removed or merged away in this same change: their labels would mix
    freed = {name_key(cur_name[u]) for u in cur_by_uid if u not in new_uids}   # (compared as `_clean_state` compares)
    for c in new["codes"]:
        if name_key(c["code"]) in freed and cur_name.get(c["uid"]) != c["code"]:
            raise ValueError(f"{c['code']!r} is the name of a code you remove or merge in this same change, and its "
                             "labels would mix with this code's. Choose another name.")
    # a code may not take the name of codes whose labels wait under Removed codes (unless it is that code coming back)
    orphan_keys = {name_key(o) for o in orphan_codes}
    for c in new["codes"]:
        if c["code"] in orphan_codes or (name_key(c["code"]) in orphan_keys and cur_name.get(c["uid"]) != c["code"]):
            if c["uid"] and name_key(removed_meta.get(c["uid"], {}).get("code")) == name_key(c["code"]) and (
                    restoring or named.get(c["code"]) in (None, c["uid"])):   # (two codes can have been removed under one name)
                continue   # that code coming back (a code kept as it is never clashes with labels of an older spelling)
            raise ValueError(f"{c['code']!r} is the name of a removed code whose labels wait under Removed codes. "
                             "Bring that code back from there, or choose another name.")
    # (where the labels are as this change begins: a code it merges away has them still, one it brings back has them by then, below)
    before, were = {**new_name, **cur_name}, dict(removed_meta)
    # what changed, code by code
    for u, old in cur_by_uid.items():
        if u in new_uids:
            nc = next(c for c in new["codes"] if c["uid"] == u)
            if nc["code"] != old["code"]:
                new_events.append({"op": "rename", "from": old["code"], "to": nc["code"], "uid": u})
                changes.append(f"renamed {researchlog.quoted(old['code'], 60)} to {researchlog.quoted(nc['code'], 60)}")
            if (nc["description"], nc["include"], nc["exclude"]) != (old["description"], old["include"], old["exclude"]):
                new_events.append({"op": "reword", "uid": u, "code": nc["code"], "said": says(old), "says": says(nc)})
                took = _took_draft(nc, old)
                changes.append(f"changed the wording of {researchlog.quoted(nc['code'], 60)}"
                               + (f" (taking the AI's draft{' from ' + took if took else ''}, to rewrite)"
                                  if took is not None else ""))
            if nc["keywords"] != old["keywords"]:
                changes.append(f"changed the words {researchlog.quoted(nc['code'], 60)} is matched by")
            if nc["group"] != old["group"]:
                changes.append(f"moved {researchlog.quoted(nc['code'], 60)} to another group")
            if [e["quote"] for e in nc["examples"]] != [e["quote"] for e in old["examples"]]:
                changes.append(f"changed the examples of {researchlog.quoted(nc['code'], 60)}")
        elif u in merged_into:
            into, was = new_name[merged_into[u]], old["code"]
            used = {str(v.get("code")) for v in removed_meta.values() if v.get("merged_into")}
            if was in used:   # (a label says by its name which merge brought it: a second code of one name merged away gets its own)
                used |= {*cur_name.values(), *new_name.values(), *orphan_codes, *(str(v.get("code")) for v in removed_meta.values())}
                was = next(x for i in itertools.count(2) if (x := f"{old['code']} ({i})") not in used)
                new_events.append({"op": "rename", "from": old["code"], "to": was, "uid": u})
            new_events.append({"op": "merge", "from": was, "to": into, "uid": u, "into_uid": merged_into[u]})
            changes.append(f"merged {researchlog.quoted(old['code'], 60)} into {researchlog.quoted(into, 60)}")
            removed_meta[u] = {**{k: old[k] for k in ("code", "description", "group", "include", "exclude",
                                                       "keywords")},
                               "examples": [e["quote"] for e in old["examples"]], "at": at, "merged_into": into,
                               "merged_into_uid": merged_into[u], **_mark_of(old), "code": was}
        else:
            changes.append(f"removed {researchlog.quoted(old['code'], 60)} (its labels wait under Removed codes)")
            when = _after(max(back.get(u, {}).values(), default=None))   # (to the microsecond: it names this removal, `brought_back`)
            removed_meta[u] = {**{k: old[k] for k in ("code", "description", "group", "include", "exclude",
                                                       "keywords")},
                               "examples": [e["quote"] for e in old["examples"]], "at": when, **_mark_of(old)}
    undo_pos: dict[int, int] = {}       # the place of the merge each unmerge undoes, in the codebook's list
    for c in new["codes"]:
        if c["uid"] and c["uid"] in cur_by_uid:
            continue
        if c["uid"] and c["uid"] in removed_meta:
            gone = removed_meta.pop(c["uid"])
            back.setdefault(c["uid"], {})[str(gone.get("at") or "")] = _after(str(gone.get("at") or ""))
            if gone.get("merged_into"):  # its labels went to another code: they come back with it
                into = next((e for e in reversed(events) if e.get("op") == "merge" and e.get("uid") == c["uid"]), None)
                if into:
                    # unmerges run before renames (below): the rows are still under the name the code has NOW, not the restored one
                    _su = _standing_uid(into.get("into_uid"), before, were)
                    _gone = were.get(_su) or {}   # removed (not merged on): its rows wait under the name it was removed under
                    now_name = (cur_name.get(_su) or (None if _gone.get("merged_into") else _gone.get("code"))
                                or _standing_name(into.get("into_uid"), before, were)
                                or cur_name.get(into.get("into_uid"), into.get("to")))
                    new_events.append({"op": "unmerge", "from": now_name, "to": c["code"], "was": into.get("from"),
                                       "uid": c["uid"]})
                    undo_pos[id(new_events[-1])] = events.index(into)
            elif gone.get("code") and gone["code"] != c["code"]:  # it comes back under another name: so do its labels
                new_events.append({"op": "rename", "from": gone["code"], "to": c["code"], "uid": c["uid"]})
            changes.append(f"brought {researchlog.quoted(c['code'], 60)} back")
            continue
        c["uid"] = _new_uid()
        split = c.get("split_from")
        took = " (with the AI's draft wording, to rewrite)" if c.get("ai_draft") else ""
        if split and split in cur_by_uid:
            changes.append(f"split {researchlog.quoted(cur_name[split], 60)}: added {researchlog.quoted(c['code'], 60)}"
                           + took)
        else:
            changes.append(f"added {researchlog.quoted(c['code'], 60)}{took}")
    if new["title"] and new["title"] != cur["title"]:
        changes.append(f"renamed the codebook to {researchlog.quoted(new['title'], 80)}")
    if new["label"] != cur["label"]:
        changes.append(f"called a code “{new['label']}”")
    if new["directional"] != cur["directional"]:
        changes.append("its codes are aims a text helps or hinders" if new["directional"] else
                       "its codes are no longer aims a text helps or hinders")
    if [c["uid"] for c in new["codes"] if c["uid"] in cur_by_uid] != [c["uid"] for c in cur["codes"]
                                                                     if c["uid"] in new_uids] and not changes:
        changes.append("changed the order of the codes")
    kept_groups = {g["group"] for g in new["groups"]}
    for g in cur["groups"]:
        if g["group"] and g["group"] not in kept_groups:
            changes.append(f"removed the group {researchlog.quoted(g['group_name'] or g['group'], 60)}")
    if [g["group_name"] for g in new["groups"]] != [g["group_name"] for g in cur["groups"]] and not changes:
        changes.append("changed the groups")
    # hunt phase 1 (after review): the id each code sent has now, in the order sent (`_clean_state` keeps every code,
    # in its order), so the page can give a new code its id though the name was tidied ("Repair " is saved "Repair")
    uids = [c["uid"] for c in new["codes"]]
    if not changes:
        return {"changes": [], "version_id": None, "codebook": load(ws, name), "uids": uids}
    # the order labels follow them in: codes coming back from a merge first (by the names they have now), then
    # renames (in two steps through a name of their own when names are swapped), then merges
    renames = [e for e in new_events if e["op"] == "rename"]
    if any(e["to"] in {r["from"] for r in renames} for e in renames):
        renames = ([{**e, "to": f"~{e['uid']}"} for e in renames] + [{**e, "from": f"~{e['uid']}"} for e in renames])
    # bug hunt, phase 2 (CR-2): the latest merge is undone first: its undo brings back the labels an earlier merge had put in its
    # code, and the undo of the earlier one finds them there
    unmerges = sorted((e for e in new_events if e["op"] == "unmerge"), key=lambda e: -undo_pos.get(id(e), -1))
    # a code that comes back under a name another code only gives up in this save waits, too, under a name of its own
    leaving = {r["from"] for r in renames}
    renames += [{"op": "rename", "from": f"~{e['uid']}", "to": e["to"], "uid": e["uid"]} for e in unmerges if e["to"] in leaving]
    unmerges = [{**e, "to": f"~{e['uid']}"} if e["to"] in leaving else e for e in unmerges]
    new_events = (unmerges + renames
                  + [e for e in new_events if e["op"] == "merge"] + [e for e in new_events if e["op"] == "reword"])
    then = _next_stamp(events, at)
    for i, e in enumerate(new_events):
        e.update(id=uuid.uuid4().hex[:12], at=at if e["op"] == "reword" else then, seq=i)   # (a rewording's time is this computer's, for the
        # labels made before it)
    # the examples: each must be words of a document (here, or in the project it was found in)
    places = {}
    doc_titles, project = _doc_titles(ws), _project_of(ws)
    where_found = find_examples(ws, [e["quote"] for c in new["codes"] for e in c["examples"] if not e.get("doc_id")])
    for c in new["codes"]:
        kept = []
        for e in c["examples"]:
            if not e.get("doc_id"):
                got = where_found.get(" ".join((e["quote"] or "").split()))
                if got:
                    e.update(got)
            kept.append({k: e.get(k) for k in ("quote", "doc_id", "title", "page", "start", "end", "project")
                         if e.get(k) is not None})
            _stored_title(kept[-1], doc_titles, project)
        if kept:
            places[c["uid"]] = kept
    groups = _stored_groups(new["groups"], {**(links or {}), **_links(meta)}, cur["groups"], doc_titles, project)
    meta.update({"title": new["title"] or cur["title"], "label": new["label"], "editor": True, "ordered": True,
                 "ids": {c["code"]: c["uid"] for c in new["codes"]}, "groups": groups, "places": places,
                 "removed": removed_meta, "events": events + new_events, **({"brought_back": back} if back else {})})
    drafted = {c["uid"]: c["ai_draft"] for c in new["codes"] if c.get("ai_draft")}
    if drafted:
        meta["drafted"] = drafted
    else:
        meta.pop("drafted", None)
    if new["directional"]:
        meta["directional"] = True
    else:
        meta.pop("directional", None)
    taken = {c["code"] for c in new["codes"]} & idle_codes
    if taken:   # bug hunt, phase 2 (CR-4): a name taken again whose old rows wait for nothing: they go, so the new code inherits none
        with ws.connect() as cx:
            cx.executemany("DELETE FROM labels WHERE framework=? AND code=? AND label_id NOT IN (SELECT item_id FROM "
                           "reviews WHERE item_kind='label')", [(name, c) for c in sorted(taken)])
    vid = _keep_version(f, name, label)
    try:
        _write(f, name, _csv_text(new["codes"], groups), meta)
    except BaseException:
        _kept(f, name, vid, False)
        raise
    _kept(f, name, vid, True)
    carried: list[dict] = []
    follow(ws, name, carried=carried, named=named)
    changes += _carried_words(carried)   # hunt phase 1.5 (owner): the History entry says what the merge kept
    text = (f"Restored the codebook {researchlog.quoted(meta['title'], 80)} to its version of {restoring}: "
            if restoring else f"Changed the codebook {researchlog.quoted(meta['title'], 80)}: ")
    with ws.connect() as cx:
        researchlog.record(cx, "restored" if restoring else "codebook-changed",
                           text + "; ".join(changes[:12]) + (f"; and {len(changes) - 12} more" if len(changes) > 12
                                                             else "") + ".",
                           "codebook", name, meta["title"], version_id=vid, why=why,
                           data={"changes": changes, "where": where})
    return {"changes": changes, "version_id": vid, "codebook": load(ws, name), "uids": uids}


# ---------------------------------------------------------------------------------------------
# labels follow renames and merges
# ---------------------------------------------------------------------------------------------
def owners(name: str, codes, meta: dict, past: bool = False) -> dict[str, str]:
    """{name: the id of the code it is the name of}, of codebook `name` as its files say: its codes, and the codes removed
    (their labels wait under the name they had). `past`: also names codes had before, unless another code has them now."""
    out: dict[str, str] = {}
    if past:
        out.update({str(e["from"]): e["uid"] for e in _events(meta) if e["op"] != "unmerge" and e.get("uid") and e.get("from")})
    removed = [(u, v) for u, v in (meta.get("removed") or {}).items() if isinstance(v, dict) and v.get("code")]
    removed.sort(key=lambda x: str(x[1].get("at") or ""))
    out.update({_left_behind(v["code"], u): u for u, v in removed if v.get("merged_into_uid")})
    out.update({v["code"]: u for u, v in removed})
    ids = meta.get("ids") or {}
    out.update({c: ids.get(c) if _UID.fullmatch(str(ids.get(c) or "")) else default_uid(name, c) for c in codes})
    return out


def says(code: dict) -> str:
    """The words of a code as one short word: a rewording in the list of changes has those before it (`said`) and after it (`says`),
    so that two versions of the code can be told to come one after the other (sync/codebook_merge.py `renamed_since`)."""
    return hashlib.sha1(json.dumps([str(code.get(k) or "") for k in ("description", "include", "exclude")]).encode()).hexdigest()[:12]


def brought_back(meta: dict) -> dict[str, dict[str, str]]:
    """{code: {the time of a removal that was undone: when it was}} of a codebook's side file: a code brought back is the same as
    before its removal, so the codebook alone does not tell a copy that has it back from one that never heard of the removal."""
    got = meta.get("brought_back")
    return {str(u): {str(r): str(at) for r, at in v.items()} for u, v in (got if isinstance(got, dict) else {}).items()
            if isinstance(v, dict) and v}


def _whose(cx, fw: str, names: dict[str, str]) -> dict[str, str | None]:
    """{label: the id of the code it is of}, by the name it stands under (`names`), None where nobody says."""
    return {r[0]: names.get(r[1]) or None for r in cx.execute("SELECT label_id, code FROM labels WHERE framework=?", (fw,))}


def _codes_labels(cx, fw: str, e: dict, names: dict[str, str], by_time: bool, whose: dict | None = None) -> list[str]:
    """The labels change `e` takes along: those standing under its name, when the name is that code's (`names`), whatever
    their times say (they are of several computers' clocks). When it is another code's: those made up to the change
    (`by_time`; the same second included), or none. A change that does not say which code it is of (a list written by hand)
    goes by the time. An unmerge takes the labels its merge brought, which say so themselves (`merged_from`).

    `whose` (`_whose`): whose each label was before any of the changes, which decides wherever it is known: two people can
    give two codes one name at the same time, and a label stays its own code's though another code takes its name."""
    src, uid = str(e.get("from") or ""), e.get("uid")
    whole = bool(uid) and (e["op"] == "unmerge" or names.get(src, uid) == uid)
    if not whole and uid and not by_time and whose is None:
        return []
    rows = [(r[0], bool(whole or (by_time or not uid) and r[1] <= str(e.get("at") or ""))) for r in cx.execute(
        "SELECT label_id, COALESCE(created_at, '') FROM labels WHERE framework=? AND code=?", (fw, src))]
    if uid and e["op"] != "unmerge" and whose is not None:
        return [x for x, by in rows if (whose[x] == uid if whose.get(x) else by)]
    return [x for x, by in rows if by]


def _names_of(events: list[dict]) -> dict[str, set[str]]:
    """{code: the names it was merged away under}, as the changes say."""
    out: dict[str, set[str]] = {}
    for e in events:
        if e["op"] in ("merge", "unmerge") and e.get("uid"):     # (the merge an unmerge undoes need not be in the list)
            out.setdefault(e["uid"], set()).update({str(e["from"]), str(e.get("mark") or e["from"])} if e["op"] == "merge" else
                                                   {str(e.get("was") or ""), *(e.get("names") or ())} - {""})
    return out


def _holds(cx, fw: str, names_of: dict[str, set[str]]) -> dict[str, set[str]]:
    """{label: the names of the codes merged away that it holds people's words on}: choices, or reviews of one."""
    from .choices import merged_from

    out = merged_from(cx, fw)
    for lid, uid in cx.execute("SELECT DISTINCT r.item_id, json_extract(r.proposed, '$.about[0]') FROM reviews r CROSS JOIN labels l ON "
                               "l.label_id=r.item_id WHERE r.item_kind='label' AND instr(r.proposed, '\"about\"') > 0 AND "
                               "json_valid(r.proposed) AND l.source='person' AND l.framework=?", (fw,)) if names_of else ():
        if uid in names_of:
            out.setdefault(lid, set()).update(names_of[uid])
    return out


class _Way:
    """How labels go through a list of changes (`_go`), for `_follow_one`: `names`, whose name each is for the rows
    standing still; `marks`; `theirs`: a colleague's scratch copy (their id), where nobody decides anything; `waits`: the
    labels a merge left where they were; `back`: those of them an unmerge may take up again (None: any); `shared`: the names under which
    more than one code was merged away, so that `merged_from` does not say which; `uid_of`: the code merged away under each name;
    `names_of`: the other way round; `came`: the names of the codes merged away that each person's label holds words on (choices, or
    reviews of one), at the unmerge being followed."""

    def __init__(self, cx, names: dict[str, str], theirs: str | bool = False, events: list[dict] | None = None):
        self.names, self.theirs, self.marks = names, theirs, _Marks(cx, theirs if isinstance(theirs, str) else "")
        self.waits: set[str] = set()
        self.held: Any = ()     # (places no merge fills: `_held`)
        self.back: set[str] | None = None
        by: dict[str, set] = {}
        for e in events or []:
            if e["op"] == "merge":
                by.setdefault(str(e["from"]), set()).add(e.get("uid"))
        self.shared = {name for name, uids in by.items() if len(uids) > 1 or None in uids}
        self.names_of = _names_of(events or [])
        self.uid_of = {name: next(iter(uids)) for name, uids in by.items() if name not in self.shared}
        self.came: dict[str, set[str]] = {}

    def holds(self, cx, fw: str) -> dict[str, set[str]]:
        """`came`, as it is now."""
        self.came = _holds(cx, fw, self.names_of)
        return self.came

    def same_code(self, name: str, uid: str | None) -> bool:
        return bool(uid) and self.names.get(name, uid) == uid


def _say_was(cx, fw: str, labels: set, names: set, was: str) -> None:
    """Labels a merge brought, their code called by one of `names` then: they say `was` from now on, the name its undoing goes by."""
    from . import choices

    for x in labels:
        cx.execute(f"UPDATE labels SET merged_from=? WHERE label_id=? AND merged_from IN ({','.join('?' * len(names))})", (was, x, *names))
        cs = choices.read(cx, fw, x)
        choices.write(cx, fw, x, cs, {p: choices.came_as(c, lambda y: was if y in names else y) for p, c in cs.items()})


def _place_taken(cx, fw: str, lid: str, code: str, label_id: Callable) -> bool:
    """Whether the passage of label `lid` has a label of the same kind under the name `code`."""
    row = cx.execute("SELECT passage_id, source FROM labels WHERE label_id=?", (lid,)).fetchone()
    return bool(row and cx.execute("SELECT 1 FROM labels WHERE label_id=?", (label_id(fw, row[0], code, row[1] or ""),)).fetchone())


def _go(cx, fw: str, events: list[dict], todo: set, names: dict[str, str], moving: bool, by_time: bool = False,
        leave: Any = (), starts: dict[str, str] | None = None, theirs: str | bool = False, carried: list | None = None,
        ends: dict | None = None, held: Any = ()) -> int:
    """The labels of codebook `fw` go through its changes (`events`, the whole list, checked and in order). The changes
    `todo` take along every label of their code; a label once on its way goes through each later change of its code too.

    `names` says whose name each is (`owners`). `moving`: for the codebook as these labels know it, before the changes: every
    label goes along, and the names with them. Otherwise it is the codebook as it is now, and the labels that go are the ones
    behind it, among others that are not: a name another code has now is told by the time (`by_time`), or left.
    `starts`: {label: the change it waits before}, labels that go whatever name they stand under. `leave`: labels to leave; `held` (`_held`): the places those keep.
    `ends`: filled with {label: the id of the code it is of in the end} (with `moving`).
    Returns how many labels moved."""
    from .profile import label_id

    chains = _chains(events, through := {})
    starts, leave = starts or {}, set(leave)
    way = _Way(cx, dict(names), theirs, events)
    way.held = held
    now_at = {} if moving else {u: n for n, u in names.items()}   # code -> its name now
    first = set(todo) | set(starts.values())
    if not moving:   # a name that some labels still have to leave: who stands there is not told by the codebook of now
        # (which labels those are can be known, `starts`: under a name none of them has, every label is its code's)
        behind = {r[1] for r in cx.execute("SELECT label_id, code FROM labels WHERE framework=?", (fw,)) if not starts or r[0] in starts}
        for e in events:
            if e["id"] in first and e["op"] != "unmerge" and str(e["from"]) in behind and \
                    names.get(str(e["from"]), e.get("uid")) != e.get("uid"):
                way.names[str(e["from"])] = ""
        had: dict[str, set] = {}   # (nor whose a label is under a name that several codes had, and none has now)
        for e in events:
            for x in (e["from"], e["to"]) if e["op"] == "rename" else (e["from"],) if e["op"] == "merge" else ():
                had.setdefault(str(x), set()).add(e.get("uid"))
        way.names.update({x: "" for x, uids in had.items() if len(uids) > 1 and x not in names and not x.startswith("~")})
    on_way: dict[str, tuple[str, str | None]] = {}   # label -> (the name it has reached, its code), wherever its row stands
    home: dict[str, str] = {}                         # label -> the name it set out from
    whose = _whose(cx, fw, names) if moving else None
    stuck: dict[str, tuple[dict, str]] = {}           # label a merge left where it was -> (the merge, the name it set out from)
    n = 0
    for e in events:
        src, dst, uid = str(e["from"]), str(e["to"]), e.get("uid")
        merged = e["op"] == "merge"
        froms = {e.get("was") or ""} | set(chains.get(e["id"], ()))
        going = {x for x, (at, u) in on_way.items() if at == src and (e["op"] == "unmerge" or not u or not uid or u == uid)}
        going |= {x for x, at in starts.items() if at == e["id"]}
        if e["id"] in todo:
            going |= set(_codes_labels(cx, fw, e, way.names, by_time, whose)) - leave - set(on_way) - set(starts)   # (`starts` says where)
        if e["op"] == "unmerge":
            came = way.holds(cx, fw)   # (a person's label can hold words on several codes)
            stand = {r[0]: (r[1], {r[2], *came.get(r[0], ())}) for r in cx.execute(
                "SELECT label_id, code, merged_from FROM labels WHERE framework=? AND (merged_from IS NOT NULL OR label_id IN (SELECT value "
                "FROM json_each(?)))", (fw, json.dumps(list(came))))}
            if e.get("names"):   # (two people merged the code away under two names of it)
                _say_was(cx, fw, {x for x, (_at, came_) in stand.items() if came_ & e["names"]}, e["names"], str(e["was"]))
                froms |= e["names"]
            if e["id"] in todo and e.get("into_uid"):   # (one left behind under an earlier name of the code it was merged into)
                going |= {x for x, (at, _f) in stand.items() if way.names.get(at) == e["into_uid"] or at in e["names"] and
                          way.names.get(at, uid) in ("", uid)} - leave - set(on_way) - set(starts)
            way.back = (set(stand) - leave - set(on_way) if e["id"] in todo else set()) | way.waits | going
            going = {x for x in going if x in stand and stand[x][1] & froms and
                     (x in on_way or stand[x][0] != (e.get("was") or "") or src == e.get("was") or way.names.get(stand[x][0]) == e.get("into_uid"))}
        went: dict[str, str] = {}
        if going or (e["op"] == "unmerge" and way.back):
            before = {x: home.pop(x, None) for x in going}
            for x in going:
                on_way.pop(x, None)
            to = {dst: going}
            if merged and not moving and now_at.get(e.get("into_uid"), dst) != dst:
                # straight to the code as it is called now, where its labels stand; but beside one that is behind as well
                beside = {x for x in going if way.same_code(dst, e["into_uid"]) and _place_taken(cx, fw, x, dst, label_id)}
                to = {dst: beside, now_at[e["into_uid"]]: going - beside}
            for name, some in to.items():
                n += _follow_one(cx, fw, {**e, "to": name}, label_id, only=some, hyps=set(), carried=carried,
                                 chain=chains.get(e["id"], frozenset()), way=way, went=went, through=through.get(e["id"]))
            if merged:
                stuck.update({x: (e, before.get(x) or src) for x in going - set(went)})
            for old, x in went.items():
                on_way[x] = (str(e["to"]), e.get("into_uid") if merged else uid)
                home[x] = before.get(old) or src
            for x in starts.keys() & going if e["op"] == "unmerge" and e.get("into_uid") else ():
                # (it held words on both codes: those on the other one go on with the changes of that one)
                if went.get(x) != x and x not in on_way and (r := cx.execute("SELECT code FROM labels WHERE label_id=?", (x,)).fetchone()) and r[0] == src:
                    on_way[x], home[x] = (src, e["into_uid"]), before.get(x) or src
        if moving and e["id"] in todo:
            if uid and not merged:
                way.names[dst] = uid
            elif merged and e.get("into_uid"):
                way.names.setdefault(dst, e["into_uid"])
        elif starts and e["id"] in first and not any(x["id"] in first and x["from"] == src for x in events[events.index(e) + 1:]):
            if src in names:
                way.names[src] = names[src]
            else:
                way.names.pop(src, None)
    stuck_now = {x: e.get("uid") for x, (e, _was) in stuck.items()}
    for x, (e, was) in stuck.items():   # it waits under the name its code was merged away under, not under one it passed through
        row = cx.execute("SELECT code, passage_id, source FROM labels WHERE label_id=?", (x,)).fetchone()
        if not row or not str(row[0]).startswith("~"):
            continue
        for name in (x for x in dict.fromkeys((str(e["from"]), was)) if way.same_code(x, e.get("uid"))):
            to_id = label_id(fw, row[1], name, row[2] or "")
            if not _place_taken(cx, fw, x, name, label_id):
                cx.execute("UPDATE labels SET label_id=?, code=? WHERE label_id=?", (to_id, name, x))
                way.marks.move(x, to_id)
                stuck_now[to_id] = e.get("uid")
                stuck_now.pop(x, None)
                break
            if _met_itself(cx, x, to_id, way) and _join(cx, x, to_id, name, way):
                break
    # a name can have been another label's only for a while, on its own way: each one that could not go on goes now to the name it
    # has reached, by a name of its own first (two can be in each other's place)
    late = {}
    for x, (at, u) in list(on_way.items()):
        row = cx.execute("SELECT code, passage_id, source FROM labels WHERE label_id=?", (x,)).fetchone()
        if row and u and row[0] != at and not at.startswith("~") and way.names.get(at) == u:
            tmp = label_id(fw, row[1], f"~{u}~late", row[2] or "")
            if not _place_taken(cx, fw, x, f"~{u}~late", label_id):
                cx.execute("UPDATE labels SET label_id=?, code=? WHERE label_id=?", (tmp, f"~{u}~late", x))
                way.marks.move(x, tmp)
                late[tmp] = (at, u, str(row[0]), home.pop(x), on_way.pop(x))
    for x, (at, u, stood, was, reached) in late.items():
        pid, source = cx.execute("SELECT passage_id, source FROM labels WHERE label_id=?", (x,)).fetchone()
        for name in dict.fromkeys((at, stood)):
            to_id = label_id(fw, pid, name, source or "")
            if not _place_taken(cx, fw, x, name, label_id):
                cx.execute("UPDATE labels SET label_id=?, code=? WHERE label_id=?", (to_id, name, x))
                way.marks.move(x, to_id)
            elif name != at or not _join(cx, x, to_id, name, way, whole=bool(way.theirs)):
                continue
            on_way[to_id], home[to_id] = reached, was
            break
    for x, (at, _u) in list(on_way.items()):   # the name of a swap's first half is no code's: a label that could not go on goes back
        row = cx.execute("SELECT code, passage_id, source FROM labels WHERE label_id=?", (x,)).fetchone()
        if row and str(row[0]).startswith("~") and not at.startswith("~"):
            old = label_id(fw, row[1], home[x], row[2] or "")
            if not _place_taken(cx, fw, x, home[x], label_id):
                cx.execute("UPDATE labels SET label_id=?, code=? WHERE label_id=?", (old, home[x], x))
                way.marks.move(x, old)
                on_way[old] = on_way[x]
    if starts and ends is not None:   # (each label counts once, however many steps it went)
        at_ = {x: r[0] for x in on_way if (r := cx.execute("SELECT code FROM labels WHERE label_id=?", (x,)).fetchone())}
        n = sum(at_.get(x) not in (None, home.get(x)) for x in on_way)
    if ends is not None:
        ends.update({**(whose or {}), **stuck_now, **{x: u for x, (_at, u) in on_way.items()}})
    return n


def _catch_up(cx, fw: str, meta: dict, names: dict[str, str], done: set | None, leave: Any = (), theirs: str | bool = False,
              starts: dict[str, str] | None = None, carried: list | None = None) -> set[str]:
    """The labels that are behind their codebook as it is (`meta`, `names`) follow the changes not followed yet: `done` are
    those that are, None when nobody wrote it down (then no time is trusted either: a list followed long ago moves nothing).
    `starts`: which labels are behind, where that is known (`_go`). Returns the changes followed now."""
    events, starts, _since = _led_here(checked_events(_events(meta))[0], meta, starts)
    got = done or set()
    todo = {e["id"] for e in _without_undone(events, got)} - got
    if todo:
        _go(cx, fw, events, todo, names, moving=False, by_time=done is not None and not starts, leave=leave, starts=starts,
            theirs=theirs, carried=carried)
    return todo


def _checks_follow(cx, fw: str, events: list[dict], todo: set, names: dict[str, str], moving: bool, hyps: set | None) -> None:
    """The checks tagged with a code follow the changes `todo`, as its labels do (`_codes_labels`; an unmerge gives no check
    its tag back)."""
    names = dict(names)
    for e in events:
        if e["id"] not in todo:
            continue
        uid = e.get("uid")
        if e["op"] != "unmerge":
            _follow_checks(cx, fw, e, hyps, whole=bool(uid) and names.get(str(e["from"]), uid) == uid)
        if moving and uid and e["op"] != "merge":
            names[str(e["to"])] = uid


OFFER, WAITING = "codebook_offers", "codebook_waiting"   # keys of `meta`, with the codebook's name: the question a change put to
#                                                          this person; and, in a file, what it says of the labels (`waiting_row`)


def _json_of(cx, key: str) -> Any:
    row = cx.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    try:
        return json.loads(row[0]) if row else None
    except ValueError:
        return None


def _waits(cx, name: str) -> tuple[list[str], dict[str, str] | None]:
    """The changes of codebook `name` that wait for this person's word (or that of the person whose file this is), and the
    labels they are about, each with the change it waits before; None for those: an earlier version made the offer, which does
    not say."""
    for key in (OFFER, WAITING):
        got = _json_of(cx, f"{key}:{name}")
        if isinstance(got, dict):
            events, labels = got.get("events"), got.get("labels")
            return ([str(x) for x in events] if isinstance(events, list) else [],
                    {str(k): str(v) for k, v in labels.items()} if isinstance(labels, dict) else None)
    return [], {}


def followed(cx, name: str) -> set[str] | None:
    """The changes of codebook `name` this copy's labels have followed, without those that wait for the person's word; None
    when nothing was written down. (What a file says of its copy: the labels a change waits for have not followed it.)"""
    got = _json_of(cx, f"codebook_followed:{name}")
    return {str(x) for x in got} - set(_waits(cx, name)[0]) if isinstance(got, list) else None


def waiting_row(cx, name: str) -> dict | None:
    """The row of `meta` a file has about the changes that wait here: which, and for which labels, so the copy that reads it
    tells these labels from those of a code that has the name now. Not the question, which is this person's alone."""
    events, labels = _waits(cx, name)
    if not events:
        return None
    said = {"events": sorted(events), **({} if labels is None else {"labels": labels})}
    return {"key": f"{WAITING}:{name}", "value": json.dumps(said, sort_keys=True)}


def offers_as_sent(cx) -> None:
    """In a copy of the database for a colleague: what waits for this person's word is said as in any file (`sharing.rows_of`)."""
    for (key,) in cx.execute("SELECT key FROM meta WHERE key LIKE ?", (OFFER + ":%",)).fetchall():
        name = key.split(":", 1)[1]
        said, row = followed(cx, name), waiting_row(cx, name)
        if said is not None:
            cx.execute("UPDATE meta SET value=? WHERE key=?", (json.dumps(sorted(said)), f"codebook_followed:{name}"))
        cx.execute("DELETE FROM meta WHERE key=?", (key,))
        if row:
            cx.execute("INSERT OR REPLACE INTO meta(key, value) VALUES (?, ?)", (row["key"], row["value"]))


def ask_here(cx) -> None:
    """A copy made on another computer of the same person's from the file for colleagues: that says only which labels wait
    (`waiting_row`), and the question is this person's here too."""
    for (key,) in cx.execute("SELECT key FROM meta WHERE key LIKE ?", (WAITING + ":%",)).fetchall():
        name, said = key.split(":", 1)[1], _json_of(cx, key)
        if isinstance(said, dict) and said.get("events"):
            cx.execute("INSERT OR IGNORE INTO meta(key, value) VALUES (?, ?)", (f"{OFFER}:{name}", json.dumps(
                {**said, "from": None, "at": now()})))
        cx.execute("DELETE FROM meta WHERE key=?", (key,))


def answer_for_a_new_copy(cx, root: Path) -> None:
    """A copy made from a colleague's file: what waited for their word is no question of this person's. The labels go by the
    codebook that came with them."""
    from .sync.fingerprints import codebook_state

    keys = [r[0] for r in cx.execute("SELECT key FROM meta WHERE key LIKE ? OR key LIKE ?", (OFFER + ":%", WAITING + ":%"))]
    for name in sorted({k.split(":", 1)[1] for k in keys}):
        state = codebook_state(root / "frameworks", name)
        if state is not None:
            follow_there(cx, name, state, state["meta"])
            cx.execute("INSERT OR REPLACE INTO meta(key, value) VALUES (?, ?)", (f"codebook_followed:{name}", json.dumps(
                sorted(e["id"] for e in _events(state["meta"])))))
    cx.executemany("DELETE FROM meta WHERE key=?", [(k,) for k in keys])


def follow(ws: Workspace, name: str | None = None, carried: list | None = None, wait: bool = True,
           named: dict[str, str] | None = None) -> int:
    """Move this project's labels (and checks tagged with a code) as the codebooks' renames and merges say, once per
    change, in the order the codebook lists them (its saves' order). A colleague's labels that come in follow the
    changes their copy had not followed (`follow_there`, from sync/). Returns how many labels moved.
    `named` (from `save`): whose name each was just before the change (`owners`): every label is from before it.
    `carried` (from `save`): where to note the person's decisions a merge carried (`_carry_decision`), which `save`
    puts in its own research log entry; without it, such decisions get an entry of their own here. `wait` False (a
    project being opened): never wait for the write lock another writer holds (a sync round); the changes are then
    followed at the next opening (wave 4 review: an opening waited up to 60 s, and every request with it)."""
    from . import researchlog

    fws = frameworks.available(ws)
    moved = 0
    for fw in ([fws[name]] if name and name in fws else [] if name else list(fws.values())):
        events = _events(fw.meta or {})
        if not events:
            continue
        key = f"codebook_followed:{fw.name}"
        # (a removed code brought back is no change to follow, but labels of a code merged into it can wait for it: `_take_up`)
        if named is None and not set(e["id"] for e in events) - set(ws.meta(key) or []):
            continue
        ok, _skipped = checked_events(events)  # roles (H8): an event that does not fit the list moves nothing
        ok = _led_here(ok, fw.meta or {})[0]
        names = owners(fw.name, fw.codes, fw.meta or {}) if named is None else named
        here: list[dict] = []
        raw = ws._conn()
        before = raw.execute("PRAGMA busy_timeout").fetchone()[0]
        if not wait:
            raw.execute("PRAGMA busy_timeout=0")
        try:
            with ws.connect() as cx:  # read again inside the write lock: two requests at once apply a change once
                if not wait:
                    cx.execute(f"PRAGMA busy_timeout={int(before)}")   # (taken: the rest as usual)
                done = set(ws.meta(key) or [])
                todo = {e["id"] for e in _without_undone(ok, done)} - done
                moved += _go(cx, fw.name, ok, todo, names, moving=named is not None, by_time=True,
                             leave=(leave := _waits(cx, fw.name)[1] or ()), carried=here,
                             held=_held(cx, fw.name, fw.codes, fw.meta or {}, leave) if leave else ())
                _name_free_again(cx, fw.name, fw.meta or {})
                moved += _back_where_they_were(cx, fw.name, fw.meta or {}, here)
                moved += len(_take_up(cx, fw.name, fw.codes, fw.meta or {}, leave=_waits(cx, fw.name)[1] or ()))
                _checks_follow(cx, fw.name, ok, todo, names, named is not None, None)
                # (with those another program followed since the list was read: else they would be followed twice)
                ws.set_meta(key, sorted(done | {e["id"] for e in events}), cx)
                if here and carried is None:   # (a change made in another project, followed here on opening)
                    title = researchlog.quoted(fw.title, 80)
                    researchlog.record(cx, "codebook-changed", f"Followed the merges of the codebook {title}: "
                                       + "; ".join(_carried_words(here)) + ".", "codebook", fw.name, fw.title)
        except sqlite3.OperationalError as e:
            if wait or "locked" not in str(e) and "busy" not in str(e):
                raise
            here = []   # another writer holds the project: followed at the next opening
        finally:
            if not wait:
                raw.execute(f"PRAGMA busy_timeout={int(before)}")
        if carried is not None:
            carried.extend(here)
    return moved


def _without_undone(events: list[dict], done: set) -> list[dict]:
    """Hunt phase 1.5 (wave 4 review): of a merge undone because a colleague merged the two codes the other way first
    (sync/codebook_merge.opposite_merges), labels that never followed it follow neither it nor its undo: following
    both would move the other code's labels away and back without them."""
    undone = {e["undoes"]: e["id"] for e in events if e.get("op") == "unmerge" and e.get("undoes")}
    skip = {x for later, undo in undone.items() if later not in done for x in (later, undo)}
    return [e for e in events if e["id"] not in skip] if skip else events


def _next_stamp(events: list[dict], at: str) -> str:
    """The time a rename, merge or unmerge made now (`at`) gets: later than every one in the list. Two copies' lists are
    put together by these times, and a colleague's clock can be ahead of this one: a change made on top of another then
    still stands after it in every copy."""
    from .sharing import _after

    return _after(max((str(e.get("at") or "") for e in _events({"events": events})), default=""), at)


def _events(meta: dict) -> list[dict]:
    """A codebook's renames, merges and unmerges, in its order."""
    return [e for e in (meta.get("events") or [])
            if isinstance(e, dict) and e.get("op") in ("rename", "merge", "unmerge") and e.get("id")]


def checked_events(events: list[dict]) -> tuple[list[dict], list[str]]:
    """Roles: the events of a codebook's list that fit it, and the ids of those that do not.
    A rename and a merge need two names. An unmerge needs an earlier merge of the list of the code it gives back
    (`was`), into the code it takes the labels from (`from`, as that code is named by then: renames between them are
    followed), and it gives the labels back to that code (`to == was`), or, made by the app (both events name the
    code's id), to the name the code came back under. A list written by hand otherwise moves labels anywhere."""
    ok, skipped = [], []
    merges: list[dict] = []   # {"was", "into" (its name now), "uid"} of the merges so far
    for e in events:
        src, dst = str(e.get("from") or ""), str(e.get("to") or "")
        if not src or not dst or src == dst:
            skipped.append(e["id"])
            continue
        if e["op"] == "unmerge":
            was = str(e.get("was") or "")
            # (made by the app, both say which code: the one it went into can have another name in a list put together from two copies)
            fits = [m for m in merges if m["was"] == was and
                    (e.get("uid") and m["uid"] == e["uid"] and (m["by_id"] or m["into"] == src) or m["into"] == src and dst == was)]
            if not fits:
                skipped.append(e["id"])
                continue
            m = fits[-1]
            src = m["into"]
            merges.remove(m)
            for m2 in m["took"]:   # bug hunt, phase 2 (CR-3): the merges that had gone into it come back with it
                if m2 in merges and m2["into"] == src:
                    m2["into"] = dst   # the unmerge puts the rows under `dst`, as `_chains` has it (for lists written by hand dst == was)
        elif e["op"] == "rename":
            for m in merges:
                if m["into"] == src:
                    m["into"] = dst
        else:
            took = [m for m in merges if m["into"] == src]   # (CR-3: merged on, they stand in the code it goes into)
            for m in took:
                m["into"] = dst
            merges.append({"was": src, "into": dst, "uid": e.get("uid"), "took": took, "by_id": bool(e.get("into_uid"))})
        ok.append(e)
    return ok, skipped


def _standing_uid(uid, new_name, removed):
    """The uid of the code a merged code's labels stand under now (the end of the merges that still stand)."""
    seen = set()
    while uid and uid not in new_name and uid not in seen:
        seen.add(uid)
        nxt = (removed.get(uid) or {}).get("merged_into_uid")
        if not nxt:
            break   # removed, not merged on: its rows wait under it, under the name it was removed under
        uid = nxt
    return uid


def _standing_name(uid, new_name: dict, removed: dict) -> str | None:
    """Bug hunt, phase 2 (CR-3): the name, in the codebook being saved, of the code a merged code's labels stand under now: the
    code it was merged into, or, when that one was merged on too, the code at the end of the merges that still stand."""
    seen = set()
    while uid and uid not in new_name and uid not in seen:
        seen.add(uid)
        uid = (removed.get(uid) or {}).get("merged_into_uid")
    return new_name.get(uid) if uid else None


def _chains(events: list[dict], through: dict[str, dict] | None = None) -> dict[str, frozenset]:
    """Bug hunt, phase 2 (C5): for each unmerge of `events` (as `checked_events` keeps them), the codes whose labels had come
    into the code it gives back by earlier merges and went on with it into the other. `labels.merged_from` keeps the
    first code a label was merged from, so these are what the unmerge takes back besides its own `was`.
    `through`: filled with, for each unmerge, the names under which the code it was merged into went on into
    others, each with that code's id: a label can wait there."""
    inside: dict[str, set[str]] = {}    # code -> the first codes of the labels merged into it, as merged_from names them
    merges: list[dict] = []
    out: dict[str, frozenset] = {}
    for e in events:
        src, dst = str(e.get("from") or ""), str(e.get("to") or "")
        if e["op"] == "merge":
            carried = inside.pop(src, set())
            inside.setdefault(dst, set()).update(carried | {src})
            took = [m for m in merges if m["into"] == src]
            for m in took:
                m["into"] = dst
                m["through"][src] = e.get("uid")
            merges.append({"was": src, "into": dst, "uid": e.get("uid"), "carried": frozenset(carried), "took": took, "through": {}})
        elif e["op"] == "rename":
            if src in inside:
                inside.setdefault(dst, set()).update(inside.pop(src))
            for m in merges:
                if m["into"] == src:
                    m["into"] = dst
        elif e["op"] == "unmerge":
            was = str(e.get("was") or "")
            fits = [m for m in merges if m["was"] == was and m["into"] == src and
                    (dst == was or (e.get("uid") and m["uid"] == e.get("uid")))]
            if fits:
                m = fits[-1]
                merges.remove(m)
                out[e["id"]] = m["carried"]
                if through is not None:
                    through[e["id"]] = m["through"]
                for m2 in merges:       # (undone first, it does not come back with the code it was in)
                    if m in m2["took"]:
                        m2["carried"] -= {was} | m["carried"]
                inside[src] = inside.get(src, set()) - {was} - m["carried"]
                if m["carried"]:
                    inside.setdefault(dst, set()).update(m["carried"])
                for m2 in m["took"]:
                    if m2 in merges and m2["into"] == src:
                        m2["into"] = dst
                        m2["through"].pop(was, None)
    return out


def _last_review(cx, lid: str, mine: str = "") -> dict | None:
    """The review of a label that counts (profile._decisions' order: the last, yours after a colleague's). "carried": a merge brought it (`_carry_decision`)."""
    from .people import me, review_order

    mine = mine or me()
    order, oargs = review_order(mine)
    rows = cx.execute(f"SELECT decision, corrected, reviewer, note, COALESCE(person_id, ?) AS who, "
                      f"json_valid(proposed) AND json_extract(proposed, '$.merged_from') IS NOT NULL FROM reviews WHERE item_kind='label' AND item_id=? {order}", (mine, lid, *oargs)).fetchall()
    if not rows:
        return None
    r = rows[-1]
    return {"decision": r[0], "corrected": r[1], "reviewer": r[2], "note": r[3], "mine": r[4] == mine, "carried": bool(r[5])}


def _weaker_candidate(cx, dst_id: str, src_id: str) -> bool:
    """Whether a merge meets, on a passage, a keyword label of the code it goes into that is too weak to count on keywords
    alone, and brings one that does count, nobody having decided on either. The weaker one then gives way (the next keyword
    pass can make it again) to a copy of the other (`_copy_label`), so a merge loses no passage."""
    from .profile import PROVISIONAL

    rows = {r[0]: r for r in cx.execute("SELECT label_id, source, confidence, superseded_at FROM labels WHERE label_id IN (?, ?)",
                                        (dst_id, src_id))}
    d, s = rows.get(dst_id), rows.get(src_id)
    if not d or not s or s[3] or not {d[1], s[1]} <= {"keywords", "meaning", "both"}:
        return False
    if cx.execute("SELECT 1 FROM reviews WHERE item_kind='label' AND item_id IN (?, ?) LIMIT 1", (dst_id, src_id)).fetchone():
        return False

    def counts(r) -> bool:
        return r[1] == "both" or (r[2] or 0) >= PROVISIONAL

    return counts(s) and not counts(d)


def _copy_label(cx, src_id: str, dst_id: str, src: str, dst: str) -> None:
    """The keyword label `src_id` also as `dst_id`, under the code its own is merged into. The label itself waits under
    Removed codes, as every label of a merged code whose passage has both does, and undoing the merge takes the copy away."""
    cx.execute("DELETE FROM labels WHERE label_id=?", (dst_id,))
    cur = cx.execute("SELECT * FROM labels WHERE label_id=?", (src_id,))
    names = [d[0] for d in cur.description]
    row = {**dict(zip(names, cur.fetchone())), "label_id": dst_id, "code": dst}
    row["merged_from"] = row["merged_from"] or src
    cx.execute(f"INSERT INTO labels({', '.join(names)}) VALUES ({', '.join('?' * len(names))})", [row[n] for n in names])


def _is_copy(cx, label_id: str, of_id: str) -> bool:
    """Whether a label is a copy `_copy_label` made of the other, as it was made, with no decision on it."""
    same = cx.execute("SELECT 1 FROM labels a JOIN labels b ON b.label_id=? WHERE a.label_id=? AND a.source=b.source AND "
                      "a.source IN ('keywords', 'meaning', 'both') AND a.confidence IS b.confidence AND a.created_at IS b.created_at",
                      (of_id, label_id)).fetchone()
    return bool(same) and not cx.execute("SELECT 1 FROM reviews WHERE item_kind='label' AND item_id=? LIMIT 1", (label_id,)).fetchone()


def _carry_decision(cx, old_id: str, new_id: str, src: str, marks: _Marks) -> bool:
    """Hunt phase 1.5 (owner): a merge of code `src` into `dst` met a passage that has both. When this person's own
    word on the `src` label is that it applies (their label, accept or change) and the `dst` label does not count (rejected,
    or a keyword label nobody accepted), the decision goes to the `dst` label as the newer one, in this person's
    name, marked with the code it came from (`proposed.merged_from`), so restoring the codebook from before the merge
    takes it back (`_uncarry_decision`). True when it was carried. Only of the AI's and the keywords' labels: of people's each word
    is counted for both codes where it stands (onecode.py)."""
    from .profile import next_word

    a = _last_review(cx, old_id, marks.me)
    if not a or not a["mine"] or a["decision"] not in ("accept", "change"):
        return False
    b = _last_review(cx, new_id, marks.me)
    row = cx.execute("SELECT code, relevance, direction, confidence, source, framework, passage_id FROM labels WHERE label_id=?",
                     (new_id,)).fetchone()
    if row is None or (b and b["decision"] in ("accept", "change")):
        return False
    if a["carried"]:
        return False   # it was carried here itself: the decision it was made from is of its own code, and is read with these
    if b is None and row[4] in ("model", "person"):
        return False   # it counts already
    proposed = json.dumps({"code": row[0], "relevance": row[1], "direction": row[2], "confidence": row[3],
                           "source": row[4], "merged_from": src})
    cx.execute("INSERT INTO reviews(item_kind, item_id, field, proposed, decision, corrected, reviewer, note, "
               "decided_at, person_id) VALUES ('label', ?, 'label', ?, ?, ?, ?, ?, ?, ?)",
               (new_id, proposed, a["decision"], a["corrected"], a["reviewer"], a["note"],
                next_word(cx, row[5], row[6], row[0], marks.yours), marks.me))
    return True


def _uncarry_decision(cx, lid: str, was: str = "", but: Iterable[str] = ()) -> bool:
    """The decisions `_carry_decision` gave label `lid` from code `was`, taken back (an unmerge of `was`); without `was`: from every code
    `but` these (the label goes out of the merged code, and those stay). Whether there were any."""
    from .people import forget_reviews, mine_sql

    if not cx.execute("SELECT 1 FROM reviews WHERE item_kind='label' AND item_id=? AND instr(proposed, '\"merged_from\"') > 0", (lid,)).fetchone():
        return False    # (before the settings are read: thousands of labels can come back)
    mine, margs = mine_sql()
    ids = [r[0] for r in cx.execute(f"SELECT review_id FROM reviews WHERE item_kind='label' AND item_id=? AND {mine} "
                                    f"AND json_valid(proposed) AND json_extract(proposed, '$.merged_from') {'= ?' if was else 'NOT IN (SELECT value FROM json_each(?))'}",
                                    (lid, *margs, was or json.dumps(sorted(but))))]
    if ids:
        forget_reviews(cx, review_ids=ids)
    return bool(ids)


def _carried_words(carried: list[dict]) -> list[str]:
    """What the research log says of the decisions a merge carried, one line per merge."""
    from .researchlog import quoted

    out = []
    for (src, dst) in dict.fromkeys((c["from"], c["to"]) for c in carried):
        n = len({c["passage_id"] for c in carried if (c["from"], c["to"]) == (src, dst)})
        out.append(f"kept your decision on {n} passage{'s' if n != 1 else ''} you had accepted as {quoted(src, 60)}: "
                   f"{'they count' if n != 1 else 'it counts'} as {quoted(dst, 60)} now, though "
                   f"{quoted(dst, 60)} did not count there before")
    return out


class _Marks:
    """Everything that hangs on a label's key, moved with the label when the key changes (a key is made of the code's name):
    its reviews, the notes of reviews taken back, whose file a review came through, who chose it (choices.py). A new table that
    names a label by its key is moved here too, and nowhere else (a reading of a document again has its own rules: reread.py).
    `who`: whose copy this is, when it is a colleague's scratch copy."""

    def __init__(self, cx, who: str = ""):
        from .people import me

        self.cx, self.me = cx, who or me()   # (once: it reads the settings file, and thousands of labels can move)
        self._yours: set[str] | None = None
        self._of = None
        self._taken: Callable[[dict], str | None] | None = None
        self.notes: dict[str, list[tuple[str, dict]]] | None = None   # label -> the reviews of it taken back: (key, fields)

    @property
    def yours(self) -> set[str]:
        """The ids of this copy's person."""
        from .people import group

        self._yours = self._yours or group(self.cx, self.me)
        return self._yours

    def shown(self, cs: dict[str, dict]) -> str:
        """Whose choice of these a label shows here (`choices.shown`)."""
        from .choices import shown
        from .people import grouped

        self._of = self._of or grouped(self.cx)
        return shown(cs, self.yours, group_of=self._of)

    def taken(self, row: dict) -> str | None:
        """From whose file an earlier version noted it took this label (`choices.taken_from`)."""
        from .choices import taken_from

        self._taken = self._taken or taken_from(self.cx, self.me)
        return self._taken(row)

    def _taken_back(self) -> dict[str, list[tuple[str, dict]]]:
        if self.notes is None:
            self.notes = {}
            for key, title in self.cx.execute("SELECT key, title FROM sync_removed WHERE kind='review'"):
                try:
                    f = json.loads(title or "")
                except ValueError:
                    continue
                if isinstance(f, dict) and f.get("item_kind") == "label":
                    self.notes.setdefault(str(f.get("item_id") or ""), []).append((key, f))
        return self.notes

    def move(self, old: str, new: str, note: str = "old", e: dict | None = None, met: bool = False,
             froms: set[str] | None = None, uids: set[str] | None = None, whole: bool = False) -> None:
        """From the key `old` to `new` (the label's row has its new key already). `note`: which of the two says from whose file
        an earlier version took it, from now on. `e`: the change it goes with. `met`: a label stood under `new`, and the two
        are one now. `froms`: only the choices made for these codes go, and the reviews of choices for them (`uids`: their ids), or
        all reviews (`whole`: nobody's choice is left there) (`_give_back`)."""
        from . import choices
        from .people import REVIEW_KEY, review_key

        cx, notes, mine = self.cx, self._taken_back(), self.me
        row = cx.execute("SELECT framework, source FROM labels WHERE label_id=?", (new,)).fetchone()
        person = bool(row and row[1] == "person")
        if person:
            op = (e or {}).get("op")
            choices.move(cx, row[0], old, new, merged=str(e.get("mark") or e["from"]) if op == "merge" else "",
                         back=str(e.get("was") or "") if op == "unmerge" else "", froms=froms, met=met)
            if op == "merge" and e.get("uid"):
                say_of(cx, {old, new}, [e["uid"], *e.get("with", ())])
        if new == old:
            return
        some = froms is not None and not whole
        for key, f in notes.pop(old, []) if not some else ():
            f = {**{c: f.get(c) for c in REVIEW_KEY}, "item_id": new}
            to = review_key(f)
            cx.execute("INSERT OR IGNORE INTO sync_removed(kind, key, title, at, person_id) SELECT kind, ?, ?, at, person_id "
                       "FROM sync_removed WHERE kind='review' AND key=?", (to, json.dumps(f), key))
            cx.execute("DELETE FROM sync_removed WHERE kind='review' AND key=?", (key,))
            notes.setdefault(new, []).append((to, f))
        gone = {key for key, _f in notes.get(new, [])}
        its = {r[0]: _first_of(r[1]) for r in cx.execute("SELECT review_id, proposed FROM reviews WHERE item_kind='label' AND item_id=?",
                                                         (old,))} if some else {}

        def reviews(item: str) -> list[tuple[int, str, str]]:
            """(row, its key, its key under `new`), a review without a name being this person's."""
            got = cx.execute(f"SELECT review_id, {', '.join(REVIEW_KEY)} FROM reviews WHERE item_kind='label' AND item_id=?",
                             (item,)).fetchall()
            out = []
            for x in got:
                f = dict(zip(REVIEW_KEY, x[1:]))
                f["person_id"] = f["person_id"] or mine
                out.append((x[0], review_key(f), review_key({**f, "item_id": new})))
            return out

        there = {}
        for rid, key, _same in reviews(new):
            if key in gone:   # its author took it back under the label's other key
                cx.execute("DELETE FROM reviews WHERE review_id=?", (rid,))
                cx.execute("DELETE FROM sync_via WHERE kind='review' AND key=?", (key,))
            else:
                there[key] = rid
        for rid, key, to in reviews(old):
            if some and its[rid] not in (uids or ()):
                continue
            relayed = cx.execute("SELECT 1 FROM sync_via WHERE kind='review' AND key=?", (key,)).fetchone()
            if to in gone or to in there:
                cx.execute("DELETE FROM reviews WHERE review_id=?", (rid,))
                cx.execute("DELETE FROM sync_via WHERE kind='review' AND key=?", (key,))
                if not relayed:   # (the same review, from its author's own file: no longer through someone else)
                    cx.execute("DELETE FROM sync_via WHERE kind='review' AND key=?", (to,))
                continue
            cx.execute("UPDATE reviews SET item_id=? WHERE review_id=?", (new, rid))
            cx.execute("UPDATE OR REPLACE sync_via SET key=? WHERE kind='review' AND key=?", (to, key))
        # an earlier version's note of whom this copy took the label from (choices.py `taken_from`)
        if note == "old":
            cx.execute("DELETE FROM sync_from WHERE kind='row:label' AND key=?", (new,))
            cx.execute("UPDATE sync_from SET key=? WHERE kind='row:label' AND key=?", (new, old))
        if cx.execute("DELETE FROM sync_from WHERE kind='row:label' AND key=?", (old,)).rowcount or note == "old":
            self._taken = None


def say_of(cx, labels: Iterable[str], uids: list[str]) -> None:
    """The reviews of labels that hold words on more than one code from now on, and that do not say which codes they speak about (an
    older ENLENS wrote them), say so: about `uids`, the code of the label until now and those that were one with it."""
    for lid in labels:
        cx.execute("UPDATE reviews SET proposed=json_set(COALESCE(proposed, '{}'), '$.about', json(?)) WHERE item_kind='label' AND "
                   "item_id=? AND json_valid(COALESCE(proposed, '{}')) AND json_type(COALESCE(proposed, '{}'))='object' AND "
                   "json_extract(COALESCE(proposed, '{}'), '$.about') IS NULL", (json.dumps(uids), lid))


def _first_of(proposed: Any) -> str | None:
    """The code of the choice that a review was made of, as it says itself (`choices.about_codes`)."""
    from .choices import about_codes

    try:
        got = json.loads(proposed or "null")
    except ValueError:
        return None
    return about_codes(got, {})["of"]


def _met_itself(cx, old_id: str, new_id: str, way: _Way, was: str = "") -> bool:
    """Whether a merge, or the undoing of one (`was`: the code it gives back), brings label `old_id` to a passage where it
    stands already, back from a copy that had followed before: both came from one code by the same merge."""
    a, b = (cx.execute("SELECT merged_from FROM labels WHERE label_id=?", (x,)).fetchone()[0] for x in (old_id, new_id))
    if was:
        return a == was and a not in way.shared and b in (None, was)
    return bool(a) and a == b and a not in way.shared


def _join(cx, old_id: str, new_id: str, dst: str, way: _Way, e: dict | None = None, whole: bool = False) -> bool:
    """A change brings label `old_id` to a passage where `new_id` has the code already. When both came by the same merges they
    are one label, kept once with the reviews and the choices of both; else both stay (undoing the merge gives one of them
    back). Whose choice a person's label then shows is by the rule for every label (`choices.shown`). Where nobody chose by name:
    in this person's copy the one made here stays over one taken from a colleague, then the one that counts, then the later; in
    a colleague's scratch copy nothing is chosen: the one under the new name is the one that comes in. `whole`: they are one
    though they came by other merges (in a scratch copy, which no merge is ever undone in)."""
    from . import choices

    rows = {x: choices.label_row(cx, x) for x in (old_id, new_id)}
    old, new = rows[old_id], rows[new_id]
    marks, fw, both, had = way.marks, old["framework"], {}, {}
    if old["source"] == "person":
        had = {x: choices.read(cx, fw, x) for x in rows}
    if any(had.values()):   # (what stands there without a name is somebody's too)
        both = {x: choices.with_row(cs, rows[x], marks.me, marks.taken(rows[x])) for x, cs in had.items()}
    # (each choice says which merge brought it: undoing one takes that one out again, `_give_back`)
    whole = whole or (e or {}).get("op") == "rename" and all(both.get(x) for x in rows)
    if old["merged_from"] != new["merged_from"] and not whole:
        return False
    if any(both.values()):
        for x, cs in both.items():
            choices.write(cx, fw, x, had[x], cs)
            choices.note_shown(cx, fw, x, cs, rows[x])
        cs = both[new_id]
        for p, c in both[old_id].items():
            cs = {**cs, p: choices.one(cs, p, c)}
        cs = choices.settled(cs)
        p = marks.shown(cs)
        keep_old = (old["created_at"], [old["relevance"], old["direction"]]) == (cs[p]["at"], cs[p]["v"])
    else:
        def rank(x: dict) -> tuple:
            content = json.dumps([str(x[c]) for c in ("relevance", "direction", "quote", "start", "end", "page", "reason")])
            good = not marks.taken(x) if x["source"] == "person" else _counts(cx, x)
            return good, str(x["created_at"] or ""), content

        keep_old = not way.theirs and rank(old) > rank(new)
    cx.execute("DELETE FROM labels WHERE label_id=?", (new_id if keep_old else old_id,))
    if keep_old:
        cx.execute("UPDATE labels SET label_id=?, code=? WHERE label_id=?", (new_id, dst, old_id))
    marks.move(old_id, new_id, note="old" if keep_old else "new", e=e, met=True)
    if any(both.values()):
        cs = choices.read(cx, fw, new_id)
        choices.put_row(cx, choices.label_row(cx, new_id), cs, marks.shown(cs), (old, new))
    return True


def _give_back(cx, fw: str, pid: str, dst: str, e: dict, froms: set[str], holders: list[str], label_id: Callable, way: _Way,
               stayed: set) -> dict[str, str]:
    """The undoing of a merge gives a passage's people's words on the code back to it (`dst`: its name now): every choice made for it, or
    for a code merged into it before (`froms`), and every review of such a choice, wherever they stand (`holders`: the labels that hold
    some). A label that holds others too stays for those; one that holds none more is gone. Returns {label: where it is now}; `stayed`:
    filled with those that held only reviews of such a choice."""
    from . import choices
    from .profile import _show_again

    marks, home, went = way.marks, label_id(fw, pid, dst, "person"), {}
    uids = {e.get("uid"), *(way.uid_of.get(x) for x in froms)} - {None}
    queue, again = list(holders), set()
    for lid in queue:
        row, there = choices.label_row(cx, lid), choices.label_row(cx, home)
        if there and (str(e.get("was") or "") in way.shared or not (way.same_code(dst, e.get("uid")) if e.get("uid") else
                                                                    there["merged_from"] in (None, e.get("was")))):
            went[lid] = lid     # (another label has their place)
            continue
        had = choices.read(cx, fw, lid)
        cs = choices.with_row(had, row, marks.me, marks.taken(row))
        apart = [choices.parted(c, froms) for c in cs.values()]
        whole = not any(stays for _go, stays in apart)
        if not any(go for go, _s in apart):     # (nobody chose it for the code given back)
            if row["code"] == e["from"]:
                cx.execute("UPDATE labels SET merged_from=? WHERE label_id=?", (choices.mark(cs), lid))
            if not there and lid not in again:      # (the choice itself comes home from another label first)
                again.add(lid)
                queue.append(lid)
            elif there and lid != home:
                marks.move(lid, home, note="new", e=e, met=True, froms=froms, uids=uids)
                for x in (row, there):      # (a "reject" can have gone from the one, whose choice it shows again, to the other)
                    _show_again(cx, x, None, marks.me)
                went[lid] = home
                stayed.add(lid)
            continue
        choices.write(cx, fw, lid, had, cs)
        choices.note_shown(cx, fw, lid, cs, row)
        for uid in {_first_of(r[0]) for r in cx.execute("SELECT proposed FROM reviews WHERE item_kind='label' AND item_id=?", (lid,))
                    } - uids - {None} if whole else ():     # (what was said there of a label that waits beside it goes to that one)
            if beside := cx.execute("SELECT label_id FROM labels WHERE framework=? AND passage_id=? AND source='person' AND label_id<>? AND code IN "
                                    "(SELECT value FROM json_each(?))", (fw, pid, lid, json.dumps(sorted(
                                        x for n in way.names_of.get(uid, ()) for x in (n, _left_behind(n, uid)))))).fetchone():
                marks.move(lid, beside[0], note="new", met=True, froms=set(), uids={uid})
        if there:
            got = choices.read(cx, fw, home)
            choices.write(cx, fw, home, got, choices.with_row(got, there, marks.me, marks.taken(there)))
        else:
            cols = [c for c in row if c not in ("label_id", "code")]
            cx.execute(f"INSERT INTO labels(label_id, code, {', '.join(cols)}) SELECT ?, ?, {', '.join(cols)} FROM labels WHERE "
                       "label_id=?", (home, dst, lid))
        marks.move(lid, home, note="old" if whole and not there else "new", e=e, met=there is not None, froms=froms, uids=uids, whole=whole)
        if whole:
            cx.execute("DELETE FROM labels WHERE label_id=?", (lid,))
            way.waits.discard(lid)
        for x in (home,) if whole else (lid, home):
            now_ = choices.read(cx, fw, x)
            stood = row["merged_from"] if x == lid and row["code"] != e["from"] else None     # (it waits itself, by a merge of its own)
            cx.execute("UPDATE labels SET merged_from=? WHERE label_id=?",
                       (choices.mark(now_) or stood and (str(row["code"]).split(" (merged, ")[0] if stood in froms else stood), x))
            choices.put_row(cx, choices.label_row(cx, x), now_, marks.shown(now_), [r for r in (row, there) if r])
        went[lid] = home
    return went


def _counts(cx, label: dict) -> bool:
    """Whether a label of the AI's or of the keyword pass counts, as `profile.effective` has it."""
    from .profile import PROVISIONAL

    said = (_last_review(cx, label["label_id"]) or {}).get("decision")
    if said:
        return said != "reject"
    return not label["superseded_at"] and (label["source"] in ("model", "both") or (label["confidence"] or 0) >= PROVISIONAL)


def _make_room(cx, fw: str, lid: str, there: str, way: _Way, label_id: Callable) -> bool:
    """The AI's or the keywords' label `lid` comes to its own code's name, late: this person was asked about the rename first, or had kept it where it
    was. If a merge has brought another code's label there meanwhile (`there`), that one goes to wait under its own code's name, as if the two had met.
    Returns whether the place is free now."""
    rows = {r[0]: r for r in cx.execute("SELECT label_id, passage_id, source, merged_from FROM labels WHERE label_id IN (?, ?)", (lid, there))}
    if there not in rows or lid not in rows or rows[lid][3] or not (mark := rows[there][3]):
        return False
    whose = {u for n, u in way.names.items() if u and n == _left_behind(mark, u)}
    if len(whose) != 1:
        return False
    name = mark if way.names.get(mark) in whose else _left_behind(mark, *whose)
    to = label_id(fw, rows[there][1], name, rows[there][2] or "")
    if cx.execute("SELECT 1 FROM labels WHERE label_id=?", (to,)).fetchone():
        return False
    cx.execute("UPDATE labels SET label_id=?, code=? WHERE label_id=?", (to, name, there))
    way.marks.move(there, to)
    return True


def _kept_ones_first(cx, fw: str, codes, meta: dict, theirs: str | bool) -> None:
    """In a colleague's scratch copy: a label of the AI's or the keywords' they kept under its code's earlier name, where a merge has brought another
    code's to the place since. Here the two stand as they do in every copy that followed the rename: else what was said of the one would be said of the other."""
    from .profile import label_id

    whose, names = owners(fw, codes, meta, past=True), owners(fw, codes, meta)
    called = {u: n for n, u in names.items() if n in codes}
    old = [n for n, u in whose.items() if n not in names and u in called]
    way = _Way(cx, names, theirs)
    for lid, pid, code, source in cx.execute(
            "SELECT label_id, passage_id, code, source FROM labels WHERE framework=? AND source<>'person' AND merged_from IS NULL AND code IN "
            "(SELECT value FROM json_each(?))", (fw, json.dumps(old))).fetchall() if old else ():
        there = label_id(fw, pid, to := called[whose[code]], source or "")
        if cx.execute("SELECT 1 FROM labels WHERE label_id=? AND merged_from IS NOT NULL", (there,)).fetchone():
            _follow_one(cx, fw, {"op": "rename", "from": code, "to": to, "uid": whose[code]}, label_id, only={lid}, hyps=set(), way=way)


def _follow_one(cx, fw: str, e: dict, label_id: Callable, only: set | None = None, hyps: set | None = None,
                carried: list | None = None, chain: frozenset = frozenset(), way: _Way | None = None,
                went: dict[str, str] | None = None, through: dict[str, str | None] | None = None) -> int:
    """One change, followed by the labels made up to it, or by exactly the labels `only`, wherever they stand (`_go`).
    `hyps`: the checks whose tags follow it (None: every check). `carried`: where to note the person's decisions a merge
    carried to the code it went into (`_carry_decision`). `went`: filled with {label: its id now} of the labels that are now
    of the code it leads to, also one that another label keeps from its place."""
    from .choices import beside as said_beside
    from .choices import label_row
    from .choices import read as read_choices

    src, dst = str(e.get("from") or ""), str(e.get("to") or "")
    if not src or not dst or src == dst and only is None:
        return 0
    way = way or _Way(cx, {})
    went = went if went is not None else {}
    was, mark = e.get("was") or "", e.get("mark") or src   # (`mark`: the name its code was merged away under)
    # bug hunt, phase 2 (C5): an unmerge takes back the labels merged from its own `was`, and those that came into that code by
    # an earlier merge and went on with it (`chain`: `merged_from` keeps only the first code)
    froms = {was} | set(chain)
    if only is None:
        rows = cx.execute("SELECT label_id, passage_id, source, merged_from FROM labels WHERE framework=? AND code=? AND "
                          "COALESCE(created_at, '') <= ?", (fw, src, str(e.get("at") or ""))).fetchall()
        if e["op"] == "unmerge":
            rows = [r for r in rows if r[3] in froms]
    else:
        rows = [r for x in sorted(only) if (r := cx.execute("SELECT label_id, passage_id, source, merged_from FROM labels "
                                                            "WHERE label_id=?", (x,)).fetchone())]
    if e["op"] == "unmerge":  # first the labels that stayed (the passage had both codes): they count again as they are
        stayed = cx.execute("SELECT label_id, passage_id, source, merged_from, code FROM labels WHERE framework=? AND code IN "
                            "(SELECT value FROM json_each(?)) AND merged_from IS NOT NULL",
                            (fw, json.dumps(sorted({was, _left_behind(was, e.get("uid")), *(through or {})})))).fetchall()
        for lid, pid, source, mf, stood in stayed:
            if source == "person" and stood in (through or {}) and stood != was and read_choices(cx, fw, lid):
                continue    # (words people chose by name go each to its own code, below)
            if mf in froms and (way.back is None or lid in way.back) and way.names.get(stood, e.get("uid")) in (
                    None, "", e.get("uid"), (through or {}).get(stood)):
                if mf == was:
                    cx.execute("UPDATE labels SET merged_from=NULL WHERE label_id=?", (lid,))
                    way.marks.move(lid, lid, e=e)
                way.waits.discard(lid)
                if dst != stood and not _place_taken(cx, fw, lid, dst, label_id):   # (the code comes back under another name)
                    now_id = label_id(fw, pid, dst, source or "")
                    cx.execute("UPDATE labels SET label_id=?, code=? WHERE label_id=?", (now_id, dst, lid))
                    way.marks.move(lid, now_id)
                    lid = now_id
                went.setdefault(lid, lid)
                # hunt phase 1.5: the decision the merge carried to the code it went into is taken back with it
                if not way.theirs and _uncarry_decision(cx, label_id(fw, pid, src, source or ""), mf):
                    way.marks.notes = None
    n, given, stayed_put = 0, {}, set()
    if e["op"] == "unmerge" and not e.get("own"):   # then the words people chose by name, wherever they stand on the passage
        own = {r[0] for r in rows}
        some = [x for x, came in (way.came or way.holds(cx, fw)).items() if came & froms and (x in own or way.back is None or x in way.back)]
        by: dict[str, list[str]] = {}
        for lid, pid, code in cx.execute("SELECT l.label_id, l.passage_id, l.code FROM json_each(?) j CROSS JOIN labels l ON l.label_id=j.value "
                                         "WHERE l.source='person' ORDER BY l.label_id", (json.dumps(some),)).fetchall():
            if code not in (dst, _left_behind(was, e.get("uid"))) and (code != was or was == src):   # (`src` can have that name by now)
                by.setdefault(pid, []).append(lid)
        for pid, holders in by.items():
            given.update(_give_back(cx, fw, pid, dst, e, froms, holders, label_id, way, stayed_put))
        n += sum(x != y for x, y in given.items() if x not in stayed_put)
        went.update(given)
    for old_id, pid, source, _mf in rows:
        if old_id in given:
            continue
        if e["op"] == "unmerge" and not cx.execute("SELECT 1 FROM labels WHERE label_id=?", (old_id,)).fetchone():
            continue   # (one that stayed, and has the name its code comes back under by now)
        new_id = label_id(fw, pid, dst, source or "")
        if new_id == old_id:   # (the code it goes to has, by now, the name it stands under)
            if e["op"] == "merge":
                cx.execute("UPDATE labels SET merged_from=COALESCE(merged_from, ?) WHERE label_id=?", (mark, old_id))
            elif e["op"] == "unmerge":
                cx.execute("UPDATE labels SET merged_from=NULL WHERE label_id=? AND merged_from=?", (old_id, was))
            if e["op"] in ("merge", "unmerge"):
                way.marks.move(old_id, new_id, e=e)
            went[old_id] = new_id
            continue
        if e["op"] == "unmerge" and source == "person" and not e.get("own") and read_choices(cx, fw, old_id):
            continue    # (nobody chose it for the code given back)
        if e["op"] == "unmerge" and source == "person" and not e.get("own") and (row := label_row(cx, old_id)) and (
                said := said_beside(cx, row)) and not {came or code for code, came in said} & {*froms, dst, _left_behind(was, e.get("uid"))}:
            cx.execute("UPDATE labels SET merged_from=? WHERE label_id=?", (said[0][1] or None, old_id))
            continue    # (it shows a word on the other code, of a label that waits for an answer)
        # bug hunt, phase 2 (CR-1): a row no answer or pass gives and nobody decided on does not hold the place
        cx.execute("DELETE FROM labels WHERE label_id=? AND superseded_at IS NOT NULL AND label_id NOT IN "
                   "(SELECT item_id FROM reviews WHERE item_kind='label')", (new_id,))
        if e["op"] == "merge" and source != "person" and (pid, "model" if source == "model" else "", e.get("into_uid")) in way.held and not cx.execute(
                "SELECT 1 FROM labels WHERE label_id=?", (new_id,)).fetchone():
            # the label of the code it goes into waits for this person's answer under another name: this one waits beside it, as where that one is there
            cx.execute("UPDATE labels SET merged_from=COALESCE(merged_from, ?) WHERE label_id=?", (mark, old_id))
            way.waits.add(old_id)
            continue
        # whether a label standing there is of the code this one goes to (another code can have had the name since)
        same, copied = way.same_code(dst, e.get("into_uid") if e["op"] == "merge" else e.get("uid")), False
        if e["op"] == "merge" and (same or not e.get("into_uid")):
            same = True
            if copied := _weaker_candidate(cx, new_id, old_id):
                _copy_label(cx, old_id, new_id, src, dst)
            # (what stands there without a name shows a word of this label: a colleague's copy had followed before, and it is the same one)
            if source == "person" and (there := label_row(cx, new_id)) and not read_choices(cx, fw, new_id) and \
                    cx.execute("SELECT code FROM labels WHERE label_id=?", (old_id,)).fetchone()[0] in [code for code, _came in said_beside(cx, there)]:
                cx.execute("DELETE FROM labels WHERE label_id=?", (new_id,))
        there = cx.execute("SELECT merged_from FROM labels WHERE label_id=?", (new_id,)).fetchone()
        if there and there[0] and e["op"] == "rename" and same and source != "person" and _make_room(cx, fw, old_id, new_id, way, label_id):
            there = None
        if there:
            n += 1
            if e["op"] == "merge":
                # the passage has the code it goes into already: this label stays as it is, marked, and waits under
                # Removed codes (so restoring the codebook from before the merge gives it back)
                cx.execute("UPDATE labels SET merged_from=COALESCE(merged_from, ?) WHERE label_id=?", (mark, old_id))
                if not same:
                    went[old_id] = old_id
                    continue
                if not copied and _met_itself(cx, old_id, new_id, way) and _join(cx, old_id, new_id, dst, way, e):
                    went[old_id] = new_id
                    continue
                way.waits.add(old_id)
                # hunt phase 1.5 (owner): the person said this code applies here; the label it goes into does not
                # count (they rejected it, or a keyword label the AI has read since): their own decision goes with
                # the merge, as the newer one, so the passage keeps the code
                if not way.theirs and source != "person" and \
                        _carry_decision(cx, old_id, new_id, _mf or src, way.marks) and carried is not None:
                    carried.append({"from": src, "to": dst, "passage_id": pid})
            elif e["op"] == "unmerge" and _is_copy(cx, old_id, new_id):
                cx.execute("DELETE FROM labels WHERE label_id=?", (old_id,))   # the label itself is back under its own code
            elif e["op"] == "unmerge" and same and _met_itself(cx, old_id, new_id, way, was):
                cx.execute("UPDATE labels SET merged_from=NULL WHERE label_id IN (?, ?)", (old_id, new_id))
                _join(cx, old_id, new_id, dst, way, e)
                way.waits.discard(new_id)
                went[old_id] = new_id
            elif e["op"] == "rename" and same and _join(cx, old_id, new_id, dst, way, e, whole=bool(way.theirs)):
                went[old_id] = new_id
            else:
                # another label is there: never lost, this one stays where it is. An unmerge too: roles (H8) following never
                # deletes a label (a list of changes from someone else's file once deleted labels this way)
                went[old_id] = old_id
            continue
        # (an unmerge clears the mark only where it names the code given back: a label of the chain keeps its first code, it is
        # still in `to` by that earlier merge)
        # (nor does it stay marked as given no more, where only the code it was merged into was not given: `_take_up`)
        cx.execute("UPDATE labels SET label_id=?, code=?, superseded_at=CASE WHEN ? = 'unmerge' AND merged_from = ? AND superseded_at = created_at "
                   "THEN NULL ELSE superseded_at END, merged_from=CASE WHEN ? = 'merge' THEN "
                   "COALESCE(merged_from, ?) WHEN ? = 'unmerge' AND merged_from = ? THEN NULL ELSE merged_from END "
                   "WHERE label_id=?", (new_id, dst, e["op"], was, e["op"], mark, e["op"], was, old_id))
        way.marks.move(old_id, new_id, e=e)
        if e["op"] == "unmerge" and source != "person" and not way.theirs and _uncarry_decision(cx, new_id, but=froms):
            way.marks.notes = None      # (what a merge of a third code had brought to it is not of this one)
        went[old_id] = new_id
        n += 1
    if e["op"] != "unmerge" and (hyps is None or hyps):
        _follow_checks(cx, fw, e, hyps)
    return n


def _follow_checks(cx, fw: str, e: dict, hyps: set | None = None, whole: bool = False) -> None:
    """The checks tagged with the code a rename or merge takes away (`hyps`: these alone; `whole`: whenever they were made)."""
    from .sync.versions import as_taken, held_now

    src, dst, at = str(e["from"]), str(e["to"]), str(e.get("at") or "")
    tagged = [r[0] for r in cx.execute(
        "SELECT hyp_id FROM hypotheses WHERE framework=? AND code=? AND (? OR COALESCE(created_at, '') <= ?) UNION SELECT hyp_id "
        "FROM user_claims WHERE framework=? AND target=? AND (? OR COALESCE(created_at, '') <= ?)",
        (fw, src, whole, at) * 2) if hyps is None or r[0] in hyps]
    if not tagged:
        return
    with as_taken(cx, [("check", k) for k in tagged]):  # (a colleague's check stays theirs: this person did not change it)
        for table, col in (("hypotheses", "code"), ("user_claims", "target")):
            cx.executemany(f"UPDATE {table} SET {col}=? WHERE framework=? AND {col}=? AND (? OR COALESCE(created_at, '') <= ?) "
                           "AND hyp_id=?", [(dst, fw, src, whole, at, k) for k in tagged])
    # (the next version is built on this state too, which another copy that follows the change has)
    held_now(cx, "check", tagged)


def _cannot_wait(cx, name: str, events: list[dict], meta: dict, about: dict[str, str]) -> tuple[dict[str, str], set[str]]:
    """Of the labels a question would be about (`about`: each with the change it waits before): those that follow at once, and
    those with nothing to ask, whose code has their name again.

    A label's key is made of its code's name. Under a name that is another code's now it would be that code's label too: a
    colleague's review of the one would land on the other, and *Keep mine* would leave it under a code its author never
    chose. So too a label an undone merge gives back to its own code, or that holds words for one. `meta`: the codebook as it will be."""
    ids = meta.get("ids") or {}
    now_, of = owners(name, list(ids), meta), {e["id"]: e for e in events}
    under = dict(cx.execute("SELECT label_id, code FROM labels WHERE framework=?", (name,)).fetchall())
    along, settled = {}, set()
    parted = _parted(cx, name, {x: of[at] for x, at in about.items() if at in of}, meta)
    for x, at in about.items():
        uid = (of.get(at) or {}).get("uid")
        if x not in under or not uid:
            continue
        if of[at]["op"] == "unmerge" or now_.get(under[x], uid) != uid:
            along[x] = at
        elif ids.get(under[x]) == uid:   # (one that holds words on a code merged into it, a merge undone since, goes to give them back)
            if x in parted:
                along[x] = at
            else:
                settled.add(x)
    return along, settled


def _back_where_they_were(cx, name: str, meta: dict, carried: list) -> int:
    """After a change made here: labels a question is about whose code has their name again, for the merge or new name asked about was
    undone here. They wait for nothing any more, and give back what a merge undone with it had brought them. Returns how many moved."""
    got = cx.execute("SELECT value FROM meta WHERE key=?", (f"{OFFER}:{name}",)).fetchone()
    offer = json.loads(got[0]) if got else {}
    if not offer.get("labels"):
        return 0
    of, ids = {e["id"]: e for e in _events(meta)}, meta.get("ids") or {}
    under = dict(cx.execute("SELECT label_id, code FROM labels WHERE framework=?", (name,)).fetchall())
    there = {x: of[e] for x, e in offer["labels"].items() if e in of and of[e]["op"] != "unmerge" and of[e].get("uid")
             and ids.get(under.get(x)) == of[e]["uid"]}
    left = {x: e for x, e in offer["labels"].items() if x not in there}
    if not there:
        return 0
    if left:
        cx.execute("UPDATE meta SET value=? WHERE key=?", (json.dumps({**offer, "labels": left}), f"{OFFER}:{name}"))
    else:
        cx.execute("DELETE FROM meta WHERE key=?", (f"{OFFER}:{name}",))
    pages, parted = _passages_of(cx, there), _parted(cx, name, there, meta)
    n = _go_there(cx, name, {x: e for x, e in there.items() if x in parted}, meta, carried=carried) if parted else 0
    _once(cx, name, pages - _passages_of(cx, left))
    return n


def _passages_of(cx, labels: Iterable[str]) -> set[str]:
    return {r[0] for r in cx.execute("SELECT DISTINCT passage_id FROM labels WHERE label_id IN (SELECT value FROM json_each(?))",
                                     (json.dumps(list(labels)),))}


def _once(cx, name: str, passages: set[str]) -> None:
    """On passages where labels waited for an answer and none does now: a label without anybody's name that shows a word somebody said at
    another one there is what a colleague's copy, which had gone on, made of that one. It goes, with what was said of it to the other."""
    from .choices import beside, label_row, raw

    rows = [r[0] for r in cx.execute("SELECT label_id FROM labels WHERE framework=? AND source='person' AND passage_id IN (SELECT value FROM "
                                     "json_each(?)) ORDER BY label_id", (name, json.dumps(sorted(passages))))] if passages else []
    named = raw(cx, name, rows) if rows else {}
    marks = _Marks(cx) if len(named) < len(rows) else None
    for x in rows:
        if x not in named and marks and (said := beside(cx, row := label_row(cx, x))):
            to = cx.execute("SELECT label_id FROM labels WHERE framework=? AND passage_id=? AND source='person' AND code=?",
                            (name, row["passage_id"], said[0][0])).fetchone()[0]
            cx.execute("DELETE FROM labels WHERE label_id=?", (x,))
            marks.move(x, to, note="new", met=True)


def _step_aside(cx, name: str, events: list[dict], along: dict[str, str]) -> dict[str, str]:
    """Labels that waited for this person's word under a name another code gets now (`along`: each with the change it waits before)
    leave that name before the other code's labels come to it, for theirs would join them. Returns them by their ids now, under a
    name of their own, each with its change."""
    of = {e["id"]: e for e in events}
    under = dict(cx.execute("SELECT label_id, code FROM labels WHERE framework=?", (name,)).fetchall()) if along else {}
    out: dict[str, str] = {}
    for n, (code, e) in enumerate(sorted({(under[x], e) for x, e in along.items()})):
        step, went = {"op": "rename", "from": code, "to": f"~{of[e]['uid']}~{n}", "uid": of[e]["uid"], "id": f"~7{n}"}, {}
        _go(cx, name, [step], set(), {}, moving=False, starts={x: step["id"] for x, at in along.items() if (under[x], at) == (code, e)}, ends=went)
        out.update({x: e for x in went})
    return out


def _along_words(cx, events: list[dict], meta: dict, along: dict[str, str]) -> list[dict]:
    """Where labels that follow at once go, for the report: [{"from", "to", "labels"}], before they go."""
    of = {e["id"]: e.get("uid") for e in events}
    name_of = {u: n for n, u in (meta.get("ids") or {}).items()}
    removed = {u: v for u, v in (meta.get("removed") or {}).items() if isinstance(v, dict)}
    out: dict[tuple[str, str], int] = {}
    for x, at in along.items():
        src = cx.execute("SELECT code FROM labels WHERE label_id=?", (x,)).fetchone()[0]
        u = _standing_uid(of[at], name_of, removed)
        dst = name_of.get(u) or (removed.get(u) or {}).get("code") or ""
        if dst and dst != src:
            out[src, dst] = out.get((src, dst), 0) + 1
    return [{"from": a, "to": b, "labels": n} for (a, b), n in sorted(out.items())]


def follow_here(cx, name: str, fw: frameworks.Framework | None, meta: dict, sender: str | None = None, at_once: bool = True,
                report: dict | None = None) -> tuple[list[dict], set, dict]:
    """0.16 (sync/): a colleague's file brings changes of codebook `name` (`meta`: its side file as it will be; `fw`: the
    codebook this copy has until then). This copy's labels follow those they had not, before anything of the file is
    compared with them, and every change counts as followed here. Returns what `_checks_follow` needs for the checks, which
    follow once the file's checks are in: (the list, the changes to follow, whose name each was).

    Roles: only the events that fit the list are followed (`checked_events`; the others are
    counted in `report["skipped_events"]`). This copy's own labels follow at once only when `at_once` (the sender
    made the codebook and this person did not); otherwise the events wait for this person's word (`offers`,
    `answer_offer`), from `sender`, when they would move a label of theirs: the offer keeps which labels, and from which
    change on. A label that cannot wait (`_cannot_wait`) goes along at once, also one that waited already, and the report
    says so (`report["went_along"]`)."""
    events = _events(meta)
    if not events:
        return [], set(), {}
    ok, skipped = checked_events(events)
    key, okey = f"codebook_followed:{name}", f"{OFFER}:{name}"
    row = cx.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    done = set(json.loads(row[0]) if row else [])
    if report is not None:
        report["skipped_events"] = report.get("skipped_events", 0) + len([i for i in skipped if i not in done])
    had = (fw.meta if fw else None) or {}
    names = owners(name, fw.codes if fw else (), had, past=True)
    leave = _waits(cx, name)[1] or ()
    carried: list[dict] = []
    if fw:   # (changed in another project, and this one not opened since)
        done |= _catch_up(cx, name, had, owners(name, fw.codes, had), done, leave, carried=carried)
        _name_free_again(cx, name, had)
    if fw:   # (labels kept under an earlier name of their code (*Keep mine*), which another code gets now: to their code's name first)
        here = owners(name, fw.codes, {**had, "removed": {}})
        past = {n: u for n, u in names.items() if n not in here and u in here.values() and (meta.get("ids") or {}).get(n) not in (None, u)}
        strays = {x: {"op": "rename", "id": f"~{u}", "uid": u} for x, u in (_whose(cx, name, past) if past else {}).items()
                  if u and x not in leave}
        if strays:
            if report is not None:
                report.setdefault("went_along", []).append({"name": name, "changes": _along_words(
                    cx, [*strays.values()], had, {x: e["id"] for x, e in strays.items()})})
            _go_there(cx, name, strays, had, carried=carried)
    stood = _places(owners(name, fw.codes, {**had, "removed": {}}), had) if fw else {}
    ok, _starts, since = _led_here(ok, meta, stood=stood)
    todo = {e["id"] for e in _without_undone(ok, done) if e.get("uid") not in since} - done
    todo |= {x for ids in since.values() for x in ids}   # (one passed over before too, while this copy kept its own name of the code)
    starts: dict[str, str] = {}
    now_along: dict[str, str] = {}   # (those of `starts` that cannot wait: they go with the labels nobody is asked about, for one may
    # have to leave a name before the other comes to it)
    # this copy's labels go from where its codebook had their codes to where it has them now
    ids_ = dict(cx.execute("SELECT label_id, code FROM labels WHERE framework=?", (name,)).fetchall())
    had_ids = {n: u for n, u in owners(name, fw.codes, {**had, "removed": {}}).items()} if fw else {}
    steps = _steps({"codes": [{"uid": u, "code": n} for n, u in had_ids.items()], "meta": had}, meta) if fw else ok
    all_steps = {e["id"] for e in steps}
    said = [*ok, *(e for e in events if e.get("uid") and e["id"] not in {x["id"] for x in ok})]
    got = cx.execute("SELECT value FROM meta WHERE key=?", (okey,)).fetchone()
    offer = json.loads(got[0]) if got else {}
    waited = _passages_of(cx, offer.get("labels") or ())
    gone_on = {x: e for x, e in _cannot_wait(cx, name, said, meta, offer.get("labels") or {})[0].items()
               if next(y["op"] for y in said if y["id"] == e) != "unmerge"}
    if gone_on:
        offer["labels"] = {x: e for x, e in offer["labels"].items() if x not in gone_on}
        if report is not None:
            report.setdefault("went_along", []).append({"name": name, "changes": _along_words(cx, said, meta, gone_on)})
    aside = _step_aside(cx, name, said, gone_on)
    leave = {*leave, *aside}
    held = _held(cx, name, meta.get("ids") or {}, meta, leave) if leave else ()
    if at_once:
        _go(cx, name, steps, all_steps if fw else todo, names, moving=True, leave=leave, carried=carried, held=held)
    else:
        def about_to_go(events: list[dict], those: set) -> dict[str, str]:
            at, chains, whose, out = dict(names), _chains(events), _whose(cx, name, names), {}
            for e in events:
                if e["id"] not in those:
                    continue
                got = _codes_labels(cx, name, e, at, by_time=False, whose=whose)
                if e["op"] == "unmerge":
                    froms = {e.get("was") or "", *chains.get(e["id"], ())}
                    came = _holds(cx, name, _names_of(events))   # (a person's label can hold words on several codes)
                    got = [r[0] for r in cx.execute("SELECT label_id, code, merged_from FROM labels WHERE framework=? AND (merged_from IS "
                                                    "NOT NULL OR label_id IN (SELECT value FROM json_each(?))) AND code IN (?, ?)",
                                                    (name, json.dumps(list(came)), e["from"], e.get("was")))
                           if {r[2], *came.get(r[0], ())} & froms]
                out.update({x: e["id"] for x in got if x not in leave and x not in out})
                if e.get("uid") and e["op"] != "merge":
                    at[str(e["to"])] = e["uid"]
            return out

        starts, go = about_to_go(ok, todo), about_to_go(steps, all_steps)
        starts = {x: e for x, e in starts.items() if x in go}
        code, of = {e["id"]: e["uid"] for e in steps}, {e["id"]: e for e in ok}
        for x, e in starts.items():   # (it goes as a label of the code that comes out of a merge, not of the one it is merged into)
            if of[e].get("uid") != code[go[x]]:
                starts[x] = next((n["id"] for n in said if n["id"] not in done and n["op"] == "unmerge" and n.get("uid") == code[go[x]]), e)
        now_along, _s = _cannot_wait(cx, name, said, meta, starts)
        if now_along and report is not None:
            report.setdefault("went_along", []).append({"name": name, "changes": _along_words(cx, said, meta, now_along)})
        if go.keys() - (starts.keys() - now_along.keys()):   # (no change to ask about says where they go: they stood where their code is no more)
            _go(cx, name, steps, all_steps, names, moving=True, leave={*leave, *(ids_.keys() - go.keys()), *(starts.keys() - now_along.keys())},
                carried=carried, held=held)
    if aside:
        _go_there(cx, name, {x: {"op": "rename", "id": e, "uid": next(y["uid"] for y in said if y["id"] == e)} for x, e in aside.items()},
                  meta, carried=carried)
    about = {**(offer.get("labels") or {}), **starts}
    along, settled = _cannot_wait(cx, name, said, meta, {x: e for x, e in about.items() if x not in now_along})
    waiting = list(offer.get("events") or [])
    if along:
        if report is not None:
            report.setdefault("went_along", []).append({"name": name, "changes": _along_words(cx, said, meta, along)})
        of = {e["id"]: e for e in said}
        # (one a merge left where it was stands under its own code's name: it goes whole, whoever chose it, and with that merge undone
        # it says no more that the merge brought it)
        back = {u for u, v in (had.get("removed") or {}).items() if isinstance(v, dict) and v.get("merged_into_uid")} & \
            {*(meta.get("ids") or {}).values()}
        _go_there(cx, name, {x: {**of[e], "own": own, **({"op": "unmerge"} if own and of[e]["uid"] in back else {})} for x, e in along.items()
                             for own in [names.get(ids_.get(x)) == of[e]["uid"]]}, meta, carried=carried)
    left = {x: e for x, e in about.items() if x not in along and x not in settled and x not in now_along}
    asks = bool(left) or bool(offer) and "labels" not in offer   # (an earlier version's question does not say which labels)
    if asks and (todo and not at_once or gone_on or len(left) < len(about)):
        fresh = [e["id"] for e in ok if e["id"] in todo and e["id"] not in waiting] if not at_once else []
        asked = {"events": waiting + fresh, "from": sender if fresh else offer.get("from"), "at": now() if fresh else offer.get("at")}
        cx.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (okey, json.dumps(
            {**asked, **({"labels": left} if not offer or "labels" in offer else {})})))
        if fresh and report is not None:
            report.setdefault("offered", []).append(name)
    elif (about or gone_on) and not asks:   # nothing is left to ask
        cx.execute("DELETE FROM meta WHERE key=?", (okey,))
    _take_up(cx, name, meta.get("ids") or {}, meta, leave={*leave, *left})
    if offer.get("labels"):
        _once(cx, name, waited - _passages_of(cx, left))
    follows = todo if at_once else set()   # (the checks' tags wait with the labels)
    if (about or gone_on) and not asks:
        follows = todo | set(waiting)
    if carried:   # (hunt phase 1.5, wave 4 review: the decisions a merge carried are said here too, as `follow` does)
        from . import researchlog

        title = str(meta.get("title") or name)
        researchlog.record(cx, "codebook-changed", f"Followed the merges of the codebook {researchlog.quoted(title, 80)}"
                           ": " + "; ".join(_carried_words(carried)) + ".", "codebook", name, title)
    cx.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (key, json.dumps(sorted(e["id"] for e in events))))
    return ok, follows, names


def _places(ids: dict[str, str], meta: dict) -> dict[str, tuple[str, bool]]:
    """{code: (its name, or the one it had when it was removed; whether it was merged away)}, of the codes `ids` {name: code} and
    those `meta` notes as removed."""
    return {**{u: (str(v["code"]), bool(v.get("merged_into_uid"))) for u, v in (meta.get("removed") or {}).items()
               if isinstance(v, dict) and v.get("code")}, **{u: (str(n), False) for n, u in ids.items()}}


def _route(events: list[dict], end: tuple[str, bool], into: str | None, start: tuple[str, bool] | None) -> tuple[list[int], int] | None:
    """The changes of one code (`events`: its own, in order) that led it to the place `end` (`_places`; `into`: the code it was merged
    into), read back from the latest, and how many of them, the last ones, led there from the place `start`. None: none do."""
    dead: set[int] = set()

    def before(e: dict) -> tuple[str, bool]:
        return (str(e.get("was") or ""), True) if e["op"] == "unmerge" else (str(e["from"]), False)

    def back(at: tuple[str, bool], n: int, into: str | None, to_start: bool) -> list[int] | None:
        if to_start and at == start:
            return []
        for i in reversed(range(n)):
            e = events[i]
            fits = e["op"] == "merge" and str(e["from"]) == at[0] and (not into or e.get("into_uid") == into) if at[1] else \
                e["op"] != "merge" and str(e["to"]) == at[0]
            if fits and not (to_start and i in dead):
                rest = back(before(e), i, None, to_start)
                if rest is not None:
                    return [i, *rest]
                dead.add(i)
        return None if to_start else []

    since = back(end, len(events), into, True) if start else None
    if since is not None:
        n = min(since, default=len(events))
        earlier = back(start, n, None, False)
        return since + (earlier or []), len(since)
    way = back(end, len(events), into, False) or []
    return (way, 0) if way or events and before(events[0]) == end else None


def _led_here(events: list[dict], meta: dict, starts: dict[str, str] | None = None, stood: dict[str, tuple[str, bool]] | None = None
              ) -> tuple[list[dict], dict[str, str], dict[str, set]]:
    """The changes (`events`, checked) that led each code to where the codebook `meta` has it, and `starts` (`_go`) by those.
    `stood` (`_places`): where the codes stood before; third, for each of them, the changes that led it from there to here.

    When two people change one code at the same time, both changes are in the list, but a codebook goes by one of them: it keeps
    its own name of the code, or its own merge. Labels follow that one, never the other: a rename to a name the code does not
    have here would take them out of the count. So each code's changes are read back from where it is; one that leads elsewhere is
    left out, and a merge into a code, or its undoing, goes by the name that code has here at that point. A code whose list does
    not lead to it at all (one written by hand) keeps its changes."""
    names = {u: str(n) for n, u in (meta.get("ids") or {}).items()}
    places, removed = _places(meta.get("ids") or {}, meta), meta.get("removed") or {}
    of: dict[str, list[int]] = {}
    for i, e in enumerate(events):
        if e.get("uid"):
            of.setdefault(e["uid"], []).append(i)
    drop: set[int] = set()
    since: dict[str, set] = {}
    for u, mine in of.items():
        way = _route([events[i] for i in mine], places[u], None if u in names else removed[u].get("merged_into_uid"),
                     (stood or {}).get(u)) if u in places else None
        if u in removed and u not in names and not places[u][1] and places[u][0] in (meta.get("ids") or {}):
            way = [], 0   # (removed under a name that is another code's here: its labels stay where they are, not under that one)
        if way is None:
            continue
        keep = [mine[i] for i in way[0]]
        drop |= set(mine) - set(keep)
        if u in (stood or {}) and (way[1] or not keep or places[u] == stood[u]):
            since[u] = {events[i]["id"] for i in keep[:way[1]]}
    called, into, kept, place = {}, {}, [], {}   # (`called`: code -> its name by then; `into`: the code it was merged into)
    for u, mine in of.items():
        e = next((events[i] for i in mine if i not in drop), None)
        called[u] = str(e["from"]) if e else places[u][0]
    for i, e in enumerate(events):
        place[e["id"]] = i
        if i in drop:
            continue
        u = e.get("uid")
        if e["op"] == "merge" and e.get("into_uid"):
            if (v := e["into_uid"]) in removed and v not in names and not places[v][1] and places[v][0] in (meta.get("ids") or {}):
                continue   # (merged into a code removed since, whose name is another code's here: the labels wait under their own)
            e = {**e, "to": called.get(v, e["to"])}
            into[u] = v
        elif e["op"] == "unmerge" and u in into:
            v, seen = into.pop(u), {u}
            while v in into and into[v] not in seen:   # (not round a ring of merges, back to the code itself)
                seen.add(v)
                v = into[v]
            e = {**e, "from": called.get(v, e["from"])}
        if u and e["op"] != "merge":
            called[u] = str(e["to"])
        kept.append((i, e))
    begins = {}
    for x, first_ in (starts or {}).items():
        i = place.get(first_)
        if i not in drop:
            begins[x] = first_
        elif (e := next((e for j, e in kept if j > i and e.get("uid") == events[i].get("uid")), None)):
            begins[x] = e["id"]
    return [e for _i, e in kept if str(e["from"]) != str(e["to"])], begins, since


def _left_behind(name: Any, uid: Any) -> str:
    """The name the labels of code `uid` wait under that a merge left behind (their passage has the code it went into), when the
    code's own name is another's now, or two codes of that name were merged away."""
    return f"{name} (merged, {str(uid)[1:5]})"


def _shared_names(meta: dict) -> set[str]:
    """The names a code merged away cannot keep labels waiting under: a code's, and one that two codes were merged away under."""
    gone = Counter(str(v["code"]) for u, v in (meta.get("removed") or {}).items() if isinstance(v, dict) and v.get("code"))
    return {*map(str, meta.get("ids") or {})} | {n for n, k in gone.items() if k > 1}


def _wait_under(meta: dict, removed: dict[str, dict]) -> dict[str, str]:
    """{code: the name its labels wait under} for the codes `removed` of the codebook `meta`."""
    used = _shared_names(meta)
    return {u: _left_behind(v["code"], u) if v.get("merged_into_uid") and v["code"] in used else str(v["code"]) for u, v in removed.items()}


def _read_since(cx, name: str, pid: str, source: str, at: str, merged: str = "") -> bool:
    """Whether the AI (`source` "model") or the keyword pass has read a passage again since it gave a label at the time `at`, and since the
    label's code was `merged` (before that a reading spoke of the label itself)."""
    if source != "model":
        did = (_json_of(cx, "profile_pass1") or {}).get(name)
        return isinstance(did, dict) and at < (last := str(did.get("whole") or did.get("at") or "")) and merged <= last
    task = f"label:{name}:{pid}"
    if merged and merged > str(cx.execute("SELECT max(received_at) FROM results WHERE task_id=? AND valid=1", (task,)).fetchone()[0] or ""):
        return False
    if cx.execute("SELECT 1 FROM tasks WHERE task_id=? AND status='done' AND created_at > ?", (task, at)).fetchone():
        return True
    # (or in one task, by the stronger model: a label is made before its answer is noted, so it is of the last answer or of one before)
    before = cx.execute("SELECT received_at FROM results WHERE task_id=? AND valid=1 ORDER BY received_at DESC LIMIT 1 OFFSET 1", (task,)).fetchone()
    return bool(before) and at <= str(before[0] or "")


def _held(cx, name: str, codes, meta: dict, leave: Any) -> set[tuple[str, str, str]]:
    """The places that labels which wait for this person's answer (`leave`) hold: {(passage, whose label: "person", "model" or "", the code's id)}, of
    their own code and of the one it is merged into by now. No other code's label takes them meanwhile: the answer brings those there."""
    whose, called = owners(name, codes, meta, past=True), {**{u: "" for u in (meta.get("ids") or {}).values()}}
    return {(pid, source if source in ("person", "model") else "", str(x)) for pid, code, source in cx.execute(
        "SELECT passage_id, code, source FROM labels WHERE label_id IN (SELECT value FROM json_each(?))", (json.dumps(sorted(leave)),))
        for u in [whose.get(code)] for x in (u, _standing_uid(u, called, meta.get("removed") or {})) if x}


def _take_up(cx, name: str, codes, meta: dict, leave: Any = (), theirs: str | bool = False, passage: str = "", given: set | None = None) -> set[str]:
    """Where labels wait whose code was merged into another, and the passage has no label of that one any more (it was there by another
    merge, undone since, or a new reading does not give it), one of them takes the place: a merge loses no passage. First one of the AI's
    or the keywords' that a person agreed with or changed, the last of those; one that nobody said yes to not over a reading that is newer than it
    and does not give the code. Whatever frees a place asks this, so that a save of the codebook finds nothing to do.
    The place is not free while a label of that code stands under an earlier name of it (it waits for this person's answer to a rename, or was kept
    there), nor while one waits for the answer to a merge that brings it there.
    `passage`: of this one only; `given`: the AI is just reading it, and gave these labels. Returns the labels now there."""
    if not any(isinstance(v, dict) and v.get("merged_into_uid") for v in (meta.get("removed") or {}).values()):
        return set()
    from . import choices
    from .onecode import One
    from .profile import label_id, reviews_by_label

    one, out = One(name, codes, meta), set()
    if not one.waits:
        return out
    names, called = {}, {u: c for c, u in one.of.items()}
    for n, u in owners(name, codes, meta, past=True).items():
        names.setdefault(u, set()).add(n)
    kind = "CASE WHEN {0}.source IN ('person', 'model') THEN {0}.source ELSE '' END"
    # (`+`: of one passage by its own index. A label that no reading gives any more and nobody decided on has no place)
    rows = cx.execute(
        f"SELECT l.label_id, l.passage_id, l.code, l.source, l.created_at, l.superseded_at FROM json_each(?) j CROSS JOIN labels l ON l.framework=? "
        f"AND {'+' if passage else ''}l.code=json_extract(j.value, '$[0]'){' AND l.passage_id=?' if passage else ''} WHERE NOT EXISTS (SELECT 1 FROM "
        f"labels o WHERE o.passage_id=l.passage_id AND o.framework=l.framework AND +o.code IN (SELECT value FROM json_each(j.value, '$[1]')) AND "
        f"{kind.format('o')}={kind.format('l')} AND (o.superseded_at IS NULL OR EXISTS (SELECT 1 FROM reviews r WHERE r.item_kind='label' AND "
        "r.item_id=o.label_id))) ORDER BY l.code, l.label_id",
        (json.dumps([[w, sorted({into, *names.get(one.of.get(into), ())})] for w, (_mark, into) in sorted(one.waits.items())]), name, *([passage] if passage else []))).fetchall()
    said = {x: on[-1] for x, on in reviews_by_label(cx, [r[0] for r in rows if r[3] != "person"]).items()} if rows else {}
    yes = {x: choices.text(on["at"]) for x, on in said.items() if on["decision"] in ("accept", "change")}
    held = _held(cx, name, codes, meta, leave) if rows and leave else set()
    taken = {(pid, called[u], kind_) for pid, kind_, u in held if u in called}
    for lid, pid, code, source, at, gone in sorted(rows, key=lambda r: yes.get(r[0], ""), reverse=True):
        mark, into = one.waits[code]
        place = pid, into, source if source in ("person", "model") else ""
        if lid in leave or place in taken:
            continue
        since = source != "person" and (lid not in given if given is not None and source == "model" else _read_since(
            cx, name, pid, source, str(at or ""), one.when[code]))
        if lid not in yes and (gone or since):
            continue
        if since and not gone:
            # (it counts here by the person's word alone. Marked with its own time: undoing the merge takes the mark off, `_follow_one`)
            cx.execute("UPDATE labels SET superseded_at=created_at WHERE label_id=?", (lid,))
        taken.add(place)
        uid = next(u for u, k in one.merged[into].items() if k == mark)
        _follow_one(cx, name, {"op": "merge", "from": code, "to": into, "uid": uid, "into_uid": one.of[into], "mark": mark}, label_id,
                    only={lid}, hyps=set(), way=_Way(cx, {}, theirs))
        out.add(label_id(name, pid, into, source or ""))
    return out


def _name_free_again(cx, name: str, meta: dict) -> None:
    """Labels a merge left behind that made room for another code (`_left_behind`) go back to their code's own name once no code has
    it any more, as they stand in every other copy."""
    gone = {u: v for u, v in (meta.get("removed") or {}).items() if isinstance(v, dict) and v.get("code") and v.get("merged_into_uid")}
    free = {_left_behind(v["code"], u): u for u, v in gone.items() if _wait_under(meta, {u: v})[u] == str(v["code"])}
    here = {x: c for x, c in cx.execute("SELECT label_id, code FROM labels WHERE framework=? AND code LIKE '% (merged, %)'", (name,)) if c in free}
    if here:
        steps = {c: {"op": "rename", "id": f"~6{free[c]}", "from": c, "to": str(gone[free[c]]["code"]), "uid": free[c]} for c in here.values()}
        _go(cx, name, [*steps.values()], set(), {}, moving=False, starts={x: steps[c]["id"] for x, c in here.items()})


def _steps(there: dict, meta: dict, halfway: bool = False) -> list[dict]:
    """The steps that take labels from where one state of a codebook has their codes (`there`: {"codes": [{"uid", "code"}], "meta"})
    to where the state `meta` has them, whatever changes led to either. The lists of two copies cannot be followed for that:
    put together by their times, a change made in one copy comes to lie between two of the other, by names the code did not
    have there. So a code has another name here, or is merged away here and not there, or there and not here, or into another
    code; and its labels go in one way: out of the code they were merged into, to their code's name, into the code it is merged into.
    `halfway`: the labels of a code removed here whose name is another code's by now stop halfway, before they meet that code's."""
    def gone(meta: dict) -> dict[str, dict]:
        return {u: v for u, v in (meta.get("removed") or {}).items() if isinstance(v, dict) and v.get("code")}

    removed, left = gone(meta), gone(there.get("meta") or {})
    names, theirs = {u: str(n) for n, u in (meta.get("ids") or {}).items()}, {c["uid"]: str(c["code"]) for c in there["codes"]}
    left = {u: v for u, v in left.items() if u not in theirs}
    called: dict[str, set] = {}   # code merged away there -> every name it had
    for u, v in left.items():
        called[u] = {str(v["code"]), *(str(x) for e in _events(there.get("meta") or {}) if e.get("uid") == u and e["op"] != "unmerge"
                                          for x in (e["from"], *([e["to"]] if e["op"] == "rename" else ())))}
        called[u] |= {_left_behind(x, u) for x in called[u]}
    ends_in = {u: _standing_uid(v.get("merged_into_uid"), theirs, left) for u, v in left.items()}
    twins: dict[tuple, list[str]] = {}   # (of codes of one name merged into one code, nothing says which a label is of)
    for u, v in left.items():
        twins.setdefault((str(v["code"]), ends_in[u]), []).append(u)
    at = {**{u: str(v["code"]) for u, v in left.items() if not v.get("merged_into_uid")}, **theirs}
    back, first, renames, merges = [], [], [], []

    def merged(u: str) -> str | None:
        """The code whose labels those of `u`, merged away here, count for."""
        return _standing_uid((removed.get(u) or {}).get("merged_into_uid"), names, removed)

    waits, stood = _wait_under(meta, removed), _wait_under({**(there.get("meta") or {}), "ids": {c["code"]: c["uid"] for c in there["codes"]}}, left)
    for u, name in at.items():
        to = names.get(u) or waits.get(u)
        if to and to != name:   # (in two steps: another code can be on its way from that name)
            first.append({"op": "rename", "from": name, "to": f"~{u}~", "uid": u, "id": f"~1{u}"})
            renames.append({"op": "rename", "from": f"~{u}~", "to": str(to), "uid": u, "id": f"~2{u}"})
        if to and u not in names and (into := merged(u)) in names:
            merges.append({"op": "merge", "from": str(to), "to": names[into], "uid": u, "into_uid": into, "id": f"~3{u}",
                           "mark": str(removed[u]["code"])})
    for u, v in left.items():   # (merged away there: its labels come out, first of all: later on, another code merged from the same
        # name can stand there too)
        if u in at:
            continue
        if u not in names and (wait := stood[u]) != (to := waits.get(u) or wait):   # (left behind by the merge: another code has the name now)
            first.append({"op": "rename", "from": wait, "to": f"~{u}~", "uid": u, "id": f"~5{u}"})
            renames.append({"op": "rename", "from": f"~{u}~", "to": to, "uid": u, "id": f"~2{u}"})
        if len(alike := twins[str(v["code"]), ends_in[u]]) > 1 and (
                len({x if x in names else merged(x) for x in alike}) > 1 or u != next((x for x in alike if x in names), min(alike))):
            continue   # (where they are all in one place here, a label goes there whichever it is of, as one of them)
        alone = u in removed and merged(u) not in names   # (removed here, or merged into a code that was: its labels wait for it)
        here = u if u in names or alone else merged(u)
        goes_to = names.get(u) or waits.get(u) or str(v["code"])
        # out of the code they were merged into, and of one that was merged on, where some are left behind
        into, seen, out = v["merged_into_uid"], set(), False
        while into and into not in seen:
            seen.add(into)
            stands = at.get(into) or str((left.get(into) or {}).get("code") or "")
            if (here in names or alone) and stands and (here == u or here != (into if into in names else merged(into))):
                back.append({"op": "unmerge", "from": stands, "to": f"~{u}~", "was": str(v["code"]), "uid": u, "into_uid": into,
                             "names": called[u] - {str(v["code"])}.union(*(called[x] for x in left if x != u and x not in at)),
                             "id": f"~4{u}{len(seen)}"})
                out = True
            into = (left.get(into) or {}).get("merged_into_uid") if into not in theirs else None
        if not out and here in names and here != u and ends_in[u] not in theirs:   # (they waited: the code it was merged into was removed)
            merges.append({"op": "merge", "from": waits.get(u) or stood[u], "to": names[here], "uid": u, "into_uid": here, "id": f"~3{u}",
                           "mark": str(removed[u]["code"])})
        if out:
            if not any(e["id"] == f"~5{u}" for e in first[-1:]):   # (what waits there under its name, also what an earlier merge brought to it)
                first.append({"op": "rename", "from": stood[u], "to": f"~{u}~", "uid": u, "id": f"~5{u}"})
            if not any(e["id"] == f"~2{u}" for e in renames[-1:]):
                renames.append({"op": "rename", "from": f"~{u}~", "to": goes_to, "uid": u, "id": f"~2{u}"})
            if here != u:
                merges.append({"op": "merge", "from": goes_to, "to": names[here], "uid": u, "into_uid": here, "id": f"~3{u}",
                               "mark": str(removed[u]["code"])})
    if halfway:
        renames = [e for e in renames if e["uid"] in names or removed.get(e["uid"], {}).get("merged_into_uid") or e["to"] not in names.values()]
    return [*back, *first, *renames, *merges]


def _parted(cx, fw: str, waiting: dict[str, dict], meta: dict) -> dict[str, list[tuple[str, str]]]:
    """{label: [(code, the name it was merged away under)]}: of the labels that wait, those that hold words on a code that was merged into
    theirs and that the codebook `meta` has somewhere else by now: that merge was undone while they waited."""
    names, removed = {u: n for n, u in (meta.get("ids") or {}).items()}, meta.get("removed") or {}

    def now_(u: str) -> str | None:
        return _standing_uid(u, names, {x: v for x, v in removed.items() if isinstance(v, dict)})

    went = [e for e in _events(meta) if e["op"] == "merge" and e.get("uid") and e.get("into_uid") and now_(e["uid"]) != now_(e["into_uid"])]
    its = {x: e["uid"] for x, e in waiting.items() if e["op"] != "unmerge"}
    if not went or not its:
        return {}
    called, out = _names_of(went), {}
    # (a label of the AI's or the keywords', or one from before names, has no words by name: it is the other code's itself)
    of = {r[0]: {r[1]} for r in cx.execute("SELECT label_id, merged_from FROM labels WHERE framework=? AND merged_from IS NOT NULL AND label_id IN "
                                           "(SELECT value FROM json_each(?))", (fw, json.dumps(sorted(its))))}
    for lid, held in {**of, **_holds(cx, fw, called)}.items():
        for u in sorted(called) if lid in its else ():
            some = held & called[u] - set().union(*(called[x] for x in called if x != u))   # (one name of two codes does not say which)
            if some and u != its[lid] and now_(u) != now_(its[lid]):
                out.setdefault(lid, []).append((u, min(some)))
    return out


def _go_there(cx, fw: str, waiting: dict[str, dict], meta: dict, theirs: str | bool = False, carried: list | None = None,
              went: dict | None = None) -> int:
    """Labels that wait, each with the change it waits before (`waiting`: {label: change}), go to where the codebook `meta` has the code
    of that change, whatever changes were made since they began to wait. Returns how many moved. `went`: filled with the labels, by
    their ids now."""
    groups: dict[tuple[str, str, str, bool, tuple], list[str]] = {}
    called = {u: n for n, u in (meta.get("ids") or {}).items()}
    parted = _parted(cx, fw, waiting, meta)
    for lid, name, came in cx.execute("SELECT label_id, code, merged_from FROM labels WHERE framework=?", (fw,)).fetchall():
        if e := waiting.get(lid):
            was = str(e.get("was") or "")
            if e["op"] == "unmerge" and not came and not e.get("own") and name not in (was, _left_behind(was, e["uid"]), called.get(e["uid"])):
                came = was      # (another code's label that holds reviews of a choice for this one)
            groups.setdefault((e["uid"], name, str(came or "") if e["op"] == "unmerge" else "", bool(e.get("own")),
                               tuple(parted.get(lid, ()))), []).append(lid)
    steps, starts = [], {}
    if went is not None:
        went.update({x: e["uid"] for x, e in waiting.items()})
    for n, ((uid, name, came, own, others), labels) in enumerate(sorted(groups.items())):
        there = {"codes": [{"uid": uid, "code": f"~{uid}~" if came else name}],
                 "meta": {"removed": {u: {"code": x, "merged_into": name, "merged_into_uid": uid} for u, x in others}}}
        way = [e for e in _steps(there, meta) if e["from"] != e["to"]]
        if came:   # (the merge that brought them is undone: they come out of the other code first)
            way.insert(0, {"op": "unmerge", "from": name, "to": f"~{uid}~", "was": came, "uid": uid, "own": own, "id": "~0"})
        way = [{**e, "id": f"{e['id']}{n}"} for e in way]
        steps += way
        starts.update({x: way[0]["id"] for x in labels if way})
    if not steps:
        return 0
    steps.sort(key=lambda e: (e["op"] == "merge", not e["to"].startswith("~"), e["op"] != "unmerge"))   # (all together: two codes can have changed places)
    return _go(cx, fw, steps, set(), owners(fw, list(meta.get("ids") or {}), meta), moving=False, starts=starts, theirs=theirs,
               carried=carried, ends=went)


def heard_of(icx, name: str, state: dict | None) -> set[str]:
    """The changes of codebook `name` a colleague's file knows: followed there, or in its own list."""
    return (followed(icx, name) or set()) | {e["id"] for e in _events((state or {}).get("meta") or {})}


def names_held(ws: Workspace, cx, name: str, codes, meta: dict, coming: dict, back: Any = ()) -> dict[str, str | None]:
    """{name: the id of the code whose labels wait under it} for the names of codebook `name` that are no code's here and have
    labels waiting, or will be once the codes a colleague's copy removed are removed here: a code of theirs that comes in cannot
    have such a name, as the editor refuses it (`save`), or the labels would count for it. Not a name whose labels all leave it
    with the changes that come too; nor one of a code merged away: its labels left behind make room (`_left_behind`). The labels of
    a code removed here do not leave its name, whatever a colleague called the code since: it stays removed here (but one of `back`,
    which they brought back). `codes` {name: id}, `meta`: the codebook here; `coming`: the side file of theirs."""
    gone = {u: v for u, v in (coming.get("removed") or {}).items() if isinstance(v, dict)}
    used = {r[0] for r in cx.execute("SELECT DISTINCT code FROM labels WHERE framework=?", (name,))} if gone else set()
    going = {n: u for n, u in codes.items() if u in gone and n in used}
    out: dict[str, str | None] = {str(gone[u].get("code")): u for u in going.values() if not gone[u].get("merged_into")}
    waiting = {*_waiting(ws, name, codes)}
    if not waiting:
        return out
    whose = owners(name, codes, meta, past=True)
    done = followed(cx, name)
    if done is None:
        done = {e["id"] for e in _events(meta)}
    now_at = {u: n for n, u in whose.items() if n in codes}
    fresh = [e for e in checked_events(_events(coming))[0] if e["id"] not in done]
    away = {u for r in (meta.get("removed") or {}, gone) for u, v in r.items() if isinstance(v, dict) and v.get("merged_into_uid")}
    for held in waiting:
        uid, ways = whose.get(held), []
        if uid in away or uid in now_at and uid not in out.values():   # (a code's of another name: they go along, `follow_here`)
            continue
        if uid in (meta.get("removed") or {}) and uid not in now_at and uid not in back:
            out[held] = uid
            continue
        for e in fresh:
            if (ways and e.get("uid") in ways) or (uid and e.get("uid") == uid and str(e["from"]) == held):
                ways.append(e["uid"])
                if e["op"] == "merge" and e.get("into_uid"):
                    ways += [e["into_uid"], _standing_uid(e["into_uid"], now_at, meta.get("removed") or {})]
        # (merged away: a label stays behind where the passage has the code it goes into already)
        met = [now_at[u] for u in ways if u != uid and u in now_at]
        if not ways or met and cx.execute(
                f"SELECT 1 FROM labels a JOIN labels b ON b.framework=a.framework AND b.passage_id=a.passage_id AND b.source=a.source "
                f"AND b.code IN ({','.join('?' * len(met))}) WHERE a.framework=? AND a.code=? LIMIT 1", (*met, name, held)).fetchone():
            out[held] = uid
    return out


def _of_either(icx, name: str, state: dict, meta: dict) -> list[str]:
    """Labels of a colleague's copy that count for a code two others of one name were merged into there (in two copies: in one, the
    second gets a name of its own, `save`), when the two are not in one place in the codebook `meta`: the label says only the name."""
    left = {u: v for u, v in ((state.get("meta") or {}).get("removed") or {}).items() if isinstance(v, dict) and v.get("merged_into_uid")}
    there, here = {c["uid"]: str(c["code"]) for c in state["codes"]}, {u: str(n) for n, u in (meta.get("ids") or {}).items()}
    same: dict[tuple, set] = {}
    for u, v in left.items():
        same.setdefault((str(v.get("code")), _standing_uid(v["merged_into_uid"], there, left)), set()).add(
            _standing_uid(u, here, meta.get("removed") or {}))
    unlike = {(n, there.get(into)) for (n, into), ends in same.items() if len(ends) > 1}
    return [x for x, code, came in icx.execute("SELECT label_id, code, merged_from FROM labels WHERE framework=? AND merged_from IS NOT "
                                               "NULL AND merged_from != code", (name,)) if (came, code) in unlike] if unlike else []


def follow_there(icx, name: str, state: dict | None, meta: dict, sender: str = "", unsure: list | None = None) -> list[str]:
    """The labels in a colleague's scratch copy, before they are compared with this copy's: they follow what their copy
    had not. First what waits for its person's word there (their codebook, `state`, has it already), then the changes their
    codebook had not heard of (`meta`: the side file as it will be here; `name`: the codebook's name there; `sender`: whose
    copy it is). Labels that wait there under a name that is another code's here are left out of it, with who chose them:
    returns the ids of those lost by it. `unsure`: filled with the ids of those that do not say which of two codes they are of
    (`_of_either`)."""
    from . import choices

    done, theirs = followed(icx, name), (state or {}).get("meta") or {}
    names: dict[str, str] = {}
    if state is not None:
        codes = [c["code"] for c in state["codes"]]
        waiting = _waits(icx, name)[1]
        of = {e["id"]: e for e in _events(theirs) if e.get("uid")} if waiting else {}
        if waiting and all(of.get(e) for e in waiting.values()):
            _go_there(icx, name, {x: of[e] for x, e in waiting.items()}, theirs, theirs=sender or True)
        else:
            _catch_up(icx, name, theirs, owners(name, codes, theirs), done, starts=waiting, theirs=sender or True)
        names = owners(name, codes, theirs, past=True)
        if unsure is not None:
            unsure += _of_either(icx, name, state, meta)
        events = _steps(state, meta, halfway=True)
        todo = {e["id"] for e in events}
    else:
        had = heard_of(icx, name, state)
        events = checked_events(_events(meta))[0]
        todo = {e["id"] for e in _without_undone(events, had)} - had
    # a label that waits there under a name another code has here would count for that code: it stays out until it does not
    ids = meta.get("ids") or {}
    known = {*ids.values(), *(meta.get("removed") or {})}
    leaving = {(str(e["from"]), e.get("uid")) for e in events if e["id"] in todo}

    def out(whose: dict[str, str | None], but: Any = ()) -> list[tuple]:
        rows = [(r[0], r[2], r[3], u) for r in icx.execute("SELECT label_id, code, passage_id, source FROM labels WHERE framework=?",
                                                           (name,)).fetchall()
                if (u := whose.get(r[0])) in known and (r[1], u) not in but
                and (ids.get(r[1]) not in (None, u) or r[1] != waits.get(u, r[1]) or bool(waits) and str(r[1]).startswith("~"))]
        icx.executemany("DELETE FROM reviews WHERE item_kind='label' AND item_id=?", [r[:1] for r in rows])
        icx.executemany("DELETE FROM labels WHERE label_id=?", [r[:1] for r in rows])
        for r in rows:
            choices.drop(icx, name, r[0])
        return rows

    waits: dict[str, str] = {}
    leaving |= {(str(e.get("was")), e.get("uid")) for e in events if e["id"] in todo and e["op"] == "unmerge"}   # (one the merge left)
    left = out(_whose(icx, name, names), leaving)   # first those no change takes away: they would keep others from the name
    ends: dict[str, str | None] = {}
    _go(icx, name, events, todo, names, moving=True, theirs=sender or True, ends=ends)
    if state is not None:   # (nor does one of a removed code stay under any name but the one its code's labels wait under here)
        shared = _shared_names(meta)
        waits = {u: _left_behind(at, u) if merged and at in shared else at for u, (at, merged) in _places({}, meta).items() if u not in ids.values()}
    left += out(ends)
    if state is not None:
        _kept_ones_first(icx, name, ids, meta, sender or True)
        _take_up(icx, name, ids, meta, theirs=sender or True)
    called = {u: n for n, u in ids.items()}   # (one whose passage has the same label under the name its code counts by here is no loss)
    has = {tuple(r) for r in icx.execute("SELECT passage_id, source, code FROM labels WHERE framework=?", (name,))}
    return [x for x, passage, source, u in left if (passage, source, called.get(_standing_uid(u, called, meta.get("removed") or {}))) not in has]


def _moves_any(cx, name: str, events: list[dict]) -> int:
    """How many labels an offer of an earlier version is about, which does not say: those of a code some event takes labels
    from (an estimate)."""
    froms = sorted({str(e.get("from") or "") for e in events})
    return cx.execute(f"SELECT COUNT(*) FROM labels WHERE framework=? AND code IN ({','.join('?' * len(froms))})",
                      (name, *froms)).fetchone()[0]


# ---------------------------------------------------------------------------------------------
# making, moving, copying and removing codebooks
# ---------------------------------------------------------------------------------------------
def name_held(ws: Workspace, name: str, cx=None, everywhere: bool = False) -> bool:
    return held_where(ws, name, cx, everywhere) is not None


def held_where(ws: Workspace, name: str, cx=None, everywhere: bool = False) -> str | None:
    """Whether a removed codebook's work still holds the name: its labels or its read passages (done `label:<name>:…`
    tasks) in this project, or its earlier versions (`history/<name>/`, here or in the folder for all projects).
    All of them are keyed by the bare name, and `remove` keeps them so the codebook can come back (History › Restore):
    a new codebook of the name took them over (it counted the old labels, listed them under *Removed codes*, and the
    AI never read those passages for it). `cx`: the connection to read with (inside a sync's write). `everywhere`: a
    codebook to be kept with all projects shows in every project, so the earlier versions kept in any of them count too
    (`remove` always keeps one; another project's labels cannot be read from here), unless that project has a codebook
    of the name of its own now (its history is that codebook's: nothing there was removed). A project that cannot be
    read (a damaged one, one on a drive not plugged in) is passed over. Returns None when the name is free, else where
    it is held: "" (here, or with all projects) or the other project's name."""
    q = cx.execute if cx is not None else ws._conn().execute
    if q("SELECT 1 FROM labels WHERE framework=? LIMIT 1", (name,)).fetchone():
        return ""
    head = f"label:{name}:"
    if q("SELECT 1 FROM tasks WHERE task_id >= ? AND task_id < ? AND +status='done' LIMIT 1",
         (head, head[:-1] + ";")).fetchone():
        return ""
    if _version_files(ws, name):
        return ""
    return _held_elsewhere(ws, name) if everywhere else None


def _held_elsewhere(ws: Workspace, name: str) -> str | None:
    """`held_where(everywhere=True)`'s look at the other projects: the name of one that keeps a removed codebook's
    versions under `name`, else None."""
    from . import home

    here = Path(ws.root).resolve()
    for pname in home.list_projects():
        try:
            f = home.project_path(pname) / "frameworks"
            if f.resolve().parent == here or (f / f"{name}.csv").is_file():
                continue   # this project (looked at above), or one whose own codebook of the name lives
            d = _version_dir(f, name)
            if d.is_dir() and any(_VID.fullmatch(p.stem) for p in d.glob("c*.json")):
                return pname
        except OSError:
            continue
    return None


def _removal_restorable(db: Path, name: str, versions: set[str]) -> bool:
    """Whether the research log in project database `db` has the entry of codebook `name`'s removal with a version
    that is still kept (`versions`): the one way back the app shows (log.js *Compare with before*, then *Restore*)."""
    try:
        cx = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)
        try:
            ids = {r[0] for r in cx.execute("SELECT version_id FROM research_log WHERE kind='codebook-removed' AND "
                                            "subject_kind='codebook' AND subject_id=?", (name,))}
        finally:
            cx.close()
    except (sqlite3.Error, OSError, ValueError):
        return False
    return bool(ids & versions)


def held_message(name: str, where: str | None = None, ws: Workspace | None = None, moving: bool = False) -> str:
    """The refusal of a name a removed codebook's work holds (`held_where`). Hunt phase 1.5 (owner): it names only a
    way back that exists. A removed codebook has no page, so no *History* button: it comes back from the research
    log's entry of its removal, in the project where it was removed, when that project and the version are still
    there. Nothing frees the name yet (docs/ROADMAP.md, *Delete a removed codebook for good*)."""
    there = f" in the project {where!r}" if where else ""
    back = ""
    if ws is not None:
        try:
            if where:
                from . import home

                d = home.project_path(where) / "frameworks"
                versions = {p.stem for p in _version_dir(d, name).glob("c*.json")}
                db = home.project_path(where) / "enlens.sqlite"
            else:
                versions = {p.stem for p in _version_files(ws, name)}
                db = Path(ws.db_path)
            if not where and not _removal_restorable(db, name, versions):
                # (wave 4 review: a codebook kept with all projects, removed in another project that is still
                # there: its research log has the way back, so that project is named)
                home_versions = {p.stem for p in _version_dir(_home_folder(), name).glob("c*.json")}
                if home_versions:
                    from . import home

                    here = Path(ws.root).resolve()
                    for pname in home.list_projects():
                        try:
                            other = home.project_path(pname)
                            if other.resolve() != here and _removal_restorable(other / "enlens.sqlite", name,
                                                                              home_versions):
                                where, db, versions = pname, other / "enlens.sqlite", home_versions
                                break
                        except OSError:
                            continue
            if _removal_restorable(db, name, versions):
                back = (f"To bring it back, open {'the project ' + repr(where) + ' and its' if where else 'the'} "
                        "Research log: the entry of its removal has “Compare with before”, then “Restore”. Otherwise ")
        except (OSError, ValueError):
            back = ""
    if moving:   # (`move` to all projects: this codebook keeps its name; it stays with this project)
        return (f"A removed codebook called {name!r} still has its labels or its earlier versions{there}, kept under "
                f"that name: kept with all projects, this codebook would take them over there, so it stays with this "
                f"project. {back.replace('Otherwise ', '')}".rstrip())
    return (f"A removed codebook called {name!r} still has its labels or its earlier versions{there}, kept under that "
            f"name: a new codebook of the name would take them over. {back}{'c' if back else 'C'}hoose another name.")


def _free_name(ws: Workspace, name: str, where: str = "project") -> str:
    n = (name or "").strip().lower().replace(" ", "_")
    # an accented letter keeps its letter ("kőzet" is "kozet"), however the accent is written: typed (one character)
    # it was dropped and made "kzet", decomposed (as a Mac writes it) it was kept, and one name gave two codebooks
    n = unicodedata.normalize("NFKD", n).encode("ascii", "ignore").decode("ascii")
    n = re.sub(r"[^a-z0-9_-]", "", n)[:40]
    if not NAME_RE.match(n) or n in BUNDLED:
        raise ValueError("Give the codebook a short name: letters, digits, - or _ (and not 'sdg' or 'sdg_goals').")
    if n in frameworks.available(ws) or (_home_folder() / f"{n}.csv").exists():
        raise ValueError(f"A codebook called {n!r} exists already: choose another name.")
    held = held_where(ws, n, everywhere=where == "home")
    if held is not None:
        raise ValueError(held_message(n, held, ws))
    return n


def _theory_record(ws: Workspace, doc_ids: list[str]) -> dict:
    """What `embed.withheld_codes` needs of a codebook's theory documents: {"project": the project's uid, "docs": their
    ids, "level": the strictest of their settings now, "providers": the providers every one of them allows now}."""
    from . import access, providers

    ids = [str(d) for d in doc_ids if d]
    level = access.most(access.levels(ws, ids, budget=False, provider=None).values()) if ids else "cloud"
    allowed = [p for p in [*providers.TABLE, providers.OTHER]
               if ids and all(v == "cloud" for v in access.levels(ws, ids, budget=False, provider=p).values())]
    return {"project": ws.project_uid(), "docs": ids, "level": level, "providers": allowed}


def create(ws: Workspace, name: str, title: str = "", where: str = "project", start: str = "fresh",
           source: dict | None = None, label: str = "code", prepared: dict | None = None) -> dict:
    """A new codebook. `start`: "fresh" (empty), "themes" (`source`: {"codes": [...]} drafts from `from_themes`, the
    ones a person kept), "theory" (0.18.1: `source`: {"codes": [...], "doc_ids": [...]} drafts from `theorycodes.candidates`,
    the ones a person kept, examples from theory documents dropped; 0.19: several documents, each a group of codes;
    "doc_id" for one still works; the framework draft, theoryframe.make: "groups": [{"group", "group_name"}], the
    codes keeping their own group, and each code's "source_docs" naming its documents), "copy" (`source`: {"of": a codebook's name}), "csv" (`source`: {"csv": text}),
    "qdc" (`source`: {"file": base64, "filename"} of a .qdc or .qdpx, or {"qdc": text}; the result's "imported" says
    what was brought in, what was folded and what left out: qdc_import.py; `prepared`: qdc_import.from_path's result,
    for a file on this computer, never from the app's API)."""
    from . import researchlog

    if where not in ("project", "home"):
        raise ValueError("A codebook is kept with this project or with all projects.")
    n = _free_name(ws, name, where)
    source = source or {}
    state: dict = {"title": title or n.replace("_", " ").capitalize(), "label": label or "code", "directional": False,
                   "groups": [], "codes": []}
    how: str | list = "an empty codebook"
    from_docs: list[str] = []
    imported = None
    # hunt phase 1.5: the theory documents a codebook quotes (`embed.withheld_codes`: its text goes to no embedding
    # server on another computer that may not read them): their ids and project, judged by their settings at the time
    # of embedding where they are, else by what they allowed when it was made; a copy keeps it
    theory = None
    if start == "copy":
        of = frameworks.get(str(source.get("of") or ""), ws)
        if of is None:   # (`get` answers None for no name at all)
            raise ValueError("Choose the codebook to copy.")
        st = _state(of.name, of.codes, json.loads(json.dumps(of.meta or {})), of.title, of.label, of.directional)
        state.update(groups=st["groups"], codes=[{**c, "uid": ""} for c in st["codes"]], label=of.label,
                     directional=of.directional, title=title or f"{of.title} (copy)")
        how = f"a copy of {researchlog.quoted(of.title, 80)}"
        theory = (of.meta or {}).get("theory")
    elif start == "csv":
        codes = frameworks.parse_csv(frameworks.decode(str(source.get("csv") or "").encode("utf-8")), extra=True)
        # (hunt phase 1.5: in the file's order, as the editor writes it: sorted by name, a codebook downloaded and
        # brought back in lost the order its person gave it)
        st = _state(n, codes, {"ordered": True}, state["title"], state["label"], False)
        state.update(groups=st["groups"], codes=[{**c, "uid": ""} for c in st["codes"]])
        how = "a CSV file"
    elif start == "qdc":
        # K1 "In and out": a REFI-QDA codebook (.qdc) or project (.qdpx) from NVivo, ATLAS.ti or MAXQDA (qdc_import.py)
        from . import qdc_import

        got = prepared if prepared is not None else qdc_import.from_source(source)   # prepared: a file read here (CLI)
        state.update(groups=got["groups"], codes=got["codes"], title=title or got["title"] or state["title"])
        imported = got["summary"]
        how = "a REFI-QDA codebook (NVivo, ATLAS.ti or MAXQDA)"
    elif start == "themes":
        picked = [c for c in (source.get("codes") or []) if isinstance(c, dict)]
        if not picked:
            raise ValueError("Tick at least one theme to start from.")
        state["codes"] = picked
        how = f"{len(picked)} theme{'s' if len(picked) != 1 else ''}"
    elif start == "theory":
        # 0.18.1 (K2 part 2, theorycodes.py): the concepts of a theory document a person ticked, each with its
        # definition quoted from the theory; examples only from the evidence documents
        # 0.19: from several theory documents at once (`doc_ids`; `doc_id` alone still works): each document's
        # concepts become a group named after it, and an example never comes from any of them
        from . import theorycodes

        raw = source.get("doc_ids") if source.get("doc_ids") is not None else [source.get("doc_id")]
        if not isinstance(raw, list):
            raise ValueError("Say the theory documents as a list (doc_ids).")
        ids = list(dict.fromkeys(str(d) for d in raw if isinstance(d, str) and d))
        picked = theorycodes.keep_evidence_examples(
            ws, [c for c in (source.get("codes") or []) if isinstance(c, dict)], ids)
        if not picked:
            raise ValueError("Tick at least one concept to start from.")
        titles = {r["doc_id"]: r["title"] or "" for r in ws.query(
            f"SELECT doc_id, title FROM documents WHERE doc_id IN ({','.join('?' * len(ids))})", ids)} if ids else {}

        def docs_of(c: dict) -> list:
            return c.get("source_docs") if isinstance(c.get("source_docs"), list) else [c.get("source_doc")]

        used = [d for d in ids if d in titles and any(d in docs_of(c) for c in picked)]
        theory = _theory_record(ws, used or ids)
        framework = source.get("groups") if isinstance(source.get("groups"), list) else None
        if framework is not None:
            # the framework draft (theoryframe.py): its own groups (what the concepts share, across documents)
            state["groups"] = [{"group": _clean_text(g.get("group"), 60), "group_name": _clean_text(g.get("group_name"), 120)}
                               for g in framework if isinstance(g, dict) and _clean_text(g.get("group"), 60)]
        elif len(used) > 1:
            # hunt phase 2 (F5): a group is named after its document by id, and holds the title the document has
            # outside this copy (the editor shows this copy's)
            out = sharing.shared_titles(ws._conn(), used)
            state["groups"] = [{"group": str(i), "group_name": _clean_text(out.get(d) or f"Theory document {i}", 120),
                                "doc_id": d, "project": ws.project_uid()} for i, d in enumerate(used, 1)]
            number = {d: str(i) for i, d in enumerate(used, 1)}
            picked = [{**c, "group": number.get(c.get("source_doc"), c.get("group") or "")} for c in picked]
        state["codes"] = picked
        n_c = f"{len(picked)} concept{'s' if len(picked) != 1 else ''}"
        # the documents the kept codes come from (a ticked document none of whose concepts was kept is not named);
        # codes that do not say (an older editor): every document sent
        named = [researchlog.Doc(d, 80, titles[d] or "untitled") for d in
                 (used if any(any(docs_of(c)) for c in picked) else ids) if d in titles]
        if len(named) == 1:
            how = [f"{n_c} of the theory document ", named[0]]
        elif named:
            how = [f"{n_c} of {len(named)} theory documents: "]
            for i, d in enumerate(named[:-1]):
                how += [", " if i else "", d]
            how += [" and ", named[-1]]
        else:
            how = [f"{n_c} of a theory document"]
        if framework is not None:
            n_g = len({c.get("group") for c in picked if c.get("group")})
            how += [f", in {n_g} group{'s' if n_g != 1 else ''}"]
        from_docs = [d.doc_id for d in named]
    elif start != "fresh":
        raise ValueError("Start fresh, from themes, from a theory document, from a copy, from a CSV file or from a "
                         "REFI-QDA codebook (.qdc).")
    clean = _clean_state(state)
    kept_links = {g["group"]: g for g in state["groups"] if g.get("doc_id") and g.get("project")}
    clean["groups"] = [{**g, **{k: kept_links[g["group"]][k] for k in ("doc_id", "project")}}
                       if g["group"] in kept_links else g for g in clean["groups"]]
    doc_titles, project = _doc_titles(ws), _project_of(ws)
    for c in clean["codes"]:
        c["uid"] = _new_uid()
        for e in c["examples"]:
            _stored_title(e, doc_titles, project)
    f = folder(ws, where)
    meta = {"title": clean["title"], "label": clean["label"], "editor": True, "ordered": True,
            "ids": {c["code"]: c["uid"] for c in clean["codes"]}, "groups": clean["groups"], "events": [],
            "removed": {}, "places": {c["uid"]: [{k: v for k, v in e.items() if v is not None} for e in c["examples"]]
                                      for c in clean["codes"] if c["examples"]}}
    drafted = {c["uid"]: c["ai_draft"] for c in clean["codes"] if c.get("ai_draft")}
    if drafted:  # K1: the AI's words keep their mark in a copy, as in a save
        meta["drafted"] = drafted
    if theory:
        meta["theory"] = theory
    if clean["directional"]:
        meta["directional"] = True
    _write(f, n, _csv_text(clean["codes"], clean["groups"]), meta)
    with ws.connect() as cx:
        researchlog.record(cx, "codebook-added", researchlog.text(
                               f"Made the codebook {researchlog.quoted(clean['title'], 80)} from ",
                               *([how] if isinstance(how, str) else how),
                               f", kept {'with all projects' if where == 'home' else 'in this project'}"
                               f" ({len(clean['codes'])} code{'s' if len(clean['codes']) != 1 else ''})."),
                           "codebook", n, clean["title"],
                           data={"where": where, "start": start, **({"doc_ids": from_docs} if from_docs else {})})
    if where == "project":  # shared at once when the team's setting says so (teamcodebooks.py)
        from .teamcodebooks import made

        made(ws, n)
    out = load(ws, n)
    if imported is not None:
        out["imported"] = imported
    return out


def remove(ws: Workspace, name: str, why: str | None = None) -> None:
    """Remove a codebook's files (its history stays beside them, so it can be made again from a version). Labels made
    with it stay in the projects: they are results."""
    from . import researchlog

    where, f = locate(ws, name)
    if where == "bundled":
        raise ValueError("The SDG codebooks ship with the app and cannot be removed.")
    title = frameworks.get(name, ws).title
    vid = _keep_version(f, name, "removing the codebook")
    try:
        (f / f"{name}.csv").unlink(missing_ok=True)
    except OSError:   # open in a spreadsheet (Windows): nothing was removed
        _kept(f, name, vid, False)
        raise ValueError(_BUSY) from None
    _kept(f, name, vid, True)
    (f / f"{name}.json").unlink(missing_ok=True)
    with ws.connect() as cx:
        n = _take_back_label_tasks(cx, name)
        taken = (f" {n} label task{'s' if n != 1 else ''} waiting for the AI {'were' if n != 1 else 'was'} taken back "
                 "(a run after bringing it back asks them again)." if n else "")
        researchlog.record(cx, "codebook-removed", f"Removed the codebook {researchlog.quoted(title, 80)} "
                                                   f"({'from all projects' if where == 'home' else 'from this project'})."
                                                   + taken,
                           "codebook", name, title, why=why, version_id=vid, data={"where": where, "tasks": n})
    if where == "home":   # it is gone from every project that used it: so are their waiting tasks
        from . import home

        here = Path(ws.root).resolve()
        for pname in home.list_projects():
            try:
                other = home.project_path(pname)
                if other.resolve() == here or (other / "frameworks" / f"{name}.csv").is_file():
                    continue   # this project (done above), or one with its own codebook of the name
                _take_back_elsewhere(other / "enlens.sqlite", name, title, Path(ws.root).name)
            except (OSError, ValueError, sqlite3.Error):
                continue   # a project that cannot be read or written now: its tasks fail on the codebook, as before


def _take_back_elsewhere(db: Path, name: str, title: str, removed_in: str) -> int:
    """`remove` of a codebook kept with all projects, in another project: its waiting label tasks taken back, with an
    entry in that project's research log. Wave 4 review: the project is not opened (`home.open_project` runs schema
    checks and one-time steps) and is written only when a read-only look finds such tasks; a project busy for more
    than a few seconds (a sync round writing) is passed over: its tasks fail on the codebook, as before."""
    from . import researchlog

    head = f"label:{name}:"
    look = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)
    try:
        waiting = look.execute("SELECT 1 FROM tasks WHERE task_id >= ? AND task_id < ? AND +kind='label' AND +status IN "
                               "('pending', 'retry', 'exported') LIMIT 1", (head, head[:-1] + ";")).fetchone()
    finally:
        look.close()
    if not waiting:
        return 0
    cx = sqlite3.connect(db, timeout=5)
    try:
        with cx:
            n = _take_back_label_tasks(cx, name)
            if n:
                researchlog.record(cx, "codebook-removed", f"The codebook {researchlog.quoted(title, 80)} was removed "
                                   f"from all projects (in the project {removed_in!r}): {n} label "
                                   f"task{'s' if n != 1 else ''} waiting for the AI {'were' if n != 1 else 'was'} "
                                   "taken back here.", "codebook", name, title, data={"where": "home", "tasks": n})
    finally:
        cx.close()
    return n


def _take_back_label_tasks(cx, name: str) -> int:
    """Hunt phase 1.5: the label tasks of codebook `name` still waiting for an AI (in the queue, retried, or in a batch
    handed out), taken back when the codebook is removed: answered, each was refused three times for a codebook that is
    not there (AI work wasted). An answered one stays (its labels are results). Returns how many."""
    head = f"label:{name}:"
    return cx.execute("DELETE FROM tasks WHERE task_id >= ? AND task_id < ? AND +kind='label' AND "
                      "+status IN ('pending', 'retry', 'exported')", (head, head[:-1] + ";")).rowcount


def move(ws: Workspace, name: str, to: str) -> dict:
    """Keep a codebook with all projects (`to` "home") or with this project only ("project"), with its history."""
    from . import researchlog

    where, f = locate(ws, name)
    if where == "bundled":
        raise ValueError("The SDG codebooks ship with the app.")
    if to not in ("project", "home") or to == where:
        raise ValueError("It is kept there already.")
    dest = folder(ws, to)
    if (dest / f"{name}.csv").exists():
        raise ValueError("A codebook of that name is kept there already.")
    if to == "home":
        # hunt phase 1.5: kept with all projects, it shows in every project, and in one that keeps a removed
        # codebook's work under the name it would take that work over, as a new codebook of the name would
        # (`_free_name`). This project's own labels and versions are the moved codebook's own.
        other = _held_elsewhere(ws, name)
        if other is not None:
            raise ValueError(held_message(name, other, ws, moving=True))
    dest.mkdir(parents=True, exist_ok=True)
    for ext in ("csv", "json"):
        if (f / f"{name}.{ext}").is_file():
            shutil.move(str(f / f"{name}.{ext}"), str(dest / f"{name}.{ext}"))
    hist = _version_dir(f, name)
    if hist.is_dir():
        # file by file into the folder there: it may hold versions of an earlier codebook of the name (removed, its
        # history kept on purpose), and moving the whole folder put it INSIDE that one (`history/x/x/`), where the
        # history no longer saw it. A version's id is random, so two never meet.
        into = _version_dir(dest, name)
        into.mkdir(parents=True, exist_ok=True)
        for p in sorted(hist.iterdir()):
            shutil.move(str(p), str(into / p.name))
        try:
            hist.rmdir()
        except OSError:
            pass
    title = frameworks.get(name, ws).title
    with ws.connect() as cx:
        researchlog.record(cx, "codebook-moved", f"The codebook {researchlog.quoted(title, 80)} is now kept "
                                                 f"{'with all projects' if to == 'home' else 'in this project only'}.",
                           "codebook", name, title, data={"from": where, "to": to})
    return load(ws, name)


def copy_here(ws: Workspace, name: str) -> dict:
    """This project's own copy of a codebook kept with all projects, under the same name (it comes first here, so
    the labels made with it stay with it), to change for this project alone."""
    from . import researchlog

    where, f = locate(ws, name)
    if where != "home":
        raise ValueError("Only a codebook kept with all projects can be copied into this project.")
    dest = folder(ws, "project")
    dest.mkdir(parents=True, exist_ok=True)
    for ext in ("csv", "json"):
        if (f / f"{name}.{ext}").is_file():
            shutil.copy2(f / f"{name}.{ext}", dest / f"{name}.{ext}")
    title = frameworks.get(name, ws).title
    with ws.connect() as cx:
        researchlog.record(cx, "codebook-copied", f"Took this project's own copy of the codebook "
                                                  f"{researchlog.quoted(title, 80)}, to change it here only.",
                           "codebook", name, title)
    from .teamcodebooks import made  # shared at once when the team's setting says so

    made(ws, name)
    return load(ws, name)


def csv_of(ws: Workspace, name: str) -> tuple[str, bytes]:
    where, f = locate(ws, name)
    if where == "bundled":
        fw = frameworks.get(name, ws)
        st = _state(name, fw.codes, {}, fw.title, fw.label, fw.directional)
        return f"{name}.csv", _csv_text(_clean_state(st)["codes"], st["groups"]).encode("utf-8-sig")
    text = frameworks.decode((f / f"{name}.csv").read_bytes())
    # hunt phase 2 (F5): what a person downloads is theirs: the groups made from a theory document carry this copy's
    # title of it (the file in the project holds the title outside the copy of whoever renamed it)
    meta = frameworks.get(name, ws).meta or {}
    titles, project = _doc_titles(ws), _project_of(ws)
    by_group = {k: _clean_text(titles[d][0], 120) for k, (d, p) in _links(meta).items()
                if p == project and d in titles and titles[d][0]}  # (by the link alone: the name stored may be older)
    if by_group:
        rows = list(csv.reader(io.StringIO(text)))
        if rows and "group_name" in rows[0] and "group" in rows[0]:
            i, gi = rows[0].index("group_name"), rows[0].index("group")
            for row in rows[1:]:
                if len(row) > max(i, gi) and row[gi] in by_group:
                    row[i] = by_group[row[gi]]
            buf = io.StringIO()
            csv.writer(buf, lineterminator="\n").writerows(rows)
            text = buf.getvalue()
    return f"{name}.csv", _protected_csv(text).encode("utf-8")


def _protected_csv(text: str) -> str:
    """A codebook's file as an export a spreadsheet will not run: every cell through `csv_cell`. The file may have been
    written before 0.17.2 or be a CSV someone imported as it was, so each cell is first taken back to what it says
    (`csv_uncell`): one that is protected already stays as it is, not protected twice. The columns, their order and
    the file's separator stay."""
    text = text.lstrip("\ufeff")
    delim = frameworks._delimiter(text)
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=delim, lineterminator="\n")
    try:   # (`frameworks.lines`: a file with an old Mac's line ends is read as the codebook list reads it)
        for row in csv.reader(frameworks.lines(text), delimiter=delim):
            w.writerow([csv_cell(csv_uncell(x)) for x in row])
    except csv.Error as e:
        raise ValueError(f"The codebook's file cannot be read as CSV ({e}).") from None
    return buf.getvalue()


# ---------------------------------------------------------------------------------------------
# examples, themes, trying a codebook
# ---------------------------------------------------------------------------------------------
def find_example(ws: Workspace, quote: str, doc_id: str | None = None) -> dict | None:
    """Where an example quote is in this project's documents (the quote check): {doc_id, title, page, start, end,
    project}, or None. The quote must be the documents' own words (as every quote is found)."""
    return find_examples(ws, [quote], doc_id).get(" ".join((quote or "").split()))


_LOOKED: "OrderedDict[tuple, dict | None]" = OrderedDict()   # quotes looked for, by project, documents and quote
_LOOKED_MAX = 2000
_LOOKED_LOCK = threading.Lock()


def _needle(q: str) -> tuple[str, bool]:
    """What a passage must hold for `find_quote` to find the quote in it, compared with spaces left out (its spacing
    pass joins words split by spaces): the longest run of letters and digits of the quote's normalised words that are
    plain ASCII (True), which every passage that holds the quote holds in `fast_normalise`'s folding too; for a quote
    without such a run, all of its folded words (False: a capital sigma and Hangul compose differently there, so this
    one is a best effort)."""
    flat = "".join(normalise(q).split())
    runs = re.findall(r"[a-z0-9]+", flat)
    best = max(runs, key=len, default="")
    if len(best) >= 3:
        return best, True
    return "".join(fast_normalise(q).split()).replace("ς", "σ"), False


def find_examples(ws: Workspace, quotes: list[str], doc_id: str | None = None) -> dict[str, dict | None]:
    """Where each example quote is (`find_example`), with one reading of the passages for them all. Each passage's
    text is folded as the quote check folds it (`fast_normalise`, spaces left out) and `find_quote` decides only where
    it holds the quote's words: SQLite's lower() and LIKE fold only ASCII letters, so a quote with a capital accented
    letter, or a ligature in the passage, was never found. A quote looked for against the same documents (the
    project's corpus version) is not looked for again: a codebook's every save looked again for every example
    without a place."""
    from .textutil import find_quote

    out: dict[str, dict | None] = {}
    todo: dict[str, tuple[str, bool]] = {}
    base = (str(ws.db_path.resolve()), ws.corpus_version(), doc_id)
    for quote in quotes:
        q = " ".join((quote or "").split())
        if q in out or q in todo:
            continue
        if len(q) < 8:
            out[q] = None
            continue
        with _LOOKED_LOCK:
            seen = base + (q,) in _LOOKED
            if seen:
                _LOOKED.move_to_end(base + (q,))
                out[q] = _LOOKED[base + (q,)]
        if not seen:
            todo[q] = _needle(q)
    if todo:
        sql = ("SELECT passage_id, doc_id, page, start, text FROM passages " +
               ("WHERE doc_id=? ORDER BY seq" if doc_id else "ORDER BY rowid"))
        found: dict[str, dict] = {}
        cur = ws._conn().execute(sql, (doc_id,) if doc_id else ())
        while len(found) < len(todo):
            rows = cur.fetchmany(500)
            if not rows:
                break
            for r in rows:
                text = r["text"] or ""
                flat = None
                for q, (needle, ascii_) in todo.items():
                    if q in found:
                        continue
                    if flat is None:
                        flat = "".join(fast_normalise(text).split())
                        folded = flat.replace("ς", "σ")
                    if needle not in (flat if ascii_ else folded):
                        continue
                    hit = find_quote(text, q)
                    if hit:
                        # hunt phase 2 (F5): the title the document has outside this copy; the editor fills in this one's
                        title = sharing.shared_titles(ws._conn(), [r["doc_id"]]).get(r["doc_id"])
                        found[q] = {"doc_id": r["doc_id"], "title": title, "page": r["page"],
                                    "start": r["start"] + hit[0], "end": r["start"] + hit[1],
                                    "project": ws.project_uid(), "quote": text[hit[0]:hit[1]]}
        cur.close()
        with _LOOKED_LOCK:
            for q in todo:
                out[q] = found.get(q)
                _LOOKED[base + (q,)] = out[q]
            while len(_LOOKED) > _LOOKED_MAX:
                _LOOKED.popitem(last=False)
    return {q: (dict(v) if v else None) for q, v in out.items()}


def _sentence_at(text: str, n: int = 260) -> tuple[str, int, int]:
    """A whole sentence of a passage to show as an example (its first of a fair length): (its words with the spacing
    evened out, where it starts and ends in `text`)."""
    text = text or ""
    for m in re.finditer(r"\S[^.!?]*[.!?]+(?=\s|$)", text):
        words = " ".join(m.group().split())
        if 40 <= len(words) <= n:
            return words, m.start(), m.end()
    cut = text[:n]
    if len(text) > n and " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    lead = len(cut) - len(cut.lstrip())
    return " ".join(cut.split()), lead, len(cut.rstrip())


def _sentence(text: str, n: int = 260) -> str:
    return _sentence_at(text, n)[0]


def theme_sources(ws: Workspace, all_projects: bool = False) -> list[dict]:
    """The sets of themes a codebook can start from: this project's (and, with `all_projects`, every project's), each
    theme shown (not removed, merges applied) as a draft code: a short name made of words of its name (0.16.1,
    codenames.py: `names` from the shortest to the longest, `pick` the one chosen, `sure` whether the documents showed
    it specific enough), its description (where the AI named it), its key terms as the words it is matched by, and its
    best passages as examples."""
    from . import codenames, home, themes

    out = []
    projects = [(None, ws)]
    if all_projects:
        here = Path(ws.root).resolve()
        for pname in home.list_projects():
            if home.is_temporary(pname) or home.project_path(pname).resolve() == here:
                continue
            try:
                projects.append((pname, home.open_project(pname)))
            except Exception:  # noqa: BLE001 - a project that cannot be opened is left out
                continue
    for pname, w in projects:
        for run in themes.runs(w):
            try:
                v = themes.view(w, run["run_id"])
            except Exception:  # noqa: BLE001
                continue
            try:
                short = codenames.for_run(w, run["run_id"], v["themes"])
            except Exception:  # noqa: BLE001 - names by cutting at a word, as a last resort
                short = {}
            drafts = []
            for t in v["themes"]:
                nm = short.get(t["theme_id"]) or {"names": [codenames.cut(t["name"]) or f"Theme {t['theme_id']}"],
                                                  "pick": 0, "sure": False}
                examples = []
                for rep in (t.get("representatives") or [])[:3]:
                    pid = rep.get("passage_id") if isinstance(rep, dict) else rep
                    r = w.query("SELECT p.doc_id, p.page, p.start, p.text, d.title FROM passages p JOIN documents d ON "
                                "d.doc_id=p.doc_id WHERE p.passage_id=?", (pid,))
                    if r:
                        q, a, z = _sentence_at(r[0]["text"])
                        examples.append({"quote": q, "doc_id": r[0]["doc_id"],
                                         "title": sharing.shared_titles(w._conn(), [r[0]["doc_id"]]).get(r[0]["doc_id"]),
                                         "page": r[0]["page"], "project": w.project_uid(),
                                         "start": r[0]["start"] + a, "end": r[0]["start"] + z})
                desc = (t.get("description") or "").strip()
                drafts.append({"theme_id": t["theme_id"], "name": t["name"], "size": t["size"],
                               "named_by": t.get("name_source"), "names": nm["names"], "pick": nm["pick"],
                               "sure": nm["sure"],
                               "code": {"code": nm["names"][nm["pick"]],
                                        "description": desc or f"Passages about {t['name']}.",
                                        "described": bool(desc), "group": "", "keywords": list(t.get("terms") or [])[:8],
                                        "include": "", "exclude": "", "examples": examples}})
            if drafts:
                out.append({"project": pname, "here": pname is None, "run_id": run["run_id"],
                            "created_at": run["created_at"], "mode": run["mode"], "themes": drafts})
    if all_projects and len(projects) > 1:
        try:  # this project's keyword index stays the most recent in memory: other projects' were loaded to name codes
            from .search import passage_index
            passage_index(ws)
        except Exception:  # noqa: BLE001
            pass
    return out


def _draft(state: dict) -> frameworks.Framework:
    clean = _clean_state(state, draft=True)
    gname = {g["group"]: g["group_name"] for g in clean["groups"]}
    codes = {c["code"]: Code(c["code"], c["description"], c["group"], gname.get(c["group"], ""), c["include"],
                             c["exclude"], tuple(c["keywords"])) for c in clean["codes"]}
    return frameworks.Framework("draft", clean["title"] or "draft", clean["label"], codes, "draft",
                                directional=clean["directional"], ordered=True)


def try_codes(ws: Workspace, state: dict, progress: Callable[[int, int], None] | None = None) -> dict:
    """Without AI: for each code of a codebook (as the editor has it, saved or not), how many passages and documents
    the keyword pass would pick, with three of them. The same rules as the Profile page's keyword pass (meaning
    search left out): a code that picks nothing, or nearly everything, shows before any AI labels."""
    from .profile import MAX_CANDIDATES, keyword_candidates, rank_candidates
    from .search import passage_index

    from .concordance import CHUNK

    from .docrole import theory_docs

    fw = _draft(state)
    idx = passage_index(ws)
    # theory documents are never labelled with a codebook (as `keyword_pass` leaves them out): neither in the counts nor
    # in what they are a share of; a working document is labelled, so it stays in
    theory = theory_docs(ws._conn())
    which = [i for i, d in enumerate(idx.doc_of) if d not in theory]
    n_rows = len(which)
    idf = idx.bm25.idf
    totals: dict[str, float] = {}
    per: dict[str, dict] = {c: {"passages": 0, "docs": set(), "examples": []} for c in fw.codes}
    titles = {r[0]: r[1] for r in ws.query("SELECT doc_id, title FROM documents")}
    # the passages' text a chunk at a time, not all of it at once
    rows = (r for k in range(0, n_rows, CHUNK) for r in idx.read(which[k:k + CHUNK]))
    for n, r in enumerate(rows, 1):
        cands = keyword_candidates(fw, r["text"], idf, totals)
        for code, _c in rank_candidates(cands)[:MAX_CANDIDATES]:
            p = per[code]
            p["passages"] += 1
            p["docs"].add(r["doc_id"])
            if len(p["examples"]) < 3 and r["doc_id"] not in {x["doc_id"] for x in p["examples"]}:
                p["examples"].append({"passage_id": r["passage_id"], "doc_id": r["doc_id"],
                                      "title": titles.get(r["doc_id"]), "page": r["page"],
                                      "text": _sentence(r["text"], 300)})
        if progress and n % 500 == 0:
            progress(n, n_rows)
    total_docs = len(set(idx.doc_of) - theory)
    out = {}
    for code, p in per.items():
        share = p["passages"] / max(1, n_rows)
        out[code] = {"passages": p["passages"], "documents": len(p["docs"]), "examples": p["examples"],
                     "share": round(share, 4),
                     "note": ("matches nothing: add words it is matched by, or change its definition"
                              if not p["passages"] else
                              "matches a large part of the documents: its words may be too common" if share > 0.25
                              else None)}
    return {"passages": n_rows, "documents": total_docs, "codes": out}


def relabel_passages(ws: Workspace, name: str, code: str) -> list[str]:
    """The passages the AI labelled with `code` before its wording changed: their label tasks are taken back (the
    labels stay until the new answers replace them), so a labelling run reads them again with the new wording."""
    try:
        fw = frameworks.get(name, ws)
    except ValueError:
        return []
    meta = fw.meta or {}
    rw = _rewords(meta).get((meta.get("ids") or {}).get(code) or default_uid(name, code)) if code in fw.codes else None
    if not rw:
        return []
    pids = _stale_passages(ws, name, code, rw)
    with ws.connect() as cx:
        for pid in pids:
            cx.execute("DELETE FROM tasks WHERE task_id=? AND status IN ('done', 'failed')", (f"label:{name}:{pid}",))
    return pids


# ---------------------------------------------------------------------------------------------
# history.py: a codebook's versions are files beside it
# ---------------------------------------------------------------------------------------------
def _title_of(ws: Workspace, name: str) -> str:
    from .researchlog import quoted

    try:
        return f"the codebook {quoted(frameworks.get(name, ws).title, 80)}"
    except ValueError:
        return f"the codebook {name}"


def _find_version(ws: Workspace, name: str, vid: str) -> Path:
    _name_ok(name)
    if not _VID.fullmatch(vid or ""):
        raise KeyError(vid)
    for p in _version_files(ws, name):
        if p.stem == vid:
            return p
    raise KeyError(vid)


def _versions(ws: Workspace, name: str) -> list[dict]:
    out = []
    for p in _version_files(ws, name):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        out.append({**{k: d.get(k) for k in ("version_id", "at", "person_id", "label")}, "_ns": int(d.get("ns") or 0)})
    out.sort(key=lambda d: (d.get("at") or "", d["_ns"]), reverse=True)
    for d in out:
        d.pop("_ns")
    return out


def _load_version(ws: Workspace, name: str, vid: str) -> tuple[dict, dict]:
    d = json.loads(_find_version(ws, name, vid).read_text(encoding="utf-8"))
    meta = d.get("meta") or {}
    codes = frameworks.parse_csv(d.get("csv") or "code,description\n", allow_empty=True, extra=bool(meta.get("editor")))
    # (hunt phase 2, F5: the version's groups and examples name their documents by id: this copy's titles fill in, as
    # in the editor, so that restoring it stores no name that was typed by nobody)
    st = _state(name, codes, meta, meta.get("title") or name, meta.get("label") or "code",
                bool(meta.get("directional")), _doc_titles(ws), _project_of(ws))
    return {k: d.get(k) for k in ("version_id", "at", "person_id", "label")}, st


def _capture(ws: Workspace, cx, name: str) -> dict | None:
    try:
        return state_of(ws, name)
    except (ValueError, KeyError):  # removed: compared with nothing, so Restore says what comes back
        return {"name": name, "title": "", "label": "code", "directional": False, "groups": [], "codes": []}


def _changes(ws: Workspace, old: dict, new: dict, name: str) -> list[dict]:
    out = []
    a = {c["uid"]: c for c in old["codes"]}
    b = {c["uid"]: c for c in new["codes"]}
    for u, c in a.items():
        if u not in b:
            out.append({"what": f"Code {c['code']}", "before": c["description"], "after": "(not in the codebook)"})
            continue
        d = b[u]
        if c["code"] != d["code"]:
            out.append({"what": "Code name", "before": c["code"], "after": d["code"]})
        for key, words in (("description", "Definition"), ("include", "When to use it"),
                           ("exclude", "When not to use it")):
            if c[key] != d[key]:
                out.append({"what": f"{words} of {d['code']}", "before": c[key], "after": d[key]})
        if c["keywords"] != d["keywords"]:
            out.append({"what": f"Words {d['code']} is matched by", "before": "; ".join(c["keywords"]),
                        "after": "; ".join(d["keywords"])})
        if c["group"] != d["group"]:
            out.append({"what": f"Group of {d['code']}", "before": c["group"], "after": d["group"]})
        if [e["quote"] for e in c["examples"]] != [e["quote"] for e in d["examples"]]:
            out.append({"what": f"Examples of {d['code']}", "before": f"{len(c['examples'])}",
                        "after": f"{len(d['examples'])}"})
    for u, d in b.items():
        if u not in a:
            out.append({"what": f"Code {d['code']}", "before": "(not in the codebook)", "after": d["description"]})
    if old["title"] != new["title"]:
        out.append({"what": "Title", "before": old["title"], "after": new["title"]})
    if [u for u in a if u in b] != [u for u in b if u in a] and not out:
        out.append({"what": "Order of the codes", "before": "", "after": "changed"})
    return out


def _gone_as_then(ws: Workspace, name: str, gone: dict, in_version: dict[str, str], when: str) -> list[dict]:
    """Before a version is restored: a code that is no code in it, but was merged into another one than now, or removed and not merged
    (`gone`: its removed codes, `in_version`: its codes), comes back first, so that it can go as it had gone then; and one it had merged
    into a code that was merged on goes into that one. Returns what changed, as `_changes` does."""
    cur, meta = state_of(ws, name), frameworks.get(name, ws).meta or {}
    here = {c["uid"] for c in cur["codes"]}

    def into(entries: dict, u: str) -> str | None:
        v = entries.get(u)
        return v.get("merged_into_uid") or ("" if not v.get("merged_into") else None) if isinstance(v, dict) and v.get("code") else None

    now_gone = meta.get("removed") or {}
    then = {u: t for u in gone if u not in in_version and (t := into(gone, u)) is not None}
    other = {u for u, t in then.items() if u in here and t and t not in in_version or u not in here and into(now_gone, u) not in (None, t)}
    for u in list(other):
        while (u := then.get(u) or "") in then and u not in other:
            other.add(u)
    back = [u for u in other if u not in here and isinstance(now_gone.get(u), dict)]
    out = [{"what": f"Code {now_gone[u]['code']}", "before": f"merged into {now_gone[u]['merged_into']}" if into(now_gone, u) else "removed",
            "after": f"merged into {gone[u]['merged_into']}" if then[u] else "removed"} for u in back if into(now_gone, u) != then[u]]
    said = {"label": f"restoring the version of {when}", "restoring": when}
    try:
        if back:
            save(ws, name, {**cur, "codes": [*cur["codes"], *({
                **{k: now_gone[u].get(k) for k in ("code", "description", "group", "include", "exclude", "keywords")}, "uid": u,
                "examples": [{"quote": q} for q in now_gone[u].get("examples") or ()]} for u in back)]}, **said)
        for u in sorted(other, key=lambda u: _depth(then, u), reverse=True):   # (the innermost merges first)
            if then[u] and then[u] not in in_version:
                cur = state_of(ws, name)
                save(ws, name, {**cur, "codes": [c for c in cur["codes"] if c["uid"] != u]}, merges=[{"from": u, "into": then[u]}], **said)
    except ValueError:   # (its name is another code's by now: it stays as it went last)
        return []
    return out


def _depth(into: dict[str, str], u: str) -> int:
    """How many merges one after the other led a code to where it is."""
    seen = {u}
    while (u := into.get(u) or "") in into and u not in seen:
        seen.add(u)
    return len(seen)


def _restore(ws: Workspace, name: str, vid: str) -> dict:
    from . import researchlog

    meta, st = _load_version(ws, name, vid)
    when = history._when(meta.get("at") or "")
    try:
        locate(ws, name)
    except KeyError:  # the codebook was removed: its files come back as they were in that version
        p = _find_version(ws, name, vid)
        d = json.loads(p.read_text(encoding="utf-8"))
        if name in frameworks.available(ws):
            raise ValueError("Another codebook of that name is in use now.") from None
        # the codebook's folder: the one its history is in (a version may lie one folder down: `_version_files`)
        home_of = next(folder(ws, w) for w in ("project", "home")
                       if p.is_relative_to(_version_dir(folder(ws, w), name)))
        _write(home_of, name, d.get("csv") or "code,description\n", d.get("meta") or {})
        follow(ws, name)
        with ws.connect() as cx:
            researchlog.record(cx, "restored", f"Brought back the codebook {researchlog.quoted(st['title'], 80)} as it "
                                               f"was on {when}.", "codebook", name, st["title"],
                               data={"kind": "codebook", "version_id": vid})
        return {"restored": True, "changes": [{"what": "Codebook", "before": "(removed)", "after": st["title"]}]}
    cur = state_of(ws, name)
    vmeta = json.loads(_find_version(ws, name, vid).read_text(encoding="utf-8")).get("meta") or {}
    gone = vmeta.get("removed") or {}
    in_version = {c["uid"]: c["code"] for c in st["codes"]}
    changes = _changes(ws, cur, st, name)
    changes += _gone_as_then(ws, name, gone, in_version, when)
    if not changes:
        return {"restored": False, "changes": []}
    cur = state_of(ws, name)
    # a code the version had merged into another (one that is a code of its own now): merged again, labels and all
    by_name = {v: k for k, v in in_version.items()}
    merges = []
    for c in cur["codes"]:
        g = gone.get(c["uid"]) if isinstance(gone.get(c["uid"]), dict) else None
        if c["uid"] in in_version or not g or not g.get("merged_into"):
            continue
        into = g.get("merged_into_uid") if g.get("merged_into_uid") in in_version else by_name.get(g["merged_into"])
        if into:
            merges.append({"from": c["uid"], "into": into})
    res = save(ws, name, st, merges=merges, label=f"restoring the version of {when}", restoring=when,
               links=_links(vmeta))  # (the version's links too: a group renamed by hand since gets its link back)
    return {"restored": True, "changes": changes, "version_id": res["version_id"]}


history.KINDS["codebook"] = history.Kind(_title_of, _capture, _changes, lambda *a: None, stored="own",
                                         versions=_versions, load=_load_version, restore=_restore)


# ---------------------------------------------------------------------------------------------
# roles: a colleague's renames and merges, offered
# ---------------------------------------------------------------------------------------------
def _offer(ws: Workspace, name: str) -> tuple[dict | None, list[dict]]:
    """The waiting offer of codebook `name` and its events (in the codebook's order); (None, []) when none."""
    raw = ws.meta(f"codebook_offers:{name}")
    if not isinstance(raw, dict):
        return None, []
    fw = frameworks.available(ws).get(name)
    ids = set(raw.get("events") or [])
    return raw, [e for e in _events((fw.meta if fw else None) or {}) if e["id"] in ids]


def _on_the_way(events: list[dict], first: set[str]) -> list[dict]:
    """The changes of `events` that labels go through which wait before the changes `first`."""
    codes, out = set(), []
    for e in events:
        if e["id"] in first or e.get("uid") in codes:
            out.append(e)
            codes |= {e.get("uid")} - {None}
            if e["op"] == "merge" and e.get("into_uid"):
                codes.add(e["into_uid"])
    return out


def offers(ws: Workspace) -> list[dict]:
    """A colleague's renames and merges waiting before they move this person's own labels: {"name", "from", "events":
    [{"op", "from", "to"}], "labels": n}. The events are those the waiting labels would go through."""
    out = []
    for (key,) in ws.query("SELECT key FROM meta WHERE key LIKE 'codebook_offers:%' ORDER BY key"):
        name = key.split(":", 1)[1]
        raw, events = _offer(ws, name)
        if raw is None:
            continue
        about = raw.get("labels")
        n = _moves_any(ws._conn(), name, events) if about is None else sum(
            bool(ws.scalar("SELECT 1 FROM labels WHERE label_id=?", (x,))) for x in about)
        says, first = [], {}   # (a name of one's own between the two steps of a swap is not said: `save`)
        for e in events if about is None else _on_the_way(events, set(about.values())):
            src, dst = str(e.get("from") or ""), str(e.get("to") or "")
            src = first.pop(src, src)
            if dst.startswith("~"):
                first[dst] = src
            else:
                says.append({"op": e["op"], "from": src, "to": dst})
        out.append({"name": name, "from": raw.get("from"), "at": raw.get("at"), "events": says, "labels": n})
    return out


def answer_offer(ws: Workspace, name: str, follow: bool) -> dict:
    """Follow the waiting events of codebook `name` on this person's own labels (*Follow*), or keep the labels as
    they are (*Keep mine*: the events count as followed; labels of a code that is gone wait under *Removed codes*).
    Following goes on through every change made since the offered ones, to the name the code has now.
    Returns {"name", "followed", "moved"}."""
    from . import researchlog

    raw, events = _offer(ws, name)
    if raw is None:
        raise KeyError(name)
    moved = 0
    title = _title_of(ws, name)
    carried: list[dict] = []
    with ws.connect() as cx:
        if follow:
            fw = frameworks.available(ws).get(name)
            meta = (fw.meta if fw else None) or {}
            offered = {e["id"] for e in events}
            done = set(ws.meta(f"codebook_followed:{name}") or []) - offered
            ok = _without_undone(checked_events(_events(meta))[0], done)
            names, about = owners(name, fw.codes if fw else (), meta), raw.get("labels")
            of = {e["id"]: e for e in _events(meta) if e.get("uid")}
            went: dict[str, str] = {}
            if about and all(of.get(e) for e in about.values()):
                moved = _go_there(cx, name, {x: of[e] for x, e in about.items()}, meta, carried=carried, went=went)
            ok, begins, _since = _led_here(ok, meta, None if went else about)
            # (labels standing under a name no other code has go along too: a new reading of a document gives them other ids.
            # An offer made by an earlier version does not say which labels it is about: the times do)
            moved += _go(cx, name, ok, offered, names, moving=False, by_time=about is None, starts=None if went else begins,
                         leave=went, carried=carried)
            _checks_follow(cx, name, ok, offered, names, False, None)
        cx.execute("DELETE FROM meta WHERE key=?", (f"codebook_offers:{name}",))
        who = (cx.execute("SELECT name FROM people WHERE person_id=?", (raw.get("from"),)).fetchone() or [None])[0]
        researchlog.record(cx, "codebook-changed",
                           (f"Followed {who or 'a colleague'}'s renames and merges of the codebook "
                            f"{researchlog.quoted(title, 80)}: {moved} label{'s' if moved != 1 else ''} "
                            "moved" + "".join(f"; {w}" for w in _carried_words(carried)) + "." if follow else
                            f"Kept the labels as they were after {who or 'a colleague'}'s renames and merges of the "
                            f"codebook {researchlog.quoted(title, 80)}."), "codebook", name, title)
    return {"name": name, "followed": follow, "moved": moved}
