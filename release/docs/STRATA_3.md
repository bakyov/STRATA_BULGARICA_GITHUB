# STRATA BULGARICA 3.0 | Institutional edition

## Scope and operation

The focus is Bulgaria in international affairs. This edition supports open-source assessment, challenge and controlled circulation. It does not claim exhaustive European coverage or independent confirmation of every entry. The institutional website describes the team and method. The signed-in system and private evidence remain on the host.

Use [Institutional workspace](INSTITUTIONAL_WORKSPACE.md) for Windows, local installation, account setup, upgrades and requests. The Windows demonstration is an isolated workspace with no owner archive. To use the full collection run the owner setup once, then start the application. In an upgrade, stop the earlier service, back up and test a separate copy before switching. Index creation can make the first launch slower. Confirm the full FTS5 SQLite extension is available on the target host before migration. Keep the prior programme and database together for rollback.

## Architecture

| Layer | Responsibility | Boundary |
| --- | --- | --- |
| Public site | Team, expertise, method and institutional enquiries | Static preview downloads a local draft only |
| Application | Session, audience, CSRF, subscription and request checks | A single trusted application origin |
| Archive and intake | Versioned index and proposed source passages | No automatic acceptance or release |
| Register | Analytical files, citations and immutable prior versions | Internal records filtered from subscriber views |
| Assessment desk | Directed dependency tracing, review log, publication checks | Private challenge notes are staff-only |
| Editions | Versioned HTML and PDF, restricted audience and owner release | Withdrawn files reopen linked requests |
| Offline audit | Private HTML generated from a consistent database snapshot | Contains internal records. Never host publicly |

## Editorial practice

1. In Search, use a record ID or significant terms. Exact IDs rank first. The SQLite FTS5 index searches register metadata and record text, with a fallback scan where FTS5 is unavailable on a fresh installation. Raw attachments and the entire internet are outside that index.
2. Open Assessment desk. Filter by missing links, revised evidence, review dates and earlier decisions. Open Inspect basis. In a record use Trace evidence. Browse each citation in its own context.
3. For each priority source identify the legal instrument, author, issue and event dates, authoritative language, operative clauses, exceptions, implementation, annexes, corrections, referenced datasets, units and denominators. Record locators and exact permitted extracts. Preserve disagreement. State the unread scope and where to resume. Never infer completion from indexing.
4. Write the strongest conclusion warranted by the record. Distinguish observation, reported statement, inference and judgement. Apply the same evidential standard to each actor. Explain why the preferred account is stronger and what observable development would defeat it. Identify common origins even when there are different publishers.
5. Editors and administrators enter the alternative, contrary evidence or search limits, optional counterpoint evidence ID, reversal test, rationale and next review. Retain keeps the assessment eligible subject to the other checks. Qualify requires the exact rationale in the edition. Withhold blocks edition approval and release. Earlier reviews are preserved. A review does not itself rewrite a registered assessment.
6. In Publications choose Check sources. Create a fresh revision when a dependency or challenge has changed. Check both rendered files and the audience. The owner alone releases signed work. Review exposed published editions under Assessment desk. They are never automatically rewritten or withdrawn. The register and the controlled publication workflow are separate.

## Interpretation and limits

The trace follows outgoing analytical references for at most three steps and stops at evidence. It does not treat the reverse link list as supporting proof. Documents and matching excerpts may represent a single origin. Normalised URLs, identical extract digests and common document IDs form groups by transitive matching. Remaining citations after removing the largest group measure concentration only. The largest group need not be the strongest. Related publishers, translations, missing metadata and paraphrases still require review. The portal never derives a confidence rating from citation counts.

The release check compares the current dependency version fingerprint and latest review number against the saved edition baseline, checks citation markers, flags overdue challenges and enforces withholding or required qualifications. Clean evidence-only citations can be used without a separate challenge. Analytical files require an editorial challenge. Earlier editions without a baseline need a revision for renewed approval. Passing the gate cannot establish that the text is true or that a citation actually entails its claim.

## Snapshot and monitoring

On 19 December 2026 a clean installation using the packaged private inputs produced 29,159 archive entries, 39 evidence entries, 135 analytical files and one pending proposal. Of the 135 files, 71 had no reachable evidence in scope, 10 had a single group and 54 had more than one group. The gaps were 30 historical risks, 29 historical forecasts and 12 pilot commitments. All 135 await their first version 3 challenge. Other legacy checks and dates are preserved. A different data installation may return other counts.

Run the application environment's Python with review_export.py followed by a new private HTML output path to reproduce the audit. It is an offline snapshot. It has filters and a print selection action. Only deliberate visits to external source links leave the file.

The package does not start remote collection, paid models or email. Local startup imports the bundled data and local intake. The three ChatGPT monitoring tasks are paused. An independent GitHub workflow is outside this package. The optional update utility requires an explicit invocation. No new collection targets or schedules were set.
