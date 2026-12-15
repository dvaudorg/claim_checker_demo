[Manual](../MANUAL.md) › Explore your documents

# Explore your documents

> **In short**
> - The places in the sidebar's **Explore** group show what your documents say and where, before you check anything
>   or alongside it.
> - Search, key terms, the codes found by keywords, the glossary and themes need **no AI**. The AI only adds readings
>   on top, and each of them quotes the text and is checked against it.
> - Every line, code and theme leads to the document, opened at the place it comes from.

| Place | What it shows | Does it use AI? |
| --- | --- | --- |
| [Search](#search) | Every place your words occur, with the words around them; phrases, words near each other, other forms of a word; Excel or CSV | No |
| [Codes](#codes) | Which codes each document addresses, how much and where, with the words, quote or reason behind each | Keywords first; the AI confirms if you ask |
| [Concepts](concepts.md) | A glossary of the terms the documents use, grouped into concepts, and where each one appears | Optional |
| [Themes](#themes) | What the documents are about, by document and by code; rename, merge, move, remove | Optional, for names |
| [A document](#in-a-document) | Its codes, key terms, references ("it", "they"), a search within it, a highlighted copy, and how it was read | Only to follow references |

## Search

<img src="../images/manual/search.png" alt="The Search page: the number of places found in each document, then one line per place, with the searched words marked and the words before and after them" width="800">

Search lists every place your words occur. It shows first how many places each document has, then one line per place,
with the words before and after it (a **concordance**).

| You want | What to do |
| --- | --- |
| Any of the words, all of them in one passage, an exact phrase, or words near each other | Choose it under *Find*. For *the words near each other*, set how many words apart they may be. In a phrase search, words you type outside the "quoted phrase" must also be in the passage. |
| Other forms of a word too ("price" also finds "prices") | This is the default; tick *exact words only* to turn it off. Forms the search did not include are listed under the count (*Other forms in the documents, not included*), and one click adds one. |
| To widen the search from what you see | Click a word in a line to add it. <kbd>Shift</kbd>-click it to make a phrase with the words you searched for. |
| To see patterns | Sort the lines by document, by the words before or by the words after. |
| The words around your search | *Words that often appear nearby* lists the words close to the places found, the most frequent or the most typical first; point at one for both figures. Within one document or code, "typical" is measured against its own passages. |
| To test what a line says | *Check this* on the line takes it to *Hypotheses*, where you can check it. |
| A list to keep | Download every line for Excel or as CSV. |

Every searched word is marked in the lines. Each line shows its document's title; point at the title to see the place
(page and paragraph of the original), and click it to open the document at those words. Search looks in **passages**,
the stretches of text ENLENS reads as one unit: a paragraph, up to about 1,100 characters
([How documents are read](how-documents-are-read.md)).

**Search by meaning** also finds passages that say the same thing in other words. Its tick box (*search by meaning*)
sits above the results, and it needs an embedding model:

- With no model chosen, the box stays off, and a line under the search box leads to *Settings → Documents*.
- With a model chosen but the project not yet fully prepared for it, the Search page says how much is covered and
  offers *Set up search by meaning*. This is the same job as on the Documents page, and runs once per project: while
  it runs you see its progress instead of a second button. When it ends you can tick the box at once, without
  reloading the page.

## Codes

<img src="../images/manual/profile.png" alt="Codes, By document: a grid of documents against codes, showing how much each document addresses each code" width="800">

*Codes* has two views, chosen under the page title: *By document* and *Codebooks*. *By document* shows which codes of
a codebook each document addresses, how much and where. The codebook is the 169 SDG targets by default; you can
switch to the 17 SDG goals or to a codebook of your own ([Make your own codebook](codebooks.md)).

1. **Keywords first.** When you add documents, ENLENS finds candidate codes in seconds from each code's keywords (and
   by meaning, if you have an embedding model). These are **provisional** codes.
2. **The AI confirms, if you ask.** Under *Let the AI read the passages*, *Label N passages* has the AI read each
   passage that has a candidate code and say which codes really apply: as the passage's main topic or as a mention,
   and, for the SDGs, whether the passage says it helps or hinders the aim. Each label comes with a quote and a
   reason. Afterwards ENLENS says how many keyword codes the AI confirmed, how many it did not, and how many it added.
3. **You decide.** In a document, the *Codes* panel shows every code with its passages and the quote and reason, or
   the words that found it (highlighted in the text). You can agree, change how a code applies, reject it (with
   *Undo*), or add a code of your own. Your labels always count: a keyword label you agreed with or changed stays,
   even after the AI has read the passage.

The grid counts by code or, with *Count by*, by group (for the SDGs, the goals). Click a cell to open the passages
behind it. A long grid draws its first documents at once and the rest as you scroll down (or press *Show more
documents*). *Technical details* shows the model, its exact version (digest), the prompt and the seed, and warns
when they differ from the last run.

When a codebook has changed, a notice above the grid says how: codes or keywords changed since the keyword pass
(*Find the codes again* takes seconds), codes were reworded after the AI labelled with them, or labels of removed
codes are waiting and not counted. *Open the codebook* goes to its editor
([What happens to labels](codebooks.md#what-happens-to-labels)).

## Concepts

*Concepts* gathers the terms your documents use into a glossary, groups wordings that mean the same thing into
concepts, and draws a map of the concepts that are mentioned together. It has a page of its own:
[Concepts and the concept map](concepts.md).

## Themes

<img src="../images/manual/themes.png" alt="The Themes page: a list of themes, each with its key terms, its size and the documents it comes from" width="800">

*Themes* groups the passages of your documents by what they are about. Each theme shows its key terms, its size, the
documents it comes from and the passages that represent it best. Grids show the themes by document and by code. The
same documents and settings always give the same themes: ENLENS groups the passages by their embeddings (or by their
terms, without an embedding model) using a clustering method called spherical k-means. A small project gets fewer
themes than you ask for: about three passages a theme at least.

- **Rename, merge, move passages.** Your edits are kept. When you find the themes again with the same settings after
  adding documents, each edit follows its theme by the passages they share, and stays behind when no new theme has them.
- **Names.** *Name the themes* has the AI give each theme a name and a short description, with quotes that are
  checked against the text.
- **History.** On a set of themes, *History* lists its earlier versions, to compare and restore
  ([Earlier versions](notes-and-log.md#earlier-versions)). Removing a theme or a set asks *Why?* for the research log.
- **Remove.** Remove a theme that is no use to you (running heads, reference lists, a topic outside your question).
  Its passages are then left out of the themes, the grids and the downloads. It waits under *Removed themes* at the
  foot of the list, where *Bring it back* undoes it.
- **Remove and find a new theme** does the same and also looks for a new theme in its place, on this computer and
  without AI.

<details>
<summary>How <i>Remove and find a new theme</i> chooses</summary>

Among the passages that fit their own theme least well, it looks for a group that sits closer to a new centre than to
the theme it is in, and moves that group into a new theme named by its key terms. The themes it takes passages from
keep their names. It never takes passages that are closer to a theme you removed, so the removed theme does not come
back under another name. The new theme says which theme it replaces and where its passages come from; remove it too
to find another. Removals and new themes belong to that set of themes only.

</details>

## In a document

A document's page shows its text as the reader found it ([Look at how a document was read](reading.md)), with panels
beside it:

| Panel | What it does |
| --- | --- |
| **Codes** | Every code with its passages ([Codes](#codes)). |
| **Key terms** | The terms that set this document apart from the others; point at one to underline it in the text. |
| **References** | *Follow the references* has the AI read the document up to three passages at a time and link words such as "it", "they" or "the study" to the name they stand for. Select a name in the text to see every later mention of it. |
| **Search** | A search within this document only. |
| **Notes** | Your highlights and notes on this document's words ([Highlights and notes](notes-and-log.md#highlights-and-notes)). |
| **Reading**, **Page** | How well the document was read, and the original page beside the text ([The reading view](reading.md#the-reading-view)). |

*Download a highlighted copy* gives you the PDF with highlights for the judgements, codes, concepts or references you
choose, and a note listing any quote it could not place. With the PDF layout reader the highlights are exact boxes;
without it, whole lines; on scanned pages ENLENS uses text recognition. A document that is not a PDF comes as an HTML
copy.

*Rename…*, on the document's page or in its row on the Documents page once you open the row, gives the document a
title of your own. ENLENS uses it everywhere in the project: the Documents list, results, Search, the bibliography and
exports. The title stays when the bibliography links the document to a work or a new reading finds another title;
*Use the title it had before* gives back the work's title or the one read from the file. The file, its text and every
result stay as they were, and the research log notes the change. In a shared project the new title is in your copy
only.

### Theory documents

Some books and papers are the lens you read your material through (a theory of practice, a systems text), not
evidence about your field. Mark such a document as **theory**: on the Documents page, open its row and, under *Role*,
choose *Mark as theory…*; or, on the document's page, choose *More* › *Mark as theory…*. A small *Theory* tag then
stands beside its title.

A theory document is still read, searched, opened and noted like any other. It is **left out** of the themes, the
labelling with codebooks, the excerpts a check reads, key terms and the glossary's counts, and therefore of the
evidence map. ENLENS never guesses this mark: you set it. A study that *uses* a theory is still evidence. If you limit
a check to the theory document by hand, the check still reads it.

Marking or unmarking a document changes no result by itself. The document's page lists what was made with it in (sets
of themes, codebook labels, checks), with links to make each again without it; you run a check again from its own
page. *Mark as evidence* takes the mark back. In a shared project the mark travels like *Leave out*: the Owner's or a
Co-owner's mark holds at once, and a Member's is a proposal ([Roles in a shared project](roles.md)). A theory can also
be the start of a codebook ([Make one](codebooks.md#make-one)).

**Many documents at once.** On the Documents page, tick the documents, then choose *Role* in the bar at the foot of the
window: *Evidence*, *Theory* or *Working document*. A role that every ticked document already has is greyed out.
ENLENS asks once, then marks them all; *Undo* in the message gives each document back the role it had. The research
log keeps one entry naming the documents. A *Non-scientific* mark is not changed. In a shared project, each
document's mark travels as a single mark would, so a Member's marks are proposals.

### Working documents

You can keep your own drafts or notes in the project, beside the documents you study. Mark such a file as **your
working document**: on the Documents page, open its row and, under *Role*, choose *Mark as my working document…*; or,
on the document's page, choose *More* › *Mark as my working document…*. A *Working document* tag then stands beside its
title. A colleague's or another author's draft that you study is evidence, not your working document.

A working document is read, searched, opened, noted and labelled with your codebooks like any other, but it is **never
a source**. It is left out of the themes, the excerpts a check reads, key terms, the glossary's counts and the
evidence map. Its codes show on its own page and in a row of their own at the foot of the *Codes* grid, never in the
corpus's counts, so you can compare what your draft covers with what the corpus covers.

To check one of its claims against your documents:

1. Select the sentence in the working document's text and choose **Check against the corpus**.
2. *Hypotheses* opens with the words filled in. Turn them into the claim you want to check, then press *Check*.

A line above the box says that the check will be listed on the document's page, and who will read the words. That
depends on the document's own AI setting:

- *Claude may read it*: the AI you chose, as for any hypothesis.
- *Only a local AI*: only a local model on this computer reads the words and the excerpts they are checked against;
  Claude reads none of them. Without a local model, you judge the excerpts yourself. With Claude Code as your AI, the
  hypothesis is checked as written, without splitting it into parts or adding other search words.
- *No AI*: no model reads the words. ENLENS finds the excerpts by the words as written, and you judge them.

A check started from a document marked *Only a local AI* or *No AI* is not shown to a Claude chat connected to
ENLENS. The document's page lists every check started from it, newest first, each with its current answer (the first
eight; the others under *and N more checks*), and each check's page links back to the document. The check remembers
the document, not the sentence. If you type several lines into the box, they are a list of hypotheses, which is not
tied to the document.

A document has one role: evidence, theory or your working document. In a shared project the working-document mark
travels like the theory mark. Everyone in the team needs ENLENS 0.19 or later: an older version reads a working
document as evidence.

### Non-scientific documents

A news article, a press release, a company brochure or a blog reports no method or data of its own. Mark such a
document as **non-scientific**: on the Documents page, open its row and, under *Scientific*, choose *Mark as
non-scientific…*; or, on the document's page, choose *More* › *Mark as non-scientific…*. A newspaper icon then stands
beside its title in the list.

Unlike a theory document, a non-scientific document stays in the themes, the codebook labels, the excerpts a check
reads and the key terms. Its excerpts are still read and judged, and are shown with *Not counted: non-scientific*, but
**no judgement of them counts in an answer**, not even yours:

- If only non-scientific documents support a hypothesis, its answer is *No scientific evidence found*.
- Beside a scientific study they change nothing: a study that partly supports a hypothesis and a press release that
  fully supports it give *Partly supported*.
- The assessment under the answer says what the non-scientific documents say, and what the answer would be if they
  counted.

This mark, unlike the theory mark, **changes answers at once**. The dialog says how many checks read the document.
Afterwards, the document's page lists each of those checks with its answer now and its answer if non-scientific
documents counted (or *counted in this check (set on the hypothesis)*, see below). *Count as scientific* takes the mark
back. A document can be both theory and non-scientific. ENLENS never sets this mark by itself. Do not mark documents
that are your material: when you study what newspapers or companies say, they are your evidence. In a shared project
the mark travels like *Leave out*.

**When they are the material of one hypothesis.** Some hypotheses are about what newspapers, blogs or companies say
(*Local newspapers framed the plant as a job engine*), so for them these documents are the evidence. Under the answer
of such a hypothesis, turn on **Count non-scientific documents in this check**:

- The answer then counts them like any other document, for every part of the hypothesis, and changes at once. Every
  other check still leaves them out.
- The page, the assessment under the answer and the Excel download say plainly that they count here and why, with
  the answer the check would have without them. Their excerpts read *Non-scientific, counted here*.
- While the switch is on, a field under it holds the reason. The usual reason is *they are the material this
  hypothesis is about*; type your own and choose *Save reason*, or empty the field to go back to the usual one.
- The research log keeps every change of the switch, with the answer before and after, and every change of the
  reason.
- The switch appears only where the check read a non-scientific document.

<details>
<summary>The switch in a shared project</summary>

The switch travels with the check, as the check's note does. Anyone in the team may turn it on or off. When the check
is a colleague's, a line under the switch says so, and your change reaches their copy beside theirs, as a sync-clash
copy. When a colleague's change reaches your copy, *What came in* on *Team* › *Activity* (and the report of a zip you
bring in) says who changed which check, their reason, and what it did to the answer in your copy, for example *its
answer here is now Supported by your documents; without them it would be No scientific evidence found*. Everyone in the
team needs ENLENS 0.19 or later: an older version keeps the setting but ignores it, so its copy still leaves the
documents uncounted and does not mention the change.

</details>

**A suggestion from your bibliography.** If your [bibliography](bibliography.md) lists a document's work as a kind
that is usually not scientific (a newspaper or magazine article, a press release, a blog or forum post, a web page, a
podcast or a broadcast), the document's page and its row on the Documents page show one quiet line: *Your bibliography
lists this as a newspaper article. Mark it as non-scientific?* *Mark* opens the usual dialog; *No* leaves the document
as it is, and the research log keeps your answer. Nothing is marked by itself, and theory and working documents are
never suggested. Grouping the Documents page by *Scientific or not* lists the suggested documents together.

In a project with an owner, a *No* from the Owner or a Co-owner holds in every copy; a Member's *No* hides the
suggestion in their own copy only. Whoever said *No* can take it back on the document's page with *Suggest again*,
and the Owner and Co-owners can take back anyone's.

**On the evidence map** a non-scientific document has a column too. What it says is drawn with an unfilled symbol and
a dashed edge (*Non-scientific: read, not counted*). It changes no answer, count or colour of the map, and on the
Documents page it still counts among the documents *Behind no answer*. In a hypothesis that counts non-scientific
documents, its cells are drawn like any other. The Excel summary gives the answer counting them (filled in where it
differs) and says whether the hypothesis counts them.

## Quick look

*Quick look at one document* (on the Overview and on *Manage projects*) reads a single file into a temporary project
and opens it at its key terms, so you can search it and see its codes and references straight away, without setting
up a project.

- **Who may read it with AI.** A quick look does not ask, so the document is marked *Only a local AI*. If you keep it
  as a project, ENLENS asks then, and your answer applies to this document too, unless you have changed the
  document's own setting meanwhile.
- **Keep or discard.** A banner offers *Keep as a project* or *Discard now*. Otherwise ENLENS moves the quick look to
  the trash folder after 7 days. While work on it is still running, it waits until that work has finished, and
  *Discard now* asks you to stop the work or wait.
- **Codebooks.** A quick look opened while a project is open can use that project's codebooks without changing them;
  the labels it makes stay in the quick look.

## For NVivo, ATLAS.ti and MAXQDA

*NVivo, ATLAS.ti, MAXQDA (.qdpx)* downloads the project in the REFI-QDA exchange format, which these programs open. You
find it beside *Download all* on the Hypotheses page, beside *Excel* on the Codes page, and among a result's downloads;
on the command line it is `enlens export-qdpx`. The file holds:

- every document as plain text, without the blocks left out of the reading;
- each codebook with its labels, with your own codebooks' codes carrying their definitions;
- each hypothesis as a code, with *Supports*, *Partly supports* and *Contradicts* under it;
- the labels and judgements that count, as codings on their quotes. Each coding names whose decision it was: you (by
  the name in Settings), or "ENLENS AI" with the model's name, so you can tell them apart in the other program;
- your notes and highlights as memos on their words, and the research log as one memo.

The file holds your private work too, so it is for your own analysis, not for a colleague. To download a codebook
alone, use *Download as .qdc* on the codebook's page. No AI is used, and nothing leaves the computer.

## For FlexiConc and the Cross-Doc SDG Explorer

*For FlexiConc / Cross-Doc* on the Projects page (on the command line, `enlens export-flexiconc`) downloads the project
as one SQLite file in the FlexiConc layout used by the Cross-Doc SDG Explorer: the documents, their sentences with
their codes, reference chains, theme clusters and, if you have an embedding model, the embeddings.

<details>
<summary>Where the parts of the Cross-Doc SDG Explorer went</summary>

The explore pages replace the Cross-Doc SDG Explorer, one of the two tools ENLENS grew out of.

| Cross-Doc | ENLENS |
| --- | --- |
| Single-document concordance (AND / OR), token strip | Search (any / all / phrase / near), across all documents or one |
| SDG classifier, dual consensus | Codes: keywords and meaning first, then the AI confirms with a quote and a reason |
| Explainability (integrated gradients, span masking, keyphrases) | Key terms per document and passage; the words and reason behind every label |
| Coreference (fastcoref, LingMess) | References in a document (the AI follows "it" and "they"); checks say what a quote's "it" is |
| Global coreference (trie) across documents | Concepts: one concept followed across every document, with its wordings |
| SciCo clusters, communities and summaries | Themes, named by the AI with checked quotes |
| `pdf_highlight_post.py` | Highlighted copies of a document, an answer, or a column of the evidence map |
| FlexiConc SQLite | *For FlexiConc / Cross-Doc* on the Projects page, `enlens export-flexiconc` |

</details>

---

Next: [Look at how a document was read →](reading.md)
