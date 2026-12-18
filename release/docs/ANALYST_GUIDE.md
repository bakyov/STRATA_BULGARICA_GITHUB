# Analyst guide

## Begin with a decision

Use **Instruments** and open the timeline or evidence register. Search by institution, date, subject, ID or a stable part of the source address. Search terms are combined. Filters on type, status and confidence act on the displayed page. Export carries the displayed records and chart context in JSON. The card for each instrument explains its method, limits and related views.

Open **C-ACTION**. Follow **DATE-3** for the filing, **E-NOTE** for its assessment and **E-EDP** for adoption. From **E-EDP**, follow the reverse reference to **R-FISC**. A link identifies a relationship. Read the finding and its locator to determine whether it supports, qualifies or challenges a conclusion. A registered item in the archive carries no presumption of substantive review.

## Enter evidence

1. Open **Research desk**, then **Register evidence**. Identify the publisher, public URL, source tier, date and locator. Copy a permitted passage and a verbatim extract contained in it. For foreign-language sources retain the original in the protected record and enter an English finding. Remove credentials, query tokens, personal details and confidential material from all subscriber-facing fields.
2. Enter a target record ID such as **R-FISC** or use **NEW** for a separate citation. Identify the dimension affected and the causal mechanism in the relevance field. Enter a second evidence ID only if you have compared its provenance. Exact text matches are flagged for possible syndication.
3. Save the proposal. Use its ID in the evidence register. Follow the evidence and document links. Staff can inspect English source passages. For other originals consult the protected source using the locator. The quotation check only establishes containment.
4. An editor or system administrator reviews each pending proposal. Reject an unreliable entry with reasons. **Keep assessment** records the check and newly received evidence without changing the last substantive change. **Apply change** requires a new summary. Supply the changed status, confidence and named details as applicable. Enter one line such as `Trend=Stable` for each amendment. Check all dependent files before closing the review. **Approve citation** applies only to stand-alone submissions.
5. The accepted finding inherits the visibility of the target. An accepted stand-alone citation is visible to subscribers. Internal pilot and protected research findings remain restricted to staff. Never enter confidential content in a stand-alone submission. Use the private pilot or protected research register for internal reviews.
6. Reopen the affected instrument, inspect the chart and compare the current record with its history. A proposal based on a superseded version cannot silently overwrite the new assessment. Reject the obsolete proposal, then register a corrected passage or fresh evidence for the current version.

## Create and maintain files

Create a draft from approved evidence IDs. Identify an owner, counterparty and mechanism. Add constraints, uncertainty and evidence that would overturn the assessment. Use dates in ISO 8601 format. Enter each structured detail as a separate `Name=Value` line. The field names below are case-sensitive.

| File | Required named details or control |
| --- | --- |
| Risk | Likelihood, Impact, Trend, Trigger |
| Indicator | Trigger, Observation |
| Scenario | Trigger, Alternative |
| Event or Decision | Event date in the date box |
| Legal | Framework, using an exact category in the data dictionary |
| Commitment | Dedicated dossier form and a justified classification |
| Forecast | Dedicated forecast form with observable success and failure tests |

A draft remains internal until an editor or administrator releases it. The analytical release makes the file visible to authorised subscribers. It does not sign a report. A report goes through the independent publication process. Private pilot and protected research entries are ineligible for direct release.

## Review discipline

The update screen identifies directly affected instruments and presents a proposed disposition for the dimensions named by the analyst. It is an editorial aid. Examine the linked risk, indicator, scenario, forecast, commitment, legal implications, strategic position and last report separately. Document the reason for each material decision. Where consequences differ, register the same passage against a second target. A changed forecast needs a separate linked vintage. A published report needs a new editorial version. Neither is silently revised by an evidence update.

For a reproducible check, run `python -m unittest discover -s tests -p test_analytics.py -v` from the application directory. The fixtures use a separate in-memory database.
