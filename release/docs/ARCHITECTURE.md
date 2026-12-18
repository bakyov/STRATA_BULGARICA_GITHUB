# Architecture and dependency map

The public site uses HTML, SVG, CSS and browser JavaScript. No build step, external type service or client secret is needed. The same files detect a same-origin health response. They submit requests only to the local or hosted application. A separately hosted static preview has no subscriber database.

The ASGI service in app.py uses Starlette, Uvicorn, the Python standard library and SQLite. A single origin serves a limited public directory, the portal shell, fixed assets and explicit API routes. Session, subscription, role, owner and organisation checks run on the server. A single deployment owns one database and its edition files. Deploy on a persistent local filesystem. Do not share SQLite over network storage or start independent writable replicas.

| Component | Reads | Writes and boundaries |
| --- | --- | --- |
| Historical cloud engine | Official and other authorised sources | Original github-state and site paths, under the existing scheduler |
| audit.py | Pinned Git tree, read-only SQLite, queue shards | Restored ZIP check, SHA-256 manifest and aggregate figures |
| bridge.py | Immutable checkpoint and optional protected indexes | Research archive entries with historical identities and fingerprints |
| update.py | Published JSON only, pinned to a single revision | Internal proposals and receipt log. No remote code execution |
| analytics.py and analytic_cases.py | Attributed sources, private inputs and editorial actions | Objects, reciprocal lookups, version history, pending evidence, outcomes |
| app.py and portal.js | Role-appropriate records | Accounts, terms, enquiries, editorial workflow and audit trail |
| editions.py | Authorised evidence and manuscripts | Numbered PDF and HTML versions with checksums |
| budget.py | Explicit public input and operator tariffs | Reserved and recorded usage, model drafts and cache |
| backup.py | Quiescent protected files, SQLite backup API | Separate verified archive and fresh restoration directory |

The first application migration is an idempotent collection of CREATE TABLE IF NOT EXISTS statements and indexes in app.SCHEMA, analytics.init and budget.setup. The schema version is kept in portal_meta. Seed keys, content fingerprints and per-edition receipts prevent repeated imports. Before upgrading, test on a restored copy and retain the earlier release and data. A later incompatible schema requires a separately versioned migration.

Historic references in an archive are intentionally distinct from the English analytical objects. A traceable assessment has links to evidence or claims, documents and source locations. Proposals identify their current target version. A review records the impact of a new source, including a reason when the judgement remains unchanged. Edition links join publications to their underlying records. This is a graph, so some subjects have several paths and others have no defensible forecast.
