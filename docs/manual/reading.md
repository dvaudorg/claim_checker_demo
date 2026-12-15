[Manual](../MANUAL.md) › Look at how a document was read

# Look at how a document was read

> **In short**
> - A document's page shows its text the way ENLENS read it: what counts, and what was left out. *Leave out* and
>   *Restore* put it right, and the *Reading* panel says how well the document was read.
> - In a document printed in two languages side by side, *Keep only English* (or the other language) leaves the other
>   language out.
> - A document read by an older reader keeps that reading until you move it to the newest, one at a time or many at
>   once. Every result moves with its quote.

Before anything else, ENLENS turns each file into text and decides what counts as the document's own text. In a PDF
it follows the layout (columns, tables, figures); it sets aside running heads, page numbers, author details, notes and
the reference list; it repairs broken words; and it makes each paragraph a **passage**, the unit that search, codes,
themes and checks read. The part of ENLENS that does this is the **reader**. How it handles each kind of file, and what
each reader changed: [How documents are read](how-documents-are-read.md#what-the-reader-does).

> [!TIP]
> If you have the PDF of a text file, add the PDF instead: it reads better. The *Reading* panel tells you when a text
> file looks copied out of a PDF, when many of its words still run together, and when a PDF was read without its
> layout. The last happens when the PDF layout reader (pdfminer) is missing: the one-line install brings it, and a
> git copy needs the `pdfminer` extra ([From a git copy](install.md#from-a-git-copy-developers)).

## The reading view

<img src="../images/manual/reading-view.png" alt="A document in the reading view: its text with headings and page marks, and the Reading panel beside it" width="800">

A document's page shows its text the way the reader found it: headings, paragraphs, captions and tables, a mark where
each page begins, and, on each page, what was set aside, folded under *Left out of the text*. Point at a block of text
to see buttons under it:

| Button | What it does |
| --- | --- |
| **Leave out** | Searches, codes, themes and checks stop reading this block. It greys and folds away into the line *Left out of the text*, which lights up for a moment. |
| **Restore** | They read the block again. |
| **All like this** | On a short block that recurs (a running head, a page number): leaves out, or restores, every block that looks the same, numbers aside. One click removes a running head from every page. |
| **Text starts here** | On a block in the first third of the document: leaves out everything before it (a book's title pages). *Undo start* takes it back. |
| **Text ends here** | On a block in the last third: leaves out everything after it (notes, bibliography, index). *Undo end* takes it back. |
| **Excel** | On a table: downloads it. |

A heading goes with the text under it, and short paragraphs that share a passage go together. *Leave out* and
*Restore* then say how many blocks will go (*17 together*) before you press them. ENLENS remembers your choice by the
block's words, so it holds when the document is read again; *restored by you*, *left out by you* or *the text starts
here (you said)* stands beside the block. A block you restore before the start or after the end still counts.
Changing what counts makes keyword codes, key terms and themes out of date, as adding a document does.

**Figures.** A figure in a PDF shows its picture in the text, where it stands on the page. The picture is drawn from
the original PDF whenever it is shown, and never stored. Beneath it are its caption and **Open the page**, which opens
the *Page* panel at that page; the words inside the figure, if any, are folded under *Words in the figure*. Searches,
codes, themes and checks never read a figure. You can still *Leave out* a picture that is no part of the document (an
advert, a logo), which folds it away under *Left out of the text*, and *Restore* it. A picture in a Word file or web
page, or one whose PDF is no longer there, shows only its alternative text or its words, folded under *Left out of the
text*.

### The Reading panel

**Reading**, a panel beside the text, says how well the document was read: *Read well*, *Read, with something to
check* or *Read badly*. It gives the reasons (pages without text, text recognised from scanned pages, a garbled text
layer, most of the text set aside), how many pages had columns, what was repaired, the tables found, and how many of
its passages count (*Passages that count: 40 of 42*). *Show what was left out in the text* unfolds everything that was
set aside.

The list of documents marks the ones that need a look (*something to check in its reading*, *read badly*). Each
reason in the *Reading* panel leads to what it is about: **Look at the pages** opens the *Page* panel, and **Show what
was left out** unfolds the text set aside. When you have looked and the text is good enough for your work, choose
**Checked: it reads well enough**. The mark in the list goes away, and the panel says who checked it and when (*Undo*
takes it back). A new reading of the document asks again.

**Page**, beside the text, shows the page of the original PDF with every block the reader found outlined: a solid line
for what counts, a dashed line for what was left out. It follows the text as you scroll; click an outline to go to that
block. It is there for PDFs, and needs the OCR extra, which the one-line install has.

## A document in two languages

Some journals print each article twice, in the original language and in English, column beside column (a
**side-by-side translation**). ENLENS reads the columns one after the other, so it has every finding twice: search by
meaning finds both, a check may quote the other language, and codes and themes count each point twice.

When at least a fifth of a document's text is in a second language, the *Reading* panel says so, with the share of
each: *In two languages: English 52 %, Spanish 48 %*. **Keep only English** (or the other language) leaves the
paragraphs, headings and captions of the other language out of searches, codes, themes and checks. They stay in the
text, folded under *Left out of the text*, each marked *left out: Spanish (you kept English)*. **Count both again**
takes it back.

- ENLENS tells each paragraph's language by its common words, choosing only between the document's two languages. A
  paragraph in both (a title printed in both languages) and one whose language cannot be told (a name, a page number)
  still count. So does a short quotation in the other language inside the language you keep; a longer one, in a
  paragraph of its own, is left out with the rest of that language.
- Your own *Restore* or *Leave out* of a paragraph wins: restore a paragraph of the other language and it counts.
- The choice is kept with the document, so it holds when the document is read again. It travels to your colleagues
  as *Leave out* does: in a project with an owner, a Member's choice is a proposal. A colleague whose ENLENS is older
  than 0.19 keeps your choice but does not apply it: their copy reads both languages until they update.
- Readers older than reader 6 sometimes joined a paragraph of each language into one passage. Such a passage still
  counts, with the other language in it, and the panel says how many there are. Read the document with the new reader
  ([below](#read-with-the-new-reader)) to keep the languages apart
  ([what reader 6 changed](how-documents-are-read.md#reader-6)).

Changing what counts makes keyword codes, key terms and themes out of date, as adding a document does.

## Read with the new reader

A document keeps the reading it was given when it was added, even after ENLENS gets a better reader, so that no quote
or judgement moves without your say. The list of documents marks a document read by an older reader (*read before
0.15*, or *read by an earlier reader*). Its *Reading* panel offers **Read with the new reader**; clicking the mark in
the list opens the panel with the preview already started. It is offered only where the new reader would read that
kind of document differently ([which documents](how-documents-are-read.md#what-each-reader-changed)), and the preview
says what would change.

```mermaid
flowchart LR
    A["Read with the new reader"] --> B["ENLENS reads the file again<br/>and shows what would happen<br/>(nothing changes yet)"]
    B --> C{"Move it to<br/>the new reader?"}
    C -- yes --> D["All in one step:<br/>each result follows its quote<br/>to the same words in the new text"]
    C -- no --> E["Nothing changes"]
```

The preview says how many of your results find their place in the new text, and which do not. Results here means a
check's judgements and yours, codes and your reviews of them, themes, references, your notes and highlights, and the
blocks you left out or restored. **Move it to the new reader** then does everything in one step, or nothing at all:

- each result follows its quote to the same words in the new text, and a check keeps the excerpt it showed; a note
  follows its words the same way, never to the same words in another part of the text;
- a block you left out or restored, and where you said the text starts or ends, hold for the new reader's blocks that
  have the old block's text, even where the new reader divides the text differently;
- keyword codes, key terms and the document's search index are made again;
- work about the document still waiting for the AI is asked again;
- a set of themes is marked out of date where its passages changed;
- what cannot be placed is kept without a place in the text and listed; its check marks it *no place in the new
  reading*.

The move needs the original file, unchanged, and no task about the document out with Claude Code. While other work of
the project runs (documents being added, a round of the shared folder), the move waits its turn: *Queued: starts when
… has finished*, with *Cancel*. In a project shared with colleagues the document stays one document: each copy keeps
the reading it has, and a colleague's results are placed on yours by their words. In a project with an owner, a
colleague's move is a proposal; once the owner accepts it, every copy moves
([The owner and proposals](together.md#the-owner-and-proposals)).

### Several at once

Above the list of documents, **Read all 12 with the new reader** (or **Read the 3 selected with the new reader**,
when you tick some) first tries the move without changing anything. Each file is read again, and ENLENS says how many
documents move cleanly (every result finds its place) and how many results would lose their place, in which
documents. Then you choose:

- **Move the 9 that move cleanly.** The others are left as they were.
- **Review the 5 results without a place.** One list of all of them, grouped by document, each with its quote and
  what it belongs to. **Move anyway** moves those documents as well. Each such result is kept as a record that points
  at no words in the text (as when you move one document from its own page), and the move is written in the research
  log.
- **Review next** opens the documents that would lose results one at a time, each at its *Reading* preview.

A document that cannot be read again now (its file is missing or changed, or Claude Code is working on it) is listed
with the reason and left as it was. When the move ends, one line says how many documents moved and how many results
went with them, and a short table lists the documents with results that have no place (with *Review*). You can keep
working meanwhile, or stop the move: documents already moved stay moved.

To see in figures how well each reader reads, without AI, use `enlens measure`
([Measuring how well ENLENS reads](how-documents-are-read.md#measuring-how-well-enlens-reads)).

---

Next: [Your bibliography →](bibliography.md)
