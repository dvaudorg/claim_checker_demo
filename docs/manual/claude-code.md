[Manual](../MANUAL.md) › Claude Code

# Claude Code, and Claude in a chat

> **In short**
> - With Claude Code signed in to your own Claude plan, Claude answers every AI button of ENLENS. You need no API key.
> - ENLENS prepares the work in a queue and checks every answer; Claude Code only reads. Nothing runs until you press
>   *Start Claude Code*.
> - Separately, the **connector** lets you check claims against your documents inside an ordinary Claude chat.

## How it works

**Claude Code** is Anthropic's assistant program that runs on your computer, on your own Claude plan. When you press
an AI button in ENLENS, the work goes into ENLENS's **queue**, a list of tasks that waits until you press *Start
Claude Code*. Claude Code then hands the tasks to **helpers**, smaller Claude agents that each run on the model chosen
for that kind of task, and ENLENS checks every answer before it appears. The diagram, and which tasks Claude Code
answers: [How the AI is used and limited](how-the-ai-is-used.md#how-it-works).

Have a ChatGPT plan or a Google account instead? Codex and Antigravity work the same way:
[Codex and Antigravity](other-agents.md).

## Set it up once

Press **Set up Claude** on the first screen, or in *Settings → AI → Subscription* with Claude Code chosen
([First steps](first-steps.md#1-the-ai)). ENLENS then:

1. installs Claude Code if it is missing, after showing you the command it will run;
2. opens a window for the one-time sign-in to your Claude account, and waits for it;
3. writes the ENLENS plugin into your ENLENS folder (`claude-plugin/`) and adds it to Claude Code with the same two
   commands you would type (`claude plugin marketplace add …` and `claude plugin install enlens-run@enlens`).

Nothing else in Claude Code's settings changes. The checklist then shows three ticks.

<details><summary>From a terminal, and after a move or reinstall</summary>

- `enlens claude-setup` does the same from a terminal. With `--print-only` it only prints the two commands.
- ENLENS finds the `claude` program on the PATH or where its installers put it. To name another one, set
  `ENLENS_CLAUDE=/path/to/claude`.
- When ENLENS is moved or reinstalled with a new Python, it writes the plugin again at its next start and registers it
  with Claude Code automatically. If Claude Code refuses it, the installer's last lines (or `logs/enlens.log`) say why,
  Claude Code keeps its earlier plugin, and ENLENS tries again a day later (or sooner after ENLENS or Claude Code is
  updated). *Set up Claude* or `enlens claude-setup` retries at once. The Claude desktop app's connector entry is also
  repointed at the new Python whenever the old one is gone.

</details>

## Start Claude Code

<img src="../images/manual/waiting.png" alt="A check waiting for Claude Code, with the Start Claude Code button and the speed it runs at" width="800">

1. Press an AI button in ENLENS, for example *Check*. The page says what waits and roughly how long it will take,
   with a **Start Claude Code** button.
2. Press *Start Claude Code*. ENLENS starts Claude Code in the background for that project. Claude Code may use only
   the ENLENS queue tools and its helpers, so a passage in a document that tries to give it instructions can do
   nothing else.
3. While it works, the page and the foot of the sidebar say so, with *Stop Claude Code*. It stops by itself when
   nothing is left to answer.

> [!NOTE]
> Until you press *Start Claude Code*, nothing is answered. When work has waited about five seconds, the button
> pulses and the line beside it says *Nothing runs until you press it.* (With reduced motion switched on in your
> computer's settings, it shows a still ring instead.) The pulse stops once you press it, or once a Claude Code you
> started some other way takes the work.

The button appears wherever work waits: in a check's progress, on an answer that waits, in the status area at the
foot of the sidebar (*Start*), and beside a follow-up on a result (reading an excerpt again, reading new documents, a
second opinion, a stronger model). The first start also adds the plugin, if that was not done yet.

- *Stop Claude Code* gives the batches it had taken back to the queue at once.
- Pressing *Start* twice, or in two tabs, starts only one run. Each project's run works in a folder of its own.
- *Quit* and *Update and restart* stop the runs first. When ENLENS was closed some other way while a run was still
  working, ENLENS recognises that run when it opens again: the page shows it as working, *Stop Claude Code* stops it,
  and *Start* does not start a second one beside it.
- If a run ends with a problem, such as a usage limit, the page shows the end of its report.

### How much thought

**How much thought** (*Energy efficient*, *Balanced* or *Intelligence*), beside every *Start Claude Code*, chooses
which Claude models answer each kind of task, and how hard they think
([Which model does what](models.md#how-much-thought)). It is the same setting as in *Settings → AI*: picking it beside
*Start Claude Code* changes it from that run on. It applies to Claude only; a local model keeps its own choice.

### How fast it works

**Helpers at once** in *Settings → AI* sets how many helpers work at the same time. Each *Start Claude Code* repeats
the choice (*2 helpers at a time*) with a link to that setting.

| Helpers at once | How many | Trade-off |
| --- | --- | --- |
| Slower | 1 | Takes longest; easiest on your plan's limits. |
| Normal | 2 | The default. |
| Faster | 4 | Done sooner; uses up your plan's limits faster. |

A run already working keeps the number it started with; the line that says Claude Code is working shows how many
helpers it has.

To set the helpers for one run only, open **Choose the helpers for this run**, folded beside *Start Claude Code*. It
lists each helper that has work waiting, with its model, what it would answer and how much waits (*Labeller haiku ·
Codebook labels · 7,868 waiting*). Set how many of each work at once (0 leaves that work for a later run), and
**Helpers at once, in all** (1 to 8). The fold then says *changed*; picking the speed again undoes it. Work that comes
in during the run for a helper you did not list (an unsure answer for the auditor, say) gets one helper.

### At your plan's usage limit

When Claude Code stops because your plan's usage limit is reached, the queue keeps the work. What happens next is set
by *At your plan's usage limit* in *Settings → AI*, next to the local model for documents only a local AI may read:

- **Wait and continue later**: start Claude Code again when the limit resets. The page says when, if Claude Code
  said it.
- **Carry on with the local model**: the page offers the local model's own *Start*. Once you press it, the model on
  your computer answers what waits, for the documents it may read. A local model must be chosen for this. It never
  starts by itself. Its other answers count and record which model gave them, but its judgements of excerpts are only suggestions that wait for yours ([Suggestions only](local-models.md#suggestions-only)).

### Or type it yourself

You can also start the same work by typing in Claude Code, opened in any folder:

```text
/enlens-run Pilot              # every kind of task waiting in the project Pilot
/enlens-run Pilot label        # only the labels
/enlens-run Pilot --parallel 4 # four helpers at once: faster, but uses your plan's limit faster
/enlens-run Pilot --helpers checker=2,labeller=1   # only these helpers, this many of each at once
```

Without `--parallel`, a typed run uses the speed chosen in ENLENS. With `--helpers`, the helpers you do not name do
nothing in that run, and `--parallel` (if given) caps the total. The helpers are *labeller*, *linker*, *namer*,
*reader*, *extractor*, *checker* and *auditor*. ENLENS shares the helpers out among the kinds of task in the queue's
order, and never starts more than it has batches for. The speed counts the helpers of one run only: Claude Code
started from ENLENS and from a terminal at the same time runs the helpers of both.

`/enlens-run` hands each kind of task to its helper, on the model ENLENS names for it
([Which model does what](models.md)), and reports what is done and what is left. The helpers can use only the ENLENS
queue tools: they see nothing but the passages handed to them and write nothing but answers. ENLENS checks every
quote; a wrong one is sent back to be answered again. An unsure answer (certainty under 60%), or one rejected twice,
goes once to a stronger model.

## Following the work

You follow the work in ENLENS: on the page that waits, and at the foot of the sidebar, where the work takes the place
of the line that says where your text goes.

| The foot of the sidebar says | Meaning |
| --- | --- |
| *Claude Code is working*, or the name of the work, with how long it has run and how many tasks are left | Claude Code is answering. |
| *Not running · 120 tasks waiting*, with a *Start* button | Work waits, but nothing answers it: Claude Code was not started, or no run is working. |
| *Paused*, and on the page *Paused at 340 of 7,868 labels. To go on, type /enlens-run Pilot in Claude Code.* | Work waits, nothing is taken, and no answer has come for three minutes. |

*Settings → AI → Work waiting for Claude Code* lists what waits, kind by kind: how many wait, are being answered or
are done, the model and helper, and how long it should take. There you can put a kind first (*Do first*), keep it back
(*Hold*) or take it out (*Remove*). A kind on *Hold* goes to no one until you press *Go on*: not to a helper already
at work, not to your local model, not to *Answer them here instead*, and not to the command line (`enlens run`,
`enlens queue run`, `enlens export-tasks`). A page that waits for it
says it is on hold.

A check waits under *Hypotheses* as *Waiting for Claude Code*. ENLENS does at once what needs no AI;
the steps that do (extra search words, splitting into parts, judging the excerpts) wait for Claude Code. It finishes when the answers arrive, even if the app was closed
meanwhile.

**Stopping.** A run can stop at any moment: a usage limit, a closed laptop, <kbd>Ctrl</kbd>+<kbd>C</kbd>. A batch
taken and not answered goes back to the queue after 30 minutes, and the next `/enlens-run` goes on where it stopped,
so nothing is lost. *Stop* on a waiting page takes out of the queue the tasks no run has taken yet; a waiting check
is removed whole.

**Tests with Claude Code.** Two tests compare answers without touching your results: *Label a sample of up to 50 again
first* (before a labelling run on the Codes page) and *Test a model before trusting it* (in Settings). With Claude
Code, they put their tasks in the queue of a temporary copy of the project, named on the waiting page; to answer them
by hand, type `/enlens-run "<that name>"`. The copy is removed when the test ends, so nothing of it is stored.

<details>
<summary>The connector's queue tools (used by the plugin, not meant for a chat)</summary>

`queue_status`, `next_tasks` (hands out a batch, claimed for 30 minutes), `submit_answers` (each answer is
quote-checked, then stored or sent back with its problems listed) and `release`. ENLENS starts Claude Code for a
project with `claude -p "/enlens-run:enlens-run <project>"`, run in the ENLENS folder.

</details>

## Claude in a chat: the connector

The **connector** lets Claude check claims and hypotheses against your documents inside an ordinary chat, in the
Claude desktop app or in Claude Code. Claude reads and judges on your Claude plan, with no API key. Only the passages
shown to it (about 8,000 characters a round) leave your computer. The connector itself is a small program on your
computer: it keeps the projects, picks the passages, checks every quote against the source and keeps the history. It
uses the same projects as the app, so a check made in a chat appears in the app (judged by "claude (chat)") and the
other way round.

### Set it up

```bash
enlens-mcp --install-claude-desktop      # adds the connector to the Claude desktop app's config (keeps a .bak copy)
```

Then quit and reopen the Claude desktop app. To add it by hand instead, `enlens-mcp --print-config` prints the block
for the desktop app's config file and the exact `claude mcp add …` command for Claude Code. Both start the connector
with the Python it was installed in. Add `--home FOLDER` to either command if your projects are not in `~/enlens`. A
git copy of ENLENS needs the `connector` extra.

### Use it

Write in the chat as you would to a colleague:

- "Make a new project called Morocco from ~/Downloads/morocco_sources.zip" (give a path: files attached to the chat
  do not reach the connector)
- "Use my pilot folder ~/enlens/pilot as a project called Pilot"
- "In Pilot, check this hypothesis: hydrogen leakage along the value chain undercuts its climate benefits, because
  leaked hydrogen extends the lifetime of methane." (Claude splits a compound hypothesis into parts and checks each)
- "Read more passages", or "Try a different search", when nothing was found
- "Show me my recent checks in Pilot"
- "In Pilot, where do the documents talk about electrolyser imports?", "Which SDG targets does the IEA Africa outlook
  address?", "What does Pilot call PEM electrolysis, and in which documents?"

When you add documents, Claude asks you who may read them with AI. Until the project has a default, nothing is added
without your answer. Claude cannot open documents wider than the project's default (for example *Claude may read it*
where the default is *Only a local AI*): only you can, on the Documents page.

<details>
<summary>The connector's tools</summary>

`list_projects`, `create_project` and `add_sources` (they pass your answer as `ai_access`; documents added earlier
that follow a default nobody chose are left as they were), `use_folder_as_project` (a folder made with the command
line, whose default was never chosen, asks the same question first), `list_documents`, `list_frameworks`,
`suggest_targets`, `start_check`, `submit_grades`, `more_passages`, `get_check`, `list_checks`, `search_corpus`
(concordance lines, so Claude can look around before proposing a hypothesis), `document_profile` (a document's codes
with their passages) and `find_concept` (a concept's wordings and documents). A recorded demo of a session is in
[connector_demo.html](../connector_demo.html).

</details>

If the Claude app does not show the connector, look for an error in its connector settings. Running `enlens-mcp` in a
terminal shows any start-up problem; it then waits for the app, and <kbd>Ctrl</kbd>+<kbd>C</kbd> stops it.

---

Next: [Codex and Antigravity →](other-agents.md)
