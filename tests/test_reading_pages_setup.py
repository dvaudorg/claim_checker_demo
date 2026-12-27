"""The set-up and team pages, read closely: what a shared item's line, the team line and the Team page say of a round
that exchanged nothing (views/share.js, team-line.js, team-state.js), the words on what is shared (team-setup.js), API
keys (provider-setup.js, gui/api_setup.py) and a download followed from another page (local-model.js)."""
from __future__ import annotations

import dataclasses
import datetime as dt
import json
import re

import pytest
from _views import STATIC, needs_node, run_views
from test_app import api, home  # noqa: F401  (fixtures)
from test_poller import UNREACHABLE, _report, _step, setup  # noqa: F401  (fixture)
from test_providers import app_api, mixed, openai_server  # noqa: F401  (fixtures)
from test_team_codebooks import _state, team  # noqa: F401  (fixture)

from enlens_claims import codebooks, providers

DENIED = {"kind": "denied", "person": None, "seq": None, "message": "The drive refused your user name and app password."}
# a problem of nobody's after which the round goes on: the rest was exchanged
SET_ASIDE = {"kind": "set_aside", "person": None, "seq": None, "message": "One file was put aside."}

# ---------------------------------------------------------------- a round that exchanged nothing (states of the real poller)
ROUNDS = r"""
const STATUS = { folder: "/x", space: null, reachable: true, people: [{ id: "b", name: "Ben Okafor" }], me: { name: "Anna", last_written_at: BEFORE }, problems: [], last_round: null };
for (const [name, poller] of Object.entries(POLLERS)) {
  await scenario(name, async (t) => {
    const share = await t.module("views/share.js"), T = await t.module("views/team-state.js"), line = await t.module("views/team-line.js");
    const item = { kind: "check", key: "h1", state: "shared", at: SHARED_AT };
    return { where: t.text(share.shareWhere(item, T.briefOf(STATUS, poller))), line: line.teamWords(poller, 0),
      space: t.text(share.shareWhere(item, T.briefOf({ ...STATUS, space: { url: "https://x.example" }, me: { name: "Anna", last_written_at: WRITTEN } }, poller))),
      page: T.syncLine(STATUS, T.pollerState(STATUS, null, null, poller)) };
  });
}
"""


def _ago(seconds: float) -> str:
    return (dt.datetime.now(dt.timezone.utc) - dt.timedelta(seconds=seconds)).isoformat()


@pytest.fixture
def rounds_said(setup, tmp_path):  # noqa: F811
    """An item was shared a minute ago; then one round of the poller ran. What the page says of it, by how it went."""
    app, poller, clock, rounds = setup
    states = {}

    def stopped():
        next(j for j in app.jobs.all() if j.state == "running").cancel.set()
        return {**_report(), "stopped": True}

    for i, (name, answer) in enumerate({"worked": _report(), "refused": _report([DENIED]), "stopped": stopped,
                                        "one file set aside": _report([SET_ASIDE]), "offline": _report([UNREACHABLE])}.items()):
        rounds.answer = answer
        assert len(_step(poller, clock, 5000 * (i + 1))) == 1
        states[name] = poller.state("P")
    return states, run_views(ROUNDS, tmp_path, consts={"POLLERS": states, "SHARED_AT": _ago(60), "BEFORE": _ago(3600), "WRITTEN": _ago(5)})


@needs_node
def test_a_shared_item_is_not_said_to_be_sent_by_a_round_that_was_offline_or_refused(rounds_said):
    states, page = rounds_said
    assert states["offline"]["last_round"]["state"] == "done" and states["offline"]["last_round"]["offline"]
    assert "Sent to your team" in page["worked"]["where"]
    said = {k: page[k]["where"] for k in ("offline", "refused")}
    assert not any("Sent to your team" in v for v in said.values()), said
    assert "Sent to your team" in page["one file set aside"]["where"]


@needs_node
def test_a_storage_space_whose_last_round_failed_is_not_said_to_have_sent_what_was_only_written_here(rounds_said):
    page = rounds_said[1]
    assert "Sent to your team" in page["worked"]["space"]
    for k in ("offline", "refused"):
        assert "Sent" not in page[k]["space"] and "may not have reached" in page[k]["space"], page[k]


@needs_node
def test_the_team_line_does_not_say_synced_after_a_round_stopped_or_refused(rounds_said):
    states, page = rounds_said
    assert states["stopped"]["last_round"]["state"] == "cancelled"
    assert page["worked"]["line"]["words"].startswith("synced")
    said = {k: page[k]["line"]["words"] for k in ("stopped", "refused")}
    assert not any(v.startswith("synced") for v in said.values()), said
    assert page["one file set aside"]["line"]["words"].startswith("synced")


@needs_node
def test_the_team_page_does_not_say_up_to_date_after_a_refused_round(rounds_said):
    page = rounds_said[1]
    assert "Up to date" in page["worked"]["page"]["sub"]
    assert "Up to date" not in page["refused"]["page"]["sub"], page["refused"]["page"]
    assert "refused your user name" in page["refused"]["page"]["sub"]   # the drive's own reason
    assert "Up to date" in page["one file set aside"]["page"]["sub"]
    assert "Up to date" not in page["stopped"]["page"]["sub"], page["stopped"]["page"]


# ---------------------------------------------------------------- the pages
PROBE = r"""
await scenario("the team could not be read", async (t) => {
  t.state();
  const m = await t.module("views/share.js");
  t.answer("GET /api/projects/Study/sharing/check/h1", { item: { kind: "check", key: "h1", title: "H", state: "shared", mine: true, can_change: true, owner: { id: "a", name: "Anna" }, at: "2026-11-11T10:00:00+00:00" } });
  t.answer("GET /api/projects/Study/shared-folder", t.fail(500, "The shared folder did not answer."));
  t.answer("GET /api/projects/Study/sync-poller", { state: "waiting", folder: true });
  const bar = m.shareBar("check", "h1");
  document.getElementById("view").appendChild(bar);
  await t.settle(50);
  const first = t.text(bar);
  // the failure is not remembered: the next look asks again
  t.answer("GET /api/projects/Study/shared-folder", { folder: "/x", space: null, reachable: true, people: [{ id: "b", name: "Ben Okafor" }], me: { name: "Anna" }, problems: [], last_round: null });
  const again = m.shareBar("check", "h1");
  document.getElementById("view").appendChild(again);
  await t.settle(50);
  return { first, again: t.text(again) };
});

const P = (id, title) => ({ id, title, company: title, lists_models: id !== "azure", signup: "https://x.example/a", keys_url: "https://x.example/k",
  billing_url: "https://x.example/b", recommended: { small: "s", middle: "m", strong: "l" } });
// the keychain as the app keeps it (post_provider_key): while another key is stored, the new one takes its place only
// once the provider accepts it; `asked` is what the provider then answers
function keychain(t, keys, asked = {}) {
  const view = () => ({ providers: { list: [], keys: Object.fromEntries(Object.entries(keys).map(([k, v]) => [k, !!v])) } });
  t.answer("POST /api/settings/provider-key", (b) => {
    if (keys[b.provider] && asked.problem) return { ...view(), stored: false, models: [], ...asked };
    keys[b.provider] = b.key; return { ...view(), stored: true };
  });
  t.answer("DELETE /api/settings/provider-key", (b) => { delete keys[b.provider]; return view(); });
  t.state({ settings: {}, ...view() });
}
const store = async (t, d) => { await t.click("Store the key", { within: d.querySelector(".dialog-actions") }); await t.settle(50); };

for (const [name, asked] of [["a wrong key in place of a working one", { problem: "refused", refused: true }], ["a new key while the provider cannot be reached", { problem: "OpenAI cannot be reached.", refused: false }]]) await scenario(name, async (t) => {
  const keys = { openai: "sk-works" };
  keychain(t, keys, asked);
  t.answer("GET /api/settings/provider-models?*", () => (keys.openai === "sk-works" ? { models: ["m"], lists: true } : { models: [], lists: true, problem: "refused", refused: true }));
  const m = await t.module("views/provider-setup.js");
  m.providerSetup(P("openai", "OpenAI"), { at: "paste" });
  await t.settle(10);
  const d = t.dialog();
  await t.type(d.querySelector("#key-openai"), "sk-half-copied");
  await store(t, d);
  return { error: t.text(d.querySelector(".field-error")), kept: keys.openai || null };
});

await scenario("Azure: a deployment's name the app refuses", async (t) => {
  const keys = {};
  keychain(t, keys);
  t.answer("PUT /api/settings", (b) => (/\s/.test(b.cloud_model) ? t.fail(400, "A model's name has no spaces and is at most 200 characters.") : { settings: b }));
  const m = await t.module("views/provider-setup.js");
  const done = m.providerSetup(P("azure", "Azure OpenAI"), { at: "paste" });
  await t.settle(10);
  const d = t.dialog();
  d.querySelector("#key-azure-dep-middle").value = "my model";
  await t.type(d.querySelector("#key-azure-address"), "https://uni.openai.azure.com");
  await t.type(d.querySelector("#key-azure"), "azure-secret");
  await store(t, d);
  const error = t.text(d.querySelector(".field-error"));
  await t.press("Escape");   // (the x and a click beside it ask the same; Cancel closes without a word)
  const says = t.text(t.dialog());
  await t.click("Stop the set-up", { within: t.dialog().querySelector(".dialog-actions") });
  await done;
  return { error, says, kept: keys.azure || null };
});

await scenario("Azure: the key that could not be stored", async (t) => {
  const keys = {}, before = { azure_url: "https://old.openai.azure.com", cloud_small_model: "a", cloud_model: "b", cloud_strong_model: "c" };
  let saved = { ...before };
  keychain(t, keys);
  t.state({ settings: { ...before }, providers: { list: [], keys: {} } });
  t.answer("PUT /api/settings", (b) => { saved = { ...saved, ...b }; return { settings: { ...saved } }; });
  t.answer("POST /api/settings/provider-key", t.fail(500, "The keychain did not answer."));
  const m = await t.module("views/provider-setup.js");
  m.providerSetup(P("azure", "Azure OpenAI"), { at: "paste" });
  await t.settle(10);
  const d = t.dialog();
  d.querySelector("#key-azure-dep-middle").value = "mine";
  await t.type(d.querySelector("#key-azure-address"), "https://uni.openai.azure.com");
  await t.type(d.querySelector("#key-azure"), "azure-secret");
  await store(t, d);
  return { error: t.text(d.querySelector(".field-error")), saved, before, puts: t.calls.filter((c) => c.method === "PUT").length };
});

await scenario("the model for search by meaning, followed from Settings, AI", async (t) => {
  const settings = { backend: "ollama", ollama_url: "http://127.0.0.1:11434", embed_backend: "ollama" };
  t.state({ settings, providers: { list: [], keys: {}, route: "local", set_up: [] } });
  t.answer("GET /api/servers", { servers: [{ kind: "ollama", url: "http://127.0.0.1:11434", version: "0.9", chat_models: [], embedding_models: [] }],
    suggested: [{ use: "chat", name: "qwen3:8b", size: "5 GB" }, { use: "embed", name: "nomic-embed-text", size: "270 MB" }] });
  t.answer("GET /api/local-status", {});
  t.answer("GET /api/projects/Study", { ai_access: {} });
  t.answer("GET /api/projects/Study/queue", { kinds: [], waiting: 0 });
  t.answer("GET /api/projects/Study/agreement/plan?*", { kinds: [], problem: null, kept: [], plan: null });
  // the download of Settings, Documents (use "embed"), as App.pull_models ends it
  let state = "running";
  const job = () => ({ id: "j1", kind: "model-pull", state, progress: { model: "nomic-embed-text" },
    result: state === "done" ? { url: "http://127.0.0.1:11434", models: ["nomic-embed-text"], listed: { "nomic-embed-text": "nomic-embed-text:latest" }, chosen: { embed_backend: "ollama", embed_model: "nomic-embed-text:latest", embed_url: "" } } : null });
  t.answer("GET /api/jobs", () => ({ jobs: state === "running" ? [job()] : [] }));
  t.answer("GET /api/jobs/j1", () => job());
  await t.render("views/settings.js", "renderSettings", ["model"]);
  await t.settle(200);
  state = "done";
  await t.settle(1500);
  return t.toasts();
});
for (const [name, fetched] of [["the box for reading follows a download for search", "nomic-embed-text"], ["the box for reading follows its own download", "qwen3:8b"]]) await scenario(name, async (t) => {
  t.state();
  const url = "http://127.0.0.1:11434", ready = [], found = [];
  const info = { servers: [{ kind: "ollama", url, version: "0.9", chat_models: [], embedding_models: [] }], suggested: [{ use: "chat", name: "qwen3:8b", size: "5 GB" }] };
  const job = (state) => ({ id: "j1", kind: "model-pull", state, progress: {}, result: { url, models: [fetched], listed: { [fetched]: fetched + ":latest" }, chosen: null } });
  t.answer("GET /api/servers", info);
  t.answer("GET /api/jobs", { jobs: [job("running")] });
  t.answer("GET /api/jobs/j1", job("done"));
  const m = await t.module("views/local-model.js");
  document.getElementById("view").appendChild(m.localModelHelp(info, { embed: false, onReady: (r) => ready.push(r.chat), onFound: () => found.push(1) }));
  await t.settle(1500);
  const b = t.find(/^(Download|Set up)/);
  return { ready, found: found.length, button: !!b && !b.hidden };
});

// a log of 2,300 rows; the app gives at most 2,000 in one answer (gui/api_record.py)
const N = 2300, at = (i) => new Date(Date.parse("2026-11-11T10:00:00Z") - i * 60000).toISOString();
const slice = (path, row) => { const q = new URLSearchParams(path.split("?")[1]); const from = Number(q.get("offset") || 0), n = Math.min(2000, Number(q.get("limit")));
  return Array.from({ length: Math.max(0, Math.min(n, N - from)) }, (_, i) => row(from + i)); };
async function toTheEnd(t) {
  let presses = 0, more;
  while (presses < 20 && (more = t.find(/^Show more/))) { await t.click(more); await t.settle(10); presses += 1; }
  return { presses, rows: t.view.querySelectorAll(".log-entry").length, left: more ? t.text(more) : "" };
}
await scenario("the AI log to its end", async (t) => {
  t.state();
  t.answer("GET /api/projects/Study/ai-log?*", (b, path) => ({ total: N, people: [], providers: [], rows: slice(path, (i) => ({ at: at(i), task_id: `label:x:${i}`,
    person: null, provider: "anthropic", provider_title: "Anthropic", route: "Claude Code", model: "haiku", kind: "label", kind_words: "Profile", excerpts: 1, documents: 1, subject: null })) }));
  await t.render("views/ailog.js", "renderAiLog");
  return toTheEnd(t);
});
await scenario("the research log to its end", async (t) => {
  t.state();
  t.answer("GET /api/projects/Study/sharing?*", { items: [] });
  t.answer("GET /api/projects/Study/log?*", (b, path) => ({ total: N, groups: {}, group_names: {}, entries: slice(path, (i) => ({ entry_id: i, at: at(i), kind: "check-made", group: "checks", text: "Checked", mine: true })) }));
  await t.render("views/log.js", "renderLog");
  return toTheEnd(t);
});

await scenario("a colleague's folder that arrives after the dialog was opened", async (t) => {
  t.state({ settings: { your_name: "Anna" } });
  let there = false;
  t.answer("GET /api/cloud-folders", () => ({ folders: there ? [{ name: "OneDrive", path: "/Users/anna/OneDrive" }] : [], picker: false }));
  t.answer("GET /api/projects/Study/shared-folder/find", () => ({ found: there ? ["/Users/anna/OneDrive/Our project"] : [] }));
  const m = await t.module("views/team-setup.js");
  const ctx = { project: "Study", status: { folder: null, space: null, me: { name: "Anna" } }, setup: {}, refresh: async () => {} };
  const open = async () => { m.folderDialog(ctx, { joining: true }); await t.settle(50); return t.dialog(); };
  let d = await open();
  const first = t.allText(d.querySelector("#team-offers"));
  await t.click("Cancel", { within: d.querySelector(".dialog-actions") });
  there = true;
  d = await open();
  return { first, second: t.allText(d.querySelector("#team-offers")) };
});

await scenario("a sign-in that took more than a quarter of an hour", async (t) => {
  t.state();
  const m = await t.module("views/agent-setup.js");
  const ad = m.cliAdapter("codex");
  const status = { found: true, signed_in: false, connector: false };
  ad.read = async () => ({ status: { ...status } });
  ad.signIn = async () => ({ opened: true, window: "", command: "codex login" });
  m.agentSetupDialog(ad, { status: { ...status } }, {});
  await t.settle(10);
  const d = t.dialog(), step = () => d.querySelector(".guided-step[data-state=current]");
  await t.click(d.querySelector("#agent-sign-in-codex"));
  await t.settle(5000);
  const now = Date.now;
  Date.now = () => now() + 16 * 60 * 1000;                 // (t.settle moves the timers, not the date)
  await t.settle(5000);
  const says = t.text(step()), can = t.buttons(step()).filter((b) => /^Open/.test(b.label) && !b.disabled).map((b) => b.label);
  // opened again: it waits anew, and goes on by itself once the program says it is signed in
  if (!can.includes("Open the sign-in")) { Date.now = now; return { says, can, then: "" }; }
  await t.click(d.querySelector("#agent-sign-in-codex"));
  status.signed_in = true;
  await t.settle(5000);
  Date.now = now;
  return { says, can, then: t.text(step()) };
});
"""


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    return run_views(PROBE, tmp_path_factory.mktemp("reading_pages_setup"))


@needs_node
def test_a_team_that_could_not_be_read_is_not_said_to_be_no_team(page):
    r = page["the team could not be read"]
    assert "No team yet" not in r["first"] and "could not read" in r["first"], r
    assert "Goes to Ben at the next round" in r["again"], r


@needs_node
def test_a_refused_new_key_leaves_the_working_one(page):
    r = page["a wrong key in place of a working one"]
    assert "refused this key" in r["error"]
    assert r["kept"] == "sk-works", r
    r = page["a new key while the provider cannot be reached"]
    assert "could not be checked, so the one stored before stays. OpenAI cannot be reached." in r["error"]
    assert r["kept"] == "sk-works", r


@needs_node
def test_azures_key_is_not_kept_when_the_set_up_says_nothing_was_set_up(page):
    r = page["Azure: a deployment's name the app refuses"]
    assert "no spaces" in r["error"]
    assert r["kept"] is None or "Nothing has been set up yet" not in r["says"], r


@needs_node
def test_azures_settings_go_back_when_its_key_cannot_be_stored(page):
    r = page["Azure: the key that could not be stored"]
    assert "keychain did not answer" in r["error"]
    assert r["saved"] == r["before"] and r["puts"] == 2, r


@needs_node
def test_a_model_for_search_is_not_said_to_read_the_documents(page):
    said = page["the model for search by meaning, followed from Settings, AI"]
    assert not any("reads your documents now" in x for x in said), said


@needs_node
def test_a_box_for_reading_is_ready_only_after_its_own_model(page):
    r = page["the box for reading follows a download for search"]
    assert r["ready"] == [] and r["found"] >= 1 and r["button"], r
    assert page["the box for reading follows its own download"]["ready"] == ["qwen3:8b:latest"]


@needs_node
@pytest.mark.parametrize("log", ["the AI log to its end", "the research log to its end"])
def test_show_more_reaches_the_oldest_row(page, log):
    assert page[log]["rows"] == 2300 and not page[log]["left"], page[log]


@needs_node
def test_a_colleagues_folder_that_has_arrived_shows_when_the_dialog_opens_again(page):
    r = page["a colleague's folder that arrives after the dialog was opened"]
    assert "It then appears here." in r["first"]
    assert "Your colleague’s shared folder is here" in r["second"], r["second"]


@needs_node
def test_a_sign_in_can_be_opened_again_after_the_wait_ended(page):
    r = page["a sign-in that took more than a quarter of an hour"]
    assert "Stopped waiting for the sign-in" in r["says"]
    assert r["can"], r
    assert "Add ENLENS" in r["then"], r


def test_a_claude_key_not_to_be_remembered_leaves_none_on_the_computer(api, home):  # noqa: F811
    """The set-up: "Not ticked: the key is kept until you close ENLENS." """
    api("POST", "/api/settings/key", {"key": "sk-ant-old", "remember": True})
    st, r = api("POST", "/api/settings/key", {"key": "sk-ant-new", "remember": False})
    assert st == 200 and r["key"]["session"]
    assert home.stored_key() == "", "after a restart ENLENS uses the old key"
    api("POST", "/api/settings/key", {"key": "sk-ant-new", "remember": True})
    assert home.stored_key() == "sk-ant-new"


def test_a_stored_provider_key_is_replaced_only_once_the_provider_accepts_the_new_one(app_api, openai_server, monkeypatch):  # noqa: F811
    ask = app_api[0]
    srv, base = openai_server
    from enlens_claims.home import cloud_key as stored

    def points_to(url):
        monkeypatch.setitem(providers.TABLE, "openai", dataclasses.replace(providers.TABLE["openai"], base_url=url))

    def give(key):
        st, r = ask("POST", "/api/settings/provider-key", {"provider": "openai", "key": key})
        assert st == 200 and key not in json.dumps(r) and "good-key" not in json.dumps(r)
        return r

    points_to("http://127.0.0.1:9/v1")                        # nobody answers there: a first key is stored as given
    assert give("good-key")["stored"] is True and stored("openai") == "good-key"
    r = give("other-key")
    assert r["stored"] is False and r["problem"] and r["refused"] is False and stored("openai") == "good-key"
    points_to(base)
    r = give("wrong-key")
    assert r["stored"] is False and r["refused"] is True and stored("openai") == "good-key"
    srv.key = "newer-key"
    assert give("newer-key")["stored"] is True and stored("openai") == "newer-key"


def test_the_set_up_does_not_say_a_codebook_waits_for_share(team):  # noqa: F811
    _anna, ben = team
    with ben:
        codebooks.create(ben.ws, "energy", "Energy transitions")   # made in a team project; nobody pressed Share
    assert _state(ben, "energy")["state"] == "shared"
    js = (STATIC / "views" / "team-setup.js").read_text(encoding="utf-8")
    assert "until you press Share on it" not in js
    said = re.search(r'const WHAT_GOES = "([^"]*)"', js).group(1)
    assert "A codebook you make in the project once it has a team is shared as soon as it is made" in said
    assert js.count('" + WHAT_GOES') == 2               # the dialog of the folder and that of the ways to work together
