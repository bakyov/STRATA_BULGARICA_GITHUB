# Testing competing explanations

## Staff workflow

1. Choose two passages in the evidence lab. Inspect the original documents, their dates and the publishers’ relationship. Multiple paragraphs can share an origin. Identical content cannot serve as two observations.
2. Frame a short English topic and two distinct explanations of the same event. State what evidence could overturn each explanation.
3. For each of the four cells, choose support or challenge and explain the judgement. At least one challenge is required per explanation. At least one passage must distinguish the alternatives. If a passage is neutral, choose more diagnostic evidence or defer the comparison.
4. Save the private comparison and examine additional leads. Search again using alternative wording and original-language terms. Check whether a candidate was available at the time of the decision.
5. Where a finding needs a substantive revision, use the normal proposal and editorial process. The comparison remains an internal draft. Each hypothesis is eligible for screening when new sources arrive. Earlier reviews stay in the ledger.

The two-by-two matrix is a small implementation of analysis of competing hypotheses. It records individual explanations, contrary evidence and tests. Counting the cells would ignore how diagnostic each passage is and whether sources repeat each other. The tool assigns no probabilities or winner. More complex cases may require further comparisons.

## What the search covers

A search scans local lab passages, including original-language text, and released evidence records. Where the source extract is unavailable, the result explicitly identifies the register summary. Unreviewed lab text remains eligible as a lead. A link by itself is insufficient. Opening the desk triggers no collection or paid request.

The search matches case-folded Unicode tokens in text, title and topic metadata. Results prioritise a previous challenging use or dispute, then possible negative or qualifying language, direct word overlap, overall word overlap and recency. A handful of English, Bulgarian and Romanian cues help identify exceptions. Quoted denials, double negatives, translations, inflections and unrelated uses can mislead this test. Never infer confirmation from an empty result.

The comparison automatically searches its topic, excluding both source IDs and evidence directly referred from them. Reprints under other identities can remain. Its stored receipt records counts and up to 20 candidate identifiers with reasons. The 500-character previews are navigation aids. The four saved cells use the complete selected passage projections, checked against the locally held originals. An ambiguous passage repeated in a document is rejected. Extraction verification establishes consistency with those bytes, without authenticating the publisher.

## Opportunities

The staff screen considers commitments marked delayed, partly implemented, unimplemented or reversed. Each candidate requires a recorded implementation gap and a direct, released evidence citation with a URL, locator and a reviewed, used or corroborated status. The suggested next question varies with the status. Inspect the stated implementation criterion and source before proposing assistance or a change in policy. An overdue date alone cannot establish that delivery failed. No entry is created in the opportunity register.

## Integration and tests

The application controls staff access and owns the transaction. The Python functions are `create(db, user, data)`, `search(db, query)` and `opportunities(db)`. Creation checks staff roles and saves the two nodes atomically using the existing evidence ledger. A repeated identical submission by the same account returns its original pair. New research calls for a new comparison. The stored search records the state of the corpus when first submitted.

From the release directory run `python -m unittest discover -s tests -p test_challenge.py -v`. The tests use temporary in-memory records and exercise prior-use retrieval, validation, deduplication, rollback, source restrictions, impact screening and the separation between drafts and publication inputs.
