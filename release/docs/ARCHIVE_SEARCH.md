# Search the original catalogue

In the private owner installation, open **Evidence lab** and **Search the original catalogue**. Staff can look up an original item, inspect its exact notes and locators, and open a related research job. The separate [packet review](PACKET_REVIEW.md) covers the packet text and branch provenance. Search and verification do not edit a research judgement, promote a note or initiate collection.

## What the archive establishes

| Record | Preserved scope | Reading rule |
| --- | --- | --- |
| 21,743 items | Original titles, URLs, source IDs, entities, categories, publication and observation dates | A title or link cannot establish that the full document was recovered. Only 4,109 rows have publication dates |
| 15,409 evidence notes | Propositions, locators, actors, event dates, legal-status fields, relevance and historical review labels | All retain an unreviewed label. The 14,239 machine locators identify prior extraction anchors. Consult the corresponding source before relying on them |
| 6,308 items with notes | Exact identifiers join notes to items within the same entity | Several records can refer to one address. Repeated notes may share an origin |
| 87 research jobs | Full questions, creation and completion stamps, retained results and 151 ordered source references | 27 completed jobs have imported unreviewed analyses. The other 60 remain pending and have no inferred result |

The original text remains in its source language. A source's recorded retrieval status applies to the historical registry check. It cannot certify the item, a note or current availability. An unmatched source ID is labelled **No registry match**. The private file omits lease tokens, work queues, provider data, error details and unrelated engine state.

Search accepts literal, case-insensitive Unicode substrings and exact identifiers. It does not translate or interpret search terms. Selecting **item** also searches the linked note text. Selecting **note** searches locators, actors, legal labels and other note fields directly. Selecting **job** searches the question and saved result. Pages contain up to 20 results. The list records the date basis separately. An observation date never fills the original publication field.

## Version and verification

The source is `github-state/strata.sqlite` at commit `0c0f814adec714aef2fe68303f067b6131c500b0`, Git blob `5072df6d4ebb9425d4ae97bc17edbc0750200227`. The [inventory](INVENTORY.md) identifies the complete checkpoint and input digest. The projection preserves full raw rows for items, notes and jobs. All 37,239 rows were compared field by field against the checkpoint. Each record detail gives the SHA-256 of its canonical original row. Item details additionally carry the bridge identifier and version, which include linked historical information. All 21,743 matched the corresponding entries in the private distribution catalogue.

Keep `protected/staging/originals.sqlite3` inside the private archive and in its protected backups. The file is not encrypted by the application. Keep it off external and static sites. Do not send query text or returned records to an external provider. The staff route uses a read-only connection. The first lookup verifies SQLite integrity, references and the aggregate projection digest. Later calls reuse that verification only for the same file identity, size and timestamps. The explicit verification command always rereads the complete projection.

From the release directory run these commands on a private machine.

```sh
python3 archive_search.py verify protected/staging/originals.sqlite3
python3 archive_search.py search protected/staging/originals.sqlite3 --kind item --term G20
python3 archive_search.py search protected/staging/originals.sqlite3 --kind note --offset 20
python3 archive_search.py search protected/staging/originals.sqlite3 --kind job
python3 -m unittest discover -s tests -p test_archive_search.py -v
```

Append `--record` followed by an item, note or job ID to inspect a complete record. An existing `LEG-` identifier from the source catalogue is also accepted. For a fresh build, use a clean, closed copy of the exact 3.0 source pin and a new private destination.

```sh
python3 archive_search.py build protected/staging/originals.sqlite3 --root /private/base
```

Changed source bytes, incomplete input sets, unresolved links, mismatched entities, modified projections and outstanding SQLite journals prevent a verified build. Retain the previous snapshot when preparing a new revision. Version the new source, review its projection and validate the crosswalk to the accompanying catalogue before switching.
