**Current status, 19 December 2026.** The three ChatGPT monitoring tasks are paused. The following is a reference for an eventual restart after priorities have been defined. No schedule is enabled by this guide.

# Collection, coordination and editorial intake

There is one GitHub collection scheduler, .github/workflows/cloud.yml. Its five-minute schedule is an opportunity to run. Check actual run receipts before quoting freshness. It selects full, collect or mass modes, uses the existing public opt-in and preserves writer serialisation. The release workflow runs on relevant changes and manual dispatch, with read-only repository permissions. It never writes to the original collection.

The separate overnight, budget and G20 monitors have narrow responsibilities. The budget desk overlaps 72 hours and the G20 desk 48 hours. The overnight desk handles remaining consequences and unresolved evidence links. Before writing, compare source revision, exact URL, document identity and passage hash. Re-read main before any update. Never force a branch or change a disclosure rule. A raw item counts as context until its effect has been reviewed.

## Public intake contract

Alongside a validated strata.knowledge/1 packet in vps/updates, a monitor may append one small UTF-8 JSON object per public finding in release/intake. Use a new lower-case file name formed from date, subject and digest, with only letters, digits and hyphens before .json. The maximum is 100,000 bytes. Keep justified public extracts short. Do not copy entire protected documents or private assessments. Use only a permitted short passage with a precise locator, an English finding and an existing released target. The supplied Council file is a real no-change case. A second reference, if present, must point to a released evidence identifier.

| Key | Requirement |
| --- | --- |
| action | ingest |
| publisher, title, url | Original publisher, English display title, canonical HTTP or HTTPS address |
| publication_date | ISO calendar date, no later than the review |
| tier | Official primary sources, Academic research, Strategic and specialist analysis, or Professional media and commentary |
| passage, excerpt, locator | Exact authorised passage, a literal substring, and a verifiable part of the source |
| finding, relevance | Attributed finding and reason for testing the target. Identify any implications for risk, indicators, implementation, legal position or reporting |
| target_id | A released analytical object. For example R-FISC covers the risk of further fiscal action |
| effect | Review for change, No change or Contradiction |
| optional_second_evidence_id | An existing approved item where applicable |

Run the release tests with the new packet. A CI check never constitutes editorial approval. Under Operations, **Process pending intake** reads local staged data. A local operator can also run `python update.py` or `python update.py --watch` with the application's virtual environment and database. The latter checks every four hours while running. The client reads an immutable Git revision and validates each Git blob. It makes no writes to the remote, never checks out code and queues evidence only. Failed objects are isolated and retried on the next run. Public API limits may interrupt a check. A disconnected machine remains at its last successful local receipt.

## Historical checkpoint refresh

From the release folder, after verifying a new read-only parent checkout, run `python bridge.py --source .. --db var/strata.sqlite3`. Use the actual database path if different. This refreshes the protected catalogue projection from the checkpoint and adds previously unseen versions. Keep any earlier index with its receipt before regeneration. Version changes are preserved as additional records. No historical text is silently promoted into an approved finding. The separate archive inventory identifies the source files.

Model routing is independent. A budget mode does not turn it on. Local sessions send no correspondence. No scheduling service can update a powered-off personal computer. Verify the remote revision and the local intake timestamp separately.
