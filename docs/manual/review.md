[Manual](../MANUAL.md) › Read and review a result

# Read and review a result

> **In short**
> - A result reads from top to bottom: **the answer**, **the evidence**, **other AI models**, then **notes and
>   downloads**.
> - Review the AI as you would a co-coder: *Next to review* takes you through the judgements that matter first.
> - Your judgement replaces the AI's, always counts, and is kept beside the AI's in the Excel download.

## The page at a glance

<img src="../images/manual/result.png" alt="The top of a result page, with numbered marks on its parts" width="800">

| | Part | What it is for |
| --- | --- | --- |
| 1 | **The answer** | The answer, and who judged it: *judged by the AI*, *partly reviewed by you* or *reviewed by you* (hover it for the AI model). |
| 2 | **Who says what** | One row per document, with a coloured dot per side and where: *supports it: paragraph 9 · contradicts it: paragraph 5*. |
| 3 | **Next to review** | Takes you to the next excerpt worth your look. |
| 4 | **The evidence** | Every excerpt read, as *Cards* or as a compact *Table*. |

The colours are the same everywhere: green *supports*, amber *partly supports*, red *contradicts*, purple *mixed
evidence*. *Technical details* and *Delete this result* close the page.

## The answer

Besides the answer and who says what, the card shows:

- **For a hypothesis checked in parts**, its parts instead of documents, each with its answer and its documents for
  and against, under one line on which part decides (*Part 1 decides the answer*; hover it: the hypothesis holds only
  if every part does). Click a part to go to its evidence. A document with excerpts on both sides counts once (*3
  documents for, one of them also against*).
- **At most one caution**, when the answer is fragile: *It rests on a single document and on two excerpts you have
  not reviewed* (for a hypothesis in parts, only the parts that decide the answer count).
- **Documents added since the check**, with *Read them*: a further search for this result. The check is not run
  again, so your reviews are kept. If the AI's answers for them cannot be used, the page says the reading did not
  work, nothing of it is kept, and the documents stay listed: read them again later, or choose another AI model.
- **Next to review**, in this order: the excerpts that count in the answer (first where a second opinion differs or
  the AI flagged another group), then the rest, then those you only commented on, then the excerpts the AI found not
  about the hypothesis.

When the AI was too unsure to count any excerpt, the card says so in one sentence, and *Next to review* takes you to
those excerpts: your own judgement always counts.

### The assessment in words

Under the answer, a few sentences say what it rests on. They are made by fixed rules from the judgements, never
written by an AI, so they read the same each time and change no answer:

- **The other side, quoted.** When excerpts contradict the hypothesis, the strongest of them is quoted with its
  document and place; when the evidence is mixed, the supporting side is quoted too.
- **Where the support comes from.** A warning when one document carries most of it (*Most of the support comes from
  one document (Smith 2021, 4 of 6 excerpts)*), or all of it comes from one year or one kind of document (from the
  [bibliography](bibliography.md)).
- **Each part**, for a hypothesis checked in parts: what holds and what has no evidence.
- **What is not counted**: excerpts below your strictness, and those waiting for your own judgement or for the local
  model.
- **What your judgements did.** When your judgements give another answer than the AI's alone, it names the one that
  moved it: *Your judgement on Jones 2022, page 12 turned this from Supported to Mixed evidence*. Each such change is
  also written into the [research log](notes-and-log.md).

*Show* beside a sentence takes you to the excerpt it rests on. Excerpts of documents no AI may read, or only a local
one, are counted but never quoted here, as the text also goes into the downloads. Whether two excerpts that disagree
concern another place, group or period, and how strong each source is, are left to you.

## The evidence

*Cards* or *Table* beside the title: the table has one row per excerpt, with your decisions; click a row to open its
card. Two lines under the title say how many excerpts count at your strictness (its **(?)** explains strictness and
offers *Try another strictness on this page*) and that *every quote is checked against its document; your judgement
overrides the AI's*. A hypothesis checked in parts shows each part under its own heading (*Part 1: …*), with its own
documents above its excerpts.

### An excerpt card

<img src="../images/manual/excerpt-card.png" alt="One excerpt card: its judgement, where the quote is, the highlighted quote and the row of actions" width="800">

Each card shows, from top to bottom:

1. **The judgement**, with at most two quiet facts: *Certainty: medium*; *Not counted* and *Certainty: low* when it
   is below your strictness; *Second opinion: partly supports*; *You agreed with the AI*; *Your judgement (the AI
   said …)*.
2. **The document and where** the quote is (*paragraph 6 of 8*, or page and paragraph in a PDF).
3. **The quote**, highlighted in its judgement's colour, with one sentence before and after it (on a phone, the sentence
   before it). A short heading that opens the paragraph (*Recommendations.*) shows as a small heading above it. An
   excerpt also read for another part says *also in part 1* (hover it for your judgement there).

Cards that count come first; cards you have judged sit back (no fill, a dashed edge). A long list shows its first 40
cards and draws more as you scroll (a line under the list says *40 of 120 excerpts*, with *Show more*); *Next to
review*, *Show* and the other jumps draw the card they go to, and printing draws them all. Every card has the same row
of actions:

| Action | What it does |
| --- | --- |
| **Agree** | Makes the AI's judgement yours: it then counts, whatever the AI's certainty. A note at the bottom says so and whether the answer changed, with *Undo*. The button becomes **Take back**. On an excerpt the local model on this computer read (*Awaiting manual review*, *The local model suggests: …*), it makes its suggestion your judgement: until then the suggestion counts for nothing ([Suggestions only](local-models.md#suggestions-only)). |
| **Not about this** | Dismisses the excerpt in one click: it moves under the cards, with the excerpts not about the hypothesis. *Undo* is offered. |
| **Judge differently…** | The other judgements (each saves at once, with *Undo*), a comment (saved on <kbd>Enter</kbd> or when you leave the field), and the sentence you mean when the AI highlighted the wrong one: select it in the excerpt and press *Use it*, or pick it from a list. Called *Edit judgement…* once you have judged, and *Judge this excerpt…* when no AI may read it. On such an excerpt (*Awaiting manual review*) selecting words highlights them at once, as the AI highlights its quote; they are saved with your judgement. |
| **more…** (at the end of the excerpt) | The whole excerpt the AI read, with *Open the whole document at this place* (the quote highlighted; *Back to the result* returns), *the original file* (a PDF at the page, a text file with the quote highlighted, a web page scrolled to the quote where the browser can) and *a highlighted copy* of the document with this hypothesis's judgements marked. *less* folds it again. |
| **Details** | *Ask the AI to read this again* (this excerpt alone, with your comment as a hint; the card then shows what it was and what it is now, and your own judgement still counts), the certainty as a percentage, how the excerpt was found, and technical facts (span, id, earlier judgements). |

When you judge an excerpt, only what the judgement changes is drawn again: its card, the answer, and the counts. The
page stays where it is, and a judgement that changed the answer says so once, under the answer, as *Just now: …*. An
excerpt that moves to another list (*Not about this*) draws the page again, with a note where the card went.

> [!NOTE]
> A comment without a judgement stays a comment: it is not a review. Your judgement replaces the AI's in the answer
> and in the downloads, and the card still shows what the AI said.

After a save, the card keeps its place on the screen and says where it moved in the list.

**About another group** under a quote means the AI thinks the excerpt is about another group, place or period than
your hypothesis (fully remote workers, for a hypothesis about hybrid work). It then counts at most as partly
supporting. A quote that starts with "it" or "they" says what it refers to (*"it" = green hydrogen*); when the AI
did not say, the excerpt is flagged *Check what the quote's first word refers to*.

Excerpts the AI found not about the hypothesis are folded under the cards, so you can check those too.

Under a part, *Add one of your notes* turns a note you made on a document into an excerpt you judged
([Use a note as evidence](notes-and-log.md#use-a-note-as-evidence)).

### Looking further

Under the cards:

- **Read more excerpts** reads the next excerpts that match the same words.
- **Search with other words** reads excerpts containing words you type (documents often say "telework" where the
  hypothesis says "remote work").

New excerpts are marked *new*, a *Just now* line in the answer says what was found, and when everything that matches
has been read, the line above the buttons says so.

**Documents not read in this check.** A check reads only the excerpts it picks, so many documents may never come up.
Under the evidence, a small card says how many documents no excerpt was read from, in two groups (it shows nothing
when both are empty):

- *3 documents with the search words were never read in this check*: an excerpt of each holds at least two different
  words of the hypothesis or its search words. *Read these* reads their best excerpts as a further search for this
  result, as for documents added since; the check is not run again, so your reviews are kept. If the AI's answers
  cannot be used, nothing of that reading is kept and the documents stay on the card.
- *2 documents share no word with this hypothesis or its search words*: they may be off its topic, or say it in other
  words. *Search with other words* opens the box above. Documents that share a single word only are counted after
  it.

*Which ones* lists the titles; each opens the document. The keyword search is asked again with the check's own words
(no AI reads anything). Theory documents, documents added since the check (they have their own line in the answer),
documents with no readable text and documents the check was limited away from are left out. A document never read is
not a weak one: the count changes no answer. The Excel summary has the first number as *Documents with the search
words never read*.

## Ask another AI model

The section says what has happened so far (what a second opinion found, or that no stronger model is set, with *Set
one in Settings*), then offers two buttons:

| | **Ask a stronger model** | **Get a second opinion** |
| --- | --- | --- |
| What it does | The model checks step up to reads every search of the result again, once. | Another model reads the same excerpts on its own. |
| Can the answer change? | **Yes**: its judgements replace the first AI's. | **No**: shown for comparison only. |
| On Claude | The auditor: Opus, or Fable when switched on. | The auditor. |
| With local models | The stronger model set in Settings. | A second local model, chosen here or in Settings. Only one model is in memory at a time, so it takes a while. |
| What you see | A small mark beside the answer, e.g. **Supported** *at first: partly supported* (hover or click for which models and how many judgements changed); each changed excerpt shows both readings. | *Second opinion: …* on each card; *Next to review* goes first to where it differs; *Highlight the quote of: the AI / the second opinion* when it points to another sentence. |

The stronger model also steps in by itself when an answer was unsure or rejected twice. Your own judgements stay and
count either way. When the AI chosen in Settings has no stronger model, the card says so, with *Set one*.

## Notes and downloads

**Notes** are saved as you type. A save the app does not answer within 90 seconds is given up, here and wherever ENLENS
saves by itself (judgements, comments, most settings): the page says *Not saved*, what you typed stays, and later saves go on.
*Save again* sends a note once more; for anything else, make the change again.

**Download** has one link per file:

| Download | What is in it |
| --- | --- |
| *Excel (.xlsx)* | A **Summary** sheet, one row per hypothesis: the answer, the assessment in words, and the answer per part, documents per side, excerpts counted and too uncertain, your reviews and changes, notes, strictness, and, for a methods section, every AI model the check used with what each did (search words, judging, judging again as the stronger model, reading the excerpts of documents marked *Only a local AI*). An **Excerpts** sheet, one row per excerpt read: the judgement and who made it (you, a colleague, the AI or nobody yet), the AI's own judgement and certainty or why no AI judged it, counted or not, the quote and who chose it, document, where, your comment, the note about another group, earlier judgements, the second model's judgement, and the full excerpt. It ends with *How these results were made*. |
| *Highlighted documents (.zip)* | The documents, with this hypothesis's quotes marked. |
| *Whole project (.zip)* | The project in one file ([Work together](together.md)). |
| *CSV · JSON (for programmers)* | The same data, for scripts. |

At the foot of a result, *History of your judgements* lists the earlier states of your judgements, comments and the
check's note, to compare with now and restore ([Earlier versions](notes-and-log.md#earlier-versions)). *Delete this
result* asks *Why? (optional, kept in the research log)*.

*Technical details* has the strictness slider (this page only), the models and settings of the check, what each
search looked for and the AI's note on what it read. A part whose every excerpt only you may judge names no AI model.

A check still **waiting for Claude Code** shows only the waiting card (with *Start Claude Code*), any excerpts
already read, and your notes; the rest appears when the answer is in.

## The list of answers

Under the box of *Hypotheses* is the list of every hypothesis with its answer, the excerpts that count (and how many were too uncertain), and
tags: *part of a set*, *checked in 2 parts*, *N to review*, *N changed by you*, *has notes*, *N documents added
since*, *second opinion differs on N*, and the date. An answer a stronger model changed carries a small mark (*was
partly supported*). Search, filter by answer, open one, or download them all (*Download all: Excel (.xlsx)*, with a
*Map* sheet, or *CSV (for programmers)*).

- *Read the new documents for all N* brings every result with documents added since up to date in one go.
- *Get a second opinion for all results* does the same for second opinions (for comparison only).

### The evidence map

The *Evidence map* tab of *Hypotheses* shows all answers, or one set, as a grid: one row per hypothesis, one column per
document.

<img src="../images/manual/map.png" alt="The evidence map: hypotheses by documents" width="800">

| In a cell | Means |
| --- | --- |
| + | supports |
| (+) | partly supports |
| − | contradicts |
| ± | both |

Each cell gives the number of excerpts that count. The map flags answers that rest on one document, and documents
that **decide** answers (leaving them out would change those answers): read those most carefully. The download arrow under
each document's title gives it with the quotes marked.

**The documents behind no answer.** A document none of whose excerpts counts in any answer has no column. The line
under the map says how many there are, and *Show them in Documents* opens the Documents list grouped by the answers
behind each document (*Group by: Answers behind them*; *Sort: Most answers* puts the busiest first). Once five
hypotheses are checked, the Documents list says the same in one quiet line. A document behind no answer may be off
your topic, or say it in other words than your hypotheses: a search with other words tells which. The count says
nothing about how good a document is.

---

Next: [Explore your documents →](explore.md)
