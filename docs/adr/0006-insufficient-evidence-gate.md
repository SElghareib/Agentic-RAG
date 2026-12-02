# ADR 0006: Skip the LLM when retrieval finds nothing relevant

Status: Accepted (not yet validated at runtime)

## Context
Without a gate, the model is called even when retrieval returns only unrelated chunks, which invites hallucinated answers.

## Decision
After fusion, keep a result only if it has a keyword match or its cosine similarity is at least `RETRIEVAL_MIN_SIMILARITY`. If nothing remains, return a fixed "not enough information" answer with `insufficient_evidence: true` and make no LLM call. The prompt also instructs the model to say so when the context is insufficient.

## Consequences
+ Saves an LLM call and avoids confident answers from irrelevant context.
- The default 0.30 is a guess. Too high rejects answerable questions; too low lets noise through. It must be tuned on labelled questions via the eval endpoint.
- A keyword match always passes, even if the match is incidental.
