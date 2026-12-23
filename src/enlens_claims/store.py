"""Workspace on disk: a folder with config.json and one SQLite database."""
from __future__ import annotations

import datetime as _dt
import json
import os
import sqlite3
import threading
import time
import weakref
from collections import deque
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

# 0.17.2: the glossary's places. A passage id names its document (`passage_range`), so a document's places are a range
# of passage ids and `doc_id` stays empty. It is kept, with the table's name and the order of its columns, for an
# ENLENS before 0.17.2 that opens this file: it makes its indexes on `doc_id` (store.INDEXES of then) and writes its
# glossary here, and it never sends this table to a colleague nor reads it as the project's rows (its sync.LOCAL_ONLY).
PLACES_TABLE = ("CREATE TABLE IF NOT EXISTS term_mentions(term_id TEXT NOT NULL, passage_id TEXT NOT NULL, doc_id TEXT, "
                "start INT NOT NULL, end INT NOT NULL, PRIMARY KEY(term_id, passage_id, start, end)) WITHOUT ROWID;")

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);

CREATE TABLE IF NOT EXISTS hypotheses(
  hyp_id TEXT PRIMARY KEY, text TEXT, framework TEXT, code TEXT, options_json TEXT, decomposed INT DEFAULT 0,
  rationale TEXT, model TEXT, created_at TEXT, batch_id TEXT, note TEXT, parts_json TEXT);
CREATE TABLE IF NOT EXISTS user_claims(
  claim_id TEXT PRIMARY KEY, text TEXT, target TEXT, terms_json TEXT, rationale TEXT, options_json TEXT,
  model TEXT, created_at TEXT, hyp_id TEXT, part INT DEFAULT 0, role TEXT, framework TEXT);

CREATE TABLE IF NOT EXISTS documents(
  doc_id TEXT PRIMARY KEY, path TEXT, sha1 TEXT UNIQUE, title TEXT, doi TEXT, kind TEXT,
  n_pages INT, n_chars INT, text TEXT, added_at TEXT, declared_ref TEXT);
CREATE TABLE IF NOT EXISTS pages(doc_id TEXT, page INT, start INT, end INT, PRIMARY KEY(doc_id, page));
CREATE TABLE IF NOT EXISTS paragraphs(doc_id TEXT, n INT, start INT, PRIMARY KEY(doc_id, n));
CREATE TABLE IF NOT EXISTS headings(doc_id TEXT, start INT, end INT, text TEXT, PRIMARY KEY(doc_id, start));
CREATE TABLE IF NOT EXISTS passages(
  passage_id TEXT PRIMARY KEY, doc_id TEXT, seq INT, page INT, start INT, end INT, text TEXT,
  section TEXT, screen_score REAL DEFAULT 0, screened INT DEFAULT 0);
CREATE INDEX IF NOT EXISTS ix_passages_doc ON passages(doc_id, seq);
CREATE TABLE IF NOT EXISTS embeddings(model TEXT, passage_id TEXT, vec BLOB, PRIMARY KEY(model, passage_id));

CREATE TABLE IF NOT EXISTS vca_targets(
  target TEXT PRIMARY KEY, goal INT, description TEXT,
  production TEXT, transportation TEXT, end_use TEXT,
  horizon TEXT, interdependence TEXT, justification TEXT, references_text TEXT);
CREATE TABLE IF NOT EXISTS vca_refs(ref_key TEXT PRIMARY KEY, reference TEXT, doi TEXT, kind TEXT, targets_json TEXT,
  alias_of TEXT, note TEXT);
CREATE TABLE IF NOT EXISTS doc_refs(doc_id TEXT, ref_key TEXT, method TEXT, score REAL, PRIMARY KEY(doc_id, ref_key));

CREATE TABLE IF NOT EXISTS tasks(
  task_id TEXT PRIMARY KEY, kind TEXT, model TEXT, prompt_version TEXT, payload_json TEXT,
  status TEXT, attempts INT DEFAULT 0, created_at TEXT);
CREATE TABLE IF NOT EXISTS results(
  task_id TEXT, attempt INT, kind TEXT, model TEXT, prompt_version TEXT, raw_json TEXT,
  valid INT, errors_json TEXT, received_at TEXT, PRIMARY KEY(task_id, attempt));

CREATE TABLE IF NOT EXISTS claims(
  claim_id TEXT PRIMARY KEY, task_id TEXT, doc_id TEXT, passage_id TEXT, claim TEXT, activity TEXT,
  segment TEXT, place_text TEXT, countries_json TEXT, scale TEXT, side TEXT, horizon TEXT,
  condition TEXT, policy_lever TEXT, confidence REAL, model TEXT, prompt_version TEXT, status TEXT,
  status_reason TEXT);
CREATE TABLE IF NOT EXISTS claim_targets(
  claim_id TEXT, target TEXT, direction TEXT, influence TEXT, PRIMARY KEY(claim_id, target));
CREATE TABLE IF NOT EXISTS evidence(
  claim_id TEXT, field TEXT, quote TEXT, doc_id TEXT, start INT, end INT, page INT, match TEXT);
CREATE TABLE IF NOT EXISTS interactions(
  inter_id TEXT PRIMARY KEY, claim_id TEXT, doc_id TEXT, from_target TEXT, to_target TEXT,
  score INT, quote TEXT, start INT, end INT, page INT, kind TEXT);

CREATE TABLE IF NOT EXISTS vca_claims(
  vca_claim_id TEXT PRIMARY KEY, target TEXT, seq INT, text TEXT, quote TEXT, segment TEXT,
  direction TEXT, place TEXT, horizon TEXT, condition TEXT, model TEXT, prompt_version TEXT);
CREATE TABLE IF NOT EXISTS verifications(
  ver_id TEXT PRIMARY KEY, subject_kind TEXT, subject_id TEXT, passage_id TEXT, doc_id TEXT,
  verdict TEXT, confidence REAL, quote TEXT, start INT, end INT, page INT, model TEXT, prompt_version TEXT);

CREATE TABLE IF NOT EXISTS second_opinions(
  subject_id TEXT, passage_id TEXT, model TEXT, verdict TEXT, confidence REAL, quote TEXT, start INT, end INT,
  scope_note TEXT, at TEXT, PRIMARY KEY(subject_id, passage_id, model));

CREATE TABLE IF NOT EXISTS reviews(
  review_id INTEGER PRIMARY KEY AUTOINCREMENT, item_kind TEXT, item_id TEXT, field TEXT,
  proposed TEXT, decision TEXT, corrected TEXT, reviewer TEXT, note TEXT, decided_at TEXT);

-- 0.7: codebook profiles (F2). One row per passage, code and source: the keyword-and-meaning pass ('keywords',
-- 'meaning' or 'both'), the model pass ('model') or a person ('person'). A person's verdict on a row is a review
-- (item_kind 'label').
CREATE TABLE IF NOT EXISTS labels(
  label_id TEXT PRIMARY KEY, passage_id TEXT, doc_id TEXT, framework TEXT, code TEXT, relevance TEXT, direction TEXT,
  confidence REAL, quote TEXT, start INT, end INT, page INT, source TEXT, model TEXT, prompt_version TEXT,
  reason TEXT, matched_json TEXT, score REAL, similarity REAL, task_id TEXT, created_at TEXT);
-- the vector of each code's text, per embedding model and framework (never mixed with passage vectors)
CREATE TABLE IF NOT EXISTS code_vectors(model TEXT, framework TEXT, code TEXT, text_hash TEXT, vec BLOB,
  PRIMARY KEY(model, framework, code));

-- 0.7: the term index (F3, F6): a glossary of the corpus, rebuilt when the documents change
CREATE TABLE IF NOT EXISTS terms(term_id TEXT PRIMARY KEY, label TEXT, stems TEXT, n_words INT, df INT, tf INT,
  passages INT, cvalue REAL);
-- every place a term occurs: its passage and the document offsets of its words. 0.17.2: WITHOUT ROWID (the rows are
-- their own key, kept once) with one index in passage order, where the table had a rowid, the document of each place
-- and three indexes (70 % of a project's file); see PLACES_TABLE.
{PLACES_TABLE}
-- concepts: terms joined by 'same' links (a person, the model, the abbreviation rule); links may name terms that
-- are not in the index any more (they come back when the term does)
CREATE TABLE IF NOT EXISTS concepts(concept_id TEXT PRIMARY KEY, label TEXT);
CREATE TABLE IF NOT EXISTS concept_terms(concept_id TEXT, term_id TEXT, source TEXT, PRIMARY KEY(concept_id, term_id));
CREATE TABLE IF NOT EXISTS concept_links(a TEXT, b TEXT, relation TEXT, source TEXT, confidence REAL, quote_a TEXT,
  quote_b TEXT, model TEXT, created_at TEXT, PRIMARY KEY(a, b, source));

-- 0.7: themes (F4)
CREATE TABLE IF NOT EXISTS theme_runs(run_id TEXT PRIMARY KEY, mode TEXT, k INT, seed INT, embed_model TEXT,
  chat_model TEXT, created_at TEXT, passages INT, run_key TEXT, settings_json TEXT, corpus_version INT);
CREATE TABLE IF NOT EXISTS themes(run_id TEXT, theme_id INT, name TEXT, description TEXT, terms_json TEXT, size INT,
  reps_json TEXT, name_source TEXT, quotes_json TEXT, model TEXT, PRIMARY KEY(run_id, theme_id));
CREATE TABLE IF NOT EXISTS theme_members(run_id TEXT, theme_id INT, passage_id TEXT, similarity REAL,
  PRIMARY KEY(run_id, passage_id));

-- 0.7: references within a document (F5): chains of mentions, each mention quote-checked and placed by offset
-- one row per mention as one window of passages reported it (`window`: task id # chain); chains are joined across
-- overlapping windows and numbered per document (`chain_id`)
CREATE TABLE IF NOT EXISTS mentions(doc_id TEXT, chain_id INT, start INT, end INT, text TEXT, is_named INT,
  source TEXT, model TEXT, passage_id TEXT, window TEXT, PRIMARY KEY(doc_id, start, end, window));

-- 0.7: what produced a run of model judgements (model, digest, prompt, seed, settings), to warn when it changes
CREATE TABLE IF NOT EXISTS runs(run_id TEXT PRIMARY KEY, kind TEXT, scope TEXT, model TEXT, digest TEXT,
  prompt_version TEXT, seed INT, settings_json TEXT, started_at TEXT, finished_at TEXT, tasks INT);

-- 0.8: batches of queued tasks handed out to a helper (Claude Code through the connector): who took them and when.
-- A claim not answered within queue.CLAIM_MINUTES lapses and its tasks return to the queue.
CREATE TABLE IF NOT EXISTS task_claims(claim_id TEXT PRIMARY KEY, kind TEXT, model TEXT, helper TEXT, route TEXT,
  taken_by TEXT, task_ids_json TEXT, claimed_at TEXT, expires_at TEXT, finished_at TEXT, stored INT DEFAULT 0,
  problems INT DEFAULT 0);

-- 0.11: every passage sent to a cloud model (Claude Code, the Claude API, a Claude chat through the connector), at the
-- moment it left: one row per passage per sending (and per passage shown before it as context)
CREATE TABLE IF NOT EXISTS ai_sent(passage_id TEXT, doc_id TEXT, route TEXT, task_id TEXT, sent_at TEXT, feature TEXT);
CREATE INDEX IF NOT EXISTS ix_ai_sent_doc ON ai_sent(doc_id, passage_id);

-- 0.13: the project's bibliography (a Zotero library or collection, or an exported file; see bibliography.py): its
-- works, and which document each work is. status: 'auto' (the same file or DOI), 'probable' (the title, an author or
-- the year on the first pages; a person confirms it), 'confirmed' or 'rejected' (a person's word, kept across matches)
CREATE TABLE IF NOT EXISTS bib_items(item_key TEXT PRIMARY KEY, item_type TEXT, title TEXT, creators_json TEXT,
  year TEXT, doi TEXT, url TEXT, container TEXT, isbn TEXT, link TEXT, files_json TEXT, seq INT);
CREATE TABLE IF NOT EXISTS bib_links(item_key TEXT, doc_id TEXT, status TEXT, method TEXT, score REAL,
  evidence_json TEXT, decided_at TEXT, PRIMARY KEY(item_key, doc_id));
CREATE INDEX IF NOT EXISTS ix_bib_links_doc ON bib_links(doc_id);

-- 0.14: shared projects (people.py, sync.py). The people whose work is in the project; each person's own judgement of
-- an excerpt (the one in force is copied to verifications.user_*, see people.refresh)
CREATE TABLE IF NOT EXISTS people(person_id TEXT PRIMARY KEY, name TEXT, seen_at TEXT);
CREATE TABLE IF NOT EXISTS judgements(claim_id TEXT, passage_id TEXT, person_id TEXT, verdict TEXT, note TEXT, at TEXT,
  quote TEXT, start INT, end INT, PRIMARY KEY(claim_id, passage_id, person_id));
-- every state of a check, a theme run or a codebook that was sent or brought in (its fingerprint): what tells a newer
-- version from one changed on both sides
CREATE TABLE IF NOT EXISTS sync_seen(kind TEXT, key TEXT, fp TEXT, PRIMARY KEY(kind, key, fp));
-- another version of a check, a set of themes or a codebook (a "sync clash"), kept beside the one of_key names
CREATE TABLE IF NOT EXISTS sync_copies(kind TEXT, key TEXT, of_key TEXT, person_id TEXT, at TEXT,
  PRIMARY KEY(kind, key));
-- what was removed from this copy (a document, a check, a theme run), so a colleague's work does not bring it back
CREATE TABLE IF NOT EXISTS sync_removed(kind TEXT, key TEXT, title TEXT, at TEXT, person_id TEXT, fp TEXT,
  PRIMARY KEY(kind, key));
-- each colleague's work brought in: who, when, and what it changed
CREATE TABLE IF NOT EXISTS sync_log(log_id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT, person_id TEXT,
  report_json TEXT);

-- 0.15 (reader 2, see reader.py): each document's blocks in reading order (a paragraph, a heading, a caption, a table,
-- a running head...), with what kind each is, whether features read it (included) and its box on the page in points
-- from the top left (NULL: read without boxes); a table's rows and cells; and a person's corrections (Restore, Leave
-- out), kept by the block's text so they hold when the document is read again
CREATE TABLE IF NOT EXISTS blocks(doc_id TEXT, n INT, page INT, start INT, end INT, kind TEXT, included INT,
  x0 REAL, y0 REAL, x1 REAL, y1 REAL, PRIMARY KEY(doc_id, n));
CREATE TABLE IF NOT EXISTS doc_tables(doc_id TEXT, n INT, block INT, page INT, start INT, end INT, caption TEXT,
  rows_json TEXT, PRIMARY KEY(doc_id, n));
CREATE TABLE IF NOT EXISTS block_choices(doc_id TEXT, fp TEXT, included INT, kind TEXT, person_id TEXT, at TEXT,
  PRIMARY KEY(doc_id, fp));

-- 0.16 (roadmap F4, researchlog.py): the research log, a dated record of what was decided: written by the app as it
-- happens (kind: what happened, subject: what about, title: its name then) and a person's own entries (kind 'entry');
-- `why` is a person's reason, `version_id` the state before the change (history.py)
CREATE TABLE IF NOT EXISTS research_log(entry_id TEXT PRIMARY KEY, at TEXT, person_id TEXT, kind TEXT,
  subject_kind TEXT, subject_id TEXT, title TEXT, text TEXT, why TEXT, version_id TEXT, data_json TEXT,
  edited_at TEXT, app_version TEXT);
CREATE INDEX IF NOT EXISTS ix_research_log_at ON research_log(at);
CREATE INDEX IF NOT EXISTS ix_research_log_subject ON research_log(subject_kind, subject_id);
-- 0.16 (F2, notes.py): a person's notes and highlights on exact words of a document (document offsets, the words as
-- `quote`, the note as `text`: empty for a highlight)
CREATE TABLE IF NOT EXISTS notes(note_id TEXT PRIMARY KEY, doc_id TEXT, start INT, end INT, quote TEXT, page INT,
  text TEXT, colour TEXT, person_id TEXT, created_at TEXT, edited_at TEXT);
CREATE INDEX IF NOT EXISTS ix_notes_doc ON notes(doc_id, start);
-- 0.16 (F5, history.py): the state of a set of themes or of a check before a person changed it, to compare and
-- restore (codebooks keep theirs beside their file)
CREATE TABLE IF NOT EXISTS versions(version_id TEXT PRIMARY KEY, kind TEXT, key TEXT, at TEXT, person_id TEXT,
  label TEXT, data_json TEXT);
CREATE INDEX IF NOT EXISTS ix_versions_key ON versions(kind, key, at);
-- 0.18 (L1, sharing.py): what is shared. One row per item (kind: check, themes, codebook, note, log, link; key: its id,
-- the same in every copy): private, shared or withdrawn, who made it (`owner`, NULL: not known, made before 0.18), who
-- set the state and when. No row: made in this copy by its person, and private
CREATE TABLE IF NOT EXISTS shares(kind TEXT, key TEXT, state TEXT, owner TEXT, by TEXT, at TEXT, title TEXT,
  PRIMARY KEY(kind, key));
-- 0.18 (the shared folder, sync/folder.py): this copy's own record of the folder, never exchanged. What it wrote there
-- (kind: an item's kind and key with its fingerprint; "doc": a document's stub; "reading", "file": a reading or an
-- original file there; "row": one of the project's rows; "head": the folder written to and the last bundle's number;
-- "words": a document whose words may be in what was written, taken out again if it is later kept out of the folder
-- (its fp: who may read it with AI and its checksum as last written, as JSON, so this holds once the document is
-- removed here);
-- "content": an item written whole, "<kind>/<key>", taken out again if it is later taken back; "keep": a colleague's
-- switch as last read; "seen": a colleague whose subfolder this copy has seen there (an owner whose subfolder was
-- never seen has not left); a "reading" or "file" seen in a colleague's subfolder has that colleague's id as its fp),
-- with the bundle that carried it; how far it has brought in each colleague's bundles; and what the folder says of each
-- document (the latest stub heard), so a check that read a document this copy does not hold is still compared by
-- content (sync.fingerprints._canon), and the document's file can be fetched once it arrives
CREATE TABLE IF NOT EXISTS sync_written(kind TEXT, key TEXT, fp TEXT, seq INT, at TEXT, PRIMARY KEY(kind, key));
CREATE TABLE IF NOT EXISTS sync_folder_read(person_id TEXT PRIMARY KEY, seq INT, at TEXT, epoch TEXT);
CREATE TABLE IF NOT EXISTS sync_folder_docs(doc_id TEXT PRIMARY KEY, text_fp TEXT, sha1 TEXT, title TEXT, reading TEXT,
  file TEXT, name TEXT, kept_out INT, person_id TEXT, at TEXT, ai_access TEXT, ai_by TEXT);
-- 0.18 (L2, ownership.py): one owner and several collaborators. `ownership`: who the owner is, as a chain of records
-- (seq 1: the maker or whoever first claimed it; then each hand-over or take-over, `after` the owner before it).
-- `proposals`: a collaborator's change to the documents (kind: add, remove, reread, blocks, loosen), written by
-- their copy. `decisions`: the owner's word on a proposal. `canon`: the documents as the owner accepted them, one row
-- per document and writer (state in/removed, its reading, who may read it with AI, which blocks are left out), each
-- part with the number (`*_n`) of the owner's change that last set it. These four travel (their own merge rules).
-- `canon_seen`: this copy's own record of how far it has followed `canon`, never merged.
-- Roles (DESIGN-roles §3): `roles`, the Owner's word on who is a Co-owner (`grant`: the id of one grant of 'co'), which
-- travels; `decisions` and `canon` are written by Co-owners too (`grant`: the grant a row was written under, NULL: as
-- the Owner), each part of `canon` with the event that made it (`*_n`, `*_by`) and the events its writer had followed
-- (`hist_json`, `ai_hist_json`; `hist_json["via"]`: the parts an accept wrote, with the value before), each answer
-- with the others it had seen (`knew_json`). `sig`: NULL for now, for signatures later; nothing reads it.
-- `ownership` is keyed by (seq, by, owner) (changed after review, C1): a record this copy holds is never replaced by a
-- file's; two records of one writer for one place live side by side, and the second is a question.
CREATE TABLE IF NOT EXISTS ownership(seq INT, owner TEXT, by TEXT, at TEXT, kind TEXT, after TEXT, why TEXT, sig TEXT,
  PRIMARY KEY(seq, by, owner));
CREATE TABLE IF NOT EXISTS roles(person TEXT, by TEXT, owner_seq INT, n INT, role TEXT, grant TEXT, same_as TEXT, at TEXT,
  sig TEXT, PRIMARY KEY(person, by));
CREATE TABLE IF NOT EXISTS proposals(id TEXT PRIMARY KEY, kind TEXT, doc TEXT, title TEXT, by TEXT, at TEXT,
  detail_json TEXT, taken_back_at TEXT);
CREATE TABLE IF NOT EXISTS decisions(proposal TEXT, by TEXT, owner_seq INT, verdict TEXT, reason TEXT, at TEXT,
  auto INT, n INT, grant TEXT, knew_json TEXT, sig TEXT, PRIMARY KEY(proposal, by));
CREATE TABLE IF NOT EXISTS canon(doc TEXT, by TEXT, owner_seq INT, n INT, state TEXT, state_n INT, sha1 TEXT, title TEXT,
  text_fp TEXT, reader INT, read_n INT, ai_access TEXT, ai_n INT, ai_hist_json TEXT, blocks_json TEXT, blocks_n INT,
  at TEXT, grant TEXT, state_by TEXT, read_by TEXT, ai_by TEXT, blocks_by TEXT, hist_json TEXT, sig TEXT,
  PRIMARY KEY(doc, by));
CREATE TABLE IF NOT EXISTS canon_seen(doc TEXT PRIMARY KEY, state_n INT, read_n INT, ai_n INT, ai_level TEXT,
  blocks_n INT, blocks_json TEXT, gone INT, came_from TEXT, read_tried INT, read_note TEXT, read_from TEXT,
  state_by TEXT, read_by TEXT, ai_by TEXT, blocks_by TEXT, blocks_base TEXT, ai_offer TEXT);
-- Roles (DESIGN-roles §3.2), this copy's own, never merged: the owner records this copy follows or refused, place by
-- place (`owner_pins`, state 'followed' | 'refused'); documents a colleague's word removed here, restorable for 30 days
-- from an archive in backups/removed/ (`removed_docs`, removed.py); rows of a third person that came in someone else's
-- file (`sync_via`); the state last taken from a colleague, and from whom (`sync_from`); rows a file brought under this
-- copy's own id and that were refused (`sync_refused`, state 'new' | 'answered' | 'dismissed')
CREATE TABLE IF NOT EXISTS owner_pins(seq INT, by TEXT, owner TEXT, state TEXT, at TEXT, PRIMARY KEY(seq, by, owner));
CREATE TABLE IF NOT EXISTS removed_docs(doc_id TEXT PRIMARY KEY, title TEXT, at TEXT, by TEXT, why TEXT, cause TEXT,
  archive TEXT, bytes INT);
CREATE TABLE IF NOT EXISTS sync_via(kind TEXT, key TEXT, author TEXT, via TEXT, at TEXT, PRIMARY KEY(kind, key));
CREATE TABLE IF NOT EXISTS sync_from(kind TEXT, key TEXT, fp TEXT, person TEXT, at TEXT, PRIMARY KEY(kind, key));
CREATE TABLE IF NOT EXISTS sync_refused(kind TEXT, key TEXT, what_json TEXT, via TEXT, n INT, at TEXT, state TEXT,
  PRIMARY KEY(kind, key));
-- 0.18.1 part A (documents, theory, concepts, team copies): new tables below this line
-- D2 (textrelations.py): the sentences a link found from the text was proposed from (source 'pattern'), each with its
-- document, page and document offsets; made again with the glossary
CREATE TABLE IF NOT EXISTS concept_link_sentences(a TEXT, b TEXT, passage_id TEXT, doc_id TEXT, page INT, start INT,
  end INT, quote TEXT, PRIMARY KEY(a, b, doc_id, start));
-- end of 0.18.1 part A
-- 0.18.1 part B (AI mix, checks, retractions): new tables below this line
-- H4 (tasks.py): an accepted answer kept by the question asked (the kind, its prompt version, the model and the prompt's
-- text, hashed in `key`), so the same text is not asked again under another task id; `hits` counts the tasks it
-- answered instead of a model
CREATE TABLE IF NOT EXISTS ai_cache(key TEXT PRIMARY KEY, kind TEXT, prompt_version TEXT, model TEXT, raw_json TEXT,
  at TEXT, hits INT DEFAULT 0);
-- B5 (retractions.py): what Crossref said about each DOI asked, and when; notices_json is a list of {type, doi, date,
-- source}, empty when nothing updates the work
CREATE TABLE IF NOT EXISTS retractions(doi TEXT PRIMARY KEY, checked_at TEXT, notices_json TEXT);
-- B5 by title (retractions.py): a work of the bibliography without a DOI, looked up by its title, first author and year:
-- the work Crossref has for it (doi NULL: looked up, no match); rejected_at/rejected_by: the researcher said it is
-- another work. The matched DOI's notices are in `retractions` as any DOI's
CREATE TABLE IF NOT EXISTS retraction_matches(item_key TEXT PRIMARY KEY, checked_at TEXT, doi TEXT, title TEXT,
  year TEXT, author TEXT, rejected_at TEXT, rejected_by TEXT);
-- I5 (benchmark.py): each finished comparison of the local model with Claude (kappa on a sample of one kind of
-- answered task), kept so a later sample can be set beside it. About this computer's local model: not for sync
CREATE TABLE IF NOT EXISTS agreement_runs(run_id TEXT PRIMARY KEY, at TEXT, kind TEXT, n INT, compared INT, failed INT,
  decisions INT, kappa REAL, agree REAL, local_model TEXT, claude_model TEXT, asked_local INT, asked_claude INT,
  app_version TEXT);
-- end of 0.18.1 part B
-- Team codebooks (teamcodebooks.py): the owner's settings about codebooks (shared at once; the project's default
-- codebook), one row per setting and writer, merged like `roles` (sync/owner_merge.py); a row counts when its writer
-- owned the place it names. `sig`: NULL for now, as in `roles`
CREATE TABLE IF NOT EXISTS team_settings(key TEXT, by TEXT, owner_seq INT, n INT, value_json TEXT, at TEXT, sig TEXT,
  PRIMARY KEY(key, by));
-- D1, the rest (groupnames.py): the names of the concept map's groups that are not made from their concepts (the
-- researcher's, the AI's drafts and the AI's names used), each with its group's concepts (term ids and labels) and the
-- filters and size it was given under; the quote an AI name rests on, apart, so that it goes with its document. D1, the
-- last part: both travel with a team, merged by their own rules (groupnames.merge); `person_id`, `changed_by` and
-- `history_json` (MIGRATIONS): who gave the name, who changed it last, and the versions that change replaced
CREATE TABLE IF NOT EXISTS concept_group_names(name_id TEXT PRIMARY KEY, name TEXT, source TEXT, model TEXT,
  concepts_json TEXT, labels_json TEXT, filters_json TEXT, n INT, created_at TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS concept_group_quotes(name_id TEXT PRIMARY KEY, doc_id TEXT, passage_id TEXT, page INT,
  start INT, end INT, quote TEXT);
-- hunt phase 2: two things this copy notes of the row numbers of its documents, in `meta`, not in tables of their own: an
-- older ENLENS takes a table it does not know for an add-on's and sends it to the shared folder, which stops its round
-- (tests/test_older_versions.py).
-- `doc_mark:<owner>` (DOC_MARK): the newest document when a check, a check's part or a reading of its new documents
-- began: owner `h:<hyp_id>`, `r:<hyp_id>` (a reading of the new documents) or a check task's id. The documents added in
-- the same second as the cutoff are told apart by arrival (`doc_added_after`).
-- `doc_rowid_high`: the highest row number a document of this copy ever had, so that row numbers only grow:
-- `documents` has no AUTOINCREMENT (it would need the table rebuilt), so a removed newest document gave its number to the
-- next one, which a mark then took for an old document. The trigger moves a new row whose number is not above the highest
-- up to highest + 1, whatever inserts it. Seeded from the documents there are (a project made before)
INSERT INTO meta(key, value) SELECT 'doc_rowid_high', MAX(rowid) FROM documents
  WHERE NOT EXISTS (SELECT 1 FROM meta WHERE key = 'doc_rowid_high') HAVING COUNT(*) > 0;
CREATE TRIGGER IF NOT EXISTS doc_rowid_never_back AFTER INSERT ON documents BEGIN
  INSERT INTO meta(key, value) SELECT 'doc_rowid_high', 0
    WHERE NOT EXISTS (SELECT 1 FROM meta WHERE key = 'doc_rowid_high');
  UPDATE meta SET value = MAX(CAST(value AS INT), (SELECT COALESCE(MAX(rowid), 0) FROM documents
    WHERE rowid <> NEW.rowid)) WHERE key = 'doc_rowid_high';
  UPDATE documents SET rowid = (SELECT CAST(value AS INT) + 1 FROM meta WHERE key = 'doc_rowid_high')
    WHERE rowid = NEW.rowid AND NEW.rowid <= (SELECT CAST(value AS INT) FROM meta WHERE key = 'doc_rowid_high');
  UPDATE meta SET value = MAX(CAST(value AS INT), (SELECT COALESCE(MAX(rowid), 0) FROM documents))
    WHERE key = 'doc_rowid_high';
END;
"""
SCHEMA = SCHEMA.replace("{PLACES_TABLE}", PLACES_TABLE)

# Indexes on columns that older workspaces gain only through MIGRATIONS, so they are created afterwards.
# 0.11.1: the label lookups per passage (`WHERE framework=? AND passage_id=?`) and per task were planned over the
# framework index alone (a project has no statistics), hundreds of times slower on a large project; the index on
# (passage_id, framework) answers them directly, and the old single-column one is dropped.
# The task queue asks every few seconds what waits and what a claim holds: ix_tasks_waiting holds only the tasks that
# wait (its WHERE is taskqueue.WAITING word for word: SQLite uses a partial index only for a query that repeats its
# condition), ix_tasks_claimed only the tasks a claim holds. Both stay small however many tasks were answered.
# ix_results_route: taskqueue._last_answer (every queue status poll) asks for the newest answer of a route, which
# otherwise reads the text of every answer ever given (about 0.1 s for 200,000 answers).
INDEXES = """
CREATE INDEX IF NOT EXISTS ix_ver_subject ON verifications(subject_kind, subject_id);
CREATE INDEX IF NOT EXISTS ix_ver_passage ON verifications(passage_id);
CREATE INDEX IF NOT EXISTS ix_tasks_kind_status ON tasks(kind, status);
CREATE INDEX IF NOT EXISTS ix_claims_task ON claims(task_id);
CREATE INDEX IF NOT EXISTS ix_claims_doc ON claims(doc_id);
CREATE INDEX IF NOT EXISTS ix_evidence_claim ON evidence(claim_id);
CREATE INDEX IF NOT EXISTS ix_interactions_claim ON interactions(claim_id);
CREATE INDEX IF NOT EXISTS ix_user_claims_hyp ON user_claims(hyp_id, part);
CREATE INDEX IF NOT EXISTS ix_hypotheses_created ON hypotheses(created_at);
CREATE INDEX IF NOT EXISTS ix_second_subject ON second_opinions(subject_id);
DROP INDEX IF EXISTS ix_labels_passage;
CREATE INDEX IF NOT EXISTS ix_labels_passage_fw ON labels(passage_id, framework);
CREATE INDEX IF NOT EXISTS ix_labels_task ON labels(task_id);
CREATE INDEX IF NOT EXISTS ix_labels_doc ON labels(framework, doc_id);
CREATE INDEX IF NOT EXISTS ix_labels_code ON labels(framework, code);
DROP INDEX IF EXISTS ix_term_mentions_term;
DROP INDEX IF EXISTS ix_term_mentions_passage;
DROP INDEX IF EXISTS ix_term_mentions_doc;
CREATE INDEX IF NOT EXISTS ix_term_mentions_at ON term_mentions(passage_id, start, end, term_id);
CREATE INDEX IF NOT EXISTS ix_concept_terms_term ON concept_terms(term_id);
CREATE INDEX IF NOT EXISTS ix_theme_members_theme ON theme_members(run_id, theme_id);
CREATE INDEX IF NOT EXISTS ix_mentions_chain ON mentions(doc_id, chain_id);
CREATE INDEX IF NOT EXISTS ix_reviews_item ON reviews(item_kind, item_id);
CREATE INDEX IF NOT EXISTS ix_tasks_queued ON tasks(queued, kind, status);
CREATE INDEX IF NOT EXISTS ix_tasks_waiting ON tasks(kind, queued_at) WHERE COALESCE(queued, 0)=1 AND
  COALESCE(access, 'cloud')='cloud' AND (status IN ('pending', 'retry') OR (status='done' AND again=1));
CREATE INDEX IF NOT EXISTS ix_tasks_claimed ON tasks(claimed_by) WHERE claimed_by IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_results_route ON results(route, received_at);
-- 0.18.1 part A: new indexes below this line
-- end of 0.18.1 part A
-- 0.18.1 part B: new indexes below this line
-- end of 0.18.1 part B
"""

DEFAULT_CONFIG: dict[str, Any] = {
    "models": {
        "screen": "heuristic",
        "split": "claude-fable-5-1",
        "extract": "claude-opus-5-5",
        "verify": "claude-opus-5-5",
    },
    "thresholds": {
        "screen_min_score": 2.0,
        "accept_confidence": 0.8,
        "support_confidence": 0.6,
        "verify_top_k": 6,
    },
    "passages": {"max_chars": 1100, "min_chars": 200},
}


MIGRATIONS = [("documents", "declared_ref", "TEXT"), ("vca_refs", "alias_of", "TEXT"), ("vca_refs", "note", "TEXT"),
              ("user_claims", "hyp_id", "TEXT"), ("user_claims", "part", "INT DEFAULT 0"), ("user_claims", "role", "TEXT"),
              ("user_claims", "framework", "TEXT"), ("hypotheses", "parts_json", "TEXT"),
              # a person's own judgement of an excerpt, which overrides the AI's (see claimcheck.set_judgement)
              ("verifications", "user_verdict", "TEXT"), ("verifications", "user_note", "TEXT"),
              ("verifications", "user_at", "TEXT"),
              # the sentence a person points to for their judgement (document offsets), shown instead of the AI's quote
              ("verifications", "user_quote", "TEXT"), ("verifications", "user_start", "INT"),
              ("verifications", "user_end", "INT"),
              # 0.6: the page of a paragraph (NULL for documents without pages), and scanned PDF pages
              ("paragraphs", "page", "INT"), ("documents", "ocr_pages", "INT"), ("documents", "scanned_pages", "INT"),
              # 0.6: the AI's note that an excerpt is about another group (check-v3), and its earlier judgements
              # of an excerpt it was asked to read again (a JSON list, oldest first)
              ("verifications", "scope_note", "TEXT"), ("verifications", "ai_history_json", "TEXT"),
              # 0.6: when the documents added after a check were last read for it ("Read the new documents")
              ("hypotheses", "docs_checked_at", "TEXT"),
              # 0.6: the latest time the AI read an excerpt again: the person's hint and the AI's reason (JSON)
              ("verifications", "reread_json", "TEXT"),
              # 0.7 (check-v4): the named form a quote refers to ("it" = "the planned plant"), quoted from the
              # excerpt or from the passage before it (refers_where: 'excerpt' | 'before'); document offsets
              ("verifications", "refers_to", "TEXT"), ("verifications", "refers_start", "INT"),
              ("verifications", "refers_end", "INT"), ("verifications", "refers_where", "TEXT"),
              # 0.7: exactly what produced an answer: the model's digest (or file name), the seed and the settings
              ("results", "digest", "TEXT"), ("results", "seed", "INT"), ("results", "settings_json", "TEXT"),
              # 0.8 (G1): a task handed to the queue for an AI outside this program (Claude Code), when, and the claim
              # that holds it now (a batch handed out: who took it and when; it lapses after queue.CLAIM_MINUTES)
              ("tasks", "queued", "INT DEFAULT 0"), ("tasks", "queued_at", "TEXT"), ("tasks", "claimed_by", "TEXT"),
              ("tasks", "claimed_at", "TEXT"),
              # 0.8 (G3): 1 once the task went up to the next model (it does so once at most), and a model the task
              # must keep (an acceptance run per model): routing then leaves it alone
              ("tasks", "step", "INT DEFAULT 0"), ("tasks", "forced_model", "TEXT"),
              # 0.8 (G3): an answered task waiting to be read again by the stronger model (its answer counts meanwhile)
              ("tasks", "again", "INT DEFAULT 0"),
              # 0.8.1: the role a task is routed as when it is not its kind: "audit" for a second-model audit of the
              # SDG pack's answers (audit-vca, verify-claims), routed like a second opinion (NULL: its kind)
              ("tasks", "role", "TEXT"),
              # 0.8 (G5): how an answer was produced: the route (Claude Code, the Claude API, a local server, the file
              # queue), the helper agent, whether it came from the stronger model, and when its batch was claimed
              ("results", "route", "TEXT"), ("results", "helper", "TEXT"), ("results", "step", "INT DEFAULT 0"),
              ("results", "claimed_at", "TEXT"),
              # 0.8 (G1): a check by queue: where each hypothesis and each part stand (NULL: an ordinary check)
              ("hypotheses", "queue", "TEXT"), ("user_claims", "stage", "TEXT"),
              # 0.11: who may read a document with AI ('cloud', 'local', 'none'; NULL: the project's default), why
              # (a person's note, it changes nothing), and an optional cap on the share Claude may read (percent)
              ("documents", "ai_access", "TEXT"), ("documents", "ai_note", "TEXT"), ("documents", "ai_budget", "REAL"),
              # 0.11: the most restricted setting of the documents a task's text comes from (see access.py)
              ("tasks", "access", "TEXT"),
              # 0.13.3: the title read from the file, kept while the title of the work it is linked to in the
              # bibliography replaces it (NULL: the document has its own title; see bibliography._sync_titles)
              ("documents", "file_title", "TEXT"),
              # 0.19.1: the title a person gave the document (NULL: none). It wins over the bibliography's and the
              # file's, which stay as they were (file_title keeps the file's); see bibliography.set_title
              ("documents", "own_title", "TEXT"),
              # 0.13.6: where a hypothesis comes from: "batch" (Check several) or an add-on's own kind, and the id of
              # what it comes from there (NULL: typed by a person, or made before 0.13.6)
              ("hypotheses", "origin", "TEXT"), ("hypotheses", "origin_id", "TEXT"),
              # a theme a person removed as not relevant, and when (NULL: shown); a theme found in place of
              # a removed one (that theme's id; NULL: found by the run); a passage such a theme took from another
              # theme (the theme it was in before; NULL: where the run put it)
              ("themes", "removed_at", "TEXT"), ("themes", "replaces", "INT"), ("theme_members", "found_in", "INT"),
              # 0.14: whose judgement of an excerpt is in force (people.py), and who made a review (NULL: made before
              # 0.14, in this copy)
              ("verifications", "user_by", "TEXT"), ("reviews", "person_id", "TEXT"),
              # 0.14: a fingerprint of a document's text (sync.py: the same file read into other text is another copy)
              ("documents", "text_fp", "TEXT"),
              # 0.15 (roadmap J4.2): which reader read a document's text (ingest.READER; documents read before 0.15
              # get 1, the only reader there was) and the ENLENS version that read it; the ENLENS version behind every
              # AI answer, run, label, theme run and check (NULL: made before 0.15). Never part of a sync
              # fingerprint: it says how a result was made, not what it is
              ("documents", "reader", "INT"), ("documents", "app_version", "TEXT"), ("results", "app_version", "TEXT"),
              ("runs", "app_version", "TEXT"), ("labels", "app_version", "TEXT"), ("theme_runs", "app_version", "TEXT"),
              ("hypotheses", "app_version", "TEXT"),
              # 0.15 (reader 2): the kind of block a passage was made from (reader.KINDS; NULL: read by reader 1), and
              # the document's reading report (what the reader did, and how well it read; reader.finish_report)
              ("passages", "block", "TEXT"), ("documents", "reading_json", "TEXT"),
              # 0.15 (Read with the new reader, reread.py): the fingerprints of the texts a document had before it was
              # read again (a JSON list, oldest first; sync.text_fp), so a colleague's copy of an earlier reading can
              # be known as the same document later; and the share of it Claude had read in passages that have no
              # place in the new reading (0 to 1): their ledger rows name no passage now, and it still counts toward
              # what Claude has read of it (access.shares)
              ("documents", "old_fps", "TEXT"), ("documents", "sent_share", "REAL"),
              # 0.16 (K1, codebooks.py): the code a label had before its code was merged into another, so restoring
              # the codebook from before the merge gives it back (NULL: never merged)
              ("labels", "merged_from", "TEXT"),
              # 0.18 (sync/folder.py): which start of a colleague's bundles (their epoch) this copy has read up to
              ("sync_folder_read", "epoch", "TEXT"),
              # 0.18: who may read a document with AI as the folder said (the strictest heard), so a document a colleague
              # keeps out of the folder is as strict here from the moment its file is added (sync/folder.py hold_settings)
              ("sync_folder_docs", "ai_access", "TEXT"), ("sync_folder_docs", "ai_by", "TEXT"),
              # 0.18 L2: whose new reading a copy made from their zip holds (ownership.adopt)
              ("canon_seen", "read_from", "TEXT"),
              # roles (DESIGN-roles §3): Co-owners write `decisions` and `canon` too. An answer's own number, the grant
              # it was written under (NULL: as the Owner) and the other answers it had seen; each part of a document's
              # row with the person whose event made it (NULL: the row's `by`) and the events its writer had followed;
              # this copy's own record of the same, the project's choices of blocks it followed last from someone
              # else, and an AI setting a file would loosen here, offered rather than set. `sig`: NULL for now
              ("ownership", "sig", "TEXT"),
              ("decisions", "n", "INT"), ("decisions", "grant", "TEXT"), ("decisions", "knew_json", "TEXT"),
              ("decisions", "sig", "TEXT"),
              ("canon", "grant", "TEXT"), ("canon", "state_by", "TEXT"), ("canon", "read_by", "TEXT"),
              ("canon", "ai_by", "TEXT"), ("canon", "blocks_by", "TEXT"), ("canon", "hist_json", "TEXT"),
              ("canon", "sig", "TEXT"),
              ("canon_seen", "state_by", "TEXT"), ("canon_seen", "read_by", "TEXT"), ("canon_seen", "ai_by", "TEXT"),
              ("canon_seen", "blocks_by", "TEXT"), ("canon_seen", "blocks_base", "TEXT"),
              ("canon_seen", "ai_offer", "TEXT"),
              # how much of a document Claude may read (`documents.ai_budget`) as the project has it: the cap (NULL with
              # a `budget_n`: no cap; without one the row says nothing of it), its event, and what this copy followed
              # (`budget_seen`: the cap then, as JSON) and was offered (ownership.py `_budget`)
              ("canon", "budget", "REAL"), ("canon", "budget_n", "INT"), ("canon", "budget_by", "TEXT"),
              ("canon_seen", "budget_n", "INT"), ("canon_seen", "budget_by", "TEXT"),
              ("canon_seen", "budget_seen", "TEXT"), ("canon_seen", "budget_offer", "TEXT"),
              # 0.18.1 part A (documents, theory, concepts, team copies): new columns below this line
              # K2: a document's role (docrole.py): NULL evidence, 'theory' (the lens the research is read through)
              ("documents", "role", "TEXT"),
              # end of 0.18.1 part A
              # 0.18.1 part B (AI mix, checks, retractions): new columns below this line
              # end of 0.18.1 part B
              # 0.18.6: a document marked Non-scientific (docrole.py): 1, or NULL. Its excerpts are read and judged,
              # and no judgement of them counts in an answer
              ("documents", "nonscientific", "INT"),
              # stage 1 of other cloud providers (providers.py, access.py): the cloud providers a document marked
              # `cloud` allows (a JSON list of providers.ALLOWABLE; NULL: the project's `ai_providers_default`, absent:
              # Anthropic only), and who received each passage sent (NULL: Anthropic, as everything before)
              ("documents", "ai_providers", "TEXT"), ("ai_sent", "provider", "TEXT"),
              # D1, the last part (groupnames.py, with a team): who last changed a kept name of a concept-map group
              # (NULL: this copy's person, as every name before)
              ("concept_group_names", "person_id", "TEXT"),
              # review of 18 Nov 2026: who made the last change (the name stays its author's, `person_id`) and the
              # versions it replaced (a JSON list of "time|person"), so a copy tells a later change from one made apart
              ("concept_group_names", "changed_by", "TEXT"), ("concept_group_names", "history_json", "TEXT"),
              # I7 stage 3 (ailog.py): who sent each passage (the person id of the copy that sent it) and on which
              # model, so the AI log can say who ran what in a team. NULL: sent before, or by an older copy
              ("ai_sent", "person_id", "TEXT"), ("ai_sent", "model", "TEXT"),
              # I6 (suggestions only): what a local model on this computer made of an excerpt of a check is a suggestion
              # (a JSON object: {"by": "local", "form": "check" | "point", "rank", "order"}); it sets no status until
              # the person judges the excerpt (verdicts.effective). NULL: a judgement that counts (Claude's, a person's,
              # or a local model's from before I6, which keeps counting: check_results says so)
              ("verifications", "suggestion_json", "TEXT"),
              # bug hunt, phase 2 (CR-1): when the AI's latest answer or the keyword pass no longer gave this label, which is kept
              # only because a person decided on it (NULL: given by the latest, a person's own, or made before). It counts
              # only while that decision says it applies; with no decision left it counts nowhere and the next answer or pass
              # deletes it
              ("labels", "superseded_at", "TEXT"),
              # hunt phase 2 (F5): where an entry's words name a document, a JSON list of [start, end, doc_id, n] (the
              # words hold the title the document has outside this copy; what is shown fills in this copy's). NULL:
              # an entry that names none, or was written before
              ("research_log", "doc_refs", "TEXT"),
              ]


def _add_columns(cx: sqlite3.Connection, migrations) -> None:
    """Add the columns (table, column, type) a table does not have yet; each only once. Each table's columns are read
    once (2026-11-13: once per column was most of the time a new project took). Hunt phase 1 (INSTALL-8): names are
    compared without case, as SQLite compares them: an add-on's "AI_Note" beside a table's "ai_note" was added again on
    every opening and failed with "duplicate column name"."""
    known: dict[str, set] = {}
    for table, col, typ in migrations:
        key = table.lower()
        if key not in known:
            known[key] = {r[1].lower() for r in cx.execute(f"PRAGMA table_info({table})")}
        if col.lower() not in known[key]:
            cx.execute(f"ALTER TABLE {table} ADD COLUMN {col} {typ}")
            known[key].add(col.lower())


def _migrate(cx: sqlite3.Connection) -> None:
    """Add columns introduced after a workspace was created, and give checks from 0.4 a hypothesis record."""
    _add_columns(cx, MIGRATIONS)
    # 0.15: a document without a reader was read before readers were counted, so by the first one (also one that
    # comes in from a colleague's older ENLENS)
    cx.execute("UPDATE documents SET reader=1 WHERE reader IS NULL")
    # a 0.4 claim check is a hypothesis with one part (the claim itself); its target was an SDG target
    cx.execute("INSERT OR IGNORE INTO hypotheses(hyp_id, text, framework, code, options_json, decomposed, rationale, model, "
               "created_at) SELECT claim_id, text, CASE WHEN COALESCE(target, '') != '' THEN 'sdg' END, NULLIF(target, ''), "
               "options_json, 0, rationale, model, created_at FROM user_claims WHERE hyp_id IS NULL")
    cx.execute("UPDATE user_claims SET hyp_id=claim_id, part=0, "
               "framework=CASE WHEN COALESCE(target, '') != '' THEN 'sdg' END WHERE hyp_id IS NULL")


def _ownership_key(cx: sqlite3.Connection) -> None:
    """Roles, changed after review (C1): `ownership` is keyed by (seq, by, owner), so a file's record never replaces
    one held here. A table made with the key (seq, by) is made again with its rows (the shared folder's change
    counters on it are dropped with it and made again by the next round)."""
    pk = [r[1] for r in sorted(cx.execute("PRAGMA table_info(ownership)"), key=lambda r: r[5]) if r[5]]
    if not pk or "owner" in pk:
        return
    cols = [r[1] for r in cx.execute("PRAGMA table_info(ownership)")]
    cx.execute("ALTER TABLE ownership RENAME TO ownership_before_c1")
    cx.execute("CREATE TABLE ownership(seq INT, owner TEXT, by TEXT, at TEXT, kind TEXT, after TEXT, why TEXT, sig TEXT, "
               "PRIMARY KEY(seq, by, owner))")
    keep = [c for c in cols if c in ("seq", "owner", "by", "at", "kind", "after", "why", "sig")]
    cx.execute(f"INSERT OR IGNORE INTO ownership({', '.join(keep)}) SELECT {', '.join(keep)} FROM ownership_before_c1")
    cx.execute("DROP TABLE ownership_before_c1")


# hunt phase 1 (FILES-1, FILES-2): a one-time step of a project from an earlier version that is still to do, noted in
# `meta` before the schema change that is its sign is saved, and taken off with the step's own work (`Workspace._setup`)
SHARES_UPGRADE_DUE = "shares_upgrade_due"          # sharing.upgrade: made before 0.18 (no table `shares`)
AI_ACCESS_UPGRADE_DUE = "ai_access_upgrade_due"    # access.upgrade: made before 0.11 (no column documents.ai_access)
META_TABLE = "CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT)"  # as in SCHEMA


# hunt phase 1.5 (MERGE15-1): a share mark dated ahead of this computer's clock (a forged "withdrawn" dated 2999,
# taken before this version clamped marks as they come in) is clamped to now whenever a project opens: a mark is timed
# when it is made, so one from the future can always be told, and its owner's own later marks then count over it. Not
# a one-time step with a mark of being done: the step is its own test (no row later than now is left), costs one
# UPDATE of a small table, and a mark of being done in `meta` travelled in the shared folder's bundles
# (whose databases are copies of an empty one). `bundle.import_project` clamps a zip's marks itself.
def _clamp_share_dates(cx: sqlite3.Connection) -> None:
    """Every `shares.at` later than now becomes now."""
    import datetime as _dt

    at = _dt.datetime.now(_dt.timezone.utc).isoformat()
    cx.execute("UPDATE shares SET at=? WHERE typeof(at)='text' AND at > ?", (at, at))


# hunt phase 1.5: the oldest ENLENS that opens a project without harm, as the files copies exchange say theirs
# (`sync_needs`, sync/formats.py). The database itself records no version, and an older ENLENS half-opened a project a
# newer one had changed and wrote to it. From now on a project records in `meta` the level it needs: PROJECT_LEVEL of
# the version that last raised it. A later version raises PROJECT_LEVEL only for a change an older one would read or
# write wrongly (not for a table or a column it can leave aside, which `_setup` adds); an ENLENS that meets a level
# above its own refuses the project in words and writes nothing. Versions released before this one check nothing.
# Level 1: every project up to now.
#
# It is a property of THIS copy's database, never of what copies exchange: whether a file of the sync needs a newer
# ENLENS is said by its own `sync_format`/`sync_needs` (sync/formats.py), which every route checks before it reads
# anything. So the level stays out of every file that leaves (a zip of what you shared or of the whole project, a
# shared-folder or storage-space bundle: `bundle.export_project` and `sharing.strip` take it out, and the scratch
# databases bundles are made in never record it), and a merge never sets, raises or lowers it here. The copy a zip
# becomes records its own level when it is first opened. A later version that raises PROJECT_LEVEL for a change that
# also travels in a zip raises the zip's `sync_needs` with it, so an older copy refuses the file before it opens it.
PROJECT_LEVEL = 1
PROJECT_NEEDS_KEY = "project_needs"


class ProjectTooNew(ValueError):
    """The project was saved by a newer ENLENS, which changed it in a way this version would read or write wrongly."""


def meta_on(cx: sqlite3.Connection, key: str, default: Any = None) -> Any:
    """`Workspace.meta` on an open connection: what the project keeps under `key`; `default` where it keeps nothing, or
    something that is no JSON."""
    row = cx.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    try:
        return json.loads(row[0]) if row and row[0] is not None else default
    except ValueError:
        return default


def _needs(cx: sqlite3.Connection) -> int | None:
    """The level a project records that it needs (None: it records none, as every project before this version);
    raises ProjectTooNew for a value that is no whole number (no ENLENS writes one: it is not this version's)."""
    try:
        row = cx.execute("SELECT value FROM meta WHERE key=?", (PROJECT_NEEDS_KEY,)).fetchone()
    except sqlite3.OperationalError as e:
        if "no such table" not in str(e):
            raise  # (a database that stays locked, say, cannot be told from a project of a newer ENLENS)
        return None  # no table meta yet (a new database)
    if row is None:
        return None
    try:
        level = json.loads(row[0])
    except (TypeError, ValueError):
        level = None
    if not isinstance(level, int) or isinstance(level, bool):
        raise ProjectTooNew(_too_new_words(None))
    return level


def _too_new_words(level: int | None) -> str:
    return ("This project was saved by a newer ENLENS, which changed it in a way this version does not know"
            + (f" (it needs level {level}; this version knows up to {PROJECT_LEVEL})" if level else "")
            + ": opening it here could change it wrongly. Update ENLENS (Settings, Update), then open it again. "
              "Nothing was changed.")


def _refuse_newer(cx: sqlite3.Connection) -> None:
    """Raise ProjectTooNew, in words, when the project needs a newer ENLENS than this one; reads only."""
    level = _needs(cx)
    if level is not None and level > PROJECT_LEVEL:
        raise ProjectTooNew(_too_new_words(level))


def refuse_newer(db_path: str | Path) -> None:
    """`_refuse_newer` for a database not opened yet (a folder about to be linked and cleaned)."""
    cx = sqlite3.connect(Path(db_path), timeout=60)
    try:
        _refuse_newer(cx)
    except sqlite3.OperationalError as e:  # held by another program (locked), say: not "no database", so not passed over
        raise ValueError(f"The project in this folder cannot be read now ({e}): another program may be using it. "
                         "Close it there, then link the folder again. Nothing was changed.") from e
    except sqlite3.DatabaseError:
        pass  # a file that is no database: what opens it next says so
    finally:
        cx.close()


def _record_needs(cx: sqlite3.Connection) -> None:
    """The level this version's projects need, written when it is not there or lower; never lowered."""
    cx.execute("INSERT INTO meta(key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value WHERE "
               "CAST(meta.value AS INTEGER) < CAST(excluded.value AS INTEGER)", (PROJECT_NEEDS_KEY, str(PROJECT_LEVEL)))


def _due(cx: sqlite3.Connection, key: str) -> bool:
    """Whether the one-time step noted as `key` is still to do."""
    return cx.execute("SELECT 1 FROM meta WHERE key=?", (key,)).fetchone() is not None


def _roles_upgrade(cx: sqlite3.Connection) -> None:
    """Roles (DESIGN-roles §3.5), once per project (`meta.roles_upgraded`): who the owner is now follows this copy's
    own pins, never a clock. A project with records of who owns it and no pins pins the chain as 0.17 computed it,
    record by record, so nothing changes for anyone at the update. Nothing else is rewritten: rows of 0.17 read as an
    owner's (no grant), knowing nothing more than their own events. A zip of this release keeps the marker with its
    pins (`sharing._META_KEPT`), so a copy made from it never pins by the old rule."""
    if cx.execute("SELECT 1 FROM meta WHERE key='roles_upgraded'").fetchone():
        return
    if cx.execute("SELECT 1 FROM ownership LIMIT 1").fetchone() and \
            not cx.execute("SELECT 1 FROM owner_pins LIMIT 1").fetchone():
        from .ownership import _chain_0_17

        at = now()
        for r in _chain_0_17(cx):
            cx.execute("INSERT OR IGNORE INTO owner_pins(seq, by, owner, state, at) VALUES (?,?,?,'followed',?)",
                       (r["seq"], r["by"], r["owner"], at))
    cx.execute("INSERT OR REPLACE INTO meta VALUES ('roles_upgraded', '1')")


# 0.17.2: the glossary's state as a build notes it. The corpus version it was made from has a new name: an ENLENS before
# 0.17.2 reads `terms_corpus_version`, finds none and says its glossary is not made, rather than showing one whose places
# it cannot read (it reads them by `doc_id`); and when it makes its own, its note tells this version so
GLOSSARY_META = ("glossary_corpus_version", "terms_corpus_version", "terms_built_at", "terms_build_id")


# roles (DESIGN-roles §3.4): rows `Workspace._document_rows` names that are made again, so a removal's archive
# (removed.py) leaves them out
REMADE = ("embeddings", "term_mentions",
          "concept_link_sentences",  # 0.18.1 (D2): made again with the glossary
          "concept_group_quotes")  # D1 rest: an AI group name's quote goes with its document, unarchived (the name
#                                    stays, and naming the group again finds a new quote)


def passage_range(doc_id: str) -> tuple[str, str]:
    """The ids of a document's passages, as a range [low, high) to compare passage ids with. A passage id is
    f"{doc_id}:{seq:04d}" and a document id has no colon (ingest: "d" and hex digits; a colleague's: sync.common.DOC_ID;
    the ids of answers kept from an earlier reading, "<doc>:r1-0005", never name a passage row), so exactly the
    passages of this document have ids that start with its id and a colon; ';' is the character after ':'."""
    return f"{doc_id}:", f"{doc_id};"


# a passage id's document, in SQL (see `passage_range`): the part before the colon
DOC_OF = "substr({0}, 1, instr({0}, ':') - 1)"


def _drop_old_places(cx: sqlite3.Connection) -> bool:
    """0.17.2: the glossary's places in their new shape (PLACES_TABLE). A table of the old shape (with a rowid) is
    derived, so it is dropped rather than copied, and the glossary is made again, as for a project whose glossary was
    never made ("No glossary yet", Make the glossary). A glossary an ENLENS before 0.17.2 made in this file (its note
    `terms_corpus_version`: the project of an earlier version, or such an ENLENS that opened the file since) is
    dropped too: its terms are not this version's places. Indexes such an ENLENS made go in store.INDEXES. Returns
    whether anything was dropped."""
    row = cx.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='term_mentions'").fetchone()
    old_shape = row is not None and "WITHOUT ROWID" not in (row[0] or "").upper()
    if old_shape:
        cx.execute("DROP TABLE term_mentions")  # its indexes go with it
        cx.execute(PLACES_TABLE)
    old_build = cx.execute("SELECT 1 FROM meta WHERE key='terms_corpus_version'").fetchone() is not None
    if old_build:
        cx.execute("DELETE FROM term_mentions")
        cx.execute("DELETE FROM terms")
        cx.execute(f"DELETE FROM meta WHERE key IN ({','.join('?' * len(GLOSSARY_META))})", GLOSSARY_META)
    return old_shape or old_build


# 0.17.2: the file is made smaller (VACUUM) after the old places were dropped only when that frees at least this much and
# this share of it; less is left as free pages, which SQLite fills before the file grows
VACUUM_MIN_FREE = 32 * 1024 * 1024
VACUUM_MIN_SHARE = 0.25
VACUUM_WAIT_MS = 2000   # how long it waits for another connection to let go of the file before it leaves it as it is


def _vacuum_after_drop(cx: sqlite3.Connection, folder: Path) -> bool:
    """Once, right after the old places were dropped: then the copy VACUUM makes holds only what is left (here 94 MB of a
    460 MB file, under a second), where later it would hold the glossary again too. It needs free disk space for that
    copy and for the write-ahead log, which holds it once more, so it is done only when twice that is free; and only
    when no other program is writing to the file (it waits VACUUM_WAIT_MS for one; readers do not stop it). Otherwise
    the freed pages stay in the file and the next glossary is written into them. Returns whether it ran."""
    import shutil

    size = cx.execute("PRAGMA page_size").fetchone()[0]
    pages, free = cx.execute("PRAGMA page_count").fetchone()[0], cx.execute("PRAGMA freelist_count").fetchone()[0]
    if free * size < VACUUM_MIN_FREE or free < VACUUM_MIN_SHARE * pages:
        return False
    try:
        if shutil.disk_usage(folder).free < 2 * (pages - free) * size + VACUUM_MIN_FREE:
            return False
    except OSError:
        return False
    cx.execute(f"PRAGMA busy_timeout={int(VACUUM_WAIT_MS)}")
    try:
        cx.execute("VACUUM")
        cx.execute("PRAGMA wal_checkpoint(TRUNCATE)")  # the log held the whole new copy: give the space back
    except sqlite3.OperationalError:   # another connection reads or writes the file: left as it is
        return False
    return True


def _setup_addons(cx: sqlite3.Connection, root: Path | None = None) -> None:
    """0.13.6: each add-on's tables, columns and indexes, after ENLENS's own and in the add-ons' order, the same
    idempotent way (docs/EXTENDING.md). Hunt phase 1.5 (the owner's rule): an add-on whose SQL fails stopped every
    project from opening, in SQLite's words that named no add-on. Each add-on now runs inside a savepoint: if any of
    its statements fails, all of its tables, columns and indexes of this opening are taken back, the add-on is named
    in `addons.errors()` (and the terminal), and the project opens without it. After the review of wave 1: for THIS
    project (`root`): its routes, overview and kinds of task are left out here only (addons.left_out), and a later
    opening that sets it up forgets the failure. SQL that manages the transaction itself (BEGIN, COMMIT, VACUUM, PRAGMA
    journal_mode...) cannot run in the savepoint: such an add-on is refused, naming the statement."""
    from .addons import database, failed, set_up, statements, transaction_statement

    for db in database():
        sql = statements(db["schema"]) + statements(db["indexes"])
        own = next((w for w in map(transaction_statement, sql) if w), "")
        if own:
            failed(db["addon"], f"its SQL holds {own}, which an add-on's SCHEMA and INDEXES must not: ENLENS runs them "
                                "inside a savepoint of its own (docs/EXTENDING.md). Remove that statement.", root)
            continue
        cx.execute("SAVEPOINT enlens_addon")
        try:
            for stmt in statements(db["schema"]):
                cx.execute(stmt)
            _add_columns(cx, db["migrations"])
            for stmt in statements(db["indexes"]):
                cx.execute(stmt)
        except sqlite3.Error as e:
            cx.execute("ROLLBACK TO enlens_addon")
            cx.execute("RELEASE enlens_addon")
            failed(db["addon"], f"its tables could not be set up: {type(e).__name__}: {e}", root)
            continue
        cx.execute("RELEASE enlens_addon")
        if root is not None:
            set_up(db["addon"], root)


def fast_tests() -> bool:
    """2026-11-12: set by the test suite (tests/conftest.py `_fast_sqlite`) for every test not marked `durable`."""
    return os.environ.get("ENLENS_TEST_FAST_SQLITE") == "1"


# 2026-11-12: the write-ahead log is cut back to this size when it starts again from its beginning. Without a limit it
# keeps the size of the largest transaction it ever held (adding many documents, a new glossary: hundreds of MB) for as
# long as the app has the project open. Twice the size at which SQLite copies the log into the file by itself (1000
# pages of 4 KB), so everyday writing never cuts and regrows it; only the log of a big write is trimmed.
JOURNAL_SIZE_LIMIT = 8 * 1024 * 1024


def tune(cx: sqlite3.Connection) -> sqlite3.Connection:
    """2026-11-12: the settings of every connection that writes to a project database. NORMAL is safe with WAL and
    saves a flush per commit. In tests (`fast_tests`) nothing is flushed (synchronous=OFF: a test's files are thrown
    away, and a test process that ends abruptly still leaves what it wrote with the system) and temporary tables and
    sorts stay in memory. The journal stays WAL in tests too: measured on four of the 0.18 test files, a rollback
    journal in memory wrote 5% less but four tests failed and the files took four times as long (readers and writers
    wait for each other there)."""
    if fast_tests():
        cx.execute("PRAGMA synchronous=OFF")
        cx.execute("PRAGMA temp_store=MEMORY")
    else:
        cx.execute("PRAGMA synchronous=NORMAL")
    cx.execute(f"PRAGMA journal_size_limit={JOURNAL_SIZE_LIMIT}")
    return cx


def trim_log(cx: sqlite3.Connection, db_path: Path) -> bool:
    """2026-11-12: after a write, a log grown past JOURNAL_SIZE_LIMIT is copied into the database and emptied at once,
    not at the next write (which may be hours away while the app idles). Only when nothing else reads an older state
    of the project right now: it never waits (busy_timeout 0) and, if something does, is left for SQLite's own
    checkpoints. One look at the log's size per transaction otherwise. Returns whether it emptied the log."""
    try:
        if os.stat(f"{db_path}-wal").st_size <= JOURNAL_SIZE_LIMIT:
            return False
    except OSError:
        return False
    wait = cx.execute("PRAGMA busy_timeout").fetchone()[0]
    try:
        cx.execute("PRAGMA busy_timeout=0")
        busy = cx.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
        return bool(busy) and busy[0] == 0
    except sqlite3.OperationalError:
        return False
    finally:
        cx.execute(f"PRAGMA busy_timeout={int(wait)}")


def scratch(cx: sqlite3.Connection) -> sqlite3.Connection:
    """2026-11-12: the settings of a connection to a database that is thrown away when the work ends (a bundle being
    put together, the copy a zip is made from): no flushes, and temporary tables, sorts and VACUUM's copy in memory.
    A computer that stops in the middle loses only the scratch file, which is made again."""
    cx.execute("PRAGMA synchronous=OFF")
    cx.execute("PRAGMA temp_store=MEMORY")
    return cx

_ONE_TRANSACTION = True  # a new database is set up in one transaction (False: a statement at a time, as before)
_EMPTY: dict[tuple[str, int | None], bytes] = {}
_EMPTY_LOCK = threading.Lock()
# 2026-11-12: a scratch project's pages are 1 KB, not SQLite's 4 KB: an empty project is one page per table and index
# (164 of them), so its empty database is 181 KB instead of 672 KB, and a round makes one per colleague whose work it
# reads and one for the bundle it writes. Its rows are few in nearly every round; a large first bundle is read a little
# more slowly. A bundle's database keeps the size (VACUUM does), which a colleague's ENLENS reads as any other.
SCRATCH_PAGE_SIZE = 1024


def _copy_empty_database(dest: Path, page_size: int | None = None) -> None:
    """2026-11-13: a new project's database is a copy of an empty one that this process made once, the usual way
    (`Workspace._setup`), and keeps in memory as the file's bytes. Setting one up takes about 17 ms on a Mac and many
    times that on Windows, most of it the columns added after a table was made (each makes SQLite read the whole
    layout again). A shared-folder round makes one to three scratch projects, so this was much of the time a round
    takes. The bytes are written as they are, not through SQLite's own copy, which forces every page to disk (34 ms a
    project on GitHub's Windows machines): the file is new and nothing uses it until `_setup` has opened it. It is the
    file the setup makes, byte for byte (in WAL mode, with nothing left in a log). Nothing is kept on disk: the key holds
    everything the setup is built from (ENLENS's tables, columns and indexes, and the add-ons'), so a changed layout,
    here or in a later version, makes a new empty database. An empty one holds no rows of a project's own (its id is made
    when first asked for).

    The copy is written beside `dest` and put in place only if there is no database there yet, so two creations of the
    same new project at once never copy an empty database over what the other already wrote (after review).

    `page_size`: of the empty database (None: SQLite's own, 4 KB), for scratch projects (SCRATCH_PAGE_SIZE)."""
    import os

    from .addons import database

    layout = repr((SCHEMA, INDEXES, MIGRATIONS, database()))
    key = (layout, page_size)
    with _EMPTY_LOCK:
        empty = _EMPTY.get(key)
        if empty is None:
            import shutil
            import tempfile

            tmp = Path(tempfile.mkdtemp(prefix="enlens-empty-"))
            try:
                made = Workspace(tmp)
                made._records_level = False  # (scratch copies are made from it: the level stays out of bundles)
                if page_size:
                    cx = sqlite3.connect(made.db_path)
                    try:
                        cx.execute(f"PRAGMA page_size={int(page_size)}")
                        cx.execute("PRAGMA journal_mode=WAL")  # the file is made, with that page size
                    finally:
                        cx.close()
                made._setup()  # closes its connection: the log is written into the file and removed
                made.close_all()  # and any a step of the setup opened after it (I7: settle_own_providers)
                left = [f.name for f in tmp.iterdir() if f.name != made.db_path.name]
                if left:
                    raise OSError(f"the empty database left {left}")  # not the whole file: set up the usual way
                empty = made.db_path.read_bytes()
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
            for k in [k for k in _EMPTY if k[0] != layout]:
                del _EMPTY[k]  # only the latest layout is wanted
            _EMPTY[key] = empty
    part = dest.with_name(f"{dest.name}.{os.getpid()}-{threading.get_ident()}.new")
    part.write_bytes(empty)
    try:
        if os.name == "nt":
            os.rename(part, dest)  # refuses when dest is there
        else:
            os.link(part, dest)  # the same; os.rename would replace it
    except FileExistsError:
        pass  # made at the same moment by another: theirs stands, and `_setup` runs on it as on any project
    except OSError:
        pass  # a drive without links: `_setup` makes the database the usual way
    finally:
        part.unlink(missing_ok=True)


def now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat()


DOC_MARK = "doc_mark:"   # meta: the row number of the newest document, noted for a check, a part or a reading (SCHEMA)


def doc_mark(cx) -> int:
    """The newest document's row number: what a check, a part or a reading of new documents had before it began."""
    return cx.execute("SELECT COALESCE(MAX(rowid), 0) FROM documents").fetchone()[0]


def set_doc_mark(cx, owner: str, mark: int | None = None, keep: bool = True) -> None:
    """Note the newest document for `owner` (see `doc_mark:` in SCHEMA); `keep`: leave an earlier note of it as it is."""
    cx.execute(f"INSERT OR {'IGNORE' if keep else 'REPLACE'} INTO meta(key, value) VALUES (?,?)",
               (DOC_MARK + owner, doc_mark(cx) if mark is None else mark))


def doc_mark_sql(owner: str) -> str:
    """SQL: the mark noted for `owner` (an SQL expression), as a number; NULL: none."""
    return f"(SELECT CAST(value AS INT) FROM meta WHERE key='{DOC_MARK}' || {owner})"


class DamagedConfig(ValueError):
    """A project's config.json is there and holds nothing ENLENS can read as settings."""


def _damaged_config(path: Path) -> DamagedConfig:
    return DamagedConfig(f"The project's settings file (config.json in {path.parent}) is damaged: ENLENS cannot read "
                         "it, and nothing was saved over it. Put back a copy from a backup, or move config.json out of "
                         "the project folder: the project then starts again from ENLENS's own settings (its documents "
                         "and work are not in that file).")


# one change of a config.json at a time (a round of the shared folder in the background and a setting saved on a page):
# each reads the file, changes it and writes it back, and the second must read what the first wrote. Hunt phase 1.5
# (notes/files.md, not proven 2): across programs too (the app, the connector Claude Code runs, the command line), as
# the data folder's own files are: `home.LOCK`, held by one thread here and through the data folder's `.lock` file


def write_config(path: str | Path, cfg: dict) -> None:
    """hunt phase 1 (FILES-3): every write of a project's config.json goes through here, whole: under another name
    beside it, then put in its place (`home._write_whole`, as the data folder's own files). Written in place, a write
    cut off (the app quit, the computer off, the disk full) or read in the middle by another thread left it empty or
    short: every setting of the project gone (its strictness, its AI default, its shared folder), and reading its
    settings failed from then on."""
    from .home import _write_whole

    _write_whole(Path(path), json.dumps(cfg, indent=2))


def change_config(path: str | Path, changes: dict) -> dict:
    """Change some settings of a project's config.json and write it back whole (`write_config`); a value None takes
    the setting out. Returns the settings written. A file that does not parse (or holds no object) raises
    DamagedConfig and is left as it is: counted as empty, it was written back holding the one change alone."""
    from .home import LOCK

    path = Path(path)
    with LOCK:
        try:
            raw = path.read_text(encoding="utf-8")
        except FileNotFoundError:
            cfg: dict = {}
        else:
            try:
                cfg = json.loads(raw)
            except ValueError:
                raise _damaged_config(path) from None
            if not isinstance(cfg, dict):
                raise _damaged_config(path)
        for k, v in changes.items():
            if v is None:
                cfg.pop(k, None)
            else:
                cfg[k] = v
        write_config(path, cfg)
        return cfg


class BeingRemoved(RuntimeError):
    """Hunt phase 1.5: the project's folder is being removed: no connection to its database is handed out meanwhile
    (`held_out`)."""


_HELD_OUT: set[str] = set()   # the folders being removed now (`_folder_key`)
_HELD_OUT_LOCK = threading.Lock()


def _folder_key(root: str | Path) -> str:
    return os.path.normcase(os.path.realpath(str(root)))


@contextmanager
def held_out(root: str | Path):
    """Hunt phase 1.5: while a project's folder is being removed, no Workspace of it, whoever holds it (a helper
    thread, a job's follow-up, the connector in this process), opens a connection to its database (`_conn` raises
    BeingRemoved): one that did reopened the database inside the folder being moved, and on Windows the folder then
    stayed (a model test's copy left in the project list). If the removal fails, the project works again after."""
    k = _folder_key(root)
    with _HELD_OUT_LOCK:
        _HELD_OUT.add(k)
    try:
        yield
    finally:
        with _HELD_OUT_LOCK:
            _HELD_OUT.discard(k)


def is_held_out(root: str | Path) -> bool:
    return bool(_HELD_OUT) and _folder_key(root) in _HELD_OUT


_RAW_EXECUTE = sqlite3.Connection.execute   # a plain cursor, for a statement run and read whole under the lock
_NEW_CURSOR, _CUR_EXECUTE, _FETCHONE = sqlite3.Connection.cursor, sqlite3.Cursor.execute, sqlite3.Cursor.fetchone


class _Cur(sqlite3.Cursor):
    """Hunt phase 1.5: a cursor whose every step runs holding its connection's lock (`_Cx._use`), so `close_all` never
    closes a connection another thread is inside (closing it freed the statement under that thread's step, and the
    app crashed: a removal just as a finished job's hook read the project). Rows are taken in batches when iterated,
    so the lock costs little per row; the rows taken ahead and not yet given (a loop that stopped early) are given by
    the next fetch of this cursor, so nothing is lost."""

    _ahead: deque | None = None

    def execute(self, sql, parameters=()):
        self._ahead = None
        with self.connection._use:
            return super().execute(sql, parameters)

    def executemany(self, sql, seq):
        self._ahead = None
        with self.connection._use:
            return super().executemany(sql, seq)

    def executescript(self, script):
        self._ahead = None
        with self.connection._use:
            return super().executescript(script)

    def fetchone(self):
        if self._ahead:
            return self._ahead.popleft()
        with self.connection._use:
            return _FETCHONE(self)

    def fetchmany(self, size=None):
        size = self.arraysize if size is None else size
        out = []
        while self._ahead and len(out) < size:
            out.append(self._ahead.popleft())
        if len(out) < size:
            with self.connection._use:
                out += super().fetchmany(size - len(out))
        return out

    def fetchall(self):
        out = list(self._ahead or ())
        self._ahead = None
        with self.connection._use:
            return out + super().fetchall()

    def __next__(self):
        row = self.fetchone()
        if row is None:
            raise StopIteration
        return row

    def __iter__(self):
        while True:
            if not self._ahead:
                with self.connection._use:
                    rows = super().fetchmany(256)
                if not rows:
                    return
                self._ahead = deque(rows)
            yield self._ahead.popleft()


class _Cx(sqlite3.Connection):
    """0.15.7: a connection a workspace can keep track of (a plain sqlite3.Connection cannot be weakly referenced).
    Hunt phase 1.5: `_use` is held while a statement of it runs (`_Cur`, and the connection's own calls below); `close`
    takes it too, so a connection is never closed from under the thread that uses it (`Workspace.close_all`)."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self._use = threading.RLock()

    def cursor(self, factory=_Cur):
        return super().cursor(factory)

    def execute(self, sql, parameters=()):   # (the base class's own calls: the hot path of every statement)
        cur = _NEW_CURSOR(self, _Cur)
        with self._use:
            _CUR_EXECUTE(cur, sql, parameters)
        return cur

    def executemany(self, sql, seq):
        cur = self.cursor()
        cur.executemany(sql, seq)
        return cur

    def executescript(self, script):
        cur = self.cursor()
        cur.executescript(script)
        return cur

    def commit(self):
        with self._use:
            return super().commit()

    def rollback(self):
        with self._use:
            return super().rollback()

    def backup(self, *a, **kw):
        with self._use:
            return super().backup(*a, **kw)

    def close(self):
        with self._use:
            return super().close()

    def _close_if_free(self) -> bool:
        """Close this connection from another thread if no statement of it runs and no transaction of it is open
        (hunt phase 1.5: closing between two statements of a transaction threw its first half away, and the rest was
        saved on a new connection). True when it is closed (or was already)."""
        if not self._use.acquire(blocking=False):
            return False
        try:
            if self.in_transaction:
                return False
            super().close()
            return True
        except sqlite3.ProgrammingError:   # closed already
            return True
        finally:
            self._use.release()


class Workspace:
    """One project folder. Connections are kept per thread and reused; `connect()` is one transaction.

    Nested `connect()` blocks become savepoints, so an inner block that fails undoes only its own writes.
    """

    def __init__(self, root: str | Path, scratch: bool = False):
        self.root = Path(root)
        # 2026-11-12: a scratch project (the copy a round of the shared folder puts a colleague's bundles together in),
        # used by one thread and thrown away when the work ends: its connections write each change once (a rollback
        # journal in memory, where WAL writes it to the log and again into the file) and never flush (`scratch`)
        self.scratch = scratch
        self._records_level = not scratch  # hunt phase 1.5: `meta.project_needs` is this copy's own (PROJECT_LEVEL)
        self.db_path = self.root / "enlens.sqlite"
        self._key = _folder_key(self.root)   # (hunt phase 1.5: `held_out`)
        self.config_path = self.root / "config.json"
        self._local = threading.local()
        self._config_cache: tuple[tuple, dict] | None = None
        # 0.15.7: every connection opened to this project, in any thread, so `close_all` can close them before the
        # folder is moved or removed. A thread's connection is not closed when the thread ends (a connection holds
        # a reference to itself, so only the garbage collector frees it), and on Windows an open database file cannot
        # be moved or deleted: removing a project, a quick look or a scratch copy failed there.
        self._all: weakref.WeakSet = weakref.WeakSet()
        self._all_lock = threading.Lock()
        self._gen = 0

    # ---- lifecycle -------------------------------------------------------------------------
    @classmethod
    def create(cls, root: str | Path, scratch: bool = False) -> "Workspace":
        ws = cls(root, scratch=scratch)
        ws.root.mkdir(parents=True, exist_ok=True)
        for sub in ("tasks", "results", "exports", "report"):
            (ws.root / sub).mkdir(exist_ok=True)
        if not ws.config_path.exists():
            write_config(ws.config_path, DEFAULT_CONFIG)
        if not ws.db_path.exists():
            try:
                if scratch:
                    _copy_empty_database(ws.db_path, SCRATCH_PAGE_SIZE)
                else:
                    _copy_empty_database(ws.db_path)
            except (OSError, sqlite3.Error):
                pass  # (no temporary folder, say) `_setup` makes it the usual way
        ws._setup()  # as for any project: whatever the copy lacks is added here
        return ws

    @classmethod
    def open(cls, root: str | Path) -> "Workspace":
        ws = cls(root)
        if not ws.db_path.exists():
            raise FileNotFoundError(f"No workspace at {ws.root}. Run `enlens --ws {ws.root} init` first.")
        ws._setup()  # idempotent: adds tables, columns and indexes introduced by newer versions
        if ws.meta("doc_refs_done") is None:  # hunt phase 2 (F5): once, the titles an older version wrote (doctitles.py)
            from . import doctitles

            doctitles.migrate(ws)
        ws.close()  # (as `_setup` leaves it: no connection of this thread is held open by an opening)
        return ws

    def _setup(self) -> None:
        cx = sqlite3.connect(self.db_path, timeout=60)
        try:
            if not self.scratch:  # (a scratch copy is a file of the sync: its own `sync_needs` rules it)
                _refuse_newer(cx)  # hunt phase 1.5: before anything is written, the journal mode included
            cx.execute("PRAGMA journal_mode=WAL")  # readers do not block on a long write; persistent per file
            # each statement of the schema below is a transaction of its own: with the default FULL each one is
            # flushed to disk (about a second per new project on Windows, and a round of the shared folder makes
            # one to three scratch projects); NORMAL, as every connection of `_conn`, is safe with WAL
            tune(cx)
            doc_cols = {r[1] for r in cx.execute("PRAGMA table_info(documents)")}
            before_011 = bool(doc_cols) and "ai_access" not in doc_cols  # a project made before 0.11, opened now
            before_018 = not cx.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='shares'").fetchone()
            empty = not cx.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone()
            # hunt phase 1 (FILES-1, FILES-2): the sign of a project of an earlier version (a table or a column it
            # lacks) is saved by the schema below at once, and the one-time step it calls for runs (and is saved) only
            # later; an opening stopped in between (the app quit, the computer off) left the sign gone and the step
            # never done, for good. So the step to do is noted first, saved before the schema changes anything, and
            # each step takes its note off in the same transaction as its work (as `_roles_upgrade` keeps its mark):
            # an interrupted opening finds the note again and does the step then. A new database needs neither.
            todo = [k for k, due in ((SHARES_UPGRADE_DUE, before_018), (AI_ACCESS_UPGRADE_DUE, before_011)) if due]
            if todo and not empty:
                cx.execute(META_TABLE)
                cx.executemany("INSERT OR REPLACE INTO meta VALUES (?, '1')", [(k,) for k in todo])
                cx.commit()
            # 2026-11-13: a new database (a new project, or one of the scratch projects of every shared-folder round) is
            # set up in one transaction, saved once instead of once per table, column and index; nothing else has it
            # open yet. A project already there is set up as before, a statement at a time, so opening it never holds
            # the database while a job of it writes.
            new = _ONE_TRANSACTION and empty
            begin = "BEGIN IMMEDIATE;\n" if new else ""
            cx.executescript(begin + SCHEMA)
            _migrate(cx)
            _ownership_key(cx)
            _roles_upgrade(cx)
            dropped = _drop_old_places(cx)
            cx.executescript(begin + INDEXES)  # (executescript saves what came before it)
            _setup_addons(cx, self.root)
            if _due(cx, SHARES_UPGRADE_DUE):  # 0.18 (L1): a project exchanged before counts as shared; one never
                from .sharing import upgrade      # sent starts private

                upgrade(cx, self.root)
                cx.execute("DELETE FROM meta WHERE key=?", (SHARES_UPGRADE_DUE,))  # (saved with the rows it made)
            if self._records_level:  # (not in a scratch copy, nor in the empty database new ones are copied from)
                _record_needs(cx)
            if not self.scratch:  # (a scratch copy is a colleague's file or a bundle: a merge clamps what it reads)
                _clamp_share_dates(cx)
                # hunt phase 1.5 (CHECKS-7, CHECKS-2): judgements an earlier version left without their check, or
                # wiped from their excerpt; the step is its own test, as above (no mark in `meta`)
                from .judgements import repair_old_judgements

                repair_old_judgements(cx)
            cx.commit()
            ai_access_due = _due(cx, AI_ACCESS_UPGRADE_DUE)
            if dropped:
                _vacuum_after_drop(cx, self.root)
        finally:
            cx.close()
        if ai_access_due:  # (`access.upgrade` takes the note off in its own transaction)
            from .access import upgrade

            upgrade(self)
        if not self.scratch:  # I7 stage 3: once, provider lists a shared project inherited from colleagues are cleared
            from .access import settle_own_providers

            settle_own_providers(self)

    def _conn(self) -> sqlite3.Connection:
        if _HELD_OUT and self._key in _HELD_OUT:   # hunt phase 1.5: its folder is being removed (`held_out`)
            raise BeingRemoved(f"The project “{self.root.name}” is being removed.")
        cx = getattr(self._local, "cx", None)
        if cx is not None and getattr(self._local, "gen", 0) != self._gen and not getattr(self._local, "depth", 0):
            # 0.15.7: closed by close_all; a new one if this thread goes on using the project. Hunt phase 1.5: never
            # inside a transaction (`depth`): it finishes on its own connection or fails whole (a nested block on a new
            # connection committed half of it on its own). One close_all could not close is left to the collector:
            # this thread may still be reading rows of it
            cx = None
        if cx is None:
            # transactions are ours, see connect(); check_same_thread=False only lets close_all close it from another
            # thread: each connection is still used by the thread that opened it alone
            cx = sqlite3.connect(self.db_path, timeout=60, isolation_level=None, factory=_Cx, check_same_thread=False)
            cx.row_factory = sqlite3.Row
            if self.scratch:
                scratch(cx)
                cx.execute("PRAGMA journal_mode=MEMORY")
            else:
                tune(cx)  # synchronous=NORMAL: safe with WAL; much faster commits
            # a project may have come from someone else: nothing its database's own definitions name (in a default, an
            # index, a check) may call functions that reach outside the database
            cx.execute("PRAGMA trusted_schema=OFF")
            self._local.cx, self._local.depth, self._local.gen = cx, 0, self._gen
            with self._all_lock:
                self._all.add(cx)
        return cx

    def close(self) -> None:
        """Close this thread's connection (it is reopened on the next use)."""
        cx = getattr(self._local, "cx", None)
        if cx is not None:
            cx.close()
            self._local.cx = None

    def close_all(self, wait: float = 12.0, interrupt: bool = True) -> bool:
        """0.15.7: close every connection to this project, in every thread, before its folder is moved or removed (on
        Windows an open database file cannot be). A thread that uses the project afterwards opens a new one.

        Hunt phase 1.5: a connection is closed only between two statements and outside a transaction (closing it from
        under a running statement crashed the app; between two statements of a transaction it threw half of it away).
        The busy ones are waited for together, against one deadline of `wait` seconds; with `interrupt`, a statement
        still running after a short grace is interrupted (its transaction then fails whole). `wait=0, interrupt=False`
        (a project that is not going away: `home.open_project` dropping a replaced file) never waits and never stops
        anyone's work. Returns whether every connection is closed: False means the folder is still in use."""
        with self._all_lock:
            cxs = list(self._all)
            self._gen += 1
        busy = []
        for cx in cxs:
            try:
                if not (cx._close_if_free() if isinstance(cx, _Cx) else (cx.close() or True)):
                    busy.append(cx)
            except sqlite3.Error:
                pass
        if not busy:
            return True
        start = time.monotonic()
        end, grace = start + max(0.0, wait), start + min(2.0, max(0.0, wait))
        interrupted = False
        while busy and time.monotonic() < end:
            if interrupt and not interrupted and time.monotonic() >= grace:
                for cx in busy:
                    try:
                        cx.interrupt()
                    except sqlite3.Error:
                        pass
                interrupted = True
            time.sleep(0.02)
            busy = [cx for cx in busy if not cx._close_if_free()]
        return not busy

    @property
    def config(self) -> dict[str, Any]:
        try:
            st = self.config_path.stat()
            stamp: tuple = (st.st_mtime_ns, st.st_size)
        except OSError:
            stamp = ()
        if self._config_cache and self._config_cache[0] == stamp:
            return json.loads(json.dumps(self._config_cache[1]))
        cfg = json.loads(json.dumps(DEFAULT_CONFIG))
        if stamp:
            try:
                user = json.loads(self.config_path.read_text(encoding="utf-8"))
            except ValueError:  # hunt phase 1 (FILES-3): in words, not a parser's position in an empty file
                raise _damaged_config(self.config_path) from None
            if not isinstance(user, dict):
                raise _damaged_config(self.config_path)
            for k, v in user.items():
                if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                    cfg[k].update(v)
                else:
                    cfg[k] = v
        self._config_cache = (stamp, cfg)
        return json.loads(json.dumps(cfg))

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        cx = self._conn()
        depth = self._local.depth
        # IMMEDIATE: take the write lock at the start, waiting for other writers (timeout 60 s). A deferred BEGIN that
        # reads first and writes later fails at once with "database is locked" when another job wrote in between.
        cx.execute("BEGIN IMMEDIATE" if depth == 0 else f"SAVEPOINT sp{depth}")
        self._local.depth = depth + 1
        try:
            yield cx
        except BaseException:
            self._local.depth = depth
            if depth == 0:
                cx.execute("ROLLBACK")
            else:
                cx.execute(f"ROLLBACK TO sp{depth}")
                cx.execute(f"RELEASE sp{depth}")
            raise
        self._local.depth = depth
        try:
            cx.execute("COMMIT" if depth == 0 else f"RELEASE sp{depth}")
        except sqlite3.Error:
            if depth == 0:  # a failed COMMIT (disk full) left the transaction open: every later BEGIN would fail
                try:
                    cx.execute("ROLLBACK")
                except sqlite3.Error:
                    pass
            raise
        if depth == 0 and not self.scratch:
            trim_log(cx, self.db_path)

    # ---- small helpers ---------------------------------------------------------------------
    # (hunt phase 1.5: the statement and its rows under the connection's lock, as one step: `_Cx._use`)
    def query(self, sql: str, args: tuple | list = ()) -> list[sqlite3.Row]:
        cx = self._conn()
        with cx._use:
            return _RAW_EXECUTE(cx, sql, tuple(args)).fetchall()

    def scalar(self, sql: str, args: tuple | list = ()) -> Any:
        cx = self._conn()
        with cx._use:
            row = _RAW_EXECUTE(cx, sql, tuple(args)).fetchone()
        return row[0] if row else None

    def meta(self, key: str, default: Any = None) -> Any:
        v = self.scalar("SELECT value FROM meta WHERE key=?", (key,))
        try:
            return json.loads(v) if v is not None else default
        except json.JSONDecodeError:
            return default

    def set_meta(self, key: str, value: Any, cx: sqlite3.Connection | None = None) -> None:
        sql, args = "INSERT OR REPLACE INTO meta VALUES (?, ?)", (key, json.dumps(value))
        if cx is not None:
            cx.execute(sql, args)
        else:
            with self.connect() as c:
                c.execute(sql, args)

    def project_uid(self, cx: sqlite3.Connection | None = None) -> str:
        """0.14: what makes two copies of a project the same project (made once; it travels with the project zip)."""
        uid = self.meta("project_uid")
        if not uid:
            import uuid

            uid = uuid.uuid4().hex
            self.set_meta("project_uid", uid, cx)
        return uid

    def removed(self, cx: sqlite3.Connection, kind: str, key: str, title: str | None) -> None:
        """0.14: note that a document, a check or a theme run was removed here, so a colleague's work does not bring it
        back (adding the same file again takes the note away). A document's note keeps the fingerprint of its text,
        so the checks that read it are still compared by content (sync.py)."""
        from .people import me

        fp = None
        if kind == "document":
            from .sync import text_fp

            row = cx.execute("SELECT text FROM documents WHERE doc_id=?", (key,)).fetchone()
            fp = text_fp(row[0]) if row else None
        cx.execute("INSERT OR REPLACE INTO sync_removed(kind, key, title, at, person_id, fp) VALUES (?,?,?,?,?,?)",
                   (kind, key, title, now(), me(), fp))

    def corpus_version(self) -> int:
        """Changes whenever documents are added or removed; search indexes are rebuilt when it does."""
        return int(self.meta("corpus_version", 0) or 0)

    def bump_corpus(self, cx: sqlite3.Connection) -> None:
        row = cx.execute("SELECT value FROM meta WHERE key='corpus_version'").fetchone()
        cx.execute("INSERT OR REPLACE INTO meta VALUES ('corpus_version', ?)", (json.dumps(int(json.loads(row[0]) if row else 0) + 1),))

    def reset_corpus(self) -> dict[str, int]:
        """Remove documents and everything derived from them. The VCA and the split justifications stay."""
        out = {}
        with self.connect() as cx:
            for kind, sql in (("document", "SELECT doc_id, title FROM documents"), ("check", "SELECT hyp_id, text FROM hypotheses"),
                              ("themes", "SELECT run_id, NULL FROM theme_runs")):
                for key, title in cx.execute(sql).fetchall():
                    self.removed(cx, kind, key, title)
            for t in ("documents", "pages", "paragraphs", "headings", "passages", "embeddings", "doc_refs", "claims",
                      "claim_targets", "evidence", "interactions", "verifications", "labels", "terms", "term_mentions",
                      "concepts", "concept_terms", "theme_runs", "themes", "theme_members", "mentions", "bib_links",
                      "blocks", "doc_tables", "block_choices", "concept_link_sentences",
                      "concept_group_names", "concept_group_quotes",  # D1 rest: the groups' names
                      "ai_cache"):  # 0.18.1: the AI's answers kept so as not to ask again, with their quotes
                out[t] = cx.execute(f"DELETE FROM {t}").rowcount
            # who chose what (choices.py); who linked two terms stays, as the link does (linkchoices.py)
            cx.execute("DELETE FROM meta WHERE key >= 'choice:' AND key < 'choice;' AND NOT (key >= 'choice:link:' AND key < 'choice:link;')")
            cx.execute("DELETE FROM sync_via WHERE kind='choice'")
            cx.execute("DELETE FROM sync_from WHERE kind='choice:said'")
            kinds = ("('extract','verify','verify_set','expand','check','decompose','reread','second','label','link',"
                     "'theme','resolve','theory_codes','theory_frame','code_definition','group_name')")
            out["results"] = cx.execute(f"DELETE FROM results WHERE kind IN {kinds}").rowcount
            out["tasks"] = cx.execute(f"DELETE FROM tasks WHERE kind IN {kinds}").rowcount
            out["user_claims"] = cx.execute("DELETE FROM user_claims").rowcount
            # hunt phase 1 (CHECKS-7): every person's judgements of the checks' excerpts go with the checks, as when one
            # check is removed (judgements.delete_claim); "how often you agreed" reads this table alone
            out["judgements"] = cx.execute("DELETE FROM judgements").rowcount
            out["second_opinions"] = cx.execute("DELETE FROM second_opinions").rowcount
            out["hypotheses"] = cx.execute("DELETE FROM hypotheses").rowcount
            out["reviews"] = cx.execute("DELETE FROM reviews WHERE item_kind IN ('claim', 'label', 'theme', "
                                        "'theme_member')").rowcount
            self.bump_corpus(cx)
        return out

    def _document_rows(self, doc_id: str, cx: sqlite3.Connection | None = None) -> list[tuple[str, str, tuple]]:
        """The rows `remove_document` deletes, as (table, where, args), in the order they are deleted (what is found
        through a document's passages or claims comes before those). roles (DESIGN-roles §3.4): one list, so the
        archive of a removal a colleague's word caused (removed.py) holds exactly what is deleted, and gives it back.
        `REMADE` names the tables whose rows are made again rather than kept."""
        cx = cx or self._conn()
        own = "(SELECT passage_id FROM passages WHERE doc_id=?)"
        claims = "claim_id IN (SELECT claim_id FROM claims WHERE doc_id=?)"
        out: list[tuple[str, str, tuple]] = [
            ("sync_copies", "kind='document' AND key=?", (doc_id,)),
            ("claim_targets", claims, (doc_id,)),
            ("evidence", claims, (doc_id,)),
            ("claims", "doc_id=?", (doc_id,)),
            ("interactions", "doc_id=? AND kind='stated'", (doc_id,)),
            ("verifications", "doc_id=? AND subject_kind != 'user_claim'", (doc_id,)),
            # one statement per table rather than four per passage (0.11.1: a document of a few hundred passages in a
            # project with many tasks held the database for seconds)
            ("embeddings", f"passage_id IN {own}", (doc_id,)),
            ("theme_members", f"passage_id IN {own}", (doc_id,)),
        ]
        lengths = sorted(r[0] for r in cx.execute("SELECT DISTINCT length(passage_id) FROM passages WHERE doc_id=?",
                                                  (doc_id,)))
        for tbl in ("results", "tasks"):
            out.append((tbl, "task_id IN (SELECT 'extract:' || passage_id FROM passages WHERE doc_id=?)", (doc_id,)))
            # model labels of its passages: their tasks are 'label:<framework>:<passage_id>'; the passage ids of one
            # document share a length (seq is padded), so the tail of the task id is compared exactly
            for n in lengths:
                out.append((tbl, f"kind='label' AND substr(task_id, -?) IN {own}", (n, doc_id)))
        # 0.7: what was derived from the document (the term index is rebuilt when the corpus version changes)
        # who chose its labels goes before them, found by them (choices.py)
        # (CROSS JOIN: from each label to its choices; SQLite alone reads all of `meta` first, and looks for a label for each row)
        for tbl, kind in (("sync_from", "m.kind='choice:said' AND "), ("sync_via", "m.kind='choice' AND "), ("meta", "")):
            out.append((tbl, f"rowid IN (SELECT m.rowid FROM labels l CROSS JOIN {tbl} m ON {kind}m.key >= 'choice:label:' || l.framework "
                        "|| '|' || l.label_id || '|' AND m.key < 'choice:label:' || l.framework || '|' || l.label_id || '}' WHERE "
                        "l.doc_id=? AND l.source='person')", (doc_id,)))
        # and who decided that it is a work of the bibliography (bibchoices.py)
        out.append(("meta", "key >= 'choice:bib:' AND key < 'choice:bib;' AND instr(key, '|' || ? || '|') > 0", (doc_id,)))
        out += [("labels", "doc_id=?", (doc_id,)), ("mentions", "doc_id=?", (doc_id,)),
                ("term_mentions", "passage_id >= ? AND passage_id < ?", passage_range(doc_id))]
        out += [(tbl, "doc_id=?", (doc_id,)) for tbl in ("blocks", "doc_tables", "block_choices",
                                                          "concept_link_sentences",  # 0.15; 0.18.1 (D2)
                                                          "concept_group_quotes")]  # D1 rest: an AI name's quote
        # 0.15: answers kept as records when the document moved to the new reader name passages that no longer exist
        # ("<doc>:r1-0005", reread.tombstone); they go with the document
        for tbl in ("results", "tasks"):
            out.append((tbl, "instr(task_id, ?) > 0 AND task_id GLOB ?", (f"{doc_id}:r", f"*{doc_id}:r[0-9]*-[0-9]*")))
        head = f"resolve:{doc_id}:"
        for tbl in ("results", "tasks"):
            out.append((tbl, "kind='resolve' AND substr(task_id, 1, ?) = ?", (len(head), head)))
        head = f"theory_codes:{doc_id}:"  # 0.18.4: the AI's drafts of its concepts hold its text
        for tbl in ("results", "tasks"):
            out.append((tbl, "kind='theory_codes' AND substr(task_id, 1, ?) = ?", (len(head), head)))
        # K2 (the framework draft): a framework holds quotes of several theory documents; it goes with any of them
        for tbl in ("results", "tasks"):
            out.append((tbl, "kind='theory_frame' AND task_id IN (SELECT task_id FROM tasks WHERE "
                        "kind='theory_frame' AND instr(payload_json, ?) > 0)", (json.dumps(doc_id),)))
        # K1 (the optional AI part): a code's definition drafted from passages of several documents (`docs` names them)
        for tbl in ("results", "tasks"):
            out.append((tbl, "kind='code_definition' AND task_id IN (SELECT task_id FROM tasks WHERE "
                        "kind='code_definition' AND instr(payload_json, ?) > 0)", (json.dumps(doc_id),)))
        # D1 rest (the optional AI part): the name of a group of concepts, drafted from passages of its documents
        for tbl in ("results", "tasks"):
            out.append((tbl, "kind='group_name' AND task_id IN (SELECT task_id FROM tasks WHERE "
                        "kind='group_name' AND instr(payload_json, ?) > 0)", (json.dumps(doc_id),)))
        out += [(tbl, "doc_id=?", (doc_id,)) for tbl in ("passages", "pages", "paragraphs", "headings", "doc_refs",
                                                          "bib_links",  # 0.13: its work goes back to "to find"
                                                          "documents")]
        return out

    def remove_document(self, doc_id: str, why: str | None = None) -> dict[str, int]:
        """Remove one document and what the pipeline derived from it (the rows `_document_rows` names).

        Hypothesis checks keep their grades: they are a record of what was read (each check stores the passage
        text and title it showed), so a past verdict does not change when a source is removed later. 0.16: the
        research log says so (`why`: the person's reason), and a person's notes on it stay (notes.py lists them).
        """
        out: dict[str, int] = {}
        counted = ("claims", "interactions", "verifications", "labels", "mentions", "passages", "documents")
        with self.connect() as cx:
            row = cx.execute("SELECT title FROM documents WHERE doc_id=?", (doc_id,)).fetchone()
            if not row:
                raise KeyError(doc_id)
            from . import researchlog, sharing

            # hunt phase 2 (F5): the note travels (the shared folder names a removed document by it): never with a
            # title the person gave it
            own = sharing.own_titles(cx)
            self.removed(cx, "document", doc_id, own[doc_id][1] if doc_id in own else row[0])
            researchlog.record(cx, "document-removed", researchlog.text("Removed the document ",
                                                                        researchlog.Doc(doc_id, 120, row[0]), "."),
                               "document", doc_id, row[0], why=why)
            for tbl, where, args in self._document_rows(doc_id, cx):
                n = cx.execute(f"DELETE FROM {tbl} WHERE {where}", args).rowcount
                if tbl in counted:
                    out[tbl] = out.get(tbl, 0) + n
            # 0.11.1: tasks not answered yet that still hold its passages (a check, a theme name, a concept link) are
            # relabelled now, so none of them is handed to Claude Code after the document is gone
            from .access import relabel

            relabel(cx)
            self.bump_corpus(cx)
        return out

    def counts(self) -> dict[str, int]:
        tables = ["documents", "passages", "embeddings", "vca_targets", "vca_refs", "doc_refs", "tasks", "results",
                  "hypotheses", "user_claims", "claims", "claim_targets", "evidence", "interactions", "vca_claims",
                  "verifications", "reviews", "labels", "terms", "term_mentions", "concept_links", "theme_runs",
                  "mentions"]
        return {t: int(self.scalar(f"SELECT COUNT(*) FROM {t}") or 0) for t in tables}
