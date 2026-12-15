[Manual](../MANUAL.md) › Your first project, start to finish

# Your first project, start to finish

> **In short**
> - This page walks you through one small project: add six documents, look around, check one hypothesis, read the
>   answer, judge one excerpt and download the result. It takes about half an hour.
> - It uses six invented documents about remote work, so nothing you do can harm real data. With your own documents,
>   every step is the same.
> - Each step says what you should see, and links to the page that explains it in full.

## Before you start

You need ENLENS installed ([Install and update](install.md)) and an AI chosen on its first screen: *Set up Claude* if
you have a Claude plan, or a model on your own computer ([First steps](first-steps.md)). Without an AI you can still
do steps 1 and 2; the check in step 3 waits until an AI is set up.

The six documents are invented: a survey report on commuting emissions, a panel study of wellbeing, a review of hybrid
productivity, interviews with young employees, a municipal policy brief and a news article about traffic. Every
author, organisation and figure in them is fictional. They are not part of the installed app: download them from the
[`tools/demo_corpus`](../../tools/demo_corpus/) folder of the ENLENS repository on GitHub (in a git copy, they are
already in that folder). You can also use five or six of your own reports or papers instead. Everything below works
the same; only the words you search for change.

## 1. Add the documents

1. On the first screen, under *Give your project a name*, type a **Project name** (*Remote work*, say) and press
   *Create the project*. ENLENS takes you straight to the **Documents** page.
2. Drop the files on *Drop your documents here*, or press *Choose files* and pick them all. They appear in a list.
3. Choose **who may read them with AI**: *Claude may read it*, *Only a local AI* or *No AI*. These documents are
   invented, so *Claude may read it* is fine. For your own interviews or licensed PDFs you would choose again
   ([who may read each document with AI](privacy.md#who-may-read-each-document-with-ai)).
4. Press *Add these 6 documents to the project*.

<img src="../images/manual/documents.png" alt="The Documents page: each document shows who may read it with AI" width="800">

A progress card shows ENLENS reading the files. When it says *Documents added*, it also says *6 documents added.*,
and the list shows each document's title. ENLENS treats a saved web page, a PDF and a plain text file the same way: it
turns each into **passages**, short stretches of text of about a paragraph. Search, codes, themes and checks all work
on passages ([How documents are read](how-documents-are-read.md)).

Open one document from the list. Beside its text are panels: **Codes**, **Key terms**, **References**, **Search**,
**Notes** and **Reading**. *Reading* says how well ENLENS could read the file. Nothing needs doing here yet.

## 2. Look around

You can explore your documents before you have a hypothesis. The **Explore** group of the sidebar has **Search**,
**Codes**, **Concepts** and **Themes**. Most of it runs on your computer without any AI
([Explore your documents](explore.md)).

**Search.** Open **Search**, type `commuting` in the box and press *Search*. You get the number of hits in each
document, then one line for every place the word occurs, with the words around it. Click a word in a line to add it
to the search. To find an exact phrase, put it in quotes: `"short car trips"`. Every line has a *Check this* link,
which copies the line into *Hypotheses*, so a sentence worth testing becomes a hypothesis in one click.

<img src="../images/manual/search.png" alt="Search: the count per document, then one line per place with the words around it" width="800">

**Key terms.** On a document's page, open **Key terms**. It lists the terms that set this document apart from the
others in the project. Point at a term to underline it in the text.

**Themes.** Open **Themes**. In *Find the themes of your documents*, leave *How many themes* as it is and press *Find
themes*. This runs on your computer without AI. After a moment you see what the documents are about: each theme with
its key terms, its size and the documents it comes from. A small project gets fewer themes than a large one. Open a
theme to read the passages that represent it. Until you press *Name the themes* (which uses the AI), each theme is
named by its key terms.

<img src="../images/manual/themes.png" alt="Themes: each with key terms, size and documents" width="800">

Two more places to try later: **Concepts**, where *Make the glossary* groups the terms your documents use into
concepts, and **Codes**, which shows which of the 169 SDG targets (or which codes of your own) each document
addresses.

## 3. Check a hypothesis

A hypothesis is one sentence that could be true or false. Open **Hypotheses**, under **Check** in the sidebar.

1. Click the box *Your hypothesis* and type:

   > Remote work lowers commuting emissions in large cities.

2. Press *Check* (or <kbd>Ctrl</kbd>+<kbd>Enter</kbd>; <kbd>⌘</kbd>+<kbd>Enter</kbd> on a Mac). A line beside the
   button says which AI will read your text.
3. If your AI is Claude Code, the page waits for you to press **Start Claude Code**. ENLENS then lists the work for
   Claude Code, Claude Code answers it, and ENLENS checks every answer before showing it
   ([Claude Code](claude-code.md#start-claude-code)). With a model on your own computer, the button is named after
   the model instead (*Start* followed by its name): no AI runs until you press it.

<img src="../images/manual/waiting.png" alt="A check waiting for Claude Code, with the Start Claude Code button and the speed it runs at" width="800">

While the check runs, the page shows each step as it finishes: the extra words it searched for, how many
**excerpts** (passages chosen for the check) it found in how many documents, and the AI reading them. You can use the
rest of the app in the meantime. *Stop* ends the check.

In short, ENLENS finds the excerpts that best match your hypothesis, by their words (and by meaning, when the project
has search by meaning switched on). The AI judges each excerpt and quotes the words its judgement rests on, and ENLENS
checks that every quote appears word for word in the document. The full story is in
[How a check reaches its answer](how-a-check-works.md).

Next time, try *Look before checking*, beside *Check*. It shows how the hypothesis will be searched before anything
runs, so you can change the parts it is split into and the extra words ([Check a hypothesis](check.md)).

## 4. Read the result

The result page opens at the **answer**: what your documents, taken together, say about the hypothesis. It is one of
*Supported by your documents*, *Partly supported*, *Mixed evidence*, *Contradicted by your documents*, or a grey
answer such as *No evidence found*. [The answers](how-a-check-works.md#the-answers) explains each one.

<img src="../images/manual/result.png" alt="The top of a result page, with numbered marks on its parts" width="800">

For this hypothesis, the commuting report says that remote work lowers commuting emissions, but not by much, and
that some of the saving is lost to other trips (rebound effects). So expect support with cautions rather than a clean
yes. The exact answer and wording depend on which AI model read the excerpts.

Read the page from the top:

- **The answer**, and under it *Who says what*: one row per document, with a coloured dot for each excerpt on each
  side and its place in the document. Green means *supports*, amber *partly supports*, red *contradicts*.
- **The evidence**: every excerpt the AI read, with its judgement and its quote. The quote is highlighted in the
  excerpt, and ENLENS has checked that it appears word for word in the document.
- **Next to review** takes you to the next excerpt that most needs your eye.

If the answer is *No evidence found*, it means none of the excerpts read so far bore on the hypothesis; your documents
may still hold evidence elsewhere. Under the evidence, *Read more excerpts* and *Search with other words* look
further.

## 5. Judge an excerpt

Treat the AI as a co-coder whose work you review. Press **Next to review**. It opens an **excerpt card**: the AI's
judgement, the document and the place of the quote, and the quote itself, highlighted in its excerpt. Read it, then
choose:

- **Agree**, if the AI is right. Once you agree, the judgement counts in the answer, however unsure the AI was.
- **Not about this**, if the excerpt has nothing to do with the hypothesis. It leaves the evidence.
- **Judge differently…**, to choose another judgement (*Supports*, *Partly supports*, *Contradicts* or *Not about this*)
  or to add a comment.

<img src="../images/manual/excerpt-card.png" alt="One excerpt card: its judgement, where the quote is, the highlighted quote and the row of actions" width="800">

Each choice is saved at once, and an *Undo* appears. If your choice changes the answer, the page says so under the
answer. **Your own judgement always counts**: it replaces the AI's in the answer and in the downloads, while the card
still shows what the AI said ([Read and review a result](review.md#an-excerpt-card)).

Keep pressing *Next to review* until no excerpt is left, or stop when you have seen enough. The answer says whether it
rests on your judgements or on the AI's.

## 6. Download the result

Further down the result page, the **Download** card has a button for each file:

- **Excel (.xlsx)**: the answer, every excerpt and judgement, and your notes. Its last sheet, *How these results
  were made*, lists the AI models used, which you need for a methods section.
- **Highlighted documents (.zip)**: each document, with the quotes marked.

On the **Hypotheses** page, *Download all* makes the same Excel file for every hypothesis you have checked
([Notes and downloads](review.md#notes-and-downloads)).

## What next

- Check another hypothesis. *Working from home increases loneliness among young employees* draws on the panel study
  and the interviews. Or write one about a theme you saw. To check several, write one per line
  ([Checking many at once](check.md#checking-many-at-once)).
- Make codes of your own from the themes ([Make your own codebook](codebooks.md)).
- Highlight and note words of a document, and keep the research log ([Notes, the research log and earlier
  versions](notes-and-log.md)).
- Share the project with a colleague ([Work together](together.md)).
- Understand what you did: [How a check reaches its answer](how-a-check-works.md), [How the AI is used and
  limited](how-the-ai-is-used.md) and [Privacy](privacy.md).

---

Next: [Check a hypothesis →](check.md)
