[Manual](../MANUAL.md) › How a check reaches its answer

# How a check reaches its answer

> **In short**
> - A check splits your hypothesis into parts if you asked, finds the best excerpts by their words and meaning, has
>   the AI judge each one with a quote and a certainty, and checks every quote against the source.
> - A judgement counts only when the AI was at least as sure as your *strictness* setting. Your own judgements always
>   count.
> - Fixed rules turn the judgements that count into the answer. For a hypothesis in parts, every part must hold.

This page explains what happens after you press *Check*. The steps you take are in [Check a hypothesis](check.md);
the same method, worded for a methods section, is in [METHODS.md](../METHODS.md#checking-a-hypothesis).

## What a check does

```mermaid
flowchart LR
    H["Your hypothesis"] --> P["1. Split into parts<br/>(if you asked)"]
    P --> W["2. Other words<br/>(if you asked)"]
    W --> F["3. Find the best excerpts<br/>by words and meaning"]
    F --> J["4. The AI judges each one<br/>with a quote and a certainty"]
    J --> V["5. Every quote checked<br/>against the source"]
    V --> A["6. The answer"]
```

1. *(when Check each part separately is on)* The AI splits the hypothesis into 2–5 claims that must all hold.
2. *(when Also search for other words is on)* The AI writes other words for each claim: synonyms, technical words,
   and the words a source would use to say the opposite. A search by the hypothesis's own words misses evidence
   worded differently; this narrows that gap.
3. ENLENS picks the best excerpts by their words (a standard ranking called BM25), together with search by meaning
   when the project has it set up. It reads 8 excerpts unless you change it, and at first takes at most 2 from one
   document, so that one long report cannot fill every place; places left over are then filled by score.
4. The AI judges each excerpt that bears on the claim as *Supports*, *Partly supports* or *Contradicts*, with a quote
   and a certainty.
5. ENLENS checks every quote character by character against the excerpt, as whole words: "legal" is not found in
   "illegal". A quote must have at least three words (or 15 characters) and at most 600 characters. An answer that
   fails is sent back to the AI with its problems listed, and so is one a model on your computer could not finish
   (cut off or stuck). The check goes on with its other parts meanwhile.
6. The answer follows from the judgements that count ([The answers](#the-answers)).

## How sure the AI must be

With each judgement the AI gives its **certainty**: its own estimate, from 0 to 100%, of how sure it is. The result
shows it as high (80% or more), medium (60% or more) or low. It is the AI's view of itself, not a check of whether
the AI is right.

The **strictness** is how sure the AI must be for a judgement to count: 60% unless you change it. Weaker judgements
stay on the result, marked *Not counted*. You change the strictness in [*Settings → Checking*](settings.md#the-five-tabs),
anywhere from 30% to 95%, and the new value applies at once to every result, old and new: ENLENS counts the answers again, but
re-reads nothing and changes no judgement. The same tab shows how
often you agreed with the AI at each level of certainty. Once you have judged 20 of the AI's judgements yourself, it
may suggest a strictness that fits how you judge.

**Your own judgement always counts**, whatever the strictness: when you agree with the AI or judge an excerpt
differently, your judgement replaces the AI's.

## The answers

| | The app says | Meaning |
| --- | --- | --- |
| 🟢 | **Supported by your documents** | At least one counted excerpt says what the hypothesis says, and none says the opposite. |
| 🟠 | **Partly supported** | No excerpt says it all, but at least one says an important part of it. |
| 🟣 | **Mixed evidence** | Some excerpts support the hypothesis (fully or partly) and others contradict it. Read both sides: do they concern the same place, group or period? |
| 🔴 | **Contradicted by your documents** | At least one excerpt says the opposite, and none supports it. |
| ⚪ | **Only uncertain evidence** | The AI judged excerpts, but was not sure enough about any of them for your strictness. Judge them yourself, or lower the strictness. |
| ⚪ | **No evidence found** | None of the excerpts read was about the hypothesis. This is no proof that no document says it: read more excerpts, search with other words, or add documents. |
| ⚪ | **No scientific evidence found** | Only documents marked *Non-scientific* speak to it ([Non-scientific documents](explore.md#non-scientific-documents)). Their excerpts are shown but never decide an answer. |
| ⚪ | **Nothing in your documents matched** | No excerpt shares words (or meaning) with the hypothesis. Rephrase it with words your documents use, or add documents. |
| ⚪ | **Not finished yet** | No excerpt has been judged yet. It reads *Waiting for your judgement* when every excerpt found comes from documents no AI may read, or was read only by a local model (whose judgements are suggestions): judge them yourself. |
| ⚪ | **The check did not work** | The AI's answers failed the quote checks three times, or the reading was left unfinished. Check again, or choose another AI model in Settings. |

While Claude Code, Codex or Antigravity still has to read the excerpts, the answer reads *Waiting for Claude Code* (or
the agent's name) instead ([Claude Code](claude-code.md#start-claude-code)).

Excerpts from documents marked *No AI* wait for your own judgement, and count towards no answer until you judge them.
Nobody has read them, so they do not count as "not about the hypothesis" either.

<details><summary>When a reading is left unfinished</summary>

A check run by a Claude chat through the connector ([Claude in a chat](claude-code.md#claude-in-a-chat-the-connector))
stays *Not finished yet* while the chat may still correct answers that ENLENS rejected, for up to 30 minutes
after the chat last answered. After that, the check reads *The check did not work*. The same happens when
the app was closed before it could finish a reading (you see it once you start the app again). On the result, *Read
more excerpts* then reads those excerpts again in the app; what you judged in them stays.

</details>

### A hypothesis checked in parts

A hypothesis split into parts holds only if every part holds. The first row that applies decides:

| If… | the whole hypothesis is… |
| --- | --- |
| a part is contradicted | **contradicted**, even when other parts are supported |
| otherwise, a part has mixed evidence | **mixed evidence** |
| every part is supported | **supported** |
| some parts are supported or partly supported | **partly supported** |
| some parts have only uncertain evidence | **only uncertain evidence** |
| otherwise | **no evidence found** (or **nothing matched**, when no part matched any excerpt) |

The result says which part decides the answer (*Part 2 decides the answer.*), or *Every part is supported, so the
whole hypothesis is.* A part whose check failed, or that waits for your judgement, gives no evidence either way. The whole
hypothesis is then at most partly supported, because it holds only if every part does and that part is not known
yet. A failed part also makes the result say that it is incomplete.

### Who says what

*Who says what*, on the result, lists the documents behind an answer by side. A document counts as **supporting** if
one of its counted excerpts supports the hypothesis, as **partly supporting** only if none fully supports it, and as
**contradicting** if one contradicts it. A document can therefore be on both sides, and the result says so.

ENLENS also works out a **lean** for each answer, from −1 (only contradicting excerpts) to +1 (only supporting ones),
as a summary of the counted excerpts that were read. It is not a measure of whether the hypothesis is true.

---

Next: [How documents are read →](how-documents-are-read.md)
