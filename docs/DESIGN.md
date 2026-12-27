# The ENLENS interface: design guide

What every kind of element on ENLENS's screens means, how it looks, when to use it, which helper makes it and the one
place its look is defined. It is for anyone who changes the interface (a person or a Claude Code session), and for the
owner or a reviewer who points at a piece of a screen and asks "does this fit?".

**How to use it.** Come with one question. Find the meaning in [the language on one page](#1-the-language-on-one-page)
or the element in the contents, read its entry, compare it with the [live reference](#10-the-live-reference-and-the-checks)
(`#/design` in the running app), stop. Every element's entry has the same parts: **Means**, **Use**, **Not for**,
**Looks** (with its variants and states), **Make it** (the helper), **Lives in** (one file and section).

**The identity.** Warm paper greys, one teal accent, a sans-serif for the interface and a serif for the documents' own
words, plain UK English, light and dark as equals: a quiet instrument for reading evidence. This guide makes that
identity consistent; it does not replace it. Four invariants carry it, and a newcomer picks them up from the first
screens:

- **An edge means you can press it.** Every button has a visible edge at rest; nothing else that looks pressable does.
- **Teal words take you somewhere.** A link is teal (underlined in running text); the name of an item in a list is teal
  and opens it. Teal on a ground means *here* or *chosen*.
- **A coloured pill is a judgement of the evidence.** Green, amber, purple, red and slate pills say what the documents
  say, and nothing else is a pill or wears those colours with a circle icon.
- **The chip answers "does this use the AI?"**, and the cloud or the house says where the text goes.

Contents: [1 The language](#1-the-language-on-one-page) · [2 Checking a screen](#2-checking-a-screen) ·
[3 The identity](#3-the-identity) · [4 Elements](#4-elements) · [5 The navigation's pieces](#5-the-navigations-pieces) ·
[6 Action or place](#6-action-or-place-the-cases-the-app-meets) · [7 Writing](#7-writing-on-the-interface) ·
[8 Accessibility](#8-accessibility) · [9 Where the look lives](#9-where-the-look-lives) ·
[10 The live reference and the checks](#10-the-live-reference-and-the-checks)

---

## 1 The language on one page

One meaning, one look. If a piece of the interface means one of these things it looks like this, and nothing else
looks like this. **A piece that cannot be named from this table is a misfit.**

| The researcher should read… | It looks like… | Element |
| --- | --- | --- |
| Press me to do something | Words (often with an icon) in a box with an edge | [Button](#41-buttons) |
| The main thing to do here | The one solid teal box of the page, card or dialog | [Main button](#41-buttons) |
| This removes or deletes | Red words in a red-edged box; solid red only in the dialog that confirms it | [Danger button](#41-buttons) |
| Show or hide a panel right here | A button whose chevron turns | [Toggle](#41-buttons) |
| An action shown by its icon (close, copy, help) | An icon with no box, a tooltip with its name | [Icon button](#42-icon-buttons) |
| This takes me somewhere | Teal underlined words | [Link](#43-links) |
| The name of a thing; it opens it | Teal words, underlined when pointed at | [Title link](#43-links) |
| The one way on, done on another page | Teal underlined words in 600, an arrow after them | [Next-step link](#43-links) |
| A place in the app | An icon and a noun in the sidebar | [Sidebar entry](#51-the-sidebar) |
| I am here | Soft teal ground, teal words in 600 (in the sidebar); a teal line under the tab (in tabs) | [Sidebar entry](#51-the-sidebar), [view tab](#45-view-tabs) |
| Another view of this place | A tab on a line under the page title | [View tab](#45-view-tabs) |
| One of a few values, shown in place | Small separate boxes; the chosen one soft teal with a teal edge | [Choice](#46-choices) |
| A choice whose options need a sentence | Cards with an icon, a title and a line; the chosen one soft teal | [Option card](#47-option-cards) |
| Type or pick here | A white box with a strong edge, its label above it | [Form field](#48-form-fields) |
| Does this use the AI? | The chip icon and *Uses the AI*, *AI on request* or *No AI*, in grey | [AI mark](#44-the-ai-mark-and-the-ai-line) |
| Where my text goes, who reads it | The cloud (Claude) or the house (this computer) and one sentence | [AI line](#44-the-ai-mark-and-the-ai-line) |
| Which AI works on this, and where | **Left is this computer, right is Claude**, at every size: the house on a solid ink tile at the left end, the cloud on a hollow tile at the right end, one split bar above them; an engine with no work in the job is not shown | [AI run panel](#421-progress-and-work-states) |
| Ask the AI for this work | A button with the play icon, a verb and what it works on, *Uses the AI* after it; only a panel's own *Start Claude Code* / *Start qwen3.5:9b* names an engine | [Ask button](#41-buttons) |
| What the evidence says | A coloured pill with a circle icon: green, amber, purple, red, slate | [Judgement badge](#49-judgement-badges) |
| A fact about this item | A small grey rectangle | [Tag](#410-tags-and-counts) |
| A judgement that does not count | Its pill with no fill and a dashed edge (the one dashed edge on a pill) | [Judgement badge](#49-judgement-badges) |
| Who did it | The person icon and *You* or initials, in a tag | [Person mark](#410-tags-and-counts) |
| Two versions of one thing | Two grey boxes side by side, *Keep mine* / *Keep theirs* under them | [Comparison](#427-comparisons) |
| A task done in a fixed order, and where I am in it | Numbered circles on a rail: the step in hand teal and open, the ones done ticked, the ones to come muted | [Guided steps](#428-guided-steps) |
| This needs me | Amber with the warning triangle | [Attention tag](#410-tags-and-counts), [notice](#412-notices), [status area](#52-the-status-area-and-the-last-row) |
| Something went wrong | Red with the alert circle | [Error notice](#412-notices), [toast](#415-toasts) |
| Something to know before going on | A grey box with an icon | [Notice](#412-notices) |
| Nothing here yet, and how to fill it | A dashed frame, a large icon, one step | [Empty state](#413-empty-states) |
| Just happened (saved, copied) | A short card at the bottom right with a tick | [Toast](#415-toasts) |
| Decide this now | A box over a dimmed page | [Dialog](#416-dialogs) |
| More actions for this one thing | *More* and a list in a floating box | [Menu](#417-menus) |
| More about this | A small (?) | [Help mark](#418-help-notes-and-defined-terms) |
| This word has a definition | A dotted underline | [Defined term](#418-help-notes-and-defined-terms) |
| My own working space beside the page | The research log in a panel on the right, opened by one button in the same spot on every page (not on the Research log page) | [Drawer](#419-the-drawer) |
| My team on this project, and its state | The team line under the project's name, with a few words at its end (*synced 15:44*, *3 new*) | [Team line](#51-the-sidebar) |
| Work under way, waiting, not running | A pulsing teal dot and a time; a clock; a pause mark in amber, always with words | [Work state](#421-progress-and-work-states) |
| More here, folded away | A grey line with a chevron before it | [Fold](#422-folds) |
| The research's own words (documents, hypotheses, concepts, themes) | The serif face | [Type](#32-type) |
| The quote the AI found | Yellow with a line under it; in an excerpt card, its grade's tint and line | [Quote](#423-quotes-and-highlights) |
| My highlight | My colour as a ground, no line | [Highlight](#423-quotes-and-highlights) |
| Words found by a search or a code | Soft teal, no line | [Search hit](#423-quotes-and-highlights) |

**Why five minutes is enough.** The whole language rests on the four invariants at the top of this guide. The AI has one
icon (the chip), where text goes has two (the cloud, the house), "needs you" has one (the triangle), "went wrong" one
(the alert circle). Nothing else carries those icons or those colours. **Which engine works is told by its side**:
wherever AI runs, this computer is on the left and Claude on the right (0.19.13); position needs no colour, no
pattern and no word, and reads in greyscale, to a colour-blind eye and in a 66 px row.

**A five-minute test.** Give a new user five minutes in the dev server's Demo project, then ask them to point at: the
main action of this page; something that would send text to the AI; where they are; something that needs them; what
the documents say about a hypothesis; a place to type; on an empty page, where to go next. Any hesitation is a finding,
filed against the element.

---

## 2 Checking a screen

A procedure for the owner or a reviewer; a few minutes per screen. Open the screen in the light and the dark theme and
at 390 px wide (`docs/DEVELOPING.md`, *Trying the app*), and open `#/design` beside it.

1. **Name everything.** Point at each element and name it from [section 1](#1-the-language-on-one-page). Anything
   unnamed is a misfit.
2. **Compare it with the reference.** Find the element's section on `#/design`: it has this guide's numbers and
   titles. A different corner, edge, weight, size, colour or icon is a misfit.
3. **Does it do, or go?** Pressing it changes something: it must look like a button. It moves you to another page,
   view or place on the page: it must look like a link, a tab or a sidebar entry ([section 6](#6-action-or-place-the-cases-the-app-meets)).
4. **Every colour has its meaning.** For each hue on screen, find it in [3.1](#31-colour). Green, amber, purple, red or
   slate on anything that is not a judgement (amber and red: or a needs-you or went-wrong state in its own form) is a
   misfit. The quote's yellow anywhere but the quote is a misfit; words the program found by matching are soft teal.
5. **The AI is said once per thing.** The page's eyebrow carries one AI mark; every button that sends text to an AI
   (a check, *Read more excerpts*, *Ask a stronger model*, *Label them again*, *Start Claude Code*…) has *Uses the AI*
   beside it (one mark for a row of such buttons); no button carries an AI-looking icon or the chip; a card that sends
   text has one AI line, under its AI actions ([4.4](#44-the-ai-mark-and-the-ai-line)).
6. **The words.** Buttons are verbs, places nouns, numbers say what they count, UK spelling ([section 7](#7-writing-on-the-interface)).
7. **The keyboard.** Tab through: every action is reached, the focus ring always shows, Escape closes what opened.
8. **Find the source** (two minutes in the browser's inspector). Select the piece and read its *Styles*: every rule
   that draws it comes from its component's section of `components.css` (or from `site.css`, an installation's own
   look). A rule from `views.css` that sets more than its place, or an `element.style` entry, is the misfit even when
   the piece looks right today: it is the rule that makes it look wrong after the next change to the component.

Write a finding as: *"<element> on <page> is <what it is>; the guide has <what it should be> (DESIGN.md §n)."*

---

## 3 The identity

### 3.1 Colour

Every colour is a token in `tokens.css`, set for light and dark; nothing else names a colour (`#design` shows them
all). **Who may use which colour:**

| Colour (tokens) | Means | Used by | Never for |
| --- | --- | --- | --- |
| Teal, solid (`--accent`, `--on-accent`, `--focus`) | The main action; the app at work; focus | Main button, running dot, progress bar, focus ring, the heat grid's cells | Decoration, a fact, a heading |
| Teal words (`--accent-text`, `--accent-strong`) | Takes you somewhere; chosen | Links, title links, the current entry, tab and option; the icon of a card that opens a place (an Overview card, on a grey tile) | A state, a fact |
| Soft teal ground (`--accent-soft`) | Here; chosen; found by words | Current sidebar entry, chosen choice and option card, the drawer's open button, search hits and a code's words, the open code's row in the codebook editor, the box where a dragged item will land | Notices, tags, a message of any kind, an icon's tile |
| Green (`--ok*`) | The evidence supports | Judgement badges; the quote's tint in an excerpt card that supports | Success, "set up", "local", "high certainty" |
| Amber (`--partly*`) | Partly supports | Judgement badges; the quote's tint | Warnings (those are `--attention`) |
| Purple (`--mixed*`) | Mixed evidence: some documents for, some against | Judgement badges; "some for, some against" in an answer | The AI, a second model, a disagreement |
| Red (`--bad*`) | Contradicts | Judgement badges; the quote's tint | — |
| Slate (`--none*`) | No evidence; not about the hypothesis | Judgement badges; the quote's tint | — |
| Amber with the triangle (`--attention*`) | Needs you | Attention tags and notices, the stalled work box, the AI line when no AI can run | A judgement; anything without the triangle |
| Red, through `--danger*` | Removes, deletes; went wrong | Danger buttons, error notices and toasts, field errors, a menu's delete row | A judgement |
| Greys (`--text`, `--text-2`, `--muted`, `--faint`, `--surface*`, `--border*`, `--bg*`) | Everything else | Text, facts, tags, AI marks, the AI line, work states, done notices | — |
| Yellow (`--mark`, `--mark-line`) | The quote the AI found | `mark.quote` | A search hit, a highlight, anything else |
| Highlight colours (`--hl-*`) | Your own highlights | `mark.hl-*`, their swatches, a quoted highlight's edge | Anything the app says |
| Group colours (`--group-1` … `--group-5`) | Which group a concept falls in on the concept map (D1) | The concept map's marks and its legend, and the downloaded picture of the map, each always with its group's own shape (circle, square, diamond, triangle, hexagon), filled for groups 1 to 5 and outlined for 6 to 10, never colour alone; 3:1 or more against `--surface` in both themes. The map's lines are greys; what kind of link a darker line is, is told by the shape of its end (diamond, filled arrow, open arrow, ring, cross, a bar across each end), never by a colour or a dash | A judgement, a state, anything outside the map |

Amber and red each serve a judgement and a state. They are told apart by form, always: **a judgement is a pill with a
circle-family icon; a state is never a pill and carries the triangle (needs you) or the alert circle (went wrong).**
`--attention*` and `--danger*` start as the values of `--warn*` and `--bad*`, so an installation can colour the states
apart from the judgements in its `site.css` without touching a component.

**Where the five judgement colours may appear** (a test holds it): the judgement badges ([4.9](#49-judgement-badges)),
quotes and highlights ([4.23](#423-quotes-and-highlights)), the heat grid ([4.25](#425-the-heat-grid)), the excerpt
cards ([4.26](#426-excerpt-cards)), and on the result page its own evidence (the answer block, the dots before each
document's side, the excerpt table's edge). A grey for anything else is a grey token, never `--none*`.

### 3.2 Type

| Style | Face, size, weight (tokens) | For |
| --- | --- | --- |
| Display | Serif, `--fs-display` (1.65rem), 400 | A page whose title is the research's own words: a hypothesis, a document, a concept (`.title-display`) |
| Title | Sans, `--fs-title` (1.55rem), 600 | A page's `h1`, the first screen's title |
| Lead | Serif or sans, `--fs-lead` (1.2rem) | The box a hypothesis is written in, a part's claim, a theme's name, the Overview's group heads |
| Section | Sans, `--fs-section` (1.05rem), 600 | Section and card titles (`h2`, `h3`) |
| Body | Sans, `--fs-body` (15px), 400 | Interface text |
| Document text | Serif, `--fs-doc` (1rem), 400 | The documents' own words, excerpts, hypotheses in lists, the names of documents, concepts and themes |
| Small | Sans, `--fs-small` (.875rem), 400 | Small buttons, tags, AI marks, help, meta lines, tables |
| Fine | Sans, `--fs-xs` (.8rem), 400 | Times, a table's header row, key hints, a log entry's meta line |
| Group label | Sans, `--fs-label` (.72rem), 600, capitals, .04em | The sidebar's and the finder's group labels only |

Under 861 px a page's Title and Display take `--fs-title-sm` (1.35rem). **Every size is one of these tokens**: no
stylesheet writes a size in rem or px; only code and keys inside running text take a size relative to it (`.86em`).
**Two weights: 400 and 600** (`--fw-regular`, `--fw-strong`), and nothing else. **The serif is for the research's own words**: the
documents' text and titles, hypotheses, concepts and themes, your own entries in the research log; the interface never
sets its own words in serif. **Three faces from the system** (`--font-ui`, `--font-serif`, `--font-mono` for codes,
commands and times); no web fonts.

### 3.3 Space, corners, shadows, icons

| | Values (tokens) | Rule |
| --- | --- | --- |
| Space | 4, 8, 12, 16, 24, 32 px (`--space-1` … `--space-6`); 6 between small things on a line; 2 and 1 for a hairline nudge | 4 between an icon and its words; 6 between small things on a line; 8 between controls in a row; 12 inside a stack; 16 between cards; 24 after a page head and between sections; 32 the page's top. These place pieces on a page (`views.css`: margins and gaps, a test holds it); a component's own inside, its padding, is set in its section and named in its entry (a card's 18 × 20) |
| Corners | `--radius-xs` 4 (small marks and lines: code, keys, a quote's or a search's highlight, the focus ring, a bar's ends, a page's frame in the reading view) · `--radius-sm` 6 (tags, menu rows) · `--radius-ctl` 8 (every control, at every size) · `--radius` 10 (cards, panels) · `--radius-lg` 14 (dialogs, the drawer as a sheet) · `--radius-pill` (judgement badges, switches) | A pill is a judgement; the only other round shapes are a switch's track and a bar's (progress, a theme's size) |
| Shadows | none · `--shadow` · `--shadow-lg` | Nothing in the page's flow has a shadow: cards are flat. `--shadow`: what hangs from a trigger (help notes, the AI line's card). `--shadow-lg`: what lies over everything (menus, dialogs, toasts, the drawer over the page) |
| Icons | 12–13 px with small text · 15–16 px with body text and on buttons · 18 px sidebar entries · 20 px the large badge · 28 px empty states | Stroke icons from `icons.js` only, in `currentColor`. An icon never carries meaning alone: words beside it, or a name and a tooltip on an icon button |

**A dashed edge has one meaning: not in force, or not there yet.** A judgement that does not count (its badge), an
empty state's frame and the drop zone that waits for files, a tentative box (`inset({ tentative })`: a proposed link
not yet accepted, a reading nobody confirmed, a removed theme left out until it is brought back), a part left out of the reading. A box that is done or reviewed is never dashed; lines between the parts of a card are solid, and
so are the frames of `#/design`'s samples. Every dashed edge is named, with its meaning, in [9.5](#95-named-exceptions).

**Icons with a reserved meaning.** Each of these has one meaning and appears nowhere else:

| Icon | Means | Drawn only by |
| --- | --- | --- |
| The circle family: `circle-check`, `circle-half`, `circle-x`, `circle-dot`, `circle-dashed`, `circle-minus`, and `arrows-opposed` (mixed evidence) | A judgement of the evidence: an answer or a grade | The judgement badges (`statusBadge()`, `gradeBadge()`) and `judgementIcon()`, for a grade said in a dense place (a table of excerpts, the answers' counts, the answers' filter) |
| `cpu` (the chip) | Does this use the AI | The AI mark, `aiTag()` |
| `check` | Done, installed, read | Any page: *Zotero is open*, *The AI has read every passage*, a step done |
| `cloud`, `house` | Where text goes: to Claude, or it stays on this computer | The AI line, a document's AI setting, the Settings tab *AI* (it wears the sidebar AI line's icon) |
| `eye-off` | No AI reads it | A document marked *No AI*, an excerpt no AI read, *No AI (demo)* |
| `alert-triangle`, `alert-circle` | Needs you (amber); went wrong (red) | Their helpers only: `tag({ kind: "attention" })`, `notice({ kind: "attention" })` and `notice({ kind: "error" })`, `workState("attention")` and `workState("failed")`, `aiWhere(…, "attention")`, a field's error, the status area. A page never draws them; a caution that asks nothing of you (*It rests on a single document*, the evidence map's *rests on one document*) takes the `info` icon, as a grey tag (`tag({ icon: "info" })`) or an info notice |
| `search-x` | Nothing found by these words | An empty search, *Nothing matched* |
| `user` | Reviewed by you | The person mark |

"Done" is never the judgement's circle: `circle-check` says *supports*. A test holds the first two rows: a script names
the circle family or the chip only inside those helpers (`lib.js`), and no page reads `STATUS_ICON`.

### 3.4 Light and dark

Both themes are equal: every element is looked at in both before it ships. A theme differs only in token values; **no
rule outside `tokens.css` names a theme** (no `prefers-color-scheme`, no `data-theme`).

### 3.5 The tokens

`tokens.css` holds every token, light and dark. Releases add tokens and never rename or remove one; a changed value is
named in `CHANGELOG.md`. Besides the colours above: the faces (`--font-ui`, `--font-serif`, `--font-mono`), the type
scale (`--fs-*`, `--fw-*`), the spacing scale (`--space-*`), the corners (`--radius-*`), `--shadow`, `--shadow-lg`,
`--sidebar-w`, `--content-w`, `--drawer-w` (300 px, 340 px from 1,200 px wide; `--logdrawer-w` holds the same width for forks that use it),
`--heat-4` (the darkest heat cell), the concept map's group colours (`--group-1` to `--group-5`, D1), `--paper` (behind a picture of a document's page, and the ground of the concept map's downloaded picture), and the quote's tint in an
excerpt card by its grade (`--quote-ok`, `--quote-partly`, `--quote-bad`, `--quote-none`).

---

## 4 Elements

Each entry: **Means** · **Use** · **Not for** · **Looks** (variants and states) · **Make it** · **Lives in**. The
helpers are in `lib.js` (and `features.js` for the AI mark and the view tabs); every one is drawn on `#/design`.
Every helper takes `h()`'s attributes besides its own options (ids, `aria-*`, `on*` handlers, and a page's own class
for placement) and its children after them.

### 4.1 Buttons

**Means:** pressing it does something. **Use:** every action. **Not for:** going somewhere (a [link](#43-links)),
choosing a value shown in place (a [choice](#46-choices)).

| Kind | `button({ kind })` | Looks | Use |
| --- | --- | --- | --- |
| Main | `"main"` (`.btn-primary`) | Solid teal, white words, 600 | The one main action of a page, a card or a dialog (*Check*; *Next to review* on a result page, an arrow after its words). At most one in each |
| Standard | default (`.btn`) | The card's white, a strong edge, the text colour | Every other action |
| Quiet | `"quiet"` (`.btn-ghost`) | The same edge, no fill, secondary words | Lesser actions in rows: *Not about this*, *Say why*, *Cancel*, downloads; a job's *Stop* (`stopButton()`: small, with the stop icon) |
| Danger | `"danger"` (`.btn-outline-danger`) | Red words, a red edge, no fill | *Remove*, *Delete*: it opens the dialog that confirms. Never *Stop*: stopping ends work and removes nothing |
| Confirm | `"confirm"` (`.btn-danger`) | Solid red | Only the confirming button of a dangerous dialog (`confirmDialog()`) |

**Every button has an edge at rest** (`--border-strong`, the edge of every field), so a button never reads as words
or as a link. On a card, quiet and standard differ by their words (`--text-2` against `--text`); where a dense row needs
one action read first (*Agree*), it is standard and takes the row's first place. **One size step:** `sm: true`
(`.btn-sm`, .875rem) in rows, card feet, toolbars and the sidebar. There is no large size.

**As wide as its words.** A button takes the width its words and padding need. Where a row keeps its buttons in the
same place on every card (an excerpt's judging row), each has a `min-width` for its longest label, never a `width`: a
fixed width clips a longer label. A button that shows free text (your note on a document's AI setting, a chosen work's
title) cuts it with "…" inside its padding and says it whole in its tooltip.

**States.** Hover: a step darker, the edge stronger. Focus: the 2 px teal ring. Disabled: half opacity, and the reason
in its `title` or the line beside it. Busy (`busy: true`, `setBusy()`): disabled, `aria-busy`, the label stays and the
turning loader takes its first icon's place. A toggle (`toggle: true`): a chevron after the words that turns with `aria-expanded`. Opens beside
(`opens: true`, the drawer's button): soft teal while what it opens is open. A button that waits for you (*Start Claude
Code* or *Start qwen3.5:9b* with work waiting, after a few idle seconds) takes the AI run panel's slow breath (`.ar-nudge`,
5 s, in step with the clock), and stands still with a ring under reduced motion.

**The ask button: one rule for every button that asks the AI for work** (0.19.13). The play icon first (`aiButton()`),
a verb and what it works on, never who does it (*Check*, *Name the themes*, *Judge this pair*, *Draft from the
examples*, *Label 33 passages*; *Ask a stronger model* and *Get a second opinion* keep their object, as it is the
point), and *Uses the AI* after the row (`withAI()`). Standard, and the main kind only where it is the page's or the
card's one main action; small in cards, rows and toolbars. Pressed, it goes busy and the [AI run
panel](#421-progress-and-work-states) opens under it: it never shows progress by itself, and nothing is said by a
toast alone. **The engine start** is the one button that names an engine (*Start Claude Code*, *Start qwen3.5:9b*,
`aiStart()`): main, small, the play icon, its mark and its hint, and it lives only in the panel's side (and the
sidebar's row, the queue section of Settings).

**Two actions that are not `<button>`s:** a download makes a file, so it is a small quiet button even when it is an
`<a download>` (`downloadButton()`; a row of them: `downloadLinks()`); choosing a file is an action, so the label that
holds the hidden file input is a button (`fileButton()`). A label stays on one line; on a phone (520 px or less) a
label too long for the line wraps, left-aligned, rather than run out of the page, and `wrap` makes one wrap anywhere.
A page gives each button the room its label needs (a row of them wraps, a grid stacks at phone width), so a label that
fits the line never wraps.

**Make it:** `button({ kind, sm, icon, busy, toggle, opens, wrap, …attrs }, …children)`, `downloadButton()`,
`fileButton()`, `setBusy()`; `setButtonKind(button, kind)` when a button becomes the main one in place (set-up's *Next*
once Claude is ready, the sidebar's *Update*). `dialog()` and `confirmDialog()` draw their own (*Cancel* quiet, then main or confirm).
**Lives in:** `components.css` § 4.1.

### 4.2 Icon buttons

**Means:** an action shown by its icon alone. **Use:** close, copy, the theme, a help mark, removing a word from a
search. **Not for:** an action that needs words to be understood (a button).

**Looks:** the icon (16 px) in a 32 px square, no edge, secondary colour; hover a grey ground. `sm: true`: 24 px, muted,
teal on hover, for dense rows and the help mark only (32 px on a touch screen). Its name is its `aria-label` and its
tooltip. **Make it:** `iconButton({ icon, label, sm, size, onClick })`. **Lives in:** `components.css` § 4.2.

### 4.3 Links

**Means:** takes you somewhere: another page, a view, a place on this page, a page outside the app. **Use:** every
move. **Not for:** an action, even a small one inside a sentence ([section 6](#6-action-or-place-the-cases-the-app-meets)).

| Kind | `link({ kind })` | Looks | Use |
| --- | --- | --- | --- |
| Link | default (the base `a`) | Teal words, underlined | In a sentence, a foot, a toast |
| Title link | `"title"` (`.link-title`), `serif: true` for the research's own words | Teal words in the row's face at 400 (whatever holds it: a heading, a table cell), underlined when pointed at or focused; its size is the place's | The name of an item in a list, table, card or grid: a hypothesis, a document, a concept, a theme, a codebook. The name **is** the link: no separate *Open* |
| Back link | `"back"` (`.link-back`) | ← and the place's name, small | Above a page title (*All hypotheses*); the way out of a page whose item is gone |
| Next step | `"next"` (`.link-next`) | Teal underlined words in 600, an arrow after them | The one way on from an empty state or a notice to the page where the work is done (*Add documents on the Documents page*); it always has an address. Never beside a main button: a notice or an empty state has one step, a main button (done here) or a next-step link (done there) |
| Outside | `"external"` (`.link-external`) | Words and the outside-link icon; opens a new tab | The original file, GitHub |
| On this page | `"jump"` (`.link-jump`) | Like a link; it is a `<button>` because the place has no address | *Show it*, *Show in the text*, a place in the reading view. It only moves the view: what changes the page as it goes (*Next to review*) is a button |

**States:** hover a darker teal; the focus ring; visited looks the same. A link in a notice takes the notice's text
colour and keeps its underline. **Make it:** `link({ kind, serif, href, … }, …children)`. **Lives in:** the base `a` in
`app.css` (*Base elements*), the kinds in `components.css` § 4.3.

### 4.4 The AI mark and the AI line

**Means:** whether a thing uses the AI (the mark), and where its text goes and who reads it (the line). **Use:**
wherever a page, a card or a button involves the AI, as the two parts below say.

**The AI mark** answers "does this use the AI?" with three values, the same words everywhere (`aiTag()`,
`features.js`):

| Value | Words | Tooltip |
| --- | --- | --- |
| `uses` | *Uses the AI* | The AI does this work: it reads the passages it needs. |
| `optional` | *AI on request* | Works without the AI; the AI adds to it only when you ask. |
| `none` | *No AI* | Never uses the AI: it runs on this computer. |

**Where it goes:** a page's eyebrow (*Check · Uses the AI*, `featureEyebrow()`); the sidebar's group labels; an
Overview card's foot; right after **every** button that sends text to an AI, kept with it, one mark for a row of such
buttons (*Check* and *Look before checking* · *Uses the AI*; *Ask a stronger model* and *Get a second opinion* · *Uses
the AI*). A button that only opens a dialog or a panel where the AI is then asked carries the mark too (*Read this
excerpt again…*). The one exception is the sidebar's status area: it is the AI's own place, so its *Start* has no mark. **Looks:** the chip (12 px) and the words, grey,
.875rem, 400; no box, no colour of its own (never teal, never a judgement colour, never a pill). In a sidebar group
label it takes the label's size. **Not for:** where text goes (the AI line). A button never carries an AI-looking icon.

**The AI line** says where text goes and who reads it: the cloud (Claude) or the house (a model on this computer) and
one sentence (*Claude, on your plan, reads the excerpts it needs*). **Where it goes:** the sidebar's
[status area](#52-the-status-area-and-the-last-row), always; **once per card or section that holds AI actions, right
under the last row of them**; only folds (*Options*, *Technical details*), the action's own result and parts with no
AI action may follow it. When a card's AI action is in its head, the line is the card's last line; when a page's head
holds one, the line is the head's last line, under its actions (`pageHead({ ai: readsLine(…) })`). Never in a button's row. Work that
only a model on this computer does (excerpts from documents marked *Only a local AI*) has the house line,
`aiWhere(sentence, "local")`, not `readsLine()`. **Looks:** the icon (13 px) and the sentence, small, `--text-2`. When no AI can run
(no model downloaded, no key) or in Demo mode it takes the attention look: the triangle, amber, *No AI model set up
yet*. A document's AI setting is a [tag](#410-tags-and-counts) with the same icons: *Claude may read it* (cloud),
*Only a local AI* (house), *No AI* (`eye-off`: no AI reads it).

**Make it:** `aiTag(value)`; an ask button: `aiButton({ kind, sm, onClick }, words)` (the play icon; [4.1](#41-buttons));
buttons with their mark: `withAI(…buttons)` (it returns the buttons and the mark after them as one
wrapping group, `.with-ai`: where the row is too narrow the mark goes under the buttons; put them in the row: `h("div", { class: "btn-row" }, withAI(check, look))`);
`featureEyebrow(key)` (`features.js`); the AI line: `readsLine(what, { model })` says who reads *what* for the AI chosen
in Settings (*Claude, on your plan, reads the excerpts again.*), `aiWhere(sentence, "cloud" | "local" | "attention" |
"folder")` any other sentence. `aiTag()` and `withAI()` live in `lib.js` and `features.js` offers them too.
**Lives in:** `components.css` § 4.4.

### 4.5 View tabs

**Means:** other views of this place; each has its address. **Use:** a place's views (*Documents* | *Notes* |
*Bibliography*, *By document* | *Codebooks*, *Glossary* | *Map*, *Answers* | *Evidence map*, and in a project with a team
*Activity* | *People and settings*), Settings' tabs, a drawer's tabs (the component has them; the app's drawer holds one
view and has none). A place's views are reached through these tabs only, never through entries under a sidebar entry.
**Not for:** switching how the same content is shown (a [choice](#46-choices)).

**Looks:** words with a 14 px icon, secondary text, on a 1 px line; the current tab teal in 600 with a 2 px teal line on
the rule (`aria-current="page"`); hover a grey ground. **Counts:** a page's view tabs and Settings' tabs carry none (the
page says its counts); a drawer tab may carry one [count tag](#410-tags-and-counts) after its label that says in words
what is new behind it (*3 new*), never a bare number. A tab is a link; a drawer's tabs, which have
no address, are buttons with the same look, and the one pressed shows itself current. **Keys:** tabs without an
address are the whole tab pattern, made by `tabs()` so a page never adds it: only the chosen tab is in the Tab order;
Left and Right move to the previous and next tab and choose it, Home and End the first and last; the chosen tab is
`aria-selected`, and the part they show is a `tabpanel` named by it (each tab's `aria-controls`). **Make it:** a place's
views: `viewTabs(place, current)` (`features.js`, from the place's list of views); any other row of tabs (Settings'):
`tabs({ label, items: [[key, words, href, icon]], current })`, or items as `{ key, label, href, icon, count }` where a
drawer tab needs its count (`count: "3 new"`); without addresses, `onTab(key)` in place of the hrefs
and `panel`, the element they show (`row.choose(key)` chooses one from code, `row.setCount(key, "3 new")` changes a
tab's count and none hides it; a drawer's tabs are `drawer().tabs`).
**Lives in:** `components.css` § 4.5 (`.settings-tabs`; `.view-tabs` places them under a page head).

### 4.6 Choices

**Means:** one of a few values, shown in place; the content below follows it. **Use:** *Cards* | *Table*, a filter of
a list (*All 3* | *Supported 1*), *This page* | *All* in the drawer, the speed of Claude Code, which panel a document's
side shows, which of the Bibliography's lists shows (*Please confirm 3* | *To find 6* …), who sees an item you made (*Private* | *Shared with your team*, with the sharing states' icons; [5.5](#55-the-pieces-of-working-together)). A value that needs a word first (taking a shared item back) asks in a dialog, and the choice stays where it was until the answer. **Not for:** views with an
address (tabs), options that need a sentence each (option cards), on and off (a switch).

**Looks:** separate small boxes (8 px corners, 6 px apart, a strong edge, small type); the chosen one soft teal with a
teal edge and teal words in 600. A filter shows after its words the number of rows it would show. The chosen state is an
attribute, never a class: `aria-checked` in a radio group, `aria-pressed` for a filter. Arrow keys move between the
options; in a radio group they also pick, so a choice whose pick saves or loads something at once (your judgement of an
excerpt, one document of a search, a document's side panel, the Bibliography's lists) is a filter: the arrows only
move, and Enter or Space picks. `sm: true` for a tight
place (24 px high at least). A set of buttons that each mark themselves pressed is a choice, never quiet buttons with
`aria-pressed`: nothing else draws the chosen state. **Make it:** `choice({ label, options: [[value, words, count]], value, onPick,
filter, sm })`; its `.set(value)` changes the chosen one. **Lives in:** `components.css` § 4.6 (`.seg`, `.seg-btn`).

### 4.7 Option cards

**Means:** a choice whose options each need a sentence. **Use:** which AI reads the documents, who may read a
document, how to start a codebook, which note to use. **Not for:** a few short values (a [choice](#46-choices)), on or off (a
[switch](#48-form-fields)). **Looks:** cards in a grid: an icon, a title in 600, one line,
optionally a tag at the head's right (*Recommended*) and a quiet foot line (where text goes); the chosen card soft teal
with a 2 px teal edge. **Make it:** `optionCards({ label, options: [{ value, icon, title, text, tag, foot }], value,
onPick })`; with `name`, the cards are labels holding real radio inputs of that name (a form's question). Its `.set(value)`
chooses one without calling `onPick`. **Lives in:** `components.css` § 4.7.

### 4.8 Form fields

**Means:** type or pick here. **Use:** every value you type or pick in a form, a set-up step or a row of controls.
**Not for:** one of a few values shown in place (a [choice](#46-choices)), options that each need a sentence ([option
cards](#47-option-cards)). **Looks:** the card's white, a strong edge, 8 px corners; the label above (600), help
under it (muted, small); the placeholder muted and never the label's only copy.

| Field | Make it | Note |
| --- | --- | --- |
| Text | `field(label, input({ … }), { help })` | `mono: true` for a code or a command |
| Multi-line | `textarea({ … })` | |
| A hypothesis | `textarea({ hyp: true })` | Serif, 1.25rem: the researcher writes a claim about the documents; smaller when it holds a list |
| Select | `select({ … }, …options)` | The system's own list |
| Search | `searchField({ placeholder })` | The magnifier inside the field |
| Check box | the system's check box, its label after it | |
| Switch | `switchControl(label, on, { help })` | On or off, applied at once |
| Range | `rangeControl(label, { min, max, step, value, format, ends })` | Strictness |

A setting whose explanation is longer than one short help line keeps that line and puts the rest in a [help
mark](#418-help-notes-and-defined-terms) beside its label: `about: [title, text]` on `field()`, `switchControl()` or
`rangeControl()` (`.setting-head`, the label and its mark on one line).

`sm: true` on `input()` or `select()` is a small field in a row of controls (*Find* · *any of the words*): as wide as
its content, never wider than its place, so a long option cannot push a page sideways. A one-line field is as tall as a
button of its size (36 px, small 29 px), so a row of fields and buttons has one height: a field among small buttons is
`sm` too (the codebook editor's *Merge into…*). A field under its label (`field()`) is the standard size, as wide as
its form allows.

**States.** Focus: the edge and a 2 px ring turn teal. Disabled: a grey ground, muted words, the lighter edge, and the
reason in the help line. Error: `aria-invalid="true"` (a red edge) and a red line under it (`.field-error`).
**Make it:** the helper in the table's row; `field(label, control, { help })` puts the label above a control and the help
under it. **Lives in:** `components.css` § 4.8.

### 4.9 Judgement badges

**Means:** what the evidence says: an answer (*Supported*, *Partly supported*, *Mixed evidence*, *Contradicted*, *Only
uncertain evidence*, *No evidence found*, *Nothing matched*) or the grade of one excerpt (*Supports*, *Partly
supports*, *Contradicts*, *Not about this hypothesis*). **Use:** answers and grades only. **Not for:** facts, states of
work, settings, AI use.

**Looks:** a pill (the only pills in the app) in the judgement's soft colour, its words in the strong colour, 600, a
circle-family icon (`STATUS_ICON`). *Only uncertain evidence* is grey, so amber keeps one meaning. The large size for
the answer of a result page. Not counted: no fill, a dashed edge in its colour. *Not finished*, *Did not work* and
*Waiting for Claude Code* are states of work and are drawn as [work states](#421-progress-and-work-states).
A grade said in a dense place (the AI's judgement in a table of excerpts, the answers' counts, a filter of answers)
takes the judgement's icon and its words, grey: `judgementIcon(grade or status, size)`. **Make it:**
`statusBadge(status, { size, short, text })`, `gradeBadge(verdict, weak)`, `judgementIcon()`. **Lives in:**
`components.css` § 4.9.

### 4.10 Tags and counts

**Means:** a fact about an item: a code, a kind, *new*, who reviewed it, how certain, a document's AI setting.
**Use:** beside an item's name, in its row or its head's facts, for what is true of it now. **Looks:** a small grey rectangle (6 px corners, `--surface-3`, secondary words, .875rem, 400), an optional 12 px icon.
Kinds: a code (its code in 600, `codeChip()`); a count (tabular figures); **attention** (amber ground, amber words, the
triangle): a fact that needs you (*very short: is this the whole text?*, *the second model differs*). **A person mark** says who did something: the
person icon and *You* or a colleague's initials (the users icon and each, for several people), and a role when it
matters (*Owner*, *Co-owner*); the full names are its tooltip and its name. Initials are the first letters of the
first and the last word, so a particle never counts: *Anna de Vries* is *AV*, *Ludwig van Beethoven* *LB*
(`initials()`). Its first use is *Reviewed* beside an answer (`reviewedMark()`): *You*, and *You · partly* while only
part is reviewed. **Initials, or the name:** initials alone only where the row already names the person (a person row
in a list, a log entry in the drawer under its person's group). A mark that stands alone shows the name in place of
the initials: the first name (`name: "short"`) where the people in a project know each other (a shared item's *By
Anna*, a *Changed by Ben* line, a proposal's proposer), the full name (`name: "full"`) where two could share a first
name or someone new reads it (who owns a project). What they did (`prefix`) is then said on the mark too. **A sharing state** is a tag with its
icon: *Private* (the house), *Shared* (the users icon), *Withdrawn* (undo), `shareState()`. On the item's own page, for its maker, the two states are a [choice](#46-choices); the tag is for lists and for an item that is not yours. **A document not on this
computer** (a colleague's work names it): its title as plain serif words (there is nothing to open), the tag *not on this
computer* (`file-x`) and the small quiet button *Add its file*, `absentDocument(title, { onAdd })`. A tag that explains itself on hover or click is a tag
on a button (*at first: partly supported*, `strongerMark()`). **Mixed**, where people chose differently (a label, a
bibliography's link), is such a tag, grey, with the split icon and the word; its note says who chose what, a line each (*You:
main topic*, *Ben: not this code · via Carol's file*, *In this copy: …* for a voice without a name), then how it settles. A list
that holds some gets the filter *All · Mixed* with the count (`mixedFilter()`), and none when there is none. **An AI's draft** that nobody has used or rewritten yet
carries the tag *AI draft* with the sparkles icon (a code's drafted definition, a framework's drafted concept, a
group's drafted name on the concept map); it goes when the words are used or rewritten. **Not for:** judgements (badges), actions (buttons), AI
use (the AI mark), links. A tag is never pressed to do something.

**Counts.** A number always says what it counts: *3 documents*, *2 of 6 excerpts read*, a count tag beside a name
(*Mostly from* · a document · *4 passages*). A bare number is allowed only as a filter's count in a
[choice](#46-choices), in a table cell under a header that names the unit, and on a main button that counts what you
just typed (*Check 3*, under three lines). Never beside a sidebar entry.

**Make it:** `tag({ kind: "neutral" | "code" | "attention" | "count", icon }, …)`, `codeChip()`, `personMark(people,
{ role, note, name, prefix })`, `initials(name)`, `reviewedMark(people, partly)`, `severityTag(level)`, `shareState(state)`, `absentDocument(title, {
onAdd })`, `strongerMark()`; `noteTag(words, about, note, opts)` (any tag
with a note); `mixedChip(voices, opts)` and `mixedFilter(opts)` from `views/mixed.js`. **Lives in:**
`components.css` § 4.10.

### 4.11 Cards

**Means:** one thing, or one task, held together. **Use:** a group of settings, a set-up step, a job, a note, a
place's link on the Overview. **Not for:** a message (a [notice](#412-notices)), a box inside a card (`inset()`), content
that lies on the page (a result's evidence). **Looks:** the card's white, a 1 px edge, 10 px corners, 18 × 20 px
padding, flat. Its head: a Section title and at most a help mark and one action. **At most two levels of boxes:** a card
may hold one box (`--surface-2`, no edge: `inset()`), never a card: one of a list in a card (a label in a document's
*Codes* panel, a concept's link, a codebook's *Try it*) or one aside (a calibration, a comparison); a list of
items that open in place is rows divided by lines (a codebook's codes, in their group's card), never a box each. A box not in
force (a reading the AI proposed that nobody confirmed, a proposed link, a removed theme) is `inset({ tentative: true })`, with a
dashed edge; a card or an inset where a dragged item will land carries `data-drop="true"` and turns soft teal. A card that holds AI actions says its
AI line once, under them ([4.4](#44-the-ai-mark-and-the-ai-line)). Two variants: **the small card** (`sm: true`, 10 × 12 px padding, 8 px corners), one of many in a list
(a note); **the card that folds** (`as: "details"`, its first child the `<summary>`): its summary is the title line in
600 with the fold's chevron (*Codebook settings*, *3 removed codes*). A card that is one of a column of settings
(Settings › Technical) puts its `h2` in the summary, so the title stays a heading, and after it, at the line's right, a
quiet line of its current value (*Seed 42*, *The recommended models*): folded, the column reads as a list of what is
set; the card a link names opens, and the ones a person opened stay open for the session. Where a page's content lies on the page (a result's
evidence, whose excerpt cards are the cards), it is not put in a card. A page's link card (the Overview's) is a page's
own piece built on the same look: the whole card is its link, the edge teal when pointed at. **Make it:** `card({ as,
title, titleId, level, help, action, sm, class }, …body)`: `title`, `help` and `action` make the head (`.card-head`),
which a page never spells; `titleId` gives the title an id and names the card by it; `level: "h3"` for a card inside a
section. A job's card is `card({ title, action: stopButton })`. **Lives in:** `components.css` § 4.11.

### 4.12 Notices

**Means:** something to know before going on; it stays while it is true. **Use:** above what it concerns, at most one
per card. **Not for:** a fact about one item (a [tag](#410-tags-and-counts)), what just happened and need not stay (a
[toast](#415-toasts)), a decision to make now (a [dialog](#416-dialogs)), help (a [help note](#418-help-notes-and-defined-terms)).

| Kind | `notice({ kind })` | Looks | Use |
| --- | --- | --- | --- |
| Info | `"info"` | A grey box, the info icon | A fact to keep in mind; a step on another page |
| Done | `"done"` | The same, with a tick | A state the page is about that stays true: *Ollama is installed and running* |
| Attention | `"attention"` | Amber ground and edge, the triangle | Needs you before you go on |
| Error | `"error"` | Red ground and edge, the alert circle | Did not work |

A message about what just happened on this page that stays in view (*Done in 2.0 s*, *Moved here, into the evidence*,
*Showing the 4 hypotheses of one set*) is a notice too, done or info: a page never draws a message box of its own.
None is green: green is *supported*; none is teal: teal is *here*. A notice may hold one action (a small button) or one
link (a next-step link to the page where the work is done) after its words. Another icon may replace the kind's own
(the cloud, the inbox, the pause) when it says more. A list of problems (one per colleague, or one per kind) is notices
one under the other, each with its own plain message: `noticeList([{ kind, person, text, action, live }])`; the list
stands in its place, so none of its rows is an alert unless its `live` says so.

**The two AI panels** of 0.19.4 (the Claude Code panel and its local twin, with the notice kind *Local*) became one, the
[AI run panel](#421-progress-and-work-states) (0.19.13): it is a component of its own, not a notice, so the rule
"one action or one link" stays whole here.

**Heard:** each notice is read once, and only what comes of an action interrupts.

| A notice that… | `live` | Read |
| --- | --- | --- |
| is drawn with its page | none | with the page; an error is still an alert (opening the page failed), unless `live: false` says it only stands there (a sample on `#/design`) |
| comes of what you just did, into a container that is already a live region (`aria-live`) | none (an error: `live: false`) | once, by the container |
| comes of what you just did, anywhere else | `live: "status"` (an error needs none: it is an alert) | once, as it appears |

**Make it:**
`notice({ kind, icon, live }, …children)`, `noticeList(items)`; `addDocumentsFirst(what)` is the notice of a project with no
documents. **Lives in:** `components.css` § 4.12.

### 4.13 Empty states

**Means:** nothing here yet, and the one step that fills it. **Use:** a page or a list with nothing in it yet (no
documents, no answers, no notes, no words typed). **Not for:** something that went wrong (an error notice), work still
under way (a [work state](#421-progress-and-work-states)). **Looks:** a dashed frame, a 28 px icon, a title, one or
two sentences, then the step: one main button when the work is done here, or one next-step link when it is done on
another page (*Check a hypothesis*). **Make it:** `emptyState(icon, title, text, step)`. **Lives in:**
`components.css` § 4.13.

### 4.14 Page heads

**Means:** where you are and what the page is for. **Use:** the top of every page, once. **Not for:** a section inside
the page (a card's head, an `h2`), a way to another page at its right (a link in the line under the title). **Looks:**
the eyebrow (the section and the AI mark, small, muted),
the Title, one line under it (at most 46em), then the view tabs. At the right, only actions, never a link: the page's
main action (at most one, often none), and on a page that is one thing (a codebook) its few lesser actions as small
buttons, the rest in a *More* [menu](#417-menus); downloads as small quiet buttons (*Download all:* · *Excel (.xlsx)* ·
*CSV*). A way to another page is a link in the line under the title (*Add more on the Documents page*, *Check a
hypothesis about this theme*). A page that is one item (a result, a document, a concept, a theme, a codebook) has a
back link in place of the eyebrow, its name as the title (in the Display serif when it is the research's own words) and
its facts in a quiet line under it, "·" between them (*Theme 3 · 42 passages from 5 documents · Named by the AI*).
**One item's actions stand on the back link's line**, at its right, so the title and its lines have the head's whole
width: a title that is the research's own words is often long, and a column of buttons beside it would break it a
line early. The back link stands on the line of the actions' words (of their last row, when they need two).
When the head is narrower than its two columns (700 px of its own width: the drawer open, a phone), the title and its
lines come first and the actions follow as one row from the left; an AI action's line is the head's last line, under
them. **Make it:** `pageHead(title, { eyebrow: featureEyebrow(key) | back: { href, text }, display, facts, sub, meta,
actions, ai })`; a page never spells `.page-head` or its parts. **Lives in:** `components.css` § 4.14.

### 4.15 Toasts

**Means:** something just happened: saved, copied, could not be done. **Use:** the outcome of an action that needs
nothing more (*Saved*, *Copied*, *Undone*), with *Undo* where it can be undone; an error that has no place on the page
(`showError()`). **Looks:** bottom right, the card's white, the
large shadow, an icon in its meaning's colour (a teal tick for done, the triangle, the red alert circle), a close icon
button; at most one link or one small button. An error toast stays 15 s and keeps the technical message behind
*Technical details*. The note in the corner after an update is a quieter toast that waits to be closed: what is new
says only the version and its title and subtitle, with *Read what's new* (a small quiet button) that opens the points
in a dialog (`showWhatsNew()`, with a link to every change on GitHub); reading it or closing it marks it read, so it
comes once, and Settings has it always (*What's new* beside the version, and in *Technical › Updates*; Find goes
there). An update on Windows that did not finish says what happened and what to do, in full. **Not for:**
anything to act on later (a notice) or not to miss (a dialog). **Make it:** `toast(message, kind, { action, button,
detail })`, `showError(e)`. **Lives in:** `components.css` § 4.15.

### 4.16 Dialogs

**Means:** decide this now, before anything else. **Use:** confirming a removal, a short form, a choice that needs a
moment. **Not for:** a message (a notice), a choice that can be made in place (a choice or a menu), a long task (a
page). **Looks:** the native `<dialog>`, 14 px corners, the large shadow, a dimmed page; the title and a close icon
button, the body, the actions at the bottom right: *Cancel* quiet, then the main button (the confirm kind when it
removes). Escape and a click outside close it, except while its work runs (`lock`). **Make it:** `dialog({ title, body,
actions, danger, lock })`, `confirmDialog({ title, message, confirmText, typeToConfirm })`. **Lives in:**
`components.css` § 4.16.

### 4.17 Menus

**Means:** more actions for one thing, or a list to pick from (the projects). **Use:** an item's lesser actions when
there are more than two, a lasting one among them (*Remove…*); the project switch. **Not for:** the main action (a
button in view), running work (the [status area](#52-the-status-area-and-the-last-row)), a value shown in place (a
choice). **Looks:** a floating box under its button
(the card's white, an edge, 8 px corners, the large shadow); rows of a 14 px icon and a verb; the current row soft teal;
a dangerous row in red, last, after a line; a row may say a quiet fact after its words (the project's *6 documents · 3
answers*) or go somewhere (*Manage projects*). Its button is a small quiet button: *More* with the more icon, or the
current value and a chevron (the project switch, whose look is [5.1](#51-the-sidebar)'s). In a list where every row
has one (the research log's entries), it is the more icon alone, a small [icon button](#42-icon-buttons) whose name and
tooltip say *More*, so the list is not a column of buttons (`iconOnly: true`). Escape, a choice or a click
outside closes it. Where a frame would cut the open box (a table that scrolls, its last row), the box floats over the
page instead: its end under the button's end, or its start under the button's start when that keeps it over the frame;
a scroll of the page or a resize closes it, a scroll of its own list does not. Where the box fits inside every frame
around it (the project switch, a menu in the drawer), it hangs from its button. **Make it:** `menu({ items: [{ text, icon, onClick, href, meta, danger, current }, "sep"], text,
trigger, iconOnly, listClass })`; `trigger` gives the summary's own content. **Lives in:** `components.css` § 4.17.

**No popover panels for running work.** Work shows in the fixed [status area](#52-the-status-area-and-the-last-row);
the queue's controls live in Settings (*Work waiting for Claude Code*). Popovers hold explanations and short menus only.

### 4.18 Help notes and defined terms

**Means:** "more about this" (a help mark) and "this word has a definition" (a defined term). **Use:** a term or a
control whose meaning needs a sentence (*strictness*, *Certainty*). **Not for:** what everyone must read (the line
under a title, a field's help), a step to take (a notice or a link). **Looks:** the help mark
is a 24 px icon button with the (?) (muted, teal when pointed at); a defined term has a dotted underline and the help
cursor. Both open the same note on hover, focus or click: a small card under the trigger (8 px corners, a strong edge,
`--shadow`, at most 34em). **Make it:** `helpMark(label, text)`; `popNote(trigger, text)` on an
`h("button", { class: "defined" }, word)`. **Lives in:** `components.css` § 4.18.

### 4.19 The drawer

**Means:** your own working space beside any page: the research log. **Use:** what you keep beside every page, one
section per part. **Not for:** a page's own content or settings (a page), a place of its own (the team is the sidebar's
[Team](#51-the-sidebar) place), running work (the status area), a message (a notice). **Looks:** a
panel on the right, `--drawer-w` wide, the card's white, an edge on its left. From 1,000 px wide (at any zoom) it is a
column of its own, flush right, and the page keeps its margin beside it; from 861 to 999 px it lies over the page's
right side with the large shadow; under 861 px it rises from the bottom as a sheet, 72 % of the window high. Head: an
icon and the title (or the tabs, when there are two or more), at most one control (a [choice](#46-choices): the log's
*This page* | *All*), the close icon button. With tabs, a control that serves one tab only is that tab's own and sits in
its panel, so the head holds the tabs on one line. Body: sections divided by a line, each drawn by its content's own
components (the write box, the note line, the entries); the last one scrolls. Foot: one link to the whole view (*The
whole research log*). **Its button** is a small standard button with the *opens* state, *Write in the log* (what it
is for: the sidebar's *Research log* is the one thing of that name), always at the top right of
every page (in the top bar under 861 px, its words then its name only), on a band of the page's own ground across the
top of the page column, so what scrolls goes under the band, never under the button alone; open, the body carries
`data-drawer="open"`. **On the Research log page** (`#/log`), which has the write box and every entry, the drawer and its
button hide; the remembered open state comes back on the next page.

**The research log in it is the Research log page's own write box and entries** (`.log-new`, `.log-entries`): one
entry looks the same on the page and in the drawer.

**Adding a section or a tab.** A section is one more element in `sections` (or in the drawer's own
`.setSections([…])` when it redraws). A second view would be a `tabs` list: `drawer({ tabs: [{ key, label, icon }, …],
current, onTab })`; the head then shows the tabs in the view tabs' look, and `onTab(key)` draws that tab's sections with
`.setSections([…])`. Nothing else changes: the button, the widths and the open state are the drawer's. (0.18's *Team*
tab was one; it became the Team page, reached by the team line under the project's name, because nobody found it
behind the Research log button.)

**Make it:** `drawer({ id, title, icon, tabs, current, onTab, control, sections, foot, onClose })`,
`drawerButton({ id, controls, label, icon, onClick })`, `setDrawerOpen(open, button)`; `views/logdrawer.js` is its
content. **Lives in:** `components.css` § 4.19.

### 4.20 Tables, lists and dense places

**Means:** many items of one kind, read and compared row by row. **Use:** documents, answers, codes, notes, log
entries, excerpts in a table. **Not for:** one item's facts (a page head's facts line), boxes in a grid (cards), amounts
per document and code (the [heat grid](#425-the-heat-grid)). **Looks:** a table in its frame (`.table-wrap`: the card's white, an edge, 10 px corners); the header row small, muted,
600; rows divided by lines; numbers right-aligned in tabular figures; when its frame is narrower than 900 px (a small window, or the
drawer open beside the page) the rows of `.table-responsive` stack with their labels (`data-label`), and a short fact (`td.num`, `td.fact`: a
type, a date, a short state) flows on one line with the others; no column hides
behind a sideways scroll. A table's name column keeps room for two lines of its names (a `min-width` in em on its cell,
in the page's block); a file name under a name breaks after `_` or `-`, never before its extension, so it never
squeezes the name. A table of a few short columns (Settings › Technical's model per task) is `.table-responsive-sm`:
it keeps its columns down to 600 px of its frame and stacks only under that. A long word a person typed (a name, a group) breaks in its cell (`overflow-wrap: anywhere`) rather
than widen the table. A grid whose first column stays while it scrolls (the [heat grid](#425-the-heat-grid)) is
the one thing that scrolls sideways, and it says so (4.25). A table inside a document's own text (the reading view)
wraps its words to the reading column; only a cell that is a figure stays on one line. A list of many things that each carry
several facts and settings (the Documents page) is no table at all: an item is one line (its tick, its title, the
marks of what is true of it now and of what needs a look, an arrow), and the arrow or a click on the line opens a panel
under it that names each fact and holds its controls (`.doc-item`, `.doc-detail`), so a fact never needs a column
header to be understood. A title is one line ending in "…" (whole when open), and the marks keep to at most half the
line; on a closed line they are icons (what needs you keeps its amber tag look, without words), each named in its
tooltip and to a screen reader, and the open panel says each in words. Such a list may be grouped by a choice above it (the
Documents page: *AI setting*, *Role*, *Needs a look*, *None*) and sorted (*Title*, *Newest*), beside a box that
filters it by words; a line under them names each group with its count ("Claude: 266 documents"), each a jump to the
group. A group's head stays under the page's top band while its items scroll and holds one short line: a chevron and
its name (which fold the group, remembered per project), a count tag, and *Select these N* (*Clear these N* once
all are ticked); what the group means is one sentence under the head, which scrolls. An empty group the grouping
always has says *None.*. What the grouping says is not repeated on the line: who may read it shows as an icon beside
the tick, only for what is kept from Claude, only when the list is grouped by something else. On a phone a title may
take two lines. A change that moves an item to another group keeps the page where it was, opens that group, and the
item glows where it lands. The bar that changes the ticked items sticks to the window's foot, says how many ticked
items the filter or a fold hides, and its change can be undone. Lists of entries (the research log, notes, answers) keep the same rhythm.

**Dense places** (the answers, excerpt cards, the codebook editor, the reading view, tables) keep their actions
recognisable this way:

1. The item's name is its [title link](#43-links); no *Open*.
2. Row actions are small quiet buttons at the row's end, in the same place on every row; more than two go into a menu.
   A lasting one (*Remove…*) is never a red button repeated on every row: it is a danger row of the row's menu, or
   (a list whose lines open, as Documents) a quiet button at the foot of the open panel, and its dialog asks first.
3. The one action that matters most in a row (*Agree*) is small standard in the first place.
4. A panel opens under the row that opened it, by a toggle; the row does not move.
5. The smallest control is 24 × 24 px (the small icon button), 32 px on a touch screen.
6. Running and waiting items sit at the top of a list of answers, with their work state instead of a badge.
7. An AI action in a row keeps its mark beside it; the card says its AI line once, under its AI actions.

**A place's own controls.** A few pieces of a dense place are pressed but are not buttons: the thing itself is the
control, so it keeps the place's look and says its state in an attribute. They are named here, and nothing else may
look like them:

| Control | Where | What it is |
| --- | --- | --- |
| `.cb-code-sum` | The codebook editor | A code's row; pressed, it opens the code under it (`aria-expanded`), and the open code's row lies on the soft teal ground |
| `.dv-code-head`, `.dv-term-btn`, `.dv-chain-btn` | A document's side panels | A code's row, a key term, a chain of references; pressed, it shows its places (`aria-expanded`, `aria-pressed`) |
| `.dv-node`, `.ct-node`, `.dv-pbox` | Concordance lines, a page's picture | The words found, a block on the page; pressed, they go to that place |
| `.picker-item` | The code picker | A row of a list to pick from (`role="option"`, `aria-selected`) |
| `.heat-btn`, `.hl-swatch` | The heat grid, a highlight's colour | The cell, the colour |

**Lists of rows** (in the drawer and on pages): who (a person mark), the item's name as its title link, under it at most
one quiet second line (a colleague's ENLENS version; it becomes an attention tag only when it needs you), when, and one
or two small actions at the row's end; grouped under a small heading by person or by day, which may carry the
group's one action at its end (*Mark as seen*). The rows of a group share their columns, so every name starts at one
place whatever the person marks say; in a narrow list (the drawer) the actions go under the name. A research item's
name (a document, a hypothesis, a concept, a theme) is in the serif (`serif: true`); a person's name and a sentence
about what happened (*Anna judged 3 excerpts…*) stay sans. A list of proposed changes holds small cards instead of rows
(`proposalCard()`, [5.5](#55-the-pieces-of-working-together)). The research log's entries
are such rows: in an entry ENLENS wrote, the item's quoted name is its title link (*Checked the hypothesis “Working from
home…”*), not the whole sentence; where the words do not quote it, and under your own entry (your words, in serif), the
item is named after *About:*. On the Research log page one entry is one row, in a readable column (at most 52em): the
time in a narrow column of its own, the group's icon, the words, a reason as the indented *Why:* line under them, a
quiet line of facts (a colleague's person mark, the sharing state of an entry you wrote as its tag, *edited …*), and at
the row's end one *More* menu, the more icon alone, with what can be done to it (*Say why* or *Change why*, *Edit*,
*Share* or *Unshare*, *Compare with before*, and last, after a line, *Remove…*); no button stands under an entry
(`.log-by-time`). In the drawer's narrow column the time
joins the quiet line, and the actions stay on the page. Entries you wrote and entries a colleague wrote are two groups
of the log's *Show* list (*Your own entries*, *Your colleagues' entries*), never one.

**Make it:** `h("div", { class: "table-wrap" }, h("table", { class: "table table-responsive" }, …))` (or
`table-responsive-sm`);
`listGroup(heading | { text, action }, …listRow({ person, title, href, time, sub, warn, serif, actions }))`; `drawInSteps()` for a long list.
**Lives in:** `components.css` § 4.20.

### 4.21 Progress and work states

**Means:** work under way, waiting or stopped, and how far it has got. **Use:** every job, check, download and sync,
in its card, a list and the status area. **Not for:** a judgement of the evidence (a badge), a fact about an item (a
tag).

| State | Looks | Words |
| --- | --- | --- |
| Running | the pulsing teal dot, a time in tabular figures | *Checking · 41 s* |
| Waiting its turn | a clock, grey | *Waiting its turn* |
| Queued | a clock, grey, and a small quiet *Cancel* after it | *Queued: starts when Read the documents has finished* |
| Not running (nothing answers it) | a pause mark, amber | *Not running*, *Not finished*, *Offline* |
| Paused by you | a pause mark, grey: you chose it, nothing is wrong | *Paused: nothing is synced until you go on* |
| Settled, not done | a dash, grey | *Declined: …*, *Taken back* |
| Needs you | the triangle, amber | *The shared folder cannot be reached* |
| Done | a tick | *Done*, *Synced 3 minutes ago* |
| Did not work | the alert circle, red | *Did not work* |
| A button at work | its loader turns, its words stay ([4.1](#41-buttons)) | the verb stays |
| A job's *Stop* | a small quiet button with the stop icon, after the job's time; never red, as nothing is removed (what is done is kept) | *Stop*; *Stop Claude Code* where the job beside it has its own |
| A long step-by-step job of the AI | the AI run panel, full: its head, its steps, the two sides under the step they work on | step names |
| A short AI job | the AI run panel, compact: one line (what runs, its time, *Stop*) and the two sides under it, in the card that started it | *The AI names the themes: …* |
| Work that is not the AI's | a bar and its words (`simpleProgress()`): adding documents, search by meaning, the glossary | *Copying 3 of 17* |
| Loading a part of a page | the turning loader and a sentence | *Loading the works…* |

A work state is words and an icon, never a pill. The running dot stands still under reduced motion.

**The AI run panel** (0.19.13): every place where AI runs, at three sizes, one family. **Left is this computer, right
is Claude**, always. An engine with no work in this job is not shown at all (0.20.3: the dashed *empty seat* it had
from 0.19.13 read as if both engines were at work): the other side takes the whole width. One **split bar** runs along the very top edge (3 px, as in the sidebar; laid over the frame): with both engines its halves are the two halves of the whole width, its left half this
computer's progress, its right half Claude's (an empty track: waits for you; teal: at work, as far as it has got, or
sliding when there is no count; amber: needs you; grey: done; no track: not in this job); with one engine, its half is the whole bar. **At Stop** the panel goes: a job that was stopped keeps no panel (head, steps, both sides and the bar, at every size), and the page says so once, in its own words or one quiet toast (*Stopped.*). Done and did-not-work jobs keep theirs.
Told apart redundantly: the
side, the tile (the house on solid ink; the cloud on a hollow tile, at the outer edges), the ground (the page's own;
grey), the half of the bar, the side's name (*On this computer* / *To Claude*): any one of them is enough.

| Size | What it is |
| --- | --- |
| Full (`aiRun({ size: "full" })`, `ProgressPanel`) | the head (its state's icon, the message, the time, *Stop*), the steps, the two sides directly under the step they work on (the first not done), the steps still to come under them, a muted foot. A single engine's side takes the whole width; the other engine is not shown |
| Compact (`aiRun({ size: "compact" })`, `MiniJob`, `jobCard({ ai: true })`, `queueNotice()`, `localPanel()`, `memoryRefused()`) | one line (what runs, its time, *Stop*) and the two sides alone, in the card under what started them. In a narrow card both sides stack, this computer first; the bar's halves stay side by side |
| Row | the sidebar's work box ([5.2](#52-the-status-area-and-the-last-row)): the split bar along its top (3 px), the house at its left end, the cloud at its right end |

**A side** says its state once, in its head, with an icon and words: *Waits for you* (a clock), *At work* (the running
dot), *Paused* (the pause), *Needs you* (the triangle, amber; the side's ground amber too), *Done* (a tick), *Not yet*,
*Stopped*. Under it, in this order, each line only when it has something to say: what waits or works (*5 excerpts wait
for qwen3.5:9b*; *qwen3.5:9b is thinking it over* with *Stop qwen3.5:9b*; *Claude Code is working on it* with *Stop
Claude Code*), how far (*2 of 5 excerpts done · 1 min 12 s*), while a model reads its latest words on one line and its
figures as one muted line in the smallest size with a 10 px graph of the last 30 s (`.ar-fine`; *Nothing new for 24 s;
it may still be working.* when it goes quiet; neither is read out), this computer's memory against what is free (a
small bar; amber with the triangle when short), the engine start with its mark and hint (*Start it anyway*, quiet,
asks first; *Judge it myself*, the main button, first, where the person may judge instead), Claude's choices in one
fold whose summary names them (*Balanced thought · 2 helpers at a time · or type it by hand*: Thought, Helpers, By
hand, Last run), the model's row, the side's AI line (the cloud line with *See what is sent*; the house line). In a
compact side the choices, the model's row and the AI line sit in the fold (*Options and what is sent*, *The model*).

**Two parts, two starts.** A job with work for both engines has both sides open, each with its own Start; nothing
starts the model on this computer by itself (job.local's gate waits for its Start: one Start covers the job, *Stop
qwen3.5:9b* puts it back), and the two run side by side once started, in either order. **Nothing loads before a
click** (0.19.15): not when ENLENS opens (the icon no longer starts Ollama), not when a page is drawn; Ollama starts at
the first request of a model a person started. A Stop lets go of the model's memory at once (the job's *Stop*: every
local model it asked; *Stop qwen3.5:9b*: once the item in hand is put down).

**Motion.** Only the head moves: a slow breath (5 s) while it waits for you, a teal flow once in 15 s while something
works; the engine start's nudge takes the same breath. Each starts from the clock (`inStep()`, `--ar-sync`), so the
0.5 s redraw of a page never restarts it and two panels breathe together. `transform` and `opacity` only, no script
loop; all still under reduced motion (the bar does not slide, the nudge keeps a still ring).

**Heard.** Each side is a group named by its side; the panel has one polite live region (its message, at most every
4 s, a state change at once); the bar, the graph and the latest words are hidden from a screen reader; the reading
order is this computer, then Claude (the order seen). A poll writes in place: a side is drawn again only when its
state changes, so no button is replaced under the pointer.

**Make it:** `workState(state, words, seconds)`, `stopButton({ text, onClick })`, `spinner(label)`; the AI run panel
`aiRun({ size, title, steps, noun, engines, onStop, label })` (`views/progress.js`; `.update(job)`), its pieces
`aiSide({ where, … })`, `aiSides(local, cloud, { compact })`, `aiSeat(where)`, `aiStart({ where, model, onClick })`,
`aiButton()`, `inStep(el)` (`lib.js`). **Lives in:** `components.css` § 4.21.

### 4.22 Folds

**Means:** more here, folded away (*More options*, *What happens when you check*, *Technical details*). **Use:** options, explanations and technical
details most people skip; a list's older part (*Seen before*). **Looks:** a line
in secondary text with a chevron before it that turns when open; the small kind (`sm: true`, small type) in dense places:
a card's foot, a list's tail, a toast, a notice. **Not for:** a step the researcher needs (it would be missed), or a
panel tied to one item in a dense row (a toggle button). A whole card that folds to its title line is [the card that
folds](#411-cards). **Make it:** `fold({ open, sm, class }, summary, …body)`. **Lives in:** `components.css` § 4.22.

### 4.23 Quotes and highlights

**Means:** marks in the documents' own words: the quote, your highlights, words found, the places that name one thing.
**Use:** in passages, excerpts and the reading view. **Not for:** the interface's own words, a fact or a state (a tag).
Their meanings and looks never swap:

| Mark | Means | Looks |
| --- | --- | --- |
| `mark.quote` | The exact quote the AI found | Yellow with a 2 px line under it. **In an excerpt card** it takes its grade's tint and its line the grade's colour (`--quote-*`), so the badge and the quote say the same; still a ground with a line |
| `mark.hl.hl-*` | Your own highlight, in the colour you chose | Its colour as a ground only, no line; a highlight with a note has a small ✎ after it |
| `mark.dv-hit`, `mark.dv-code-mark`, `mark.found`, the concordance's hit | Words the program found by matching: your search words, a code's words, the words that name a work (the Bibliography) | Soft teal, no line; the current one ringed in the focus colour |
| `mark.dv-ref` | The places that name the same thing (*it*, *the plant*) | A plain grey ground; the named mention in 600 |

A sentence you picked as the quote and have not saved yet keeps the quote's look with a dashed outline
(`.passage-pending mark.quote`); the message about it is an info [notice](#412-notices) with the highlighter icon, never a
yellow box. **Make it:** `passageNode(text, start, end)` marks the quote; `foundWords(text)` marks words found by
matching outside the reading view; the reading view (`views/doc-page.js`) draws highlights and hits. **Lives in:**
`components.css` § 4.23.

### 4.24 Concordance lines

**Means:** every place some words occur, one line each, the words centred. **Use:** Search, a concept's lines, a
document's Search panel. **Not for:** passages read as wholes (excerpt cards), counts per document (the heat grid).
**Looks:** a table in a frame; the words before and after in grey serif, cut with "…"; the words found in
600 on soft teal (other words searched for in a lighter tint), a long hit cut with "…" after 22 em (12 em in a
document's Search panel, where the place, too, is cut after 11 em) so the line never outgrows its frame; the line's document as the title column (`kw-where kw-where-title`: its title link, two lines at most, and where in it
under the title, small, `.kw-place`), never a one-line column that grows and squeezes the words around the hit;
at its end the line's way on, *Check this*, a link to Hypotheses with the line written in (it checks nothing yet).
**Make it:** no helper: the page builds `h("div", { class: "kwic-wrap" }, h("table", { class: "kwic" }, …))`, one row per
place, as `views/search.js` does. **Lives in:** `components.css` § 4.24.

### 4.25 The heat grid

**Means:** how much each document addresses each code (Codes by document), theme (Themes) or hypothesis (the Evidence
map). **Use:** those three pages. **Not for:** a single count (a count tag), a list of passages (concordance lines).
**Looks:** a grid in a frame whose first column (the row's name, a title link) stays while it scrolls sideways; a
cell is shaded in the teal by its level (`heat-l1` … `heat-l4`, on a log scale) and is a button when it has passages; an
evidence-map cell holds the judgements as small symbols in their own colours; a non-scientific document's cell, read
and not counted, has its symbol with no fill and a dashed edge (`.m-nonsci`, as a judgement that does not count), and
the legend says so. The long side runs down the page: the
documents are the rows wherever the columns would be few (Codes by document, Themes' documents by theme); only the
Evidence map, where both sides can be long, has documents as columns. A grid wider than its frame never hides columns
silently: a bar above it says which show ("Documents 1–6 of 23"), with arrows that move it a frame at a time, the
frame's right edge shades while there is more that way, and **Full screen** lays the grid over the whole window
(`.grid-full`), where it scrolls every way like a spreadsheet, its header row and first column held in place; Escape,
*Exit full screen* or following a link from it closes it. A grid that fits shows no bar. A column of codes is headed
by the code as it is written, and how depends on what the grid's codes are. Short marks ("3.4", "SDG 12") stand
upright in the mono over narrow columns. Names (a codebook of your own, up to 40 characters: a grid with a code longer
than ten characters) are set in the interface's face: wrapped, a column each, while the grid fits its frame that way;
and once it would not, at a slant over columns as narrow as a mark's, on two lines at most, so that most of thirty
codes show at once where a name per column showed four. Never a name on one line with the column as wide as it, and
never a name cut short to fit: hovering a head says the whole code and its description, and the head of the column
under the pointer or the focus darkens, so a slanted name is found from a cell far below it. A list that sets codes
in a column of its own asks the same question (`codesAreNames()`): the Codes profile's ranked codes set a mark in the
mono and a name in the interface's face, wrapped in a column the rows share, never run over the description beside
it. **Make it:** the cells
with `heatCell(n, max, label, prefix, onClick)`, a column of codes with `heatHead(text, { title, spoken })`, the grid
in its frame with `heatGrid(table, { label, unit })` (never a `.map-wrap` by hand; it chooses how the heads are set).
**Lives in:** `components.css` § 4.25.

### 4.26 Excerpt cards

**Means:** one excerpt the AI read for a hypothesis (the result page). **Use:** the result page's evidence only.
**Not for:** a passage shown anywhere else (concordance lines, the reading view, a note). **Looks:** a card (8 px corners): its grade
badge and facts at the top, the document and the place in small text, the passage in serif grey with the AI's quote in
its grade's tint and line, *more…* at its end (a link in the UI face that shows the whole excerpt and the ways into the
document, then reads *less*); then the row of actions: *Agree* (small standard) first, then small quiet buttons, the
toggles *Judge differently…* and *Details* last (their panels open under the row, which never moves). A
judgement that does not count shows its badge without fill and with a dashed edge, then *Not counted*. A reviewed card sits
back (no fill: the page's ground shows through its solid edge), and says who judged it with the person icon, so the ones
still to review stand out. The other judgements, in *Judge differently…*, are a [choice](#46-choices) (filter form). **After a judgement** the toast carries *Undo* for a few seconds; the card keeps *Take back* in its row (back to the AI's judgement); when you changed your own earlier judgement, the one-line info notice at its top that says where it moved and why also offers *Back to “…”* (that judgement), unless the row already offers it in one press (*Not about this*, on an excerpt the AI read): no two buttons on a card go to the same place, and each is named by where it goes (`noteWayBack()` in `views/result.js` decides). The keyboard's focus goes to the note's button when there is one, else to the row's first button. The place it left is a one-line info notice with the arrow icon, like the card's own, that says where it went, with *Show it* and no other action. When your judgement moves a card, the screen stays at that place, so the next card to review comes up under the notice and you never scroll back down to it; the focus then goes to its *Show it*. A card the AI read again moves with the screen. **Make it:** drawn by `views/result.js`; no helper, as one page draws it.
**Lives in:** `components.css` § 4.26.

### 4.27 Comparisons

**Means:** two versions of one thing side by side (yours and a colleague's; before and after), to choose between.
**Use:** a conflict between your version and a colleague's; an earlier version against today's. **Looks:** two columns of the same width, each a grey box headed by who and when (a person mark and a time), the
content in its own face; the actions under both: *Keep mine*, *Keep theirs* (small standard buttons), *Keep both*
(small quiet). Under 861 px one above the other. **Not for:** a list of what changed in one version (a table, as on
*Earlier versions*). **Make it:** `compare({ left: { title, meta, body }, right: { … }, actions })`. **Lives in:**
`components.css` § 4.27.

### 4.28 Guided steps

**Means:** a task done in a fixed order, one step at a time, and where you are in it. **Use:** a set-up a person does
once, partly outside the app, and must not lose their place in: a storage space for the team (an account at the
service, a key made there, the key pasted here), a cloud provider's API key, an agent on the person's own plan (install,
sign in, add ENLENS). Every set-up of something outside ENLENS uses one dialog for it, `outsideSetup()` in
`views/outside-setup.js` (providers stage 2). **Not for:** a form whose fields can be filled in any order (fields
under one another), a list of facts or of ways to choose from (a list, [option cards](#47-option-cards)), work the app
does by itself (a [work state](#421-progress-and-work-states) and its list of steps under way), the first-run pages' three stages, which are pages of
their own. **Looks:** a numbered circle per step on a thin rail down the left. The step in hand has the teal circle
and a title in 600, and is open: what to do, in one or two short sentences, with its fields; what cannot be undone
later is an attention [notice](#412-notices), not a sentence among the others. A step done has a tick in a grey
circle and its title in secondary text; a step to come its number and its title, muted: the whole way is in view from
the start. Under an open step, one small button goes on, in the words of what the person has just done (*I have an
account*, *I see the key*; *Next step* when there is nothing better), and from the second step a small quiet *Back*.
The last step that asks for something has no button of its own: the dialog's or card's main button ends the task and
waits until that step is open. While it waits its tooltip says so. In a dialog, Escape or a click beside it asks first once the task is begun
(`dialog({ onDismiss })`), and the step in hand may be remembered for the window, never what was typed. A step may follow it for what is left to do afterwards, shown once the task is done,
with no buttons. **Keys and words:** moving on puts the focus in the opened step's first field (or on its title); each
title says its place to a screen reader (*Step 2 of 3*, *done*), and the step in hand is `aria-current="step"`.
**Make it:** `guidedSteps({ label, steps: [{ title, body, next, back }], current, onStep })` (`next: false`, `back: false`: a
step without that button); `.go(i)` opens a step from code, `.at()` says which is open. **Lives in:**
`components.css` § 4.28.

---

## 5 The navigation's pieces

The map of places (nine: the Overview, then Project, Explore and Check, and what each holds) is the navigation's own decision; these are the pieces it is built from.
Each is one of a kind, so its use is its place: an entry here says what it **Means**, how it **Looks** (a table may
stand for both), where it **Lives in**, and **Make it** where it has a helper.

### 5.1 The sidebar

| Piece | Means | Looks |
| --- | --- | --- |
| Brand | Home | The logo and *ENLENS* |
| Project switch | Which project | A field-like box as wide as the sidebar (as Find is), with *Project* and its name (two lines at most, then "…") and a chevron; a [menu](#417-menus) of projects as wide as the box |
| Find button | Find a page, view or setting | [5.3](#53-find) |
| Entry | A place | An 18 px icon and the place's name, secondary text; hover a grey ground; **current**: soft teal ground, teal words in 600 |
| Team line | The Team page (`#/team`), and this project's team and its state | The project switch's second row, joined under its box (the box's lower corners square, the line's rounded), on the quieter ground (`--surface-2`), in small text: a 15 px users icon and *Team*; a link to `#/team`, there whenever a project is open (current on `#/team…`: soft teal ground, teal border and words). In a project with a team its end says the state in fixed words, small and muted: *synced 15:44*, *syncing now…* with the running dot, *paused*, *round stopped*, the count tag *3 new* (what came in and what waits for your word); amber ground and border with the triangle in place of the users icon when the team needs you (*offline*, *round did not work*). In a project without a team it carries no state. `teamLine({ id })`, `.set({ kind, words, count })`; `views/team-line.js` follows the poller's window events |
| Group label | A section of places, and its AI use | Small capitals (`--fs-label`), the same word as the page eyebrows (*Project*, *Explore*, *Check*), and the AI mark in the same size where its places use the AI (*Project* has none); not a link |

**The places.** *Overview*, then **Project**: *Documents*, *Research log*; **Explore**: *Search*, *Codes*,
*Concepts*, *Themes*; **Check**: *Hypotheses*. Every place but the Overview is in a group.

**No counts beside entries, no AI marks on entries, no entries under an entry.** The team's state lives in the team
line under the project's name instead: its count is what is new on the Team page, in words. (0.19.7 made the Team an
entry of the Project group; 0.19.15 put it back under the project's name, where it read cleaner, as a link to the
same page.) When the window is short only
the list of places scrolls; the brand, the project, Find and the foot stay. **Lives in:** `components.css` § 5.1.

### 5.2 The status area and the last row

**Means:** which AI works for you and where text goes, or the work it is doing now. **The status area has one fixed size** (66 px; 58 px in a window under 760 px high): normally the AI line's card;
while work runs or waits, the work box in exactly that space. The one exception: the AI run panel's row with a button
(*Start*, *Open*, *Cancel*) has no room for its words and the button between its two tiles, so the button goes under
the words and the area grows a line; a state word is never cut. Never a popover.

| State | Looks |
| --- | --- |
| The AI line | the cloud or the house, the AI's name (*Claude, on your plan*), what leaves the computer; on hover or focus a card of details opens upwards (the account, the model, where to change it) |
| Set-up not finished, no AI model yet, Demo mode | the same card in the attention look: the triangle, amber |
| Work running | a teal edge; the running dot, what runs, the time; under it how many more. The AI's work is the [AI run panel](#421-progress-and-work-states)'s row: the split bar along its top, the house on its ink tile at the left end when the model on this computer works (the tooltip names the model), the cloud on its hollow tile at the right end when passages go to Claude (a grey box when only Claude works), both in one job; other work says where it runs in words (*This computer*, *Crossref*) |
| Work not running or waiting | amber: a pause mark, *Not running*, *N tasks waiting* (for whom: its tooltip and its tile); one action, *Start* (a small main button) for the engine its row shows; when both engines of one job wait, *Open* (two starts do not fit the row: the job's page has both). The engine with no work in it is not shown (0.20.3) |

The box's words are the link to where the work shows; its one button is always an action. The status area is the AI's
own place (the AI line, the AI's name), so its *Start* carries no AI mark; *Start Claude Code* anywhere else does. **The last row:**
*Settings* (an entry), then *Quit* (a small quiet button) or, when an update waits, *Update* in its place (a small main
button), then the theme's icon button. **Lives in:** `components.css` § 5.2.

### 5.3 Find

**Means:** find a page, a view or a setting by its words, never with the AI. **Looks:** the Find button sits under the project
switch and looks like the search field it opens: an edge, the search icon, muted *Find a feature or page*, the key hint
(*⌘K* or *Ctrl K*; not on a touch screen or under 861 px, where there is likely no keyboard). **The finder** is a dialog near the top: the field, then rows grouped under small capitals, each an
icon, the name and where it lives; the chosen row soft teal (`aria-selected`); arrows and Enter; last, *Search the
documents for "…"*. On the Overview the same field sits under the tabs. **Make it:** `finder.js`. **Lives in:**
`components.css` § 5.3.

### 5.4 The Hypotheses composer and answers

**Means:** write hypotheses and check them; see the answers. **Looks:** one box (`textarea({ hyp: true })`, one hypothesis per line); under it, the hint and *Load a spreadsheet (CSV) or text
file* (a file button); then *Check* (main, counting the lines: *Check 3*) and *Look before checking* (standard) with one
*Uses the AI* after them (`withAI()`); one AI line under them (`readsLine()`). Then the answers: running and waiting checks first with their work
state, then each hypothesis as a title link with its judgement badge; the *Evidence map* is a view tab. **Make it:** `textarea({ hyp: true })`, `fileButton()`,
`withAI()`, `readsLine()`, `statusBadge()`. **Lives in:** the elements' own sections; the page's arrangement is the
Hypotheses block of `views.css`.

### 5.5 The pieces of working together

**Means:** working together (0.17.0): who did what, what is shared, what came in. It is built from the elements above;
none needs a look of its own. **Looks**, **Make it** and **Lives in:** each piece's element and helper, in the table.

| Piece | Is | Make it |
| --- | --- | --- |
| Who did it, a role | a [person mark](#410-tags-and-counts): initials in a row that names the person, the name where it stands alone (*By Anna* on a shared item, *Changed by Ben*, a proposal's proposer) | `personMark(people, { role })`; alone: `personMark(people, { name: "short", prefix })` |
| An item's sharing, on its own page | for its maker a [choice](#46-choices) of two values with the states' icons, *Private* and *Shared with your team* (*Shared* without a team), then a help mark; while it is shared, one quiet line under it says where it goes and links to What you shared on the Team page (*Goes to Ben and Chloé at the next round, in about 2 min.* · *See what you shared*, `#/team?at=shared`); for anyone else the [tag](#410-tags-and-counts) and the maker's person mark | `shareBar(kind, key)`, `shareChoice(item, onChanged)`, `shareState(state)` |
| A document this copy does not hold | its title in plain serif, the tag *not on this computer*, the small quiet button *Add its file*, wherever a document title shows | `absentDocument(title, { onAdd })` |
| *Share*, *Unshare* in a list (a card of notes, a row of Team › Activity) | small buttons (*Unshare* quiet); for many rows, check boxes and a row of small buttons above the list | `button()` |
| The sync state: synced, syncing, offline, the folder not reachable, a copy that needs a newer ENLENS | a [work state](#421-progress-and-work-states) (done, running, not running, needs you), in the Sync card of Team › Activity, small in the status area and, in a few words, at the end of the team line under the project's name | `workState()` |
| Setting up a team (the Team page of a project without one) | one [card](#411-cards) per thing a person came to do, its title a verb phrase: *Start a team for this project* (where the team's shared work is kept as [option cards](#47-option-cards), each named by what it is and who it suits, one of them *Recommended*; one main button whose words follow the chosen card, *Set up at Backblaze…*; one line of what will be kept there, with the folder icon), *Join a colleague's team* (*Join with an invite link…*, main, and a small button for the folder a colleague shares) and *Send it once, as a file* (two downloads). A colleague's shared folder already on this computer is offered first, in an info [notice](#412-notices) with *Use this folder…*. A storage space is then set up in a dialog of [guided steps](#428-guided-steps); a shared folder is chosen in a dialog (*Start with a folder you share*; for a colleague who joins, *Join through a folder your colleague shared*, which also offers their folder when it is found and how to bring it to this computer): the cloud folders as list rows, *Choose folder…* (a small button), how to bring a colleague's folder here in a small [fold](#422-folds), a field with a mono path, a switch with its explanation behind a [help mark](#418-help-notes-and-defined-terms), the main action, and one line of where text goes with the folder icon. Joining asks where the team's project goes with two option cards (*A new project*, *This project*) | `card()`, `optionCards()`, `guidedSteps()`, `dialog()`, `field()`, `fold({ sm: true })`, `switchControl()`, `helpMark()`, `aiWhere(sentence, "folder")` |
| The Team page | reached by the team line under the project's name (`#/team`), one [card](#411-cards) per section. Without a team: the set-up, no tabs. With one: the view tabs *Activity* (`#/team`: what waits for your word, the first invite while you are the only one, the sync state, problems, what came in, what you shared; in labels, counts, states and buttons, with one quiet line naming the team and linking *People and settings*) and *People and settings* (`#/team/settings`: the people with the invites not used yet and *Invite a colleague…*, where it is, the owner, the switches, how often, the downloads, leaving). While you are the only one, Activity's first-invite card offers *Invite a colleague…* (main), or says which invites wait and offers *Invite another colleague…* (small). Each state has its own line under the title; when the project gains or loses its team the page draws itself again. `#/team?at=<section>` brings a section's heading into view. A sentence that explains goes behind a help mark or into a fold, never as prose on Activity | `teamPanel({ sections, page, onCount, onStatus })`, `viewTabs("team", key)`, `card()`, `helpMark()`, `fold()` |
| A switch with a long explanation (*Keep documents marked Only a local AI or No AI out of the shared folder*) | a [switch](#48-form-fields) whose help line holds the two or three sentences of what it does and does not do; the same in the set-up card and in Settings | `switchControl(label, on, { help })` |
| The team's codebooks (*People and settings*, the *Codebooks* card after *Owner*) | for the owner, a [switch](#48-form-fields) *Codebooks made in this project are shared with the team* with its help line, and a field with a [select](#48-form-fields) *Default codebook for this project* (*None: each computer’s own setting* first, then the codebooks that ship with ENLENS, then the project's; the owner's own private one says *(yours, private: shared when you choose it)*), a help mark beside it and one help line under it that says what the choice does now, read out when it changes; a [toast](#415-toasts) says what was done. For anyone else, the same two as sentences with who set them. On the Codebooks page, while the setting is on, the codebooks you made before that are still private get one quiet line under *Your codebooks* with a small *Share them*: an offer, never a dialog | `switchControl(label, on, { help })`, `field(label, select())`, `helpMark()`, `button({ sm: true })` |
| Rows on the Team page, a person row | [list rows](#420-tables-lists-and-dense-places): a person mark, the item as a title link, a time, one or two small quiet buttons; a quiet second line (a colleague's ENLENS version) that becomes an attention tag only when it matters; grouped by person or day | `listGroup()`, `listRow({ sub, warn })` |
| Problems with the shared folder | [notices](#412-notices) one under the other, one per colleague or per kind, each in plain words: *The shared folder cannot be reached* (attention), *Still arriving: try again in a few minutes* (info), *The last round did not finish* (error, *Try again*), *Anna's copy needs a newer ENLENS* (attention). The single sync state stays a work state in the Sync card | `noticeList()` |
| News since last time | a [count tag](#410-tags-and-counts) in words at the end of the team line (*3 new*); on Activity a list group *What came in* with *Mark as seen* (a small quiet button) at its head's end; what was seen before folded under a small fold *Seen before: 12 changes* | `teamLine().set({ count: "3 new" })`, `listGroup({ text, action }, …rows)`, `fold({ sm: true })` |
| Background work you steer | *Sync now*: a small button with the refresh icon; while other work runs, the work state *Queued: starts when … has finished* and a small quiet *Cancel* after it. *Pause this project* and *Pause all projects*: small quiet buttons with the pause icon, then the grey work state *Paused*. How often: a [select](#48-form-fields) in a field. A setting that is on because of a colleague: its switch is disabled and its help line starts with the colleague's person mark and says so (*On because of Ben: …*) | `button({ sm, icon })`, `workState()`, `field()`, `select()`, `switchControl(label, on, { disabled, help })` |
| A proposed change, in full | a small [card](#411-cards) per proposal: in its head what is proposed and its severity tag (*Low*, *Medium*: neutral; *High*: attention; never a judgement colour); under it the proposer's person mark with the name (*Anna*, *You*) and the time, then their reason in quotation marks (a long one wraps under them; the severity stays in the head). The owner's side: *Accept* (main) and *Decline…* (quiet: a dialog asks for an optional reason). The proposer's side: the work state *Waiting for the owner* and *Take back* (quiet); once decided, *Accepted*, or *Declined:* and the reason. Cards are grouped under list heads: *Waiting*, *Decided*, *Taken back*. The owner's standing choice, *Accept documents collaborators add, at once*, is a switch with a help mark on the Team page's *Owner* card | `proposalCard({ what, person, time, severity, reason, detail, side, state, declined, onAccept, onDecline, onTakeBack })` in `listGroup()` (`detail`: what the change does, a notice of another proposal for the same item; *Take back* only with `onTakeBack`, so a colleague who neither decides nor proposed sees the wait only); `switchControl()` |
| Owner actions on a person row | the person mark with the role (*Owner*, *Co-owner*; a Member has none); under the list's head one sentence for this person's own role. In the Owner's copy each other person's row has a *More* [menu](#417-menus): *Make a Co-owner…* (or *Make a Member again…*), *Same person as…*, and last, after a line, *Make owner…*; each opens a dialog that confirms. Rows of one person stand together, the second line says *Also Anna de Vries (laptop): the same person*. A Co-owner on an older ENLENS has the attention tag *needs a newer ENLENS to act as Co-owner*. *Become the owner* (a small button) where a project has no owner; *Take over…* (a small button) when the owner has gone, the reason in the row's second line as an attention tag, and a dialog that confirms | `listRow({ person: personMark(people, { role }), sub, warn, actions: [menu(…)] })`, `menu()`, `confirmDialog()` |
| *Waiting for your word* | the first list group of Team › Activity, with a count, after a folder problem that stops this copy: one [card](#411-cards) per question, the most serious first (a proposal answered both ways, a take-over, another first owner, a change in your name that was refused, the AI offers, then the ordinary proposals); not drawn when nothing waits. A proposal answered both ways is a red error notice inside the proposal's own card with *Accept* and *Decline…* both small, neither main; a question that is not a proposal has the proposal card's shape (the question as its words, its answers as small buttons, the answer that acts first, a quiet one that leaves it or puts it off) | `listGroup()`, `proposalCard()` for a proposal, `decisionCard()` for any other question, `notice({ kind: "error" })` inside the card |
| The AI offers | one card per person who loosened (*Ben lets more AI read 2 documents*): a tick box per document, unticked at first, labelled by the document's title, each with both settings in the document's own AI tags (*Here:* … · *Ben's:* …); the buttons wait until a box is ticked and count them (*Allow here for 2 documents* / *Keep 2 stricter here*); with one document no box, and *Allow here* / *Keep it stricter here*; an AI line at the foot says who will read. A raised cap (*Ben lets Claude read more of 2 documents*) has a card of its own. Nothing loosens in a batch that was not ticked | `decisionCard({ …, ai })`, the system's check boxes, `button()`, `aiWhere()` |
| *Settled at the same time* | quiet [list rows](#420-tables-lists-and-dense-places), one per part two people changed without each other's version: the document's title as a link that opens it, one line of what holds, and a small quiet *Leave it so* | `listGroup()`, `listRow({ title: link(), sub, actions })` |
| *Removed in the last 30 days* | list rows: the title, one line (*By Anna (owner) on 12 November: “reason” Can be restored until 12 December.*), a small *Restore*; a [toast](#415-toasts) says what it did | `listGroup()`, `listRow()`, `toast()` |
| The move question (the import of a move zip) | a [dialog](#416-dialogs) with two [option cards](#47-option-cards) (*I am moving to this computer.*, *I will use both computers.* with a field for the name); when the first is not offered, the reason is a line under the cards at full contrast, not inside the dimmed card; a switch *Take the settings too* with a [fold](#422-folds) that lists them, and a check box, off, for each server address that is not on this computer; the main button waits for a card | `dialog()`, `optionCards()`, `switchControl()`, `fold()`, `field()` |
| A colleague's rename or merge of a codebook (the codebook page) | a card with two answers: the sentence (*Ben renamed A to Water use and merged C into B. Follow for your 40 labels?*), *Follow* main and *Keep mine* quiet | `decisionCard()` |
| An item's proposal state in a list | the row's second line: the work state *Proposed: waiting for the owner* (clock) or *Declined by the owner* (grey dash), then " · " and a link to its card on Team › Activity (*See the proposal*, *See why*; `#/team?at=owner`) | `listRow({ serif: true, sub: [workState(), " · ", link({ href })] })` |
| A move that waits for its person | on the row, the attention tag *2 results would not find their place* and *Move it anyway…* (a small button: a dialog confirms); on Team › Activity, the same as an attention notice naming the person, with the same button | `listRow({ sub, warn: true, actions })`, `noticeList()` |
| *Your other account* (one person's two accounts, People and settings, after the people) | a card under the people: the other account as a [list row](#420-tables-lists-and-dense-places) (person mark, name, *in the team since …* and the check code on the quiet second line), with the small button *Send my private work…*, which opens a [dialog](#416-dialogs) that says what goes where, that nothing goes before the other account says so too, and shows the check code in mono to compare with the other computer; once on, the same row says *your private work goes both ways* or, as an attention tag, what is missing, with a small quiet *Stop…* (a confirm dialog). On a shared folder only one quiet line: it needs a storage space. A [help mark](#418-help-notes-and-defined-terms) says what private work is (`views/team-selfsync.js`) | `listRow()`, `dialog()`, `confirmDialog()`, `helpMark()`, `notice()` |
| Two versions of one item | a [comparison](#427-comparisons) | `compare()` |
| Queued work | a work state, *Queued: starts when … has finished*, with a small quiet *Cancel*; in a toast, the same words and the button | `workState("waiting", …)`, `toast(…, { button })` |
| A report, a warning before an action, a refusal | [notices](#412-notices): done with a small fold of details; attention; error | `notice()`, `fold({ sm: true })` |
| Two downloads for two audiences | two small quiet download buttons whose words say who each is for (*For your colleagues*, *To move to another computer*) | `downloadLinks()` |

**A notice or a card.** A [notice](#412-notices) holds one action (a small button) or one link. A question with two
answers is a card, as in *Waiting for your word* and on the codebook page: the answers are its buttons, one of them
main, never a notice with two buttons, and never a button beside a link. An answer that acts (*Keep mine*) is never
a link.

*The first invite.* While you are the only one in a team, Activity's first card says so in one sentence and holds the
way on: with a storage space whose keys you keep and no invite waiting, the main button *Invite a colleague…*; with a
shared folder, a link to *People and settings*, where the three steps are.

---

## 6 Action or place: the cases the app meets

The rule: **does it change something, or move you?** Changing is a button; moving is a link, a tab or a sidebar entry.

| Case | It… | Is |
| --- | --- | --- |
| *Details*, *Judge differently…* on an excerpt card | opens a panel here | small quiet toggle buttons (a chevron after the words) |
| *more…* / *less* at the end of an excerpt | shows the whole excerpt here, and folds it again | a link button in the UI face, not selectable |
| *Next to review* on a result page, *Review the 3 excerpts judged not about it* | steps through the excerpts still to judge: each press goes to another, switches the evidence to cards and opens a fold when it must | buttons: the page's main button, an arrow after its words; the second a small standard button |
| *Say why*, *Edit*, *Undo*, *Forget this sentence* | act | small quiet buttons after their sentence |
| *Remove*, *Delete this result* | remove | small danger buttons (a dialog confirms) |
| *Show it*, *Show in the text* | move the view to a place on this page | links (`kind: "jump"`) |
| A document's, hypothesis', concept's or theme's name in a list | opens it | its title link; no separate *Open* |
| A download (*Excel (.xlsx)*, *Download a highlighted copy*) | makes a file | small quiet buttons with the download icon |
| *Load a spreadsheet* | opens the file chooser | a file button |
| An empty state or notice whose work is on another page (*Add documents*, *Check a hypothesis*) | moves | a next-step link that names the place |
| *Check this* at the end of a Search line, *Check a hypothesis about this theme* | moves to Hypotheses with words written in; nothing is checked yet | a plain link (`link()`, the default kind) in the line under the title, beside any other link there, never the next-step kind |
| Setup's last step | moves to Documents | a next-step link (*Add documents on the Documents page*), with *Skip for now* as a plain link |
| The way back to a list (*All hypotheses*, *All codebooks*) | moves | a back link |
| *Report a problem (on GitHub)*, *Open the original* | opens outside the app | an outside link |
| The (?) beside a phrase | opens a note | a help mark (a small icon button) |
| A heat cell with passages | opens the passages | a button the size of the cell |
| The work box in the sidebar | goes to where the work shows | its words are the link; its one button (*Start*) acts |
| *See what you shared*, *People and settings* (under the Sync state), the team line | move to the Team page, or to a section of it | links with their address (`#/team?at=shared`, `#/team/settings`); the team line is a link, never a button that opens a panel |

**Small actions inside text.** An action never sits inside a running sentence: the sentence ends, and the action follows
as a small quiet button. A link may sit inside a sentence.

---

## 7 Writing on the interface

| Rule | Example | Not |
| --- | --- | --- |
| A button says what happens, as a verb | *Check*, *Add to the log*, *Remove* | *OK*, *Submit*, *Go* |
| A place is a noun | *Hypotheses*, *Research log* | *Check a hypothesis* as a place |
| A link says where it goes | *Change it in Settings › AI*, *The whole research log* | *here*, *more* |
| Numbers say what they count | *3 documents*, *2 of 6 excerpts read* | a bare *3* ([4.10](#410-tags-and-counts)) |
| Plain words, UK spelling, sentence case | *colour*, *organise*, *Find a feature or page* | jargon outside Settings › Technical |
| One word for one thing | *excerpt* for what the AI reads; *document*; *hypothesis* | *passage* and *snippet* for the same |
| States in fixed words | *Not running*, *Waiting its turn*, *AI on request* | other words per page |
| Times in the app's own helpers | a duration as `fmt.secs()` writes it (*4.0 s*, *41 s*, *1 min 05 s*); a date as `fmt.date()` (*4 Nov 2026, 19:36*) | *0:41*, *41s* |

**A label is part of the design.** The manual quotes labels exactly, in italics, so a changed label is a changed manual
page: search `docs/manual` for the old words in the same commit.

---

## 8 Accessibility

Part of every element above; these are the rules that cut across them.

| Rule | Value |
| --- | --- |
| Text contrast | 4.5:1 for all text, in both themes (`--muted` on every ground included) |
| Focus | a 2 px teal ring, offset 2, on every control; never removed from a control (page titles take focus without a ring: they are not controls) |
| Hit areas | 24 × 24 px at least; 32 px for small icon buttons on a touch screen |
| Keyboard | every action by Tab; choices and finder rows by arrows; Escape closes dialogs, notes, menus and the drawer; Ctrl/⌘ K opens Find |
| Never colour alone | every judgement has its icon and words; every state its icon and words |
| Names | an icon button has an `aria-label`; the AI mark's tooltip says the long form; toasts and the status area are live regions |
| Announced | only what comes of an action, and once: a toast, the status area, a notice that appears because of what you did ([4.12](#412-notices), *Heard*: by its live container, or by its own `live`); a notice that stands on its page (a caution, a list of problems) is read with the page, never as an alert |
| Disabled | a disabled control looks disabled and says why nearby |
| Reduced motion | animations shortened; the running dot, the AI run panel's head and the nudge stand still; the drawer appears without sliding |
| Narrow and zoomed | every page at 390 px wide; the drawer a column from 1,000 px at 80–125 % zoom; with the drawer open, every column of a table is in view (it stacks) |
| Dark | each element looked at in dark as in light |

---

## 9 Where the look lives

### 9.1 The stylesheets

| File | Holds |
| --- | --- |
| `tokens.css` | Every token, light and dark; the only file that names a theme |
| `app.css` | Base elements (`body`, headings, `a`, `code`), the shell (the sidebar's column, the page, the top bar), layout utilities (`.stack`, `.row`, `.grow`, `.btn-row`, `.muted`, `.small`, `.serif`…), motion and print |
| `components.css` | Every component, one section each, numbered and named as in this guide (`/* ==== 4.1 Buttons */`) |
| `views.css` | Each page's own pieces and their arrangement, one block per page (`/* ==== A result */`) |
| `site.css` | An installation's or a fork's own look: loaded last, after `<!-- release stylesheets end -->`; ENLENS never edits it |

### 9.2 The rules

1. **A component's look is defined in one section of `components.css`.** Every variant, size and state is there; a new
   variant is added to its component's section and named in this guide in the same commit, never beside it.
2. **Pages place, components look.** In `views.css` a component's class may get only where it sits (display, position,
   margins, sizes, grid and flex placement, order, overflow), never its colour, face, edge, padding, corners or shadow.
   A page's own pieces (the concordance's columns, a result's answer) are styled in the page's block under the page's
   own class names; a piece that a second page needs moves into `components.css` as a component. **A box is never a
   page's own piece** (a box: a ground with padding or an edge, or an edge all round with padding, ground or not): a box inside a card is `inset()`, a box of its own is `card({ sm: true })`, a message is
   `notice()`. What a page may still draw is a piece no component means (a bar, a page frame, a floating toolbar of the
   reading view), named in [9.5](#95-named-exceptions) with what it is.
3. **No inline styles but computed ones.** `style: {…}` in JavaScript only for values computed at run time (a bar's
   width, a note's shift), never a style written as a string; a page's spacing is a class of its block in `views.css`; never a colour, face, edge, padding
   or corner.
4. **Pages use the helpers.** A page names what it wants (`button(…)`, `tag(…)`, `notice(…)`) and never spells a
   component's classes, nor its parts: a card's head comes from `card({ title, help, action })`, a page head from
   `pageHead()`, a row of tabs from `tabs()` or `viewTabs()`, a button's mark from `withAI()`, a button's new kind from
   `setButtonKind()`. The helpers take their classes from one table, `UI` in `lib.js`.
5. **Colours are tokens**, and only `tokens.css` sets a token or names a theme.
6. **A class names one thing.** A state is an attribute (`aria-current`, `aria-checked`, `aria-pressed`,
   `aria-expanded`, `aria-selected`, `aria-busy`, or a `data-` attribute such as `body[data-drawer="open"]`), never a
   class that is also a component's name.

Then "change button type A once and every type-A button changes" holds: type A is one selector in § 4.1, and nothing
else may reach it.

### 9.3 The helpers

| Element | Helper (`lib.js` unless named) |
| --- | --- |
| Button, download, file chooser, icon button | `button()`, `stopButton()`, `setBusy()`, `setButtonKind()`, `downloadButton()`, `downloadLinks()`, `fileButton()`, `iconButton()` |
| Link (all kinds) | `link()` |
| AI mark, eyebrow, AI line | `aiTag()`, `withAI()`, `featureEyebrow()` (`features.js`), `aiWhere()`, `readsLine()` |
| The AI run panel, ask buttons | `aiRun()` (`views/progress.js`), `aiSide()`, `aiSides()`, `aiSeat()`, `aiStart()`, `aiButton()`, `inStep()`, `queueNotice()`, `localPanel()`, `memoryRefused()` |
| View tabs, choice, option cards | `viewTabs()` (`features.js`), `tabs()`, `choice()`, `optionCards()` |
| Judgement badge, tag, person mark | `statusBadge()`, `gradeBadge()`, `judgementIcon()`, `tag()`, `codeChip()`, `personMark()`, `initials()`, `reviewedMark()`, `severityTag()`, `shareState()`, `absentDocument()`, `strongerMark()` |
| Comparison | `compare()` |
| Card, notice, empty state, page head | `card()`, `inset()`, `notice()`, `noticeList()`, `addDocumentsFirst()`, `emptyState()`, `pageHead()` |
| Toast, dialog, menu, help | `toast()`, `showError()`, `dialog()`, `confirmDialog()`, `menu()`, `helpMark()`, `popNote()` |
| Fields | `field()`, `input()`, `select()`, `textarea()`, `searchField()`, `switchControl()`, `rangeControl()` |
| Drawer | `drawer()`, `drawerButton()`, `setDrawerOpen()` |
| The team line under the project's name | `teamLine()` |
| Quotes and words found | `passageNode()`, `foundWords()` |
| A decision that is not a proposal | `decisionCard({ what, flag, person, time, said, body, actions, ai })`: a decision that is not a proposal, in a proposal card's shape |
| Lists, grids, work | `listRow()`, `listGroup()`, `proposalCard()`, `drawInSteps()`, `heatCell()`, `heatGrid()`, `workState()`, `spinner()`, `fold()` |

### 9.4 The promise to forks and add-ons

- **Tokens:** never renamed or removed; additions only; a changed value is named in `CHANGELOG.md`. A fork re-colours
  the app in its `site.css` by setting tokens, light and dark (`docs/EXTENDING.md`).
- **`site.css`** is loaded last and never edited by ENLENS.
- **Add-ons build with the same helpers** (`import { button, card, notice } from "/static/lib.js"`), so their pages look
  native and follow every change of a component.
- **Classes:** a component keeps its class name; a class goes only when looks merge, and every removed class is named in
  `CHANGELOG.md`.

### 9.5 Named exceptions

A few rules have exceptions, each argued for once. They are listed here and in the design test
(`tests/test_design.py`), which holds the two lists equal: a new one is argued for in both, in the same commit.

**Boxes a page still draws** ([9.2](#92-the-rules), rule 2): pieces no component means.

| Rule in `views.css` | What it is |
| --- | --- |
| `.ov-card` | The Overview's place cards: a page's link card, the whole card its link (DESIGN 4.11) |
| `.dv-selbar` | The reading view's floating bar over a selection (a toolbar, with its shadow) |
| `.doc-tick` | A document's tick in the Documents list, in the app's colours (an empty one reads as empty when dark) |
| `.dv-chain-btn` | A reference chain's chooser in the reading view, pressed when shown |
| `.doc-view .dv-act` | The floating actions beside a selected passage in the reading view |
| `.dv-page-frame` | The reading view's page frame: the document's own page |
| `.refers` | The reading view's 'refers to' box beside a passage |
| `.pf-top li` | The Codes profile's ranked codes, a bar in each row |
| `.cb-card` | A codebook in the list of codebooks: the whole card opens it |
| `.cb-savebar` | The codebook editor's save bar, sticky at the foot |
| `.doc-pick` | A scrolling list of documents to tick, inside a dialog |
| `.dropzone` | The drop zone that waits for files: its dashed frame (not there yet) |
| `.bib-excerpt` | Bibliography: the passage where a document names a work, with its edge as a quote |
| `.picker-group` | The code picker's sticky group head, on the list's ground so rows scroll under it |
| `.copy-code` | A command to copy, in mono on a grey ground (code in running text) |
| `.dz-side` | #/design: a piece of the sidebar on the sidebar's ground |
| `.dz-corner` | #/design: the sample of a corner token |
| `.dz-shadow` | #/design: the sample of a shadow token |
| `.doc-view .dv-table th, .doc-view .dv-table td` | A table inside a document's own text, its words wrapped to the reading column |
| `.dz-frame` | #/design: the frame of a sample |

**Soft teal in a page's block** ([3.1](#31-colour)): each is *here*, *chosen* or *found*.

| Rule in `views.css` | What it means |
| --- | --- |
| `.dropzone[data-over="true"]` | Chosen: files about to land here |
| `.bulk-bar` | Chosen: the rows you ticked |
| `.doc-view .passage-row[data-found="true"]` | Found by words |
| `mark.kt-pin` | Chosen: a key term you pinned |
| `.dv-code-id` | Found by a code: its mark in the reading view |
| `.dv-term.dv-pinned` | Chosen: a term you pinned |
| `.dv-chain-btn[aria-pressed="true"]` | Chosen: the chain shown |
| `.picker-item[aria-selected="true"]` | Chosen: the row picked |
| `.cb-code-row:has(> .cb-code-sum[aria-expanded="true"])` | Here: the code open in the codebook editor |
| `.doc-item[data-open="true"] > .doc-row` | Here: the document open in the Documents list |

**Dashed edges** ([3.3](#33-space-corners-shadows-icons)): each is not in force, or not there yet.

| Rule | What is not in force or not there yet |
| --- | --- |
| `.badge-weak` | A judgement that does not count |
| `.empty` | Nothing here yet |
| `.passage-pending mark.quote` | A quote you picked, not saved yet |
| `.dropzone` | Files not there yet |
| `.inset-tentative` | Not in force: a reading the AI proposed and nobody confirmed, a proposed link, a removed theme |
| `.doc-view .dv-fold .passage-row` | Passages left out of the reading |
| `.dv-pbox-out` | A part left out of the reading |
| `.cal-bar.cal-empty` | No excerpts in this band yet |
| `.m-nonsci .map-sym` | Not in force: what a non-scientific document says on the evidence map, read and not counted |

**Two main buttons in one panel** ([4.1](#41-buttons), "at most one in each"): a job with work for both engines shows
*Start qwen3.5:9b* in this computer's side and *Start Claude Code* in Claude's, both main. Each side of the [AI run
panel](#421-progress-and-work-states) counts as its own box, side by side, so nobody reads the two as one button;
they are two separate clicks on purpose (nothing starts the model on this computer by itself). The sidebar's row, too
small for two, offers *Open* in their place.

---

## 10 The live reference and the checks

**The live reference** is the page `#/design` of the running app (`views/design.js`): every element drawn by the helper
the pages use, with its kinds and states, the colour tokens and the type scale. It cannot show a look the app does not
have: change a component or its helper and the page changes. It loads `site.css` like every page, so an installation
sees its own look. It is not in the sidebar or in Find: type the address. Look at it in both themes (the theme button
at the sidebar's foot) and at 390 px.

**It is laid out as this guide is:** one section per section here, under the same number and title and in the same
order (3.1 to 3.3, 4.1 to 4.27, 5.1 to 5.5), with the list of them at its top. With the guide open at 4.12, look at 4.12
there. The navigation's pieces (5.1 to 5.3) have no helper: they are drawn there with their own classes, in each
state, and the live ones are beside the page. No sample leads away from the page: its links point at the page itself.
A new element gets its section there in the commit that gives it its section here.

**The checks** (`tests/test_design.py`, part of the suite) keep the rules of [9.2](#92-the-rules) true:

- the stylesheets are `tokens.css`, `app.css`, `components.css`, `views.css`, then `site.css` last, and no other;
- every section of `components.css` is a section of this guide, in its order; a component's class is styled in one
  section only, and never in `app.css`;
- in `views.css` a component's class, or a page's class given to a component through its helper (`button({ class })`,
  found through import aliases too), gets only its place, and so does a component's own part reached through it (a
  fold's `summary`, a card's title);
- every size and weight is a token of the type scale; every corner is a radius token (or 0, or a circle's 50%);
- a page names neither the triangle nor the alert circle: it says *needs you* or *went wrong* through their helpers;
- `views.css` paints no amber and no red of its own (the one exception named in the test): a count still to review,
  *nothing found* and *no AI read it* are facts and stay grey;
- `views.css` draws no box (a ground with padding or an edge, of any style) beyond the ones the test names, each with
  what it is: a page frame, a floating toolbar, a bar, a tile that is a tab; a box in a card is `inset()`, a message is
  `notice()`;
- in `views.css` soft teal grounds only what is here, chosen or found, each named in the test with its meaning; a
  message is `notice()`, never a box of the page's own;
- a page head's AI line is `pageHead({ ai })`, drawn after the actions, never `meta`; a narrow head lays its actions
  out from the left;
- a stacked table's short facts share a line by the table's own rule, never a page's; a concordance line's document is
  the title column;
- the classes 0.17.0 removed, which `docs/EXTENDING.md` lists for forks, stay gone;
- no colour outside `tokens.css`, no theme rule outside it, no token set elsewhere; every token of the last release is
  still defined;
- no inline visual style in the JavaScript; no component class or part spelled by hand in any script but `lib.js`
  (buttons, tags, notices, cards and their heads, page heads and their parts, tabs, the AI mark's span, choices, option
  cards, empty states, folds, badges, work states and the rest come from their helpers), whether in `class:`,
  `titleClass:`, `className` or `classList`;
- the circle family and the chip are named only inside the judgement helpers and `aiTag()` ([3.3](#33-space-corners-shadows-icons));
- every `<a>` and `link()` has an address (`link({ kind: "jump" })`, a move on this page, is the one without);
- the judgement colours appear only where [3.1](#31-colour) lets them;
- a title link's look is its own: `views.css` sets no colour, weight, face or slant on a link, nor on the element that
  holds a title link (it may set that element's size);
- a page head holds no next-step link;
- a job's *Stop* is `stopButton()`: no other script names the stop icon, and no button is made red to stop work;
- every function that draws a button with `withAI()` also draws its card's AI line (`readsLine()` or `aiWhere()`), or
  is named in the test with the function that draws it;
- a helper's name stays the helper's: no script uses a helper it imports as an object (`fold.kinds`) where no local of
  that name holds, so a local renamed when a helper came in leaves no use behind;
- no action drawn as a link, no link drawn as a button (a download is the one `<a>` with a button's look, made by
  `downloadButton()`); a next-step link always has an address; states are attributes;
- no button is fixed to a width: a slot is a `min-width` (icon buttons and colour swatches hold no words and have
  their size);
- every helper is drawn on `#/design`, and every helper, file and class this guide names exists;
- `#/design` has a section for every section of 4 and 5 here, numbered and named as here and in this order, and none
  of its samples leads away from it.

Before a change to the interface is committed, look at the screens it touches and at `#/design` in both themes, run
[section 2](#2-checking-a-screen) on them, and run the suite.
