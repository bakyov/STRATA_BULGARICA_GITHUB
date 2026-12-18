# STRATA BULGARICA 3.0 | Institutional edition

## Scope and operation

The focus is Bulgaria in international affairs. This edition supports open-source assessment, challenge and controlled circulation. It does not claim exhaustive European coverage or independent confirmation of every entry. The institutional website describes the team and method. The signed-in system and private evidence remain on the host.

Use [Institutional workspace](INSTITUTIONAL_WORKSPACE.md) for Windows, local installation, account setup, upgrades and requests. The Windows demonstration is an isolated workspace with no owner archive. To use the full collection run the owner setup once, then start the application. In an upgrade, stop the earlier service, back up and test a separate copy before switching. Index creation can make the first launch slower. Confirm the full FTS5 SQLite extension is available on the target host before migration. Keep the prior programme and database together for rollback.

## The reading room

Open the journal at the application root. The three chapters of the Danube illustration separate the legal decision, evidence of implementation and assessment of a delay. Use the date sequence, rival accounts and commitment filters. Select a finding for its evidential basis, uncertainty and test for reversal. Inspect the monthly loss chart by year. The local illustration is interpretive and carries no geographic measurement. The earlier extracts remain under the research archive. In a portable copy they open in the same window. No credentials, tracker or model call are necessary.

## The evidence lab

1. **Start a controlled example.** In an isolated demo use an analyst, editor or administrator account. Select Evidence lab and Run historical replay. It loads 11 bounded source extracts and two statistical tables. Click Inspect source to compare the saved text, origin, passage location, digest and screen. The text reproduces the selected original language. Dates in the case describe evidence availability.
2. **Inspect changes.** Compare the forecast question at the December cut-off with the later report. Review the competing explanations of the bridge queues. The dated case statements are authored in advance. The ledger admits a statement only when its referenced passages are present. The screen lists potential consequences for existing files. It supplies no officer's decision.
3. **Inspect a probability.** Expand What each new observation changed, choose December 2025 and inspect the incoming and outgoing values. The linked observations explain the change from 28.6% to 21.4% in the smoothed twelve-month rate. Save the calculation trail. The [calibration guide](CALIBRATION.md) documents the event, holdout and sensitivity tests.
4. **Prepare an edition.** Save either unsigned PDF or HTML review. A fresh replay checks the stored inputs, links and historical run before rendering. To write both formats and the machine-readable receipt outside the website, run the following command using the installed environment. Choose a new private destination.

```sh
python rehearsal.py ../private-edition
```

5. **Add a new source.** Keep the original file. Provide English metadata, a public reference, date, issuer and the scope actually read. For partial material identify the exact external clause or page. The [extraction guide](EXTRACTION.md) describes supported formats. Text PDFs require Poppler. Scans, handwriting, signatures and complex layouts need separate inspection.
6. **Record an analytical proposal.** Inspect the new screen. Open a passage and select Propose this passage. Give an exact extract, classification, target record or NEW, finding, relevance and proposed effect. Check authority, amendments and the strongest contrary account. A different editor must check a lab submission before accepting it. Retain the reasons for any unchanged assessment. A referral for revision does not rewrite a forecast or approve a new one.
7. **Challenge a judgement.** Use Search for contrary evidence. Choose two passages, state the two hypotheses and identify a discriminating observation. Explain all four choices and the evidence that would overturn each account. [The comparison guide](CHALLENGE.md) explains the search limits. A suggested opportunity requires further investigation before use.
8. **Recover weak references.** In a private installation open Evidence gaps, Search the original catalogue and Search original research packets. Follow [the original-record guide](ARCHIVE_SEARCH.md) for notes and research jobs and [the packet guide](PACKET_REVIEW.md) for provenance. A matching address prompts comparison. Only a separate, reviewed finding can fill a substantive gap.

A direct referral, matching address or possible contradiction from qualifying new material can block affected release checks. Open revisions remain visible. Purely lexical leads, historical demonstration flags and old no-change proposals have a narrower role. Search can miss new terminology or translations. Read the underlying documents and record the coverage limit before deciding. Never treat two user accounts as proof of institutional independence.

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
