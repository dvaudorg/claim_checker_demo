"""What goes to which AI model, read closely: the dialog of a document's AI setting (views/ai-access.js), the guard for a
provider the project's tasks are not labelled for (access.require), and a batch of label tasks whose codebook was
reworded while some of them waited (prompts.shared_codebook)."""
from __future__ import annotations

import pytest
from _views import needs_node, run_views
from helpers_mixed_corpus import Cloud
from test_access_guard import mixed  # noqa: F401  (fixture)
from test_codebook_merge import _edit, _set

from enlens_claims import access, codebooks, profile, prompts, taskqueue, tasks

PROBE = r"""
const NONE = { list: [{ id: "anthropic", title: "Anthropic (Claude)", company: "Anthropic" }], keys: {}, route: "anthropic", set_up: [], other_set_up: false };
const DOC = { doc_id: "d1", title: "Field notes", file: "d1.pdf", ai_access: "cloud", own: null, note: "", budget: 20, sent: 0.1,
  providers: ["anthropic"], providers_own: null };
const CAPPED = { ...DOC, ai_access: "local", budget_reached: true, sent: 0.25 };   // Claude may read it; its cap is reached
async function open(t, doc, sent) {
  t.state({ settings: {}, providers: NONE });
  const m = await t.module("views/ai-access.js");
  t.answer("GET /api/projects/Study/documents/d1/ai-sent", sent || { passages: [], share: doc.sent });
  t.answer("PUT /api/projects/Study/documents/ai-access", () => ({ documents: [], ai_access: {} }));
  m.docAccessDialog("Study", doc, "cloud", () => {}, { providers_default: ["anthropic"] });
  await t.settle(50);
  return t.dialog();
}
const puts = (t) => t.calls.filter((c) => c.method === "PUT").map((c) => c.body);
const save = (t, d) => t.click("Save", { within: d.querySelector(".dialog-actions") });

await scenario("a note on a document whose cap is reached", async (t) => {
  const d = await open(t, CAPPED);
  const picked = d.querySelectorAll(".access-options input").filter((b) => b.checked).map((b) => b.value);
  const cap = !t.hidden(d.querySelector("#acc-cap"));
  d.querySelector("#acc-note").value = "publisher licence";
  await save(t, d);
  return { picked, cap, puts: puts(t) };
});

await scenario("a stricter copy of a document keeps following the project", async (t) => {
  const d = await open(t, { ...DOC, ai_access: "local", budget: null });
  d.querySelector("#acc-note").value = "seen";
  await save(t, d);
  return { puts: puts(t) };
});

await scenario("a cap that is no number", async (t) => {
  const d = await open(t, DOC);
  const cap = d.querySelector("#acc-cap");
  cap.value = ""; cap.validity = { badInput: true };   // what a browser gives for "20e" or "20%"
  await save(t, d);
  return { puts: puts(t), open: !!t.dialog(), toasts: t.toasts() };
});

await scenario("the list of what was read could not be fetched", async (t) => {
  const d = await open(t, DOC, () => t.fail(500, "The project is busy."));
  return { text: t.text(d) };
});

await scenario("more passages read than the list shows", async (t) => {
  const passages = Array.from({ length: 230 }, (_, i) => ({ passage_id: `d1:${i}`, seq: i, page: null, features: ["Check"], routes: ["Claude Code"], last: "2026-11-01T10:00:00+00:00", times: 1, preview: "" }));
  const d = await open(t, DOC, { passages, share: 0.1 });
  return { shown: d.querySelectorAll(".sent-list li").length, text: t.text(d) };
});
"""


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    return run_views(PROBE, tmp_path_factory.mktemp("ai_access_reading"))


@needs_node
def test_a_note_on_a_document_whose_cap_is_reached_changes_no_setting(page):
    r = page["a note on a document whose cap is reached"]
    assert r["picked"] == ["cloud"] and r["cap"]     # as the person set it, so the cap can be raised here
    assert r["puts"] == [{"doc_ids": ["d1"], "note": "publisher licence", "budget": 20}]
    r = page["a stricter copy of a document keeps following the project"]
    assert r["puts"] == [{"doc_ids": ["d1"], "note": "seen"}]


@needs_node
def test_a_cap_that_is_no_number_is_refused_not_dropped(page):
    r = page["a cap that is no number"]
    assert r["puts"] == [] and r["open"], r


@needs_node
def test_what_was_read_is_never_said_to_be_nothing_when_it_is_not_known(page):
    r = page["the list of what was read could not be fetched"]
    assert "has read nothing" not in r["text"] and "10%" in r["text"], r["text"]
    r = page["more passages read than the list shows"]
    assert r["shown"] == 200 and "30 more" in r["text"]


def test_a_provider_the_tasks_are_not_labelled_for_reads_what_its_documents_allow(mixed):  # noqa: F811
    """The main route is OpenAI's and the document allows Anthropic only: the task is labelled `local` for OpenAI's
    sake. The Claude API (a run of the command line with --backend anthropic) may read it all the same."""
    ws, ids, pid = mixed
    access.sync_labels(ws, "openai")
    with ws.connect() as cx:
        tasks._insert_task(cx, "check:a", "check", "m", {"claim": "c", "passages": [{"passage_id": pid["cloud"]}]})
        tasks._insert_task(cx, "check:b", "check", "m", {"claim": "c", "passages": [{"passage_id": pid["local"]}]})
    row = {t["task_id"]: t for t in ws.query("SELECT * FROM tasks")}
    assert row["check:a"]["access"] == "local"
    be = Cloud()
    assert access.provider_of(be) == "anthropic"
    assert access.Readers(be, "m").level_of(ws, "check:a") == "cloud"
    access.require(be, row["check:a"], ws)
    with pytest.raises(access.AccessError):
        access.require(be, row["check:b"], ws)      # Only a local AI: for every provider
    # a cap counts for this provider too: once it is reached, what was not sent yet stays here
    other = ws.scalar("SELECT passage_id FROM passages WHERE doc_id=? AND passage_id != ? ORDER BY seq LIMIT 1",
                      (ids["cloud"], pid["cloud"]))
    access.set_documents(ws, [ids["cloud"]], budget=1)
    access.record_passages(ws, [other], "Claude Code", "check")
    assert access.Readers(be, "m").level_of(ws, "check:a") == "local"
    with pytest.raises(access.AccessError):
        access.require(be, ws.query("SELECT * FROM tasks WHERE task_id='check:a'")[0], ws)


def test_a_batch_across_a_change_of_wording_sends_each_passage_its_own(loaded):
    codebooks.create(loaded, "water", "Water", "project", "csv",
                     {"csv": "code,description\nA,Water use of electrolysis\nB,Jobs near the plant\n"})
    pids = [r[0] for r in loaded.query("SELECT passage_id FROM passages WHERE section='body' ORDER BY passage_id LIMIT 2")]
    new = "Fresh water that a plant takes from a river"
    with loaded.connect() as cx:
        for pid in pids:
            cx.execute("INSERT INTO labels(framework, passage_id, code, source) VALUES ('water', ?, 'A', 'model')", (pid,))
    with tasks.queueing(True):
        profile.make_label_tasks(loaded, "water", pids[:1], "haiku", all_passages=True)
        _edit(loaded, "water", _set("description", "A", new))
        profile.make_label_tasks(loaded, "water", pids[1:], "haiku", all_passages=True)
    got = taskqueue.next_tasks(loaded, "label", n=2)
    asked = {t["task_id"].split(":", 2)[2]: got["system"] + t["prompt"] for t in got["tasks"]}
    assert set(asked) == set(pids)
    assert new in asked[pids[1]]                                   # its answer is stored as given with the new wording
    assert "Water use of electrolysis" in asked[pids[0]]
    assert "Water use of electrolysis" not in asked[pids[1]]


def test_a_batch_of_one_wording_still_names_the_codebook_once():
    one = {"framework": "x", "text": "t", "candidates": [{"code": "A", "description": "a"}]}
    assert prompts.shared_codebook("label", [one, dict(one)])
    other = {**one, "candidates": [{"code": "A", "description": "a", "include": "When it says so."}]}
    assert prompts.shared_codebook("label", [one, other]) is None
