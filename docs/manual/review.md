[Manual](../MANUAL.md) › Read and review a result

# Read and review a result

> **In short**
> - A result page reads from top to bottom: **the answer**, **the evidence**, **other AI models**, then **notes and
>   downloads**.
> - Review the AI as you would a co-coder: *Next to review* takes you to the judgements that matter most first.
> - Your judgement replaces the AI's and always counts. The Excel download keeps both, side by side.

## The page at a glance

<img src="../images/manual/result.png" alt="The top of a result page, with numbered marks: 1 the answer, 2 the documents on each side, 3 the Next to review button, 4 the first excerpt card of the evidence" width="800">

| | Part | What it is for |
| --- | --- | --- |
| 1 | **The answer** | The answer, and who judged it: *judged by the AI*, or a small mark once you have reviewed some or all of the excerpts (hover it to see who reviewed them and which AI model judged). |
| 2 | **Who says what** | One row per document, with a coloured dot for each side it is on and where: *supports it: paragraphs 2 and 7*. |
| 3 | **Next to review** | Takes you to the next excerpt worth your look. |
| 4 | **The evidence** | Every excerpt the AI read, as *Cards* or as a compact *Table*. |

The colours mean the same on every page: green *supports*, amber *partly supports*, red *contradicts*, purple *mixed
evidence*. At the foot of the page are *Technical details* and *Delete this result*.

## The answer

Besides the answer and who says what, the answer card can show:

- **The parts**, for a hypothesis checked in parts: each part with its answer and its documents for and against,
  under a line that says which part decides (*Part 1 decides the answer*). Click a part to go to its evidence. A
  document with excerpts on both sides counts once (*3 documents for, one of them also against*).
- **One caution**, when the answer is fragile, such as *It rests on a single document and on two excerpts you have
  not reviewed*. For a hypothesis in parts, only the parts that decide the answer count here.
- **Documents added since the check**, with *Read them*. The AI reads only the new documents, as a further search for
  this result. The check is not run again, so your reviews are kept. If the AI's answers for them cannot be used,
  the page says so, nothing of that reading is kept, and the documents stay listed to try again later.
- **Count non-scientific documents in this check**, when documents marked *Non-scientific* were read. Switch it on
  when newspapers, blogs or brochures are the very material the hypothesis is about
  ([Non-scientific documents](explore.md#non-scientific-documents)).
- **Next to review** walks you through the excerpts in priority order. It starts with excerpts that count in the answer
  (putting any where a second opinion disagrees, or where the AI flagged *About another group*, first; see
  [An excerpt card](#an-excerpt-card)). Next come the remaining excerpts, then those you only commented on, and last
  those the AI marked not about the hypothesis.

When the AI was too unsure to count any excerpt, the card says so, and *Next to review* takes you to those excerpts:
your own judgement of them counts.

### The assessment in words

Under the answer, a few sentences say what the answer rests on. ENLENS writes them by fixed rules from the
judgements; no AI writes them, so they read the same each time and change no answer.

- **The other side, quoted.** When excerpts contradict the hypothesis, the strongest of them is quoted with its
  document and place. When the evidence is mixed, the supporting side is quoted too.
- **Where the support comes from.** A warning when one document carries most of it (*Most of the support comes from
  one document (Smith 2021, 4 of 6 excerpts)*), or when all of it comes from one year or one kind of document (read
  from your [bibliography](bibliography.md)).
- **Each part**, for a hypothesis checked in parts: what holds and what has no evidence.
- **What is not counted**: excerpts below your strictness, and excerpts that wait for your own judgement or for your
  local model.
- **What your judgements did.** When your judgements give another answer than the AI's alone, it names the judgement
  that moved it: *Your judgement on Jones 2022, page 12 turned this from Supported to Mixed evidence*. Each such
  change is also written into the [research log](notes-and-log.md).

*Show* beside a sentence takes you to the excerpt it rests on. Excerpts from documents that no AI, or only a local
AI, may read are counted but never quoted here, because these sentences also go into the downloads. Whether two
excerpts that disagree concern another place, group or period, and how strong each source is, is for you to judge.

## The evidence

Beside the *Evidence* heading, *Cards* and *Table* switch the view. The table has one row per excerpt, with your
decisions; click a row to open its card. Under the heading, one line says how many excerpts count at your strictness.
Its **(?)** explains the strictness and offers *Try another strictness on this page*. A hypothesis checked in parts
shows each part under its own heading (*Part 1: …*), with its own documents above its excerpts.

### An excerpt card

<img src="../images/manual/excerpt-card.png" alt="One excerpt card: the judgement Supports with Certainty: high, the document and paragraph, the excerpt with the quote highlighted in green and more… at its end, and the buttons Agree, Not about this, Judge differently… and Details" width="800">

Each card shows, from top to bottom:

1. **The judgement**, with at most two quiet facts beside it, such as *Certainty: medium*, *Not counted* (when it is
   below your strictness), *Second opinion: partly supports*, *You agreed with the AI* or *Your judgement (the AI
   said …)*.
2. **The document, and where in it** the quote is (*paragraph 6 of 8*, or the page and paragraph in a PDF).
3. **The quote**, highlighted in its judgement's colour, with one sentence before and after it (on a phone, only the
   sentence before). A short heading that opens the paragraph (*Recommendations.*) shows as a small heading above
   it. An excerpt also read for another part says *also in part 1*; hover it to see your judgement there.

Cards that count come first. Cards you have judged sit back, with no fill and a dashed edge. A long list shows its
first 40 cards and draws more as you scroll; a line under the list says how many are shown (*40 of 120 excerpts*),
with *Show more*. Every card has the same row of actions:

| Action | What it does |
| --- | --- |
| **Agree** | Makes the AI's judgement yours, so it counts whatever the AI's certainty. A note at the bottom of the page says so, and whether the answer changed, with *Undo*. The button becomes **Take back**. On an excerpt a local model only made a suggestion for (*Awaiting manual review*, *The local model suggests: …*), *Agree* makes that suggestion your judgement; until then it counts for nothing ([Suggestions only](local-models.md#suggestions-only)). |
| **Not about this** | Sets the excerpt aside in one click: it moves under the cards, to the excerpts not about the hypothesis. *Undo* is offered. |
| **Judge differently…** | The other judgements (each saves at once, with *Undo*); a comment (saved when you press <kbd>Enter</kbd> or leave the field); and the sentence you mean when the AI highlighted the wrong one: select it in the excerpt and press *Use it*, or pick it from a list. The button reads *Edit judgement…* once you have judged, and *Judge this excerpt…* on an excerpt no AI may read. On such an excerpt, words you select are highlighted at once and saved with your judgement. |
| **more…** (at the end of the excerpt) | Opens the full excerpt the AI read, with three links: *Open the whole document at this place* (the quote highlighted, with *Back to the result* to return here), *the original file* (a PDF at its page, a text file with the quote highlighted, or a web page scrolled to the quote where the browser supports it), and *a highlighted copy* of the document with this hypothesis's judgements marked. Press *less* to fold it again. |
| **Details** | *Ask the AI to read this again* (this excerpt alone, with your comment as a hint; the card then shows the old and the new judgement, and your own judgement still counts), the certainty as a percentage, how the excerpt was found, and technical facts. |

When you judge an excerpt, the page stays where it is: only the card, the answer and the counts change. A judgement
that changed the answer says so once, under the answer, as *Just now: …*. An excerpt you mark *Not about this* moves
to the other list, and a note says where the card went.

> [!NOTE]
> A comment without a judgement stays a comment: it does not count as a review. Your judgement replaces the AI's in
> the answer and in the downloads, and the card still shows what the AI said.

**About another group** under a quote means the AI thinks the excerpt concerns another group, place or period than
your hypothesis (fully remote workers, for a hypothesis about hybrid work). Such an excerpt counts at most as partly
supporting. A quote that starts with "it" or "they" says what the word refers to (*"it" = green hydrogen*); when the
AI did not say, the card asks you to check: *The quote begins with "it": check what it refers to*.

The excerpts the AI found not about the hypothesis are folded under the cards, so you can check those too. Under a
part, *Add one of your notes* turns a note you made on a document into an excerpt you have judged
([Use a note as evidence](notes-and-log.md#use-a-note-as-evidence)).

### Looking further

A check reads only a handful of excerpts. Under the cards, two buttons read more:

- **Read more excerpts** reads the next excerpts that match the same words.
- **Search with other words** reads excerpts that contain words you type: documents often say "telework" where the
  hypothesis says "remote work".

New excerpts are marked *new*, and a *Just now* line under the answer says what was found. When everything that
matches has been read, the line above the buttons says so.

**Documents not read in this check.** Under the evidence, a small card counts the documents from which no excerpt was
read, in two groups. It is hidden when both are empty.

- *3 documents with the search words were never read in this check*: each has an excerpt with at least two different
  words of the hypothesis or its search words. *Read these* reads their best excerpts as a further search for this
  result, as for documents added since; your reviews are kept.
- *2 documents share no word with this hypothesis or its search words*: they may be off its topic, or say it in other
  words. *Search with other words* opens the box above.

*Which ones* lists the titles; each opens its document. Finding these documents needs no AI: ENLENS runs the keyword
search again with the check's own words. Theory documents, documents added since the check, documents with no
readable text and documents the check was limited away from are left out. A document never read is not a weak one,
and the count changes no answer. The Excel summary gives the first number as *Documents with the search words never
read*.

## Ask another AI model

This section says what has happened so far (what a second opinion found, or that no stronger model is set, with *Set
one in Settings*), then offers two buttons:

| | **Ask a stronger model** | **Get a second opinion** |
| --- | --- | --- |
| What it does | The stronger model that checks step up to reads every excerpt of this result again, once. | Another model reads the same excerpts on its own. |
| Can the answer change? | **Yes**: its judgements replace the first AI's. | **No**: it is shown for comparison only. |
| With Claude | The auditor, ENLENS's strongest Claude model ([Which model does what](models.md)): Opus, or Fable when switched on. | The auditor. |
| With local models | The stronger model set in Settings. | A second local model, chosen here or in Settings. Only one model is in memory at a time, so it takes a while. |
| What you see | A small mark beside the answer, such as **Supported** *at first: partly supported* (hover or click it for the models and how many judgements changed). Each changed excerpt shows both readings. | *Second opinion: …* on each card. *Next to review* goes first to where it differs. When it points to another sentence, you can choose *Highlight the quote of: the AI / the second opinion*. |

A stronger model also steps in by itself when an answer was unsure or was rejected twice
([Which model does what](models.md#the-model-of-each-kind-of-task)). Your own judgements stay and count either way.

## Notes and downloads

**Notes** on the result are saved as you type. **Download** has one button per file:

| Download | What is in it |
| --- | --- |
| *Excel (.xlsx)* | Three sheets. **Summary** has one row per hypothesis: the answer, the assessment in words, each part's answer, the documents on each side, the counted and uncertain excerpt counts, your reviews and changes, notes, the strictness, and every AI model used with what it did (for a methods section). **Excerpts** has one row per excerpt read: the judgement and who made it (you, a colleague, the AI or nobody yet), the AI's own judgement and certainty (or why no AI judged it), whether it counted, the quote and who chose it, the document and place, your comment, earlier judgements, any second opinion, and the full excerpt. **How these results were made** closes the workbook with the model and version details. |
| *Highlighted documents (.zip)* | Each document, with this hypothesis's quotes highlighted: green supports, amber partly, red contradicts. |
| *What you shared (.zip)*, *Whole project (.zip)* | The shared part of the project, for a colleague, or all of it, to move it ([Work together](together.md#project-zips)). |
| *NVivo, ATLAS.ti, MAXQDA (.qdpx)* | Every hypothesis, code, label and note of the project, for another program of qualitative analysis. |
| *CSV*, *JSON* (for programmers) | The same data, for scripts. |

At the foot of a result, *History of your judgements* lists the earlier states of your judgements, your comments and
the check's note, to compare with now and restore ([Earlier versions](notes-and-log.md#earlier-versions)). *Delete
this result* asks *Why? (optional, kept in the research log)*. *Technical details* holds a strictness slider for this
page only, the models and settings of the check, what each search looked for, and the AI's note on what it read.

A check still **waiting for Claude Code** shows only the waiting card (with *Start Claude Code*), the excerpts read so
far and your notes. The rest appears when the answer is in.

## The list of answers

Under the box on *Hypotheses* is the list of every hypothesis you have checked, with its answer and the excerpts that
count. Tags beside each say more: *part of a set*, *checked in 2 parts*, *3 to review*, *2 changed by you*, *has
notes*, documents added since, *2nd opinion differs: 2*, and the date. An answer a stronger model changed carries a
small mark (*was partly supported*). When counting the uncertain judgements too would give another answer, a line says
so (*If the uncertain judgements counted too: …*).

You can search the list, filter it by answer, and open any result. *Download all* gives every answer as *Excel
(.xlsx)* (a summary, every excerpt read, and the evidence map), *CSV (for programmers)* or *NVivo, ATLAS.ti, MAXQDA
(.qdpx)*. Two buttons act on all the answers shown:

- *Read the new documents for all 4* reads the documents added since each check, for every result that has some.
- *Get a second opinion for all answers* asks the second model to read every result's excerpts again, for comparison
  only.

### The evidence map

The *Evidence map* tab of *Hypotheses* shows all answers, or one set, as a grid: one row per hypothesis, one column per
document.

<img src="../images/manual/map.png" alt="The evidence map: a grid with a row per hypothesis and a column per document, each cell marked +, (+), − or ±" width="800">

| In a cell | Means |
| --- | --- |
| + | supports |
| (+) | partly supports |
| − | contradicts |
| ± | both |

Each cell gives the number of excerpts that count. The map flags answers that rest on one document, and documents
that **decide** answers (leaving them out would change those answers): read those most carefully. The download arrow
under each document's title gives you the document with its quotes highlighted.

**The documents behind no answer.** A document with no counted excerpt in any answer gets no column. The line under
the map says how many there are, and *Show them in Documents* opens the Documents list grouped by the answers behind
each document (*Group by: Answers behind them*; *Sort: Most answers* puts the busiest first). Once five hypotheses
are checked, the Documents list says the same in one quiet line. Such a document may be off your topic, or say it in
other words than your hypotheses; a search with other words tells you which. The count says nothing about how good a
document is.

---

Next: [Explore your documents →](explore.md)
