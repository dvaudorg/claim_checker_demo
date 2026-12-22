[Manual](../MANUAL.md) › Your bibliography

# Your bibliography (Zotero)

> **In short**
> - *Bibliography* (a view of *Documents*, a tab under the page title) puts your Zotero library, one collection, or works you choose
>   next to the project's documents.
> - It answers three questions: which works do I have, which do I still need to find, and which documents are not in
>   my bibliography?
> - It uses no AI, and Zotero is only read, never changed. Nothing goes over the internet unless you press *Check for
>   retractions* (see below).

<img src="../images/manual/bibliography.png" alt="The Bibliography page: four tiles and the start of one list" width="800">

## Bringing it in

ENLENS reads Zotero from the Zotero app on this computer. It needs **Zotero 7 or later, open**, with *Settings →
Advanced → Allow other applications on this computer to communicate with Zotero* ticked once. No Zotero account or
key is needed.

1. Choose the library (*My Library*, or a group library), a collection (or *The whole library*), and whether its
   subcollections come along.
2. Press *Bring in the bibliography*.

**Only some works, even one?** Tick *Choose the works one by one*. A list of the library's works appears (or of the
collection chosen above), searched by title, author or year as in Zotero's own search box. Tick the works you want:
they stay ticked while you search or switch collections, and stand above the list (click one to leave it out). Then
press *Bring in 1 work* (or *2 works*, and so on).

The page says plainly when Zotero is not open, does not allow it yet (with the box to tick), or is too old.

**Without the Zotero app**, *Use an exported file instead* takes a file exported from Zotero (right-click a collection
→ *Export Collection…*: BibTeX, RIS, CSL JSON or CSV) or from Mendeley, EndNote and other reference managers (BibTeX
or RIS). With Zotero's CSV and BibTeX, the paths of the files Zotero keeps come along too.

## The four lists

Four tiles at the top count them and open each one. A fifth, *Mixed*, is there when there is something in it.

| Tile | What is in it | What you do |
| --- | --- | --- |
| **Please confirm** | A work that seems to be one of your documents, side by side with the document, the place where its title stands highlighted, and what was found (*Found on page 1: the whole title, the author Lindqvist, the year 2025*). | *Same work* links them. *Not the same*: the pair is never proposed again. *Confirm all* takes every pair at once. |
| **To find** | The works without a document, with their authors, year, type, where they were published, a DOI link, their web address and *Open in Zotero*. | *Download the list*: your to-download list as a spreadsheet. *Add these files to the project* (below). *Link a document* says by hand which document a work is. |
| **Linked** | Each work with its document, and how they were linked: *Same file*, *Same DOI*, *You confirmed it*, *You linked it*, or a colleague's name (*Ben confirmed it*). | *Unlink* undoes a link for good (*Undo* in the message brings it back). *Clear my decision* takes your own decision back, in your colleagues' copies too: a colleague's then counts, else what ENLENS finds itself. |
| **Not in the bibliography** | The documents no work is linked to. | Add them to Zotero and press *Update from Zotero*, or *Link to a work* by hand. |
| **Mixed** | Shown in a team only, when people decided differently about a work and a document: who said what, and whose decision counts in your copy (yours where you made one, else the latest colleague's). | *Same work*, *Unlink* or *Clear my decision*. A colleague's decision is theirs: you answer it with yours. |

**Add these files to the project.** When Zotero keeps a file (a PDF, a saved web page, a Word file) for works still to
find, a card offers to add them. They are read where Zotero keeps them (nothing is copied), after you say who may read
them with AI (the project's choice is preselected), and each is linked to its work. When a work has several files,
the real document is added: its PDF first, then a Word file, then a text file, and a saved web page (Zotero's
snapshot of a landing page) only when nothing else can be read.

**A linked document takes its work's title** everywhere in ENLENS: in the Documents list, on the document page, in
Search, in a check's excerpts and in the exports. When the file's own title says something else, the document page
shows it too (*Title in the file: …*), and it comes back when no work is linked any more. The document also shows its
reference (*Verhoeven and Okafor (2025)*) in the Documents list, and on its page with its DOI and *Open in Zotero*.

<details>
<summary>How works and documents are matched</summary>

| Link | When |
| --- | --- |
| *Same file* | A file Zotero keeps for the work is the very file you added (by its checksum). |
| *Same DOI* | The document prints the work's DOI on its title page or in its file name. |
| Proposed (*Please confirm*) | The work's title stands on the first pages of the document, with an author or the year (the reference list of a short document is not read as its first pages); or the document only mentions the work's DOI somewhere on its first pages (it may cite the work). A work with neither author nor year (Zotero often saves a *Web Page* that way) is proposed when its title is long (six words that count or more) and stands whole on the document's title page. |

**What the matching does not do.** A scanned PDF without a text layer has no title to find until text recognition has
read it. The same title in different years (an annual report) is told apart by the year printed nearest the title;
when both are close, both pairs are shown for you to choose. A book and one of its chapters, or a translation, are at
best proposed. A document that only cites a work is not taken for it: the title must stand on its first pages as a
title, not as words spread over them.

</details>

## Keeping it up to date

- **Update from Zotero** reads the same collection again, or the same chosen works. A work deleted from Zotero goes,
  and a title edited in Zotero follows. With chosen works, a work newly added to Zotero does not come along: choose
  it.
- **Use another collection or file** replaces the bibliography. For chosen works it is called *Choose other works or a
  file*, and the works you chose last time start ticked, so adding one more is one tick away.
- **Your decisions are kept** for every work that is still there, even when it comes from another source (matched by
  its Zotero key, else its DOI, else its title and year).
- **Documents you add later** are matched as they come in: the message after adding says how many were linked and how
  many wait for you.
- **Remove the bibliography** takes the works and links out of the project. Your documents and Zotero stay as they
  are.

## Retractions and corrections

*Check for retractions*, under the lists' choice, asks [Crossref](https://www.crossref.org) whether any of your works
has been retracted, corrected or flagged with an expression of concern. Crossref's records include Retraction Watch's
list and the notices publishers file.

- **It runs only when you press the button.** The page says when you last checked.
- **Only DOIs are sent, and for a work without one, its title.** A work with no DOI is looked up by its title, its
  first author's family name and its year, and only if it is a published kind of work (an article, book, chapter,
  conference paper, report, thesis or preprint) with a title of at least three words. No name, no email address, no
  project name. The request says only that it comes from ENLENS and its version.
- **It follows each document's AI setting.** A work whose document is marked *No AI* is not looked up. A work with no
  document is. A work linked to one of your own drafts (a *working* document) is left out too. A document that has
  no DOI and no work in the bibliography is never looked up by its title: the title may be a file name or a private
  draft.
- **It is off under local-only.** The page says so and nothing is sent.
- **A warning stands under the title of each work with a notice**: *Retracted* is the serious one. *Corrected* and
  *Expression of concern* are milder. Hover over it for the notice's date and DOI.
- **Excerpts say it too.** In a check's results, an excerpt from a document whose work has a notice shows a small
  warning beside the document's title, so you read the notice before relying on it.

- **A match by title is shown, so you can check it.** Under the warning, *Found by title* names the work Crossref
  matched (its title, year and DOI as a link). ENLENS accepts a match only when the title is (all but) the same, the
  year is within one and the first author is the same, and only one work fits. If it is another work, press *Not this
  work*: the notice is hidden, and the lookup does not propose that DOI for this work again. *Undo* in the message
  brings it back.

A lookup changes no result and no judgement. `enlens retractions <project folder>`
shows what the last check found; add `--check` to look up now.

ENLENS talks to Zotero only through the Zotero app's own connection on this computer (`127.0.0.1`, port 23119), never
through Zotero's servers. The works' details stay in the project; nothing about them is sent to Claude.

---

Next: [Work together →](together.md)
