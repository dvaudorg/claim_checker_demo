[Manual](../MANUAL.md) › Check a hypothesis

# Check a hypothesis

> **In short**
> - In *Hypotheses*, write one sentence that could be true or false (or several, one per line) and press *Check*, or
>   <kbd>Ctrl</kbd>+<kbd>Enter</kbd> (<kbd>⌘</kbd>+<kbd>Enter</kbd> on a Mac).
> - ENLENS finds the excerpts of your documents that bear on it, the AI judges each one with a quote, and ENLENS checks
>   every quote against the source.
> - The answer counts only the judgements the AI was sure enough about, and every judgement you make yourself.

## Writing the hypothesis

Open *Hypotheses* under **Check** in the sidebar. The page has one box, *Your hypothesis*, with your earlier answers
listed under it and an *Evidence map* tab beside them ([Read and review a result](review.md#the-list-of-answers)). A
line under the *Check* button says which AI will read your documents, for example *Claude, on your plan, reads the
excerpts it needs*.

Write one sentence that could be true or false, such as *Remote work lowers commuting emissions in large cities* or
*Green hydrogen production increases water stress in arid regions*. To check several at once, write one per line
([Checking many at once](#checking-many-at-once)).

ENLENS helps while you type:

- When the sentence contains "and", "but" or a semicolon, it asks *This hypothesis may have more than one part. Check
  each part separately?* Say yes when the sentence makes two claims that must both hold: the AI then splits it into
  2–5 parts and each part is checked on its own.
- When you, or a colleague in a shared project, checked a very similar hypothesis before, ENLENS says so under the
  box with a link to that answer (*Open its answer*). The button then reads *Check anyway*.

### More options

*More options*, under the button, changes how the next check searches. Most checks need none of it.

| Option | What it does |
| --- | --- |
| *Check each part separately* | The same switch as the question above. |
| *Also search for other words (synonyms)* | The AI thinks of other words your documents might use for the same thing. Finds more, takes a little longer. |
| *Search by meaning* | Finds excerpts that use other words than your hypothesis. Available once search by meaning is set up for the project ([Search](explore.md#search)). |
| *How many excerpts the AI reads* | 4 to 12; 8 unless you change it. |
| *At most this many from one document* | 1 to 4; 2 unless you change it. ENLENS first takes at most this many from each document, so one long report cannot crowd out the others, then fills any places left over by score. |
| *Search only in these documents* | Tick documents to check against them alone. Nothing ticked means all documents. |

Above *More options*, *Tag with a code from a codebook (optional)* files the hypothesis under a code, as you would in NVivo or
ATLAS.ti: an SDG target, or a code of your own ([Make your own codebook](codebooks.md)). ENLENS suggests codes as you
type, and the AI reads the code's description alongside the hypothesis.

### Look before checking

*Look before checking* shows how the hypothesis will be checked before anything is judged: the parts the AI would
split it into (when *Check each part separately* is on) and the extra words it would search for. You can change,
remove or add a part, remove search words that do not fit, and add words your documents use. The button then reads
*Check it like this* (or *Check these 3 parts*), and the result records that you set the parts and words yourself.
With both the split and the synonyms switched off, *Look before checking* needs no AI.

## While it runs

After you press *Check*, ENLENS finds the best excerpts, the AI judges each one and quotes its evidence, and ENLENS then checks
every quote. [How a check reaches its answer](how-a-check-works.md#what-a-check-does) explains each step.

The page shows each step as it finishes: the parts, the other words searched for, how many excerpts from how many
documents, and the AI reading them. *Technical details* shows what the model is doing second by second. When some
excerpts come from documents that only a model on your computer may read, or that no AI may read, a line under the
steps says where those excerpts went. You can use the rest of the app meanwhile.

With Claude Code as the AI, the check may wait, as *Waiting for Claude Code*, until you press *Start Claude Code*
([Claude Code](claude-code.md#start-claude-code)).

*Stop* ends the check, and also stops a model on this computer if one was reading. Usually nothing is saved. When
Claude Code had already finished its part and only the excerpts for your local model were left, what Claude Code read
is kept.

## Reading the answer

When the check is done, ENLENS opens its result ([Read and review a result](review.md)). The answer is one of
*Supported by your documents*, *Partly supported*, *Mixed evidence* or *Contradicted by your documents*, or a grey one
such as *No evidence found* or *Only uncertain evidence*.

- Each judgement counts only when the AI was at least as sure as your **strictness** setting (60% unless you change
  it in [*Settings → Checking*](settings.md#the-five-tabs)). Your own judgements always count.
- A hypothesis checked in parts holds only if every part holds: one contradicted part contradicts the whole. The
  result says which part decided.

What each answer means and what to do about it, how the parts combine, and who says what:
[How a check reaches its answer](how-a-check-works.md#the-answers).

> [!TIP]
> *No evidence found* is about the excerpts the AI read, not about all your documents. On the result, *Read more
> excerpts* and *Search with other words* look further: documents often say "telework" where you wrote "remote work".

## Checking many at once

The same box checks a list of hypotheses, one after the other.

1. Write them one per line (up to 500 at a time), or press *Load a spreadsheet (CSV) or text file*. A CSV file needs a
   column called `hypothesis` (or `claim`, `text` or `statement`; it may be the only column), and may have `framework`
   and `code` columns to tag each hypothesis with a code. A spreadsheet must be saved as CSV first.
2. The button counts what it will check (*Check 3*). *Show the list* shows the hypotheses as ENLENS read them. When
   two lines say nearly the same, ENLENS offers to check them as one.
3. Press *Check*.

*Look before checking* and the codebook tag are for one hypothesis at a time. A hypothesis that cannot be checked is
listed with the reason, and the next one is checked. A problem with the AI stops the list and keeps what was done.
Each answer appears in the list under the box as it finishes.

---

Next: [Read and review a result →](review.md)
