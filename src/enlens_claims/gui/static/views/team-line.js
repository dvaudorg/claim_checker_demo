// The team line (docs/DESIGN.md 5.1): the project switch's second row, under the project's name, a link to the Team
// page (#/team), there whenever a project is open, and in a project with a team the team's state at its end in fixed
// words (lib.js teamLine().set()). It follows the window events
// app.js fires after each look at the project's poller ("enlens-sync-state", "enlens-sync-news"); while the Team page
// is open, the page's own count of what is new (teamPanel({ onCount }), setTeamPageCount()) takes the poller's place.
import { App, teamLine } from "../lib.js";
import { whenText, roundWorked } from "./team-state.js";

// What the team line says, from the poller's answer (GET …/sync-poller) and what is new: the first that holds of a
// round running, offline, the last round not working, paused, what is new, when the last round was (or that it was
// stopped); and before the first round since ENLENS started (the poller knows only its own rounds, so it cannot say
// when the copies were last in step), when the next one comes: "no round yet" would read as never, beside a Team page
// that says when.
export function teamWords(s, count = 0, now = new Date()) {
  const r = s && s.round;
  if (!s) return { kind: "ok", words: "no round yet" };
  if ((r && (r.state === "running" || r.state === "queued")) || s.state === "due") return { kind: "running", words: "syncing now…" };
  if (s.state === "offline" || s.offline) return { kind: "attention", words: "offline" };
  const stopped = s.last_round && s.last_round.state === "cancelled";
  if (s.last_round && !stopped && !roundWorked(s.last_round)) return { kind: "attention", words: "round did not work" };
  if (s.paused || s.paused_all) return { kind: "ok", words: "paused" };
  if (count > 0) return { kind: "ok", count: `${count} new` };
  if (stopped) return { kind: "ok", words: "round stopped" };
  if (s.last_round) return { kind: "ok", words: syncedWords(s.last_round.finished_at, now) };
  if (typeof s.next_round_in === "number") return { kind: "ok", words: s.next_round_in < 60 ? "round in a moment" : `round in ${Math.ceil(s.next_round_in / 60)} min` };
  return { kind: "ok", words: "no round yet" };
}
// "synced 15:44" (today), "synced yesterday", "synced 12 Nov" (from whenText's "Today 15:44", "Yesterday …", "12 Nov …")
function syncedWords(t, now) {
  const w = whenText(t, now);
  if (!w) return "synced";
  if (w.startsWith("Today ")) return `synced ${w.slice(6)}`;
  if (w.startsWith("Yesterday ")) return "synced yesterday";
  return `synced ${w.slice(0, w.lastIndexOf(" "))}`;
}

let entry = null;        // the line (lib.js teamLine()), in place of index.html's plain one
let sync = null;         // the poller's last answer for this project, or null (no team, not read yet)
let pollCount = 0;       // what came in and was not seen, as the poller counts it
let pageCount = null;    // … as the open Team page counts it (with what waits for your word), or null
let countFor = null;     // the project the counts are of

function draw() {
  if (!entry) return;
  if (!sync || !sync.folder) { entry.set(); return; }
  entry.set(teamWords(sync, pageCount !== null ? pageCount : pollCount));
}

// The Team page's own count while it is open (null when it closes: the poller's count again)
export function setTeamPageCount(n) {
  pageCount = n === null || n === undefined ? null : Number(n) || 0;
  draw();
}

// The Team page read the project's state and found no team (left just now, or never had one): the entry says nothing
// more, without waiting for the poller's next look
export function teamFoundOnPage(project, has) {
  if (project !== App.project || has) return;
  sync = null; pollCount = 0;
  draw();
}

export function initTeamLine() {
  if (entry) return;
  const plain = document.getElementById("team-line");
  if (!plain) return;
  entry = teamLine({ id: "team-line" });
  const current = plain.getAttribute("aria-current");
  if (current) entry.setAttribute("aria-current", current);
  entry.hidden = plain.hidden;   // app.js renderProjectSwitch hides it while there is no project
  plain.replaceWith(entry);
  countFor = App.project;
  // after each look (null when it could not look): the state of a project with a team; none without
  window.addEventListener("enlens-sync-state", (e) => {
    const s = e.detail;
    if (!s || s.project !== App.project) return;
    sync = s;
    pollCount = s.folder ? (s.came_in || {}).count || 0 : 0;
    draw();
  });
  window.addEventListener("enlens-sync-news", (e) => {
    const s = e.detail;
    if (!s || s.project !== App.project) return;
    pollCount = (s.came_in || {}).count || 0;
    draw();
  });
  // another project: nothing of the last one is said until its own state arrives
  App.onChange(() => {
    if (App.project === countFor) return;
    countFor = App.project;
    sync = null; pollCount = 0; pageCount = null;
    draw();
  });
  draw();
}
