[Manual](../MANUAL.md) › Concepts and the concept map

# Concepts and the concept map

> **In short**
> - The **glossary** gathers the terms your documents use into concepts, with no AI. The **map** shows which concepts
>   the documents mention together more often than chance would give, in named groups, with the links between them.
> - Links between concepts (*is part of*, *leads to*, *needs*, *shapes*, *clashes with* and others) are proposed from
>   the text and count only once you accept them. You can also add your own.
> - The map's groups are named after their concepts until you rename them; the AI drafts names only when you ask.
>   *PNG* and *SVG* save the map as a picture.

## Concepts

The *Concepts* page starts with a **glossary**: the terms the documents use, of one word or more. ENLENS finds them
with the C-value method, which favours word sequences that recur as a unit; running heads and other page furniture are
left out. It then groups the terms into **concepts**, joining:

- abbreviations and their long forms ("proton exchange membrane (PEM)");
- wordings close in meaning, if you have an embedding model;
- terms that the sentences themselves link ([Links found in the text](#links-found-in-the-text));
- links the AI proposes and you accept, and links you add yourself.

Open a concept to see its card. It shows how the documents word the concept (*Not the same* splits a wording off),
which documents discuss it and where it first appears, every line where it occurs, and related concepts: the same,
broader, narrower, related, or often mentioned together. *Propose other wordings* has the AI list other wordings the
documents use: add them, or say *Not the same*, and that wording is not proposed again.

### Links found in the text

When ENLENS makes the glossary, it also proposes links from the sentences, without AI. It does so only between two
terms the glossary knows, and only when nothing but the connecting words stands between them (an article aside):

| The sentence says | The link proposed |
| --- | --- |
| "X such as Y, Z and W" | X is broader than Y, Z and W |
| "Y, Z and other X" | Y and Z are kinds of X (narrower) |
| "X, also called Y", "X (also known as Y)", "X, i.e. Y" | The same |
| "X leads to / causes / reduces / increases / undermines / results in Y" | X *leads to* Y |
| "X requires / needs / depends on / relies on Y" | X *needs* Y |
| "X shapes / influences / affects / determines Y" | X *shapes* Y |
| "X conflicts with / clashes with / is at odds with Y" | X *clashes with* Y |
| "X instead of Y" | X *replaces* Y |

Words inside quotation marks are passed over. This works on English sentences only. Each proposal is marked *found in
the text* and shows the sentences it came from, with their document and page. Like any proposed link, it waits for
you to choose *Yes, right* or *No*.

On a concept's card the links are listed by kind: *What it leads to*, *What leads to it*, *What it shapes*, *What
shapes it*, *What it needs*, *What needs it*, *What it replaces*, *What replaces it*, *What it clashes with*, and so on.
*Add a link yourself* and *Another relation…* offer every kind. A *clashes with* link reads the same from both
concepts.

**The AI's links.** When the AI judges how two terms relate (*How concepts relate*), it can propose the same kinds you
can: *same*, *broader*, *narrower*, *needs*, *shapes*, *clashes with*, *related* or *different*, each with a quote from
the passages of both terms. Its proposals are marked as the AI's, with how sure it is. When it is confident, the map
draws the link with its kind's line. You accept, change or reject each one on the concept's page.

### Paths, years and sets of documents

- **Paths to another concept.** On a concept's card, type another concept and press *Find the paths*. ENLENS lists the
  shortest chains between the two, through links you accepted and through concepts that the documents mention
  together more often than by chance. Each step shows the passages that mention both of its concepts: a way into an
  argument the corpus already makes. The result is a list, not a drawing.
- **By year.** *By year* shows, for each publication year, how many documents mention the concept, how they word it
  and what it is mentioned with. The year comes from the document's work in your [bibliography](bibliography.md);
  documents without one are counted separately.
- **Two sets of documents.** *Compare two sets of documents* does the same for two sets you tick (policy against
  academic, one country against another). The sets are not saved.

## The concept map

The *Map* tab, beside *Glossary*, draws the concepts mentioned in the most passages as a map, made on this computer
without AI. It shows 60 concepts at first; *Concepts on the map* offers 30, 60, 100 or 150.

| On the map | What it means |
| --- | --- |
| **A line** | The documents mention the two concepts together, in at least two passages, more often than by chance (measured by pointwise mutual information). Two common words that turn up together only as often as chance would give are not joined, however many passages they share. The thicker the line, the more often than chance they appear together. Each concept keeps only its strongest lines, so the map stays readable. |
| **A group** | Concepts mentioned with each other more than with the rest. The legend gives each group's name and number of concepts; on a map 600 pixels wide or more, the name also stands over or under the group. |
| **A mark's shape and colour** | Groups 1 to 5 are filled shapes, each in its own colour (circle, square, diamond, triangle, hexagon). Groups 6 to 10 are the same five shapes outlined, in the same five colours. The smallest groups, from 11 on, are all grey stars (*The 4 smallest groups* in the legend), and *Groups* under the map names each. A concept with no line is in no group and is drawn as a grey dashed circle. So no two kinds of mark differ by colour alone. |
| **A darker line with words** | A link: one you accepted or added, one the AI is confident about, or an abbreviation. The end of the line shows the kind: a diamond at the whole for *is part of*, a filled arrow for *leads to*, an open arrow for *shapes*, a ring at the end needed for *needs*, a cross at the end replaced for *is used instead of*, a bar across each end for *clashes with*, and a plain line for *is related to*. The legend shows each kind on the map. |

Two concepts linked in two ways (two wordings you joined, or two sources) get one line, with the end of the first kind
in the order above and the words of both. Two wordings you joined as *the same* are one concept, so they are one mark.

**Using the map.** Choose a concept to open its page. Choose a line to see, under the map, the passages that mention
both concepts (and, for a link, the sentences behind it). *The lines as lists* gives every line and link as a list,
with *Show the passages* on each. Pointing at a concept dims everything it is not joined to. Marks that would cover
each other are pushed apart a little, and on a narrow screen they are smaller.

**Zoom.** *Zoom in*, *Zoom out* and *Whole map* stand over the map, which grows up to four times its size. You can also
hold *Ctrl* (*⌘* on a Mac) and turn the mouse wheel, pinch on a trackpad, or press **+**, **−** and **0** (whole map)
anywhere on the map. Zoomed in, drag the map to move around, or use the arrow keys when the map has the keyboard's
focus; a concept you reach with *Tab* scrolls into view. Words grow more slowly than the map, so they stay readable,
and from twice the size on, every concept's name shows. The zoom stays while you rename groups, and changing a filter
resets it. A downloaded picture always shows the whole map.

**Filters.** The filters above the map narrow the passages it counts, and the map is drawn again from those passages
alone: *Documents*, a *Theme* (from the latest set of themes, with your merges and moves), a *Code* of a codebook (the
passages labelled with it), and *Published from* and *until* (the years from the [bibliography](bibliography.md);
documents without a year are then left out). The same project and filters always give the same map. On the command
line: `enlens --ws myproject concept-map`.

When fewer than 30 passages are counted (one short document, or a narrow filter), the page says so: a line that rests
on two or three passages can look strong by chance.

### Groups and their names

Under the map, *Groups* lists every group with its concepts and their passages. Each group is named after its two most
central concepts (*Office days and team days*) until you rename it. The name stays with its group between visits, and
also when the groups are found again (after new documents, other filters or another number of concepts), as long as
the group still holds most of the same concepts. Each name says where it comes from: *named by its concepts*, named by
you (or by a colleague, by name), *AI draft*, or *named by the AI, accepted by you*.

- **Rename it yourself.** *Rename* opens *Rename the group*: type a *New name* (up to 60 characters) and press *Save*,
  or choose *Use its concepts as the name* to go back to the name made from its concepts.
- **Ask the AI.** *Name the groups* asks the AI to draft a short name for each group still named after its concepts.
  The button reads *Name the other 2 groups* when some already have AI names, and *Name the groups again* when all do;
  *again* drafts for every group except those you named. The button only puts the work in the queue: the AI run panel
  opens under it, and nothing runs until you press its own *Start Claude Code* (or your local model's start, for
  documents marked *Only a local AI*).
- **What the AI reads.** For each group, the AI reads a few passages where the group's concepts are mentioned
  together, only from documents it may read. A document marked *No AI* is never sent; if no document may be read by an
  AI, only you can name the groups. The AI drafts a name with a quote, which is checked against the passage. Names you
  gave yourself are never touched.
- **An AI draft.** The AI's name shows at once as the group's name, always marked *AI draft* (and *(AI draft)* on the
  map and in a downloaded picture), until you press *Use this name* (or *Use all 4 names*) or rename the group. *What
  the AI’s name rests on* shows its quote and where it is. If the AI could not name a group after three tries, the
  group keeps the name made from its concepts, and the page says why, with *Name them again*.
- **A group that changed.** If a group lost or gained a third or more of its concepts since it was named (on the map
  with the same filters and number of concepts), it is marked *changed since it was named*, with the concepts that
  left and joined. *Keep the name* gives the name to the group as it is now.
- **A group not on this map.** A name whose group is not on the current map is kept under *2 names kept for groups
  that are not on this map*, and comes back with its group. *Forget this name* removes it.

<details>
<summary>Group names in a shared project</summary>

Group names travel with the rest of the project: in a copy for a colleague, through the shared folder and through a
team's storage space. The groups themselves are not sent: each copy finds them from its own counts, so a group can
differ a little between two copies. A name carries its group's concepts, and on another copy it goes to the group that
holds most of them, by the same rule as on yours. A name that fits no group there is kept under *names kept for
groups that are not on this map*, and comes back with its group.

- When two people name the **same group**, every copy shows the later name, and the group says *Also named “…” by …*
  with the other name, its author and the date. *Rename* lists it too, with *Use this one*; *Remove* takes the other
  name away on every copy (with *Undo*).
- Nothing a person typed is lost by itself. When two people changed the same name at the same time, each on their own
  copy, the later change counts and the other stays as a name of its own. A change made after seeing the other one
  (renaming a colleague's name) simply replaces it.
- Between two different names for one group, a name a person gave (or an AI draft a person used) comes before an AI
  draft, whenever the draft was made.
- *Keep the name* keeps the name under its author's name: the group says who named it, not who kept it.
- A name you remove (*Use its concepts as the name*, *Forget this name*) is removed on your colleagues' copies too,
  unless someone renamed the group after you removed it.
- The AI's quote travels with the name, but only to a copy that holds the quoted document. The AI's task that drafted
  the name stays on the computer it ran on.
- Times are compared as each copy records them, but a change made after seeing another always counts as later,
  whatever the computer's clock says. A name dated more than ten minutes ahead of your clock waits until it no longer
  is.
- Names are trusted as the rest of your team's work is: a colleague's file may carry names in a third person's name
  (as it carries their reviews), but it never changes a name you changed last in your copy.

</details>

### Download the map

*PNG* and *SVG* at the top right save the map as a picture. The picture is made in the page, and nothing is sent
anywhere. It holds the title (*Concept map of* and the project's name), what was counted, the filters if any, the
groups and lines with their names, the map as a wide window shows it, and a footer that explains what a darker line
and *(AI draft)* mean, with the ENLENS version and the date it was made. The picture always uses the light theme, on white, whatever
theme the app is in.

The SVG stays sharp at any size and opens in a drawing program; the PNG is 2,400 pixels wide, for slides and
documents. The file is named after the project and the day, for example `my-project-concept-map-2026-11-17.png`, with
`-filtered` before the date when a filter is set.

Theory and working documents ([Theory documents](explore.md#theory-documents)) are left out of the glossary, the key
terms, the concept cards and the map.

## Words the glossary leaves out

No term starts or ends with a common word of its passage's language: "because" and "themselves" in English, "dan",
"wel", "maar" and "ja" in Dutch. ENLENS tells each passage's language by the common words it uses; it comes with lists
for 58 languages. A passage too short to tell, such as "Ja.", takes the language of the passage before it. A Dutch
word that is also English ("net", "door") is left out only in Dutch passages, so "net zero" stays a term in an
English report. The key terms of themes come from the glossary, so they leave out the same words.

Under *Words the glossary leaves out* on the Concepts page:

- **Languages found** lists each language with its number of passages. Switch a language off to read its passages as
  English: a language with only a few passages is often a table or a reference list. English common words are always
  left out.
- **Your own words** takes one word per line: a speaker label such as "Interviewer" or "R1", or a word that says
  nothing in your project. No term starts or ends with a word listed here; a phrase ("zeg maar") leaves out just that
  term.

*Save and update the glossary* makes the glossary again. Themes found earlier keep their key terms; the Themes page
says which of those words are now left out, and finding the themes again gives key terms without them. Search is not
affected: it still finds every word.
