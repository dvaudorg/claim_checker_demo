[Manual](../MANUAL.md) › Make your own codebook

# Make your own codebook

> **In short**
> - A codebook is your list of codes. Each code has a definition, notes on when to use it and when not, the words it
>   is matched by, and examples from your documents. *Codes* › *Codebooks* is where you make, change and remove them.
> - You can start from nothing, from the themes ENLENS found, from your theory documents, from a copy of another
>   codebook, from a CSV file, or from a codebook made in NVivo, ATLAS.ti or MAXQDA (`.qdc`).
> - Changing a codebook changes no result by itself: labels follow renamed and merged codes, and wait when a code is
>   removed.

## What a codebook is for

*Codes* › *By document* and a document's *Codes* panel look for the codes of a codebook, and you can tag a hypothesis
with one of its codes ([Codes](explore.md#codes)). The 169 SDG targets come with ENLENS. You cannot change them, but
you can make a copy and change that. A codebook is kept as a CSV file, so it also opens in a spreadsheet.

The *Codebooks* page lists *Your codebooks* and those that come with ENLENS. Each card says how many codes the
codebook has, where it is kept, how many labels and checks use it, and whether *By document* uses it. A codebook file
that cannot be used is listed above them, with the reason.

In a team project whose owner chose a *Default codebook for this project*, *By document* uses that codebook here,
whatever your own setting ([Roles in a shared project](roles.md)). When the team's setting shares new codebooks at
once, a quiet line under *Your codebooks* says how many of the codebooks you made here earlier are still private,
with *Share them* ([Private until you share it](together.md#private-until-you-share-it)).

## Make one

1. Press *New codebook*.
2. Give it a *Title*; the *Short name*, which is the file's name, follows it. Choose where it is *Kept*: *With this
   project*, or *With all my projects* (every project can use it, and a change shows in each).
3. Choose how it starts, then press *Create* (or *Next*, for themes and theory). The editor opens; for a codebook from
   theory, the draft's page opens first.

| Start | What you get |
| --- | --- |
| *Start fresh* | An empty codebook: you add codes and groups yourself. |
| *From the themes* | You tick themes found in the documents, and each becomes a draft code ([From the themes](#from-the-themes)). |
| *From theory documents* | The concepts of the theories you read your documents through, shaped on a page of their own before they become codes ([From theory documents](#from-theory-documents)). |
| *A copy of a codebook* | A copy of the SDG targets, or of one of yours, to change. |
| *From a CSV file* | A spreadsheet saved as CSV ([From a CSV file](#from-a-csv-file)). |
| *From NVivo, ATLAS.ti or MAXQDA* | A REFI-QDA codebook (`.qdc`), or the codebook inside a REFI-QDA project (`.qdpx`) ([From NVivo, ATLAS.ti or MAXQDA](#from-nvivo-atlasti-or-maxqda)). |

### From the themes

Each theme you tick becomes a draft code. It gets a short name, the theme's description (if the AI named the theme),
the theme's key terms as *Words it is matched by*, and its best passages as examples. Removed themes are not offered.
For a codebook kept with all your projects, the themes of every project are offered. If you have no themes yet, find
them first (*Themes* in the sidebar): it takes seconds and needs no AI.

**The short names.** ENLENS makes each code's name from one or two words of the theme's name when your documents
allow it, so that it is about as short as an SDG goal's name: "National green hydrogen strategies and markets"
becomes *Hydrogen strategies*. No AI is used. ENLENS tries the shortest names first and takes a longer one only when
the shorter ones are too generic, that is, when most of the passages that use those words are in other themes ("Green
hydrogen" is everywhere in a corpus about hydrogen).

- Beside each name, − and + make it less or more specific (*Strategies*, *Hydrogen strategies*, *Green hydrogen
  strategies*, …). *Shorter* and *Longer* change every ticked theme at once. The theme's full name is shown beside it.
- Two themes never get the same code name, and a name you gave a theme yourself is kept if it fits in 40 characters.
- A name marked *check it* had no evidence either way: its words are rare in the documents, or the documents are in
  another language than the theme names.

You can rename every code later in the editor.

### From theory documents

The theory you read your documents through becomes a **framework**: its concepts in groups, each with the theory's
own words, a definition to code with, and passages of your documents that may show it. You choose and shape the
concepts on a page of their own, and only then make the codebook. A project holds one such draft at a time. It waits
on its page while you do other work, and the *Codebooks* page shows *A codebook from theory is being drafted*, with
*Continue the draft*.

1. **Choose the documents.** *Next* asks which documents to draw on: one theory, or several (a framework built from
   five authors, for example). Documents marked as theory are ticked to begin with
   ([Theory documents](explore.md#theory-documents)). *What do you want to find out?* is optional: a sentence or two
   about your study, so that the AI can later phrase the concepts for it. *Start the draft* opens the page. If a draft
   already exists, you are asked first: *Continue the draft*, or *Start again* (which removes that draft and your
   changes to it, but keeps what the AI read, so reading again costs nothing).
2. **The start, without AI.** The page begins with what the documents define outright: glossary entries (lines such
   as "Stock: an accumulation of …" under a heading such as *Glossary*, *Definitions* or *Key terms*), terms the text
   defines ("by a reinforcing loop we mean …", "X refers to …"), and a heading's phrase when it has two words or more
   or the text has a sentence that defines it. A term that two documents both define becomes one concept, with each
   author's sentence. Glossary entries start in the codebook. This is a start, not a framework, and the card *The
   theory* says so.
3. **Read the theory with AI.** *Read the theory* has the AI read the documents whole, in parts; the line under the
   button says how many parts and who reads them. The AI then puts one framework together from what all the authors
   define: at most 24 concepts in two to six groups. Each concept gets its meaning in plain words, *When to use it*
   and *When not to use it* written for your documents, and the words your documents are likely to use for it. Every
   quote is checked against its document.
   - The concepts the AI holds central start in the codebook. The others wait below a thin line in their group (*Also
     in the theory, not in the codebook*).
   - What the AI drafted but left out of the framework (the authors' methods, schools of thought, sentences that define
     nothing) is folded away under *N concepts set aside by the AI*, each with *Add*.
   - Reading takes minutes. You can leave the page, and *Stop* ends the reading with the draft as it is.
   - Each document's own AI setting decides who reads it: Claude, only a local AI on this computer, or no AI. For a
     document marked *No AI*, only the terms it defines outright are used, and the card says so.
   - The reading is written in the research log. *Read again* (under *Your question, and reading again*) keeps every
     concept you changed, marked as done, added or kept examples for, and replaces the rest.
4. **Shape it.** Each group is a card whose name you can change. *All*, *In the codebook* and *Not in the codebook*
   filter the rows. A row shows how many of your theory documents say what the concept means (when more than one), in
   how many of your own documents its words are found (*in no document* is a reason to try other words or leave it
   out), how many examples you kept, and whether you marked it *Done*. *Add* and *Take out* put a concept in the
   codebook or take it out. Open a concept to work on it ([below](#a-concept-in-the-draft)).
5. **Add a concept by name** (no AI). Type a name and press *Look it up*. Tick the sentences of the theory documents
   that define it, or none, if you will write its definition yourself, and add it. It joins *Concepts without a
   group*, in the codebook, and opens.
6. **Make the codebook.** *Make the codebook* is in the bar at the foot of the page, which counts the concepts in the
   codebook, how many are done and how many have examples. Before creating it, ENLENS tells you how many concepts will
   become codes and how many are still as the AI drafted them. Creating the codebook ends the draft: concepts not in the
   codebook are discarded, though what the AI read stays cached so a new draft from the same documents rebuilds the
   framework at once. ENLENS then turns each chosen concept into a code and opens the editor. *Discard the draft*
   removes the draft without making anything.

*Draft settings*, at the top of the page, holds the codebook's *Title*, its *Short name* and where it is *Kept*. Every
change on the page is kept in the draft as you work. If the draft changed in another window, the page says so and
shows it as it is now.

#### A concept in the draft

An open concept shows, from top to bottom:

- **In the theory**: each source sentence, with its document (click to open it at that place) and page. *Remove this
  quote* takes one away. *Look for more in the theory* lists the best sentences of each theory document for the
  concept's name, each with *Add this quote*.
- **The code's fields**, named as in the editor: *Name*, *Group*, *Definition*, *When to use it*, *When not to use
  it*, *Words it is matched by*. A field still in the AI's words carries the *AI draft* mark until you rewrite it.
- **In your documents**: passages of your evidence documents that may show the concept, found by its words without AI
  (never from a theory or working document). The words found are marked and listed (*Matched: skills, repair
  knowledge*). A single word counts as you wrote it, and a phrase as a whole phrase; questions of an interview guide,
  runs of references and table rows are passed over. *Keep as an example* keeps a passage (at most eight, as for any
  code), *Hide this passage* sets one aside, *Show other passages* asks again, and *Every place these words occur, in
  Search* opens the Search page. The passages update as you type in *Words it is matched by*.
- **Actions**: *Mark as done*; *Next concept* (the next one in the codebook); *Merge into…* (the other concept takes
  this one's quotes, examples and words; the message offers *Undo*); and *Remove from the draft*, for a concept you
  added.

When the codebook is made, each code's description is its definition followed by the theory's sentence with its
document and page ("In the theory: “…” (Title, p. 12)"), and the other documents that define it. *When to use it*,
*When not to use it*, the words and the examples come with it, and the framework's groups become the codebook's
groups. Fields still in the AI's words keep the *AI draft* mark in the editor. Two concepts with the same name cannot
both become codes: rename or merge one first.

### From a CSV file

The columns are listed below; `code` and `description` are required. The columns may be separated by commas,
semicolons or tabs, and a file saved in an older Windows character encoding (by a spreadsheet set to Hungarian, for
example) is read correctly.

| Column | Holds |
| --- | --- |
| `code` | The code's name |
| `description` | Its definition |
| `group`, `group_name` | A short name for its group, and the group's full name |
| `when_to_use`, `when_not_to_use` | When the code applies, and when it does not |
| `keywords` | The words it is matched by, separated by `;` |
| `examples` | Quotes from the documents, one per line |

### From NVivo, ATLAS.ti or MAXQDA

In the other program, export the codebook as a REFI-QDA codebook (`.qdc`), then choose that file in ENLENS. A whole
REFI-QDA project (`.qdpx`) works too: only its codebook is read, up to 14 MB in the app. The title is the file's name
until you type another. No AI reads the file. After *Create*, a summary says how many codes and groups came in and
what was folded or left out; then the editor opens. This is how the other program's codebook maps onto ENLENS:

| In the other program | In ENLENS |
| --- | --- |
| A code at the top with codes under it | A group of that name; the codes under it are its codes. |
| A code three or more levels down | A code of its top group (ENLENS's groups have one level). Its place in the tree is added at the end of its definition, as in “(In the tree: Emotions › Positive › Joy.)” |
| A code with codes under it that has a description | A code as well as a group (or a step in the tree). Without a description, or if it cannot be coded, it is a heading only. |
| A code's description | Its definition. A code without one gets its place in the tree (or its name) as its definition: write a real one in the editor. |
| A name longer than 40 characters | Cut at a word; the whole name opens the definition. |
| Two codes with the same name | The second becomes “Name (2)”. |
| A code that cannot be coded, with nothing under it | Left out. |
| Sets of codes (ATLAS.ti's code groups) | Groups, when no code has codes under it and no code is in two sets; otherwise left out. |
| Colours, memos, the description of a heading that cannot be coded | Left out (a group has only a name). The summary counts them. |

A codebook that ENLENS exported (*Download as .qdc*) comes back with its definitions, when to use and when not,
keywords, examples, groups and group names. An example comes back as its words only, since a `.qdc` file does not
carry an example's document and page. Two things are not in the file:

- The label and direction settings: set them again in *Codebook settings*.
- The *AI draft* mark: words you took from the AI's draft and had not rewritten come back unmarked, as if you wrote
  them.

The imported codebook is a new codebook with its own history; labels made with the codebook it was exported from stay
with that one. A project file ENLENS wrote with several codebooks asks which one to bring in.

## Change it in the editor

Codes sit in groups. Click a code to open it:

| Field | What to write |
| --- | --- |
| *Name* | Something short: labels and checks name the code by it. |
| *Definition* | What the code is about, in a sentence or two. The AI reads it when it labels passages. |
| *When to use it*, *When not to use it* | The code's boundaries, in your own words. |
| *Words it is matched by* | Words, besides the definition, that the keyword pass looks for, separated by commas. |
| *Examples from the documents* | Words pasted from a document exactly as they are there. Each is checked against the documents, and one that is not found is refused. |

- **Order.** Drag a code by its grip, or use *Up* and *Down*.
- **Split, merge, remove.** *Split* makes a second code from one (the first keeps its labels). *Merge into…* sends a
  code's labels to another code and takes the code out. *Remove* takes a code out.
- **Groups.** *Add a code* is in each group, and *Add a group* at the foot. *Remove group* takes a group out: its codes
  stay, with their labels, under *Codes without a group*, and each code's *Group* field moves it to another group.
- **Settings.** *Codebook settings* holds the title, what one code is called (*code*, *theme*, *category*), and whether
  the codes are aims that a text can help or hinder, like the SDG targets.

Changes stay a draft until you press *Save*, where you can write *Why?* for the research log
([The research log](notes-and-log.md#the-research-log)). *Discard* throws them away. The draft stays while you look at
another page.

### Draft from the examples

For a code with two or more examples (in different passages), the AI can draft the definition, *When to use it* and
*When not to use it*: open the code and press *Draft from the examples*.

- **What the AI reads.** Only the passages that hold the code's examples, with the code's name and group: not the rest
  of the documents, not the other codes, and not a definition you already wrote. The definition and *When to use it*
  each come with a quote from one of those passages, checked like every quote.
- **Taking it.** The draft appears under the examples, not in the fields. *Use* (or *Use instead*) takes one part, *Use
  all of it* takes all three, and *Put it aside* drops the draft.
- **The mark.** What you take is marked *AI draft*, under the field and on the code's row, until you rewrite it in your
  own words. The mark stays across saves while the words are still the AI's, and *Save* writes in the research log that
  the wording came from the AI's draft. The mark goes with the words when you copy the codebook, split the code,
  remove the code and bring it back, or keep a colleague's version of it.
- **Who reads each passage.** Each document's AI setting decides. An example in a document marked *No AI* is left out.
  One in a document marked *Only a local AI* is read by the local model (and then the whole draft is), or left out if
  there is none. The line under the button says how many examples were left out and why. Each example is read where
  it was added: the same sentence in another document, with another AI setting, does not take its place.
- Asking again with the same examples gives the same answer without asking the AI again. You do not need the draft:
  the editor works fully without it.

> [!WARNING]
> A definition you keep is sent with every later labelling task, to whichever AI labels your other documents, as every
> definition is. If the local model drafted it from documents marked *Only a local AI*, rewrite it if it gives away
> what those documents say.

## Try it before you use it

*Try it* shows, without any AI, which passages and documents each code would pick up by its words, so you can sharpen
a code before the AI reads anything. It warns about a code that matches nothing, and about one that matches a large
part of the documents, which is probably too broad.

## What happens to labels

Editing a codebook changes no result by itself: labels are moved, never made or deleted.

| You do | What happens to the labels |
| --- | --- |
| Rename a code | They follow it. This also holds in every other project that uses a codebook kept with all projects, when that project is opened. |
| Merge two codes | They follow the merge. Where a passage had both codes and you had accepted the one merged away but not the other, your acceptance goes with the merge, so the passage keeps the code; the research log says so. Restoring the codebook from before the merge undoes it. |
| Remove a code | They wait under *Removed codes*, are not counted, and come back with *Bring it back*. |
| Remove the codebook | They stay: they are results. Labelling tasks still waiting for the AI are withdrawn (the research log says how many); if you bring the codebook back, a new labelling run asks them again. |
| Reword a code after the AI labelled with it | They stay as they are. The code shows *earlier wording* and *Label them again*, which has the AI label only those passages again. |
| Rename, merge or remove a code while the AI's labelling tasks wait in Claude Code's queue | An answer that names a code as the task showed it lands where your change took it: on the new name, on the code it was merged into, or under *Removed codes*. A task asked before a code was reworded counts as labelled with the earlier wording. |

When you and a colleague merge the same two codes into each other, the earlier merge stands and the later one is
undone in both copies.

*By document* shows a notice when the codebook changed since the keyword pass (*Find the codes again* takes seconds),
when codes were reworded, and when labels of removed codes are waiting, each with *Open the codebook*.

## Where it is kept

The ⋯ menu beside the codebook holds:

- *Keep it with all my projects* and *Keep it with this project only*;
- for a codebook kept with all projects, *This project's own copy (change it here only)*;
- *Remove the codebook*, which asks *Why?* for the research log;
- *History*, which lists the codebook's earlier versions, to compare and restore
  ([Earlier versions](notes-and-log.md#earlier-versions)).

**A removed codebook's name.** Labels made with a codebook stay when it is removed, because they are results. They and
the codebook's earlier versions keep its name, so a new codebook cannot take that name (it would take them over).
Bring the removed codebook back from the *Research log* of the project it was removed in (open the entry of its
removal, choose *Compare with before*, then *Restore*), or choose another name. There is not yet a way to delete a
removed codebook for good and free its name.

**Downloads.** *CSV* downloads the codebook. A cell that starts with `=`, `@`, `+` or `-` gets an apostrophe in front,
so a spreadsheet displays it as text rather than running it as a formula; ENLENS removes that apostrophe again when it
reads the file back in.
*Download as .qdc* downloads it as a REFI-QDA codebook for NVivo, ATLAS.ti and MAXQDA, each code with its definition,
when to use it, keywords and examples. To export the whole project, see
[For NVivo, ATLAS.ti and MAXQDA](explore.md#for-nvivo-atlasti-and-maxqda).

Neither file carries the *AI draft* mark: brought back in, the AI's words read as yours. So while codes still hold the
AI's draft, a quiet line under the codebook's title says how many: *3 codes still hold the AI’s draft. A downloaded
file does not carry that mark: say so to whoever you send it to.* It counts what is on screen and goes away once you
have rewritten them; the download is still one click. `enlens export-qdc` and `enlens export-qdpx` print the same
sentence after their usual output.
