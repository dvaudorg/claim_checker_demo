[Manual](../MANUAL.md) › Codex and Antigravity

# Codex and Antigravity, on your own plan

> **In short**
> - If you have a ChatGPT plan or a Google account, **Codex** or **Antigravity** can answer ENLENS's AI work, as Claude
>   Code does. You need no API key.
> - ENLENS installs the agent, opens its sign-in and adds itself to it. Then press *Start Codex* or *Start Antigravity*
>   wherever work waits.
> - Neither has been tried with a real account yet, and ENLENS's settings were measured with Claude only: check their
>   answers before you rely on them.

## Which one

An **agent** here is an AI assistant program from one of the large AI companies that runs on your computer and
answers ENLENS's queue on your own plan. *Settings → AI → Subscription* offers three. Only the passages inside the
tasks an agent takes go to its company.

| Agent | Whose | Your plan | Where the passages go |
| --- | --- | --- | --- |
| [Claude Code](claude-code.md) | Anthropic | A Claude plan (Pro, Max, Ultra, Team or Enterprise) | Anthropic |
| **Codex** | OpenAI | A ChatGPT plan (Plus, Pro, Business, Edu or Enterprise) | OpenAI |
| **Antigravity** | Google | A personal Google account, free or paid | Google |

Claude Code is still the recommended one. Antigravity is the one to choose without a paid plan: on a free Google
account it offers only Gemini 3.8 Flash, so every task uses that model
([Which model does what](models.md#the-recommended-models-of-each-provider)). A ChatGPT plan pays for Codex, not for
an OpenAI API key; to use a key instead, see [An API key](settings.md#an-api-key-claude-or-another-provider).

> [!NOTE]
> ENLENS's support for Codex and Antigravity was built and tested against stand-in programs that follow the makers'
> documentation. It is **not yet tried with real accounts**, and **not yet measured**: ENLENS's choice of models and
> settings was measured with Claude only. Settings says so beside each agent, and so does the question ENLENS asks
> before you use one.

## Set it up once

Choose the agent in *Settings → AI → Subscription*. The first time, ENLENS asks whether to let it read the excerpts
on your plan, and names the company the passages go to (*Let Codex read the excerpts, on Your ChatGPT plan …?*).
Answer *Use Codex*, then press **Set up Codex…** (or *Set up Antigravity…*). A window of guided steps opens at the
first step not done yet:

1. **Install.** ENLENS shows the maker's own installer command and runs it when you press *Install Codex*. It puts
   the program in your user folder and needs no administrator rights. To install it yourself, follow the link to the
   maker's page ([Codex](https://github.com/openai/codex),
   [Antigravity](https://antigravity.google/docs/getting-started)); the step moves on by itself once the program is
   found. On Windows, a Codex or Antigravity installed with npm works too. ENLENS then starts the program that npm's
   `.cmd` file points to directly, so the helpers' instructions never pass through Windows' command line. Any other
   `.cmd` or `.bat` file is refused at *Start*, with a line saying to use the maker's installer.
2. **Sign in.** *Open the sign-in* starts it. Codex opens your browser by itself, with no terminal
   ([its sign-in page](https://learn.chatgpt.com/docs/auth)). Antigravity opens one terminal window, as Claude Code
   does: sign in there and in the browser page it opens. Before you close that window, switch off **Enable
   Telemetry** in Antigravity's settings (under *AI credits and feedback*): while it is on, Google may use what
   Antigravity reads to improve its products. The step moves on by itself once you are signed in; *I have signed in*
   checks at once. If you closed the window too soon, *Open it again* appears after 30 seconds. ENLENS never sees
   your login: the agent keeps it.
3. **Add ENLENS.** The button adds to the agent the ENLENS connector (with its three queue tools), the instructions
   for a run and the helpers. For Antigravity it also writes a separate set of Antigravity settings in ENLENS's own
   folder: ENLENS starts Antigravity with those, never with yours. Nothing else in the agent changes. ENLENS 0.20.0 and
   0.20.1 wrote a permission line and a work folder into your own Antigravity settings; if they are there, this step
   lists them and offers **Remove them**. When the project has documents the agent's company may not read yet, the
   step says how many and offers to allow that company for the project.

The last step tells you to press *Start Codex* wherever work waits. After an update, or when ENLENS is moved, it
adds itself again by itself. The card in *Settings → AI* shows the same three ticks (found, signed in, ENLENS added).
The models the agent uses, which you can change per tier, are in *Settings → Technical → The provider's models*.

## Start it

Press an AI button, and the page says what waits, with **Start Codex** or **Start Antigravity**. Nothing runs until
you press it. From there it works as [Start Claude Code](claude-code.md#start-claude-code) does: ENLENS starts the
agent's helpers in the background, each on its own model, checks every quote, and stops them when you press *Stop* or
quit. *How much thought* and *Helpers at once* work the same ([Which model does what](models.md#how-much-thought)),
and so do *Sharing the work* and *At your plan's usage limit* in *Settings → AI → Documents only a local AI may read*.
On a free Google account every task uses Gemini 3.8 Flash, so a second opinion comes from the same model; Settings
says so.

You can also start a run by typing in the agent, opened in any folder:

```text
$enlens-run Pilot       # in Codex
/enlens-run Pilot       # in Antigravity
```

## What it may read

Each document records which companies may read it. A task goes to an agent only when every document in the task
allows that agent's company: a document that allows OpenAI but not Anthropic reaches Codex and never Claude Code, and
the other way round. A document allows only Anthropic until you tick OpenAI or Google for it on the Documents page
([Privacy](privacy.md#other-cloud-providers)). *What was sent* records the company and the agent for each passage.

**In a shared project**, each person chooses their own agent: you may use Codex while a colleague uses Claude Code.
The companies you tick are your own choice and stay in your copy. The project's owner may limit the providers the team
may use. A task for an agent outside that limit waits, and the check says which limit holds and who set it. Who ran
what, with which agent and model, is in the [AI log](how-the-ai-is-used.md#the-ai-log).

## How each agent is closed in

ENLENS shuts each agent it starts in, as far as the agent allows, so that a passage in a document that tries to give
it instructions can do nothing beyond answering ENLENS's tasks.

| Agent | How it is closed in |
| --- | --- |
| **Claude Code** | An empty folder, no file, shell or web tools, only ENLENS's plugin ([Privacy](privacy.md#how-it-is-enforced)). |
| **Codex** | Starts in an empty folder, read-only, with your own Codex settings left out. Its command, web search and image tools are off, and only ENLENS's three queue tools are given to it (take a batch, send the answers, give a batch back). |
| **Antigravity** | Its own tools cannot be switched off from outside. Instead, ENLENS starts it in an empty folder inside its sandbox, with slash commands disabled and every tool except ENLENS's set to ask for approval. Because nobody answers those prompts in the background, any other tool call is refused. ENLENS also writes a separate home folder and settings before every run, so your personal Antigravity permissions, connectors and AI credits never reach it. **ENLENS refuses to start an Antigravity build that lacks its sandbox switch.** Any refused tool call is logged in the run's report ([Troubleshooting](troubleshooting.md#codex-and-antigravity)). |

These limits were built against stand-ins that follow the makers' own documentation
([Codex](https://github.com/openai/codex), [Antigravity](https://antigravity.google/docs/getting-started)), not yet
tried against a real account.

## If something stops

An agent not found, not signed in, at its plan's limit, or Antigravity refusing to start:
[Troubleshooting](troubleshooting.md#codex-and-antigravity).

---

Next: [A model on your own computer →](local-models.md)
