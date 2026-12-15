[Manual](../MANUAL.md) › Your bibliography

# Your bibliography (Zotero)

> **In short**
> - *Bibliography*, a tab of the *Documents* page, sets your Zotero library (or one collection, or works you choose)
>   beside the project's documents.
> - It answers three questions: which works do I have, which do I still need to find, and which of my documents are
>   not in my bibliography?
> - It uses no AI, and it only reads Zotero, never changes it. Nothing goes over the internet unless you press *Check
>   for retractions* ([Retractions and corrections](#retractions-and-corrections)).

<img src="../images/manual/bibliography.png" alt="The Bibliography page: four tiles and the start of one list" width="800">

## Bringing it in

ENLENS reads your library from the Zotero app on this computer, not from Zotero's website. You need **Zotero 7 or
later, open while you bring the library in**, and, once, the box *Settings → Advanced → Allow other applications on
this computer to communicate with Zotero* ticked in Zotero. No Zotero account or key is needed.

1. Choose the library (*My Library*, or a group library), a collection (or *The whole library*), and whether its
   subcollections come along.
2. Press *Bring in the bibliography*.

**Only some works, or just one?** Tick *Choose the works one by one*. A list of the works in the library (or in the
collection chosen in step 1) appears, with a search box that finds works by title, author or year, like Zotero's own.
Tick the works you want. They stay ticked while you search or switch collections, and are listed above the search
results; click one there to untick it. Then press *Bring in 1 work* (or *2 works*, and so on).

If Zotero is not open, does not yet allow other applications (the page shows which box to tick), or is too old, the
page says so.

**Without the Zotero app**, press *Use an exported file instead*. It takes a file exported from Zotero (right-click a
collection → *Export Collection…*, as BibTeX, RIS, CSL JSON or CSV) or from Mendeley, EndNote and other reference
managers (BibTeX or RIS). Zotero's CSV and BibTeX exports also say where Zotero keeps each work's files, so those
files can be added later in one go.

## The four lists

ENLENS sorts every work and document into one of four lists. Four tiles at the top of the page show how many each
list holds; click a tile to open its list.

| Tile | What is in it | What you do |
| --- | --- | --- |
| **Please confirm** | A work that seems to be one of your documents, shown beside that document, with its title highlighted where ENLENS found it and a line saying what matched (*Found on page 1: the whole title, the author Lindqvist, the year 2025*). | *Same work* links them. *Not the same* rejects the pair, and it is never proposed again. *Confirm all* accepts every pair at once. |
| **To find** | The works that have no document yet, with their authors, year, type, where they were published, a DOI link, their web address and *Open in Zotero*. | *Download the list* saves it as a spreadsheet, to use as a reading or download list. *Add these … files to the project* adds files Zotero already has (see below). *Link a document* tells ENLENS by hand which document is this work. |
| **Linked** | Each work with its document, and how they were linked: *Same file*, *Same DOI*, *You confirmed it* or *You linked it*. | *Unlink* removes a link, and ENLENS will not propose it again (*Undo* in the message brings it back). |
| **Not in the bibliography** | The documents that no work is linked to. | Add them to Zotero and press *Update from Zotero*, or use *Link to a work* to link one by hand. |

**Adding the files Zotero already has.** If Zotero keeps a file (a PDF, a saved web page, a Word file) for works in
*To find*, a card offers to add them: *Add these 3 files to the project*, for example. First you choose who may read
them with AI (the project's usual choice is preselected). ENLENS then reads each file where Zotero keeps it, without
copying it, and links it to its work. When a work has several files, ENLENS picks the real document: the PDF first,
then a Word file, then a text file, and a saved web page (often Zotero's snapshot of a landing page) only when nothing
else can be read.

**A linked document takes its work's title** everywhere in ENLENS: in the *Documents* list, on the document's page,
in *Search*, in a check's excerpts and in the downloads. If the title ENLENS found in the file is different, the
document's page shows that too (*Title in the file: …*), and the file's title returns if you unlink the work. The
document also shows its short reference (*Verhoeven and Okafor (2025)*) in the *Documents* list, and on its page,
with its DOI and *Open in Zotero*.

<details>
<summary>How works and documents are matched</summary>

| Link | When |
| --- | --- |
| *Same file* | A file Zotero keeps for the work is the very file you added (by its checksum). |
| *Same DOI* | The work's DOI is printed on the document's title page or is in its file name. |
| Proposed (*Please confirm*) | The work's title appears on the first pages together with an author's name or the year (a short document's reference list does not count as its first pages). It is also proposed when the work's DOI appears on the first pages away from the title block, which may only mean the document cites it. A work with neither author nor year (Zotero often saves a *Web Page* that way) is proposed when its full title has at least six meaningful words and appears on the document's title page. |

**What the matching cannot do.** In a scanned PDF, ENLENS cannot find the title until text recognition has read the
page. Works with the same title in different years (an annual report, say) are told apart by the year printed nearest
the title; when that is unclear, both pairs are shown for you to choose. A book and one of its chapters, or a work and
its translation, are at most proposed, never linked by themselves. A document that merely cites a work is not taken
for it: the title must appear on its first pages as a title, not as words scattered across them.

</details>

## Keeping it up to date

- **Update from Zotero** reads the same collection, or the same chosen works, again. A work deleted in Zotero
  disappears from the bibliography, and a title edited in Zotero is updated. If you chose works one by one, a work you
  have since added to Zotero is not brought in until you choose it.
- **Use another collection or file** replaces the bibliography. If you chose works one by one, the button is called
  *Choose other works or a file*, and the works you chose last time start ticked, so adding one more takes one tick.
- **Your decisions are kept** (confirmed, rejected and hand-made links) for every work that is still in the
  bibliography, even if it now comes from another source. ENLENS recognises a work by its Zotero key, or else its DOI,
  or else its title and year.
- **Documents you add later** are matched as they come in. The message after adding them says how many were linked
  and how many wait for you in *Please confirm*.
- **Remove the bibliography** takes the works and their links out of the project. Your documents and your Zotero
  library are not touched.

## Retractions and corrections

*Check for retractions*, below the four tiles, asks [Crossref](https://www.crossref.org), the registry of DOIs, whether
any of your works has been retracted, corrected or flagged with an expression of concern. Crossref's records include
the Retraction Watch database and the notices publishers file.

- **It runs only when you press the button.** The page says when you last checked.
- **What is sent: DOIs, and titles only where there is no DOI.** A work without a DOI is looked up by its title, its
  first author's family name and its year, and only if it is a published kind of work (an article, book, chapter,
  conference paper, report, thesis or preprint) with a title of at least three words. No personal name, email
  address or project name is sent; the request only says that it comes from ENLENS, and which version.
- **It respects each document's AI setting.** A work whose document is marked *No AI* is not looked up; a work with no
  document is. A work linked to one of your own drafts (a *working* document, see
  [Working documents](explore.md#working-documents)) is left out too. A document with no DOI and no linked work is
  never looked up by its title, because that title may be a file name or the title of a private draft.
- **It is switched off when ENLENS is installed as local-only.** The page says so, and nothing is sent.
- **Each work with a notice gets a warning under its title.** *Retracted* is the serious one; *Corrected* and
  *Expression of concern* are milder. Point at the warning to see the notice's date and DOI.
- **Excerpts carry the warning too.** In a check's results, an excerpt from a document whose work has a notice shows a
  small warning beside the document's title, so you see the notice before relying on the excerpt.
- **A match found by title is shown, so you can check it.** Under the warning, *Found by title* names the work
  Crossref matched (its title, year, and DOI as a link). ENLENS accepts a title match only when the titles are the
  same or nearly so, the years are at most one apart, the first author is the same, and only one work fits. If
  Crossref matched the wrong work, press *Not this work*: the notice is hidden, and that DOI is not proposed for this
  work again. *Undo* in the message brings it back.

Looking up notices changes no result and no judgement. On the command line, `enlens retractions <project folder>`
shows what the last lookup found; add `--check` to look up now.

ENLENS talks to Zotero only through the Zotero app's local connection on this computer (`127.0.0.1`, port 23119),
never through Zotero's servers. The details of your works stay in the project, and none of them is sent to Claude.

---

Next: [Work together →](together.md)
