[Manual](../MANUAL.md) › How the AI is used and limited

# How the AI is used and limited

> **In short**
> - The AI reads passages and answers with a quote. ENLENS prepares every task, checks every answer, and lets your
>   own judgement override the AI's.
> - Each document has a setting for which AI may read it, and ENLENS's code enforces it. Which model answers depends
>   on the kind of task and on your plan.
> - An AI answer is only model output until you review it: a checked quote proves the words are in the document, not
>   that the judgement follows from them.

This page explains the AI's part. To set up and start the AI, see [Claude Code](claude-code.md) or
[Codex and Antigravity](other-agents.md). For privacy, see [Privacy](privacy.md) and, for an ethics application,
[PRIVACY.md](../PRIVACY.md); for a methods section, [METHODS.md](../METHODS.md#the-ais-part-and-reproducibility).

## Where the AI is used

Most of ENLENS needs no AI: search, key terms, the keyword codes, the glossary and themes found by shared words
([Explore your documents](explore.md)). The AI adds readings on top, each one backed by a quote: which codes of a
codebook a passage addresses, how two terms relate, names for themes, what "it" or "they" refers to, the judgements of
a check, reading an excerpt again, a second opinion, and the tasks of the [SDG pack](sdg-pack.md). None of these
starts until you press its button ([How it works](#how-it-works)).

## How it works

```mermaid
flowchart LR
    A["You press an AI button<br/>(check, label, name themes…)"] --> Q["ENLENS puts the work<br/>in its queue"]
    Q --> S["Start Claude Code<br/>(or Codex, Antigravity)"]
    S --> H["The agent hands it to helpers,<br/>each on its own model"]
    H --> V["ENLENS checks every answer<br/>(quotes, format)"]
    V -- "a wrong quote" --> H
    V --> R["The result appears in ENLENS"]
```

Claude Code can answer every kind of AI task in ENLENS, including the model tests and the SDG pack's tasks. ENLENS
never sees your Claude login (Claude Code keeps its own) and never runs on anyone else's plan.

Claude Code is not the only way to use a plan you already pay for. **Codex** (OpenAI, on a ChatGPT plan) and
**Antigravity** (Google, on a Google account) answer the same queue in the same way, and only the passages inside the
tasks go to the company behind the agent you chose ([Codex and Antigravity](other-agents.md)). ENLENS has not yet
tried either with a real account, and its defaults were measured on Claude only. Other providers can be used with an
API key ([Settings](settings.md#an-api-key-claude-or-another-provider)).

In a shared project, each person chooses their own AI and provider, within the providers the project's owner allows
(any, unless the owner sets a limit). The [AI log](#the-ai-log) records who ran which AI work, with which provider and
model.

Whoever runs a shared installation that works unattended can use the **Claude API** with the team's key instead. It
answers the same queue with the same models per task (`enlens queue run --backend anthropic`;
[The command line](command-line.md)).

## What it may read

Every document has a setting: *Claude may read it*, *Only a local AI* or *No AI*. ENLENS's code checks it when each
task is made and again when it is run; it never relies on an instruction in a prompt. A task that contains a passage
of a restricted document is therefore never handed to a model that may not read it. What goes where, and how it is
enforced: [Privacy](privacy.md#what-goes-where) and [How it is enforced](privacy.md#how-it-is-enforced).

## Which model answers

Each kind of task goes to the model that suits it: the many quick labels to a small model, the judging of excerpts
to a larger one. An unsure answer goes once to a stronger model. A model you choose yourself always comes first. The
full table, how much thought each task gets, and how work is shared between a local model and Claude:
[Which model does what](models.md).

## What keeps it honest

- **Every quote is checked** against the source, word for word. A quote that is not in the text is sent back and
  never used ([How a check reaches its answer](how-a-check-works.md#what-a-check-does)).
- **Your judgement wins.** You review the AI as you would a co-coder: your judgements replace its own and always
  count. A local model on your computer only makes suggestions when it judges excerpts: each one waits for your
  judgement, and only yours counts ([Suggestions only](local-models.md#suggestions-only)).
- **Every answer records how it was made**: the model, the prompt version, the route and the ENLENS version
  ([What every answer records](models.md#what-every-answer-records)). Claude Code and the Claude API take no seed, so
  asking again can give another answer. A seeded local model repeats itself more often, but not always: its engine,
  recorded with each answer, can word an answer differently.
- **ENLENS redoes nothing by itself** when a new version comes: results stay as they were made
  ([Results across versions](models.md#results-across-versions)).

## The AI log

The **AI log** has one row for each time AI work sent excerpts of the project's documents to a cloud provider. Open
it from the link under the title of the [research log](notes-and-log.md#the-research-log) (*AI log: who ran which AI
work, with which provider*). A row says:

- who sent the excerpts (you, or a colleague by name), to which provider, through which route (Claude Code, Codex, an
  API key…) and on which model;
- what kind of task it was (a check, the Profile's AI pass, theme names…) and when;
- how many excerpts from how many documents, and what it was about: the hypothesis, codebook, themes or document, as a
  link when your copy of the project holds it.

You can filter it by person and by provider. In a team, colleagues' rows arrive with the sync, for the documents your
copy holds; work a colleague has not shared shows only as *work not shared with the team*. Rows written before the AI
log existed name nobody in a shared project (*not recorded*); in a project you work on alone, they are yours. The page
only shows what happened: it has no settings, and it sends nothing anywhere.

## What it cannot promise

A judgement is model output until you review it. "No evidence found" is about the passages the AI read, not about
all your documents. And a model's certainty is its own estimate, not a measure of being right. These and the other
limits, with how to work with each: [Troubleshooting and limits](troubleshooting.md#limits).

---

Next: [Privacy: what leaves your computer →](privacy.md)
