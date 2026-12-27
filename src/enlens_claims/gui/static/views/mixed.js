// The Mixed label (docs/DESIGN.md 4.10): people chose differently for one code on one passage, or for one work and one
// document of the bibliography. The chip opens a box that says who chose what. Used by a document's Codes, a codebook's
// page and the Bibliography.
import { api, h, icon, replace, noteTag, choice, card, link, cap, shortTitle, P } from "../lib.js";

export const RELEVANCE_WORDS = { main: "main topic", mentioned: "mentioned" };
export const DIRECTION_WORDS = { helps: "helps", hinders: "hinders", mixed: "helps and hinders", not_stated: "direction not stated" };

// ---- who, in words. A person is {id, me, name, copy}: `copy`, the label stood in that person's copy and names nobody
export const isYours = (p) => !p || !!p.me;   // (nobody named: this page has always said "you")
export const isNameless = (p) => !!p && !p.me && !p.id;
export const whoWords = (p) => (isYours(p) ? "you" : isNameless(p) ? "in this copy" : p.copy ? `in ${p.name}’s copy` : p.name);
export const byWords = (p) => (isYours(p) || (!p.copy && p.id) ? `by ${whoWords(p)}` : whoWords(p));   // "by Ben", "in this copy"
export const whose = (p) => (isYours(p) ? "Your" : isNameless(p) ? "The" : `${p.name}’s`);             // "Ben’s" note

// what one voice says of a label; a bibliography's says whether the two are the same work
export function voiceWords(v, directional = true) {
  if ("same" in v) return v.same ? "the same work" : "not the same work";
  if (v.rejected) return "not this code";
  return [RELEVANCE_WORDS[v.relevance], directional && v.direction && v.direction !== "not_stated" ? DIRECTION_WORDS[v.direction] : null].filter(Boolean).join(", ") || "agrees with the label";
}
// how it stops being Mixed: yours is one side already, or you have not chosen yet
export function settleWords(voices, how = "agree, reject or change it") {
  const nameless = voices.some(isNameless);
  if (!voices.some((v) => v.me)) return `You have not chosen yet: ${how}.${nameless ? " The one in this copy names nobody, and goes once you choose." : ""}`;
  return "It stays Mixed until everybody says the same: change your choice, or ask the others to change theirs.";
}
export function mixedChip(voices, opts = {}) {
  return noteTag("Mixed", "Mixed: who chose what", [
    h("span", { class: "mixed-voices", role: "list" }, voices.map((v) => h("span", { class: "mixed-voice", role: "listitem" },
      h("strong", {}, `${cap(whoWords(v))}: `), voiceWords(v, opts.directional !== false), v.via ? h("span", { class: "muted" }, ` · via ${v.via}’s file`) : null))),
    h("span", { class: "mixed-settle" }, settleWords(voices, opts.how))], { icon: "split", class: "mixed-mark", wrap: "mixed-wrap", within: ".dv-panel-box" });
}

// Whether somebody agreed with a person's choice that its person has changed since: what counts is theirs, by name
export const choseBefore = (it) => it.source === "person" && it.decision === "accept" && !!it.chosen_by && (it.added_by || {}).id !== it.chosen_by.id;

// What Undo sends after a decision on a label, from what the label was before it: the bodies, one after the other
export function undoLabel(it, sent) {
  const yours = it.decision && isYours(it.decided_by);
  const was = !yours ? [] : [it.decision === "change" || choseBefore(it) ? { decision: "change", relevance: it.relevance, direction: it.direction, note: it.note || undefined } : { decision: it.decision }];
  if (it.source === "person" && sent.decision === "change") {
    if (it.added_by && it.added_by.id && !it.added_by.me) return [{ decision: "reject" }, ...was];   // (takes your own choice back, then says again what you said before it)
    return [{ decision: "change", relevance: it.relevance || undefined, direction: it.direction || undefined, note: it.reason || "added by you" }];   // (its note; the words that stand for none: profile.py ADDED)
  }
  return was.length ? was : [{ decision: "clear" }];
}

// The filter over a list of labels, with how many are Mixed: null when none is
export function mixedFilter({ label, all, words = "All labels", count, on, onPick, ...rest }) {
  if (!count) return null;
  return h("div", { class: "mixed-filter" }, choice({ filter: true, sm: true, label, value: on ? "mixed" : "all", ...rest,
    options: [["all", words, all], ["mixed", [icon("split", { size: 13 }), "Mixed"], count]], onPick: (k) => onPick(k === "mixed") }));
}

// A codebook's page: its Mixed labels in every document, under a filter over its codes. `body`: what is shown otherwise
export function codebookMixed({ project, name, codes, body }) {
  const bar = h("div", {}), list = h("div", { id: "cb-mixed-list" });
  const el = h("div", { class: "cb-mixed" }, bar, list);
  let data = { count: 0, items: [] }, on = false;
  function draw() {
    if (!data.count) on = false;
    const f = mixedFilter({ label: "Show the codes", words: "All codes", all: codes().length, count: data.count, on, "aria-controls": "cb-mixed-list",
      onPick: (x) => { on = x; draw(); const b = bar.querySelector(`[data-value="${on ? "mixed" : "all"}"]`); if (b) b.focus(); } });
    replace(bar, f);
    body.hidden = on;
    if (!on) { replace(list); return; }
    const by = new Map();
    for (const it of data.items) { if (!by.has(it.code)) by.set(it.code, []); by.get(it.code).push(it); }
    const named = new Map(codes().map((c) => [c.code, c.description]));
    replace(list, h("p", { class: "muted small" }, "People chose differently for these labels. Open one to see its passage and to change your choice."),
      [...by].map(([code, items]) => card({ as: "section", class: "cb-mixed-code" },
        h("h2", { class: "cb-mixed-name" }, h("span", { class: "cb-mixed-id" }, code), named.get(code) && named.get(code) !== code ? h("span", { class: "muted" }, shortTitle(named.get(code), 110)) : null),
        h("ul", { class: "cb-mixed-items" }, items.map((it) => h("li", {},
          h("div", { class: "cb-mixed-top" },
            link({ kind: "title", serif: true, href: `#/doc/${encodeURIComponent(it.doc_id)}?${new URLSearchParams({ tab: "codes", framework: name, code, mixed: "1" })}` }, it.title || it.doc_id),
            it.location ? h("span", { class: "muted small" }, it.location) : null,
            mixedChip(it.mixed, { directional: data.directional, how: "open it, and agree, reject or change it" })),
          h("p", { class: "cb-mixed-quote serif" }, it.quote ? `“${shortTitle(it.quote, 220)}”` : it.text ? shortTitle(it.text, 220) : ""),
          h("p", { class: "small cb-mixed-who" }, it.mixed.map((v) => `${cap(whoWords(v))}: ${voiceWords(v, data.directional)}`).join(" · ")),
          it.counts === false ? h("p", { class: "muted small" }, "It does not count in this copy.") : null))))));
  }
  async function load() {
    try { data = await api("GET", `/api/projects/${P(project)}/codebooks/${P(name)}/mixed`); } catch (_) { data = { count: 0, items: [] }; }
    draw();
  }
  return { el, load, draw };
}
