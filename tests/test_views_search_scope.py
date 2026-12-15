"""The Search page's choice of documents (2026-11-25): a project with theory or working documents searches its evidence
unless told otherwise; the theory and working documents stay a choice away, and a passage of one says so.

A theory book (Meadows' *Thinking in systems*) came up among the passages found by meaning when the person looked for
evidence. Run in Node with the real view (tests/_views.py)."""
from __future__ import annotations

import pytest

from _views import needs_node, run_views

PROBE = r"""
const D = (id, title) => ({ doc_id: id, title, file: `${id}.pdf`, kind: "pdf", ai_access: "cloud", added_at: "2026-11-01" });
const P_ = (id, title, text) => ({ doc_id: id, title, text, start: 0, location: "paragraph 3 of 40", found_by: "meaning", marks: [], matched: [] });
function setUp(t, roles) {
  t.state({ settings: {} });
  t.answer("GET /api/projects/Study", { search: { model: "m", embedded: 12, passages: 12, complete: true } });
  t.answer("GET /api/projects/Study/documents", { documents: [D("d1", "Field notes"), D("d2", "Thinking in systems"), D("d3", "My chapter draft")] });
  t.answer("GET /api/projects/Study/document-roles", { roles, nonscientific: [] });
  t.answer("GET /api/projects/Study/nonscientific-suggestions", { suggested: {} });
  t.answer("GET /api/jobs", { jobs: [] });
  t.answer("GET /api/projects/Study/search?*", { passages: [P_("d1", "Field notes", "Staff pause the game."), P_("d2", "Thinking in systems", "A delay in a feedback loop.")] });
}
const searches = (t) => t.calls.filter((c) => c.path.startsWith("/api/projects/Study/search")).map((c) => new URLSearchParams(c.path.split("?")[1]));
const picker = (t) => t.field("In which documents");

await scenario("theory and working documents", async (t) => {
  setUp(t, { d2: "theory", d3: "working" });
  const addresses = [];
  history.replaceState = (_s, _t, url) => addresses.push(url);   // the page keeps its search in its address
  await t.render("views/search.js", "renderSearch", {}, { q: "pauses", meaning: "1" });
  await t.settle(10);
  const options = picker(t).options.map((o) => [o.value, t.text(o)]);
  const first = searches(t)[0];
  const cards = t.view.querySelectorAll(".meaning-list article").map((a) => t.text(a));
  await t.type("In which documents", "in:all");
  await t.click("Search");
  await t.settle(10);
  const all = searches(t).pop();
  await t.type("In which documents", "in:theory");
  await t.click("Search");
  await t.settle(10);
  return { options, firstRole: first.get("role"), firstDocs: first.get("docs"),
           allRole: all.get("role"), theoryRole: searches(t).pop().get("role"), addresses: [...addresses], cards };
});
await scenario("evidence only", async (t) => {
  setUp(t, {});
  await t.render("views/search.js", "renderSearch", {}, { q: "pauses", meaning: "1" });
  await t.settle(10);
  return { options: picker(t).options.map((o) => [o.value, t.text(o)]), role: searches(t)[0].get("role") };
});
"""


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    return run_views(PROBE, tmp_path_factory.mktemp("search-scope"))


@needs_node
def test_a_project_with_theory_searches_its_evidence_first(page):
    r = page["theory and working documents"]
    assert r["options"][:4] == [["in:evidence", "in the evidence (1)"], ["in:all", "in all documents"],
                                ["in:theory", "in the theory documents (1)"], ["in:working", "in your working documents (1)"]]
    assert [v for v, _ in r["options"][4:]] == ["d1", "d2", "d3"]     # then each document, one by one
    assert r["firstRole"] == "evidence" and r["firstDocs"] is None


@needs_node
def test_all_documents_or_the_theory_alone_stay_a_choice_away_and_a_theory_passage_says_so(page):
    r = page["theory and working documents"]
    assert r["allRole"] is None                                        # all documents: no role asked for
    assert r["theoryRole"] == "theory" and "in=theory" in r["addresses"][-1]   # kept in the page's address
    assert "in=" not in r["addresses"][0]                              # the evidence, the default, needs no word
    assert "Theory" in r["cards"][1] and "Theory" not in r["cards"][0]


@needs_node
def test_a_project_of_evidence_alone_keeps_the_picker_as_it_was(page):
    r = page["evidence only"]
    assert r["options"][0] == ["in:all", "in all documents"] and len(r["options"]) == 4
    assert r["role"] is None
