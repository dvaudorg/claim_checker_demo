// The result of one hypothesis, told as one consistent story from one fresh copy of the data: the answer, who says
// what (documents, from `balance`), then the evidence as verified quotes. Every count on the page is computed from
// the same `passages` the cards are drawn from, so sections and numbers always agree. A person's judgement
// replaces the AI's; it is protected (no silent overwrite) and every save can be undone.
import { App, api, h, icon, madeWithFact, readsLine, aiWhere, judgementIcon, pageHead, replace, clear, append, toast, showError, fmt, statusBadge, gradeBadge, codeChip, passageNode, cpToIndex, indexToCp, cpLength, breaksToIndex, latest, timedSave, timedOut, popNote, gradeWords, navigate, watchJob, P, TOKEN, TERMINAL, confirmDialog, dialog, download, debounce, store, GRADE_TEXT, STATUS_SHORT, strictness, docsCountSentence, queueNotice, localPanel, auditorName, strongerMark,
  button, iconButton, link, tag, notice, card as cardBox, fold as foldBox, choice, helpMark, downloadButton, textarea, input as fieldInput, select as selectField, reviewedMark, emptyState, personMark, lazyList, switchControl, jobFailed, aiButton, setBusy, agentTitle, appName, enterPresses } from "../lib.js";
import { withAI } from "../features.js";
import { ProgressPanel, MiniJob } from "./progress.js";
import { originLink } from "../registry.js";
import { addNoteToPart } from "./notes.js";
import { historyButton, askWhy } from "./versions.js";
import { shareBar, zipButton, ZIP_WORDS } from "./share.js";   // 0.18 (L1)
import { field } from "../lib.js";   // K3: the reason beside the switch that counts non-scientific documents

const LIST_PAGE = 40;   // 0.18.1 (H5): the excerpt cards of a long evidence list are drawn this many at a time, as the page scrolls
const USER_VERDICTS = [["supports", "Supports"], ["partially_supports", "Partly supports"], ["refutes", "Contradicts"], ["not_relevant", "Not about this"]];

// The moved note's way back after a judgement (docs/DESIGN.md 4.26): "Back to “…”", your earlier judgement, named by
// where it goes; none when your earlier judgement was not your own (the card's Take back goes to the AI's), nor when
// the judging row already offers it in one press: its "Not about this", on an excerpt the AI read. So no two buttons
// on a card go to the same place.
export function noteWayBack(prevVerdict, newVerdict, readBy) {
  if (!prevVerdict) return null;
  if (prevVerdict === "not_relevant" && readBy !== "you" && newVerdict !== "not_relevant") return null;
  return `Back to “${prevVerdict === "not_relevant" ? "Not about this" : GRADE_TEXT[prevVerdict]}”`;
}
const about = (p) => p.verdict !== null && p.verdict !== undefined;   // the judgement that counts says it is about the hypothesis
const READ_LOCAL_TITLE = "Reading with your local model";   // 0.13.11: "Read them now", while it reads
// 0.11: who read an excerpt (its document's AI setting decides)
const READ_BY = { claude: ["cloud", "Read by Claude", "read-claude"], local: ["house", "Read by the local model", "read-local"], ai: ["eye", "Read by the AI", "read-ai"],
  you: ["eye-off", "No AI read it", "read-you"], waiting: ["inbox", "Not read yet", "read-waiting"] };
const READ_BY_ROUND = { claude: (n) => `Claude read ${n}`, local: (n) => `the local model read ${n}`, ai: (n) => `the AI read ${n}`, you: (n) => `${n} for your judgement`, waiting: (n) => `${n} not read yet` };
function readByChip(p) {
  const [ic, text, cls] = READ_BY[p.read_by] || READ_BY.ai;
  const why = p.access === "none" ? "Its document is marked No AI." : p.access === "local" ? "Its document is marked Only a local AI." : "";
  return h("span", { class: `read-by ${cls}`, title: why || text }, icon(ic, { size: 12 }), text);
}
const SCOPE_HELP = "The AI thinks this excerpt is about another group, place, setting or period than your hypothesis names, so it counts it as partly supporting at most. Read the excerpt and judge for yourself whether it applies.";
const ONE_MODEL_NOTE = "Only one AI model is kept in memory at a time, so this takes a while: the main model is unloaded first, and the second one when it is done.";

// Whether a document's original file can still be opened (GET …/file?check=1), asked once per document per page.
const originalsCache = new Map();   // key -> promise of the answer
const originalsKnown = new Map();   // key -> the answer, once it arrived (so a re-draw fills the link at once, without a layout shift)
export function originalInfo(project, docId) {
  const key = `${project}/${docId}`;
  // hunt phase 1.5: a failed look is not kept (it hid the link for the page's life): the next draw asks again; a
  // document the app does not know (404) stays unknown
  if (!originalsCache.has(key)) originalsCache.set(key, api("GET", `/api/projects/${P(project)}/documents/${P(docId)}/file?check=1`).then((r) => { originalsKnown.set(key, r); return r; }).catch((e) => { if (!e || e.status !== 404) originalsCache.delete(key); return null; }));
  return originalsCache.get(key);
}
export function forgetOriginals() { originalsCache.clear(); originalsKnown.clear(); }
// the saves of a hypothesis's notes, one at a time in the order made, also across its pages: a page drawn again
// (the person left and came back) sends its saves only once those of the page left, and its save on leaving, are answered, so
// an older note answered late is never the one kept. Key: project and hypothesis; the value never rejects.
const noteSaves = new Map();
const newestNote = new Map();   // the text sent last for each: put back when an older save, given up as stuck, is kept after it
const unsentNotes = new Map();  // a note whose save on leaving was given up: shown again, as not saved, when the page is next open
const openNotes = new Map();    // the notes box on the screen, by the same key: takes such a note at once
function afterNoteSaves(key, next) {
  const p = (noteSaves.get(key) || Promise.resolve()).then(next);
  noteSaves.set(key, p);
  p.then(() => { if (noteSaves.get(key) === p) noteSaves.delete(key); });
  return p;
}
// Sends one note. onLate(): it was kept after all, after it had been given up, and no later one was sent.
function sendNote(key, path, text, send, onLate) {
  const mine = { text };
  newestNote.set(key, mine);
  return timedSave(send, (r) => {
    if (r && r.ok === false) return;   // (the save on leaving is a plain fetch: refused, so nothing was kept)
    if (newestNote.get(key) === mine) { onLate(); return; }
    // it landed on a note sent later: the newest is sent again, after the saves on their way
    afterNoteSaves(key, () => timedSave((signal) => api("PUT", path, { note: newestNote.get(key).text }, { signal })).catch(() => {}));
  });
}
// The link to the original file, as a plain link the browser opens in a new tab, at the place of the quote when it
// can: a PDF at its page (#page=N), a text file as a page with the quote highlighted (?quote=…#quote), a web page
// with a text fragment (#:~:text=first words,last words) that browsers scroll to and highlight.
export function originalHref(project, docId, { kind, page, quote } = {}) {
  const base = `/api/projects/${P(project)}/documents/${P(docId)}/file?token=${encodeURIComponent(TOKEN)}`;
  const q = (quote || "").replace(/\s+/g, " ").trim();
  if (kind === "pdf") return base + (page ? `#page=${page}` : "");
  if (kind === "html" || kind === "htm") return base + (q ? `#:~:text=${textFragment(q)}` : "");
  if (q) return `${base}&quote=${encodeURIComponent(q)}#quote`;
  return base;
}
// The text-fragment form of a quote: the first and last few words, percent-encoded (also -, , and &).
export function textFragment(q) {
  const enc = (t) => encodeURIComponent(t).replace(/-/g, "%2D");
  const words = q.split(" ");
  if (words.length <= 10) return enc(q);
  return `${enc(words.slice(0, 5).join(" "))},${enc(words.slice(-5).join(" "))}`;
}
// "Open the original" (a new tab) when the file is still there, otherwise the plain reason. Filled in when known.
// opts: button, text, info (the ?check=1 answer when already known), reason (false: say nothing when missing),
// quote (opens at it), pdfHint (the title says where the quote is highlighted in the app).
export function originalLink(project, docId, page, kind, opts = {}) {
  const holder = h("span", { class: "orig-link" + (opts.class ? " " + opts.class : "") });
  const fill = (info) => {
    if (!info) return;
    const k = info.kind || kind;
    if (info.available) {
      const isPdf = k === "pdf";
      const where = isPdf ? (page ? `, at page ${page}` : "") : opts.quote ? ", at the quote" : "";
      const link = h("a", { class: "it", href: originalHref(project, docId, { kind: k, page, quote: opts.quote }), target: "_blank", rel: "noopener",
        title: `Opens ${info.name || "the original file"} in a new tab${where}${isPdf && opts.quote && opts.pdfHint ? ". The quote itself is highlighted here in the app, under “more…” at the end of the excerpt." : ""}` },
        opts.noIcon ? null : icon("external-link", { size: 13 }), opts.text || (isPdf && page && !opts.pdfHint ? `Open the original (page ${page})` : "Open the original"));
      replace(holder, link);   // 0.12: where it opens is in its title, not in a line beside it
    } else if (opts.reason !== false) {
      replace(holder, h("span", { class: "muted small orig-missing" }, icon("info", { size: 12 }), " ", info.reason || "The original file is no longer available; the text the app read is shown."));
    }
  };
  const known = originalsKnown.get(`${project}/${docId}`);
  if (opts.info) fill(opts.info); else if (known) fill(known); else originalInfo(project, docId).then(fill);
  return holder;
}

// 0.19.12: where words selected in an excerpt are in its text, as string indices [start, end), or null: found
// whatever spaces or line ends the text has between the words (a selection gives them as spaces), and widened to
// whole words, as the server keeps a selection that cuts a word (textutil.find_selection).
// Hunt phase 1.5: `near` (a string index, where the person selected them) picks the occurrence of words that stand
// more than once nearest to it; without it, the first (as before).
export function selectionPlace(text, q, near = null) {
  const words = String(q || "").trim().split(/\s+/).filter(Boolean);
  if (!words.length) return null;
  const re = new RegExp(words.map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("\\s+"), "gu");
  let m = null;
  for (const x of String(text || "").matchAll(re)) {
    if (!m) m = x;
    if (!Number.isInteger(near)) break;
    if (Math.abs(x.index - near) < Math.abs(m.index - near)) m = x;
  }
  if (!m) return null;
  let [start, end] = [m.index, m.index + m[0].length];
  const inWord = (ch) => !!ch && /[\p{L}\p{N}]/u.test(ch);
  while (start > 0 && inWord(text[start - 1]) && inWord(text[start])) start -= 1;
  while (end < text.length && inWord(text[end]) && inWord(text[end - 1])) end += 1;
  return [start, end];
}

// Hunt phase 1.5: where a selection in an excerpt's element starts, as a string index of the excerpt's `text`, or
// null. The element's text nodes are slices of the text (passageNode, windowNode), apart from the "…" and "more…"
// around a window and a run-in heading's lead space: each is found in the text after the one before it.
function selectionIndex(el, text, sel) {
  const range = sel && sel.rangeCount ? sel.getRangeAt(0) : null;
  if (!range || !range.startContainer || range.startContainer.nodeType !== 3) return null;
  const walk = (n, out) => {
    for (const c of n.childNodes) {
      if (c.nodeType === 3) out.push(c);
      else if (!(c.classList && (c.classList.contains("ellip") || c.classList.contains("more-link")))) walk(c, out);
    }
    return out;
  };
  let from = 0;
  for (const node of walk(el, [])) {
    const lead = node.data.length - node.data.trimStart().length;
    const at = node.data.trim() ? text.indexOf(node.data.slice(lead), from) : -1;
    if (node === range.startContainer) return at < 0 ? null : at + Math.max(0, range.startOffset - lead);
    if (at >= 0) from = at + node.data.length - lead;
  }
  return null;
}
// where the n-th sentence of splitSentences(text) stands in it (string index), or null
function sentenceIndex(text, sentences, n) {
  let from = 0;
  for (let i = 0; i <= n; i++) {
    const place = selectionPlace(text.slice(from), sentences[i]);
    if (!place) return null;
    if (i === n) return from + place[0];
    from += place[1];
  }
  return null;
}

// The window's title of a result: the answer in the badge's own words (hunt phase 1.5: it said "Not finished" beside a
// badge saying "Not finished yet"), the hypothesis, the app
function windowTitle(r) {
  const known = ((App.state && App.state.statuses) || []).some((x) => x.status === r.status);
  return `${r.status_text || (known ? App.statusText(r.status) : STATUS_SHORT[r.status]) || r.status} · ${(r.text || "").slice(0, 60)} · ${appName()}`;
}

// Sentences of an excerpt, for "mark the sentence you mean": split after . ! ? but not after an initial ("M."),
// a number ("2.") or a common abbreviation (e.g., et al., Dr., p., Fig. …). Frontend only; the app's own splitter
// is not touched.
const ABBREVIATION = /(?:^|[\s(])(?:e\.g|i\.e|et al|etc|cf|vs|viz|ca|approx|resp|Dr|Prof|Mr|Mrs|Ms|Sr|Jr|St|Mt|No|no|Nr|nr|p|pp|Fig|fig|Figs|Eq|eq|Vol|vol|Ch|ch|chap|ed|eds|Ed|Eds|Univ|Dept|Inc|Ltd|Co|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec|[A-Z])\.$/;
export function splitSentences(text) {
  const bits = String(text || "").split(/(?<=[.!?])\s+/);
  const out = [];
  for (const bit of bits) {
    const prev = out[out.length - 1];
    if (prev !== undefined && (ABBREVIATION.test(prev) || /^\d+\.$/.test(prev) || /^[a-z]/.test(bit))) out[out.length - 1] = `${prev} ${bit}`;
    else out.push(bit);
  }
  return out.map((x) => x.trim()).filter(Boolean);
}

// 0.12: the part of an excerpt a card shows at first: the sentences of the highlight with one sentence before and one
// after (no highlight: the first two sentences), as [start, end]; null when that would hide little (then the whole
// excerpt is shown). A sentence ends at . ! ? before a space, and at the excerpt's own paragraph breaks. opts.after: 0
// leaves out the sentence after the highlight (on a phone). Every position here is a string index of `text` (the
// app’s offsets go through cpToIndex() and breaksToIndex() first).
export function excerptWindow(text, start, end, breaks, opts = {}) {
  text = String(text || "");
  const cuts = new Set([0, text.length]);
  const re = /[.!?]["”’)\]]?\s+/g;
  let m;
  while ((m = re.exec(text))) cuts.add(m.index + m[0].length);
  for (const b of breaks || []) {
    if (b && Number.isInteger(b.at)) cuts.add(b.at);
    if (b && b.kind === "heading" && Number.isInteger(b.end)) cuts.add(b.end);
  }
  const pts = [...cuts].filter((x) => x >= 0 && x <= text.length).sort((x, y) => x - y);
  // a short last line after the highlight is the next section's heading ("4. Heterogeneity."): left out, even of a
  // short excerpt (the whole excerpt is one click away)
  let tail = null;
  if (Number.isInteger(end) && end > 0) {
    for (let k = pts.length - 2; k > 0 && pts[k] >= end && text.slice(pts[k]).trim().length < 30; k--) tail = pts[k];
  }
  if (text.length < 420) return tail ? [0, tail] : null;
  let a = 0, b;
  if (Number.isInteger(start) && Number.isInteger(end) && end > start) {
    let i = pts.findIndex((x, k) => k < pts.length - 1 && start >= x && start < pts[k + 1]);
    let j = pts.findIndex((x) => x >= end);
    if (i < 0) i = 0;
    if (j < 0) j = pts.length - 1;
    a = pts[Math.max(0, i - 1)];
    // a short line before the quote is a heading ("Recommendations."): one more sentence, for real context
    if (i - 1 > 0 && text.slice(a, pts[i]).trim().length < 30) a = pts[i - 2];
    b = opts.after === 0 ? pts[j] : pts[Math.min(pts.length - 1, j + 1)];
    // a short line after the quote is the next section's heading ("Method."): left out
    if (b > pts[j] && text.slice(pts[j], b).trim().length < 25) b = pts[j];
    if (tail !== null && b > tail) b = Math.max(tail, pts[j]);
  } else b = pts[Math.min(pts.length - 1, 2)];
  return text.length - (b - a) < 200 ? null : [a, b];
}

// The window of an excerpt as a passage, its highlight and breaks moved with it, an ellipsis where text is left out
// (string indices of `text`, as excerptWindow’s).
function windowNode(text, start, end, cls, breaks, [a, b]) {
  const t = text.slice(a, b).replace(/\s+$/, "");
  const shifted = (breaks || []).filter((x) => x && Number.isInteger(x.at) && x.at >= a && x.at < a + t.length)
    .map((x) => ({ ...x, at: x.at - a, end: Number.isInteger(x.end) ? Math.min(x.end - a, t.length) : x.end }));
  const ok = Number.isInteger(start) && Number.isInteger(end) && end > start;
  const el = passageNode(t, ok ? Math.max(0, start - a) : null, ok ? Math.min(t.length, end - a) : null, "p", `${cls} passage-window`, shifted.length ? shifted : null);
  const broken = el.classList.contains("passage-broken");
  if (broken) for (const line of [...el.children]) if (!line.textContent.trim()) line.remove();
  // 0.12: a run-in heading that opens a paragraph ("Recommendations.", "Services to citizens.") is shown as a small
  // heading above its paragraph, not as a sentence of the context (only where a paragraph starts)
  const paraStart = (i) => i > 0 || a === 0 || (breaks || []).some((x) => x && x.at === a);
  (broken ? [...el.children] : [el]).forEach((line, i) => {
    const t = line.firstChild;
    if (!paraStart(i) || !t || t.nodeType !== 3) return;   // it opens with the quote, or mid-paragraph
    const m = /^\s*(\p{Lu}[\p{L}’'-]*(?:[ \u00a0][\p{L}’'-]+){0,3}\.)(?:\s+|$)/u.exec(t.textContent);
    if (!m || m[1].length > 32 || (!t.textContent.slice(m[0].length).trim() && !t.nextSibling)) return;
    line.insertBefore(h("span", { class: "runin" }, m[1]), t);
    t.textContent = " " + t.textContent.slice(m[0].length);
  });
  if (a > 0) (broken ? el.firstElementChild : el).prepend(h("span", { class: "ellip", "aria-hidden": "true" }, "…\u00a0"));
  if (a + t.length < text.length) (broken ? el.lastElementChild : el).append(h("span", { class: "ellip", "aria-hidden": "true" }, "\u00a0…"));
  return el;
}

// 0.18.1 (B5): a retracted or corrected work's document says so on its excerpts. The notices of the last lookup
// (Bibliography › Check for retractions) are read once when the page opens; no lookup happens here.
// Hunt phase 1.5: kept per project (it was one object for the module: a slow answer for the project just left landed
// after this one's and marked its documents, which are known by doc id only)
const retractedDocs = new Map();   // project -> {doc_id: [notice]}
async function loadRetractions(project) {
  let by = {};
  try { by = (await api("GET", `/api/projects/${P(project)}/retractions`)).by_doc || {}; }
  catch (e) {
    // hunt phase 1.5: not read is not "none": said, since an excerpt of a retracted work then shows no mark
    if (e.status !== 404) toast("The notices of retracted or corrected works could not be read just now, so no excerpt is marked. Open the page again to try once more.", "warn", { ttl: 9000, group: "retractions" });
  }
  retractedDocs.set(project, by);
}
function retractedMark(docId, project) {
  const ns = (retractedDocs.get(project) || {})[docId];
  if (!ns || !ns.length) return null;
  const bad = ns.some((n) => ["retraction", "withdrawal", "removal"].includes(n.type));
  const what = [...new Set(ns.map((n) => (n.type || "notice").replace(/_/g, " ")))].join(", ");
  const byTitle = ns.some((n) => n.found_by === "title");
  return tag({ kind: "attention", title: `Crossref lists a ${what} for the work this document is${ns[0].date ? ` (notice dated ${ns[0].date})` : ""}. Checked ${fmt.dateShort(ns[0].checked_at)}.${byTitle ? ` The work was found by its title${ns[0].match && ns[0].match.doi ? ` (${ns[0].match.doi})` : ""}: check that it is the same work in Bibliography.` : ""} Read the notice before relying on this excerpt.` },
    bad ? "work retracted" : "work corrected or flagged", byTitle ? " · found by title" : "");
}

// Why an excerpt waits for a person: its document's AI setting or (0.19.0, N3) that of the document the hypothesis's
// words come from (`words_access` of the result)
export function waitReason(docAccess, wordsAccess) {
  if (docAccess === "none") return "its document is marked No AI";
  if (wordsAccess === "none") return "the hypothesis comes from a document marked No AI";
  if (docAccess === "local" || wordsAccess !== "local") return "its document is marked Only a local AI, and no local model is chosen";
  return "the hypothesis comes from a document marked Only a local AI, and no local model is chosen";
}

// I6 (suggestions only): what the local model on this computer made of an excerpt, in words, with no confidence. It is
// shown before the person's own judgement (the owner's decision: the tool speeds research up) and decides nothing.
export function suggestionWords(p) {
  const s = p.suggestion;
  if (!s) return "";
  if (s.form === "point") return s.marked ? "The local model points at the highlighted sentence" : "The local model marked nothing in it";
  return s.lean ? `The local model suggests: ${GRADE_TEXT[s.lean].toLowerCase()}` : "The local model found nothing about it here";
}
// Whether excerpts chosen for a part were not read: it was stopped, a step of it failed, or they wait for the local model
const leftUnread = (part) => !!part.ended || (part.passages || []).some((p) => p.stopped || p.waiting_local);
// I6: a suggestion without a judgement to agree with (the pointer's, or "nothing here"): judged like an excerpt no AI read
const ownToJudge = (p) => p.read_by === "you" || (!!p.suggestion && !p.suggestion.lean && !p.user_verdict);
// hunt phase 1 (PAGESA-1): in a shared project the judgement in force (`user_verdict`, with `judged_by`, `changed`,
// `reviewed` and `quote_by` of the same row) may be a colleague's, counting in your copy until you judge the excerpt;
// `my_verdict` and `my_note` are your own (docs/API.md). What is saved as yours, or called yours, is taken from these,
// never from the judgement in force, or a colleague's verdict or comment would be saved as yours. An answer without
// them (a test's, an older app's) is read as before: the judgement in force is yours unless it names someone else.
const colleagueOf = (p) => (p.judged_by && p.judged_by !== "you" ? p.judged_by : null);
// hunt phase 1.5: a sentence a person chose (`quote_by` "you", or "colleague" whose judgement is in force, their name in
// `quote_by_name`), not the AI's: fixed words, never a name (a colleague may call themselves "you")
const personQuote = (p) => p.quote_by === "you" || p.quote_by === "colleague";
const myVerdict = (p) => (p.my_verdict !== undefined ? p.my_verdict : colleagueOf(p) ? null : p.user_verdict) || "";
const myNote = (p) => (p.my_note !== undefined ? p.my_note : colleagueOf(p) ? null : p.user_note) || "";
// whose judgement counts on this excerpt when it is not yours: the colleague's name, or null
const othersInForce = (p) => (p.user_verdict && !myVerdict(p) ? colleagueOf(p) || "a colleague" : null);

export async function renderResult(view, [hypId], query) {
  const project = App.project;
  await loadRetractions(project);
  const setting = App.settings().threshold ?? 0.6;
  let threshold = query.threshold !== undefined ? Number(query.threshold) : setting;
  if (Number.isNaN(threshold)) threshold = setting;
  const box = h("div", { class: "result" });
  // what is typed, counted per field (its data-hold key outlives a redraw), so typing in the notes box
  // or another field does not take the focus-keeping from a comment box that was not typed in again
  const typedCounts = new Map(); const typedIn = (key) => typedCounts.get(key) || 0;
  box.addEventListener("input", (e) => { const k = e.target && e.target.dataset && e.target.dataset.hold; if (k) typedCounts.set(k, typedIn(k) + 1); });
  view.appendChild(box);
  const watchers = [];
  let lastRun = App.lastRun && App.lastRun.hyp_id === hypId ? App.lastRun : null;
  App.lastRun = null;
  const openFolds = new Set();     // data-fold keys of <details> that are open: kept across re-renders
  const newRound = new Map();      // claim_id -> round number whose excerpts are new since the page was opened
  let whatsNew = null;             // {n, about, claim_id, round} after "look for more" / "other words"
  const triedTerms = new Map();    // claim_id -> words searched for that found nothing new
  const termsOpen = new Set();     // claim_ids whose "search with other words" box is open (kept across re-renders)
  let pressSeq = 0;                // the order the saves of the person's presses were made in (a note of an older one answered later does not replace a newer one's)
  let drawnSeq = 0;                // the highest press whose place note has been drawn: the save of an older press answered after it puts nothing (screen, keyboard) at its card
  let focusAfter = null;           // {passage_id, top, was} to keep the person's place after a save
  let current = null;              // the result as last fetched
  let returnTo = query.card || null;   // passage to scroll to when coming back from the document view
  const termsText = new Map();     // claim_id -> words typed in "search with other words" (kept across re-draws)
  const termsResult = new Map();   // claim_id -> inline result of the last search with other words
  const running = new Map();       // job id -> {kind, mini} of a follow-up job of this result (read again, new documents, second model)
  let followNote = null;           // text shown in the follow-ups card after one of its jobs ended
  let unread = null;               // roadmap N5: GET …/unread, fetched after the page is drawn (see unreadSlot)
  let unreadKey = null;            // what the last fetch of it was for: the rounds read and the documents
  let unreadSlot = null;           // where its card goes, kept across in-place updates
  let movedNote = null;            // 0.18.1 (N4): the sentence the server gave for a judgement that moved the answer: said once, in the answer card
  let makeExRow = null;            // 0.18.1: the table view's row maker (excerptTable), for patchInPlace
  let lazies = [];                 // 0.18.1 (H5): the long card lists now on the page ({claim_id, lazy, items}), see evList() and findCard()
  let localJobShown = false;       // 0.13.11: see readLocalButton
  const secondShown = new Set();   // 0.11.2: "claim|passage" whose passage highlights the second opinion's quote
  const pendingQuote = new Map();  // "claim|passage" -> {text, start, end}: a sentence marked before a judgement was chosen (not saved yet)
  const visitedNext = new Set();   // cards "Next to review" went to in this session, so it moves on and wraps around
  let differAt = 0;                // 0.19.17: the card "Show them" (second opinion differs) went to last
  const wholeShown = new Set();    // 0.12: "claim|passage" whose whole excerpt is shown (otherwise the quote in its context)
  let oneReader = null;            // 0.12: who read every excerpt, when it is the same for all (said once, above the cards)
  let changingSecond = false;      // the second-model select is open to change the choice
  let evidenceView = store("evidenceView") === "table" ? "table" : "cards";   // cards or a compact table, remembered per browser
  const pendingKey = (p, part) => `${part.claim_id}|${p.passage_id}`;
  const redraw = () => draw(current);   // re-draw from the data as last fetched (for places where `current` is shadowed)
  const splitResult = () => !!(current && current.decomposed);
  const statusNow = () => current && current.status;
  let waitTimer = null;            // 0.8: a check waiting for Claude Code is looked at again every few seconds
  // 0.12: a phone turned (or a window resized) across 600 px: the cards' windows are drawn again
  const narrowMq = matchMedia("(max-width: 600px)");
  const onNarrow = () => { if (!box.isConnected) { narrowMq.removeEventListener("change", onNarrow); return; } if (current) draw(current); };
  narrowMq.addEventListener("change", onNarrow);
  const leftUnsent = new Set();    // "claim|passage" of a comment box left while an earlier save of its card was on its way: sent when that save answers
  const newestPut = new Map();     // "claim|passage" -> the judgement sent last for it: put back when an older one, given up as stuck, is kept after it
  // Sends a judgement. Given up as stuck (timedSave) and kept after all, it is shown; when a later one was sent for the same excerpt,
  // that one is sent again first, so the later choice stays
  function sendJudgement(p, part, body) {
    const key = pendingKey(p, part), path = `/api/projects/${P(project)}/claims/${P(part.claim_id)}/judgements/${P(p.passage_id)}`;
    newestPut.set(key, body);
    return timedSave((signal) => api("PUT", path, body, { signal }), async (saved) => {
      try {
        if (newestPut.get(key) !== body) saved = await api("PUT", path, newestPut.get(key));
        if (box.isConnected) await applyJudgement(saved);
      } catch (_) { /* shown when the page is next read */ }
    });
  }
  const draftNotes = new Map();    // 0.12: "claim|passage" -> a comment typed but not saved yet (kept across re-draws)
  let serversOnce = null;          // 0.12: the model servers, asked once per page (the picker is drawn again on every save)
  const sharing = shareBar("check", hypId);   // 0.18 (L1): Private / Shared, whose, Share / Unshare (made once, put back on every draw)

  // 0.14.3: the look every few seconds never redraws the page under a hand: not while a text field of the page has
  // the focus or a note is not saved yet; and not once the page is no longer on screen. Hunt phase 1 (PAGESA-3): any
  // text field (a comment on an excerpt, words to search for, a reason), not only the notes box
  function armWait() {
    clearTimeout(waitTimer);
    if (!box.isConnected) return;
    waitTimer = setTimeout(() => {
      if (!box.isConnected) return;
      // hunt phase 1.5 (review note): a field in use holds the redraw, not the look (a cursor left in a comment box
      // stopped every update): what came in is said above the answers, and drawn when the person asks
      load({ ifChanged: true, hold: !!(heldField() || noteDirty) }).catch(() => armWait());   // bug hunt, phase 2 (FOUND-14): a failed look looks again
    }, 5000);
  }
  // "New answers came in": the result looked at while a field was in use, kept until the person shows it (or the next
  // look with nothing in use draws it)
  let heldResult = null;
  const newBar = h("div", { class: "res-new-answers", role: "status", hidden: true },
    notice({ kind: "info", icon: "inbox", live: false }, h("p", {}, "New answers came in while you were writing. ",
      button({ sm: true, onMousedown: (e) => e.preventDefault(), onClick: () => { const r = heldResult; if (!r) return; heldResult = null; current = r; draw(r); } }, "Show them"))));
  function holdNew(r) {
    heldResult = r;
    if (newBar.isConnected && !newBar.hidden) return;
    steady(() => {
      if (!newBar.isConnected) box.prepend(newBar);
      newBar.hidden = false;
    });
  }
  // the newest answer is the one on the page: nothing new is behind the bar, whoever is still writing
  function dropHeld() {
    heldResult = null;
    if (!newBar.hidden) steady(() => { newBar.hidden = true; });
  }
  // the bar comes and goes above the answers: the field in use stays where it is on the screen (a browser without scroll
  // anchoring moved it by the bar's height; one with it has moved nothing, so nothing is added). The bar's own button goes with it
  function steady(change) {
    const a = document.activeElement;
    const ref = a && a !== document.body && box.contains(a) && !newBar.contains(a) ? a : null;
    const top = ref ? ref.getBoundingClientRect().top : 0;
    change();
    const moved = ref ? ref.getBoundingClientRect().top - top : 0;
    if (moved) window.scrollBy(0, moved);
  }
  // Hunt phase 1 (PAGESA-2, PAGESA-3): a redraw the person did not ask for (a job of this result ended, "Read more
  // excerpts" came back, the look while a check waits) never takes a field out from under their hands. The text field
  // they are in carries a `data-hold` key; draw() finds the field with the same key in the new drawing and gives it
  // back what is typed, the caret and the focus (giveBack). The notes box is one element for the page's life
  // (noteCard), so its save waiting for the typing's pause is the one of the box on the screen and never writes older
  // text over newer. A field removed by a redraw is not "left": its blur saves nothing (the new one goes on).
  function heldField() {
    const a = document.activeElement;
    if (!a || a === document.body || !box.contains(a) || !a.dataset || !a.dataset.hold) return null;
    return { el: a, key: a.dataset.hold, value: a.value, start: a.selectionStart, end: a.selectionEnd, dir: a.selectionDirection };
  }
  function giveBack(held) {
    const el = [...box.querySelectorAll("[data-hold]")].find((x) => x.dataset.hold === held.key);
    if (!el) return;
    // a new field (a comment, words to search for) takes what was typed, as the person's own typing would give it
    if (el !== held.el && el.value !== held.value) { el.value = held.value; el.dispatchEvent(new Event("input", { bubbles: true })); }
    el.focus({ preventScroll: true });
    try { if (Number.isInteger(held.start)) el.setSelectionRange(held.start, held.end, held.dir || "none"); } catch (_) { /* a field without a caret */ }
  }
  // bug hunt, phase 2 (R-3): Agree, "Not about this" and "Take back" keep the focus in the card's comment box (the mouse press is not let take it),
  // and that comment goes with the judgement: the box in its new place, often off the screen, is not given the focus back, so the keyboard goes
  // on from the card's way back. A field in use anywhere else, and a comment box whose own save it was, always keep the focus (FOUND-7)
  // (the box must have been in use when the button was pressed, with the words it still holds: typing in it again afterwards is a field in use)
  // the field was not typed in since the person's newest press from it: an earlier press answered after words typed for a later one (then Agree pressed again) is
  // not a field in use either, the later press is what the keyboard goes by
  const newestAgree = new Map();   // data-hold key -> {typed, value} at the newest Agree-type press made from that field
  const untypedSinceNewestAgree = (held) => { const n = newestAgree.get(held.key); return !!n && n.typed === typedIn(held.key) && n.value === held.value; };
  const ownBox = (held, fa) => !!(held && fa && !fa.fromComment && fa.boxAtPress === held.key && held.key === `comment:${fa.claim_id}|${fa.passage_id}` && held.value === fa.valueAtPress && untypedSinceNewestAgree(held));
  let noteDirty = false;           // 0.14.3: a note typed and not saved yet
  let noteBox = null;              // 0.14.3: the notes box (hunt phase 1: one for the page's life, see noteCard)
  let noteSave = null;             // bug hunt, phase 2 (FOUND-12): the box's debounced save, cancelled on leaving (the leave save carries the text)
  let noteState = null;            // and its "Saved" line
  let keepNote = false;            // this draw keeps what is typed in the notes box (see draw)
  const notePath = `/api/projects/${P(project)}/hypotheses/${P(hypId)}/note`;
  const noteKey = `${project}\n${hypId}`;   // its saves, with those of this hypothesis's earlier pages (afterNoteSaves)
  const saveNoteOnLeave = () => {
    if (!noteDirty || !noteBox) return;
    // bug hunt, phase 2 (FOUND-11): a try/catch cannot catch a promise; the catch on it keeps a failed send (the app down) from
    // being logged as an uncaught rejection
    // sent at once (the tab may be closing), and the next page's saves wait for it (afterNoteSaves)
    const text = noteBox.value;
    const sent = sendNote(noteKey, notePath, text, (signal) => fetch(notePath, { method: "PUT", keepalive: true, signal, headers: { "X-Enlens-Token": TOKEN, "Content-Type": "application/json" }, body: JSON.stringify({ note: text }) }), () => {
      unsentNotes.delete(noteKey);   // kept after all
      const open = openNotes.get(noteKey);
      if (open) open.kept(text);
    }).catch((e) => {
      if (!timedOut(e)) return;   // leaving anyway
      unsentNotes.set(noteKey, text);
      const open = openNotes.get(noteKey);
      if (open) open.take();
      showError(e);
    });
    afterNoteSaves(noteKey, () => sent);
  };
  window.addEventListener("pagehide", saveNoteOnLeave);

  // The result is asked for in several places (a save, the look every few seconds, the end of a job): only the answer
  // to the newest request is drawn, so a look answered after a save never puts the judgement back as it was.
  // fetchResult() gives null when a newer request was made meanwhile (its answer is drawn instead).
  const newest = latest();
  async function fetchResult(look = false) {
    const mine = look ? newest.quiet() : newest();   // the look every few seconds never hides a save’s answer
    let r;
    try { r = await api("GET", `/api/projects/${P(project)}/hypotheses/${P(hypId)}?threshold=${threshold}`); }
    // bug hunt, phase 2 (N-b): the newest read failed, so nothing will be drawn for the saves whose re-read it made old: their place note goes
    // (it would scroll to that card at the next redraw, whatever it was for)
    catch (e) { if (mine()) focusAfter = null; throw e; }
    return mine() ? r : null;
  }
  // opts.ifChanged (the look while a check waits for Claude Code): the page is drawn again only when the answer is not
  // the one shown, so it does not rebuild every card every few seconds while nothing has come in
  async function load(opts = {}) {
    let r;
    try { r = await fetchResult(!!opts.ifChanged); }
    catch (e) {
      if (e.status === 404) { notFound(e.data && e.data.in_project); return; }
      throw e;
    }
    if (!r) { if (opts.ifChanged) armWait(); return; }   // bug hunt, phase 2 (FOUND-14): dropped for a newer re-read, which may fail: keep looking
    // bug hunt, phase 2 (FOUND-10, the same cause): an answer that comes after the person left is not drawn into the page that is gone,
    // which would ask what is unread for it
    if (!box.isConnected) return;
    if (opts.ifChanged && current && JSON.stringify(r) === JSON.stringify(current)) {
      dropHeld();
      if (waitsForClaude(r)) armWait();   // as draw() would: look again in a few seconds
      return;
    }
    // a field is in use: said, not drawn; looked at again while it is held (review wave 6: a held answer that no longer
    // waits was drawn only on "Show them"), so the next look with no field in use draws it
    if (opts.hold) { holdNew(r); armWait(); return; }
    current = r;
    draw(r);
  }

  // 0.18.1 (H5): a judgement saved. The page is not drawn again whole: the result is fetched again (the same call as
  // load()) and only what the judgement changed is made again, in place, so the scroll position, open folds, focus
  // and the cards already drawn in a long list stay as they are: the excerpt's card (or its row in the table), the
  // answer card (with the sentence for a judgement that moved the answer, once, as "Just now"), the evidence head's
  // counts, a split part's own head, and the technical details' note. `saved` is the judgement route's answer
  // ({moved: a sentence | null, …}). Anything the in-place update cannot do is drawn whole, as before: see inPlacePlan().
  async function applyJudgement(saved) {
    let r;
    try { r = await fetchResult(); }
    catch (e) {
      if (e.status === 404) { notFound(e.data && e.data.in_project); return; }
      throw e;
    }
    if (!r) return;   // a newer request was made: its answer is drawn instead
    if (!box.isConnected) return;   // bug hunt, phase 2 (FOUND-10): the re-read was on its way when the person left: not drawn into a page that is gone
    if (saved && typeof saved.moved === "string" && saved.moved) movedNote = saved.moved;
    const plan = inPlacePlan(current, r);
    current = r;
    try {
      if (plan) { try { patchInPlace(plan, r); return; } catch (e) { console.error(e); } }   // a surprise: draw it all
      draw(r);
    } finally { movedNote = null; }
  }

  // The cards that changed between the result shown and the one just fetched, or null when the page must be drawn
  // whole: the answer is waiting, the parts or their excerpts are not the same ones in the same lists and order (an
  // excerpt that moved between "about it" and "not about it", or among the counted ones, is shown by draw() with its
  // "Moved" notes), anything the in-place update does not make again differs (models, documents added, a part's
  // rounds), or many cards changed.
  function inPlacePlan(was, now) {
    if (!was || !now || was.status === "waiting" || now.status === "waiting" || !!was.decomposed !== !!now.decomposed) return null;
    const rest = (x) => JSON.stringify([x.docs_added_since, x.second_read, x.disagreements, x.stronger_model, x.clash, x.clash_copies, x.waiting_local, x.waiting_for_you, x.models_used, x.can_run_again]);
    if (rest(was) !== rest(now)) return null;
    const a = was.parts || [], b = now.parts || [];
    if (a.length !== b.length) return null;
    const place = (p) => `${p.passage_id}:${about(p) ? 1 : 0}${p.counted || p.user_verdict ? 1 : 0}${p.waiting_for_you ? 1 : 0}${p.waiting_local ? 1 : 0}`;   // the list it is in, and its rank there
    const partRest = (x) => JSON.stringify([x.rounds_info, x.more_available, x.errors, x.local_failed, x.waiting_local, x.stage, x.model, x.person_only, x.claim, x.target, x.ended]);
    const changed = [];
    for (let i = 0; i < a.length; i++) {
      if (a[i].claim_id !== b[i].claim_id || partRest(a[i]) !== partRest(b[i])) return null;
      if (["failed", "no_passages"].includes(a[i].status) || ["failed", "no_passages"].includes(b[i].status)) return null;
      const pa = a[i].passages || [], pb = b[i].passages || [];
      if (pa.length !== pb.length || pa.some((p, k) => place(p) !== place(pb[k]))) return null;
      pb.forEach((p, k) => { if (JSON.stringify(p) !== JSON.stringify(pa[k])) changed.push([b[i], p]); });
    }
    return changed.length > 8 ? null : { changed };
  }

  function patchInPlace(plan, r) {
    const parts = r.parts || [];
    const single = parts.length === 1 && !r.decomposed;
    const allPassages = parts.flatMap((p) => p.passages || []);
    // the same excerpt in another part shows what you judged there ("also in part 2"): those cards are made again too
    const ids = new Set(plan.changed.map(([, p]) => p.passage_id));
    const cards = [...plan.changed];
    for (const part of parts) for (const p of part.passages || []) if (ids.has(p.passage_id) && !cards.some(([x, q]) => x === part && q === p)) cards.push([part, p]);
    const active = document.activeElement;
    const held = heldField();   // bug hunt, phase 2 (FOUND-7): a field in use is given back below, as a whole-page drawing does: it never loses its focus to a button
    const own = ownBox(held, focusAfter);   // (R-3) unless it is the comment box of the card a button judged
    // the card the person acted on stays where it is on the screen: its judgement row (the button they pressed) is the anchor
    const cardOf = ([part, p]) => box.querySelector(`[data-claim="${CSS.escape(part.claim_id)}"] [data-passage="${CSS.escape(p.passage_id)}"]`);
    const firstEntry = cards.find((c) => cardOf(c)) || null;
    const first = firstEntry ? cardOf(firstEntry) : null;
    const anchor = first ? (first.querySelector(".judge") || first) : null;
    const anchorTop = anchor ? anchor.getBoundingClientRect().top : null;
    const y = window.scrollY;
    if (focusAfter && focusAfter.seq > drawnSeq) drawnSeq = focusAfter.seq;   // (a press drawn in place counts as drawn)
    focusAfter = null;
    heldResult = null; newBar.hidden = true;   // (as when the whole page is drawn: the held answer is dropped and the bar goes)
    document.title = windowTitle(r);

    const swap = (sel, fresh) => { const old = box.querySelector(sel); if (!old) throw new Error(`nothing at ${sel}`); old.replaceWith(fresh); };
    swap(":scope > .answer", answerCard(r, parts, single, allPassages));
    swap(":scope > .ev-section-head", evidenceHead(r, allPassages, single));
    const tech = box.querySelector('[data-fold="tech"]');
    if (tech) tech.replaceWith(techCard(r, parts));
    if (!single) {
      box.querySelectorAll("section.part-card").forEach((sec, i) => {
        if (!parts[i]) return;
        sec.querySelectorAll(":scope > [data-live=head]").forEach((n) => n.remove());
        sec.prepend(...partHead(parts[i], r));
      });
    }
    let focused = null;
    for (const [part, p] of cards) {
      if (evidenceView === "table") {
        const row = box.querySelector(`tr[data-ex-key="${CSS.escape(`${part.claim_id}|${p.passage_id}`)}"]`);
        if (row && makeExRow) row.replaceWith(makeExRow(part, p, Math.max(0, Number(row.firstChild.textContent) - 1)));
        continue;
      }
      const old = box.querySelector(`[data-claim="${CSS.escape(part.claim_id)}"] [data-passage="${CSS.escape(p.passage_id)}"]`);
      if (!old) continue;   // not drawn yet (a long list): it is made from the new data when it is
      const fresh = evidenceCard(p, part);
      const had = old.contains(active);
      old.replaceWith(fresh);
      if (had && !focused) focused = fresh;
      fresh.classList.add("ev-flash");
      setTimeout(() => fresh.classList.remove("ev-flash"), 1800);
    }
    if (anchor && anchorTop !== null) {
      const fresh = cardOf(firstEntry);
      const now = fresh ? fresh.querySelector(".judge") : null;
      if (now) window.scrollBy(0, now.getBoundingClientRect().top - anchorTop); else window.scrollTo(0, y);
    } else window.scrollTo(0, y);
    // the button that was pressed was made again: the keyboard goes on from the card's first button
    if (held && !own) giveBack(held);
    else if (focused && (!document.activeElement || document.activeElement === document.body)) {
      const next = focused.querySelector(".judge-row button");
      if (next) next.focus({ preventScroll: true });
    }
  }

  // 0.14.3: "no longer exists" also happens when another tab switched the project: the app then says which project
  // holds the result, and the page offers to go there
  function notFound(inProject) {
    replace(box, inProject ? emptyState("search-x", `This result is in the project “${inProject}”`, `Another window switched the project. Switch to “${inProject}” to see it.`,
      button({ kind: "main", onClick: async () => { try { await api("PUT", "/api/settings", { project: inProject }); location.reload(); } catch (e) { showError(e); } } }, `Switch to “${inProject}”`))
      : emptyState("search-x", "This result no longer exists", "It was deleted, or it belongs to another project.", link({ kind: "back", href: "#/hypotheses" }, "All hypotheses")));
  }

  function setThreshold(t) {
    threshold = t;
    history.replaceState(null, "", `#/h/${encodeURIComponent(hypId)}${Math.abs(t - setting) > 1e-9 ? `?threshold=${t}` : ""}`);
    openFolds.add("tech");
    load().catch(showError);
  }

  // 0.12: a button in a card's action row that opens a panel under the row (the row itself never moves); its open
  // state survives a re-render, like a fold's
  // a toggle (docs/DESIGN.md 4.1): a small quiet button whose chevron turns while its panel, right under the row, is open
  function panelToggle(key, label, panel, startOpen = false) {
    const open = openFolds.has(key) || startOpen;
    panel.hidden = !open;
    const btn = button({ kind: "quiet", sm: true, toggle: true, class: "panel-toggle", "aria-expanded": open ? "true" : "false", onMousedown: (e) => e.preventDefault() }, label);
    btn.addEventListener("click", () => {
      const on = panel.hidden;
      if (on) {   // one panel open per card: the other closes
        const card = btn.closest(".judge");
        for (const other of card ? card.querySelectorAll(".panel-toggle[aria-expanded='true']") : []) if (other !== btn) other.click();
      }
      panel.hidden = !on;
      btn.setAttribute("aria-expanded", on ? "true" : "false");
      if (on) openFolds.add(key); else openFolds.delete(key);
    });
    return btn;
  }

  // <details> whose open state survives a re-render
  // (0.17.0: made by the fold() helper; summaryTitle is the tooltip of its summary)
  function keptFold(key, attrs, summary, ...children) {
    const { summaryTitle, ...own } = attrs;
    const d = foldBox({ ...own, open: openFolds.has(key) }, summary, ...children);
    if (summaryTitle) d.firstChild.title = summaryTitle;
    d.dataset.fold = key;
    d.addEventListener("toggle", () => { if (d.open) openFolds.add(key); else openFolds.delete(key); });
    return d;
  }

  // only the excerpts of documents marked Only a local AI wait (nothing for Claude Code), and whether the page waits
  // for Claude Code, so it looks again every few seconds
  const onlyLocalWaits = (r) => !!r.waiting_local && !(r.parts || []).some((p) => (p.rounds_info || []).some((x) => x.waiting) || ["terms", "rank", "judge"].includes(p.stage));
  const waitsForClaude = (r) => r.status === "waiting" && !onlyLocalWaits(r);

  function draw(r) {
    heldResult = null; newBar.hidden = true;   // this drawing shows the newest answers
    const y = window.scrollY;
    localJobShown = false;   // 0.13.11: the running "Read them now" is shown once, at the first part that waits
    lazies = [];
    // 0.14.3: a button (or the speed picker) with keyboard focus keeps it across the redraw
    const fa = document.activeElement;
    const refocus = fa && fa !== document.body && box.contains(fa) && fa.matches("button, a, select") ? { tag: fa.tagName, id: fa.id, text: fa.textContent.trim() } : null;
    const held = heldField();   // hunt phase 1 (PAGESA-2, -3): the text field in use, given back below
    keepNote = noteDirty || (!!held && held.el === noteBox);
    document.title = windowTitle(r);
    clear(box);
    const parts = r.parts || [];
    const single = parts.length === 1 && !r.decomposed;
    const allPassages = parts.flatMap((p) => p.passages || []);
    const readers = new Set(allPassages.filter((p) => p.read_by && !p.waiting_for_you).map((p) => p.read_by));
    oneReader = readers.size === 1 && !allPassages.some((p) => p.waiting_for_you) ? [...readers][0] : null;

    // 0.12: one quiet line under the hypothesis: when it was checked and what was read. 0.13.6: where it comes from
    // (a set, or an add-on's own kind) links back to it, from the registry (registry.js ORIGINS)
    const from = originLink(r);
    box.appendChild(pageHead(r.text, { class: "result-head", display: true, titleClass: "result-hyp",
      back: from && from.eyebrow ? { href: from.href, text: from.eyebrow } : { href: "#/hypotheses", text: "All hypotheses" },
      sub: r.code ? codeChip(r.framework, r.code, r.code_description, r.code_label) : null,
      facts: [`${r.status === "waiting" ? "Started" : "Checked"} ${fmt.date(r.created_at)}`, from && from.meta ? h("a", { href: from.href }, from.meta) : null,
        madeWithFact(r.made_with)], meta: sharing }));   // 0.18.1 (J4.2)

    // 0.14: a sync clash: this is another person's version of a check, or one came in beside this one
    if (r.clash || (r.clash_copies || []).length) box.appendChild(clashNotice(r));

    const onlyLocal = onlyLocalWaits(r);
    if (r.status === "waiting" && onlyLocal) {
      // 0.11: only the excerpts of documents marked Only a local AI wait (their notice is on each part)
      box.appendChild(notice({ kind: "info", icon: "house" }, h("p", {}, `${r.waiting_local} ${r.waiting_local === 1 ? "excerpt waits" : "excerpts wait"} for the local model; the answer counts the rest meanwhile. See “Read them now” below.`)));
    }
    if (r.status === "waiting" && !onlyLocal) {
      // 0.8: a check by queue: Claude Code has not read (all of) it yet; the page looks again every few seconds.
      // 0.12: the answer card is the queue notice, and only what already exists is shown below it
      // the answer is the queue's notice itself, in place of the answer card
      const waiting = queueNotice({ text: `Waiting for ${agentTitle()} to read the excerpts`, command: r.queue_command }, { foldType: true });
      waiting.classList.add("answer-waiting");
      waiting.setAttribute("aria-label", `Waiting for ${agentTitle()}`);
      box.appendChild(waiting);
      clearTimeout(waitTimer);
      armWait();
      if (allPassages.length) {
        box.appendChild(evidenceHead(r, allPassages, single));
        for (const part of parts) box.appendChild(partView(part, r, single));
      }
      box.appendChild(noteCard(r));
      box.appendChild(h("div", { class: "result-foot" }, techCard(r, parts), button({ kind: "danger", sm: true, onClick: () => deleteHyp(r) }, icon("trash", { size: 13 }), "Delete this result")));
    } else {
      // 0.12: the answer (with who says what, and documents added since), then the evidence, then the other AI models,
      // then notes and downloads: each section one purpose
      box.appendChild(answerCard(r, parts, single, allPassages));
      box.appendChild(evidenceHead(r, allPassages, single));
      if (evidenceView === "table" && allPassages.length) box.appendChild(excerptTable(parts, single));
      for (const part of parts) box.appendChild(partView(part, r, single));
      unreadSlot = h("div", { class: "unread-slot" });   // roadmap N5: filled when its numbers come (refreshUnread)
      box.appendChild(unreadSlot);
      refreshUnread(r);
      box.appendChild(modelsCard(r, allPassages));
      box.appendChild(noteCard(r));
      box.appendChild(downloadsCard(r, parts));
      box.appendChild(h("div", { class: "result-foot" }, techCard(r, parts),
        // 0.16 (F5): your judgements as they were before each change, to compare and restore
        historyButton("check", hypId, { text: "History of your judgements", onRestored: () => load().catch(showError) }),
        button({ kind: "danger", sm: true, onClick: () => deleteHyp(r) }, icon("trash", { size: 13 }), "Delete this result")));
    }

    // keep the person's place after a save or a re-read: the card they acted on stays where it was on the screen,
    // unless it moved in the list (the list is sorted by judgement). Then a slim placeholder is left at its old place
    // and, after a judgement of yours, the screen stays there, so the next card to review slides up under it (the
    // card itself says where it went, and the placeholder's "Show it" goes to it); after a re-read the screen follows
    // the card, as before
    window.scrollTo(0, y);
    if (refocus && !focusAfter) {
      const again = (refocus.id && box.querySelector(`#${CSS.escape(refocus.id)}`)) || [...box.querySelectorAll(refocus.tag.toLowerCase())].find((e) => e.textContent.trim() === refocus.text);
      if (again) again.focus({ preventScroll: true });
    }
    // a save of the person's own (focusAfter) puts the keyboard where it says; any other redraw gives the field back
    // bug hunt, phase 2 (FOUND-7): a field in use always wins; the place note then keeps its notes but not the scrolling or the focus
    const own = ownBox(held, focusAfter);   // (R-3) unless it is the comment box of the card a button judged
    if (held && !own) giveBack(held);
    if (focusAfter) {
      const f = focusAfter; focusAfter = null;
      if (f.seq > drawnSeq) drawnSeq = f.seq;
      if (held && !own) { f.noScroll = true; f.stay = false; }
      const el = findCard(f.claim_id, f.passage_id);
      if (el) {
        const fl = el.closest("details"); if (fl && !fl.open) { fl.open = true; openFolds.add(fl.dataset.fold); }
        const nowIn = el.closest(".also-read") ? "rest" : "evidence";
        const newIndex = [...el.parentElement.children].filter((e) => e.classList.contains("ev")).indexOf(el);
        const movedList = f.was && f.was !== nowIn;
        const movedInList = !movedList && Number.isInteger(f.index) && newIndex !== f.index;
        const group = { supports: "Supports", partially_supports: "Partly supports", refutes: "Contradicts" }[(el.className.match(/ev-(supports|partially_supports|refutes)/) || [])[1]] || "Not about this hypothesis";
        let ph = null;   // the slim placeholder at the card's old place
        if ((movedList || movedInList) && !f.noNote) {
          const part = el.closest(".part-card");
          const oldList = part ? (f.was === "rest" ? part.querySelector(".also-read .ev-list") : part.querySelector(":scope > .ev-list")) : null;
          // a long list draws its cards as the page scrolls: the cards down to the old place are drawn first, so the
          // placeholder lands there and not at the end of what was drawn
          const lazy = oldList && lazies.find((l) => l.lazy.el === oldList);
          if (lazy && Number.isInteger(f.index)) lazy.lazy.reveal(Math.min(f.index + 1, lazy.lazy.total() - 1));
          const what = movedList ? (nowIn === "rest" ? "Moved to “not about this hypothesis”" : "Moved into the evidence list")
            : `Moved ${newIndex > f.index ? "down" : "up"} the list (sorted by judgement)`;
          const showIt = () => { el.scrollIntoView({ behavior: "smooth", block: "center" }); el.classList.add("ev-flash"); setTimeout(() => el.classList.remove("ev-flash"), 1800); };
          // the place it left: a one-line note like the card's own (which is the one a screen reader hears)
          ph = notice({ kind: "info", icon: "arrow-right", class: "moved-ph" },
            h("p", {}, what, " · ", link({ kind: "jump", onClick: showIt }, "Show it")));
          if (oldList) {
            const kids = [...oldList.children].filter((e) => e.classList.contains("ev") && e !== el);
            // insert before the card that now holds the old index (the card itself is skipped: it left that place)
            oldList.insertBefore(ph, kids[Math.min(f.index, kids.length)] || null);
          } else el.parentElement.insertBefore(ph, el);
          // and the card itself says where it went
          el.insertBefore(notice({ kind: "info", icon: "arrow-right", role: "status", class: "ev-moved" },
            h("p", {}, movedList ? (nowIn === "rest" ? "Moved here, to the excerpts that are not about this: " : "Moved here, into the evidence: ") : `Moved ${newIndex > f.index ? "down" : "up"} to here, among the excerpts judged “${group}”: `, f.reason || "the list is sorted by judgement, and this one's judgement changed.",
              f.undo ? [" ", button({ kind: "quiet", sm: true, onClick: f.undo }, f.undoText)] : null)), el.firstChild);
        }
        // same place on the screen as before, when it was in view then; otherwise bring it into view. With an
        // anchor (the judgement row the person clicked), that row is what stays put, so no button moves under the pointer
        const wasInView = Number.isFinite(f.top) && (f.bottom === undefined || f.bottom > 0) && f.top < window.innerHeight;
        const stay = !!(f.stay && ph && ph.isConnected && wasInView);   // a judgement moved it: the screen stays at the old place
        if (stay) window.scrollBy(0, ph.getBoundingClientRect().top - f.top);
        else if (!f.noScroll) {
          const r0 = el.getBoundingClientRect();
          const anchorEl = f.anchor ? el.querySelector(f.anchor) : null;
          if (wasInView && anchorEl && Number.isFinite(f.anchorTop)) window.scrollBy(0, anchorEl.getBoundingClientRect().top - f.anchorTop);
          else if (wasInView) window.scrollBy(0, r0.top - f.top);
          else window.scrollBy(0, r0.top - Math.min(120, window.innerHeight / 4));
        }
        el.classList.add("ev-flash");
        setTimeout(() => el.classList.remove("ev-flash"), 1800);
        // the button that was pressed was drawn again: the keyboard goes on from the card's way back (its note's
        // Back to “…”, else the first button of its judging row), never from the top of the page. When the screen
        // stayed at the old place, from the placeholder's "Show it", so Tab goes on to the next card to review
        if (!document.activeElement || document.activeElement === document.body) {
          const next = (stay && ph.querySelector("a, button")) || el.querySelector(".ev-moved .btn") || el.querySelector(".judge-row button");
          if (next) next.focus({ preventScroll: true });
        }
      }
    }
    if (returnTo) {
      const id = returnTo; returnTo = null;
      const el = typeof id === "object" ? findCard(id.claim_id, id.passage_id) : findCard(null, id);
      if (el) {
        const fl = el.closest("details"); if (fl && !fl.open) { fl.open = true; openFolds.add(fl.dataset.fold); }
        requestAnimationFrame(() => { el.scrollIntoView({ block: "center" }); el.classList.add("ev-flash"); setTimeout(() => el.classList.remove("ev-flash"), 2200); });
      }
      history.replaceState(null, "", `#/h/${encodeURIComponent(hypId)}${Math.abs(threshold - setting) > 1e-9 ? `?threshold=${threshold}` : ""}`);
    }
  }

  // ------------------------------------------------------------------------------------------
  // 0.12: the answer at a glance: the answer and who judged it, one sentence, who says what, then one caution when the
  // answer is fragile, and one button. Every count here is of the excerpts that are about the hypothesis (the ones
  // the AI found not about it come after, and do not make the answer less reviewed). Strictness is in the evidence's head.
  function answerCard(r, parts, single, allPassages) {
    const st = r.status;
    const next = App.statusNext(st);
    const bal = r.balance || {};
    const judged = allPassages.filter(about).length;
    const card = cardBox({ class: "answer", "aria-label": "Answer" });
    let sentence = null;
    if (r.decomposed) {
      sentence = h("span", { title: "The hypothesis holds only if every part does: the part with the weakest evidence decides." }, partsLine(parts));
    }
    else if (st === "uncertain") sentence = judged === 1 ? "1 excerpt is about it, but the AI was too unsure to count it."
      : `${judged} excerpts are about it, but the AI was too unsure to count any of them.`;
    else if (bal.docs_counted && ((parts[0] || {}).who || []).length) sentence = null;   // the columns below say it
    else if (bal.docs_counted) sentence = docsCountSentence(bal).replace(" No other document counts.", "");
    else sentence = App.statusHelp(st);

    const reviewed = allPassages.filter((p) => p.reviewed);
    const relevantLeft = allPassages.filter((p) => !p.reviewed && (p.ai_verdict || p.waiting_for_you)).length;
    const restLeft = Math.max(0, allPassages.filter((p) => !p.reviewed).length - relevantLeft);   // found not about it, not looked at
    const countedAll = allPassages.filter((p) => p.counted);
    const ownOnly = countedAll.length > 0 && countedAll.every((p) => p.user_verdict);
    const aiBelow = ownOnly && countedAll.every((p) => p.confidence === null || p.confidence === undefined || p.confidence < threshold);
    // AI judgements that decide the answer, not checked (0.12: of a split hypothesis, only in the parts that decide it)
    const unchecked = ownOnly ? 0 : r.decomposed ? decidingParts(parts).flatMap((x) => x.passages || []).filter((p) => p.counted && !p.reviewed).length
      : countedAll.filter((p) => !p.reviewed).length;
    // the same order "Next to review" uses, counted from the same excerpts the cards are drawn from
    const disagreeNew = allPassages.filter((p) => !p.reviewed && p.second && !p.second.agrees).length;
    const scopeNew = allPassages.filter((p) => !p.reviewed && p.scope_note).length;
    const order = unchecked ? "the ones that count first" : disagreeNew ? "where the second opinion differs first" : scopeNew ? "“about another group” first" : "";
    const allRead = parts.length && parts.every((p) => p.more_available === false && !leftUnread(p));
    let advice = allRead && /more evidence|other words/i.test(next || "") ? "Every matching excerpt has been read; read the excerpts and judge them yourself." : next;
    // the page's main action: each press steps to another excerpt still to judge, switching the evidence to cards and
    // opening a fold when it must, so it is a button (docs/DESIGN.md, section 6); the second steps the same way
    const nextBtn = relevantLeft ? button({ kind: "main", class: "next-review", onClick: nextToReview,
      title: [advice, order ? `It goes to the excerpts you have not reviewed, ${order}.` : "It goes to the excerpts you have not reviewed."].filter(Boolean).join(" ") },
      "Next to review", icon("arrow-right", { size: 14 })) : null;
    const restBtn = !relevantLeft && restLeft ? button({ sm: true, onClick: () => nextToReview({ quiet: true }) }, `Review the ${restLeft} ${restLeft === 1 ? "excerpt" : "excerpts"} judged not about it`) : null;
    // who judged what the answer rests on: the AI (named), you for some, or you for all of it
    // 0.14: in a shared project, by you and (or) the colleagues whose judgements count where you made none
    const people = [...new Set(reviewed.map((p) => p.judged_by || "you"))].sort((a, b) => (a === "you" ? -1 : b === "you" ? 1 : a.localeCompare(b)));
    const byPeople = people.length > 1 ? `${people.slice(0, -1).join(", ")} and ${people[people.length - 1]}` : people[0] || "you";
    const basis = !reviewed.length ? (allPassages.some((p) => p.ai_verdict) ? "judged by the AI" : null) : relevantLeft === 0 ? `reviewed by ${byPeople}` : `partly reviewed by ${byPeople}`;
    // at most one caution: what makes this answer fragile
    const singleDoc = bal.docs_counted === 1;
    const aiJ = (n) => (n === 1 ? "one excerpt" : n === 2 ? "two excerpts" : `${n} excerpts`);
    const yours = allPassages.filter((p) => p.waiting_for_you && !p.reviewed), forYou = yours.length;
    const noAI = yours.every((p) => !p.suggestion && !p.by_choice);   // (else the local model read some, or you chose to judge them yourself)
    // 0.14.3: excerpts that wait for your own judgement are said in addition to the other caution: the answer may change
    const baseCaution = r.incomplete ? "One part of the check did not finish, so this answer is incomplete."
      : singleDoc && unchecked ? `It rests on a single document and on ${aiJ(unchecked)} you have not reviewed.`
      : singleDoc ? "It rests on a single document."
      : unchecked ? `It rests on ${aiJ(unchecked)} you have not reviewed.` : null;
    const forYouLine = forYou ? `${forYou} ${forYou === 1 ? "excerpt" : "excerpts"} ${noAI ? "from documents no AI may read " : ""}${forYou === 1 ? "waits" : "wait"} for your judgement: the answer may change.` : null;
    const caution = [baseCaution, forYouLine].filter(Boolean).join(" ") || null;
    const done = !relevantLeft && reviewed.length ? (byPeople === "you" ? "You have reviewed the evidence: the answer rests on your judgements. Download it for Excel, or add notes."
      : `The evidence is reviewed: the answer rests on the judgements of ${byPeople}. Download it for Excel, or add notes.`) : null;

    card.appendChild(h("div", { class: "answer-status" },
      statusBadge(st, { size: "lg", text: r.status_text || App.statusText(st), title: App.statusHelp(st) || null }),
      strongerMark(r.status_before_stronger, r.stronger),
      // 0.17.0 (M5): reviewed by you, or colleagues, as a small mark (the words its tooltip); "judged by the AI" stays words
      reviewed.length ? reviewedMark(people, relevantLeft !== 0)
        : basis ? h("span", { class: "basis-text", title: `Who judged the excerpts this answer rests on${r.model ? `. The AI model: ${r.model} (more under Technical details)` : ""}` }, basis) : null));
    if (sentence) card.appendChild(h("p", { class: "answer-sentence" }, sentence));
    const said = assessmentBlock(r.assessment, r.status);
    if (said) card.appendChild(said);
    const nsSwitch = nonsciSwitch(r);   // 0.19.0 (K3)
    if (nsSwitch) card.appendChild(nsSwitch);
    if (r.decomposed) {
      card.appendChild(h("ol", { class: "answer-part-list part-grid" }, parts.map((p) => h("li", {},
        h("a", { href: `#part-${p.part}`, class: "part-claim-link", onClick: jumpTo(`part-${p.part}`) }, `${p.part}. ${p.claim}`),
        h("span", { class: "part-answer" }, statusBadge(p.status, { short: true, text: (p.status === "waiting" && p.status_text) || undefined }), strongerMark(p.status_before_stronger, p.stronger, { compact: true, plain: true })),
        h("span", { class: "part-docs" }, p.balance && p.balance.docs_counted ? sidesText(p.balance) : "")))));

    } else {
      const who = whoSaysWhat(parts[0]);
      if (who) card.appendChild(who);
    }
    // 0.14.3: where a colleague judged differently from you, said in words (the colour on the card is not enough)
    const differing = allPassages.filter((p) => (p.others || []).some((o) => o.verdict && myVerdict(p) && o.verdict !== myVerdict(p))).length;   // from yours, not a colleague's in force
    if (differing) card.appendChild(h("p", { class: "answer-differ small" }, icon("users", { size: 13 }), ` ${differing} ${differing === 1 ? "excerpt where a colleague" : "excerpts where colleagues"} judged differently from you.`));
    const added = addedSince(r);
    if (added) card.appendChild(added);
    const justMoved = movedNote; movedNote = null;   // said once: the next card made does not repeat it
    for (const note of [whatsNew ? whatsNewText(whatsNew, single) : null, followNote, justMoved].filter(Boolean)) {
      card.appendChild(notice({ kind: "done", role: "status", class: "answer-note" }, h("p", {}, "Just now: ", note)));
    }
    if (lastRun) {
      card.appendChild(notice({ kind: "done", role: "status", class: "answer-note" }, h("p", {}, `Done in ${fmt.secs(lastRun.seconds)}`, lastRun.summary ? h("span", { class: "muted" }, ` · ${lastRun.summary}`) : null)));
      lastRun = null;
    }
    const own = ownOnly && relevantLeft ? `The answer rests on your own judgements only${aiBelow ? " (the AI's were below your strictness)" : ""}.` : null;
    const text = caution && done ? `${caution} You have reviewed the evidence; download it for Excel, or add notes.` : caution || done || own || (!nextBtn ? advice : null);
    if (text || nextBtn || restBtn) {
      card.appendChild(h("div", { class: "answer-next" + (card.querySelector(".who, .answer-part-list") ? "" : " answer-next-plain") },
        // a caution is a notice: attention when it asks you to act (excerpts to review, a part that did not finish),
        // info when it only says what the answer rests on (DESIGN 4.12)
        text && caution ? notice({ kind: r.incomplete || unchecked || forYou ? "attention" : "info", class: "answer-caution" }, h("p", {}, text))
          : text ? h("p", { class: "answer-next-text" }, text) : null,
        nextBtn || restBtn ? h("div", { class: "answer-next-actions" }, nextBtn, restBtn) : null));
    }
    return card;
  }

  // 0.18.1 (N4): the assessment in words, made by rules from the judgements (never by an AI). The verdict's own sentence
  // is left out here (the badge and who says what say it; the exports keep it). A sentence that rests on excerpts takes
  // you to the first of them.
  function assessmentBlock(a, status) {
    // what the card says already is not said twice here: the excerpts that wait for you (its caution), and those below
    // your strictness when that is the whole answer ("too unsure to count")
    const said = ((a && a.sentences) || []).filter((x) => x.rule !== "verdict" && x.rule !== "waiting-for-you"
      && !(x.rule === "below-strictness" && status === "uncertain"));
    if (!said.length) return null;
    const goTo = (ref) => () => {
      const [claimId, passageId] = ref.split("/");
      const el = findCard(claimId, passageId);
      if (!el) return;
      const fl = el.closest("details"); if (fl && !fl.open) { fl.open = true; openFolds.add(fl.dataset.fold); }
      el.scrollIntoView({ behavior: "smooth", block: "center" }); el.classList.add("ev-flash"); setTimeout(() => el.classList.remove("ev-flash"), 1800);
    };
    return h("div", { class: "answer-assessment small", role: "group", "aria-label": "The assessment in words",
      title: "Written by rules from the judgements, never by an AI. It changes no verdict." },
      said.map((x) => h("p", { class: x.rule === "moved-by" ? "assessment-moved" : null, "data-rule": x.rule },
        x.rule === "moved-by" ? icon("user", { size: 12 }) : null, x.rule === "moved-by" ? " " : null, x.text,
        x.refs && x.refs.length ? " " : null,
        x.refs && x.refs.length ? button({ kind: "quiet", sm: true, onClick: goTo(x.refs[0]),
          "aria-label": `Show the excerpt this rests on${x.refs.length > 1 ? ` (the first of ${x.refs.length})` : ""}` }, "Show") : null)));
  }

  // 0.19.0 (roadmap K3): the exception. Where the check read documents marked Non-scientific (or counts them already),
  // a switch counts them in this check alone, for when newspapers, blogs or brochures are the material the hypothesis
  // is about. The answer changes at once; the research log keeps both answers; it travels with the check. Turning it on
  // is one action; while it is on, an optional reason sits under it (changed, or emptied for the usual one, on Save).
  const NONSCI_REASON = "they are the material this hypothesis is about";   // nonscientific.REASON
  function nonsciSwitch(r) {
    if (!r.nonscientific_read && !r.count_nonscientific) return null;
    const help = r.count_nonscientific
      ? `Counted here as any document: ${r.count_nonscientific_why || NONSCI_REASON}. In every other check they are read and judged, never counted.`
      : "For when newspapers, blogs or brochures are the material this hypothesis is about, so they are its evidence. Off: their excerpts are read and judged here, never counted, as in every other check.";
    const sw = switchControl("Count non-scientific documents in this check", !!r.count_nonscientific, { help });
    sw.classList.add("answer-nonsci");
    if (r.count_nonscientific) sw.appendChild(nonsciReason(r));
    // a check of someone else's: a change made here reaches their copy beside theirs, as a sync-clash copy (H5)
    if (r.count_nonscientific_author) sw.appendChild(h("p", { class: "muted small answer-nonsci-author" }, `This is ${r.count_nonscientific_author}’s check: if you change this, your version reaches their copy beside theirs, as a sync-clash copy, as a changed note does.`));
    sw.input.addEventListener("change", async () => {
      const on = sw.input.checked;
      sw.input.disabled = true;
      try {
        const out = await api("PUT", `/api/projects/${P(project)}/hypotheses/${P(hypId)}/nonscientific`, { count: on });
        toast(out.was_text !== out.now_text ? `The answer changed from ${out.was_text} to ${out.now_text}.` : `The answer stays ${out.now_text}.`, "ok", { small: out.was_text === out.now_text });
        await load();
      } catch (e) { sw.input.checked = !on; sw.input.disabled = false; showError(e); }
    });
    return sw;
  }

  // the reason under the switch while it is on: optional; saved on Save or Enter; an emptied one gives the usual reason
  // back. Each change is one research-log entry (nonscientific.set_counting).
  function nonsciReason(r) {
    const was = r.count_nonscientific_why || "";
    const why = fieldInput({ maxlength: 500, autocomplete: "off", value: was, placeholder: NONSCI_REASON, "data-hold": "nonsci-why" });
    const save = button({ kind: "quiet", disabled: true }, "Save reason");
    const f = field("Why they count here (optional)", why, { class: "answer-nonsci-why",
      help: "Shown on this page, in the assessment and in the Excel download, and kept in the research log. Left empty, the usual reason is given." });
    const row = h("div", { class: "answer-nonsci-why-row" });
    why.replaceWith(row);
    append(row, [why, save]);
    why.addEventListener("input", () => { save.disabled = why.value.trim() === was; });
    why.addEventListener("keydown", (e) => { if (e.key === "Enter" && !save.disabled) { e.preventDefault(); save.click(); } });
    save.addEventListener("click", async () => {
      const now = why.value.trim();
      save.disabled = true;
      try {
        await api("PUT", `/api/projects/${P(project)}/hypotheses/${P(hypId)}/nonscientific`, { count: true, why: now });
        toast(now ? "Your reason is saved." : "Your reason is taken away: the usual one is given again.", "ok", { small: true });
        await load();
      } catch (e) { save.disabled = false; showError(e); }
    });
    return f;
  }

  // "2 documents for, 1 partly, 1 against"
  function sidesText(b) {
    const n = b.docs_counted || 0;
    const docsOf = (k) => `${k} ${k === 1 ? "document" : "documents"}`;
    const bits = [[b.docs_supporting, "for"], [b.docs_partly, "partly for"], [b.docs_refuting, "against"]].filter(([k]) => k);
    if (!bits.length) return docsOf(n);
    const plain = bits.map(([k, w], i) => (i ? `${k} ${w}` : `${docsOf(k)} ${w}`)).join(", ");
    if (bits.reduce((t, [k]) => t + k, 0) <= n) return plain;
    // 0.12: a document on two sides is one document: "3 documents for, one of them also against", "1 document for and partly
    // for", "2 documents for, 2 against (3 documents in all)"
    const [[k0, w0], ...rest] = bits;
    if (k0 === n) return n === 1 ? `${docsOf(1)} ${[w0, ...rest.map(([, w]) => w)].join(" and ")}` : `${docsOf(k0)} ${w0}, ${rest.map(([k, w]) => `${k === 1 ? "one" : k} of them also ${w}`).join(", ")}`;
    return `${plain} (${docsOf(n)} in all)`;
  }



  // a split hypothesis in one line: which part decides the answer, and what the others are
  function decidingParts(parts) {
    const notOk = parts.filter((p) => p.status !== "supported");
    if (!notOk.length) return parts;
    const contra = notOk.filter((p) => p.status === "contradicted"), mixed = notOk.filter((p) => p.status === "contested");
    return contra.length ? contra : mixed.length ? mixed : notOk;
  }
  function partsLine(parts) {
    if (parts.every((p) => p.status === "supported")) return "Every part is supported, so the whole hypothesis is.";
    const bad = decidingParts(parts);
    const and = (xs) => (xs.length > 1 ? `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}` : xs[0]);
    return `${bad.length > 1 ? "Parts" : "Part"} ${and(bad.map((p) => p.part))} ${bad.length > 1 ? "decide" : "decides"} the answer.`;
  }

  function whatsNewText(w, single) {
    const what = single ? "this hypothesis" : "this part";
    if (!w.n) return w.terms && w.terms.length ? `nothing new was found for ${w.terms.join(", ")}: no unread excerpt contains these words.` : "nothing further matched, so no new excerpts were read.";
    const where = w.about === 0 ? ` (they are in the “not about ${what}” list, marked new)` : w.about === w.n ? " (marked new in the evidence list)" : ` (${w.about} in the evidence list, ${w.n - w.about} in the “not about” list, all marked new)`;
    return `${w.n} more ${w.n === 1 ? "excerpt" : "excerpts"} read${w.terms && w.terms.length ? ` for ${w.terms.join(", ")}` : ""}, ${w.about} of them about ${what}${where}.`;
  }

  // "Next to review": moves on from the card it went to last, in this order (0.12): the judgements that count in the
  // answer (those where the second opinion differs or the AI noted another group first), then the other flagged ones,
  // then the rest; cards with only a comment ("come back later") come last. It wraps around.
  // 0.18.1 (H5): worked out from the data, not from the cards in the page, as a long list draws only its first cards:
  // the same cards in the same order as the page shows them (partLists), each with the same marks the card carries.
  function reviewOrder() {
    const all = [];
    for (const part of (current && current.parts) || []) {
      const L = partLists(part);
      for (const p of [...L.shown, ...L.forYou, ...L.rest, ...L.unread]) if (!p.reviewed) all.push({ part, p });
    }
    const key = (e) => `${e.part.claim_id}|${e.p.passage_id}`;
    const noted = (e) => !e.p.reviewed && !!myNote(e.p);   // "come back later" (a comment of yours): after everything else
    const plain = all.filter((e) => !noted(e));
    const flagged = (e) => (e.p.second && !e.p.second.agrees) || !!e.p.scope_note;
    const groups = [plain.filter((e) => e.p.counted && flagged(e)), plain.filter((e) => e.p.counted),
      plain.filter(flagged), plain, all.filter(noted)];
    const seen = new Set(), out = [];
    for (const g of groups) for (const e of g) { if (!seen.has(key(e))) { seen.add(key(e)); out.push(e); } }
    return { list: out, key };
  }
  // The card of an excerpt: found in the page, or drawn first when it lies in a long list beyond the cards drawn so
  // far. claimId may be null (the first card of that excerpt). null when no card holds it (the table view).
  function findCard(claimId, passageId) {
    const sel = `${claimId ? `[data-claim="${CSS.escape(claimId)}"] ` : ""}[data-passage="${CSS.escape(passageId)}"]`;
    let el = box.querySelector(sel);
    if (el) return el;
    for (const l of lazies) {
      if (claimId && l.claim_id !== claimId) continue;
      if (!l.lazy.reveal((q) => q.passage_id === passageId)) continue;
      el = box.querySelector(sel);
      if (el) return el;
    }
    return null;
  }
  function goToCard(el) {
    const fl = el.closest("details");
    if (fl && !fl.open) { fl.open = true; openFolds.add(fl.dataset.fold); }
    el.scrollIntoView({ behavior: "smooth", block: "start" });
    el.classList.add("ev-flash"); setTimeout(() => el.classList.remove("ev-flash"), 1800);
    const first = el.querySelector(".judge button, .judge summary"); if (first) first.focus({ preventScroll: true });
  }
  // 0.19.17: "Show them" beside "judged N differently": every card where the second opinion differs, in the page's
  // order, reviewed or not ("Next to review" passes over excerpts you have judged), one per click, wrapping around
  function differing() {
    const out = [];
    for (const part of (current && current.parts) || []) {
      const L = partLists(part);
      for (const p of [...L.shown, ...L.forYou, ...L.rest]) if (p.second && !p.second.agrees) out.push({ part, p });
    }
    return out;
  }
  function goToDiffering() {
    if (evidenceView === "table") { evidenceView = "cards"; store("evidenceView", "cards"); draw(current); }
    const list = differing();
    if (!list.length) return;
    const i = differAt % list.length;
    differAt = i + 1;
    const e = list[i];
    const el = findCard(e.part.claim_id, e.p.passage_id);
    if (el) goToCard(el);
    if (list.length > 1) toast(`Where the second opinion differs: ${i + 1} of ${list.length}.`, "info", { small: true, ttl: 2500 });
  }
  function nextToReview(opts = {}) {
    if (evidenceView === "table") { evidenceView = "cards"; store("evidenceView", "cards"); draw(current); }   // the cards are what it goes to
    const { list, key } = reviewOrder();
    if (!list.length) { toast("Everything is reviewed.", "ok", { small: true, ttl: 2500 }); return; }
    let el = list.find((e) => !visitedNext.has(key(e)));
    if (!el) { visitedNext.clear(); el = list[0]; toast("Back to the first excerpt still to review: every one was shown once.", "info", { small: true, ttl: 3000 }); }
    visitedNext.add(key(el));
    const entry = el;
    el = findCard(entry.part.claim_id, entry.p.passage_id);   // draws it first when it lies beyond the cards drawn so far
    if (!el) return;
    // 0.12: past the evidence, it says that it now goes to the excerpts the AI found not about the hypothesis
    if (!opts.quiet && el.closest(".also-read") && !el.closest(".also-read").open) toast("The evidence is reviewed: next, the excerpts the AI found not about the hypothesis.", "info", { small: true, ttl: 4000 });
    goToCard(el);
  }

  const jumpTo = (id) => (e) => { e.preventDefault(); const t = document.getElementById(id); if (t) { t.scrollIntoView({ behavior: "smooth", block: "start" }); if (t.focus) t.focus({ preventScroll: true }); } };

  // ------------------------------------------------------------------------------------------
  // Documents added since the check (0.12: inside the answer card, as they can change the answer; nothing when none).
  function addedSince(r) {
    const added = r.docs_added_since || [];
    if (!added.length) return null;
    const n = added.length, m = added.filter((d) => d.matching).length;
    const busy = [...running.values()].filter((x) => x.kind === "read-new");
    const btn = button({ sm: true, disabled: busy.length > 0,
      title: m ? `The AI reads only ${m === 1 ? "that document" : "those documents"}, as a further search for ${r.decomposed ? "every part" : "this hypothesis"}. The check is not run again, so your reviews are kept.${m === n ? "" : " The others are marked as looked at."}`
        : "Nothing in them shares a word with the hypothesis. Marking them as looked at stops this notice; the check is not run again." },
      icon(m ? "play" : "check", { size: 13 }), m ? (m === 1 ? "Read it" : "Read them") : "Mark as looked at");
    btn.addEventListener("click", () => runReadNew(btn));
    const list = keptFold("added", { sm: true, class: "added-list-fold" }, n === 1 ? "Which one" : "Which ones",
      h("ul", { class: "added-list" }, added.map((d) => h("li", {}, h("a", { href: `#/doc/${encodeURIComponent(d.doc_id)}?from=${encodeURIComponent(hypId)}` }, d.title || "untitled"),
        h("span", { class: "muted" }, d.matching ? " · has matching excerpts" : " · nothing in it matches")))));
    // a notice with its one action; the AI line under the action (docs/DESIGN.md 4.4, 4.12)
    return notice({ kind: "info", icon: "upload", role: "status", class: "answer-added" },
      h("p", {}, `${n} ${n === 1 ? "document was" : "documents were"} added since this check; ${m === 0 ? "none has" : m === 1 ? "1 has" : `${m} have`} matching excerpts.`), list, busy.map((x) => x.mini.el),
      h("div", { class: "btn-row" }, m ? withAI(btn) : btn),
      m ? readsLine(m === 1 ? "only that document's excerpts" : "only those documents' excerpts") : null);
  }

  // ------------------------------------------------------------------------------------------
  // Roadmap N5: the documents this check never read. Asked again of the keyword search with the check's own words
  // (GET …/unread: nothing is read, no answer changes), after the page is drawn, and again only when the check read
  // more or the documents changed. A neutral count, never a verdict on a document. Nothing when both groups are empty.
  function refreshUnread(r) {
    const key = JSON.stringify([(r.parts || []).map((p) => [p.claim_id, (p.rounds_info || []).length, (p.passages || []).length]),
      (r.docs_added_since || []).length, r.documents_in_project]);
    if (key === unreadKey) { fillUnread(); return; }
    unreadKey = key;
    api("GET", `/api/projects/${P(project)}/hypotheses/${P(hypId)}/unread`)
      .then((u) => { if (unreadKey === key) { unread = u; fillUnread(); } })
      .catch(() => { if (unreadKey === key) unreadKey = null; });   // quiet: the page works without it
  }

  function fillUnread() {
    if (!unreadSlot || !unreadSlot.isConnected) return;
    replace(unreadSlot, unread ? unreadCard(unread) : null);
  }

  function unreadCard(u) {
    const m = u.matching_n || 0, z = u.no_word_n || 0, one = u.one_word_n || 0;
    if (!u.checked || (!m && !z)) return null;
    const docs = (n) => `${n} ${n === 1 ? "document" : "documents"}`;
    const list = (key, items, n) => keptFold(`unread:${key}`, { sm: true, class: "unread-list-fold" }, n === 1 ? "Which one" : "Which ones",
      h("ul", { class: "added-list unread-list" }, items.map((d) => h("li", {}, h("a", { href: `#/doc/${encodeURIComponent(d.doc_id)}?from=${encodeURIComponent(hypId)}` }, d.title || "untitled"))),
        n > items.length ? h("li", { class: "muted" }, `and ${n - items.length} more`) : null));
    const parts = [];
    if (m) {
      const busy = [...running.values()].filter((x) => x.kind === "read-unread");
      const btn = button({ sm: true, disabled: busy.length > 0 || !!u.waits,
        title: u.waits || `The AI reads the best excerpts of ${m === 1 ? "that document" : "those documents"} (up to one excerpt a document, at most 40 at a time), as a further search for ${current && current.decomposed ? "every part" : "this hypothesis"}. The check is not run again, so your reviews are kept.` },
        icon("play", { size: 13 }), m === 1 ? "Read it" : "Read these");
      btn.addEventListener("click", () => runReadUnread(btn));
      parts.push(h("div", { class: "unread-group" },
        h("p", {}, `${docs(m)} with the search words ${m === 1 ? "was" : "were"} never read in this check.`),
        list("matching", u.matching || [], m), busy.map((x) => x.mini.el),
        h("div", { class: "btn-row" }, withAI(btn)),
        u.waits ? h("p", { class: "muted small" }, u.waits) : null,
        readsLine(m === 1 ? "only that document's excerpts" : "only those documents' excerpts")));
    }
    if (z) {
      const other = button({ kind: "quiet", sm: true, title: "Opens “Search with other words” below: type words your documents might use.", onClick: openOtherWords },
        icon("search", { size: 13 }), "Search with other words");
      parts.push(h("div", { class: "unread-group" },
        h("p", {}, `${docs(z)} ${z === 1 ? "shares" : "share"} no word with this hypothesis or its search words: ${z === 1 ? "it may be" : "they may be"} off its topic, or say it in other words.`,
          one ? h("span", { class: "muted" }, ` ${docs(one)} more ${one === 1 ? "shares" : "share"} a single word with it.`) : null),
        list("none", u.no_word || [], z), h("div", { class: "btn-row" }, other)));
    }
    const help = helpMark("How is this counted?", "No excerpt of these documents was shown in this check. The keyword search is asked again with the check's own words (nothing is read): “with the search words” means an excerpt holds at least two different words of the hypothesis or its search words. Theory documents, documents added since the check, documents with no readable text and documents the check was limited away from are not counted. A document never read is not a weak one, and this changes no answer.", { size: 15 });
    return cardBox({ sm: true, class: "unread-card", title: "Documents not read in this check", titleId: "unread-h", level: "h3", help }, parts);
  }

  // "Search with other words": opens the box of every part (the first one gets the focus)
  function openOtherWords() {
    for (const p of (current && current.parts) || []) termsOpen.add(p.claim_id);
    draw(current);
    const input = box.querySelector(".more-terms:not([hidden]) input");
    if (input) { input.scrollIntoView({ behavior: "smooth", block: "center" }); input.focus({ preventScroll: true }); }
  }

  async function runReadUnread(btn) {
    btn.disabled = true;
    try {
      const res = await api("POST", `/api/projects/${P(project)}/hypotheses/${P(hypId)}/read-unread`);
      followJob(res.job.id, "read-unread", "Reading the documents not read yet", async (job, fresh) => {
        const me = job.result || {};
        let aboutN = 0;
        for (const rd of me.rounds || []) {
          const fp = (fresh.parts || []).find((x) => x.claim_id === rd.claim_id);
          if (!fp || !rd.passages) continue;
          newRound.set(rd.claim_id, rd.round);
          const newOnes = (fp.passages || []).filter((x) => x.round === rd.round);
          aboutN += newOnes.filter(about).length;
          if (newOnes.length && !newOnes.some(about)) openFolds.add(`rest:${rd.claim_id}`);
        }
        if (me.failed) {   // hunt phase 1 (CHECKS-3): nothing of it was kept, and the documents are still unread
          followNote = "Those documents could not be read: the AI's answers could not be used, even after three tries. They are still listed as not read. Read them again later, or choose another AI model in Settings.";
          toast("The documents could not be read.", "error", { small: true, ttl: 6000 });
          return;
        }
        const n = me.passages || 0, dr = me.documents_read || 0, left = me.left || 0;
        const docsWord = (k) => `${k} ${k === 1 ? "document" : "documents"}`;
        const leftLine = left ? ` ${docsWord(left)} with the search words ${left === 1 ? "is" : "are"} still unread: press again to read further.` : "";
        followNote = n ? `${n} more ${n === 1 ? "excerpt" : "excerpts"} read from ${docsWord(dr || 1)} with the search words, ${aboutN} of them about ${fresh.decomposed ? "a part of this hypothesis" : "this hypothesis"} (marked new below). Your reviews are kept.${leftLine}`
          : "No further excerpt of those documents could be read for this hypothesis.";
        toast(n ? `${n} more ${n === 1 ? "excerpt" : "excerpts"} read.` : "Nothing more was read.", n ? "ok" : "info", { small: true, ttl: 4000 });
      });
    } catch (e) { showError(e); btn.disabled = false; }
  }

  // ------------------------------------------------------------------------------------------
  // Another AI model (0.11.2): two distinct choices, side by side. A stronger model *replaces* the first reading
  // (the answer can change); a second opinion is *only compared* with it (the answer never changes). 0.12: one line
  // each; the longer story is behind the (?) mark.
  function modelsCard(r, allPassages) {
    // 0.8: on Claude (Claude Code, or the Claude API with a model per task) the auditor gives the second opinion
    const st = App.settings();
    const name = auditorName(st);
    const auditor = name ? `${name} (the auditor)` : null;
    const secondSet = auditor || (st.second_model || "").trim();
    const mainModel = auditor ? "" : (st.ollama_model || st.openai_model || "").trim();
    const secondUsable = secondSet && secondSet !== mainModel;
    const secondRead = r.second_read || 0;
    const read = r.excerpts_read ?? allPassages.length;
    const disagree = r.disagreements || 0;
    const busy = [...running.values()];
    // its head is made below, once the help is known
    // the model that gives second opinions, and where to change it: in the help, not in the flow
    const modelNote = secondUsable && !changingSecond ? h("span", { class: "ask-model" }, " Second opinions come from ", h("strong", { title: sizeHint(secondSet).trim() || null }, name || secondSet),
      name ? [", set in ", h("a", { href: "#/settings/routing" }, "Settings"), "."] : [". ", button({ kind: "quiet", sm: true, onClick: () => { changingSecond = true; draw(current); } }, "change")]) : null;
    const help = helpMark("What is the difference between the two?",
      h("span", {}, "A stronger model judges the excerpts again, and its judgements take the place of the first AI's, so the answer can change: a small mark beside the answer then says what it was at first, and each changed excerpt shows both readings. A second opinion is another model's own reading, shown beside the first AI's on each excerpt: it never changes the answer, and points you to excerpts worth reading yourself.", modelNote), { size: 15 });
    const card = cardBox({ class: "ask-card", title: "Ask another AI model", titleId: "ask-card-h", help });
    // 0.12: what has happened first, one line each; then the buttons side by side, what each does in its tooltip
    // (the help mark says it at length)
    const facts = [], buttons = [];
    let noStronger = null;   // said last: what has happened comes first
    const STRONG_WHAT = "It replaces the AI's judgements; the answer can change.", SECOND_WHAT = "Shown only for comparison: it never changes the answer.";
    const row = (btn, ...what) => {
      const explains = what.length === 1 && (what[0] === STRONG_WHAT || what[0] === SECOND_WHAT);
      if (btn) { btn.title = [explains ? what[0] : null, btn.title].filter(Boolean).join(" "); buttons.push(btn); }
      if (!btn || !explains) facts.push(h("p", { class: "ask-fact" }, ...what));
    };

    // the stronger model: replaces (no row when the AI chosen has none: the help mark says so)
    const rds = (r.parts || []).flatMap((p) => p.rounds_info || []);
    const canStep = rds.filter((x) => x.can_step_up).length;
    const stepping = rds.filter((x) => x.stronger_waiting).length;
    const stepped = rds.filter((x) => x.stepped_up).length;
    const sInfo = r.stronger || {};
    let strongState = STRONG_WHAT;
    if (stepped) {
      const n = sInfo.changed || 0;
      strongState = `A stronger model read ${stepped === rds.length ? (stepped === 1 ? "the search" : `all ${stepped} searches`) : `${stepped} of the ${rds.length} searches`} again and ${n ? `changed ${n} ${n === 1 ? "judgement" : "judgements"}` : "kept every judgement"}${r.status_before_stronger ? `; the answer was ${(STATUS_SHORT[r.status_before_stronger] || "").toLowerCase()} before` : ""}.`;
    }
    if (stepping) strongState = `Reading ${stepping === 1 ? "a search" : `${stepping} searches`} again; until then the first reading counts.`;
    if (!current.stronger_model && !stepped && !stepping) {
      // none for this AI: said beside a button that cannot be pressed, so the choice is not hidden
      // 0.14.3: worded for the reason the app gives (checks already on the top model are not "unset")
      const why = current.stronger_reason;
      noStronger = h("p", { class: "ask-fact" },
        why === "strongest_model" ? ["Checks already run on Fable, the strongest model: there is no stronger one to ask."]
        : why === "top_model" ? ["Checks already run on the strongest model your plan uses. ", h("a", { href: "#/settings/routing" }, "Turn on “Let the auditor use Fable”"), " for a stronger one."]
        : why === "model_per_task_off" ? ["The model for each task is switched off. ", h("a", { href: "#/settings/routing" }, "Turn it on in Settings"), "."]
        : why === "one_local_model" ? ["Only one local model is set. ", h("a", { href: "#/settings/routing" }, "Add a second local model in Settings"), "."]
        : ["No stronger model is set. ", h("a", { href: "#/settings/routing" }, "Set one in Settings"), "."]);
    } else if ((current.stronger_model && canStep) || stepped || stepping) {
      let strongBtn = null;
      if (current.stronger_model && canStep) {
        strongBtn = aiButton({ sm: true, disabled: busy.some((x) => x.kind === "stronger") }, stepped ? `Ask it for the ${canStep === 1 ? "new search" : `${canStep} new searches`}` : "Ask a stronger model");
        strongBtn.title = `The stronger model: ${current.stronger_model}`;
        strongBtn.addEventListener("click", () => runStronger(strongBtn));
      }
      row(strongBtn, strongState);
    } else {
      row(null, "Stronger model: nothing here for it to read again yet.");
    }

    // the second opinion: compares
    const allSecond = secondRead >= read && read > 0;
    const secState = secondRead ? `The second opinion read ${secondRead === read ? `all ${read}` : `${secondRead} of the ${read}`} excerpts and ${disagree ? `judged ${disagree} differently` : "judged every one the same way"}.` : SECOND_WHAT;
    // 0.19.17: where those excerpts are: a button that goes to each card in turn (the card's head says "Second opinion")
    const secFact = () => disagree && secondRead ? [secState, " ", button({ kind: "quiet", sm: true, class: "ask-show-differ",
      title: "Goes to each excerpt where the second opinion differs from the first AI, one per click. Each card says “Second opinion” in its head.",
      onClick: goToDiffering }, icon("arrow-right", { size: 13 }), disagree === 1 ? "Show it" : "Show them")] : [secState];
    if (secondUsable && !changingSecond) {
      let secBtn = null;
      if (!allSecond) {
        secBtn = aiButton({ sm: true, disabled: busy.some((x) => x.kind === "second-opinion"), title: auditor ? null : ONE_MODEL_NOTE }, secondRead ? "Second opinion on the rest" : "Get a second opinion");
        secBtn.addEventListener("click", () => runSecondOpinion(secBtn));
      }
      row(secBtn, ...secFact());
    } else if (secondRead) row(null, ...secFact());
    if (noStronger) facts.push(noStronger);
    if (facts.length) card.appendChild(h("div", { class: "ask-facts" }, facts));
    // one AI mark for the row of buttons, and the card's AI line at its foot (docs/DESIGN.md 4.4)
    if (buttons.length) card.appendChild(h("div", { class: "btn-row ask-buttons" }, withAI(buttons)));
    const picker = !auditor && !(secondUsable && !changingSecond);
    if (picker) card.appendChild(secondModelPicker(mainModel, secondUsable ? secondSet : "", busy.some((x) => x.kind === "second-opinion")));
    const jobs = busy.filter((x) => !x.passage_id && x.kind !== "read-new" && x.kind !== "read-unread" && x.kind !== "read-local").map((x) => x.mini.el);
    if (jobs.length) card.appendChild(h("div", { class: "stack ask-jobs" }, jobs));
    if (buttons.length || picker) card.appendChild(readsLine("the excerpts again", { class: "ask-reads", model: auditor ? null : secondSet || null }));
    return card;
  }

  // The model's size in plain words, from its name ("llama3.1:8b" -> 8 billion parameters).
  function sizeHint(name) {
    const m = /(\d+(?:\.\d+)?)\s*b\b/i.exec(name || "");
    return m ? ` (${m[1]}b: about ${m[1]} billion parameters; a larger model is usually better, but slower)` : "";
  }

  // No second model yet: choose one right here, from the other chat models the server has, and ask it, in one step.
  // The choice is saved in Settings (second_model) when the button is pressed.
  function secondModelPicker(mainModel, currentChoice, busy) {
    const sel = selectField({ sm: true, "aria-label": "Model for second opinions", disabled: true,
      title: "The number before “b” in a model's name is its size, in billions of parameters: a larger model is usually better, but slower." }, h("option", { value: "" }, "Looking for other models…"));
    const ask = aiButton({ sm: true, disabled: true, title: ONE_MODEL_NOTE }, "Get a second opinion");
    const state = h("span", { class: "muted small", "aria-live": "polite" });
    const box = h("div", { class: "second-pick" },
      h("p", { class: "ask-state muted" }, h("span", {}, currentChoice ? "Choose another model on this computer " : "Choose a model on this computer ", "(", h("a", { href: "#/settings/second" }, "Settings"), "):")),
      h("div", { class: "row res-second-row" }, sel, withAI(ask), currentChoice ? button({ kind: "quiet", sm: true, onClick: () => { changingSecond = false; draw(current); } }, "Keep it") : null, state));
    (serversOnce = serversOnce || api("GET", "/api/servers")).then((r) => {
      const models = [...new Set((r.servers || []).flatMap((x) => x.chat_models || []))].filter((m) => m !== mainModel);
      replace(sel, models.length ? [h("option", { value: "" }, "Choose a model…"), models.map((m) => h("option", { value: m, selected: m === currentChoice }, m))] : h("option", { value: "" }, "No other model is installed"));
      sel.disabled = !models.length;
      ask.disabled = !sel.value || busy;
      if (!models.length) state.textContent = "Ask whoever installed the app to add a model for second opinions (for Ollama: ollama pull <model>).";
      sel.addEventListener("change", () => { ask.disabled = !sel.value || busy; });
    }).catch(() => { replace(sel, h("option", { value: "" }, "The model server did not answer")); });
    ask.addEventListener("click", async () => {
      if (!sel.value) return;
      ask.disabled = true; state.textContent = "Saving the choice…";
      try {
        const r = await api("PUT", "/api/settings", { second_model: sel.value });
        App.state.settings = r.settings;
        changingSecond = false;
        await runSecondOpinion(ask);
      } catch (e) { showError(e); ask.disabled = false; state.textContent = ""; }
    });
    return box;
  }

  // Watches a follow-up job of this result; `onDone(job, fresh)` runs when it finished well, with the result as
  // fetched once for the re-draw (one request, not two). The page redraws either way.
  function followJob(jobId, kind, title, onDone, extra = {}) {
    // hunt phase 1: a second press of a button whose work runs already gets that job back from the app: it is
    // followed once (one panel, one note and one toast when it ends)
    if (running.has(jobId)) { draw(current); return running.get(jobId).w; }
    const mini = new MiniJob({ title, noun: "excerpt", engines: kind === "read-local" ? ["local"] : undefined });
    const w = watchJob(jobId, (job) => mini.update(job));
    running.set(jobId, { kind, mini, w, ...extra });
    watchers.push(w);
    w.promise.then(async (job) => {
      running.delete(jobId);
      let fresh = null;
      try { fresh = await fetchResult(); }   // null: a newer request was made, and draws
      catch (e) { if (e.status === 404) { await load(); return; } showError(e); }   // deleted meanwhile: load() says so
      if (job.state === "done") { try { await onDone(job, fresh || current); } catch (e) { showError(e); } }
      else if (job.state === "error") (extra.onError ? extra.onError(job) : jobFailed(job, (j) => followJob(j.id, kind, title, onDone, extra)));
      else if (job.state === "cancelled") toast("Stopped.", "info", { small: true, ttl: 2500 });
      if (fresh) { current = fresh; draw(fresh); }   // draw() keeps the scroll position, and the card the person acted on in place
    }).catch((e) => {
      // hunt phase 1 (PAGESA-6): the app no longer reports on the job (it started again, or does not answer): the
      // page is drawn again from the result as the app has it now, so no button stays disabled and no panel keeps
      // its Stop; the toast says how it ended is not known
      running.delete(jobId);
      toast(`${title}: the app no longer reports on this work, so how it ended is not known here. The page shows the result as the app has it now.`, "warn", { detail: e && e.message });
      load().catch(() => { if (current) draw(current); });
    });
    draw(current);
    return w;
  }

  // Run it again: the parts of the check that failed or were stopped, from their search on; what was answered, and your judgements, stay
  function runAgainRow(r) {
    if (!r.can_run_again) return null;
    const busy = [...running.values()].some((x) => x.kind === "run-again");
    return h("div", {}, h("div", { class: "btn-row" }, withAI(aiButton({ sm: true, disabled: busy, title: "The parts that were not read are searched for and read from the start. What was answered, and your judgements, stay.", onClick: (e) => runAgain(e.currentTarget) }, "Run it again"))), readsLine("the excerpts found again"));
  }
  async function runAgain(btn) {
    btn.disabled = true;
    try {
      const res = await api("POST", `/api/projects/${P(project)}/hypotheses/${P(hypId)}/run-again`, {});
      followJob(res.job.id, "run-again", "Running the check again", async () => { followNote = "The check was run again."; });
    } catch (e) { btn.disabled = false; showError(e); }
  }

  async function runReadNew(btn) {
    btn.disabled = true;
    try {
      // no body: the endpoint takes none (and does not read one, so a body would spill into the next request)
      const res = await api("POST", `/api/projects/${P(project)}/hypotheses/${P(hypId)}/read-new`);
      const matching = (current.docs_added_since || []).filter((d) => d.matching).length;
      followJob(res.job.id, "read-new", matching ? "Reading the new documents" : "Marking the new documents as looked at", async (job, fresh) => {
        const me = ((job.result && job.result.hypotheses) || []).find((x) => x.hyp_id === hypId) || {};
        const n = me.passages || 0;
        let aboutN = 0;
        for (const rd of me.rounds || []) {
          const fp = (fresh.parts || []).find((x) => x.claim_id === rd.claim_id);
          if (!fp || !rd.passages) continue;
          newRound.set(rd.claim_id, rd.round);
          const newOnes = (fp.passages || []).filter((x) => x.round === rd.round);
          aboutN += newOnes.filter(about).length;
          if (newOnes.length && !newOnes.some(about)) openFolds.add(`rest:${rd.claim_id}`);
        }
        const docs = me.documents || 0, match = me.matching || 0;
        if (me.failed) {   // hunt phase 1 (CHECKS-3): nothing of it was kept, and the documents wait for Read it again
          followNote = `The new ${match === 1 ? "document" : "documents"} could not be read: the AI's answers could not be used, even after three tries. ${match === 1 ? "It is" : "They are"} still listed as added since. Read ${match === 1 ? "it" : "them"} again later, or choose another AI model in Settings.`;
          toast("The new documents could not be read.", "error", { small: true, ttl: 6000 });
          return;
        }
        followNote = !match ? `${docs} ${docs === 1 ? "document" : "documents"} marked as looked at: nothing in ${docs === 1 ? "it" : "them"} matched this hypothesis.`
          : n ? `${match === 1 ? "The new document" : `The ${match} new documents`} with matching excerpts ${match === 1 ? "was" : "were"} read: ${n} more ${n === 1 ? "excerpt" : "excerpts"}, ${aboutN} of them about ${fresh.decomposed ? "a part of this hypothesis" : "this hypothesis"} (marked new below). Your reviews are kept${docs > match ? `; the ${docs - match === 1 ? "other document" : "other documents"} matched nothing and ${docs - match === 1 ? "is" : "are"} marked as looked at` : ""}.`
          : "The new documents were looked at, but none of their excerpts could be read for this hypothesis.";
        toast(n ? `${n} more ${n === 1 ? "excerpt" : "excerpts"} read from the new documents.` : "The new documents are marked as looked at.", "ok", { small: true, ttl: 4000 });
      });
    } catch (e) { showError(e); btn.disabled = false; }
  }

  async function runStronger(btn) {
    btn.disabled = true;
    try {
      const res = await api("POST", `/api/projects/${P(project)}/hypotheses/${P(hypId)}/stronger`, {});
      const before = current.status;
      followJob(res.job.id, "stronger", `A stronger model (${current.stronger_model}) reads the excerpts again`, async (job, fresh) => {
        const n = (fresh.stronger || {}).changed || 0;
        followNote = `A stronger model read the excerpts again and ${n ? `changed ${n} ${n === 1 ? "judgement" : "judgements"}` : "kept every judgement"}. Its reading counts${fresh.status !== before ? `: the answer is now ${(STATUS_SHORT[fresh.status] || "").toLowerCase()} (it was ${(STATUS_SHORT[before] || "").toLowerCase()})` : "; the answer stays the same"}.`;
        toast("The stronger model has read the excerpts again.", "ok", { small: true, ttl: 4000 });
      });
    } catch (e) { showError(e); btn.disabled = false; }
  }

  async function runSecondOpinion(btn) {
    btn.disabled = true;
    try {
      const res = await api("POST", `/api/projects/${P(project)}/second-opinion`, { hyp_ids: [hypId] });
      followJob(res.job.id, "second-opinion", "A second opinion: another model reads the excerpts", async (job, fresh) => {
        const d = fresh.disagreements || 0;
        followNote = `The second opinion is in for ${fresh.second_read || 0} ${fresh.second_read === 1 ? "excerpt" : "excerpts"}${d ? `; it differs from the first AI on ${d}: “Next to review” goes to ${d === 1 ? "it" : "those"} first. The answer is unchanged.` : " and matches the first AI on every one. The answer is unchanged."}`;
        toast("The second opinion is in.", "ok", { small: true, ttl: 4000 });
      });
    } catch (e) {
      if (e.status === 400) toast(e.message, "warn", { action: { href: "#/settings/second", text: "Choose a model for second opinions in Settings" } }); else showError(e);
      btn.disabled = false;
    }
  }

  // A follow-up job of this project started earlier (or on another page) and still running: show and follow it.
  async function adoptRunningJobs() {
    let jobs = [];
    // hunt phase 1.5: a failed look is not "nothing runs": looked at again a little later while the page is open
    try { jobs = (await api("GET", "/api/jobs")).jobs || []; } catch (_) { setTimeout(() => { if (box.isConnected) adoptRunningJobs(); }, 5000); return; }
    const titles = { reread: "Reading one excerpt again", "read-new": "Reading the new documents", "read-unread": "Reading the documents not read yet", "run-again": "Running the check again", "second-opinion": "A second opinion: another model reads the excerpts", stronger: "A stronger model reads the excerpts again", "read-local": READ_LOCAL_TITLE };
    for (const j of jobs) {
      if (j.project !== project || !titles[j.kind] || TERMINAL.has(j.state) || running.has(j.id)) continue;
      if ((j.kind === "stronger" || j.kind === "read-local" || j.kind === "read-unread" || j.kind === "run-again") && j.scope !== hypId) continue;   // work for another result
      followJob(j.id, j.kind, titles[j.kind], async (job) => {
        // hunt phase 1 (CHECKS-3): a reading whose AI answers could not be used kept nothing, and says so here too
        const res = job.result || {};
        const failed = j.kind === "read-unread" ? !!res.failed : j.kind === "read-new" ? ((res.hypotheses || []).find((x) => x.hyp_id === hypId) || {}).failed : false;
        if (failed) {
          followNote = j.kind === "read-new" ? "The new documents could not be read: the AI's answers could not be used, even after three tries. They are still listed as added since. Read them again later, or choose another AI model in Settings."
            : "Those documents could not be read: the AI's answers could not be used, even after three tries. They are still listed as not read. Read them again later, or choose another AI model in Settings.";
          toast(j.kind === "read-new" ? "The new documents could not be read." : "The documents could not be read.", "error", { small: true, ttl: 6000 });
          return;
        }
        followNote = { reread: "The AI has read an excerpt again.", "read-new": "The new documents were read.", "read-unread": "The documents with the search words were read.", "run-again": "The check was run again.", "second-opinion": "The second opinion is in.", stronger: "A stronger model has read the excerpts again; its reading counts.", "read-local": "Your local model has read the excerpts from documents marked Only a local AI." }[j.kind];
      }, j.kind === "read-local" ? { onError: memoryShort } : {});
    }
  }

  // "8 excerpts read in 5 of 6 documents"; "5 of 6" opens a line naming the documents not read
  function readSentence(all, docsRead, total) {
    const n = all.length;
    if (!n) return h("span", { class: "result-read" }, "nothing read yet");
    let docsEl = h("span", {}, `${docsRead} of ${total ?? docsRead} documents`);
    let unreadLine = null;
    if (total && docsRead < total) {
      unreadLine = h("span", { class: "muted small unread-line", hidden: !openFolds.has("unread") }, "…");
      const fill = async () => {
        try {
          const docs = (await api("GET", `/api/projects/${P(project)}/documents`)).documents || [];
          const readIds = new Set(all.map((p) => p.doc_id));
          const unread = docs.filter((d) => !readIds.has(d.doc_id)).map((d) => d.title || d.file);
          replace(unreadLine, unread.length ? `Not read for this check: ${unread.join("; ")}.` : "Every document was read.");
        } catch (e) { showError(e); }
      };
      let pinned = openFolds.has("unread");
      const show = (on) => { unreadLine.hidden = !on; docsEl.setAttribute("aria-expanded", on ? "true" : "false"); if (on) fill(); };
      docsEl = h("button", { class: "defined", type: "button", "aria-expanded": pinned ? "true" : "false", "aria-label": `${docsRead} of ${total} documents; which were not read?`,
        onClick: () => { pinned = !pinned; if (pinned) openFolds.add("unread"); else openFolds.delete("unread"); show(pinned); },
        onMouseenter: () => show(true), onMouseleave: () => { if (!pinned) show(false); }, onFocus: () => show(true), onBlur: () => { if (!pinned) show(false); } }, `${docsRead} of ${total} documents`);
      if (pinned) fill();
    }
    return h("span", { class: "result-read" }, `${n} `, definedTerm(n === 1 ? "excerpt" : "excerpts", "An excerpt is a stretch of a document of up to about 180 words. Documents are read excerpt by excerpt, and each excerpt is judged on its own."), " read in ", docsEl, unreadLine);
  }

  // A term with an explanation that opens on hover or focus and stays open on click or tap (no native tooltip).
  const definedTerm = (term, explanation) => popNote(h("button", { class: "defined", type: "button" }, term), explanation);

  // ------------------------------------------------------------------------------------------
  // 0.12: who says what, one document per row: its title, then what it says and where, each side with its judgement
  // mark ("● supports it: paragraph 9 of 9 · ● contradicts it: paragraph 5 of 9"). Wraps the same way on a phone.
  function whoSaysWhat(part) {
    const bal = part.balance || {};
    const who = part.who || [];
    if (!bal.docs_counted || !who.length) return null;
    const verbOf = { supports: "supports it", partly: "partly supports it", refutes: "contradicts it" };
    const sideOf = { supports: "supports", partially_supports: "partly", refutes: "refutes" };
    const order = { supports: 0, partly: 1, refutes: 2 };
    const docs = new Map();   // doc_id -> {title, sides: Map(side -> locations)}
    for (const w of who) {
      const d = docs.get(w.doc_id) || { title: w.title, sides: new Map() };
      d.sides.set(w.side, [...(d.sides.get(w.side) || []), ...(w.locations || [])]);
      docs.set(w.doc_id, d);
    }
    // counted excerpts of a document on a side `who` does not list (a document with supporting and partly supporting ones)
    for (const p of (part.passages || []).filter((x) => x.counted && x.verdict)) {
      const d = docs.get(p.doc_id), sd = sideOf[p.verdict];
      if (d && !d.sides.has(sd)) d.sides.set(sd, [p.location]);
    }
    const first = (d) => Math.min(...[...d.sides.keys()].map((k) => order[k]));
    const rows = [...docs.values()].sort((x, y) => first(x) - first(y));
    return h("ul", { class: "who who-list", "aria-label": "Who says what: the documents whose excerpts count" },
      rows.map((d) => h("li", {},
        h("span", { class: "who-title" }, d.title || "untitled"),
        h("span", { class: "who-sides" }, [...d.sides.entries()].sort((x, y) => order[x[0]] - order[y[0]]).flatMap(([sd, locs], i) => [
          i ? h("span", { class: "sep" }, " · ") : null, h("span", { class: `who-dot who-${sd}`, "aria-hidden": "true" }),
          h("span", { class: "who-side" }, `${verbOf[sd] || "counts"}${locs.filter(Boolean).length ? `: ${placesText(locs).replace(/ of \d+/g, "")}` : ""}`)])))));
  }

  // "page 1, paragraph 5", "page 1, paragraph 4" -> "page 1, paragraphs 4 and 5"; "paragraph 9 of 9", "paragraph 5 of 9"
  // -> "paragraphs 5 and 9 of 9" (0.12)
  function placesText(locs) {
    const and = (xs) => (xs.length > 1 ? `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}` : String(xs[0]));
    const pages = new Map(), ofs = new Map(), other = [];
    for (const l of new Set(locs.filter(Boolean))) {
      let m = /^page (\d+), paragraph (\d+)$/i.exec(l);
      if (m) { if (!pages.has(m[1])) pages.set(m[1], []); pages.get(m[1]).push(+m[2]); continue; }
      m = /^paragraph (\d+) of (\d+)$/i.exec(l);
      if (m) { if (!ofs.has(m[2])) ofs.set(m[2], []); ofs.get(m[2]).push(+m[1]); continue; }
      other.push(l);
    }
    const out = [];
    for (const [pg, ps] of pages) { ps.sort((x, y) => x - y); out.push(ps.length > 1 ? `page ${pg}, paragraphs ${and(ps)}` : `page ${pg}, paragraph ${ps[0]}`); }
    for (const [of, ps] of ofs) { ps.sort((x, y) => x - y); out.push(ps.length > 1 ? `paragraphs ${and(ps)} of ${of}` : `paragraph ${ps[0]} of ${of}`); }
    return [...out, ...other].join("; ");
  }

  // ------------------------------------------------------------------------------------------
  // The excerpts of a part as its cards list them (0.18.1: one place, for the cards and for "Next to review"): `shown`
  // the ones about it (those that count first), `forYou` the ones no model may read, `rest` the ones found not about it.
  function partLists(part) {
    const passages = part.passages || [];
    const judged = passages.filter(about);
    // 0.11: excerpts no model read (documents marked No AI, or Only a local AI without a local model) wait for you
    const waitingYou = passages.filter((p) => !about(p) && (p.waiting_for_you || p.waiting_local));
    // unread: the excerpts of a part stopped before it was read: nobody read them, so nothing is said of what they are about
    const unread = passages.filter((p) => p.stopped && !about(p) && !waitingYou.includes(p));
    const rest = passages.filter((p) => !about(p) && !waitingYou.includes(p) && !unread.includes(p));
    const byCount = [...judged.filter((x) => x.counted || x.user_verdict), ...judged.filter((x) => !(x.counted || x.user_verdict))];
    return { judged, shown: byCount, forYou: waitingYou.filter((p) => p.waiting_for_you), rest, unread };
  }

  // 0.18.1 (H5): a list of cards: all at once when short, else the first LIST_PAGE and the rest as the page scrolls
  // (lazyList; its footer says how many are drawn). A card drawn later is made from the data as it is then, so a
  // judgement saved meanwhile shows. [the list, its footer] to append.
  function evList(items, part) {
    const make = (q) => {
      const livePart = ((current && current.parts) || []).find((x) => x.claim_id === part.claim_id) || part;
      return evidenceCard((livePart.passages || []).find((x) => x.passage_id === q.passage_id) || q, livePart);
    };
    const el = h("div", { class: "ev-list" });
    if (items.length <= LIST_PAGE) { el.append(...items.map((p) => evidenceCard(p, part))); return [el]; }
    const lazy = lazyList({ items, render: make, pageSize: LIST_PAGE, list: el, noun: ["excerpt", "excerpts"] });
    lazies.push({ claim_id: part.claim_id, lazy });
    return [el, lazy.footer];
  }

  // the head of a split part: its claim, who says what, and its sentence. Marked, so a judgement's in-place update
  // can make them again (patchInPlace).
  function partHead(part, r) {
    const nodes = [h("div", { class: "part-head" },
      h("div", { class: "grow" }, h("p", { class: "part-claim" }, h("span", { class: "pn" }, `Part ${part.part}: `), part.claim),
        part.target ? h("div", { class: "res-part-target" }, codeChip(part.framework, part.target, part.target_description, r.code_label)) : null))];
    const who = whoSaysWhat(part);
    if (who) { who.classList.add("who-inline"); nodes.push(who); }
    else nodes.push(h("p", { class: "part-sentence" }, part.status === "uncertain" ? "Judged, but nothing was certain enough to count." : docsCountSentence(part.balance)));
    for (const n of nodes) n.dataset.live = "head";
    return nodes;
  }

  function partView(part, r, single) {
    const passages = part.passages || [];
    const { judged, forYou, rest, unread, shown: byCount } = partLists(part);
    const counted = passages.filter((p) => p.counted).length;
    // the evidence of one part lies on the page, not in a box: its excerpt cards are the cards (DESIGN.md 4.11, two levels)
    const card = h("section", { class: "part-card", "aria-label": single ? "Evidence" : `Part ${part.part}`, tabindex: "-1" });
    card.id = `part-${part.part}`;
    card.dataset.claim = part.claim_id;
    if (!single) card.append(...partHead(part, r));
    if (part.ended) {   // stopped before it was read, or a step of the check failed: why, and the way on
      card.appendChild(notice({ kind: part.ended.how === "failed" ? "error" : "attention" }, h("p", {}, part.ended.why), runAgainRow(r)));
    } else if (part.status === "failed" && part.errors && part.errors.length) {
      card.appendChild(notice({ kind: "error" }, h("p", {}, "The AI's answers could not be used, even after three tries."), runAgainRow(r), foldBox({}, "Technical details", h("ul", { class: "errors-list" }, part.errors.slice(0, 5).map((e) => h("li", {}, e))))));
    }
    if (part.local_failed) {
      const n = part.local_failed.passages;
      card.appendChild(notice({ kind: "attention", icon: "house" }, h("p", {}, `The local model's answers for ${n} ${n === 1 ? "excerpt" : "excerpts"} from documents marked Only a local AI could not be used, even after three tries; ${n === 1 ? "it is" : "they are"} shown without a judgement. Try again (perhaps with another local model, Settings → AI), or judge ${n === 1 ? "it" : "them"} yourself.`),
        h("div", { class: "btn-row" }, readLocalButton("Read them again")), aiWhere(localReads(), "local"),
        part.local_failed.errors.length ? foldBox({}, "Technical details", h("ul", { class: "errors-list" }, part.local_failed.errors.map((e) => h("li", {}, e)))) : null));
    }
    if (part.local_counted) {
      // I6: the local model's judgements of before suggestions-only still count here (an old answer is not changed in
      // silence); reviewing them makes them yours
      const n = part.local_counted;
      card.appendChild(notice({ kind: "attention", icon: "house" }, h("p", {}, `${n === 1 ? "One judgement" : `${n} judgements`} here ${n === 1 ? "was" : "were"} made by the local model before its readings became suggestions only, and ${n === 1 ? "it still counts" : "they still count"} in this answer. Review ${n === 1 ? "it" : "them"} (Agree, or judge differently): new readings by the local model count only once you judge them.`)));
    }
    if (part.status === "no_passages") {
      card.appendChild(notice({ kind: "attention", icon: "search-x" }, h("p", {}, "No part of your documents uses words close to this. Try other words below, rephrase the hypothesis, or add documents.")));
    }
    const what = single ? "this hypothesis" : "this part";
    // 0.12: a split hypothesis says per part what its evidence is; a single one says it once, above the cards
    // (not while an excerpt waits for a judgement: it can turn out to be about it)
    if (!judged.length && rest.length && rest.length + unread.length === passages.length) {
      card.appendChild(h("p", { class: "part-sentence" }, `None of the ${rest.length} ${rest.length === 1 ? "excerpt" : "excerpts"} read is about ${what}.`));
    }
    if (part.waiting_local) card.appendChild(readLocalNotice(part));
    if (evidenceView === "table") {
      card.appendChild(h("p", { class: "muted small table-note" }, icon("list-checks", { size: 13 }), ` The ${passages.length} ${passages.length === 1 ? "excerpt" : "excerpts"} ${unread.length ? "chosen" : "read"} for ${what} ${passages.length === 1 ? "is" : "are"} in the table above; click a row to open it as a card.`));
    } else {
      if (judged.length) card.append(...evList(byCount, part));
      if (forYou.length) {
        const chosen = forYou.filter((p) => p.by_choice).length;
        const suggested = forYou.filter((p) => p.suggestion).length;   // I6: read by the local model, which only suggests
        card.appendChild(h("div", { class: "evidence-head" }, h("h3", {}, `Awaiting manual review: ${forYou.length} ${forYou.length === 1 ? "excerpt" : "excerpts"}`),
          h("span", { class: "muted small" }, suggested === forYou.length ? `The local model on this computer read ${suggested === 1 ? "this one" : "these"} and marked what it found; its suggestions decide nothing. Judge each one: only your judgements count.`
            : suggested ? `The local model on this computer read ${suggested} of these and marked what it found (its suggestions decide nothing); no AI read the others. Judge each one: only your judgements count.`
            : chosen === forYou.length ? `You chose to judge ${chosen === 1 ? "this one" : "these"} yourself rather than start the local model. Your judgement counts like any other.`
            : chosen ? `You chose to judge ${chosen} of these yourself rather than start the local model; no AI may read the others (their documents are marked No AI, or Only a local AI without a local model). Your judgement counts like any other.`
            : "No AI may read these (their documents are marked No AI, or Only a local AI without a local model). Your judgement counts like any other."),
          // 0.19.12: changed your mind: the local model reads them after all (what you judged meanwhile still counts)
          chosen ? [h("div", { class: "btn-row local-again" }, withAI(aiButton({ sm: true, title: "They wait for your local model again, and it starts reading them on this computer. Judgements you gave meanwhile stay and still count.",
            onClick: (e) => localAgain(e.currentTarget, chosen) }, chosen === 1 ? "Read it again" : "Read them again"))), aiWhere(localReads(), "local")] : null));
        card.append(...evList(forYou, part));
      }
      if (rest.length) {
        card.appendChild(keptFold(`rest:${part.claim_id}`, { sm: true, class: "also-read", summaryTitle: "Listed so you can check the search; you can judge them yourself" }, `${rest.length} ${rest.length === 1 ? "excerpt" : "excerpts"} read that ${rest.length === 1 ? "is" : "are"} not about ${what}`,

          ...evList(rest, part)));
      }
      if (unread.length) {
        card.appendChild(keptFold(`unread:${part.claim_id}`, { sm: true, class: "also-read", summaryTitle: "Chosen for this check before it was stopped; you can judge them yourself" }, `${unread.length} ${unread.length === 1 ? "excerpt" : "excerpts"} not read`,
          ...evList(unread, part)));
      }
    }
    card.appendChild(moreRow(part, r));
    return card;
  }

  // 0.12: the evidence section's head: the title with the switch between cards and a compact table (remembered in
  // this browser); what is about the hypothesis and what counts at your strictness (changed for this page in place);
  // that highlights are checked quotes and that your judgement replaces the AI's.
  function evidenceHead(r, allPassages, single) {
    const n = allPassages.length;
    const aboutN = allPassages.filter(about).length;
    const countedN = allPassages.filter((p) => p.counted).length;
    const below = allPassages.filter((p) => p.verdict && !p.counted && !p.nonscientific).length;   // 0.18.6: not those, they never count
    const set = (v) => { if (v === evidenceView) return; evidenceView = v; store("evidenceView", v); draw(current); };
    const viewChoice = () => choice({ sm: true, class: "view-toggle", label: "How to show the excerpts", value: evidenceView, onPick: set, options: [
      ["cards", "Cards", null, "The full text of each excerpt, with its quote, your judgement and the AI's"],
      ["table", "Table", null, "One row per excerpt, with your decisions; click a row to open its card"]] });
    const temp = Math.abs(threshold - setting) > 1e-9;
    const help = helpMark("About strictness",
      h("span", {}, `Your strictness decides which of the AI's judgements count in the answer: only those the AI was at least ${Math.round(threshold * 100)}% sure of${below ? ` (${below} ${below === 1 ? "was" : "were"} less sure here)` : ""}. Your own judgements always count. The AI's certainty is its own estimate, not a check of whether it is right.`,
        " ", button({ kind: "quiet", sm: true, onClick: openStrictness }, "Try another strictness on this page")), { size: 13 });
    const strict = h("span", { class: "nowrap ev-strict", id: "strictness", tabindex: "-1" }, `at ${strictness(threshold)} strictness${temp ? " (this page only)" : ""}`, help);
    // 0.12: one line: what counts (said by the answer already when nothing does), and the two rules
    const count = single ? `${countedN} of ${aboutN} ${aboutN === 1 ? "excerpt counts" : countedN === 1 ? "excerpts counts" : "excerpts count"} `
      : `${countedN} of ${aboutN} ${aboutN === 1 ? "judgement counts" : countedN === 1 ? "judgements counts" : "judgements count"} across the parts `;   // hunt phase 1 (PAGESA-10): the noun as the line above
    return h("div", { class: "ev-section-head" },
      h("div", { class: "ev-title-row" }, h("h2", {}, "Evidence"),
        n ? viewChoice() : null),
      n ? h("p", { class: "ev-section-sub" }, h("span", { class: "ev-count" }, count, strict,
        temp ? [" ", button({ kind: "quiet", sm: true, onClick: () => setThreshold(setting) }, "Back to my strictness")] : null),
        h("span", { class: "ev-rules" }, "Every quote is checked against its document; your judgement overrides the AI's.")) : null);
  }

  // "change" beside the strictness: the slider under Technical details, for this page only
  function openStrictness() {
    openFolds.add("tech");
    const d = box.querySelector('[data-fold="tech"]');
    if (d) d.open = true;
    const slider = box.querySelector("#thr");
    if (slider) { slider.scrollIntoView({ behavior: "smooth", block: "center" }); slider.focus({ preventScroll: true }); }
  }

  // One compact row per excerpt read, in the cards' order (part by part: evidence first, then the ones not about it).
  function excerptTable(parts, single) {
    const rows = [];
    for (const part of parts) {
      const ps = part.passages || [];
      for (const p of [...ps.filter(about), ...ps.filter((x) => !about(x))]) rows.push([part, p]);
    }
    const split = parts.length > 1;
    const open = (part, p) => { evidenceView = "cards"; store("evidenceView", "cards"); returnTo = { claim_id: part.claim_id, passage_id: p.passage_id }; draw(current); };
    const yours = (p) => p.user_verdict ? h("span", { class: `it ${p.changed ? "corrected" : ""}` }, icon(p.changed ? "note" : "check", { size: 12 }), `${p.judged_by && p.judged_by !== "you" ? `${p.judged_by}: ` : ""}${p.user_verdict === "not_relevant" ? "Not about this" : GRADE_TEXT[p.user_verdict]}`) : myNote(p) ? h("span", { class: "muted" }, "your comment") : h("span", { class: "faint" }, "—");
    const second = (p) => {
      if (!p.second) return h("span", { class: "faint" }, "—");
      const you = myVerdict(p) ? (myVerdict(p) === "not_relevant" ? null : myVerdict(p)) : undefined;   // your own, not a colleague's in force
      const agreesYou = you === undefined ? null : (p.second.verdict || null) === you;
      const ok = agreesYou === null ? !!p.second.agrees : agreesYou;
      const words = `${gradeWords(p.second.verdict, p.second.confidence)} · ${agreesYou === null ? (p.second.agrees ? "same as the AI" : "differs from the AI") : (agreesYou ? "same as you" : "differs from you")}`;
      return ok ? h("span", { class: "it" }, icon("check", { size: 12 }), words) : tag({ kind: "attention" }, words);
    };
    // one row (0.18.1: a function, so a judgement's in-place update can make the row again); `key` finds it
    const exRow = (part, p, i) => h("tr", { "data-ex-key": `${part.claim_id}|${p.passage_id}`, class: `row-link ex-row ex-${p.verdict || "none"}${p.reviewed ? " ex-reviewed" : ""}`, tabindex: "0", onClick: () => open(part, p), onKeydown: (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(part, p); } } },
        h("td", { class: "num muted" }, String(i + 1)),
        split ? h("td", { "data-label": "Part" }, `Part ${part.part}`) : null,
        h("td", { "data-label": "Document", class: "ex-doc" }, h("span", { class: "serif" }, p.title || "untitled"), retractedMark(p.doc_id, project), p.scope_note ? h("div", { class: "small" }, tag({ kind: "attention" }, `about another group: ${p.scope_note}`)) : null),
        h("td", { "data-label": "Where", class: "small muted" }, p.location || p.span || ""),
        h("td", { "data-label": "AI's judgement" }, h("span", { class: "it" }, judgementIcon(p.ai_verdict, 12), gradeWords(p.ai_verdict, p.confidence)), p.reread ? h("div", { class: "small muted" }, "read again") : null),
        h("td", { "data-label": "Your judgement" }, yours(p)),
        h("td", { "data-label": "Counts" }, p.verdict ? (p.counted ? h("span", { class: "it" }, icon("check", { size: 12 }), "counts") : h("span", { class: "muted small" }, p.nonscientific ? "non-scientific" : "too uncertain")) : h("span", { class: "muted small" }, "not about it")),
        h("td", { "data-label": "Second opinion", class: "small" }, second(p)));
    const table = h("table", { class: "table table-responsive ex-table" },
      h("thead", {}, h("tr", {}, h("th", { scope: "col" }, "#"), split ? h("th", { scope: "col" }, "Part") : null, h("th", { scope: "col" }, "Document"), h("th", { scope: "col" }, "Where"), h("th", { scope: "col" }, "AI's judgement"), h("th", { scope: "col" }, "Your judgement"), h("th", { scope: "col" }, "Counts"), h("th", { scope: "col" }, "Second opinion"))),
      h("tbody", {}, rows.map(([part, p], i) => exRow(part, p, i))));
    makeExRow = exRow;
    return cardBox({ class: "ex-table-card", title: `All ${rows.length} excerpts read`, titleId: "ex-table-h" },
      h("p", { class: "muted small ex-table-note" }, "In the same order as the cards; your judgements count whatever the AI's certainty."),
      h("div", { class: "table-wrap" }, table));
  }

  // What was searched for in each round, and the AI's note on that round's excerpts: 0.12, one quiet line each (how
  // many excerpts a search reads is under Technical details).
  function roundsBlock(part, r) {
    const rounds = part.rounds_info || [];
    if (!rounds.length) return h("div");
    const own = new Set((r.text + " " + (part.claim || "")).toLowerCase().split(/[^a-z0-9]+/i).filter(Boolean));
    const box = h("div", { class: "rounds" });
    for (const rd of rounds) {
      const terms = (rd.terms || []).filter((t) => !own.has(String(t).toLowerCase()));
      const isNew = newRound.get(part.claim_id) === rd.round;
      const corrected = (part.passages || []).some((p) => p.round === rd.round && p.changed);
      box.appendChild(h("div", { class: "round-row" },
        h("p", { class: "round-head" }, icon("search", { size: 13 }),
          h("span", {}, `${rounds.length > 1 ? `Search ${rd.round}` : "Searched"} for ${terms.length ? `the hypothesis's words and ${terms.join(", ")}` : "the hypothesis's words"} · ${rd.passages} ${rd.passages === 1 ? "excerpt" : "excerpts"} read`),
          isNew ? tag({}, "new") : null),
        (rd.parts || []).length > 1 ? h("p", { class: "round-readers" }, icon("house", { size: 12 }), " ", rd.parts.map((x) => READ_BY_ROUND[x.read_by] ? READ_BY_ROUND[x.read_by](x.passages) : `${x.passages}`).join(" · ")) : null,
        rd.ai_note ? h("p", { class: "ai-note" }, icon("quote", { size: 13 }), h("span", {}, corrected ? "The AI's note, before your corrections: " : "The AI's note: ", rd.ai_note)) : null,
        strongerLine(rd, r)));
    }
    const tried = triedTerms.get(part.claim_id) || [];
    if (tried.length) box.appendChild(h("div", { class: "round-row" }, h("p", { class: "round-head" }, icon("search-x", { size: 13 }), h("span", {}, `You also tried ${tried.join(", ")}: nothing new was found.`))));
    return box;
  }

  // 0.11: excerpts that wait for the local model (a check made in a Claude chat, or while the app was closed)
  // 0.13.11: while it reads, the button gives way to what the local model is doing, with Stop (it only greyed out)
  function readLocalButton(label) {
    const job = [...running.values()].find((x) => x.kind === "read-local");
    if (job && !localJobShown) { localJobShown = true; return job.mini.el; }
    if (job) return h("span", { class: "muted small" }, "Your local model reads these too (see above).");
    const btn = aiButton({ kind: "main", sm: true }, label);
    btn.addEventListener("click", async () => {
      setBusy(btn, true);
      try { await startReadLocal(false); } catch (e) { showError(e); setBusy(btn, false); }
    });
    return withAI(btn);
  }

  // the house line's words under "Read them again" / "Read them now": only a model on this computer reads these excerpts
  const localReads = () => `Your local model (${App.settings().restricted_model || "chosen in Settings › AI"}) reads them on this computer: they never leave it.`;

  async function startReadLocal(force) {
    const r = await api("POST", `/api/projects/${P(project)}/hypotheses/${P(current.hyp_id)}/read-local`, force ? { force: true } : {});
    followJob(r.job.id, "read-local", READ_LOCAL_TITLE, async () => { followNote = "Your local model has read the excerpts from documents marked Only a local AI."; }, { onError: memoryShort });
  }

  // 0.19.8: "Judge it myself": the excerpts that wait for the local model wait for you instead (no model is started)
  async function judgeLocalYourself(n) {
    await api("POST", `/api/projects/${P(project)}/hypotheses/${P(current.hyp_id)}/judge-local`, {});
    toast(`${n === 1 ? "The excerpt waits" : `The ${n} excerpts wait`} for your judgement: see Awaiting manual review below.`, "ok", { small: true });
    await load();
  }

  // 0.19.12: the way back from "Judge it myself": the excerpts wait for the local model again, and it starts at once
  // (with too little memory free, the dialog of Start offers Start it anyway; the panel offers Judge it myself again)
  async function localAgain(btn, n) {
    btn.disabled = true;
    try {
      await api("POST", `/api/projects/${P(project)}/hypotheses/${P(current.hyp_id)}/local-again`, {});
      toast(`${n === 1 ? "The excerpt goes" : `The ${n} excerpts go`} back to your local model.`, "ok", { small: true });
      await load();
      await startReadLocal(false);
    } catch (e) { showError(e); btn.disabled = false; }
  }

  // 0.13.11: the local model was not started, as the computer has too little memory free: the person decides
  async function memoryShort(job) {
    if (job.error_kind !== "memory") { showError({ message: job.error, kind: job.error_kind }); return; }
    const go = await confirmDialog({ title: "Too little memory free for your local model", message: h("div", {},
      h("p", {}, job.error),
      h("p", {}, "You can start it anyway: the computer may then become very slow, or stop answering for a while, until the model has finished."),
      aiWhere(localReads(), "local")),
      confirmText: "Start it anyway", confirmIcon: "play", danger: false });
    if (go) { try { await startReadLocal(true); } catch (e) { showError(e); } }
  }

  function readLocalNotice(part) {
    // 0.19.4: the local model's own panel (lib.js localPanel: its memory against what is free, Start, Start it anyway);
    // while it reads, the job's line as before
    if (![...running.values()].some((x) => x.kind === "read-local")) {
      return h("div", { class: "wait-local" }, localPanel({ count: part.waiting_local, noun: "excerpt", model: App.settings().restricted_model,
        head: `${part.waiting_local} ${part.waiting_local === 1 ? "excerpt comes" : "excerpts come"} from documents marked Only a local AI and ${part.waiting_local === 1 ? "waits" : "wait"} for your local model`,
        blocking: true, load: true, onStart: (force) => startReadLocal(force),
        // 0.19.8: or judge them yourself, without starting the model: they wait under "Awaiting manual review"
        onYourself: () => judgeLocalYourself(part.waiting_local), yourselfText: part.waiting_local === 1 ? "Judge it myself" : "Judge them myself",
        yourselfNote: `${part.waiting_local === 1 ? "It then waits" : "They then wait"} for your judgement, marked Awaiting manual review; no model reads ${part.waiting_local === 1 ? "it" : "them"}.` }));
    }
    const btn = readLocalButton("Read them now");
    return notice({ kind: "info", icon: "house", class: "wait-local" },
      h("p", {}, `${part.waiting_local} ${part.waiting_local === 1 ? "excerpt comes" : "excerpts come"} from documents marked Only a local AI and ${part.waiting_local === 1 ? "waits" : "wait"} for the local model.`),
      h("div", { class: "btn-row" }, btn, h("span", { class: "muted small" }, "Without a local model (Settings → AI) they wait for your judgement.")), aiWhere(localReads(), "local"));
  }

  // What a stronger model did with one search (0.11.2: asking for one is in "Ask another AI model", for the whole result)
  function strongerLine(rd, r = {}) {
    if (rd.waiting) return queueNotice({ text: `${agentTitle()} reads this search's excerpts`, command: r.queue_command }, { foldType: true });
    if (rd.stronger_waiting) return h("div", { class: "muted small" }, icon("inbox", { size: 12 }), " A stronger model reads these excerpts again; until then the first reading counts.");
    if (rd.stepped_up) return h("div", { class: "muted small" }, icon("layers", { size: 12 }), " A stronger model read these excerpts again; its reading counts (each changed excerpt shows the first one).");
    return null;
  }

  // 0.11.2: where the second opinion's quote is in the excerpt (it gives its own), or null
  function secondQuote(p) {
    const q = p.second && p.second.verdict ? p.second.quote : null;
    if (!q) return null;
    const t = String(p.text || "");
    const i = t.indexOf(q);   // a string index: the place is kept as the app counts, like the quote’s own
    return i >= 0 ? { start: indexToCp(t, i), end: indexToCp(t, i + q.length) } : null;
  }

  // 0.11.2: when the second opinion quoted another sentence, a switch for which of the two quotes the passage
  // highlights (0.12: on the card's note line; that the second opinion differs is a fact in the card's head)
  function secondQuoteSwitch(p, part) {
    const key = pendingKey(p, part);
    const sq = secondQuote(p);
    if (!sq || (sq.start === p.quote_start && sq.end === p.quote_end)) return null;
    const on = secondShown.has(key);
    const flip = (v) => () => { if (v === on) return; if (v) secondShown.add(key); else secondShown.delete(key); draw(current); };
    return h("span", { class: "so-flip" },
      "Highlight the quote of: ", choice({ sm: true, label: "Which quote the excerpt highlights", value: on ? "second" : "first", onPick: (v) => flip(v === "second")(),
        options: [["first", p.quote_by === "you" ? "yours" : p.quote_by === "colleague" ? `${p.quote_by_name || "a colleague"}’s` : "the AI"], ["second", "the second opinion"]] }));
  }

  // 0.18.6: the badge of a judgement of a Non-scientific document's excerpt: drawn as one that does not count, with
  // its own reason (not the strictness's)
  function nonsciBadge(p) {
    if (!p.nonscientific || !p.verdict) return null;
    const b = gradeBadge(p.verdict, true);
    b.title = "Not counted: its document is marked Non-scientific";
    return b;
  }

  function evidenceCard(p, part) {
    const v = p.verdict || "none";
    const yours = !!p.user_verdict;
    const isNew = newRound.get(part.claim_id) === p.round;
    const pct = p.confidence !== null && p.confidence !== undefined ? ` (${Math.round(p.confidence * 100)}%)` : "";
    const card = h("article", { class: `ev ev-${v} ${p.counted ? "" : "ev-uncounted"} ${p.changed ? "ev-yours" : ""}`, "aria-label": `${p.verdict ? GRADE_TEXT[p.verdict] : "Not about this"}: ${p.title || "untitled"}` });
    card.dataset.passage = p.passage_id;
    card.dataset.reviewed = p.reviewed ? "1" : "0";
    card.dataset.counted = p.counted ? "1" : "0";
    card.dataset.disagree = p.second && !p.second.agrees ? "1" : "0";
    card.dataset.scope = p.scope_note ? "1" : "0";
    card.dataset.comment = !p.reviewed && myNote(p) ? "1" : "0";   // "come back later": after everything else (your own comment)
    card.dataset.claim = part.claim_id;
    const pending = pendingQuote.get(pendingKey(p, part)) || null;
    // 0.12: the head: the judgement and at most two quiet facts (who judged it, or the AI's certainty and whether it
    // counts; a second opinion that differs); who read it, when that differs from card to card, at the far end.
    // Certainty in words; the percentage is in the tooltip and under More.
    const top = h("div", { class: "ev-top" });
    const fact = (text, extra = {}) => h("span", { class: "ev-fact", ...extra }, text);
    const aiSaid = p.suggestion ? (p.suggestion.lean ? `the local model suggested ${GRADE_TEXT[p.suggestion.lean].toLowerCase()}` : "the local model only pointed")
      : p.ai_verdict ? `the AI said ${GRADE_TEXT[p.ai_verdict].toLowerCase()}` : "the AI said not about this";
    const pctN = p.confidence !== null && p.confidence !== undefined ? Math.round(p.confidence * 100) : null;
    const word = p.certainty || (pctN !== null ? `${pctN}%` : "");
    const who = p.judged_by && p.judged_by !== "you" ? p.judged_by : null;   // 0.14: a colleague's judgement counts here
    if (yours && p.changed) {
      append(top, [nonsciBadge(p) || gradeBadge(p.verdict, false), h("span", { class: "ev-fact ev-yours-fact", title: who ? `You have not judged this excerpt: ${who}’s judgement counts in your copy until you do.` : null }, who ? personMark([who]) : icon("user", { size: 12 }), `${who ? `${who}’s` : "Your"} judgement${p.read_by === "you" ? "" : ` (${aiSaid})`}`)]);
    } else if (yours) {
      append(top, [nonsciBadge(p) || gradeBadge(p.verdict, false), h("span", { class: "ev-fact ev-yours-fact", title: who ? `You have not judged this excerpt: ${who}’s judgement counts in your copy until you do.` : null }, who ? personMark([who]) : icon("user", { size: 12 }), ownToJudge(p) || (p.suggestion && !p.suggestion.lean) ? `${who ? `${who}’s` : "Your"} judgement` : p.suggestion ? `${who || "You"} agreed with the local model` : `${who || "You"} agreed with the AI`)]);   // 0.19.12: no AI read it, so nobody agreed with one
    } else if (p.waiting_for_you) {
      // 0.19.8: the tag "Awaiting manual review", and why no model read it (you chose to, or no model may)
      append(top, [tag({ kind: "attention", icon: "user" }, "Awaiting manual review"),
        fact(p.suggestion ? suggestionWords(p) : p.by_choice ? "you chose to judge it instead of the local model" : waitReason(p.access, current && current.words_access),
          p.suggestion ? { title: "A suggestion only: the local model on this computer decides nothing. Your judgement of this excerpt is what counts." } : {})]);
    } else {
      // a judgement that does not count: its badge without fill, a dashed edge (the one meaning of a dashed edge)
      append(top, [nonsciBadge(p) || gradeBadge(p.verdict, !!p.verdict && !p.counted)]);
      // the reason it does not count: below the strictness, or (0.15: said, not left to contradict the certainty) its
      // round of reading did not finish
      // hunt phase 1 (PAGESA-9): the server says when the round failed; otherwise it is below the strictness this page shows
      const below = p.round_failed !== undefined ? !p.round_failed : !(p.confidence !== null && p.confidence !== undefined && p.confidence >= threshold);
      if (p.verdict && !p.counted && !p.nonscientific) append(top, [h("span", { class: "ev-fact ev-uncounted-fact", title: below ? [certaintyHelp(p), "It is below your strictness: it counts once you judge it yourself (agreeing or otherwise)."].filter(Boolean).join(" ")
        : "The round of reading that gave this judgement did not finish, so the AI's judgements in it do not count. It counts once you judge it yourself (agreeing or otherwise)." }, "Not counted")]);
      if (p.verdict && word) append(top, [fact(`Certainty: ${word}`, { title: certaintyHelp(p) })]);
      else if (!p.verdict && p.waiting_local) append(top, [fact("Waiting for the local model")]);
      else if (myNote(p)) append(top, [fact("Your comment", { title: "You wrote a comment on this excerpt but have not judged it: the AI's judgement still counts" })]);
    }
    // 0.18.6: an excerpt of a document marked Non-scientific: judged and shown, never counted (yours neither)
    if (p.nonscientific) append(top, [h("span", { class: "ev-fact ev-uncounted-fact", title: "Its document is marked Non-scientific: it reports no method or data of its own. Its judgement is shown, but never counts in the answer, whoever made it. Change the mark on the document's page." }, icon("newspaper", { size: 12 }), p.verdict ? "Not counted: non-scientific" : "Non-scientific")]);
    // 0.19.0 (K3): marked Non-scientific, but this hypothesis counts them (its own setting, above the evidence)
    else if (p.nonscientific_counted) append(top, [h("span", { class: "ev-fact", title: "Its document is marked Non-scientific. This hypothesis counts non-scientific documents (the switch under its answer), so its judgement counts here as any other; in other checks it does not." }, icon("newspaper", { size: 12 }), "Non-scientific, counted here")]);
    if (p.second && !p.second.agrees) append(top, [h("span", { class: "ev-fact ev-second", title: `Another model${p.second.model ? ` (${p.second.model})` : ""} read this excerpt on its own and judged it differently. It is shown for comparison only and never changes the answer.` }, h("span", { class: `who-dot who-${{ supports: "supports", partially_supports: "partly", refutes: "refutes" }[p.second.verdict] || "none"}`, "aria-hidden": "true" }), `Second opinion: ${p.second.verdict ? GRADE_TEXT[p.second.verdict].toLowerCase() : "not about this"}`)]);
    if (isNew) append(top, [tag({}, "new")]);
    if (p.read_by && !p.waiting_for_you && !oneReader) append(top, [h("span", { class: "spacer" }), readByChip(p)]);
    card.appendChild(top);
    if ((p.others || []).length) card.appendChild(othersLine(p));
    const hist = p.ai_history || [];
    if (p.reread && hist.length) {
      const first = hist[0];
      const info = p.reread_info || {};
      // 0.20.3: says which model read it again (and which read it first), in one line; the reminder that a re-read is
      // still an AI's reading is in its title, not a line of its own
      const stepped = hist[hist.length - 1].why === "stepped up";
      const now = p.ai_model ? ` (${p.ai_model})` : "";
      const was = first.model && first.model !== p.ai_model ? `, first ${first.model}` : "";
      card.appendChild(notice({ kind: "info", icon: "refresh", class: "reread-line", title: "A re-read is still an AI's reading: judge the excerpt yourself." },
        h("div", {},
          h("div", {}, stepped ? `Re-read by a stronger model${p.ai_model ? `, ${p.ai_model}` : ""}${was}: ` : `Re-read by the AI${now}: `, `was ${gradeWords(first.verdict, first.confidence)}, now ${gradeWords(p.ai_verdict, p.confidence)}`, hist.length > 1 ? ` (${hist.length} readings: Technical details)` : "", ". ",
            p.user_verdict ? h("span", { class: "reread-yours" }, `${othersInForce(p) ? `${othersInForce(p)}’s` : "Your"} judgement (${p.user_verdict === "not_relevant" ? "Not about this" : GRADE_TEXT[p.user_verdict]}) counts.`) : h("span", { class: "muted" }, "Counts until you judge it.")),
          info.rationale ? h("div", { class: "reread-why" }, h("span", { class: "muted" }, "The AI's reason: "), info.rationale) : null,
          info.hint ? h("div", { class: "reread-why" }, h("span", { class: "muted" }, "Your note to the AI (it may just follow it): "), h("q", {}, info.hint)) : null)));
    }
    const span = quoteSpan(p);
    card.appendChild(h("div", { class: "ev-src" },
      h("span", { class: "title" }, p.title || "untitled"),
      retractedMark(p.doc_id, project),
      whereText(p),
      (() => {
        const o = (current && current.parts || []).map((x) => [x, (x.passages || []).find((y) => y.passage_id === p.passage_id && about(y))]).filter(([x, y]) => x.claim_id !== part.claim_id && y);
        if (!o.length) return null;
        const yours = o.filter(([, y]) => myVerdict(y)).map(([x, y]) => ` In part ${x.part} you judged it ${myVerdict(y) === "not_relevant" ? "not about it" : GRADE_TEXT[myVerdict(y)].toLowerCase()}.`).join("");
        return h("span", { class: "page also-in", title: `This excerpt was read for each of these parts; each part judges it on its own.${yours}` }, `\u00a0·\u00a0also in ${o.map(([x]) => `part ${x.part}`).join(" and ")}`);
      })(),
      // 0.15: an excerpt whose words have no place in its document's new reading (Read with the new reader) is kept as
      // it was shown; its document is still there
      p.not_placed ? tag({ kind: "attention", title: "The document was read again with the new reader, and these words have no place in its new text (the new reader may have set them aside, as it does with acknowledgements or author details). The excerpt is kept as it was shown." }, "no place in the new reading")
        : !p.in_corpus ? tag({ kind: "attention", title: "This document was removed from the project after the check" }, "document removed since") : null));
    // a sentence marked before a judgement was chosen is shown, but not saved until the judgement comes
    const sq = secondQuote(p);
    const showSecond = sq && secondShown.has(pendingKey(p, part));
    const [hs, he, hcls] = pending && Number.isInteger(pending.start) ? [pending.start, pending.end, "passage passage-pending"]
      : showSecond ? [sq.start, sq.end, "passage passage-second"] : [p.quote_start, p.quote_end, "passage"];
    const wkey = pendingKey(p, part);
    const whole = wholeShown.has(wkey);
    // the window is worked out on the text’s own indices: the app’s offsets are turned into them first
    const [hsI, heI, brI] = [cpToIndex(p.text || "", hs), cpToIndex(p.text || "", he), breaksToIndex(p.text || "", p.breaks)];
    // 0.19.8: the window the folded card shows; null when it shows the whole excerpt, and then there is no "more…"
    const folded = !p.waiting_for_you ? excerptWindow(p.text, hsI, heI, brI, { after: matchMedia("(max-width: 600px)").matches ? 0 : 1 }) : null;
    const moreText = !!folded;
    const win = !whole ? folded : null;
    const passageEl = win ? windowNode(p.text, hsI, heI, hcls, brI, win) : passageNode(p.text, hsI, heI, "p", hcls, brI);
    card.appendChild(passageEl);
    // 0.18.2: "more…" at the end of the excerpt is the one way to more of the text: the whole excerpt the AI read, with
    // the ways on into the document under it; "less" at the end of the whole excerpt folds it again. It was the
    // "In context" button in the row of actions. Not selectable, so a sentence selected to quote never takes it along.
    // 0.19.8: only when there is more of the excerpt to show (a "more…" or "less" that changed nothing was confusing);
    // otherwise its ways into the document are under Details
    if (moreText) {
      const moreLink = link({ kind: "jump", class: "more-link", "aria-expanded": whole ? "true" : "false",
        "aria-label": whole ? "Less context" : "More context", onMousedown: (e) => e.preventDefault(),
        title: whole ? "Back to the quote in its context" : "The whole excerpt the AI read, and the way into the whole document at this place",
        onClick: () => {
          if (whole) wholeShown.delete(wkey); else wholeShown.add(wkey);
          const j = card.querySelector(".judge");
          if (j && j.saveDraft && j.saveDraft()) return;
          focusAfter = { passage_id: p.passage_id, claim_id: part.claim_id, ...placeOf(p.passage_id, part.claim_id), noNote: true };
          redraw();
          const again = findCard(part.claim_id, p.passage_id);
          const el = again ? again.querySelector(".more-link") : null;
          if (el) el.focus({ preventScroll: true });
        } }, whole ? "less" : "more…");
      const end = passageEl.classList.contains("passage-broken") ? passageEl.lastElementChild || passageEl : passageEl;
      end.append("\u00a0", moreLink);
    }
    // the ways into the document: with the whole excerpt (more…), not in every card's row
    // the links in one line, then the download (an action) after it, its words a verb (DESIGN.md 6)
    const docLinks = () => h("div", { class: "ev-doclink" },
      h("p", {}, h("a", { href: docHref(p, span) }, "Open the whole document at this place"), " · ",
        originalLink(project, p.doc_id, p.page, null, { text: "the original file", quote: p.quote || null, pdfHint: !!p.quote, noIcon: true })),
      p.verdict || p.user_verdict ? downloadButton({ title: "A copy of this document with the judgements of this hypothesis highlighted (green supports, amber partly, red contradicts), each with a note",
        onClick: () => download(`/api/projects/${P(project)}/documents/${P(p.doc_id)}/annotated.pdf?hyp=${encodeURIComponent(hypId)}&threshold=${threshold}`).catch(showError) }, "Download a highlighted copy") : null);
    if (whole && moreText && p.in_corpus) card.appendChild(docLinks());
    // 0.12: what to keep in mind about the quote, on one quiet line after it, each with its explanation behind a (?)
    const why = (text) => helpMark("Why?", text, { size: 13 });
    const notes = [];
    if (p.scope_note) notes.push(h("span", { class: "has-tip", title: SCOPE_HELP }, `About another group: ${p.scope_note.replace(/^about\s+/i, "")}`));
    if (p.refers_to) {  // check-v4: what the quote's "it" or "the plant" is
      const word = ((p.quote || "").match(/^\W*([\p{L}’']+(?:\s+(?:latter|former))?)/u) || [])[1] || "it";
      notes.push(h("span", { class: "refers", title: "The AI named what the quote refers to; the name was checked against the text" }, `“${word}” = ${p.refers_to}${p.refers_location ? ` (${p.refers_location})` : ""}`));
    } else if (p.reference_missing && !p.reviewed) {
      const first = ((p.quote || "").match(/^\W*([\p{L}’']+)/u) || [])[1] || "it";
      notes.push(h("span", {}, `The quote begins with “${first}”: check what it refers to`,
        why("The quote starts with a word like “it” or “this”, and the AI did not say what it refers to: read the text before it to be sure the excerpt is about what the hypothesis names.")));
    }
    const flipQuote = p.second && !p.second.agrees ? secondQuoteSwitch(p, part) : null;
    if (flipQuote) notes.push(flipQuote);
    if (notes.length) card.appendChild(h("p", { class: "ev-notes" }, notes.flatMap((n, i) => (i ? [h("span", { class: "sep" }, " · "), n] : [n]))));
    if (pending) {
      // a message about what you just did: a notice (the sentence itself keeps the quote's look, dashed: DESIGN 4.23)
      card.appendChild(notice({ kind: "info", icon: "highlighter", class: "pending-quote", live: "status" },
        h("p", {}, p.read_by === "you" ? "Words highlighted" : "Sentence marked", Number.isInteger(pending.start) ? "" : [": ", h("q", {}, pending.text)], ". Choose your judgement below to save it. ",
          button({ kind: "quiet", sm: true, onClick: () => { pendingQuote.delete(pendingKey(p, part)); draw(current); } }, p.read_by === "you" ? "Remove the highlight" : "Forget this sentence"))));
    }
    const hasQuoteNow = Number.isInteger(p.quote_start) && Number.isInteger(p.quote_end) && p.quote_end > p.quote_start;
    if ((hasQuoteNow && personQuote(p) || showSecond) && !pending) {
      const aiDiffers = personQuote(p) && p.ai_quote && p.ai_quote !== p.quote;
      card.appendChild(h("div", { class: "quote-by muted small" }, icon("highlighter", { size: 12 }),
        h("span", {}, showSecond ? `Sentence highlighted by the second opinion${p.second.model ? ` (${p.second.model})` : ""}` : othersInForce(p) ? `${p.read_by === "you" ? "Highlighted" : "Sentence highlighted"} by ${othersInForce(p)}` : p.read_by === "you" ? "Highlighted by you" : "Sentence highlighted by you",
          aiDiffers ? [" · The AI pointed to: ", h("q", {}, p.ai_quote)] : null)));
    }
    // the comment shown is yours when you wrote one; otherwise the one of the colleague whose judgement counts here
    if (p.user_note) card.appendChild(h("p", { class: "ev-comment small" }, h("span", { class: "muted" }, myNote(p) ? "Your comment: " : `${colleagueOf(p) || "A colleague"}’s comment: `), h("span", { class: "serif" }, p.user_note)));
    if (p.verdict && p.quote && !(Number.isInteger(p.quote_start) && Number.isInteger(p.quote_end))) {
      card.appendChild(h("div", { class: "ev-weak-note" }, icon("info", { size: 13 }), "Quote: ", h("q", {}, p.quote)));
    }
    // 0.12: one row of actions on every card: the judging buttons, then a quiet "Details" (how it was read, reading it
    // again); more of the text is "more…" at the end of the excerpt (0.18.2)
    const extras = { buttons: [], panels: [] };
    let rereadBtn = null;
    if (p.read_by !== "you") {   // 0.11: no model may read it
      // 0.12: under Details, with the facts about how this excerpt was read
      rereadBtn = button({ sm: true, title: "The AI reads this excerpt again, on its own, with your comment as a hint", disabled: [...running.values()].some((x) => x.kind === "reread" && x.passage_id === p.passage_id) }, icon("play", { size: 13 }), "Read this again…");
      rereadBtn.addEventListener("click", () => rereadDialog(p, part, rereadBtn));
    }
    const sec = p.second;
    const morePanel = h("div", { class: "ev-more-panel" },
      !moreText && p.in_corpus ? docLinks() : null,   // 0.19.8: no "more…" on this card: the ways into the document
      rereadBtn ? h("div", { class: "ev-more-actions" }, withAI(rereadBtn), readsLine("this excerpt again, with your comment")) : null,
      h("dl", { class: "ev-tech-list" },
        p.confidence !== null && p.confidence !== undefined ? h("div", {}, h("dt", {}, "AI certainty"), h("dd", {}, `${Math.round(p.confidence * 100)}%; your strictness counts from ${Math.round(threshold * 100)}%`)) : null,
        h("div", {}, h("dt", {}, "Found"), h("dd", {}, { keywords: "same words", meaning: "search by meaning", both: "same words and search by meaning", note: "your note" }[p.found_by] || p.found_by || "")),
        (p.matched || []).length ? h("div", {}, h("dt", {}, "Words that found it"), h("dd", {}, p.matched.join(", "))) : null,
        p.refers_to ? h("div", {}, h("dt", {}, "The quote refers to"), h("dd", {}, `${p.refers_to}${p.refers_location ? ` (${p.refers_location})` : ""}`)) : null,
        p.round ? h("div", {}, h("dt", {}, "Search round"), h("dd", {}, String(p.round))) : null,
        p.scope_note ? h("div", {}, h("dt", {}, "AI's scope note"), h("dd", {}, p.scope_note)) : null,
        p.span ? h("div", {}, h("dt", {}, "The excerpt covers"), h("dd", {}, p.span)) : null,
        h("div", {}, h("dt", {}, "Excerpt id"), h("dd", { class: "mono" }, p.passage_id))),
      hist.length ? h("div", { class: "tech-block" }, h("div", { class: "muted small" }, "The AI's earlier judgements of this excerpt (oldest first), before it was asked to read it again:"),
        h("ol", { class: "ai-history" }, hist.map((x) => h("li", {}, `${gradeWords(x.verdict, x.confidence)}${x.scope_note ? ` · scope note: ${x.scope_note}` : ""} · ${x.model || ""} · ${fmt.date(x.at)}${x.replaced_at ? ` → replaced ${fmt.date(x.replaced_at)}` : ""}`, x.quote ? h("div", { class: "muted small serif" }, `“${x.quote}”`) : null)),
          h("li", {}, `${gradeWords(p.ai_verdict, p.confidence)}${p.scope_note ? ` · scope note: ${p.scope_note}` : ""} · ${part.model || current.model || ""} · now`))) : null,
      sec ? h("div", { class: "tech-block" }, h("div", { class: "muted small" }, `Second model: ${sec.model || ""} · ${gradeWords(sec.verdict, sec.confidence)} · ${sec.agrees ? "agrees" : "disagrees"} with the main model's own judgement (${gradeWords(p.ai_verdict, p.confidence)}) · ${fmt.date(sec.at)}`),
        sec.scope_note ? h("div", { class: "muted small" }, `Its scope note: ${sec.scope_note}`) : null,
        sec.quote ? h("div", { class: "muted small serif" }, `Its quote: “${sec.quote}”`) : null) : null);
    const moreBtn = panelToggle(`tech:${p.passage_id}`, "Details", morePanel, false);
    moreBtn.title = "How this excerpt was found and judged, and asking the AI to read it again";
    moreBtn.classList.add("more-toggle");
    extras.buttons.push(moreBtn);
    extras.panels.push(morePanel);
    card.appendChild(judgeControl(p, part, passageEl, extras));
    for (const x of running.values()) if (x.kind === "reread" && x.passage_id === p.passage_id) card.appendChild(x.mini.el);
    return card;
  }

  // Where a card is on the screen now, and in which list: for keeping the person's place across a reload.
  function placeOf(passageId, claimId) {
    const el = box.querySelector(`${claimId ? `[data-claim="${CSS.escape(claimId)}"] ` : ""}[data-passage="${CSS.escape(passageId)}"]`);
    if (!el) return { top: 120, bottom: 400, was: null };
    const r0 = el.getBoundingClientRect();
    const list = [...el.parentElement.children].filter((e) => e.classList.contains("ev"));
    return { top: r0.top, bottom: r0.bottom, was: el.closest(".also-read") ? "rest" : "evidence", index: list.indexOf(el) };
  }

  // "Ask the AI to read this again": the AI reads this one excerpt alone, with the person's comment as a hint.
  async function rereadDialog(p, part, btn) {
    const note = textarea({ rows: 2, id: "reread-note", placeholder: "e.g. “the next sentence says the opposite” — or leave it empty for a plain re-read", maxlength: 500 });
    note.value = myNote(p);   // your own comment, never a colleague's
    const keep = h("input", { type: "checkbox", id: "reread-keep", checked: true });
    const keepRow = h("label", { class: "it small res-reread-keep", for: "reread-keep" }, keep, " Also save this as my comment on the excerpt");
    const syncKeep = () => { const has = !!note.value.trim(); keep.disabled = !has; keepRow.classList.toggle("muted", !has); };
    note.addEventListener("input", syncKeep);
    // hunt phase 1.5: sent from the dialog's own button, which stays open with the hint when it fails (it closed
    // first, and a failed start lost the hint); the comment saved on a first try is not saved again
    let savedNote = myNote(p);
    const start = async () => {
      btn.disabled = true;
      const hint = note.value.trim();
      const body = hint ? { note: hint } : {};
      try {
        // the hint saved as the comment first (with the judgement the person has, or none), so it stays on the card
        if (hint && keep.checked && hint !== savedNote) {
          await api("PUT", `/api/projects/${P(project)}/claims/${P(part.claim_id)}/judgements/${P(p.passage_id)}`, { verdict: myVerdict(p) || null, note: hint });   // 0.14.3: your own verdict, never a colleague's
          savedNote = hint;
        }
        const res = await api("POST", `/api/projects/${P(project)}/claims/${P(part.claim_id)}/reread/${P(p.passage_id)}`, body);
        followReread(res.job.id);
        return true;
      } catch (e) { showError(e); btn.disabled = false; return false; }
    };
    await dialog({
      title: "Ask the AI to read this excerpt again?",
      body: h("div", {},
        h("p", {}, "The AI reads only this excerpt again, on its own. Its new judgement replaces its earlier one on this card; the earlier one stays visible."),
        // who reads it, and where its text goes (an excerpt of a document marked Only a local AI stays here)
        p.access === "local" ? aiWhere(`Your local model (${App.settings().restricted_model || "chosen in Settings › AI"}) reads it on this computer: it never leaves it.`, "local") : readsLine("this excerpt"),
        myVerdict(p) ? h("p", {}, h("strong", {}, "Your own judgement is not changed and still counts."), " The AI's reading is for comparison.")
          : othersInForce(p) ? h("p", {}, h("strong", {}, `${othersInForce(p)}’s judgement is not changed and still counts`), " until you judge it yourself. The AI's reading is for comparison.")
          : h("p", {}, "If you have judged it yourself, your judgement stays and still counts."),
        h("div", { class: "field" }, h("label", { class: "field-label", for: "reread-note" }, myNote(p) ? "Your comment is given to the AI as a hint (change it here, or empty the box for a re-read without a hint)" : "A hint for the AI (optional: leave it empty for a re-read without a hint)"), note,
          h("div", { class: "field-help" }, "The hint is added to the AI's instructions as “A reader noted: …”. The AI may simply follow it, so judge the excerpt yourself afterwards."),
          keepRow)),
      actions: [{ text: "Cancel", value: false }, { text: "Read it again", value: true, primary: true, id: "dlg-confirm", icon: "play", onClick: start }],
      onOpen() { syncKeep(); note.focus(); },
    });
    function followReread(jobId) {
      followJob(jobId, "reread", "The AI is reading this excerpt again", async (job) => {
        const r = job.result || {};
        const b = r.before || {}, a = r.after;
        followNote = `The AI read an excerpt again: was ${gradeWords(b.verdict, b.confidence)}, now ${a ? gradeWords(a.verdict, a.confidence) : "not about this hypothesis"}${a && a.rationale ? ` — ${a.rationale}` : ""}${myVerdict(p) ? ". Your own judgement still counts" : othersInForce(p) ? `. ${othersInForce(p)}’s judgement still counts` : ""}.`;
        const place = placeOf(p.passage_id, part.claim_id);
        const inView = place.bottom > 0 && place.top < window.innerHeight;
        focusAfter = { passage_id: p.passage_id, claim_id: part.claim_id, ...place, noScroll: !inView, reason: "the AI's new judgement sorts it here." };
        const showIt = () => { const el = findCard(part.claim_id, p.passage_id); if (!el) return; const fl = el.closest("details"); if (fl && !fl.open) { fl.open = true; openFolds.add(fl.dataset.fold); } el.scrollIntoView({ behavior: "smooth", block: "center" }); el.classList.add("ev-flash"); setTimeout(() => el.classList.remove("ev-flash"), 1800); };
        toast(`The AI has read the excerpt again: now ${a ? gradeWords(a.verdict, a.confidence) : "not about this hypothesis"}.`, "ok", { small: true, ttl: 8000, button: inView ? undefined : { text: "Show the excerpt", onClick: showIt } });
      }, { passage_id: p.passage_id });
    }
  }

  // "quote in paragraph 6 of 8 · the excerpt covers paragraphs 1–6"; with no quote only what the excerpt covers
  // "The quote is on page 1, paragraph 4", with what the whole excerpt covers on a lighter second line
  function whereText(p) {
    const hasQuote = Number.isInteger(p.quote_start) && Number.isInteger(p.quote_end) && p.quote_end > p.quote_start;
    const covers = (sp) => { const m = /^(pages?|paragraphs?) (\d+)[–-](\d+)(?: of (\d+))?$/i.exec(sp || ""); if (m) return `the excerpt shown runs from ${m[1].replace(/s$/, "")} ${m[2]} to ${m[3]}${m[4] ? ` of ${m[4]}` : ""}`; const m2 = /^(page \d+), paragraphs (\d+)[–-](\d+)$/i.exec(sp || ""); if (m2) return `the excerpt shown runs from paragraph ${m2[2]} to ${m2[3]} of ${m2[1]}`; return `the excerpt shown covers ${sp}`; };
    // 0.12: the quote's place, short; what the whole excerpt covers is in the title
    const cap = (t) => t.charAt(0).toUpperCase() + t.slice(1);
    const nb = (t) => String(t).replace(/ /g, "\u00a0");
    if (hasQuote && p.location) return h("span", { class: "page", title: `The quote is ${/^page/i.test(p.location) ? "on" : "in"} ${p.location}${p.span && p.span !== p.location ? `; ${covers(p.span)}` : ""}.` }, `\u00a0·\u00a0${nb(p.location)}`);
    if (p.span) return h("span", { class: "page", title: `${cap(covers(p.span))}.` }, `\u00a0·\u00a0${nb(p.span)}`);
    return p.location ? h("span", { class: "page" }, `\u00a0·\u00a0${nb(p.location)}`) : null;
  }

  // the quote's place in the whole document (character offsets), or the excerpt's start when there is no quote
  function quoteSpan(p) {
    const base = p.doc_start || 0;
    if (Number.isInteger(p.quote_start) && Number.isInteger(p.quote_end) && p.quote_end > p.quote_start) return { start: base + p.quote_start, end: base + p.quote_end };
    return { start: base, end: base + cpLength(p.text || ""), whole: true };
  }
  function docHref(p, span) {
    return `#/doc/${encodeURIComponent(p.doc_id)}?from=${encodeURIComponent(hypId)}&card=${encodeURIComponent(p.passage_id)}&q=${span.start}-${span.end}${span.whole ? "&whole=1" : ""}`;
  }

  function certaintyHelp(p) {
    if (p.confidence === null || p.confidence === undefined) return "";
    const pct = Math.round(p.confidence * 100);
    return `The AI said it was ${pct}% sure of this judgement. Judgements count from ${Math.round(threshold * 100)}% (your strictness: ${strictness(threshold)}).`;
  }

  // Review: agree (saves the AI's own verdict), judge differently (saves on click), comment. Every save can be undone.
  function judgeControl(p, part, passageEl, extras = {}) {
    const wrap = h("div", { class: "judge" });
    const state = h("span", { class: "muted small", "aria-live": "polite" });
    // hunt phase 1 (PAGESA-1): what is yours on this excerpt, and whose judgement counts when it is not yours
    const mine = myVerdict(p), myComment = myNote(p), other = othersInForce(p);
    const prev = { verdict: mine || null, note: myComment, quote: p.quote_by === "you" && mine ? p.quote : undefined, quoteStart: p.quote_start };   // Undo restores your own verdict and comment (0.14.3)
    let noteField = null;
    let saving = false;
    // hunt phase 1.5: the same save pressed again while it is on its way (a double click) is not sent again; another
    // one (a comment saved on leaving its field, then a judgement picked) still goes
    const sending = new Set();
    let flying = 0;   // bug hunt, phase 2 (N-c): the saves of this card on their way: Saving… goes only when the last of them is done
    const put = async (verdict, note, msg, opts = {}) => {
      const same = JSON.stringify([verdict, note ?? (noteField ? noteField.value.trim() : prev.note), opts.quote, opts.quoteStart]);   // (wave 6) the same words at another place are another save
      // a press not sent again is still the person's newest press from that field (see untypedSinceNewestAgree)
      const at = !opts.comment && heldField(); if (at) newestAgree.set(at.key, { typed: typedIn(at.key), value: at.value });
      if (sending.has(same)) return;
      sending.add(same); flying += 1;
      try { await putOnce(verdict, note, msg, opts); } finally { sending.delete(same); flying -= 1; }
    };
    const putOnce = async (verdict, note, msg, opts = {}) => {
      saving = true;
      state.textContent = "Saving…";
      const el = wrap.closest(".ev");
      const list = el ? [...el.parentElement.children].filter((e) => e.classList.contains("ev")) : [];
      const rect = el ? el.getBoundingClientRect() : { top: 80, bottom: 400 };
      // the judgement row is what the person clicked: after the re-draw it stays where it is on the screen
      // bug hunt, phase 2 (FOUND-7): the place note is kept here and handed to the page (focusAfter) only once the save has
      // answered: a failed save used to leave it behind, and the next redraw moved the focus away from the box being typed in
      const pressed = heldField();   // (R-3) the field in use at the press
      const fa = { seq: ++pressSeq, passage_id: p.passage_id, claim_id: part.claim_id, fromComment: !!opts.comment, boxAtPress: pressed && pressed.key, valueAtPress: pressed && pressed.value, top: rect.top, bottom: rect.bottom, anchor: ".judge", anchorTop: wrap.getBoundingClientRect().top, was: el && el.closest(".also-read") ? "rest" : "evidence", index: el ? list.indexOf(el) : 0, stay: true,
        reason: verdict ? `your judgement is now ${verdict === "not_relevant" ? "“Not about this”" : `“${GRADE_TEXT[verdict]}”`}.` : "the AI's judgement counts again." };
      const noteNow = note ?? (noteField ? noteField.value.trim() : prev.note);   // a comment typed before picking is saved with the judgement
      const body = { verdict, note: noteNow, threshold };   // 0.18.1: the strictness shown, for what the judgement moved
      if (opts.quote !== undefined) body.quote = opts.quote;   // the sentence the person points to; left out = keep the earlier one
      // hunt phase 1.5: where it was selected (code points in the excerpt's text), so words that stand twice are kept there
      if (opts.quote && Number.isInteger(opts.quoteStart)) body.quote_start = opts.quoteStart;
      const pend = pendingQuote.get(pendingKey(p, part));
      if (verdict && opts.quote === undefined && pend) {   // a sentence marked before choosing: saved with the judgement
        body.quote = pend.text; opts = { ...opts, quote: pend.text };
        if (Number.isInteger(pend.start)) body.quote_start = pend.start;
      }
      if (verdict) pendingQuote.delete(pendingKey(p, part));
      try {
        const saved = await sendJudgement(p, part, body);
        // a save answering after the save of a newer press has answered (a comment's, or an older judgement's) does not replace that
        // press's note (a late re-send of a left comment sets no place note at all); a box typed in again afterwards keeps the focus through ownBox
        if (!opts.late && fa.seq > drawnSeq && !(focusAfter && focusAfter.seq > fa.seq)) focusAfter = fa;
        const dk = pendingKey(p, part), dn = draftNotes.get(dk);
        // bug hunt, phase 2 (FOUND-8): a comment typed on while this save was on its way is not the one saved: it stays
        if (dn === undefined || dn.trim() === String(noteNow ?? "").trim()) draftNotes.delete(dk);   // the comment went with it
        // bug hunt, phase 2 (FOUND-10): the page was left while it saved: the save is the person's and done, but the page
        // they left does not read the result again
        if (!box.isConnected) return;
        const undo = async () => {
          focusAfter = { passage_id: p.passage_id, claim_id: part.claim_id, ...placeOf(p.passage_id, part.claim_id), reason: "your last change was undone." };
          const back = { verdict: prev.verdict, note: prev.note, threshold };
          if (opts.quote !== undefined) back.quote = prev.quote === undefined ? "" : prev.quote;
          if (back.quote && Number.isInteger(prev.quoteStart)) back.quote_start = prev.quoteStart;   // your sentence where it stood
          try { const undone = await sendJudgement(p, part, back); toast("Undone.", "ok", { ttl: 2500, small: true, group: "judge" }); if (box.isConnected) await applyJudgement(undone); }
          catch (e) { showError(e); }
        };
        // this save's own place note (a redraw meanwhile may have used and cleared focusAfter): its way back, when the
        // card's row does not already offer it (noteWayBack, DESIGN 4.26)
        fa.undoText = noteWayBack(prev.verdict, verdict, p.read_by);
        fa.undo = fa.undoText ? undo : null;
        const was = statusNow();
        // hunt phase 1.5: the judgement is saved even when the page cannot be drawn again: said so (only the error was)
        let shown = true;
        try { await applyJudgement(saved); } catch (e) { shown = false; saving = false; state.textContent = ""; focusAfter = null; showError(e); }
        // bug hunt, phase 2 (FOUND-13): a re-read dropped as stale redraws nothing: this card, still on the page, is done saving
        // (a card the re-read redrew is no longer connected, so nothing changes for it)
        if (wrap.isConnected && flying === 1) { saving = false; if (state.textContent === "Saving…") state.textContent = ""; }
        // a comment box left while this card's save was on its way is saved now (its card may be the new drawing) (only the last of the card's saves sends, so a judgement pressed meanwhile stays)
        if (box.isConnected && flying === 1 && leftUnsent.has(dk)) { const again = findCard(part.claim_id, p.passage_id), j = again && again.querySelector(".judge"); if (j && j.saveDraft && j.saveDraft(true)) leftUnsent.delete(dk); }
        const now = statusNow();
        const change = shown && was && now && was !== now ? ` The answer is now ${(STATUS_SHORT[now] || now).toLowerCase()}.` : "";
        const later = shown ? "" : " The page could not show it yet: open it again to see it.";
        if (!opts.silent || !shown) toast(msg + change + later, shown ? "ok" : "warn", { ttl: 8000, small: true, group: "judge", button: { text: "Undo", onClick: undo } });
      } catch (e) {
        saving = false; if (opts.onError) opts.onError(e); else showError(e); state.textContent = "";
        if (!timedOut(e)) return;
        // given up as stuck: what was chosen can be saved again (the marked sentence with it), and a comment box left meanwhile is saved now
        const dk = pendingKey(p, part);
        if (verdict && pend && !pendingQuote.has(dk)) pendingQuote.set(dk, pend);
        if (!box.isConnected) return;
        state.textContent = "Not saved";
        if (flying === 1 && leftUnsent.has(dk)) { const again = findCard(part.claim_id, p.passage_id), j = again && again.querySelector(".judge"); if (j && j.saveDraft && j.saveDraft(true)) leftUnsent.delete(dk); }
      }
    };
    const aiVerdict = p.ai_verdict || "not_relevant";
    // the judgement in force is yours, or none counts: only then do `changed` and `reviewed` describe yours (a
    // colleague's in force is not yours to take back)
    const current = mine;
    const row = h("div", { class: "judge-row" });
    if ((p.read_by === "you" || (p.suggestion && !p.suggestion.lean)) && mine) {
      row.appendChild(button({ sm: true, class: "agree-btn", onMousedown: (e) => e.preventDefault(), onClick: () => put(null, myComment, "Your judgement was removed: the excerpt waits for it again.") }, "Take back"));
    } else if (mine && p.changed) {
      // 0.12: the same as taking an agreement back: saved at once, with Undo (the comment is sent along, so it is kept)
      row.appendChild(button({ sm: true, class: "agree-btn", onMousedown: (e) => e.preventDefault(), title: "Your judgement is removed and the AI's counts again, at your strictness",
        onClick: () => put(null, myComment, "Back to the AI's judgement.") }, "Take back"));
    } else if (ownToJudge(p)) {
      // 0.11: no AI read it, so there is nothing to agree with: the person's own judgement is open at once (I6: nor
      // when the local model only pointed at a sentence)
    } else {
      const agreed = !!mine && p.reviewed && !p.changed;
      const pendHere = pendingQuote.get(pendingKey(p, part));
      // 0.12: the first slot of every card: agree (saying so when it makes an uncounted judgement count), or take the
      // agreement back; what agreeing does is in the button's title
      if (agreed) {
        row.appendChild(button({ sm: true, class: "agree-btn", onMousedown: (e) => e.preventDefault(), title: "Your agreement is removed and the AI's judgement counts as the AI's again, at your strictness",
          onClick: () => put(null, myComment, "Your agreement is taken back.") }, "Take back"));
      } else {
        const makesCount = p.ai_verdict && p.verdict && !p.counted;
        row.appendChild(h("div", { class: "agree-box" },
          button({ sm: true, class: "agree-btn agree-main", onMousedown: (e) => e.preventDefault(), onClick: () => put(aiVerdict, undefined, p.suggestion ? "Saved: you agree with the local model's suggestion, so your judgement now counts." : pendHere ? "Saved: you agree with the AI, with your sentence." : makesCount ? "Saved: you agree with the AI, so it now counts." : "Saved: you agree with the AI."),
            title: p.suggestion ? "Agree with the local model's suggestion: it becomes your judgement and counts in the answer." : p.ai_verdict ? `Agree with the AI: it becomes your judgement and counts in the answer, whatever the AI's certainty${makesCount ? " (it does not count now)" : ""}.` : "Agree with the AI: you checked it, and it stays out of the answer." },
            "Agree"),
          pendHere ? h("span", { class: "muted small" }, "Agreeing saves your sentence with the AI's judgement as yours.") : null));
      }
    }
    // 0.12: dismiss an excerpt in one click: your judgement "Not about this" takes it out of the evidence and the
    // answer; it stays listed with the excerpts that are not about the hypothesis, and Undo is offered
    const canDismiss = p.read_by !== "you" && (p.verdict || (p.suggestion && p.suggestion.lean && !p.user_verdict)) && mine !== "not_relevant";
    if (!canDismiss && !p.waiting_for_you) row.appendChild(h("span", { class: "slot-gap", "aria-hidden": "true" }));
    if (canDismiss) {
      row.appendChild(button({ kind: "quiet", sm: true, class: "dismiss-btn", onMousedown: (e) => e.preventDefault(),
        title: "Dismiss it: your judgement “Not about this” takes it out of the evidence and the answer. It stays listed at the bottom, and you can undo it.",
        onClick: () => put("not_relevant", undefined, `Saved: not about this. It moved to the excerpts read that are not about ${splitResult() ? "this part" : "the hypothesis"}, under the cards.`) }, "Not about this"));
    }
    const judgePanel = h("div", { class: "judge-body judge-panel" });
    const needed = !!(pendingQuote.get(pendingKey(p, part)) || (ownToJudge(p) && !p.user_verdict));   // the options are needed now
    // the buttons above do "Not about this" and the AI's own judgement (Agree): the radios offer the others
    // the other judgements: a choice (the one in force shows as chosen); picking one saves it at once
    const offered = USER_VERDICTS.filter(([val]) => !(canDismiss && val === "not_relevant") && !(!ownToJudge(p) && !(mine && p.changed) && !(p.suggestion && !p.suggestion.lean) && val === (p.ai_verdict || "not_relevant")));
    const opts = choice({ filter: true, label: "Your judgement (saved when you pick one)", value: current, options: offered,
      onPick: (val) => { if (val !== current) put(val, undefined, `Saved: ${(offered.find(([v]) => v === val) || [])[1]}.`); } });
    const pendNow = pendingQuote.get(pendingKey(p, part));
    const hasQuote = Number.isInteger(p.quote_start) && Number.isInteger(p.quote_end) && p.quote_end > p.quote_start;
    const note = fieldInput({ placeholder: "Add a comment", value: draftNotes.has(pendingKey(p, part)) ? draftNotes.get(pendingKey(p, part)) : myComment, "data-hold": `comment:${pendingKey(p, part)}`, "aria-label": "Comment on this excerpt (saved on Enter, or when you leave the field)", title: "Saved on Enter, or when you leave the field" });
    noteField = note;
    // a comment alone is not a judgement: it is sent with verdict null and the AI's judgement keeps counting
    // 0.12: a comment is saved with Enter or when the field is left (a judgement picked meanwhile takes it along)
    // 0.14.3: sent with your own verdict (p.my_verdict), not the one in force, which may be a colleague's
    const saveNote = (late = false) => { if (saving && note.value.trim() !== myComment.trim()) leftUnsent.add(pendingKey(p, part)); if (!saving && note.value.trim() !== myComment.trim()) put(mine || null, note.value.trim(), current ? "Comment saved." : `Comment saved. It is not a judgement: ${other ? `${other}’s` : "the AI's"} judgement still counts.`, { comment: true, late }); };
    note.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); saveNote(); } });
    // hunt phase 1 (PAGESA-3): a field taken off the page by a redraw is not "left": what is typed in it goes on in
    // the same field of the new drawing (see heldField), so it is not saved half-typed
    note.addEventListener("blur", () => { if (note.isConnected) saveNote(); });
    note.addEventListener("focus", () => leftUnsent.delete(pendingKey(p, part)));   // back in the box: it is the person's again
    note.addEventListener("input", () => draftNotes.set(pendingKey(p, part), note.value));
    // "more…" re-draws the card: a comment typed and not saved yet is saved first (the save re-draws it)
    wrap.saveDraft = (late = false) => { if (saving || note.value.trim() === myComment.trim()) return false; saveNote(late); return true; };
    const judgeBtn = panelToggle(`judge:${part.claim_id}:${p.passage_id}`, ownToJudge(p) && !p.user_verdict ? "Judge this excerpt…" : mine ? "Edit judgement…" : "Judge differently…", judgePanel, needed);
    judgeBtn.title = "A comment, another judgement, or another sentence as the quote";
    judgeBtn.classList.add("judge-toggle");
    append(judgePanel, [
      pendNow ? h("p", { class: "pending-hint" }, icon("arrow-right", { size: 13 }), " Now choose your judgement for this sentence:") : null,
      h("p", { class: "judge-caption" }, current ? `Your judgement: ${current === "not_relevant" ? "not about this" : GRADE_TEXT[current].toLowerCase()}. Change it to:`
        : other ? `${other}’s judgement counts here (${p.user_verdict === "not_relevant" ? "not about this" : GRADE_TEXT[p.user_verdict].toLowerCase()}) until you give yours:` : p.read_by === "you" ? "Your judgement:" : "Instead of the AI's judgement:"),
      opts,
      h("div", { class: "judge-note" }, note),
      markSentence()]);
    judgePanel.addEventListener("keydown", (e) => { if (e.key === "Escape") { e.preventDefault(); judgeBtn.click(); judgeBtn.focus(); } });

    // "Mark the sentence you mean": select text in the excerpt (mouse or touch), or pick a sentence from the list
    // (keyboard). Saved with the current judgement and comment; the highlight then moves.
    function markSentence() {
      const msg = h("span", { class: "muted small mark-msg", "aria-live": "polite" });
      // `near`: where the words were selected (a string index of the excerpt's text), when known
      const saveQuote = (text, near = null) => {
        let q = (text || "").replace(/…/g, " ").replace(/\s+/g, " ").trim();
        if (!q) { msg.textContent = "Select a sentence in the excerpt first."; return; }
        // 0.19.12: found whatever spaces or line ends the excerpt has there, and widened to whole words (as the
        // server does), so the highlight shows what is saved; hunt phase 1.5: words that stand twice are kept where
        // they were selected (the place nearest the selection), and the server is told where (quote_start)
        const place = selectionPlace(p.text || "", q, near);
        if (!place) { msg.textContent = "The selection must be text from this excerpt."; return; }
        q = (p.text || "").slice(place[0], place[1]).replace(/\s+/g, " ").trim();
        const at = indexToCp(p.text, place[0]);
        msg.textContent = "";
        if (current) { put(current, undefined, "Saved: your sentence is highlighted.", { quote: q, quoteStart: at, onError: (e) => { msg.textContent = e.message || "Could not save the sentence."; } }); return; }
        // no judgement yet: the sentence is kept on the card (not saved) until a judgement is chosen for it
        // string indices, kept as the app counts, like the quote’s own place
        pendingQuote.set(pendingKey(p, part), { text: q, start: at, end: indexToCp(p.text, place[1]) });
        focusAfter = { passage_id: p.passage_id, claim_id: part.claim_id, ...placeOf(p.passage_id, part.claim_id), anchor: ".judge", anchorTop: wrap.getBoundingClientRect().top, noNote: true };
        redraw();
        const card = findCard(part.claim_id, p.passage_id);
        const el = card ? card.querySelector('.judge-panel [role="group"] button') : null;
        if (el) el.focus({ preventScroll: true });
      };
      const useSel = button({ sm: true, class: "judge-tool", onMousedown: (e) => e.preventDefault(), onClick: () => {
        const sel = window.getSelection();
        const inside = sel && sel.rangeCount && !sel.isCollapsed && passageEl.contains(sel.anchorNode) && passageEl.contains(sel.focusNode);
        if (!inside) { msg.textContent = sel && !sel.isCollapsed ? "The selection must be inside this excerpt." : "Select a sentence in the excerpt first."; return; }
        saveQuote(sel.toString(), selectionIndex(passageEl, p.text || "", sel));
      } }, "Use it");
      const sentences = splitSentences(p.text).filter((x) => x.length > 12);
      const pick = selectField({ sm: true, "aria-label": "Or choose a sentence from the excerpt" },
        h("option", { value: "" }, "…or choose a sentence from the list"), sentences.map((x, i) => h("option", { value: String(i) }, x.length > 90 ? x.slice(0, 88) + "…" : x)));
      const usePick = button({ sm: true, onClick: () => { if (pick.value === "") { msg.textContent = "Choose a sentence from the list first."; pick.focus(); return; } saveQuote(sentences[Number(pick.value)], sentenceIndex(p.text || "", sentences, Number(pick.value))); } }, "Use this sentence");
      const remove = p.quote_by === "you" && current ? button({ kind: "quiet", sm: true, onClick: () => put(current, undefined, "Your sentence was removed.", { quote: "" }) }, p.read_by === "you" ? "Remove the highlight" : "Remove my sentence") : null;
      // 0.12: one way at first (select, then the button); the list of sentences (for the keyboard) opens on demand
      const list = h("span", { class: "mark-list", hidden: true }, pick, usePick);
      const listBtn = button({ kind: "quiet", sm: true, toggle: true, class: "judge-list", "aria-expanded": "false", onMousedown: (e) => e.preventDefault(), onClick: () => { list.hidden = !list.hidden; listBtn.setAttribute("aria-expanded", list.hidden ? "false" : "true"); if (!list.hidden) pick.focus(); } }, "Pick from a list");
      useSel.title = `Another sentence than the one highlighted: select it in the excerpt, then press this.${current ? "" : " It is saved with the judgement you choose."}`;
      // 0.19.12: an excerpt you judge yourself has no AI's highlight to replace: selecting words in it highlights them
      // at once, as the AI's quote is highlighted (kept with the judgement you choose, or saved with the one you gave)
      if (p.read_by === "you") {
        const fromSelection = () => {
          const sel = window.getSelection();
          if (!sel || !sel.rangeCount || sel.isCollapsed || !passageEl.contains(sel.anchorNode) || !passageEl.contains(sel.focusNode)) return;
          const text = sel.toString();
          if (text.replace(/\s+/g, "").length < 2) return;   // a click, or one letter: not a highlight
          const near = selectionIndex(passageEl, p.text || "", sel);
          sel.removeAllRanges();
          saveQuote(text, near);
        };
        passageEl.addEventListener("mouseup", () => setTimeout(fromSelection, 0));
        passageEl.addEventListener("touchend", () => setTimeout(fromSelection, 0));
        passageEl.addEventListener("keyup", (e) => { if (e.shiftKey) fromSelection(); });
        passageEl.classList.add("passage-markable");
        passageEl.title = "Select the words that show your judgement: they are highlighted";
        return h("div", { class: "mark-sentence" },
          h("div", { class: "row" }, h("span", { class: "judge-caption" }, p.quote_by === "you" ? "Highlight other words: select them in the excerpt, or" : "Highlight the words that show it: select them in the excerpt, or"), listBtn, list, remove),
          msg);
      }
      return h("div", { class: "mark-sentence" },
        h("div", { class: "row" }, h("span", { class: "judge-caption" }, "Quote another sentence: select it in the excerpt, then"), useSel, listBtn, list, remove),
        msg);
    }
    row.append(judgeBtn, state);
    if (extras.buttons && extras.buttons.length) row.append(h("span", { class: "spacer" }), ...extras.buttons);
    wrap.appendChild(row);
    wrap.append(judgePanel, ...(extras.panels || []));
    return wrap;
  }

  function moreRow(part, r) {
    const k = (r.options && r.options.k) || App.settings().k || 8;
    const row = h("div", { class: "more-row" });
    const status = h("div", { class: "grow more-status" });
    const none = part.more_available === false;
    const readN = (part.passages || []).length;
    const moreBtn = aiButton({ sm: true, disabled: none }, "Read more excerpts");
    const open = termsOpen.has(part.claim_id);
    const termsBtn = button({ sm: true, toggle: true, "aria-expanded": open ? "true" : "false" }, "Search with other words");
    const termsInput = fieldInput({ sm: true, "data-hold": `terms:${part.claim_id}`, placeholder: "e.g. telework, home office, car use", "aria-label": "Words to search for, separated by commas", value: termsText.get(part.claim_id) || "" });
    termsInput.addEventListener("input", () => termsText.set(part.claim_id, termsInput.value));
    const termsGo = aiButton({ sm: true }, "Search and read");
    const lastRes = termsResult.get(part.claim_id);
    const termsBox = h("div", { class: "more-terms", hidden: !open }, termsInput, withAI(termsGo), h("span", { class: "muted small" }, "Separate words with commas."),
      lastRes ? h("p", { class: "terms-result", role: "status" }, icon(lastRes.n ? "check" : "search-x", { size: 13 }), lastRes.text) : null);
    termsBtn.addEventListener("click", () => { termsBox.hidden = !termsBox.hidden; termsBtn.setAttribute("aria-expanded", termsBox.hidden ? "false" : "true"); if (termsBox.hidden) termsOpen.delete(part.claim_id); else { termsOpen.add(part.claim_id); termsInput.focus(); } });
    const run = async (terms) => {
      moreBtn.disabled = termsGo.disabled = true;
      const before = Math.max(0, ...(part.rounds_info || []).map((x) => x.round));
      try {
        const body = { k };
        if (terms && terms.length) body.terms = terms;
        const res = await api("POST", `/api/projects/${P(project)}/claims/${P(part.claim_id)}/more`, body);
        const panel = new ProgressPanel({ title: "Looking for more evidence" });
        replace(status, panel.el);
        const w = watchJob(res.job.id, (job) => panel.update(job));
        watchers.push(w);
        const job = await w.promise;
        if (job.state === "done") {
          const n = (job.result && job.result.passages) || 0;
          const y = window.scrollY;
          const mine = newest();   // as fetchResult(): drawn only when no newer request was made meanwhile
          const fresh = await api("GET", `/api/projects/${P(project)}/hypotheses/${P(hypId)}?threshold=${threshold}`);
          const fp = (fresh.parts || []).find((x) => x.claim_id === part.claim_id) || {};
          const round = before + 1;
          const newOnes = (fp.passages || []).filter((x) => x.round === round);
          const aboutN = newOnes.filter(about).length;
          whatsNew = { n, about: aboutN, claim_id: part.claim_id, round, terms };
          if (n) { newRound.set(part.claim_id, round); if (aboutN === 0) openFolds.add(`rest:${part.claim_id}`); }
          if (!n && terms && terms.length) triedTerms.set(part.claim_id, [...(triedTerms.get(part.claim_id) || []), ...terms]);
          if (terms && terms.length) termsResult.set(part.claim_id, { n, text: n ? `${n} more ${n === 1 ? "excerpt" : "excerpts"} read for ${terms.join(", ")}: ${aboutN} of them about ${r.decomposed ? "this part" : "this hypothesis"}. They are marked “new” below.`
            : `Nothing new was found for ${terms.join(", ")}: no unread excerpt contains these words. Try other words, or words that appear in your documents.` });
          if (n) termsOpen.delete(part.claim_id);
          toast(n ? `${n} more ${n === 1 ? "excerpt" : "excerpts"} read. See “Just now” in the answer box.` : "Nothing new was found for these words.", n ? "ok" : "warn", { small: true, ttl: 4000 });
          if (mine()) { current = fresh; draw(fresh); window.scrollTo(0, y); }
        } else if (job.state === "error") jobFailed(job);
        else replace(status);
      } catch (e) { replace(status); showError(e); }   // hunt phase 1 (PAGESA-6): no panel left running after an error
      moreBtn.disabled = termsGo.disabled = false;
    };
    moreBtn.addEventListener("click", () => run());
    termsGo.addEventListener("click", () => { const t = termsInput.value.split(",").map((x) => x.trim()).filter(Boolean); if (!t.length) { termsInput.focus(); return; } run(t); });
    enterPresses(termsInput, termsGo);
    const totalEx = r.passages_in_project;
    // 0.12: the two buttons side by side, one line under them
    moreBtn.title = `The AI reads up to ${k} more excerpts that match the same words.`;   // 0.12: "Look for more evidence"
    termsBtn.title = "Type words your documents might use; the AI reads the excerpts that contain them.";
    // 0.16 (F2): a note of yours, made on a document, as an excerpt you judged
    const noteBtn = button({ kind: "quiet", sm: true, title: "One of your notes on a document's words becomes an excerpt you judged",
      onClick: async () => {
        const res = await addNoteToPart(part.claim_id, r.decomposed ? part.claim : null);
        if (!res) return;
        toast(res.new ? "Your note is an excerpt of the check now, with your judgement." : "The check had that passage already: your judgement of it is set.", "ok", { small: true });
        const y = window.scrollY;
        await load();
        window.scrollTo(0, y);
      } }, icon("highlighter", { size: 13 }), "Add one of your notes");
    row.append(...[
      none && !leftUnread(part) ? h("p", { class: "more-line more-first" }, totalEx && readN >= totalEx ? "Every excerpt in your documents has been read." : "Every matching excerpt has been read.") : null,
      // the AI's two ways to read more, with their one mark after them; the AI line under them; your notes, which
      // no AI reads, on a line of their own (DESIGN 4.4: one mark for a row of AI buttons, and only AI buttons in it)
      h("div", { class: "more-btns" }, withAI(none ? null : moreBtn, termsBtn)),
      termsBox, readsLine("the excerpts it finds"), status,
      h("div", { class: "more-notes" }, noteBtn)].filter(Boolean));   // Element.append(null) would write "null"
    return row;
  }

  // hunt phase 1 (PAGESA-2): the box is made once and put back on every draw; it takes the note as fetched only while
  // nothing typed in it waits (keepNote, set by draw() before the page is cleared)
  function noteCard(r) {
    if (!noteBox) {
      const ta = textarea({ id: "note", "data-hold": "note", placeholder: "What to check by hand, which document to trust…" });
      const state = h("span", { class: "note-saved", "aria-live": "polite" });
      // 0.14.3: a note is saved at once when the box loses focus and when the page is closed, not only after the pause
      // bug hunt, phase 2 (FOUND-9): one save at a time, in the order made, so two saves cannot be answered the other way round
      // and leave the older note kept (saveOne never throws: its catch is inside). Each sends what the person typed last when its
      // turn comes, never what a redraw put into the box (an older note read meanwhile)
      let typed = null;
      const kept = (text) => { if (ta.value === text) { noteDirty = false; state.textContent = "Saved"; } if (current) current.note = text; };
      const saveOne = async () => {
        const text = typed === null ? ta.value : typed;
        try { await sendNote(noteKey, notePath, text, (signal) => api("PUT", notePath, { note: text }, { signal }), () => { if (box.isConnected) kept(text); }); kept(text); }
        catch (e) { state.textContent = "Not saved"; showError(e, timedOut(e) ? { button: { text: "Save again", onClick: () => { if (noteDirty) { state.textContent = "Saving…"; saveNow(); } } } } : {}); }
      };
      // a note this page (as it was before the person left it) could not save: in the box again, unless something is typed there now
      const take = () => {
        if (noteDirty || !unsentNotes.has(noteKey)) return false;
        ta.value = typed = unsentNotes.get(noteKey);
        unsentNotes.delete(noteKey);
        noteDirty = true;
        state.textContent = "Not saved";
        return true;
      };
      // a save still waiting for its turn when the page is left is not sent: the save on leaving carries the box's text, and an older text
      // sent after it would be the one kept
      // after the saves still on their way from a page of this hypothesis that was left
      const saveNow = () => afterNoteSaves(noteKey, () => (box.isConnected ? saveOne() : undefined));
      const save = debounce(saveNow, 600);
      ta.addEventListener("input", () => { typed = ta.value; noteDirty = true; state.textContent = "Saving…"; save(); });
      ta.addEventListener("blur", () => { if (noteDirty && ta.isConnected) { if (save.cancel) save.cancel(); saveNow(); } });
      noteBox = ta; noteState = state; noteSave = save;
      openNotes.set(noteKey, { box: ta, kept, take });
      if (take()) keepNote = true;
    }
    if (!keepNote) { noteBox.value = r.note || ""; noteState.textContent = r.note ? "Saved" : ""; }
    return cardBox({ class: "result-notes", "aria-label": "Your notes", title: h("label", { for: "note" }, "Your notes"), action: noteState }, noteBox);
  }

  // ------------------------------------------------------------------------------------------
  // 0.12: the page's technical details (the strictness slider for this page, how the check was made, CSV and JSON),
  // in the last row with Delete, also while a check waits
  function techCard(r, parts) {
    const o = r.options || {};
    const qs = `?threshold=${threshold}`;
    const input = h("input", { type: "range", min: 0.3, max: 0.95, step: 0.05, value: threshold, id: "thr", "aria-describedby": "thr-help" });
    const out = h("output", { for: "thr", class: "nowrap" }, `${strictness(threshold)} (${Math.round(threshold * 100)}%)`);
    input.addEventListener("input", () => { out.textContent = `${strictness(input.valueAsNumber)} (${Math.round(input.valueAsNumber * 100)}%)`; });
    input.addEventListener("change", () => setThreshold(Number(input.value)));
    // how the excerpts were found, part by part: what was read (and by whom), each search and the AI's note on it
    const found = parts.filter((part) => (part.rounds_info || []).length || triedTerms.get(part.claim_id)).map((part) => {
      const ps = part.passages || [];
      return h("div", { class: "found-part" },
        parts.length > 1 ? h("p", { class: "found-claim" }, `Part ${part.part}: `, h("span", { class: "serif" }, part.claim)) : null,
        h("p", { class: "rounds-read" }, readSentence(ps, new Set(ps.map((x) => x.doc_id)).size, r.documents_in_project), oneReader && READ_BY[oneReader] ? `; ${READ_BY[oneReader][1].toLowerCase()}` : "", "."),
        roundsBlock(part, r));
    });
    return keptFold("tech", { sm: true, class: "tech-card" }, "Technical details",
      h("div", { class: "details-body" },
        found.length ? h("div", { class: "found" }, h("h3", { class: "found-head" }, "How the excerpts were found"), found) : null,
        r.status === "waiting" ? null : h("div", { class: "threshold-ctl" },
          h("label", { for: "thr" }, "See this result at another strictness"), h("span", { class: "muted small" }, "relaxed"), input, h("span", { class: "muted small" }, "strict"), out,
          h("span", { class: "muted small", id: "thr-help" }, "Only this page changes. To change it for every result: ", h("a", { href: "#/settings/basics" }, "Settings"), ". A stricter setting counts fewer judgements, but can still count wrong ones.")),
        r.status_any && r.status_any !== r.status ? h("p", { class: "small res-any-note" }, icon("info", { size: 13 }), " If every judgement counted, whatever the AI's certainty, the answer would be: ", statusBadge(r.status_any, { short: true })) : null,
        h("dl", { class: "kv-grid res-tech-grid" },
          r.status === "waiting" && !(r.model || o.model) ? null : h("div", { class: "kv" }, h("dt", {}, "AI model"), h("dd", {}, r.person_only ? "none: every excerpt is for a person to judge" : `${r.model || o.model || "unknown"}${o.backend ? ` (${o.backend})` : ""}`)),
          h("div", { class: "kv" }, h("dt", {}, "Search"), h("dd", {}, o.search === "keywords+meaning" ? `same words + search by meaning (${o.embed_model || ""})` : "same words only")),
          h("div", { class: "kv" }, h("dt", {}, "Excerpts per claim"), h("dd", {}, `${o.k ?? "?"}, at most ${o.per_doc ?? "?"} per document`)),
          h("div", { class: "kv" }, h("dt", {}, "Other words"), h("dd", {}, o.expand ? "yes, suggested by the AI" : "no")),
          h("div", { class: "kv" }, h("dt", {}, "Checked in parts"), h("dd", {}, r.decomposed ? `yes, ${parts.length}` : "no")),
          o.prepared ? h("div", { class: "kv" }, h("dt", {}, "Looked at before checking"), h("dd", {}, [o.prepared.parts ? `parts ${o.prepared.edited_parts ? "changed by you" : "as the AI proposed"}` : null, o.prepared.terms ? `search words ${o.prepared.edited_terms ? "changed by you" : "as the AI proposed"}` : null].filter(Boolean).join(", ") || "yes")) : null,
          o.second_pass ? h("div", { class: "kv" }, h("dt", {}, "Sorted again by wording"), h("dd", {}, "yes")) : null,
          o.doc_ids && o.doc_ids.length ? h("div", { class: "kv" }, h("dt", {}, "Searched in"), h("dd", {}, `${o.doc_ids.length} chosen documents`)) : null,
          h("div", { class: "kv" }, h("dt", {}, "Result id"), h("dd", { class: "mono" }, r.hyp_id))),
        null));
  }

  function downloadsCard(r, parts) {
    const qs = `?threshold=${threshold}`;
    // 0.12: one row per download, the button first and one line on what it holds
    const row = (btn, what) => { if (!btn.title) btn.title = what; return h("div", { class: "dl-row" }, btn, h("span", { class: "dl-what" }, what)); };
    return cardBox({ class: "downloads", "aria-label": "Downloads", title: "Download" },
      h("div", { class: "dl-rows" },
        row(downloadButton({ onClick: () => download(`/api/projects/${P(project)}/hypotheses/${P(hypId)}/export.xlsx${qs}`).catch(showError) }, "Excel (.xlsx)"),
          "The answer, every excerpt and judgement, your notes."),
        row(downloadButton({ title: "Readable in any PDF reader: green supports, amber partly, red contradicts, with a note on each",
          onClick: () => download(`/api/projects/${P(project)}/hypotheses/${P(hypId)}/annotated.zip${qs}`).catch(showError) }, "Highlighted documents (.zip)"),
          "Each document, its quotes highlighted."),
        // 0.18: which zip is which: what you shared (for a colleague), or the whole project (to move it)
        row(zipButton(project, "shared", { text: "What you shared (.zip)" }), ZIP_WORDS.shared.what),
        row(zipButton(project, "all", { text: "Whole project (.zip)" }), ZIP_WORDS.all.what),
        // 0.18.7 (G5): the whole project for NVivo, ATLAS.ti and MAXQDA (REFI-QDA)
        row(downloadButton({ onClick: () => download(`/api/projects/${P(project)}/export.qdpx${qs}`).catch(showError) }, "NVivo, ATLAS.ti, MAXQDA (.qdpx)"),
          "Every hypothesis, code, label and note of the project, for another program of qualitative analysis."),
        h("div", { class: "dl-row" }, h("span", { class: "dl-what dl-wide" }, downloadButton({ onClick: () => download(`/api/projects/${P(project)}/hypotheses/${P(hypId)}/export.csv${qs}`).catch(showError) }, "CSV"), " ",
          downloadButton({ onClick: () => download(`/api/projects/${P(project)}/hypotheses/${P(hypId)}/export.json${qs}`).catch(showError) }, "JSON"), " (for programmers)"))));
  }

  async function deleteHyp(r) {
    // 0.16 (F4): why the claim was dropped goes into the research log
    const ok = await askWhy({ title: "Delete this result?", confirmText: "Delete", placeholder: "For example: the claim was reworded, outside the scope, a duplicate",
      message: h("div", {}, h("p", {}, "The hypothesis, the judgements and your notes are removed from the hypotheses of this project. The documents stay; the research log keeps a line about it."), h("p", { class: "serif" }, r.text)),
      // hunt phase 1.5 (wave 6): sent from the dialog's button, so a refusal keeps the reason typed (it was lost)
      save: (why) => api("DELETE", `/api/projects/${P(project)}/hypotheses/${P(hypId)}${why ? `?why=${encodeURIComponent(why)}` : ""}`) });
    if (!ok) return;
    toast("Result deleted.", "ok");
    navigate(r.batch_id ? `#/hypotheses?batch=${encodeURIComponent(r.batch_id)}` : "#/hypotheses");
  }

  await load();
  adoptRunningJobs();
  return () => { if (noteBox && (openNotes.get(noteKey) || {}).box === noteBox) openNotes.delete(noteKey); clearTimeout(waitTimer); if (noteSave && noteSave.cancel) noteSave.cancel(); saveNoteOnLeave(); window.removeEventListener("pagehide", saveNoteOnLeave); watchers.forEach((w) => w.stop()); };
}

function clashNotice(r) {
  const whose = (n) => n === "you" ? "your" : `${n}’s`;
  if (r.clash) {
    return notice({ kind: "attention", icon: "copy", class: "clash-notice", role: "note" },
      h("p", {}, h("strong", {}, "Sync clash. "), `This is ${whose(r.clash.name)} version of this check. It came in beside the other version on ${fmt.dateShort(r.clash.at)}, so nothing was lost.`),
        h("p", { class: "small" }, h("a", { href: `#/h/${encodeURIComponent(r.clash.of)}` }, "Open the other version"), " · Keep the one you want and delete the other when you have compared them."));
  }
  return notice({ kind: "info", icon: "copy", class: "clash-notice", role: "note" },
    h("p", {}, h("strong", {}, "Sync clash. "), r.clash_copies.length === 1 ? `${whose(r.clash_copies[0].name)[0].toUpperCase()}${whose(r.clash_copies[0].name).slice(1)} version of this check came in beside it.` : `${r.clash_copies.length} other versions of this check came in beside it.`),
      h("p", { class: "small" }, ...r.clash_copies.flatMap((c, i) => [i ? " · " : "", h("a", { href: `#/h/${encodeURIComponent(c.hyp_id)}` }, `Open ${whose(c.name)} version`)])));
}

// 0.14: how the other people of a shared project judged this excerpt (the judgement in force is on the card itself).
// A different answer is marked: it is where you and a colleague disagree.
function othersLine(p) {
  const word = (v) => !v ? "a comment only" : v === "not_relevant" ? "not about this" : GRADE_TEXT[v].toLowerCase();
  const differs = (o) => o.verdict && p.user_verdict && o.verdict !== p.user_verdict;
  // hunt phase 1 (PAGESA-1): the judgement in force is yours, or a colleague's (then "theirs", by name)
  const inForce = othersInForce(p);
  return h("div", { class: "ev-others small" }, icon("users", { size: 13 }),
    h("span", {}, "Also judged: ", ...(p.others || []).flatMap((o, i) => [i ? "; " : "",
      h("span", { class: differs(o) ? "ev-other-differs" : "", title: [o.note ? `Comment: ${o.note}` : "", o.at ? `On ${fmt.dateShort(o.at)}` : ""].filter(Boolean).join(" · ") || null },
        h("strong", {}, o.mine ? "you" : o.name), ` ${word(o.verdict)}`, differs(o) ? (inForce ? ` (differs from ${inForce}’s)` : " (differs from yours)") : "")])));
}

// A block (paragraph or page) of a document, with a global character span highlighted where it overlaps. The
// block’s heading lines (0.6: `headings`, offsets in its text) are shown bold. All are the app’s offsets, turned
// into indices of the block’s text for passageNode().
export function blockNode(b, span, tag = "p", cls = "") {
  const text = b.text || "";
  const breaks = breaksToIndex(text, (b.headings || []).map((x) => ({ at: x.at, end: x.end, kind: "heading" })));
  if (!span) return passageNode(text, null, null, tag, cls, breaks);
  const n = cpLength(text);
  const s = Math.max(0, span.start - b.start), e = Math.min(n, span.end - b.start);
  if (e <= 0 || s >= n || e <= s) return passageNode(text, null, null, tag, cls, breaks);
  return passageNode(text, cpToIndex(text, s), cpToIndex(text, e), tag, cls, breaks);
}

// What the blocks around one block are called: "paragraphs" (also within a page), "pages", or nothing to say.
export function blockUnit(b) {
  const label = (b && b.label) || "";
  if (/paragraph/i.test(label)) return "paragraphs";
  if (/^page/i.test(label)) return "pages";
  return "parts";
}
