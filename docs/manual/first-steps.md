[Manual](../MANUAL.md) › First steps

# First steps

> **In short**
> - The first time you open ENLENS, one screen takes you through three steps: choose **the AI** (*Set up Claude* does
>   all of it), name **a project**, and add **documents**.
> - No Claude plan? You can choose Codex (on a ChatGPT plan), Antigravity (on a free Google account), a model on your
>   own computer, or no AI for now.
> - Afterwards, the sidebar takes you everywhere. <kbd>Ctrl</kbd>+<kbd>K</kbd> opens a finder, and a line at the foot
>   of the sidebar always says where your text goes.

## The first screen

<img src="../images/manual/first-use.png" alt="The first screen: the AI step, with its checklist and the Set up Claude button" width="800">

### 1. The AI

ENLENS sends the AI work to **Claude Code**, Anthropic's program for Claude, which runs on your computer signed in
with your own Claude plan. The first step shows a checklist (Claude Code installed on this computer, signed in, the
ENLENS plugin added) and one button, **Set up Claude**. The button does every step that is still open, in this order:

| Step still open | What *Set up Claude* does |
| --- | --- |
| Claude Code is not on the computer | Shows the command of Anthropic's installer (`curl -fsSL https://claude.ai/install.sh \| bash`, or `irm https://claude.ai/install.ps1 \| iex` on Windows) and runs it when you press *Install Claude Code*. It needs no administrator rights and takes a minute or two. If you would rather do it yourself, *Anthropic's set-up page* is linked. |
| You are not signed in | Opens a Terminal (macOS) or PowerShell (Windows) window with Claude Code running in it. Sign in there with your Claude plan (Claude Code opens a page in your browser for this), then close the window. ENLENS checks every few seconds and moves on by itself; *I have signed in* checks at once. If no window can be opened, the page shows the line to type. |
| The plugin is not added | Adds the ENLENS plugin to Claude Code. The plugin is what lets Claude Code take and answer ENLENS's work. |

ENLENS never sees your Claude password or login: it stays with Claude Code. The sign-in window opens in an empty
folder of ENLENS (`claude-runs/sign-in` in the data folder), with Claude Code's tools for reading files, running
commands and browsing switched off, so it cannot open your files. ENLENS runs Claude Code the same way whenever it
works for you ([How it is enforced](privacy.md#how-it-is-enforced)).

If you prefer to type the commands yourself, *Set it up yourself instead* lists them.

**No Claude plan?** Press *No Claude plan? Other options*. It offers **Codex** (on a ChatGPT plan), **Antigravity** (on
a free Google account), a model on this computer, or no AI for now. Before setting up Codex or Antigravity, ENLENS
asks you to confirm, naming the company the passages will go to (OpenAI or Google). After that, the set-up card and
its steps work as they do for Claude Code ([Codex and Antigravity](other-agents.md)).

A **model on this computer** keeps all your text on the computer, and needs no terminal:

1. If no program for running models is on the computer, *Install Ollama* downloads **Ollama** (free). It first tells
   you the size of the download (about 1.7 GB on Windows, 230 MB on a Mac), then installs and starts Ollama, with a
   progress bar. If Ollama is installed but not running (on a later day, say), press *Start Ollama*: ENLENS never
   starts an AI by itself. The first time you press a local model's *Start*, ENLENS starts Ollama for you too.
2. When Ollama runs but has no model yet, ENLENS suggests the models that **fit this computer**, judging by its memory,
   free disk space and graphics card: one recommended model, plus a smaller, quicker one and a larger, more careful
   one. Each shows its download size, how fast it will be on this computer and what it is good for. *Set up the local
   model* (or *Download …* if you pick another from the list) gets the one you choose. *Also …* adds a model for search
   by meaning (a small one for English, a larger one for many languages). There is a progress bar and a *Stop* button;
   Ollama keeps what it has downloaded and carries on from there next time. A model too large for the computer is not
   offered.
3. The downloaded model becomes your AI. *Save and test* tries it out; the model is not loaded until you press it.

Ollama downloads the model from ollama.com. None of your documents are sent. If whoever installed ENLENS has already
set up a working local model, this step is skipped. More in [A model on your own computer](local-models.md).

### 2. A project

A **project** holds one set of documents and everything you make from them: searches, codes, themes, checks and
notes. Give it a name and press *Create the project*; ENLENS opens the **Documents** page next.

Also on this step:

- **If you made a project with the command line**, *Open an existing ENLENS project folder (advanced)* opens that
  folder where it is, without copying it.
- **If a colleague sent you an invite link**, *Join with the invite link…* creates the team's project from it
  ([A storage space of your team's own](storage-space.md)).
- **If you used ENLENS on another computer**, *Import from another computer* brings over every project and your
  settings in one go ([Moving to another computer](together.md#moving-to-another-computer)).

### 3. Documents

Choose files or a whole folder. ENLENS reads these kinds of file:

| Kind | What to know |
| --- | --- |
| PDF | ENLENS reads the text from the page layout, including columns and tables ([How documents are read](how-documents-are-read.md)). Scanned pages need [Tesseract](install.md#scanned-pdfs-optional). |
| Word (.docx) | Keeps its paragraphs, headings and the page breaks Word recorded. Older .doc files cannot be read: save them as .docx or PDF first. Such files, and slides or rich text (.pptx, .rtf, .odt), are listed under the files that could not be read. |
| Web pages (HTML), text (.txt), Markdown (.md) | Read correctly even when not saved as UTF-8, for example a Hungarian text saved by Notepad, an old Latin-1 web page or a Polish text saved as ISO-8859-2. |
| Zip | Unpacked, and the files inside are added. A zip that cannot be opened (for example, a download that was cut off) is listed under the files that could not be read. |

Next, ENLENS asks **who may read these documents with AI**: Claude, only a local AI, or no AI. You can change this for
each document later ([Who may read each document with AI](privacy.md#who-may-read-each-document-with-ai)).

The list shows the title ENLENS found in each file. It warns about unreadable text and about very short files, which
are often a landing page saved by mistake instead of the report. A file that cannot be read (password-protected or
damaged) is listed with the reason, and the other files are still added.

ENLENS reads up to three files at a time, using the computer's spare processors, and adds them in the order you
chose them. If one file takes too long, for example a long scanned PDF going through text recognition, press *Stop*.
ENLENS stops that file and any not yet read, and the list names them, so you can add the rest again without the slow
file. A long list shows its first rows at once and the rest as you scroll; *Select these N* (on each group) ticks
every document in that group.

## Finding your way

![The Overview of a project](../images/overview.png)

**The sidebar**, from top to bottom:

| Part | What is there |
| --- | --- |
| The name | *ENLENS*, with the current project's name under it (click it to switch projects) and, under that, the *Team* line ([Work together](together.md)). |
| *Find a feature or page* | The finder ([The finder](#the-finder)). <kbd>Ctrl</kbd>+<kbd>K</kbd>, or <kbd>⌘</kbd>+<kbd>K</kbd> on a Mac, opens it from anywhere. |
| *Overview* | The page a project opens on ([The Overview](#the-overview)). |
| **Project** | *Documents* and *Research log*. |
| **Explore**, marked *AI on request* | *Search*, *Codes*, *Concepts* and *Themes* ([Explore your documents](explore.md)). |
| **Check**, marked *Uses the AI* | *Hypotheses* ([Check a hypothesis](check.md)). |
| The foot | A status area, then *Settings*, *Quit* and the theme button ([The foot of the sidebar](#the-foot-of-the-sidebar)). |

Each entry in the sidebar opens a **place**. Some places have more than one page, called **views**, shown as tabs under
the page title:

| Place | Views |
| --- | --- |
| *Documents* | *Documents*, *Notes* ([Highlights and notes](notes-and-log.md#highlights-and-notes)), *Bibliography* ([Your bibliography](bibliography.md)) |
| *Codes* | *By document* (which codes each document addresses, [Codes](explore.md#codes)), *Codebooks* ([Make your own codebook](codebooks.md)) |
| *Hypotheses* | *Answers*, *Evidence map* ([The evidence map](review.md#the-evidence-map)) |
| *Team* | In a project shared with a team: *Activity*, *People and settings* ([Work together](together.md)) |

If you saved a bookmark to a page in an older version of ENLENS, it still works: ENLENS opens the page where it is
now.

### The finder

Press *Find a feature or page* (or <kbd>Ctrl</kbd>+<kbd>K</kbd>; <kbd>⌘</kbd>+<kbd>K</kbd> on a Mac), type what you
are looking for and press <kbd>Enter</kbd>. Typos are fine. The finder suggests places, views and actions, and always
offers *Search the documents for "…"* with the words you typed. It uses no AI. The *Overview* has the same finder at
the top, under *What do you want to do?*.

### The AI mark

A small chip icon tells you whether a feature uses the AI. It reads *Uses the AI*, *AI on request* (the feature works
without AI, and uses it only when you press a button that asks for it) or *No AI*. You see it on the sidebar groups,
at the top of each page and beside buttons that start AI work. A separate cloud icon shows where your text goes: on the
line at the foot of the sidebar and on the line beside the *Check* button. The marks are grey, because green, amber,
red and purple are kept for judgements and answers.

### The foot of the sidebar

The status area at the foot of the sidebar has a fixed size, so the sidebar does not jump about.

- **Usually** it says where your text goes ([Where your text goes](#where-your-text-goes)).
- **While AI work runs or waits**, it shows that work instead: what is running, for how long, how many tasks are
  waiting, and which AI does them. When work is waiting for Claude Code and nothing is answering, the area turns to
  the warning colour and shows a *Start* button ([Start Claude Code](claude-code.md#start-claude-code)).

Below it are *Settings*, *Quit* and **the theme button**: a screen icon follows your computer's light or dark setting,
a sun means light and a moon means dark. Click it to switch to the next one; point at it to see which one is in use.
When an update is ready, *Update* takes *Quit*'s place ([Update](install.md#update)), and *Quit* moves to *Settings →
General*.

### The Overview

The *Overview* has the finder at the top, then every feature of ENLENS with one line on what it does, whether it uses
the AI, and what you have already made with it in this project (codes by document, a glossary, a set of themes,
answers). *Quick look at one document* is here too ([Quick look](explore.md#quick-look)).

### Where your text goes

The line at the foot of the sidebar always says which AI reads your text and where that AI runs:

| The line says | What it means |
| --- | --- |
| *Claude, on your plan · Only the passages of AI tasks leave this computer* | The usual set-up: Claude Code on your Claude plan. Only the passages the AI must read are sent to Anthropic. |
| *Codex, on your ChatGPT plan* or *Antigravity, on your Google account* | The same, with OpenAI's or Google's agent ([Codex and Antigravity](other-agents.md)). |
| *Claude, on your plan · Set up Claude Code* (or *Finish the set-up*) | Claude Code is chosen but not ready yet. Click the line to set it up. |
| *A model on this computer · The AI runs on this computer* | A local model. Your documents never leave the computer. |
| *A model on another computer · The AI runs on another computer* | A model server elsewhere, such as one on your institution's network. Only documents you allow go there. |
| *No AI model set up yet · Exploring works; checking needs one* | A local model or an API key is chosen but cannot run yet (no model downloaded, or no key). Click the line to set it up. |
| *Claude, through an API key* | Excerpts go to the Claude API, paid per use with a key ([Settings](settings.md)). |
| *Demo mode · A stand-in, not an AI: results are not findings* | No AI: a simple word-overlap stand-in answers. Use it to try the app, never for results. |

Point at the line (or reach it with <kbd>Tab</kbd>) for a short card. With Claude Code, it names the account Claude
Code is signed in to (*Signed in to Claude Code as you@university.nl*, plus the organisation on a Team or Enterprise
plan), says where the text goes and where to change it. <kbd>Esc</kbd> closes it. *Settings → AI* and the command
`enlens claude-setup` also name the account, which ENLENS reads from Claude Code (`claude auth status`).

### Every page looks alike

Every page has a title with the AI mark and one short line under it, its views as tabs, and a small **(?)** that
opens a longer explanation when you point at it or click it. Downloads are one quiet line of links (*Download Excel
(.xlsx) · CSV*). Model names and other technical facts are kept under *Technical details* and in *Settings →
Technical*, away from the working screens.

**Write in the log**, at the top right of every page, opens the research log in a panel beside the page. An entry you
write there is linked to the page you are on. The panel shows that page's entries (*This page*) or all of them
(*All*); its link *The whole research log* opens the *Research log* page ([The research log](notes-and-log.md#the-research-log)).

**Team**, the line under the project's name, is where you work with colleagues ([Work together](together.md)). In a
shared project it also shows the team's state, for example *synced 15:44* or *3 new*.

For a guided tour of a whole project, from adding documents to downloading the Excel file, see
[Your first project, start to finish](first-project.md).

---

Next: [Check a hypothesis →](check.md)
