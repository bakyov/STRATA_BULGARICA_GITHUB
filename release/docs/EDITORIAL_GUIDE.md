# Publication desk

Every file generated from the command line is a private, unsigned draft. Its file name, inclusion in the archive and availability to staff do not confer permission to distribute it. Approval belongs to Georgi Bakyov, PhD. Keep a separate approval record against the exact file digest, edition, audience and date. The portal may call the signed edition renderer only after explicit owner approval. Its byline records editorial approval, without a cryptographic signature. A manuscript revised after approval must be approved again. Never place the private directory on a public static host.

## Editorial cycle

1. Set the period and evidence cut-off. Distinguish the date of an event from its publication and the last inspection of a register record. For historical work, exclude later sources and give subsequent checks their own section in a later edition.
2. Select dated records, read the primary text and locate the operative paragraph. Check language, amendments, geographical scope, calculation units and independence of corroboration. Keep an untranslated original in the restricted archive.
3. Produce the first working copy using the publication desk or the file interface below. Empty body text assembles selected evidence as an outline for editing. The portal uses record titles and summaries. The file interface distributes records in selection order across the series headings. Review the placement and supply any missing sections. Where multiple items are selected, put [E1], [E2] and so on in the relevant sections. Unmarked sections list the complete selection. Never infer that each source corroborates every sentence.
4. Rewrite the outline in British English. Attribute reports, separate established facts from inference and indicate rival hypotheses, implications, confidence and a review trigger. A legal conclusion requires the applicable text, competence, effect and the exact missing act. Quantitative forecasts require a dated register entry. Preserve pre-event probabilities unchanged.
5. Check every source, internal identifier, chart denominator, arithmetic step, hyperlink, publication date, line break and accessibility on paper and on screen. Obtain the author's approval before adding any byline. Restrict circulation to the authorised audience and archive the source, two renderings, checksum and decision.
6. For a correction, retain the previous edition privately. Increase the version, identify the error, date the correction and state whether it affects a judgement. Recheck linked forecasts without replacing history.

## Commissioning specifications

| Series | Rhythm | Required editorial emphasis |
| --- | --- | --- |
| Strategic Review | Monthly, 50–70 pages | Use all 16 headings in editions.PRODUCTS, in order. Aim for 80–85% analytical text. |
| Sofia Brief | Weekly, 3–5 pages | Give the immediate question, evidence, practical follow-up and disconfirming signal. |
| Strategic Alert | On a material change, 1–3 pages | State the time, exposure, confidence, decision and expiry. |
| Commitment Monitor | Monthly | Compare official reporting and independent findings against a defined obligation. |
| Strategic Outlook | Quarterly, 20–35 pages | Test alternative paths, feedback effects and dated indicators. |
| Annual Assessment | Annual, 100–150 pages | Compare baselines, results and unresolved questions. Label extracts and incomplete years. |
| Sofia Decision Review | As decisions warrant | Explain authority, options, constraints, consequences and implementation. |

## File interface

Install the pinned ReportLab dependency. In a private working directory, prepare a JSON object with product, title, period, integer version, ISO cutoff, body and evidence. Each evidence object has id, title, summary and optional status, confidence, last_checked and url. Blank body text requests automated assembly. A line beginning with `# ` starts a section, `## ` marks a subheading and `> ` highlights a decision. Untrusted text is escaped and only HTTPS evidence links are accepted.

```sh
python editions.py private/issue.json private/archive/
python -m unittest discover -s tests -p 'test_editions*.py'
```

For finished layout, replace body and evidence with sections and sources. A section needs title, paragraphs and references, with optional topic and break (start on a new printed page). Each paragraph is text, an object containing a table of two to four columns with headers, or a caption and bars of [label, non-negative value] pairs. The chart scale begins at zero and ends at the greatest observed value. Sources carry id, title and optional date and url. Enter ISO publication dates where known. The notes field records methods and limitations. All cited IDs must resolve and every supplied source must be used. The output names include a content digest and version unless a safe stem is supplied. Existing files are never replaced.

The file interface validates source dates when supplied and checks structure. It cannot assess truth, independence or final page length. Inspect the PDF and record the actual page count. ReportLab uses local typefaces and requires no network calls. The HTML has no script and no external assets.

## Protected research editions

For private research import, put a fully structured JSON record in `protected/sources` and the matching PDF and HTML one directory above it, all with the same base name. Restrict write access to authorised custodians. The optional ISO field `prepared` records retrospective work performed after the evidence cut-off. The archive uses this date when present. Source records can carry a `finding`, `tier`, `date_or_version` and `access_status`. If a citation lacks a finding, it remains pending review. Record a precise finding only after checking what the source establishes and noting any access limitations.

On synchronisation outside demonstration mode, the archive stores SHA-256 digests of the three files, links each section to its references and relates source notes to records with the same URL. Repeating the same import leaves the existing entry in place. A digest identifies a file and cannot establish the truth of its contents or the independence of its sources. Preserve all originals when creating a revision. A fixed-layout edition may have a separate typesetting source. Consult the corresponding archived PDF for its original pagination and chart scales.

Imported research copies remain private. For subscriber distribution, prepare an edited issue in the publication desk using approved material. Check the rendered files before approval, then obtain the owner's release decision. Never promote a research copy by moving it to a public folder.

