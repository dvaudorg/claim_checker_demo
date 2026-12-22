// The answers: every hypothesis checked in the project, newest first, with the checks still running or waiting their
// turn at the top. 0.17.0: no page of its own any more (it was Results): the Hypotheses page shows it under the box
// where hypotheses are written. Counts come from the API at the current strictness.
import { App, api, h, icon, replace, clear, showError, failedLoad, toast, fmt, statusBadge, P, debounce, emptyState, watchJob, latest, norm, TERMINAL, STATUS_SHORT, strictness, auditorName, strongerMark, helpMark, judgementIcon, onJobsChanged, button, link, input, workState , choice, lazyList, searchField, readsLine, notice, card, tag, jobFailed, aiButton, agentTitle } from "../lib.js";
import { ProgressPanel } from "./progress.js";
import { withAI } from "../features.js";

const ORDER = ["supported", "partially_supported", "contested", "contradicted", "uncertain", "unsupported", "no_passages", "not_checked", "failed", "waiting"];
const ONE_MODEL_NOTE = "Only one AI model is kept in memory at a time, so this takes a while.";
const CHECK_KINDS = ["check", "batch"];   // the jobs shown as rows at the top: a check, and a list being checked
const LOOK_AGAIN = 3000;                  // how often the running checks are looked at while there are any (ms)
// the filter chip of the answers that wait, by what they wait for: Claude Code, the local model, or both
const waitingWords = (n, local) => (!local ? STATUS_SHORT.waiting : local >= n ? "Waiting for your local model" : "Waiting to be read");
// 0.20.3: "3 of 3 hypotheses brought up to date · 1 answer changed, 1 with new evidence" (or "· nothing changed")
export function readNewAfter(r) {
  const a = (r && r.answers_changed) || 0, e = (r && r.evidence_changed) || 0;
  if (!r || !Array.isArray(r.hypotheses)) return "";
  const f = r.hypotheses.filter((x) => x && x.failed).length;   // hunt phase 1 (CHECKS-3): the AI's answers could not be used
  const bad = f ? `${f} could not be read` : "";
  if (!a && !e) return " · " + (bad || "nothing changed");
  return " · " + [a ? `${a} ${a === 1 ? "answer" : "answers"} changed` : "", e ? `${e} with new evidence` : "", bad].filter(Boolean).join(", ");
}
const READ_NEW_WORDS = { doing: "reading for hypothesis", done: "hypotheses brought up to date", after: readNewAfter };
// 0.20.3: the mark on a row the new documents changed (from the last time they were read, while the app runs)
export function newDocsMark(c) {
  if (!c || !c.changed || !c.before || !c.after) return null;
  const counts = (x) => `${x.supports} support, ${x.partly} partly, ${x.refutes} contradict`;
  const was = c.changed === "answer" ? `Was ${STATUS_SHORT[c.before.status] || c.before.status}, now ${STATUS_SHORT[c.after.status] || c.after.status}. ` : "";
  const title = `Reading the new documents changed this. ${was}Excerpts that count were ${counts(c.before)}; now ${counts(c.after)}.`;
  return h("span", { class: "it tag-new-docs", title }, icon("upload", { size: 11 }), c.changed === "answer" ? "answer changed" : "new evidence");
}
const UNFINISHED = new Set(["not_checked", "waiting"]);   // a check being made has its answer row from the start

// Draws the answers into `box` and returns { refresh, showBatch(id), stop }.
// `query`: the page's own (q, status, batch, job). `opts.following()`: the id of the check the page follows above the
// answers (its progress is shown there, so it is not a row here); `opts.onBatch(batch)`: the set shown changed (the
// page's Evidence map tab keeps it); `opts.write()`: puts the cursor where a hypothesis is written.
export async function answersList(box, query, opts = {}) {
  const project = App.project;
  let q = query.q || "", status = query.status || "", batch = query.batch || "";
  const threshold = App.settings().threshold ?? 0.6;
  const watchers = [];
  let rowsNow = [], countsNow = {}, running = [], drawn = false, stopped = false, timer = null;
  let following = null;     // hunt phase 1: the id of the job followed in jobBox (one at a time)
  let newDocs = new Map();  // 0.20.3: hyp_id -> what the last reading of the new documents changed (readNew result)
  let steps = null;         // the lazy list of the rows (0.18.1: lazyList): a table drawn again (a check changed) keeps as many as were shown
  const fresh = latest();   // the newest look at the answers: an older answer never draws over it

  const searchBox = searchField({ placeholder: "Find a hypothesis…", value: q, "aria-label": "Find a hypothesis" });
  const search = searchBox.input;
  const chips = h("div", { class: "chips" });
  const batchBanner = h("div", { hidden: !batch });
  const strictLine = h("p", { class: "muted small hist-strict-note" }, icon("sliders", { size: 12 }), ` Counting judgements the AI was at least ${Math.round(threshold * 100)}% sure of (${strictness(threshold)}), and every judgement of your own. `, link({ href: "#/settings/basics" }, "Change in Settings"));
  const actionsBox = card({ sm: true, as: "div", class: "hist-actions", hidden: true });
  const jobBox = h("div", { class: "section", hidden: true, "aria-label": "Progress" });
  const tableBox = h("div", { "aria-live": "polite", "aria-busy": "false" });
  replace(box,
    h("div", { class: "section-title" }, h("h2", { id: "answers-title" }, "Answers"), h("span", { class: "muted" }, "newest first")),
    h("div", { class: "filters" }, h("div", { class: "filters-top" }, searchBox), chips, batchBanner, strictLine, actionsBox),
    jobBox, tableBox);

  // Actions on the set shown: read the new documents, ask the second model.
  function drawActions(rows) {
    clear(actionsBox);
    const withNew = rows.filter((x) => x.docs_added_since > 0);
    const st = App.settings();   // 0.8: on Claude the auditor gives the second opinion
    const auditor = auditorName(st);
    const secondSet = auditor || (st.second_model || "").trim();
    const main = auditor ? "" : (st.ollama_model || st.openai_model || "").trim();
    const shown = batch ? "the set shown" : (q || status) ? "the answers shown" : "all answers";
    const n = rows.length;
    const bits = [];
    if (withNew.length) {
      const btn = aiButton({ kind: "main", sm: true }, `Read the new documents for ${withNew.length === n ? `all ${n}` : `${withNew.length} of these ${n}`}`);
      btn.addEventListener("click", () => runJob(btn, "read-new", `/api/projects/${P(project)}/read-new`, batch ? { batch } : (q || status) ? { hyp_ids: withNew.map((x) => x.hyp_id) } : {}, "Reading the new documents"));
      bits.push(h("div", { class: "hist-action" }, withAI(btn), h("span", { class: "muted small" }, `Documents were added since ${withNew.length === 1 ? "this check was" : "these checks were"} run. The AI reads only the new documents; the checks are not run again, so your reviews are kept.`)));
    }
    if (n) {
      const btn = aiButton({ sm: true, disabled: !secondSet || secondSet === main }, `Get a second opinion for ${shown}${batch || q || status ? ` (${n})` : ""}`);
      btn.addEventListener("click", () => runJob(btn, "second-opinion", `/api/projects/${P(project)}/second-opinion`, batch ? { batch } : { hyp_ids: rows.map((x) => x.hyp_id) }, "A second opinion: another model reads the excerpts"));
      // 0.13.3: one short line beside the button; the whole explanation is in its help mark
      const ready = secondSet && secondSet !== main;
      const why = `Another model (${secondSet || "the model for second opinions"}${auditor ? ", the auditor" : ""}) reads the excerpts already read, for comparison only: its judgements are shown beside the first AI's and never change an answer. Excerpts it has read are skipped.${auditor ? " A stronger model, which does replace the judgements, is asked for on each result." : ` ${ONE_MODEL_NOTE}`}`;
      bits.push(h("div", { class: "hist-action" }, withAI(btn), h("span", { class: "muted small" },
        ready ? ["For comparison only: the answers ", h("span", { class: "nowrap" }, "do not change. ", helpMark("About a second opinion", why))]
          : ["No model for second opinions is chosen yet: ", h("a", { href: "#/settings/second" }, "choose one in Settings"), "."])));
    }
    if (bits.length) bits.push(readsLine("the excerpts it needs"));
    actionsBox.hidden = !bits.length;
    bits.forEach((b) => actionsBox.appendChild(b));
  }

  async function runJob(btn, kind, path, body, title) {
    btn.disabled = true;
    try {
      const r = await api("POST", path, body);
      followJob(r.job.id, title, kind);
    } catch (e) {
      if (e.status === 400 && kind === "second-opinion") toast(e.message, "warn", { action: { href: "#/settings/second", text: "Choose a model for second opinions in Settings" } }); else showError(e);
      btn.disabled = false;
    }
  }

  function followJob(jobId, title, kind) {
    // hunt phase 1: a second press of "Read the new documents" (or a second opinion) while it runs gets the same job
    // back from the app: it is followed once, so it ends with one toast
    if (following === jobId) return;
    following = jobId;
    const panel = new ProgressPanel({ title, steps: kind === "second-opinion" ? ["grade"] : null, batchWords: kind === "read-new" ? READ_NEW_WORDS : null });
    replace(jobBox, h("div", { class: "section-title" }, h("h2", {}, title), h("span", { class: "muted" }, "you can leave this page; it continues")), panel.el);
    jobBox.hidden = false;
    const w = watchJob(jobId, (job) => panel.update(job));
    watchers.push(w);
    w.promise.then(async (job) => {
      if (following === jobId) following = null;
      const st = jobBox.querySelector(".section-title h2"); if (st) st.textContent = job.state === "done" ? "Done" : job.state === "cancelled" ? "Stopped" : "Did not work";
      const sub = jobBox.querySelector(".section-title > .muted"); if (sub) sub.remove();   // it has ended: nothing continues
      if (job.state === "done") {
        const r = job.result || {};
        if (job.kind === "read-new") {
          const hs = r.hypotheses || [];
          keepNewDocs(r);
          // hunt phase 1 (CHECKS-3): where the AI's answers could not be used, nothing was kept and the documents wait
          const bad = hs.filter((x) => x.failed).length, good = hs.length - bad;
          const n = hs.filter((x) => !x.failed).reduce((s, x) => s + (x.passages || 0), 0);
          const badLine = bad ? `For ${bad} ${bad === 1 ? "answer" : "answers"} the new documents could not be read: the AI's answers could not be used, even after three tries. They are still listed as added since; read them again later, or choose another AI model in Settings.` : "";
          toast(good ? `The new documents were read for ${good} ${good === 1 ? "answer" : "answers"}: ${n} more ${n === 1 ? "excerpt" : "excerpts"} read. Reviews are kept.${badLine ? " " + badLine : ""}` : badLine, bad ? "warn" : "ok", { ttl: bad ? 12000 : 6000 });
        } else if (job.kind === "second-opinion") {
          toast(r.graded ? `The second opinion is in for ${r.hypotheses || 0} ${r.hypotheses === 1 ? "answer" : "answers"}. Where it differs from the first AI, the answer is tagged below; the answers are unchanged.` : "Every excerpt of these answers already has a second opinion: nothing new to read.", "ok", { ttl: 6000 });
        } else if (job.kind === "more" && r.hyp_id) {
          const n = r.passages || 0;
          toast(`${n} more ${n === 1 ? "excerpt was" : "excerpts were"} read for this answer.`, "ok", { ttl: 6000, action: { href: `#/h/${encodeURIComponent(r.hyp_id)}`, text: "Open the answer" } });
        }
      } else if (job.state === "error") jobFailed(job);
      await refresh();
    }).catch((e) => {
      // hunt phase 1 (PAGESA-6): the app no longer reports on the job (it started again, or does not answer): said in
      // its box, which no longer shows it running with its Stop; the answers are looked at again
      if (following === jobId) following = null;
      failedLoad(jobBox, { message: `${title}: the app no longer reports on this work, so how it ended is not known here: ${String((e && e.message) || "no answer").replace(/\.?\s*$/, ".")} The answers below are as the app has them now.` });
      refresh().catch(() => {});
    });
  }

  function keepNewDocs(r) { newDocs = new Map(((r && r.hypotheses) || []).filter((d) => d.changed).map((d) => [d.hyp_id, d])); }

  // 0.17.0: the page is Hypotheses; the filters are kept in its address (a reload or a link shows the same answers)
  const syncHash = () => {
    const qs = new URLSearchParams();
    if (q) qs.set("q", q); if (status) qs.set("status", status); if (batch) qs.set("batch", batch);
    const s = qs.toString();
    history.replaceState(null, "", "#/hypotheses" + (s ? "?" + s : ""));
  };

  // The checks of this project still running or waiting their turn (the one the page follows above too: its answer
  // row is left out while its progress is shown there).
  async function runningChecks() {
    try {
      const jobs = (await api("GET", "/api/jobs")).jobs || [];
      return jobs.filter((j) => j.project === project && CHECK_KINDS.includes(j.kind) && !TERMINAL.has(j.state));
    } catch (_) { return running; }
  }

  async function refresh() {
    syncHash();
    if (opts.onBatch) opts.onBatch(batch);
    tableBox.setAttribute("aria-busy", "true");
    const qs = new URLSearchParams({ threshold: String(threshold) });
    if (q) qs.set("q", q); if (status) qs.set("status", status); if (batch) qs.set("batch", batch);
    const mine = fresh();
    let r, now;
    try { [r, now] = await Promise.all([api("GET", `/api/projects/${P(project)}/hypotheses?${qs}`), runningChecks()]); } catch (e) { if (!mine()) return; failedLoad(tableBox, e); tableBox.setAttribute("aria-busy", "false"); return; }
    if (stopped || !mine()) return;
    running = now;
    rowsNow = r.hypotheses || [];
    countsNow = r.counts || {};
    drawChips(countsNow, r.waiting_local || 0);
    drawBatch(rowsNow);
    drawActions(rowsNow);
    drawTable();
    tableBox.setAttribute("aria-busy", "false");
    lookLater();
  }

  // While checks run, look again now and then: a row that is gone has become an answer.
  async function lookAtRunning() {
    if (stopped || !drawn) return;
    const before = running.map((j) => `${j.id}:${j.state}:${j.on_hold}`).join(",");
    const now = await runningChecks();
    if (stopped) return;
    const ended = running.some((j) => !now.find((x) => x.id === j.id));
    running = now;
    if (ended) { await refresh(); return; }
    if (now.map((j) => `${j.id}:${j.state}:${j.on_hold}`).join(",") !== before) drawTable();
    lookLater();
  }
  function lookLater() {
    if (timer) clearTimeout(timer);
    timer = running.length && !stopped ? setTimeout(lookAtRunning, LOOK_AGAIN) : null;
  }
  const offJobs = onJobsChanged(() => { lookAtRunning(); });

  // `local`: how many of the answers that wait wait for the local model (the chip says who they wait for)
  function drawChips(counts, local = 0) {
    clear(chips);
    chips.hidden = !!batch;   // the counts cover the whole project, not one set
    const total = Object.values(counts).reduce((a, b) => a + b, 0);
    // a filter of the list: a choice (docs/DESIGN.md, Choices), each answer with its icon and the rows it would show;
    // the chosen one pressed again shows all
    const options = [["", "All", total], ...ORDER.filter((k) => counts[k] || status === k)
      .map((k) => [k, [judgementIcon(k, 12), h("span", {}, k === "waiting" ? waitingWords(counts[k] || 0, local) : STATUS_SHORT[k] || k)], counts[k] || 0])];
    chips.appendChild(choice({ label: "Show the answers that are", filter: true, value: status, options,
      onPick: (k) => { status = status === k ? "" : k; steps = null; refresh(); } }));
  }

  function drawBatch(rows) {
    batchBanner.hidden = !batch;
    // the set is a place: its one way out is a back link to the whole list, the same on the map (DESIGN 4.12, 6)
    if (batch) replace(batchBanner, notice({ kind: "info", icon: "list-checks" }, h("p", {}, `Showing the ${rows.length} ${rows.length === 1 ? "hypothesis" : "hypotheses"} of one set checked together. `, link({ kind: "back", href: "#/hypotheses" }, "Show all answers"))));
  }

  // A check still running, or waiting for the one before it: a row that opens its progress.
  function jobRow(j) {
    const href = `#/hypotheses?job=${encodeURIComponent(j.id)}`;
    const waiting = j.state === "queued" || j.on_hold;
    const many = j.kind === "batch";
    const badge = waiting
      ? workState("waiting", "Waiting its turn")
      : workState("running", "Checking…");
    if (waiting) badge.title = j.on_hold ? `Its tasks wait in the queue for ${agentTitle()}.` : "Another check is using the AI: this one starts when it is done.";
    return h("tr", { class: "row-link hyp-job-row", onClick: (e) => { if (e.target.closest("a")) return; location.hash = href; } },
      h("td", { class: "hyp-cell" }, link({ kind: "title", serif: true, href }, many ? `A list of ${j.title}` : j.title),
        many ? h("div", { class: "hyp-meta" }, h("span", { class: "it" }, icon("list-checks", { size: 11 }), "checked one after the other")) : null),
      h("td", { "data-label": "Answer", class: "verdict-cell" }, badge),
      h("td", { "data-label": "Excerpts that count" }, h("span", { class: "muted small" }, "not read yet")),
      h("td", { "data-label": "Checked", class: "small muted nowrap" }, waiting ? "" : `for ${fmt.secs(j.seconds)}`));
  }

  function drawTable() {
    drawn = true;
    clear(tableBox);
    // a check being made already has its answer row ("Not finished yet", or waiting for Claude Code): while it runs,
    // its row up here (or its progress above) stands for it, so it is not shown twice. A job's title is the start of
    // its hypothesis.
    const checking = running.filter((j) => j.kind === "check").map((j) => norm(j.title)).filter(Boolean);
    const rows = rowsNow.filter((x) => !(UNFINISHED.has(x.status) && checking.some((t) => norm(x.text || x.claim).startsWith(t))));
    const skip = opts.following ? opts.following() : null;
    const jobs = batch || status || q ? [] : running.filter((j) => j.id !== skip);   // the rows of running checks belong to the whole list
    if (!rows.length && !jobs.length) {
      const any = Object.values(countsNow).some((n) => n);
      tableBox.appendChild(any ? emptyState("search-x", "Nothing matches", "Try other words, or show all answers.", button({ onClick: () => { q = ""; status = ""; batch = ""; search.value = ""; steps = null; refresh(); } }, "Show all answers"))
        : emptyState("history", "No answers yet", "Write a hypothesis above and check it: its answer appears here, with the quotes.", opts.write ? button({ onClick: () => opts.write() }, icon("flask", { size: 14 }), "Write a hypothesis") : null));
      return;
    }
    const tbody = h("tbody", {}, jobs.map(jobRow));
    const table = h("table", { class: "table hist-table table-responsive" },
      h("thead", {}, h("tr", {}, h("th", { scope: "col" }, "Hypothesis"), h("th", { scope: "col" }, "Answer"), h("th", { scope: "col" }, "Excerpts that count"), h("th", { scope: "col" }, "Checked"))),
      tbody);
    // a project of hundreds of answers draws the first rows at once and the rest as the table scrolls into view (0.18.1:
    // lazyList, whose footer says how many are shown); the running checks stay at the top, drawn whole. The rows are
    // all here: the actions above work on every answer shown, so the list is paged in the page, not by the server.
    const keep = steps ? steps.shown() : 0;
    steps = lazyList({ items: rows, render: answerRow, list: tbody, pageSize: 120, firstSize: Math.max(60, keep), noun: ["answer", "answers"] });
    tableBox.appendChild(h("div", { class: "table-wrap" }, table));
    tableBox.appendChild(steps.footer);
    tableBox.appendChild(h("p", { class: "muted small hist-count-line" }, `${rows.length} ${rows.length === 1 ? "answer" : "answers"}${jobs.length ? `; ${jobs.length} still being checked` : ""}`));
  }

  // One finished (or unfinished) answer as a table row.
  function answerRow(x) {
    const href = `#/h/${encodeURIComponent(x.hyp_id)}`;
    return h("tr", { class: "row-link", onClick: (e) => { if (e.target.closest("a")) return; location.hash = href; } },
      h("td", { class: "hyp-cell" }, link({ kind: "title", serif: true, href }, x.text || x.claim),
        h("div", { class: "hyp-meta" }, x.code ? h("span", { class: "it" }, icon("star", { size: 11 }), `${x.code_label || "code"} ${x.code}`) : null,
          x.parts > 1 ? h("span", { class: "it" }, icon("split", { size: 11 }), `checked in ${x.parts} parts`) : null,
          x.batch_id ? h("span", { class: "it" }, icon("list-checks", { size: 11 }), "part of a set") : null,
          x.clash ? tag({ kind: "attention", title: "There are two versions of this check: this one came in beside the other, so nothing was lost. Open it to compare." }, `sync clash · ${x.clash.name === "you" ? "your" : `${x.clash.name}’s`} version`) : null,
          x.to_review ? h("span", { class: "it to-review" }, icon("eye", { size: 11 }), `${x.to_review} to review`) : null,
          x.corrected ? h("span", { class: "it corrected" }, icon("note", { size: 11 }), `${x.corrected} changed by you`) : null,
          x.docs_added_since ? h("span", { class: "it tag-new-docs", title: `${x.docs_added_since} ${x.docs_added_since === 1 ? "document was" : "documents were"} added to the project after this check; open the answer to have the AI read them` }, icon("upload", { size: 11 }), `${x.docs_added_since} ${x.docs_added_since === 1 ? "document" : "documents"} added since`) : null,
          newDocsMark(newDocs.get(x.hyp_id)),
          // 0.20.3: shorter words (the attention tag, as the design guide asks for a needs-you mark)
          x.disagreements ? tag({ kind: "attention", title: `A second opinion (another AI model, for comparison only) judged ${x.disagreements} ${x.disagreements === 1 ? "excerpt" : "excerpts"} differently from the first AI. The answer is unchanged: open it and read them yourself.` }, `2nd opinion differs: ${x.disagreements}`) : null,
          x.note ? h("span", { class: "it", title: x.note }, icon("note", { size: 11 }), "has notes") : null)),
      h("td", { "data-label": "Answer", class: "verdict-cell" }, statusBadge(x.status, { short: true, text: x.status_text || undefined }), " ", strongerMark(x.status_before_stronger, {}, { compact: true, plain: true }),
        x.ended_why ? h("div", { class: "muted small hist-any-line" }, x.ended_why) : null,
        x.status_any && x.status_any !== x.status ? h("div", { class: "muted small hist-any-line" }, "If the uncertain judgements counted too: ", STATUS_SHORT[x.status_any] || x.status_any) : null),
      h("td", { "data-label": "Excerpts that count" }, evidenceCell(x)),
      h("td", { "data-label": "Checked", class: "small muted nowrap", title: fmt.date(x.created_at) }, fmt.dateShort(x.created_at)));
  }

  search.addEventListener("input", debounce(() => { q = search.value.trim(); steps = null; refresh(); }, 250));
  await refresh();
  // a job started here earlier (or from the jobs list) and still running: follow it. Looking for more evidence is
  // started on a result page and followed there; here only when the jobs list sends it (?job=)
  try {
    const titles = { "read-new": "Reading the new documents", "second-opinion": "A second opinion: another model reads the excerpts", more: "Looking for more evidence" };
    const jobs = (await api("GET", "/api/jobs")).jobs || [];
    // 0.20.3: the marks of the last time the new documents were read, while the app has that job
    const lastRead = jobs.find((j) => j.project === project && j.kind === "read-new" && j.state === "done");
    if (lastRead) { keepNewDocs((await api("GET", `/api/jobs/${P(lastRead.id)}`)).result); if (newDocs.size && !stopped) drawTable(); }
    const mine = query.job ? jobs.find((j) => j.id === query.job) : null;
    const runningJob = mine && titles[mine.kind] ? mine : jobs.find((j) => j.project === project && titles[j.kind] && j.kind !== "more" && !TERMINAL.has(j.state));
    if (runningJob) {
      if (TERMINAL.has(runningJob.state)) { if (query.job) { const full = await api("GET", `/api/jobs/${P(runningJob.id)}`); const panel = new ProgressPanel({ title: titles[full.kind], steps: full.kind === "second-opinion" ? ["grade"] : null }); replace(jobBox, h("div", { class: "section-title" }, h("h2", {}, full.state === "done" ? "Done" : "Stopped"), h("span", { class: "muted" }, titles[full.kind])), panel.el); panel.update(full); jobBox.hidden = false; } }
      else followJob(runningJob.id, titles[runningJob.kind], runningJob.kind);
    }
  } catch (_) { /* ignore */ }

  return {
    refresh,
    // the answers of one list checked together (the summary of a list just checked links here)
    showBatch(id) { batch = id || ""; q = ""; status = ""; search.value = ""; steps = null; return refresh(); },
    stop() { stopped = true; if (timer) clearTimeout(timer); offJobs(); watchers.forEach((w) => w.stop()); },
  };
}

function evidenceCell(x) {
  const n = (x.supports || 0) + (x.partly || 0) + (x.refutes || 0);
  const unc = x.uncounted || 0;
  if (!n && x.status === "waiting") return h("span", { class: "muted small" }, x.passages_read ? `${x.passages_read} chosen, not read yet` : "not read yet");
  if (!n) return h("span", { class: "muted small" }, unc ? `none; ${unc} too uncertain to count` : `none in ${x.passages_read || 0} read`);
  // counts of excerpts, in words with the grade's icon, grey: a judgement's colour belongs to its pill (DESIGN.md 3.1)
  const c = (k, grade, word) => k ? h("span", { class: "it", title: `${k} ${k === 1 ? "excerpt" : "excerpts"} ${word}` }, judgementIcon(grade, 12), `${k} ${word}`) : null;
  return h("span", { class: "ev-counts" }, c(x.supports, "supports", "support"), c(x.partly, "partially_supports", "partly"), c(x.refutes, "refutes", "contradict"),
    unc ? h("span", { class: "muted" }, `${unc} too uncertain`) : null);
}
