# Analytical data dictionary

The SQLite register uses text IDs. Every record has an immutable history and a current representation. The same record can appear in more than one instrument. Counts are by record unless the caption states another unit.

| Table | Purpose and key |
| --- | --- |
| an_objects | Current record keyed by id. Indexed fields include kind, status, released, review, at and version v. Data is the complete JSON representation. |
| an_history | Original record and every subsequent snapshot keyed by id and version. Stores reviewer, reason and date. The analytical API does not expose staff identities to subscribers. |
| an_edges | Ordered references from src to dst, indexed in both directions. The reading API returns visible neighbours from either direction. |
| an_raw | Original source passage or excerpt keyed by document or evidence ID, plus SHA-256 digest. Raw material stays outside subscriber views. |
| an_settings | Versioned import markers. A successful import marker prevents reprocessing a complete snapshot. |

## Shared record fields

| Key | Interpretation |
| --- | --- |
| id, version, kind | Stable record identity, current revision and analytical entity type. |
| title, summary, status, confidence | English display label, assessment, classification and evidential confidence. |
| created | Date the register entry was created or reconstructed. An event date can be earlier. |
| last_checked | Date of the last recorded check, including a reasoned decision to retain a judgement. |
| last_evidence | Latest evidence received into the assessed file. Outstanding proposals have their own date of receipt. |
| last_change | Date of the latest substantive judgement change, including the initial assessment. |
| next_review | Internal review date. The forecast register uses the end of the observation window here. |
| origin, url | Provenance and source location. The locator and source vintage belong in details. |
| links | Direct references at rest, accessible direct and reverse references in reading views. |
| released | Server-side subscriber visibility, independent of author approval and site publication. |
| details | Kind-specific attributes such as event date, trigger, comparator, obligation or outcome criteria. |
| history | Ordered summaries of the visible revisions. Complete historical snapshots remain in an_history. |

Blank dates mean unknown or inapplicable. They are never substituted with an import date to imply a fresh check. Archive IDs comprise the LEG prefix and a 24-character hexadecimal digest over the supplied metadata. Revised versions of archival material remain separate. Matching resource addresses exclude fragments, preserve query strings and ignore a trailing slash. Matching packet IDs are provenance links only.

## Analytical vocabulary

Source, Document, Evidence and Claim describe provenance and findings. An Event or Decision can be linked to a Commitment. Legal, Position, Autonomy, Influence, Dependency, Risk, Indicator, Scenario, Forecast, Bilateral, Comparison, Performance, Perception, Opportunity and Capacity records hold analytical work. A Proposal documents a suggested change. A Publication and a Review can refer back to the same evidence. The operational publication register additionally captures selected versions for each edition. Archive records retain an earlier identity and its processing context.

Legal frameworks are Public International Law, European Union Law, Council of Europe legal framework, Domestic Law, Soft Law and Political Commitments. When two apply, create distinct files for the two legal questions. Never aggregate judgments under different systems into a single compliance rating.

A protected installation can contain earlier pilot dossiers and a separate research register. The BG prefix identifies historical pilot dossiers. The PR prefix protects internal research records. Some subjects recur across a historical snapshot, a public sample and a current working file. Count distinct decision, instrument, criterion and observation-date combinations for substantive analysis. Do not infer the number of unique commitments from the number of cards.
