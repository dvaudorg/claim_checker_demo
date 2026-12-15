[Manual](../MANUAL.md) › How documents are read

# How documents are read

> **In short**
> - Before anything else, ENLENS turns each file into text and cuts it into passages. Search, codes, themes, concepts
>   and checks all read those passages.
> - What is not the document's own text (running heads, page numbers, author details, reference lists and the like) is
>   set aside, and tables and figures are kept apart from the passages.
> - The part of ENLENS that does this is the **reader**. Each document records which reader read it, and keeps that
>   reading until you move it to a newer one.

This page explains how a file becomes text. To see how one of your documents was read, and to put it right, use
[Look at how a document was read](reading.md). The method, written for a methods section, is in
[METHODS.md](../METHODS.md#reading-documents).

ENLENS has had eight readers so far. A document keeps the reading it was given until you move it
([Read with the new reader](reading.md#read-with-the-new-reader)), so every quote and judgement in it stays where it
is. The *Reading* panel names a document's reader by the ENLENS versions that had it, as in *Read by the reader of
ENLENS 0.18.1 to 0.19.0rc1*; this manual calls it by its number.

| Reader | The app says "read by the reader of ENLENS…" | What it reads |
| --- | --- | --- |
| 1 | before 0.15 | Every document added before ENLENS 0.15. |
| 2 | 0.15.0 | PDFs by their layout: columns, tables, what to set aside. |
| 3 | 0.15.1 to 0.17.1 | As reader 2, plus text files and books: running heads, page numbers, paragraphs and headings found from the text alone. |
| 4 | 0.17.2 to 0.18.0 | As reader 3, plus text files with one paragraph per line, and more of a Word file ([Reader 4](#reader-4)). |
| 5 | 0.18.1 to 0.19.0rc1 | As reader 4, plus ruled tables, tables over two pages, figures, and pictures in Word files and web pages ([Reader 5](#reader-5)). |
| 6 | 0.19.0rc2 to 0.20.3 | As reader 5, plus cleaner PDFs and documents in two languages ([Reader 6](#reader-6)). |
| 7 | 0.21.0rc1 to 0.21.0rc2 | As reader 6, plus interviews, short paragraphs, Word text boxes and some encodings in text files, Word files and web pages ([Reader 7](#reader-7)). |
| 8 | the newest | As reader 7, plus PDFs whose two columns do not line up, such as two facing pages on one PDF page ([Reader 8](#reader-8)). |

## What the reader does

This section describes the newest reader.

**A PDF.** The reader looks at where each line stands on the page. This needs the PDF layout reader (pdfminer), which
the one-line install brings; without it, ENLENS reads only the PDF's text layer, without columns or tables.

- **Columns** are read one after the other, not across, and a title or abstract set across the page comes first.
- **What is not the document's own text is set aside.** This covers running heads and footers, page numbers, line
  numbers in the margin, words inside charts and diagrams, and first-page publishing details (author names,
  affiliations, e-mail addresses and dates, labelled *author and article details*). It also covers *end notes*
  (acknowledgements, funding, conflicts of interest, data availability and licence notes), footnotes and the reference
  list. All of these stay visible in the document and in full-text search, but searches, codes, themes and checks do
  not read them, so themes do not form around journal names and checks do not read a funding note.
- **Tables are kept as tables**, with their caption, rows and cells. The reader finds them from the gaps between their
  columns and from the lines the PDF draws (a grid, or rules above, under the header and below). A table that runs on
  to the next page is one table, with its header row once. Tables are left out of the passages, because a table read
  as prose garbles a passage, and each table can be downloaded for Excel.
- **Figures are blocks of their own**: a chart drawn in lines and boxes, or a picture, with its page, its place on the
  page and the words inside it. Those words stay out of the passages. The figure's caption (*Figure 3. …*) is a block
  of its own and counts for checks like any paragraph.
- **Words are repaired**: a word cut at a line end is joined ("exam-ple" → "example"), a compound keeps its hyphen
  ("long-term"), words that ran together are split only where the document itself writes them apart ("ofthe" → "of
  the"), and ligatures (ﬁ, ﬂ), odd spaces and accents set apart from their letter are put right.
- **A passage is a paragraph.** Long paragraphs are cut into parts of about equal size, short ones are put together,
  and a heading starts a new passage with the text under it. Paragraphs are numbered the way quotes are cited: per
  page in a PDF (a heading with the text under it counts as one), and every block between blank lines in a text file.

**Word files, web pages and text files** get the same repairs, and their headings and reference list are set aside in
the same way. A Word file's tables are read row by row, with a table inside a cell read after the row that holds it.
Text in content controls (a cover page, a contents box, form fields) is read like any other text, and Word's own table
of contents is set aside as a book's is. Footnotes and comments are not read. A text box is read once, as a paragraph
of its own after the paragraph that holds it. A picture in a Word file or web page is kept by its alternative text, as
a block left out of the passages; the picture itself is not kept.

**Text files and books.** Many `.txt` and `.md` files are text copied out of a PDF by a converter: every running head
and page number is still in the text, while the pages, the headings and often the spaces between words are gone. The
reader finds them again by rules on the text alone, with no AI:

| It finds | How |
| --- | --- |
| Running heads and footers | They come back about once a page, next to a page break or at regular intervals ("Frontiers in Neurology 04 frontiersin.org"). A short one in capitals with its page number ("2 INTRODUCTION") is found from two pages, or from the contents. Answers that recur in an interview ("[P] Ja.") recur irregularly, in the middle of the text, so they stay, also when the interview has a blank line between every two turns. |
| Page numbers | Lines that are only a number, counting up a page apart. |
| Paragraphs and headings | A short line that ends a sentence ends its paragraph; a short line on its own is a heading. A Markdown file, web page or Word file that marks fewer than three headings gets its headings found this way too. |
| A book's parts | The table of contents (lines ending in page numbers that go up) is set aside, and its entries help find the chapter headings. Front matter before the first chapter (half title, other books by the author, copyright page, dedication, lists of figures) is set aside, but an abstract, summary or preface stays. Notes, bibliography, index, *About the author* and acknowledgements at the end are set aside; an index is also recognised by its lines ("archetypes, 112–116, 191"). |
| Damaged text | Text printed twice ("TTIISS ffiinnaall" → "TIS final"), ligatures broken by a space ("fi nd" → "find"), and, only in a file that lost many of its spaces, words run together ("peoplelivingwithdementia" → "people living with dementia"), using words the document itself writes apart and never splitting off word endings. |

## What each reader changed

Each new reader is offered only for the documents it would read differently; the preview of the move says what would
change ([Read with the new reader](reading.md#read-with-the-new-reader)).

### Reader 4

Reader 4 reads three things differently from reader 3; everything else reads exactly as before:

- **A text file with one paragraph per line**, as Word saves "plain text": no blank line between paragraphs, and each
  paragraph one long line. Reader 3 read such a file as a single paragraph, so every quote in it was cited as
  paragraph 1. Reader 4 takes each line as a paragraph. A file whose lines are wrapped to one width, or whose paragraphs have a
  blank line between them, reads as before.
- **A table inside a table's cell** in a Word file was read three times; reader 4 reads it once.
- **Text in a Word file's content controls** (such as cover pages, contents boxes and form fields, or custom XML) was
  silently left out; reader 4 reads it.

### Reader 5

Reader 5 reads every document as reader 4 does, except:

- **Tables found from their rules.** A table whose cells hold sentences, or whose numbers are aligned on the right, was
  read as paragraphs, because it has no clear gaps between its columns. Reader 5 also uses the lines and boxes the PDF
  draws, so such a table is found with its rows and cells, and left out of the passages.
- **A table over two pages** is one table: the table at the foot of a page and the one at the head of the next, with
  the same columns and width, are joined, and a header row repeated on the next page is kept once.
- **Figures.** A chart or a picture is one block, with its caption beside it, and its words no longer slip into the
  text around it.
- **Pictures in Word files and web pages** are kept by their alternative text.

The picture itself is never stored and never sent to an AI: the reading view draws it from the original PDF when it is
shown, so a large corpus does not grow. Left out on purpose: reading the text inside pictures (OCR of figures),
storing pictures, and tables or figures on scanned pages (pages with no text layer). Plain text files read as with
reader 4, so they are not offered reader 5.

### Reader 6

Reader 6 reads PDFs differently from reader 5, and documents in two languages of any kind; other Word files, web pages
and text files read the same. In PDFs:

- **Text a figure hides.** Some publishers (MDPI among them) make a figure by showing a window onto a whole draft page.
  The rest of that page is hidden, but its words are still in the file, and reader 5 read them: dozens of one-line
  "figures" between the lines of the real text, which broke every paragraph on the page into pieces. Reader 6 reads
  only what the window shows, so the figure is one block with its caption and the paragraphs are whole.
- **Publishing details after the text has begun.** Elsevier and others print the e-mail addresses, the DOI and the
  dates ("Received …", "Available online …") at the foot of the first page, after the introduction has started, and
  reader 5 read them as text. Reader 6 sets them aside as front matter: what stands at the foot of the first page in
  smaller type (a numbered note there is a footnote), and, on the first two pages, a short paragraph that starts with
  such a detail. A paragraph that is only a link or a DOI is set aside anywhere. "Received wisdom holds …" stays text.
- **The title, not the journal.** A journal's name printed larger than the title was taken for the title. When the
  name begins the first page's running head (as at Elsevier) and a title follows it, the name is now front matter, and
  a title over two lines is kept whole. A cover page that names only the journal (Taylor & Francis), or a title
  interleaved with a column beside it, can still give the wrong title.
- **Running heads beside a page number.** A running head with the page number at the other end of its line was found
  on only every other page; on the rest it read as text, often as a heading. Reader 6 finds it on every page, so a
  reference list or an end note that runs over a page is no longer cut by it, and a byline or date before the text (a
  newspaper article's "By …") is set aside with the front matter.

**A document in two languages.** In a document with at least a fifth of its text, and five paragraphs, in a second
language, reader 6 never carries a paragraph on from one language into the other. (Earlier readers took a Spanish
column that ended without a full stop, followed by an English one that started in lower case, for one paragraph.) It
also never puts short paragraphs of the two languages together into one passage. So *Keep only English*
([A document in two languages](reading.md#a-document-in-two-languages)) leaves the other language out entirely.

Only PDFs, and documents in two languages that have a passage holding both, are offered reader 6.

### Reader 7

Reader 7 reads text files, Word files and web pages differently from reader 6; PDFs read the same.

- **A line that comes back in an interview.** A line that came back about once a page was taken for a running head
  when it stood next to a blank line most times. In an interview typed with a blank line between turns, or a Word file
  or web page whose paragraphs are one line each, every line stands next to a blank line. So a question the
  interviewer asked now and then ("Could you tell me a little more about that?") was set aside as a running head and
  left out of searches, codes, themes and checks. Where a blank line stands between nearly every two lines, reader 7
  takes such a line for a running head only when it stands at a page break most times, or when a sentence runs on
  across it at least once, as a sentence does across a running head between two pages.
- **The cost of that change.** Text copied out of a PDF whose paragraphs run over several lines reads as before. But in
  a copy whose every paragraph is one line, a running head that never falls in the middle of a sentence can now stay
  in the text, and so can a header line repeated in an interview typed with a blank line between turns ("Interview 3 -
  confidential draft"). Use *All like this* to leave it out ([The reading view](reading.md#the-reading-view)).
- **Short paragraphs, one per line.** A text file without blank lines whose lines nearly all end a sentence, the next
  starting with a capital (survey answers, notes saved by Word as plain text), was read as one or two paragraphs when
  its lines were shorter than 160 characters, so every quote in it was cited as paragraph 1. Reader 7 takes each line
  as a paragraph, whatever its length. Text wrapped to one width, and text written one sentence per line with a blank
  line between its paragraphs, read as before.
- **A Word file's text box** was read twice (Word keeps the box and an older copy of it), joined to the last word of
  the paragraph that holds it. Reader 7 reads it once, as a paragraph of its own after that paragraph.
- **ISO-8859-2.** A Polish, Czech or Slovak text file or web page saved as ISO-8859-2 (Latin-2, used by older Unix and
  Linux tools), with no encoding named in it, was read as Windows-1250: ą, ś, ź, š, ž came out as ±, ¶, Ľ and the like,
  and those words could not be found. Reader 7 reads such a file as ISO-8859-2 when that clearly fits one language
  better, or when the other reading shows signs such as ¶ or ± inside words. A file saved as Windows-1250 or -1252
  (French, German, Spanish, or English with "µ" or "©") reads as before.
- **UTF-16 without a byte-order mark.** A text file saved as UTF-16 without its opening byte-order mark (the invisible
  marker that tells programs which encoding the file uses; rare, since Windows writes it) used to come out with an empty
  character between every two letters, so none of its words could be found. Reader 7 reads it as UTF-16.

A file that names no encoding leaves ENLENS to guess. A very short Latin-2 text, or one whose only such letters
ISO-8859-2 and Windows-1250 write alike, can still come out wrong; saving the file as UTF-8 settles it. For a file
that names no encoding, the document's *Reading* panel says which one was taken (*Read as: Windows-1250, a guess*), so
a wrong guess can be seen.

Text files, Word files and web pages read by reader 6 are offered reader 7. Whether one reads differently is known only
by reading it again, and the preview of the move says what changes. PDFs read by reader 6 are not offered it.

### Reader 8

Reader 8 reads PDFs differently from reader 7; text files, Word files and web pages read the same.

- **Two columns whose lines do not line up.** The reader recognises two columns when lines stand side by side across a
  gap. Earlier readers checked only for lines sitting on the exact same baseline, so they missed columns whose lines
  were staggered, such as two facing book pages printed side by side on one PDF page (common in theses and reports) or
  columns with different line spacing. Those pages were read straight across both columns, interleaving each column's
  lines. Reader 8 treats any two lines whose vertical boxes overlap as side by side, so it reads one full column and
  then the other. Single-column pages, and titles or abstracts spanning two columns, read as before.

PDFs read by reader 7 (or 6) are offered reader 8. Most of their pages read the same, and the preview of the move says
which change.

## Measuring how well ENLENS reads

`enlens measure` shows in figures how well ENLENS reads, with no AI. It makes small PDFs whose text it knows (one and
two columns, running heads, line numbers, front and back matter, a table, footnotes), reads them with each reader, and
reports the share of the words kept, the share of words that belong, whether they come in order, words run together
or broken apart, and leftover boilerplate.

When reader 5 or a later reader is measured, four more documents of known text are added: a table ruled in a grid with
sentences in its cells (g), a table with rules above, under the header and below (h), a ruled table over two pages
with its header repeated (i), and a chart with labels and a picture, each with a caption (j). The report then also
counts the tables, their rows and the figures found. Reader 5 read the six earlier documents exactly as reader 4 does,
and the new ones better:

| Document | Words that belong, reader 4 → 5 | Table or figure text left in passages | Found by reader 5 |
| --- | --- | --- | --- |
| (g) table ruled in a grid | 84.2% → 100% | 0 of 5 → 0 of 5 | 1 table (4 rows) |
| (h) rules above, under the header, below | 100% → 100% | 0 of 6 → 0 of 6 | 1 table (5 rows) |
| (i) ruled table over two pages | 97.3% → 100% | 1 of 42 → 0 of 42 | 1 table (41 rows; reader 4: 7) |
| (j) a chart and a picture, with captions | 93.0% → 100% | 5 of 6 → 0 of 6 | 2 figures |

Over the ten documents, the share of words that belong rose from 97.4% to 99.97%, and leftover running heads, notes
and table or figure text fell from 0.6 to 0. The words kept, their order, and words run together or broken apart
stayed the same.

| Option | What it adds |
| --- | --- |
| `--reader N …` | Measures only these readers (by default, all of them). |
| `--folder DIR` | Measures your own PDFs, each with a `.txt` of its true text beside it. |
| `--ws PROJECT` | How many of a project's quotes still find their place in each reader's text. The work is done on a copy, so the project never changes. |
| `--timings` | With `--ws`: how long reading, search, *Words that often appear nearby*, the keyword pass, the *Codes* page, key terms and themes take. |
| `--report FILE.md` | Writes everything to a report file instead of printing it. |

Each release carries this report as `validation-report.md`.

---

Next: [How two copies of a project come together →](how-two-copies-come-together.md)
