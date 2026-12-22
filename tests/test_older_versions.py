"""A project this version has opened still works in an older ENLENS (docs/DEVELOPING.md: going back loses nothing).

An older version takes every table it does not know for an add-on's, and sends its rows to the shared folder; the file it
writes them in has no such table, so its whole round stops. A new table with rows in it therefore breaks the shared
folder of whoever goes back, and of a colleague on the older version who makes a copy from a zip. What a copy notes for
itself belongs in `meta` (of which only the bibliography is ever sent) or in a column of a table there is."""
from __future__ import annotations

from enlens_claims import bundle, claimcheck
from enlens_claims.llm import BaselineBackend
from enlens_claims.store import Workspace

# the tables a new project had in 0.20.3 (and has had since)
KNOWN = set("""agreement_runs ai_cache ai_sent bib_items bib_links block_choices blocks canon canon_seen claim_targets
claims code_vectors concept_group_names concept_group_quotes concept_link_sentences concept_links concept_terms concepts
decisions doc_refs doc_tables documents embeddings evidence headings hypotheses interactions judgements labels mentions
meta notes owner_pins ownership pages paragraphs passages people proposals removed_docs research_log results
retraction_matches retractions reviews roles runs second_opinions shares sync_copies sync_folder_docs sync_folder_read
sync_from sync_log sync_refused sync_removed sync_seen sync_via sync_written task_claims tasks team_settings
term_mentions terms theme_members theme_runs themes user_claims vca_claims vca_refs vca_targets verifications
versions""".split())


def _unknown(ws: Workspace) -> set[str]:
    """The tables an older version does not know."""
    return {r[0] for r in ws.query("SELECT name FROM sqlite_master WHERE type='table'")
            if not r[0].startswith("sqlite_")} - KNOWN


def test_a_project_has_no_table_an_older_version_would_send(loaded, tmp_path):
    claimcheck.check_hypothesis(loaded, "Hydrogen projects create jobs.", BaselineBackend(), "baseline", k=2)
    assert loaded.query("SELECT 1 FROM meta WHERE key LIKE 'doc_mark:%'")   # (what this version notes of its own)
    assert _unknown(loaded) == set()
    bundle.export_project(loaded, tmp_path / "all.zip")
    assert _unknown(bundle.import_project(tmp_path / "all.zip", tmp_path / "copy")) == set()
