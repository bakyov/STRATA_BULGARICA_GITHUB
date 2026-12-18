# Historical documentation for the earlier reading room

For the current release see [Institutional workspace](INSTITUTIONAL_WORKSPACE.md). The following description concerns the earlier research site.
# The public edition

**Release 1.0.0 candidate, 18 December 2026.** The owner-only demonstration hosts the eight files in `public/` with no client records, account credentials, full subscription documents, editor tools or analytics trackers. The demonstration contains unsigned public extracts. A successful demonstration deployment does not constitute external release, an editorial signature or a commercial launch.

## Use the demonstration

1. Read the dated assessments. Each one opens a deep link with a judgement, evidence, uncertainty and an observation that could lead to reassessment.
2. Select **Prepare a meeting**. Choose the foreign ministry, finance ministry or recovery coordination team. Download a plain-text note containing the question, evidence request, assessment, confidence and source links.
3. Compare the debt and deficit projections under **Bulgaria’s Decisions**. The measures use separate axes. Data on general government finances are kept separate from domestic cash accounting.
4. Open **Commitments**. The 53/59 bar counts accepted items. Article 1 of the 14 December Commission decision authorised €1,761,953,650. Recitals 14–15 deal separately with the €60,796,105 payment time limit. Together the figures reconcile to the €1,822,749,755 requested. The decision alone does not establish settlement or a final loss.
5. Under **Strategic Outlook**, open a hypothetical maritime signal. A conditional judgement will appear. The exercise issues no navigational advice.
6. Both public extracts have a reading view and a downloadable HTML edition with embedded styling when served over HTTP(S). Print from the browser to obtain a paper copy or PDF. Use the secure portal for controlled publications.

## Access and boundaries

The ASGI application serves the public directory at its root. Only a same-origin successful health response identifying both `service=strata` and `status=ok` enables the portal links and POST to `/api/access`. Opening files directly, hosting under a subdirectory or using the private demonstration leaves these actions in local draft mode. The draft is a text download. No request is sent, and no password is requested in this mode. A static copy cannot create a subscription or account.

Opening **Sign In** in the local application leads to `/portal`. The request form stores a lead for administrative review. The portal owner must set access terms through the administration interface. Do not copy any account export, private edition or server configuration into the public directory.

## Continuity and editorial scope

Both legacy Sites were checked out for inspection without saving new versions to them. The institutional history contains six revisions and the separate review site has one. The earlier saved V1 and V2 public home pages have matching content. V3 emphasises briefing preparation and the later V6 and V7 editions lead with a decision case. V8 also links to director material. The new edition retains briefing preparation, evidence links and publication comparison in English. It omits access to all old private reading rooms, director pages and multilingual drafts. An original architectural drawing replaces the photographic treatment. The design uses local system fonts, a navy and brass palette and text equivalents beside chart values.

The public edition is deliberately dated. It does not synchronise with private ingestion or republish edits from the subscriber portal. To change it, review the source records, revise the dated copy in `public/research.html` and the relevant extract, and update the regression values in `tests/site_checks.py`. Check the external documents manually, then run the checks below. Publish only the validated contents of `public/` as an explicit new static deployment.

## Checks performed

- Browser checks used desktop, laptop, tablet and phone frames of 1,440, 1,280, 768 and 390 CSS pixels. Observed document widths were 1,425, 1,265, 753 and 375 pixels including allowance for the vertical scrollbar. The landing view, three story links, preparation section, chart, monitor, outlook, publication section, author information and request layout were inspected. Both extract pages were inspected at the same four widths.
- The mobile menu opened, navigated to the outlook section and changed a conditional scenario. The finance ministry selector, supporting assessment, debt comparison, latest payment source and confirmation of a local-only draft were exercised. Four browser downloads were observed, comprising two HTML extracts, a meeting note and an access request draft. No message was sent.
- The automated suite checks the public file list, language, image and chart labels, headings, link targets and source host allowlist, measurement reconciliation, ASGI file delivery, an isolated enquiry and cross-origin rejection. No private data is required. The source URLs were consulted individually during research. The offline checks do not guarantee availability of remote sites.
- The checks are not a formal accessibility certification. No production mail or payments were exercised. A separately managed deployment is needed for hosted sign-in.

From the application directory, with test dependencies installed, run

```sh
node --check public/site.js
python -m unittest discover -s tests -p test_site.py -v
```

The packaged static edition was compared with the public directory before deployment. The managed hosting service returned a successful private deployment for source revision `48fd3c682bdc43807f9ffbd26f390d9f0e1a4fb7`. This is a separate Site source revision, independent of the main repository’s Git history.

