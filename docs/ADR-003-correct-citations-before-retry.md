# ADR-003: Correct a wrong citation before asking the model again

Status: proposed (2026-12-31)

## Context

The support check rejects a sentence when the source it cites does not state it, even if another
source in the same context does. The pipeline handled that like an invented fact: one more generation
with a stricter prompt, then no answer. In 600 recorded answers it withheld 41 answers to
answerable questions; 26 of them only needed another label
([ANSWER_QUALITY_REPORT](ANSWER_QUALITY_REPORT.md)).

## Decision

Before validation, a sentence with a blocking issue gets the label of the source that supports it
best, provided that source passes the same 0.6 threshold on its own. Otherwise it stays as written
and validation rejects it as before.

The threshold did not change. Combining several sources does not count, because a mix of common
words from five passages can cover a sentence that none of them states.

## Alternatives

| Option | Why not |
|---|---|
| Lower the threshold | Lets paraphrases through, and wrong advice too: "call `setNumber` three times with the new value directly" was rejected at 0.37, correctly |
| Keep only the supported sentences | Recovers more answers, but a reader cannot tell that a step is missing |
| Ask the model to fix its citations | Costs a second generation for something the check already knows |

## Consequences

- No extra tokens, and fewer retries.
- The reader sees the source that states the claim, which may differ from the one the model used. The
  trace counts these in `corrected_citations`.
- The check is still lexical. A corrected label means that the words are there, not that the meaning is.
