[Manual](../MANUAL.md) › Which model does what

# Which model does what, and what is recorded

> **In short**
> - Each kind of AI task goes to the model that suits it: the many quick labels to a small model, the judging of
>   excerpts to a larger one.
> - On Claude Code, the recommended models follow your Claude plan; every other provider and agent has three tiers
>   from its own current models. A model you choose yourself always comes first.
> - Every answer records how it was made, and every Excel download ends with *How these results were made*.

## The model of each kind of task

| Task | Claude Code and the Claude API | Steps up to | A local model |
| --- | --- | --- | --- |
| Codebook labels, how concepts relate | Haiku | Sonnet | the small model, if chosen |
| Names of groups of concepts | Haiku | Sonnet | the main model |
| Search words, splitting a hypothesis, theme names, references ("it", "they") | Sonnet | Opus | the main model |
| Codes from a theory document, code definitions from examples | Sonnet | Opus | the main model |
| A framework from several theory documents | Opus | | the main model |
| Judging excerpts, reading one again | Sonnet (high effort) | the auditor | the main model |
| Second opinion | the auditor (Opus, or Fable if switched on) | | the second model |

These are the models for a **Pro** plan on Claude Code; other plans differ ([Models that suit your Claude
plan](#models-that-suit-your-claude-plan)). The **auditor** is the strongest model ENLENS uses for second opinions and
hard cases. A model you choose in *Settings → Technical → AI model per task* comes first.

A task **steps up** to the stronger model once: when its answer's certainty is under 60%, after two rejected answers,
or when you press *Ask a stronger model*. If you chose the model yourself, it can only step up to a stronger one: Fable never
steps up, and Opus steps up (to Fable) only when *Let the auditor use Fable* is on. The result page says when a check
had nothing to step up to. Why these defaults, and how
well they did against answers checked by hand: [MODEL_CHOICE.md](../MODEL_CHOICE.md).

### How much thought

*How much thought*, beside every *Start Claude Code* and in *Settings → AI*, moves each kind of task up or down the
ladder of Haiku, Sonnet and Opus (on Codex, Antigravity and other cloud providers, along the provider's three tiers in
[the next table](#the-recommended-models-of-each-provider)).

| Choice | What it does |
| --- | --- |
| **Energy efficient** | Starts each kind of task one model lower (judging excerpts never below Sonnet) and asks for low effort. Easiest on your plan's limits and on energy. |
| **Balanced** | The table above. |
| **Intelligence** | Starts each kind of task one model higher and asks for high effort. Uses up your plan's limits sooner. |

"Effort" is how long the model may think before it answers; ENLENS asks for it where the model takes one (Claude
Code's helpers, OpenAI's and Codex's reasoning effort, Antigravity's `--effort`). An unsure answer still steps up to a
stronger model, where there is one. A model chosen per task still comes first, *Let the auditor use Fable* stays a
switch of its own (Claude only), and a local model keeps its own choice. This setting can change results, as any
change of model can; each answer records its model.

### The recommended models of each provider

With providers other than Claude, ENLENS uses three tiers: **small** (labels and links), **middle** (judging
excerpts, search words and the rest) and **strong** (second opinions and hard cases). For each provider and agent,
ENLENS keeps a list of models per tier, best first, and takes the first one your key or plan offers, so a new version
of ENLENS brings newer models by itself. A model you choose per tier comes first. The lists were checked on the
makers' pages on 18 November 2026.

| | Small | Middle | Strong |
| --- | --- | --- | --- |
| OpenAI (API key), Azure OpenAI (deploy these) | GPT-6 Luna | GPT-6.2 Sol (else GPT-6.1 Sol) | GPT-6.2 Astra (else GPT-6 Astra) |
| Google Gemini (API key) | Gemini 3.5 Flash-Lite | Gemini 4 Hydrogen (else Gemini 3.8 Flash) | Gemini 4 Carbon (else Argon, else Hydrogen) |
| Mistral (API key) | Mistral Small (else Ministral 8B) | Mistral Small | Mistral Large |
| OpenRouter | Gemini 3.5 Flash-Lite (else GPT-6 Luna) | GPT-6.2 Sol (else Gemini 4 Hydrogen) | GPT-6.2 Astra (else Gemini 4 Carbon) |
| **Codex** (ChatGPT plan) | GPT-6 Luna | GPT-6.2 Sol (else GPT-6.1 Sol) | GPT-6.2 Astra (else GPT-6 Astra) |
| **Antigravity** (Google account) | Gemini 3.8 Flash | Gemini 4 Hydrogen (else Gemini 3.8 Flash) | Gemini 4 Carbon (else Argon, Hydrogen, Gemini 3.8 Flash) |

- **Free Google account.** Antigravity then offers only Gemini 3.8 Flash, so every task uses it. Google AI Pro adds
  Gemini 4 Argon and Hydrogen, and Ultra also Gemini 4 Carbon; ENLENS follows the models your plan lists.
- **Where tasks go.** Claude's ladder maps onto the three tiers: Haiku's tasks (labels and links) go to small, Sonnet's
  (most tasks, judging excerpts) to middle, and the auditor's (second opinions, and hard cases that step up) to
  strong.
- **Azure** has no list of models: you type the name of each deployment, and the table says which models to deploy.
- **Not measured.** The defaults, the tiers and how they route were measured on Claude only; for the others, check the
  answers before you rely on them ([Codex and Antigravity](other-agents.md)).

### The mix of local and Claude

When you use both an agent on your plan (Claude Code, Codex or Antigravity) and a local model for the documents only a
local AI may read, *Sharing the work* (*Settings → AI → Documents only a local AI may read*) decides which model
answers first:

| Mix | The local model answers first | Claude answers |
| --- | --- | --- |
| Mostly local | every kind of task but second opinions | second opinions, and what the local model passes up |
| Balanced | labels, concept links, search words, splitting a hypothesis, theme names, references | judging excerpts, second opinions, the SDG pack, and what the local model passes up |
| Best quality (the default) | only the documents marked *Only a local AI* | everything else |

A task the local model answered goes up to Claude, who reads it again, when the local model was unsure (certainty
under 60%), when its answers failed the quote check three times, or when it judged an excerpt as contradicting the
hypothesis (a contradiction decides an answer). Only tasks from documents Claude may read go up. Meanwhile the local
answer counts, except for a judgement of an excerpt: that is only a suggestion and counts for nothing
([Suggestions only](local-models.md#suggestions-only)). Because of that, under *Mostly local* every excerpt that Claude
may read is also read by Claude, and Claude's judgement is the one that counts.

Without a local model that answers, Claude answers everything. Claude Code's helpers leave the local model's share
alone, and the list of waiting work shows it as *for your local model*. In work Claude also does, the local model's
share waits for the local model's own *Start* ([The local model's own
Start](local-models.md#the-local-models-own-start-and-your-computers-memory)). This setting can change results.

### Agreement between routes

*Settings → Technical → Agreement between routes* shows, on your own documents, whether your local model is good
enough for a kind of task. A **route** here is the way an answer is made: by Claude or by your local model. The card
appears when Claude (Claude Code or the Claude API) and a local model are both set, and a project is open.

1. Choose a kind of task and how many tasks to compare (10 to 100; 30 to start with).
2. Read what the box says before anything starts: how many tasks your local model will answer, how many Claude will
   (on your plan, or your API credit), and how many are left out because Claude may not read their documents. An
   answer a task already has from a route is reused, so only what is missing is asked.
3. Press *Compare the routes*.

Both routes answer the same tasks, and ENLENS compares the two answers decision by decision: the judgement of each
excerpt for checks, second readings and readings again; whether each suggested code applies, for labels; the relation
of each pair of terms, for links. Themes, search words, hypothesis splits and references give no single decision to
compare, so they are left out. The result is the share of identical decisions and Cohen's kappa, which discounts the
agreement that chance alone would give (1 is full agreement, 0 is chance). With a kappa of 0.8 or more the local model
is good enough for that kind of task; from 0.6 it is fair (review what it answers); below that it is poor (let Claude
read these).

This is only a measurement. It runs only when you press the button and changes none of the project's results; the
passages sent to Claude are noted in the list of what left your computer. Each comparison that runs to its end (not
one you stop) is kept, with its date, in the project on this computer. Under the box, *Earlier comparisons* lists them,
newest first: the kind of task, how many were compared, kappa, the share that agree, the two models' names and the
ENLENS version. A new result shows its kappa beside the last one of the same kind (for example "Kappa 0.62 on 3 Nov
2026 → 0.71 now"), so you can see whether a different model or a new version helped. The list describes the local
model on this computer, so it does not travel to colleagues with the project. Agreement is not correctness: Claude is
not always right either.

### Models that suit your Claude plan

On Claude Code, ENLENS finds out your plan by itself (from `claude auth status`, when the app starts, when it looks
at the queue and before a run). Work that waits follows a new plan at once.

| Plan | Recommended models |
| --- | --- |
| Free | No Opus or Fable. Haiku for most tasks (search words, splitting a hypothesis, theme names, references, labels, links), stepping up to Sonnet when unsure; judging excerpts, second opinions and the SDG pack's reference claims on Sonnet. |
| Pro, or a plan ENLENS does not recognise (Ultra, for now, or no plan found yet) | Sonnet for most tasks, Haiku for the many labels and links, Opus for second opinions and the hard cases (and the SDG pack's reference claims and checks). |
| Max, Team, Enterprise | Opus for most tasks, checks included. Haiku and Sonnet only where there are many tasks at a time and speed matters: labels and links (Haiku), references and the SDG pack's extraction (Sonnet, stepping up to Opus). A check on Opus has no stronger model unless *Let the auditor use Fable* is on, and the result page says so. |

If Claude Code names the plan wrongly, or not at all (when it is signed in with an API key), set it under *Settings →
Technical → AI model per task → The recommendations follow*. The Claude API and local models do not follow the plan.
Claude Code itself may need a paid plan.

**Fable.** The auditor (second opinions, and checks read again by a stronger model) runs on Opus, or on Sonnet on a
Free plan. *Let the auditor use Fable* (*Settings → AI*) switches it to Fable, Anthropic's strongest model. In Claude
Code, Fable may be billed from usage credits instead of your plan; Claude Code's model picker then says *Requires usage
credits*.

**Cost.** With the Claude API, checking one part of a hypothesis takes two calls of a few thousand tokens each. With
Claude Code it counts against your plan's limits; with a local model it costs only time.

## What every answer records

| Recorded | Notes |
| --- | --- |
| The model and its exact version (digest) | The digest is a short fingerprint of the model file; Claude Code gives no digest. |
| The prompt version | Changes whenever ENLENS's prompt text changes, so old and new answers stay apart. |
| The seed (42 by default) and temperature 0 | Only a local model takes these: the seed sets a repeatable starting point, and temperature 0 tells the model to pick the most likely wording rather than varying it. Claude Code and the Claude API take neither, so their answers are not repeatable the way a seeded local model's are. |
| The route (Claude Code, Codex, Antigravity, the Claude API, another cloud provider, a local server), the provider and the model's exact name, and the helper | With Claude Code, also the model set for that helper and when its batch was claimed and answered. |
| Whether the answer came from the stronger model | |
| The ENLENS version that made it | For every answer, codebook label and set of themes; each check records the version that started it. |
| The reader that read each document | See [How documents are read](how-documents-are-read.md). |

*How these results were made* (at the end of every Excel download, and in the app) lists them per kind of task. To
measure how much two readings by Claude Code differ, the command line has acceptance runs
(`enlens acceptance queue … --again`; [The command line](command-line.md)).

## Results across versions

Researchers compare results made with different versions of ENLENS, so ENLENS never redoes anything by itself:

- When a project holds results an earlier version made, the *Overview* says so in one line under its cards. Those
  results stay as they were made.
- A new reader reads only documents added after the update. The documents you have keep their text, and every quote
  and judgement in them stays where it is, until you move one to the new reader
  ([Read with the new reader](reading.md#read-with-the-new-reader)).
- A change that can give other answers for the same documents is listed in the changelog under *Changes that can
  alter your results*, and announced one minor release ahead.

---

Next: [Settings →](settings.md)
