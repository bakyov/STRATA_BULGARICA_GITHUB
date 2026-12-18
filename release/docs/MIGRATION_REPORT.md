# Migration report

**Baseline** 1a2227db8fcaae9a414d36348777f3462bbf7b3a · 18 December 2026

The public tree was enumerated recursively without truncation. All 1,236 tracked files, 190,627,882 bytes, were verified against Git object identifiers. The initial local bundle ended at cecf15c6274dbc70d418e67abb54f3430697bc82. The next six commits were sealed in transit, verified against the bundle prerequisite, applied to a detached copy and checked against the exact upstream tree. The restored repository has 1,008 commits at the pinned revision. The first operational database remains separate. No write targeted the original SQLite checkpoint.

| Finding | Count | Interpretation |
| --- | ---: | --- |
| Source configurations | 3,252 | 2,415 with a recorded successful status, 837 with an error. Historical status does not establish current accessibility |
| Item rows | 21,730 | 16,817 exact non-empty URLs and 4,096 non-empty publication date fields |
| Bibliographic entries | 1,742 | Separate citations |
| Evidence notes | 15,368 | 6,295 item IDs and 13,321 distinct propositions. All records have an unreviewed flag |
| Work ledger | 21,730 | 140 linked and 21,590 pending. Linking is not confirmation |
| Active mass queue | 19,548 | Distinct URLs across 256 shards. Different scope from the items table |
| Bodies with a recorded hash | 8,619 | 7,956 distinct digests. A hash alone cannot establish that a complete copy is available |
| Marked analysed | 7,535 | 4,456 with all planned chunks, 1,086 partial and 1,993 triage only |
| Remaining queue states | 12,013 | 6,875 indexed, 3,733 pending, 377 retry and 1,028 skipped |
| Machine-extracted claims | 17,869 | 1,552 without a recorded anchor. Even an anchored claim requires context and verification |
| Synthesis keys | 2,217 | 1,715 analysed and 502 insufficient |
| Context routing | 9,238 of 9,264 eligible | Links into context at the recorded snapshot. No automatic change to an assessment |
| Dated knowledge packets | 43 | Retained with source metadata |
| Historical forecast questions | 29 | Located in engine/forecast_registry.json. The separate SQLite forecasts table is empty |
| Historical risk monitors | 8 | English summaries preserve the earlier rating date and separate review dates |

An independently verified number of original full texts, completed human readings, claims actually relied on, and independently corroborated claims cannot be inferred from these overlapping registers. These measures are unknown at archive scale. The retrieval and editorial states in the new register are tracked separately.

The baseline projection contains 29,029 archive entries. This includes 21,730 items, 3,260 queue-only URLs, 1,742 bibliography rows, 2,217 synthesis keys, 43 packet summaries, eight monitor summaries and 29 forecast questions. A replay added zero duplicate entries. The protected supplementary ledger adds 115 historical references from 133 uses. Twenty-eight addresses also occur in the items register. Historical references retain separate provenance. The total 29,144 is a count of index entries across different kinds of object.

The previous system has separate processing and publication indexes, repeated snapshots, several decision layers and original-language narratives with inconsistent review depth. The migration preserves those versions, labels provenance and imports searchable descriptors. Original source documents and notes stay in the historical checkpoint. Coverage includes the G20, budget and EU packets available at that revision. Newer writes are retained in Git and must be reconciled separately. Full editorial translation of every original and an independent re-reading of every document remain incomplete.

Validate a fresh source with audit.py before refreshing the bridge. Inspect the aggregate receipt, the content digest and the private reconciliation file, then open a known historical question and its source. The same-day fiscal decision and registration remain ineligible for accuracy scoring. The use of a second database allows withdrawal of the new service without rewinding the old collection.
