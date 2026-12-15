[Manual](../MANUAL.md) › A model on your own computer

# A model on your own computer

> **In short**
> - No Claude plan, or documents that must stay on your computer? An AI model that runs on your own computer keeps
>   every word of them there.
> - Choose *A model on this computer*: ENLENS installs Ollama and then sets up a model that suits your computer, each
>   with one button. You need not pick a model yourself.
> - A local model only **suggests**: every excerpt it reads waits for your own judgement, and only your judgements
>   decide an answer.

## Getting one

Choose *A model on this computer* on the first screen, or *Local model* in *Settings → AI*. A local model needs a
**model server**, a program that runs AI models on your computer. When none is found, the step offers **Ollama**, a
free one:

- *Install Ollama* first says how big the download is (in November 2026 about **1.7 GB on Windows** and **230 MB on
  a Mac**) and how much free disk space it needs (about four times that), before anything is downloaded. ENLENS then
  downloads Ollama's own installer from ollama.com, checks that Ollama signed it, installs it (on Windows in your user
  folder, with no administrator rights; on a Mac in *Applications*) and starts it, with a progress bar and *Stop*. On
  Linux, Ollama's installer asks for your password, so ENLENS opens a terminal window that runs it.
- Ollama installed but not running: press *Start Ollama*. ENLENS starts nothing to do with AI by itself, neither when
  it opens nor when a page is shown. Ollama starts with the first *Start* of a local model (or of search by meaning,
  when that needs it), and right after an install when Ollama's installer did not start it.
- **Stop frees the memory.** *Stop* on a job, or on the local model's side of it, unloads the local model once it has
  finished the item in hand, instead of leaving it in memory for Ollama's usual 15 minutes. When a job ends by
  itself, a model that runs on Ollama's usual engine (llama.cpp) stays loaded; a model on Ollama's MLX engine (on a
  Mac) is unloaded at once, because it keeps growing.
- To do it yourself, *Download Ollama's installer* gets the installer file (ollama.com's own download page now leads
  with a line to type in a terminal).

Then *Set up the local model* sets up the model chosen for this computer, with one button. ENLENS reads the
computer's memory, graphics card and free disk space, and picks one of three tiers:

| Computer | What the local model does |
| --- | --- |
| Small (about 8 GB of memory, or no graphics card) | **Explorer**: points at the sentence of each excerpt that bears on your hypothesis and sorts the reading order. It judges nothing. |
| 16 GB | **Suggestions**: marks the sentences that bear on your hypothesis and suggests a judgement for each excerpt. |
| About 24 GB or more | **Suggestions**, from a larger model (not measured yet). |

Nothing is downloaded or started before you press the button. ENLENS also sets how much text the model takes in at
once (its context length), switches its reasoning off for checks (with it on, one check took 114 seconds instead of
9) and sends a fixed seed. The models' names show only under *Settings → Technical → The local model*, where you can
choose another one. If you set up a model yourself earlier (qwen3:8b, say), it keeps working; the same place offers
the one chosen for your computer, downloaded only if you press *Download*.

ENLENS reckons a model's memory from what ENLENS's own tests measured in November 2026: the model file, the memory
it needs beyond it, its context, and on a Mac the memory Ollama's MLX engine adds over a long run
([Long runs](#the-local-models-own-start-and-your-computers-memory)). It offers a model only when that fits in the
memory and on the disk with room to spare.

For search by meaning, ENLENS uses a small second model: *nomic-embed-text* (about 0.3 GB, English) or *bge-m3* (about
1.2 GB, many languages) ([First steps](first-steps.md#1-the-ai)). None of your documents are sent anywhere for it.

Other model servers work too: **LM Studio**, **llama.cpp**, **Jan** and **vLLM**, which all speak the same language as
OpenAI's servers ("OpenAI-compatible"). In [LM Studio](https://lmstudio.ai), load a model and choose *Developer →
Start server*.

In a terminal instead:

```bash
ollama pull qwen3.5:4b           # the local model ENLENS chooses for a 16 GB computer
ollama pull nomic-embed-text     # optional: search by meaning (English)
ollama pull bge-m3               # or this one for many languages: an English hypothesis also finds Dutch or French passages
```

Besides answering everything, a local model can be used in two other ways:

- **Only for some documents**: mark them *Only a local AI*, and choose the model in *Settings → AI → Documents only
  a local AI may read* ([Privacy](privacy.md#who-may-read-each-document-with-ai)).
- **For everything, with no cloud at all**: whoever installs ENLENS starts it with `--local-only`
  ([Settings](settings.md#for-whoever-installs-enlens)).

When no local model is chosen, or the chosen one is not installed, ENLENS uses one the model server already holds in
memory (so nothing extra is loaded), or else the one downloaded most recently. The model test says which one it used.

## Choosing and tuning

What ENLENS asks of a model is harder than a chat: quotes copied word for word, a fine line between "partly
supports" and "on the same topic", and answers in a fixed format (JSON). ENLENS gives Ollama and the
OpenAI-compatible servers the exact shape the answer must have, so even small models answer in the right format; the
quality of the judgement depends on the model.

| Topic | What to know |
| --- | --- |
| **Size** | ENLENS chooses by memory ([Getting one](#getting-one)). Larger models judge better and are slower; none of them decides anything, because a local model only suggests. |
| **Context** | Context length is how much text the model can take in at once. ENLENS sets it on every Ollama request (Ollama's own default is much smaller and cuts long prompts silently). By default it is automatic: the smallest of 8,192, 12,288, 16,384 or 32,768 tokens that fits your largest task (8 excerpts without reasoning needs 8,192). ENLENS keeps that number fixed between requests so Ollama does not reload the model. Working memory grows with context (for `qwen3:8b`, about 1.2 GB at 8,192 tokens and 2.4 GB at 16,384). *Settings → Technical* shows the active length and lets you set a fixed number instead. With LM Studio or llama.cpp, set it when loading the model: 16,384 covers every task in ENLENS. |
| **Memory** | ENLENS loads no model of its own and makes one model call at a time. On Ollama, a second opinion unloads the main model first and unloads itself when done, so two models are never in memory together. LM Studio and other OpenAI-compatible servers have no standard way to unload a model, so their own setting decides (LM Studio can keep only one model loaded). Memory and documents only a local AI may read: [The local model's own Start](#the-local-models-own-start-and-your-computers-memory). |
| **Reasoning** | For models that reason before answering (Qwen 3 and 3.5, for example), *Settings → Technical → The local model → Reasoning* (Ollama) has four choices: *Off* (the fastest), *Only when judging excerpts* (where reasoning can help; not for search words or splitting a hypothesis), *On for every step*, and *Model's default*. |
| **Reasoning budget** | 1,500 tokens (roughly words) unless you change it. A model still reasoning at the budget is stopped and asked to answer at once from its notes. At 20 tokens a second that is at most about 75 seconds of reasoning per judgement; with *Only when judging excerpts*, a check takes a minute or two per part instead of half an hour. Reasoning text a server puts before the answer is ignored. |
| **Embeddings** (search by meaning) | `nomic-embed-text` (fast, English), `mxbai-embed-large`, or `bge-m3` (many languages). Setting up search by meaning reads every passage once (minutes for ten thousand passages); after that a search costs one short call. With numpy installed the comparison is instant; without it, about half a second per search on ten thousand passages. Choose the model in *Settings → Documents*. |

> [!TIP]
> Whether reasoning judges better depends on the model. Compare with
> `enlens --ws pilot benchmark --model … --think off` and `--think judging` before relying on it.

**Cost and time.** With a local model a check costs nothing but time: from seconds to several minutes per call,
depending on the model and the computer.

## Test a model before trusting it

Before you rely on a local model, test it: *Settings → Technical → Test a model before trusting it*, or in a
terminal:

```bash
enlens --ws pilot benchmark --backend ollama --model qwen3:8b --sample 30
```

The test runs the model on tasks from ENLENS's pilot project (the `pilot` folder that comes with the package: sources
on a green-hydrogen value chain), which Claude Opus 5.5 has already answered. It reports, for each kind of task: the share of usable answers, the share with a quote not in the text, how often it agrees with
Opus (the same status, and Cohen's κ, which discounts agreement by chance), and the seconds per task. Nothing is
stored.

| Verdict | Rule of thumb |
| --- | --- |
| Good enough to use, with review | at least 90% usable and κ 0.6 |
| Usable for a first pass | at least 75% usable and κ 0.4 |

Agreement with Opus is not correctness, but a model that often disagrees with it will also often disagree with your
reviewers.

**Certainties are the model's own estimates.** They mean little until you compare them with your own judgement
([How sure the AI must be](how-a-check-works.md#how-sure-the-ai-must-be)).

**Repeatable results.** ENLENS sends a fixed seed (42 unless you change it) and temperature 0 with every request.
With each answer it records the exact model build, the engine Ollama ran it on (MLX or llama.cpp), how far the model
was compressed (its quantisation) and Ollama's version: the *Engine* column of *How these results were made*. Even so,
asking again can give a differently worded suggestion, because the engine does its sums in a slightly different order
depending on what it read just before. In ENLENS's tests the same words came back about 6 times in 10 on a Mac's MLX
engine (9 in 10 on llama.cpp), and the same overall suggestion 19 times in 20.

*Settings → Technical → Repeatable results* says "not guaranteed" for a model on MLX without asking it (two questions
in a row would look repeatable when a long run is not). For other models it asks the same question twice; on the
command line, `enlens backend-check --repeatable` does the same. None of this changes your answers, because a local
model's suggestions decide nothing.

## Suggestions only

A local model **never decides an answer**. Every excerpt it reads goes to *Awaiting manual review* on the result,
with what it found: the sentence it marked, highlighted, and (from the 16 GB tier up) the judgement it suggests, as
*The local model suggests: supports*. No certainty is shown. To accept a suggestion, press *Agree*; the small tier
only points at a sentence, so there you choose the judgement yourself. The answer of a check comes only from your
judgements (and from Claude's, for documents Claude may read). Until you judge the excerpts, the check says *Waiting
for your judgement*, and so do the Excel rows, the list of answers and the evidence map.

In checks made with earlier versions of ENLENS, a local model's judgements counted. Those checks keep their
answers, as ENLENS changes no result in silence. The result says how many of its judgements were made that way, and
reviewing them (*Agree*, or judging differently) makes them yours.

**The small tier's short answer.** In ENLENS's tests the smallest model could not finish a check: it quoted whole
passages until its answer was cut off. So it answers in a short form instead. ENLENS numbers the sentences of each
excerpt, the model names the sentence that comes closest to the hypothesis (or to its opposite) in each excerpt that
bears on it, and ENLENS cuts the quote itself, so the quote is always in the excerpt. The small model does not suggest
which way an excerpt leans: that is not measured well enough yet.

## The local model's own Start, and your computer's memory

In work that Claude also does, your local model never starts by itself: starting Claude and starting the local model
are two separate clicks. While Claude reads its excerpts, the excerpts of documents marked *Only a local AI* (and the
local model's share of the work, if you set one under *Sharing the work*) wait for the local model's own *Start*.
One press covers the whole job. The local model then reads beside Claude, with a line saying what it is doing and its
own *Stop*, which lets it finish the excerpt in hand and then wait again.

Work you start for the local model alone, with its own button, needs no second click. Work that only the local model
may do, but that another button asked for, waits for its *Start* as well. For example, *Name the themes*, when every
theme comes from documents marked *Only a local AI*, says so on the Themes page and loads nothing until you press the
local model's *Start*.

A local model needs about as much memory as its size (a 9-billion-parameter model about 8 GB). On Ollama, ENLENS
does not start it when this computer clearly has too little memory free: starting it anyway pushes every other
program out to disk and can all but freeze the computer. The progress then says why, and the local part waits. You
can:

- close programs you do not need and press *Start* again;
- choose a smaller local model in *Settings → AI*;
- stop the job: those excerpts then wait on the result as *Waiting for your local model*, to start from there later;
- press *Start it anyway*, if you accept that the computer may become very slow until the model has finished.

You need not start the model at all: *Judge it myself*, beside *Start*, hands those excerpts to you. They wait under
*Awaiting manual review*, no model reads them, and your judgement counts like any other. If you change your mind,
*Read them again*, above those excerpts, hands them back to the local model and starts it; what you judged meanwhile
stays and counts.

A model that takes more than a third of this computer's memory is unloaded as soon as it has read, instead of being
kept for 15 minutes. A local model you chose as the **main** AI is not checked in these ways: you start it yourself
and see it load.

**Long runs.** On a Mac, Ollama runs the Qwen 3.5 models on its MLX engine, which keeps what it read before (up to
8 GB) to answer the next request faster. Over a long run in ENLENS's tests, qwen3.5:4b grew from about 5 GB to 12.7 GB
of memory. So before each request of work you started, ENLENS looks at the model's memory and unloads it when it has
grown by about 1.6 GB (or a tenth of the memory), or when less than a fifth of the memory is free. The next request
loads it again, which takes about 3 seconds. ENLENS never loads a model just to check this, and never acts outside
work you started.

---

Next: [Which model does what →](models.md)
