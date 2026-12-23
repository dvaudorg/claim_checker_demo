"""Your record of the work (0.16): the endpoints of Handler for the research log (F4), notes and highlights (F2),
earlier versions to compare and restore (F5), and your own codebooks (K1).

`Handler` takes this class as a base, so the names in ROUTES resolve on it."""
from __future__ import annotations

import re

from .api_common import ApiError, XLSX, _body_text, _bool, _disposition, _int, _str, _xlsx_with_provenance
from .. import codebooks, history, mixed, notes, researchlog


def _project_title(ws) -> str:
    return ws.root.name


def _colleagues(body: dict) -> bool | None:
    """Whether a note or an entry removed goes from the colleagues' copies too; None when the request does not say."""
    got = body.get("colleagues")
    if got is not None and not isinstance(got, bool):
        raise ApiError(400, "colleagues must be true or false.")
    return got


class RecordApi:
    # -- the research log ------------------------------------------------------------------------
    def get_log(self, name, q):
        ws = self.app.ws(name)
        return researchlog.entries(ws, _str(q, "group"), _str(q, "q"), _str(q, "subject_kind"), _str(q, "subject_id"),
                                   _int(q, "offset", 0, 0, 10 ** 7), _int(q, "limit", 200, 1, 2000))

    def get_ai_log(self, name, q):
        """I7 stage 3: the AI log (ailog.py), filtered by person ("me", a person id, "unknown") and provider."""
        from .. import ailog

        return ailog.entries(self.app.ws(name), _str(q, "person"), _str(q, "provider"),
                             _int(q, "offset", 0, 0, 10 ** 7), _int(q, "limit", 200, 1, 2000))

    def post_log(self, name, q):
        body = self._body()
        # hunt phase 1: what the entry is about is text (a list here reached the database and came back as a 500)
        return {"entry": researchlog.add(self.app.ws(name), str(body.get("text") or ""),
                                         _body_text(body, "subject_kind"), _body_text(body, "subject_id"),
                                         _body_text(body, "title"))}

    def put_log(self, name, entry_id, q):
        body = self._body()
        text = body.get("text")
        why = body.get("why")
        return {"entry": researchlog.update(self.app.ws(name), entry_id, None if text is None else str(text),
                                            None if why is None else str(why))}

    def delete_log(self, name, entry_id, q):
        researchlog.remove(self.app.ws(name), entry_id, _colleagues(self._body()))
        return {"deleted": entry_id}

    def get_log_export(self, name, fmt, q):
        ws = self.app.ws(name)
        base = f"research-log-{_safe(ws.root.name)}"
        if fmt == "md":
            body = researchlog.markdown(ws, _project_title(ws)).encode("utf-8")
            self._send(200, body, "text/markdown; charset=utf-8", {"Content-Disposition": _disposition(base + ".md")})
        else:
            body = _xlsx_with_provenance(ws, [("Research log", researchlog.table(ws))], task_ids=[])
            self._send(200, body, XLSX, {"Content-Disposition": _disposition(base + ".xlsx")})

    # -- notes and highlights -------------------------------------------------------------------
    def get_notes(self, name, q):
        return notes.search(self.app.ws(name), _str(q, "q"), _str(q, "doc"), _str(q, "colour"), _bool(q, "mine"),
                            _int(q, "offset", 0, 0, 10 ** 7), _int(q, "limit", 200, 1, 5000))

    def get_document_notes(self, name, doc_id, q):
        ws = self.app.ws(name)
        if not ws.scalar("SELECT 1 FROM documents WHERE doc_id=?", (doc_id,)):
            raise ApiError(404, "No such document.")
        return {"notes": notes.for_document(ws, doc_id), "colours": list(notes.COLOURS)}

    def post_note(self, name, q):
        body = self._body()
        try:
            start, end = int(body.get("start")), int(body.get("end"))
        except (TypeError, ValueError):
            raise ApiError(400, "Select the words to note in the text.") from None
        return {"note": notes.add(self.app.ws(name), str(body.get("doc_id") or ""), start, end,
                                  body.get("quote") if isinstance(body.get("quote"), str) else None,
                                  str(body.get("text") or ""), str(body.get("colour") or "yellow"))}

    def put_note_item(self, name, note_id, q):
        body = self._body()
        text, colour = body.get("text"), body.get("colour")
        return {"note": notes.update(self.app.ws(name), note_id, None if text is None else str(text),
                                     None if colour is None else str(colour))}

    def delete_note_item(self, name, note_id, q):
        notes.remove(self.app.ws(name), note_id, _colleagues(self._body()))
        return {"deleted": note_id}

    def post_note_evidence(self, name, note_id, q):
        body = self._body()
        return notes.use_as_evidence(self.app.ws(name), note_id, str(body.get("claim_id") or ""),
                                     str(body.get("verdict") or ""), body.get("comment") or None)

    def get_notes_export(self, name, fmt, q):
        ws = self.app.ws(name)
        base = f"notes-{_safe(ws.root.name)}"
        if fmt == "md":
            body = notes.markdown(ws, _project_title(ws)).encode("utf-8")
            self._send(200, body, "text/markdown; charset=utf-8", {"Content-Disposition": _disposition(base + ".md")})
        else:
            body = _xlsx_with_provenance(ws, [("Notes", notes.table(ws))], task_ids=[])
            self._send(200, body, XLSX, {"Content-Disposition": _disposition(base + ".xlsx")})

    # -- earlier versions -----------------------------------------------------------------------
    def get_versions(self, name, kind, key, q):
        ws = self.app.ws(name)
        if kind == "codebook":
            codebooks.follow(ws, key)
        return history.versions(ws, kind, key)

    def get_version(self, name, kind, key, version_id, q):
        return history.compare(self.app.ws(name), kind, key, version_id)

    def post_restore(self, name, kind, key, version_id, q):
        self._body()
        return history.restore(self.app.ws(name), kind, key, version_id)

    # -- codebooks ------------------------------------------------------------------------------
    def get_codebooks(self, name, q):
        from .. import teamcodebooks

        ws = self.app.ws(name)
        out = codebooks.list_all(ws)
        try:  # team codebooks: this person's private codebooks while the team's setting shares new ones
            out["team"] = teamcodebooks.codebooks_line(ws)
        except Exception:  # noqa: BLE001 - the list stands without the line
            out["team"] = None
        return out

    def post_codebook(self, name, q):
        body = self._body()
        source = body.get("source") if isinstance(body.get("source"), dict) else {}
        return {"codebook": codebooks.create(self.app.ws(name), str(body.get("name") or ""),
                                             str(body.get("title") or ""), str(body.get("where") or "project"),
                                             str(body.get("start") or "fresh"), source,
                                             str(body.get("label") or "code"))}

    def get_codebook_sources(self, name, q):
        return {"runs": codebooks.theme_sources(self.app.ws(name), _bool(q, "all"))}

    def post_codebook_example(self, name, q):
        body = self._body()
        got = codebooks.find_example(self.app.ws(name), str(body.get("quote") or ""), _body_text(body, "doc_id"))
        if not got:
            raise ApiError(400, "These words are not in this project's documents. Copy an example from a document, "
                                "word for word (at least a few words).")
        return {"example": got}

    def get_codebook(self, name, cb, q):
        return {"codebook": codebooks.load(self.app.ws(name), cb)}

    def get_codebook_mixed(self, name, cb, q):
        """The labels of the codebook that people chose differently, over all documents (mixed.py `listing`)."""
        ws = self.app.ws(name)
        codebooks.follow(ws, cb)
        return mixed.listing(ws, cb)

    def put_codebook(self, name, cb, q):
        body = self._body()
        state = body.get("codebook")
        if not isinstance(state, dict):
            raise ApiError(400, "Send the codebook as {\"codebook\": {...}}.")
        merges = body.get("merges") if isinstance(body.get("merges"), list) else []
        return codebooks.save(self.app.ws(name), cb, state, merges, str(body.get("why") or "") or None)

    # -- K1 (the optional AI part): a code's definition drafted from its examples ------------------------------------
    def _define_body(self) -> tuple[str, str, list]:
        """The code's name, its group's name and its examples: each a quote, or {"quote", "doc_id", "start",
        "project"} with the place it was saved at (codedefine reads it there first)."""
        body = self._body()
        exs = body.get("examples") if isinstance(body.get("examples"), list) else []
        out = []
        for e in exs:
            e = e if isinstance(e, dict) else {"quote": e}
            if isinstance(e.get("quote"), str) and e["quote"].strip():
                out.append({k: e[k] for k in ("quote", "doc_id", "start", "project") if k in e})
        return str(body.get("code") or "").strip(), str(body.get("group") or "").strip(), out

    def post_codebook_define_offer(self, name, cb, q):
        """{"offered", "why", "reader", "passages", "left_line"}: whether the AI may draft this code's definition from
        its examples (sent as {"examples": [quotes]}), and who would read their passages (codedefine.offer)."""
        from .. import codedefine

        _code, _group, quotes = self._define_body()
        return codedefine.offer(self.app.ws(name), quotes, self.app.settings())

    def post_codebook_define(self, name, cb, q):
        """{"job"}: the AI drafts a code's definition, when to use it and when not from the passages that hold its
        examples ({"code", "group", "examples"}), as a job that waits its turn like every AI job; its result holds
        the draft, offered beside the fields (codedefine.draft)."""
        from .. import codedefine

        ws = self.app.ws(name)
        try:  # a codebook that is not there: nothing is drafted and nothing written to the research log
            title = codebooks.frameworks.get(cb, ws).title or cb
        except ValueError as e:
            raise ApiError(404, f"There is no codebook called {cb!r} in this project.") from e
        code, group, quotes = self._define_body()
        if not code:
            raise ApiError(400, "Give the code a name first.")
        settings = self.app.settings()
        offer = codedefine.offer(ws, quotes, settings)
        if not offer["offered"]:
            raise ApiError(400, offer["why"])
        job = self.app.start_queued_job(
            "code-define", f"The AI drafts a definition of “{code[:40]}”", name,
            lambda job, be, model, prog: codedefine.draft(ws, cb, code, group, quotes, be, model, prog,
                                                          job.cancel.is_set, settings=settings, title=title),
            withdraw=())   # several drafts may wait at once: Stop takes back only this job's task (codedefine.draft)
        job.scope = f"{cb}/{code}"
        return {"job": job.view()}

    def post_codebook_clash(self, name, cb, uid, q):
        """0.18: keep your version of a code you and a colleague both changed, or theirs (sync/codebook_merge.py)."""
        body = self._body()
        return {"codebook": codebooks.settle_clash(self.app.ws(name), cb, uid, str(body.get("keep") or ""),
                                                   str(body.get("why") or "") or None)}

    def delete_codebook(self, name, cb, q):
        why = _str(q, "why") or self._body().get("why")
        codebooks.remove(self.app.ws(name), cb, str(why or "") or None)
        return {"deleted": cb}

    def post_codebook_move(self, name, cb, q):
        return {"codebook": codebooks.move(self.app.ws(name), cb, str(self._body().get("to") or ""))}

    def post_codebook_copy_here(self, name, cb, q):
        self._body()
        return {"codebook": codebooks.copy_here(self.app.ws(name), cb)}

    def post_codebook_try(self, name, cb, q):
        body = self._body()
        ws = self.app.ws(name)
        state = body.get("codebook") if isinstance(body.get("codebook"), dict) else codebooks.state_of(ws, cb)

        def run(job):
            job.progress = {"done": 0, "total": 0}
            return codebooks.try_codes(ws, state, progress=lambda d, n: job.progress.update(done=d, total=n))

        job = self.app.jobs.start("codebook-try", f"Trying the codebook ({cb})", name, run, uses_model=False)
        job.scope = cb
        return {"job": job.view()}

    def post_codebook_relabel(self, name, cb, q):
        body = self._body()
        ws = self.app.ws(name)
        code = str(body.get("code") or "")
        pids = codebooks.relabel_passages(ws, cb, code)
        if not pids:
            raise ApiError(409, "No passage of this code was labelled with its earlier wording.")
        return {"passages": len(pids),
                "job": self.app.start_labels(name, {"framework": cb, "passage_ids": pids}).view()}

    def get_codebook_csv(self, name, cb, q):
        fname, body = codebooks.csv_of(self.app.ws(name), cb)
        self._send(200, body, "text/csv; charset=utf-8", {"Content-Disposition": _disposition(fname)})


    def get_codebook_qdc(self, name, cb, q):
        """0.18.7 (G5): a codebook as a REFI-QDA codebook (.qdc) for NVivo, ATLAS.ti and MAXQDA (qdpx.py)."""
        from .. import qdpx

        try:
            body = qdpx.codebook_xml(self.app.ws(name), cb)
        except ValueError as e:
            raise ApiError(404, str(e)) from e
        self._send(200, body, "application/xml; charset=utf-8", {"Content-Disposition": _disposition(f"{cb}.qdc")})


def _safe(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", s).strip("-")[:60] or "project"

