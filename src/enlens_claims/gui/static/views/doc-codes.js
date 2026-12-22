// A document's page, the Codes panel: which codes of a codebook the document addresses, with the labels, a way to add one
// and the keyword search. doc-page.js builds the panel and hands it the page's `ctx`.
import { api, h, icon, replace, clear, toast, showError, fmt, P, emptyState, certainty, textPositions, cpLength,
  session, plural, shortTitle, cap, runningJob, button, link, notice, card, tag, input, select, fold, inset } from "../lib.js";
import { jobCard } from "./progress.js";
import { aiLabelCard, startKeywordPass, keywordLabel, SOURCE_WORDS } from "./profile.js";
import { RELEVANCE_WORDS, DIRECTION_WORDS, byWords, choseBefore, isYours, mixedChip, mixedFilter, undoLabel, voiceWords, whose, whoWords } from "./mixed.js";
import { stillRunning, norm } from "./doc-shared.js";

// ---- Codes (F2)
export function codesPanel(ctx) {
  const { query, docBase, keepUrl, project, watchers, docId, base, jumpTo, paint } = ctx;
  const el = h("section", { class: "dv-panel", "aria-labelledby": "dv-codes-h" });
  const head = h("div");
  const jobBox = h("div", { hidden: true });
  const aiBox = h("div");
  const addBox = h("div");
  const listBox = h("div", { "aria-live": "polite", "aria-busy": "false" });
  el.append(h("h2", { id: "dv-codes-h", class: "dv-panel-title" }, "Codes"), head, jobBox, addBox, listBox, aiBox);
  let prof = null, fws = null, codeItems = null, ai = null, aiFw = null, missingFw = null;
  const open = new Set(query.code ? [query.code] : []);
  const all = new Set();      // codes whose every passage is shown
  let mixedOnly = query.mixed === "1";   // the filter: only the labels people chose differently for
  const mixedOpened = new Set();   // the codes the filter opened: closed again with it
  let marks = [];             // the passages of the open codes, marked in the text
  const passages = new Map(); // passage_id -> Promise of {start, text}

  let loads = 0;   // of two readings of the codes on their way, only the later asked is shown, whichever arrives last
  async function load() {
    const mine = ++loads;
    listBox.setAttribute("aria-busy", "true");
    let got;
    try {
      try { got = await api("GET", `${docBase}/profile?framework=${encodeURIComponent(ctx.framework)}`); }
      catch (e) {   // M2: a codebook kept in another project (or gone): the SDG targets, with a one-line note
        if (mine !== loads || ctx.framework === "sdg" || !/^Unknown framework/.test(e.message || "")) throw e;
        missingFw = ctx.framework; ctx.framework = "sdg"; open.clear();
        got = await api("GET", `${docBase}/profile?framework=sdg`);
      }
    }
    catch (e) { if (mine !== loads) return; listBox.setAttribute("aria-busy", "false"); replace(listBox, notice({ kind: "error", live: false }, h("p", {}, e.message))); return; }
    if (mine !== loads) return;
    prof = got;
    listBox.setAttribute("aria-busy", "false");
    // a goal from the profile grid (?code=7): open its targets
    for (const c of [...open]) if (!prof.codes.some((x) => x.code === c)) { open.delete(c); for (const x of prof.codes) if (x.group === c) open.add(x.code); }
    if (!prof.mixed) mixedOnly = false;
    if (mixedOnly && !mixedOpened.size) openMixed();   // (a link to the Mixed labels)
    draw();
    refreshMarks();
  }
  const shownOf = (c) => (mixedOnly ? c.items.filter((it) => it.mixed) : c.items);
  function openMixed() { for (const c of prof.codes) if (c.mixed && !open.has(c.code)) { open.add(c.code); mixedOpened.add(c.code); } }
  function pickMixed(on) {
    mixedOnly = on;
    if (on) openMixed();
    else { for (const c of mixedOpened) open.delete(c); mixedOpened.clear(); }
    keepUrl(); draw(); refreshMarks();
    const b = listBox.querySelector(`.mixed-filter [data-value="${on ? "mixed" : "all"}"]`);
    if (b) b.focus();
  }

  // hunt phase 1 (the redraw sweep): the codes are read again when the AI's labelling or the keyword pass ends, and the
  // list is drawn anew; a label's open *Change how it applies* closed with the note typed in it and the choice made,
  // and the field lost the keyboard's focus. What is open and typed there is carried over, by the label's id.
  function changesInUse() {
    const out = new Map();
    for (const li of listBox.querySelectorAll("[data-lid]")) {
      const f = li.querySelector(".judge-diff");
      if (!f || !f.open) continue;
      const note = li.querySelector(".dv-decide-row input");
      out.set(li.dataset.lid, { note: note ? note.value : null, radios: [...li.querySelectorAll(".judge-diff input[type=radio]")].filter((x) => x.checked).map((x) => [x.name, x.value]),
        caret: note && document.activeElement === note ? [note.selectionStart, note.selectionEnd] : null });
    }
    return out;
  }
  function changesBack(was) {
    for (const [lid, w] of was) {
      const li = [...listBox.querySelectorAll("[data-lid]")].find((x) => x.dataset.lid === lid);
      const f = li && li.querySelector(".judge-diff");
      if (!f) continue;
      f.open = true;
      for (const [name, value] of w.radios) for (const x of f.querySelectorAll("input[type=radio]")) if (x.name === name) x.checked = x.value === value;
      const note = li.querySelector(".dv-decide-row input");
      if (note && w.note !== null) note.value = w.note;
      if (note && w.caret) { note.focus({ preventScroll: true }); if (w.caret[0] != null) note.setSelectionRange(w.caret[0], w.caret[1]); }
    }
  }
  function draw() {
    const was = changesInUse();
    drawList();
    changesBack(was);
  }
  function drawList() {
    const fwName = prof.framework_title || ctx.framework;
    const label = prof.code_label || "code";
    const sel = select({ sm: true, id: "dv-fw" }, (fws || [{ name: ctx.framework, title: fwName }]).map((f) => h("option", { value: f.name, selected: f.name === ctx.framework }, f.title || f.name)));
    sel.addEventListener("change", async () => { ctx.framework = sel.value; missingFw = null; open.clear(); keepUrl(); await load(); const again = document.getElementById("dv-fw"); if (again) again.focus(); });
    replace(head, h("div", { class: "dv-fw" }, h("label", { class: "field-label", for: "dv-fw" }, "Codebook"), sel));
    clear(listBox);
    if (missingFw) listBox.appendChild(notice({ kind: "attention", class: "dv-status-notice" },
      h("p", {}, `The codebook “${missingFw}” is kept in another project, so the SDG targets are shown. Codebooks › Keep it with all my projects makes it available everywhere.`)));
    const p1 = prof.pass1 || {};
    const some = (prof.codes || []).length > 0;   // (what people labelled is there before any keyword is looked for)
    if (!p1.done) {
      clear(aiBox); ai = null; aiFw = null;
      const find = button({ kind: some ? undefined : "main", sm: true, onClick: (e) => startKeywordPass(project, ctx.framework, jobBox, watchers, (job) => { if (job.state === "done") jobBox.hidden = true; load(); }, e.currentTarget) }, icon("tag", { size: 13 }), "Find the codes by keywords");
      if (jobBox.hidden) listBox.appendChild(some ? notice({ kind: "attention", class: "dv-status-notice" }, h("div", {}, h("p", {}, `Only what people labelled is shown: the ${label}s of “${fwName}” were not looked for by keywords yet.`), find))
        : emptyState("tag", "No codes found yet", `The app first finds the ${label}s of “${fwName}” in every passage of the project by their keywords. It takes seconds and runs on this computer.`, find));
      if (!some) return;
    }
    if (p1.stale && jobBox.hidden) listBox.appendChild(notice({ kind: "attention", class: "dv-status-notice" },
      h("div", {}, h("p", {}, "Documents were added or removed since the codes were found, so this profile may be out of date."),
        button({ sm: true, class: "dv-find-again-btn", onClick: (e) => startKeywordPass(project, ctx.framework, jobBox, watchers, (job) => { if (job.state === "done") jobBox.hidden = true; load(); }, e.currentTarget) }, icon("refresh", { size: 13 }), "Find them again"))));
    const codes = prof.codes || [];
    const counting = codes.filter((c) => c.items.some((it) => it.counts !== false));   // (a label rejected here is listed only while it is Mixed)
    const labelled = new Set(codes.flatMap((c) => c.items.filter((it) => it.counts !== false).map((it) => it.passage_id))).size;
    const provisional = codes.some((c) => c.items.some((it) => it.provisional));
    listBox.appendChild(h("p", { class: "dv-sum" }, counting.length
      ? [h("strong", {}, `${plural(counting.length, label)}`), ` in ${plural(labelled, "passage")} of ${fmt.num(prof.passages)} (${Math.round((labelled / Math.max(1, prof.passages)) * 100)}%).`]
      : `No ${label} counts in this document yet.`));
    listBox.appendChild(h("p", { class: "muted small dv-codes-help" },
      prof.read_by_model ? `The AI has read ${plural(prof.read_by_model, "passage")} of this document. ` : "The AI has not read this document yet. ",
      provisional ? [tag({ kind: "attention" }, "provisional"), " codes were found by keywords", p1.meaning_model ? " or meaning" : "", " and wait for the AI or you."] : ""));
    if (codes.length) {
      const filter = mixedFilter({ label: "Show the labels", all: codes.reduce((n, c) => n + c.items.length, 0), count: prof.mixed, on: mixedOnly, onPick: pickMixed });
      if (filter) listBox.appendChild(filter);
      listBox.appendChild(h("ol", { class: "dv-codes" }, (mixedOnly ? codes.filter((c) => c.mixed) : codes).map(codeNode)));
      listBox.appendChild(h("p", { class: "muted small" }, "Ranked by the number of passages. The strip shows where in the document each code occurs. Open a code to see its passages and why each was labelled."));
    }
    if (p1.done && aiFw !== ctx.framework) {
      aiFw = ctx.framework;
      const key = `label-job:${project}:${docId}`;
      ai = aiLabelCard({ project, framework: ctx.framework, docIds: [docId], watchers, compact: true, onStart: (id) => session(key, { id }), onEnd: () => load() });
      replace(aiBox, ai.el);
      stillRunning(key).then((j) => { if (j && ai) ai.follow(j.id); });
    }
  }

  function pagesText(pages, n) {
    const out = [];
    for (let i = 0; i < pages.length; i++) {
      let j = i;
      while (j + 1 < pages.length && pages[j + 1] === pages[j] + 1) j++;
      out.push(j > i ? `${pages[i]}–${pages[j]}` : String(pages[i]));
      i = j;
    }
    return `${pages.length === 1 ? "page" : "pages"} ${out.join(", ")}${n ? ` of ${n}` : ""}`;
  }

  function codeNode(c) {
    const isOpen = open.has(c.code), counts = c.items.some((it) => it.counts !== false);
    const n = prof.n_pages;
    const share = c.share < 0.01 ? "under 1%" : `${Math.round(c.share * 100)}%`;
    const allProv = c.items.every((it) => it.provisional);
    const ticks = n && c.pages.length ? c.pages.map((pg) => ((pg - 0.5) / n) * 100) : c.positions;
    const whereText = n && c.pages.length ? pagesText(c.pages, n) : `at ${c.positions.map((x) => `${x}%`).join(", ")} of the text`;
    const strip = h("div", { class: "dv-strip", role: "img", "aria-label": `Where: ${whereText}`, title: `Where: ${whereText}. Click to go there.`,
      onClick: (e) => {
        const r = e.currentTarget.getBoundingClientRect();
        const x = ((e.clientX - r.left) / Math.max(1, r.width)) * 100;
        const pos = (it) => (n && it.page ? ((it.page - 0.5) / n) * 100 : it.position_pct || 0);
        const best = [...c.items].sort((a, b) => Math.abs(pos(a) - x) - Math.abs(pos(b) - x))[0];
        if (best) jumpItem(best);
      } }, ticks.map((t) => h("span", { class: "dv-tick", style: { left: `${Math.max(0, Math.min(100, t))}%` } })));
    const headBtn = h("button", { class: "dv-code-head", type: "button", "aria-expanded": isOpen ? "true" : "false", dataset: { code: c.code },
      onClick: () => { if (open.has(c.code)) open.delete(c.code); else open.add(c.code); draw(); refreshMarks(); const b = listBox.querySelector(`.dv-code-head[data-code="${CSS.escape(c.code)}"]`); if (b) b.focus(); } },
      h("span", { class: "dv-code-id" }, c.code),
      h("span", { class: "dv-code-main" }, h("span", { class: "dv-code-desc" }, c.description || c.code),
        h("span", { class: "dv-code-n" }, counts ? `${plural(c.passages, "passage")} · ${share} of the document` : "does not count here", c.main ? ` · main topic in ${c.main}` : "", allProv ? " · " : "", allProv ? tag({ kind: "attention" }, "provisional") : null, c.mixed ? ` · ${c.mixed} Mixed` : "")),
      icon(isOpen ? "chevron-up" : "chevron-down", { size: 14 }));
    const li = h("li", { class: "dv-code" + (isOpen ? " dv-open" : "") }, headBtn, strip);
    if (isOpen) {
      const of = shownOf(c), items = all.has(c.code) ? of : of.slice(0, 12);
      li.appendChild(h("ul", { class: "dv-items" }, items.map((it) => itemNode(c, it))));
      if (of.length > items.length) li.appendChild(button({ kind: "quiet", sm: true, onClick: () => { all.add(c.code); draw(); } }, icon("chevron-down", { size: 13 }), `Show all ${of.length} passages`));
    }
    return li;
  }

  function itemNode(c, it) {
    const chips = [tag({ icon: it.source === "person" ? "user" : null }, it.source === "person" ? `added ${byWords(it.added_by)}` : SOURCE_WORDS[it.source] || it.source)];
    if (it.provisional) chips.push(tag({ kind: "attention", title: "Found without the AI. It counts until the AI has read this passage (or you decide)." }, "provisional"));
    const since = choseBefore(it);
    if (since) chips.push(tag({ icon: "user" }, `${whoWords(it.chosen_by)}: ${voiceWords(it, prof.directional)}`));
    else if (it.source === "model" || it.source === "person" || it.decision === "change") {
      if (it.relevance) chips.push(tag({}, RELEVANCE_WORDS[it.relevance] || it.relevance));
      if (prof.directional && it.direction && it.direction !== "not_stated") chips.push(tag({}, DIRECTION_WORDS[it.direction] || it.direction));
    }
    if (it.source === "model" && it.confidence !== null && it.confidence !== undefined) { const ce = certainty(it.confidence); chips.push(h("span", { class: `cert cert-${ce.word}`, title: ce.long }, `AI certainty: ${ce.word} (${Math.round(it.confidence * 100)}%)`)); }
    const by = it.decided_by;
    if (it.decision === "accept" && !since) chips.push(tag({ icon: "user" }, isYours(by) ? "you agree" : `${whoWords(by)} agrees`));
    else if (it.decision === "change") chips.push(tag({ icon: "user" }, `changed by ${whoWords(by)}`));
    if (it.counts === false) chips.push(tag({ icon: "x", title: "This label does not count in this copy. It is listed while it is Mixed." }, `rejected by ${whoWords(by)}`));
    if (it.mixed) chips.push(mixedChip(it.mixed, { directional: prof.directional }));
    const why = [];
    if (it.quote) why.push(h("p", { class: "dv-quote serif" }, h("mark", { class: "dv-code-mark" }, it.quote)));
    if (it.source === "model" && it.reason) why.push(h("p", { class: "dv-why" }, h("span", { class: "muted" }, "The AI's reason: "), it.reason));
    else if (it.source === "person") { if (it.reason || isYours(it.added_by)) why.push(h("p", { class: "dv-why" }, h("span", { class: "muted" }, `${whose(it.added_by)} note: `), it.reason || "added by you")); }
    else {
      const bits = [];
      if ((it.matched || []).length) bits.push(h("span", {}, h("span", { class: "muted" }, "Matched words: "), it.matched.map((w, i) => [i ? ", " : "", h("b", {}, w)])));
      else if (it.reason && !it.similarity) bits.push(h("span", {}, it.reason));
      if (it.similarity !== null && it.similarity !== undefined) bits.push(h("span", {}, h("span", { class: "muted" }, bits.length ? " · close in meaning" : "Close in meaning to the code's text"), ` (similarity ${Number(it.similarity).toFixed(2)})`));
      why.push(h("p", { class: "dv-why found-words" }, it.source === "both" ? h("strong", {}, "Keywords and meaning agree. ") : null, bits));
    }
    if (it.note && it.source !== "person") why.push(h("p", { class: "dv-note small" }, h("span", { class: "muted" }, `${whose(by)} note: `), h("span", { class: "serif" }, it.note)));
    const where = link({ kind: "jump", class: "dv-loc", title: "Show it in the text", onClick: () => jumpItem(it) }, icon("eye", { size: 12 }), cap(it.location || (it.page ? `page ${it.page}` : "show in the text")));
    return inset({ as: "li", tentative: !!it.provisional, class: "dv-item" + (it.decision && isYours(by) ? " ev-yours" : ""), dataset: { lid: it.label_id } },
      h("div", { class: "dv-item-top" }, where, h("span", { class: "chips" }, chips)), why, decideRow(c, it));
  }

  // A label's id holds its code's name and its passage. When a colleague's rename or merge came in, or the document was read
  // again, since the codes were drawn, the label is under another id: the codes are drawn as they are now.
  async function notSaved(e, it) {
    if (e.status !== 404) { showError(e); return; }
    toast("Not saved: the codebook or the document has changed since this page was opened. The codes are shown as they are now; please choose again.", "warn", { group: "label" });
    await load();
    const there = prof.codes.find((c) => c.items.some((x) => x.passage_id === it.passage_id && x.source === it.source && x.quote === it.quote));
    if (there && !open.has(there.code)) { open.add(there.code); draw(); refreshMarks(); }   // (under the name its code has now)
  }

  // agree / change relevance or direction / reject, every decision with Undo
  function decideRow(c, it) {
    const put = async (body, msg) => {
      try {
        await api("PUT", `${base}/labels/${P(it.label_id)}`, body);
        const f = row.querySelector(".judge-diff");
        if (f) f.open = false;   // saved: it is not carried open through the drawing that follows (changesInUse)
        toast(msg, "ok", { small: true, ttl: 8000, group: "label", button: { text: "Undo", onClick: async () => {
          try { for (const b of undoLabel(it, body)) await api("PUT", `${base}/labels/${P(it.label_id)}`, b); toast("Undone.", "ok", { small: true, ttl: 2500, group: "label" }); await load(); } catch (e) { await notSaved(e, it); }
        } } });
        await load();
        const again = listBox.querySelector(`[data-lid="${CSS.escape(it.label_id)}"] button`) || listBox.querySelector(`.dv-code-head[data-code="${CSS.escape(c.code)}"]`) || listBox.querySelector(".mixed-filter button, .dv-code-head");
        if (again) again.focus({ preventScroll: true });
        return true;
      } catch (e) { await notSaved(e, it); return false; }
    };
    const row = h("div", { class: "judge-row dv-decide" });
    const decision = isYours(it.decided_by) ? it.decision : null;   // your own: a colleague's says nothing about your buttons
    const own = it.source === "person" && isYours(it.added_by) && it.counts !== false;
    const agreed = decision === "accept", rejected = decision === "reject";
    if (own) {
      row.appendChild(changeFold());
      row.appendChild(button({ kind: "quiet", sm: true, onClick: () => put({ decision: "reject" }, "Your label was removed.") }, icon("trash", { size: 13 }), "Remove my label"));
      return row;
    }
    row.appendChild(button({ kind: agreed ? "main" : "standard", sm: true, "aria-pressed": agreed ? "true" : "false",
      onClick: () => (agreed ? put({ decision: "clear" }, "Your decision was cleared.") : put({ decision: "accept" }, it.provisional ? "Saved: you agree. The label now counts as yours." : "Saved: you agree with this label.")) },
      icon("check", { size: 13 }), agreed ? (choseBefore(it) ? "You agreed" : "You agree") : "Agree"));
    row.appendChild(button({ kind: rejected ? "main" : "quiet", sm: true, "aria-pressed": rejected ? "true" : null,
      onClick: () => (rejected ? put({ decision: "clear" }, "Your decision was cleared.") : put({ decision: "reject" }, `Rejected: ${c.code} no longer counts for this passage.`)) },
      icon("x", { size: 13 }), rejected ? "You rejected it" : "Reject"));
    row.appendChild(changeFold());
    row.appendChild(button({ kind: "quiet", sm: true, onClick: () => addForm({ passage_id: it.passage_id, where: it.location }) }, icon("plus", { size: 13 }), "Another code here"));
    return row;

    // change: relevance and direction (where the codebook has one)
    function changeFold() {
      const name = `dv-rel-${it.label_id}`;
      const radios = (nm, choices, current) => h("div", { class: "judge-opts", role: "radiogroup" }, choices.map(([v, t]) => {
        const radio = h("input", { type: "radio", name: nm, value: v });
        radio.checked = current === v;
        return h("label", { class: "judge-opt" }, radio, h("span", {}, t));
      }));
      const rel = radios(name, [["main", "main topic"], ["mentioned", "mentioned"]], it.relevance || "main");
      rel.setAttribute("aria-label", "How much the passage is about this code");
      const dir = prof.directional ? radios(`${name}-d`, [["helps", "helps"], ["hinders", "hinders"], ["mixed", DIRECTION_WORDS.mixed], ["not_stated", "not stated"]], it.direction || "not_stated") : null;
      if (dir) dir.setAttribute("aria-label", "Direction");
      const note = input({ sm: true, placeholder: "Optional note", value: decision === "change" ? (it.note || "") : "", "aria-label": "Your note on this label" });
      const save = button({ sm: true, onClick: () => {
        const r = rel.querySelector("input:checked"), dd = dir && dir.querySelector("input:checked");
        put({ decision: "change", relevance: r ? r.value : undefined, direction: dd ? dd.value : undefined, note: note.value.trim() || undefined }, "Saved: your change to this label.");
      } }, "Save the change");
      const instead = button({ kind: "quiet", sm: true, title: "Reject this code here and choose the right one",
        onClick: async () => { if (await put({ decision: "reject" }, "This code is rejected here: choose the right one.")) addForm({ passage_id: it.passage_id, where: it.location }); } },
        icon("plus", { size: 13 }), "Wrong code? Choose another instead");
      return fold({ sm: true, class: "judge-diff" }, decision === "change" ? "Your change · edit" : "Change how it applies",
        h("div", { class: "judge-body" }, h("div", { class: "small muted" }, "How much is it about this code?"), rel,
          dir ? [h("div", { class: "small muted dv-decide-hint" }, "Does the passage say it helps or hinders the aim?"), dir] : null,
          h("div", { class: "row dv-decide-row" }, note, save),
          h("div", { class: "dv-decide-instead" }, instead)));
    }
  }

  async function passageOf(pid) {
    if (!passages.has(pid)) passages.set(pid, api("GET", `${base}/passages/${P(pid)}?around=0`).then((r) => (r.passages || []).find((x) => x.passage_id === pid) || null).catch(() => null));
    return passages.get(pid);
  }
  function wordMarks(text, startAt, words) {
    const out = [];
    const pos = textPositions(text);   // the matches are indices of the text; the marks, the app’s offsets
    for (const w of words || []) {
      const rx = new RegExp(`(?<![\\p{L}\\p{N}])${w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?![\\p{L}\\p{N}])`, "giu");
      let mm;
      while ((mm = rx.exec(text))) out.push({ start: startAt + pos.point(mm.index), end: startAt + pos.point(mm.index + mm[0].length), cls: "dv-code-mark", mark: true });
    }
    return out;
  }
  async function jumpItem(it) {
    if (Number.isInteger(it.start) && Number.isInteger(it.end)) return jumpTo({ start: it.start, end: it.end });
    const p = await passageOf(it.passage_id);
    if (!p || !Number.isInteger(p.start)) { toast("This passage could not be placed in the text.", "warn"); return; }
    jumpTo({ start: p.start, end: p.start + cpLength(p.text || "") }, { soft: true, extra: wordMarks(p.text || "", p.start, it.matched) });
  }

  // the passages of the open codes, marked in the text: quotes where the AI or you gave one, else the matched words
  let markSeq = 0;
  async function refreshMarks() {
    const my = ++markSeq;
    const out = [];
    for (const c of (prof && prof.codes) || []) {
      if (!open.has(c.code)) continue;
      const want = new Map();
      for (const it of c.items) {
        if (Number.isInteger(it.start) && Number.isInteger(it.end)) out.push({ start: it.start, end: it.end, cls: "dv-code-mark", mark: true });
        else if ((it.matched || []).length) want.set(it.passage_id, new Set(it.matched.map((w) => w.toLowerCase())));
      }
      if (!want.size) continue;
      const words = [...new Set([...want.values()].flatMap((s) => [...s]))].slice(0, 60);
      try {
        const r = await api("GET", `${base}/search?${new URLSearchParams({ q: words.join(" "), docs: docId, code: `${ctx.framework}:${c.code}`, limit: "1000", width: "20" })}`);
        for (const l of r.lines || []) { const w = want.get(l.passage_id); if (w && w.has(norm(l.node))) out.push({ start: l.start, end: l.end, cls: "dv-code-mark", mark: true }); }
      } catch (_) { /* the marks are a help, not essential */ }
    }
    if (my !== markSeq) return;
    marks = out;
    if (ctx.tab === "codes") paint();
  }

  // a label of one's own: for a passage (from a labelled passage) or for selected text
  const codeLists = new Map();   // codebook -> Promise of its codes: the form offers those of the codebook now chosen
  async function codesOf() {
    const fw = ctx.framework;
    if (!codeLists.has(fw)) {
      // a failed fetch gives no codes now, but is not remembered: the next form asks again
      const p = api("GET", `${base}/frameworks/${P(fw)}`).then((r) => ((r.framework && r.framework.items) || [])).catch(() => { if (codeLists.get(fw) === p) codeLists.delete(fw); return []; });
      codeLists.set(fw, p);
    }
    return codeLists.get(fw);
  }
  // `start`: where in the document the selected words begin (hunt phase 1, PAGESB-4): words that stand twice in the
  // passage are labelled where they were selected, not on their first place
  async function addForm({ passage_id, quote, where, start }) {
    const label = (prof && prof.code_label) || "code";
    const items = await codesOf();
    const dl = h("datalist", { id: "dv-code-list" }, items.map((x) => h("option", { value: x.code }, `${x.code} · ${shortTitle(x.description, 90)}`)));
    const code = input({ sm: true, list: "dv-code-list", autocomplete: "off", id: "dv-add-code", placeholder: items[0] ? `e.g. ${items[0].code}` : "" });
    const desc = h("p", { class: "muted small dv-add-desc" });
    code.addEventListener("input", () => { const x = items.find((y) => y.code === code.value.trim()); desc.textContent = x ? x.description : ""; });
    const rel = select({ sm: true, "aria-label": "How much it is about the code" }, h("option", { value: "main" }, "main topic"), h("option", { value: "mentioned" }, "mentioned"));
    const dir = prof && prof.directional ? select({ sm: true, "aria-label": "Direction" }, ["not_stated", "helps", "hinders", "mixed"].map((v) => h("option", { value: v }, DIRECTION_WORDS[v]))) : null;
    const note = input({ sm: true, placeholder: "Why (optional)", "aria-label": "Why this code (optional)" });
    const msg = h("p", { class: "field-error", role: "alert", hidden: true });
    const save = button({ kind: "main", sm: true }, icon("plus", { size: 13 }), "Add my label");
    save.addEventListener("click", async () => {
      msg.hidden = true;
      if (!code.value.trim()) { code.focus(); return; }
      save.disabled = true;
      try {
        await api("POST", `${base}/labels`, { framework: ctx.framework, passage_id, code: code.value.trim(), quote: quote || undefined, start: quote && start != null ? start : undefined, relevance: rel.value, direction: dir ? dir.value : "not_stated", note: note.value.trim() || undefined });
        clear(addBox);
        toast("Your label was added. It always counts.", "ok", { small: true });
        await load();
      } catch (e) { msg.textContent = e.message; msg.hidden = false; save.disabled = false; }
    });
    replace(addBox, card({ as: "div", class: "dv-add" },
      h("h3", {}, `Add ${/^[aeiouAEIOU]|^SDG/.test(label) ? "an" : "a"} ${label} of your own`),
      h("p", { class: "muted small dv-add-intro" }, quote ? ["For the selected text: ", h("q", { class: "serif" }, shortTitle(quote, 160))] : `For the passage ${where ? `in ${where}` : ""}.`),
      h("label", { class: "field-label", for: "dv-add-code" }, cap(label)), code, dl, desc,
      h("div", { class: "row dv-add-fields" }, rel, dir, note),
      msg,
      h("div", { class: "btn-row dv-add-actions" }, save, button({ kind: "quiet", sm: true, onClick: () => clear(addBox) }, "Cancel"))));
    addBox.scrollIntoView({ block: "nearest" });
    code.focus();
  }
  // selected text -> its passage (found as a phrase in this document) -> the form
  async function labelSelection(s) {
    if (!prof) await load();
    let r;
    try { r = await api("GET", `${base}/search?${new URLSearchParams({ q: `"${s.text}"`, docs: docId, mode: "phrase", limit: "200", width: "20" })}`); }
    catch (e) { showError(e); return; }
    const line = (r.lines || []).filter((l) => Math.abs(l.start - s.start) <= 30).sort((a, b) => Math.abs(a.start - s.start) - Math.abs(b.start - s.start))[0];
    if (!line) { toast("The selection could not be matched to one passage: select words within one paragraph, not across a heading or page break.", "warn"); return; }
    addForm({ passage_id: line.passage_id, quote: s.text, where: line.location, start: s.start });
  }

  api("GET", `${base}/frameworks`).then((r) => { fws = r.frameworks || []; if (prof) draw(); }).catch(() => {});
  load();
  // a colleague's work came in (app.js): their labels, and the names their codes have now
  const news = () => { if (prof) load(); };
  window.addEventListener("enlens-sync-news", news);
  watchers.push({ stop: () => window.removeEventListener("enlens-sync-news", news) });
  return {
    el, labelSelection,
    live: load,   // 0.16: what counts changed (Restore, Leave out): the codes read again, in place
    decos: () => marks,
    show() { runningJob(project, ["keywords"]).then((j) => { if (j) watchers.push(jobCard(jobBox, j.id, "Finding the codes by keywords and meaning", keywordLabel, () => { jobBox.hidden = true; load(); }, { small: true, plain: true })); }); },
    framework: () => ctx.framework,
    mixedOnly: () => mixedOnly,
    frameworkTitle: () => (prof && prof.framework_title) || ((fws || []).find((f) => f.name === ctx.framework) || {}).title || ctx.framework,
  };
}
