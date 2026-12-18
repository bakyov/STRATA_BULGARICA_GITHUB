# Repository and evidence inventory

**19 December 2026 · Before engineering changes**
Repository [bakyov/STRATA_BULGARICA_GITHUB](https://github.com/bakyov/STRATA_BULGARICA_GITHUB) · [3.0 source pin](https://github.com/bakyov/STRATA_BULGARICA_GITHUB/tree/0c0f814adec714aef2fe68303f067b6131c500b0) · [machine-readable receipt](INVENTORY.json)

The 3.0 branch contained the newest institutional application and all commits from the observed default branch. The root guide still pointed to 1.0. Use the English application under `release/` for new work. Retain the older collection engine as a separate upstream archive with a one-way, versioned bridge. This keeps private research decisions independent of a public source refresh.

## Scope of verification

GitHub branch pagination returned **116 names and 115 distinct tips**. All 115 tip trees were enumerated recursively without truncation. Against the 3.0 base, 39 branches were behind, 76 had diverged and one was identical. The receipt gives the exact commit, ancestry counts, file and byte counts, SQLite object and packet count for each name, plus all 29 open pull requests. The tag reference and GitHub Releases lists were empty. These figures describe the pre-change observation. The audit did not merge, close or delete branches.

| Reference | Commit prefix | Role |
| --- | --- | --- |
| recovery/strata-before-1-0-1a2227db | 1a2227db8f | Original recovery checkpoint |
| release/1.0.0-rc | 8df0018e6b | First English distribution |
| main | 138e3384cb | Observed default branch, three commits behind 3.0 |
| release/2.0.0-rc | cdbb3b3a99 | Institutional workspace |
| release/2.1.0-rc | 057f5765d1 | Public site revision |
| release/3.0.0 | 0c0f814ade | Engineering baseline, tree 691ece59acd8f75ae8badc84180056f54a707e7e |

The 3.0 checkout contains **1,332 files and 191,566,307 bytes**. Every file was matched to its Git blob identifier using the recovery archive, distribution files, repository reads and the relevant export revisions. All 1,236 original recovery files also matched their SHA-256 manifest and earlier Git tree. Both 3.0 distribution ZIPs passed archive integrity checks and matched all 94 tracked release files. The audit checked the index checksums and row counts separately. Distribution-only material stays outside version control.

The branch trees contain 54 distinct SQLite blobs at the same path. Full database checks were run on the 3.0 and recovery snapshots. Other blob identities are preserved in the receipt. Each additional packet version on any branch was read and matched to its Git blob. Nineteen paths absent from the base contain **65 document records, 120 claims and 20 analyses**. A twentieth version, an older G20 labour packet, matches a failed checkpoint by SHA-256. Its replacement was applied. The branch-only material remains available at the listed commits for separate review. Automatically merging these proposals could reintroduce a failed import or attribute unreviewed content to the research director.

## Where the system lives

| Baseline area | Files | Function and boundary |
| --- | ---: | --- |
| `engine/` | 87 | 51 Python modules plus source registries, review receipts, scoring models and scripts |
| `vps/` | 67 | Collector, dataset adapters, OpenRouter gateway, queues, backup and service definitions, 44 knowledge packets |
| `github-state/` | 268 | SQLite checkpoint, queues, synthesised material, quotas and review ledgers |
| `site/` | 726 | Original-language interface and derived exports, including 133 catalogue, 28 analysis and 259 mass JSON files |
| `release/` | 94 | English application, editorial and access controls, protected archive bridge, local packaging and tests |
| `tests/` | 56 | Legacy verification suites |
| `.github/` | 9 | Seven workflows and two supporting files |
| `docs/`, repository root and `github-inputs/` | 25 | Historical guidance, configuration and input descriptions |

**Collection.** `engine/github_cloud.py` coordinates a temporary copy and checked SQLite backup. The VPS collector writes to `runtime/strata.sqlite` by default, or beneath `STRATA_DATA` when supplied. The tracked checkpoint is `github-state/strata.sqlite`. `vps/strata.py`, `datasets.py`, `knowledge.py`, `update_queue.py` and `analysis_work.py` handle registered sources, data adapters, stable evidence identities, packet checkpoints and work records. `engine/collect.py`, `cycle.py`, `actor_watch.py`, `treaties_online.py`, `speeches.py` and `participation.py` support feeds, archives, actor monitoring, treaty status, speeches and international projects. The GitHub checkpoint has 4,763,648 bytes of headroom under its existing 40 MiB guard. Store complete new source files separately.

**Analysis.** `mass_intelligence.py` and `mass_bridge.py` handle screening, sections and anchored findings. `contextual_review.mjs`, `automatic_review.py`, `national_risks.py`, `monitors.py` and `forecast_lifecycle.py` maintain historical routing, risk and forecast records. Other layers include `positions`, `practice`, `doctrine`, `idealpoints`, `memory`, `actor_issues`, `decision`, `advisor`, `strategic`, `research`, `intel`, `intelligence`, `advanced`, `global_engine`, `pro`, `pro_ai`, `ai_analysis`, `operations`, `observatory`, `public_catalogue` and `public_analyses`. These produce overlapping views. Counting their outputs together would inflate coverage.

**Application.** The private operational SQLite store defaults to `release/var/strata.sqlite3`. The bridge projects historical metadata into this separate store. The baseline uses `analytics.py`, `intelligence.py`, `editions.py`, `app.py`, `budget.py`, `backup.py`, `update.py` and `review_export.py`. The packaged public demonstration is a separate scope. No historical record acquired a new approval by inclusion in the inventory.

**Automation.** At inspection GitHub reported the inherited `cloud.yml` workflow as active. Its UTC schedule offers five-minute execution windows subject to default-branch, public-repository and opt-in checks. Execution and success require separate receipts. The six other definitions cover browser preview, independent checks, document tests, manual provider smoke testing, release verification and legacy tests. The VPS includes collection and backup timer templates. This audit used no network collectors, provider calls, scheduled launches or changes to workflow state.

## Data reconciliation

| Measure | Observed result | Interpretation |
| --- | ---: | --- |
| SQLite integrity and foreign keys | Passed | 37,179,392 bytes. SHA-256 `875fd1763aaa7f5970c14c71b75b6857985ae3106b920c069f8e540a9505db4c` |
| Source statuses | 2,415 successful, 837 errors | Recorded state among 3,252 rows. Current accessibility remains unknown |
| Items | 21,743 | 16,830 distinct non-empty URLs. Only 4,109 rows have publication dates |
| Notes | 15,409 | 6,308 linked items and 13,362 distinct propositions. Zero orphan notes. All carry unreviewed flags |
| Note dates | 14,499 absent | Preserve the distinction between ingestion and event time |
| Work ledger | 140 linked, 21,603 pending | 21,883 historical work records. Linking alone establishes no verification |
| Knowledge packets | 44 | 40 applied digests and four observed legacy digests whose original applied bytes are unknown |
| Packet documents | 413 | 398 distinct entity/category/URL keys and 351 exact URLs. 60 rows lack publication dates |
| Packet claims | 818 | All stored propositions and locators matched and resolved to evidence in the same entity |
| Packet analyses | 27 | All saved bodies, questions and evidence lists matched. All 151 reference uses resolved |
| Routing receipt | 9,238 of 9,264 | 26 lacked a context. The older engine marked 75 of 1,863 risk pairs verified and 1,788 pending |
| Forecast register | 29 questions | 28 unresolved, one resolved and excluded. Zero eligible resolved point forecasts |
| Other registers | 8 monitors, 4 priority forecasts | Different scopes. SQLite has no forecast rows |

The separate registries contain 156 entries in `engine/source_registry.json`, 21 API definitions and 1,081 VPS source definitions covering 67 entities and 12 categories. The collector configuration lists four feeds, three archives, four legal sources, 13 indicators, three media queries and seven Crossref topics. Coverage overlaps across registers.

Across 256 queue shards, 19,548 current URLs include 7,535 marked analysed, 6,875 indexed, 3,733 pending, 377 retry and 1,028 skipped. Of the analysed group, 4,456 have the planned chunk count, 1,086 are partial and 1,993 are triage. The archive records 8,619 body hashes, of which 7,956 are distinct. **1,552 of 17,869 extracted claims lack an anchor.** There are 1,715 machine syntheses labelled analysed and 502 insufficient. The counters cannot establish the number of human readings or the factual accuracy of any claim.

The historical quota files record 20,984 strategic requests and USD 17.852733 across nine date keys, plus 15,989 requests and USD 0 recorded in the other ledger across fourteen date keys. These are historical counters with potentially overlapping scopes. They do not establish a current balance or an invoice. This inventory makes zero model requests.

## Reproduction and safeguards

Use a clean checkout or an extracted Git archive. The command accepts a stopped snapshot without SQLite sidecars. Keep the original unchanged if a journal exists and obtain a clean copy through the owner's normal backup procedure.

```sh
python3 release/inventory.py . --check
cd release
python3 -m unittest discover -s tests -p test_inventory.py -v
```

The check binds **312 analytical inputs** by relative path and SHA-256 before and after the read. It compares all aggregate metrics to `INVENTORY.json`. Exit 0 means the analytical receipt matched, exit 1 indicates drift or a reconciliation exception and exit 2 indicates an incomplete audit. Omit `--check` to audit a later snapshot without enforcing the old counts. Investigate every difference before replacing the baseline. The receipt records the branch census separately, as fixed evidence of an earlier observation. The offline check never queries or moves a branch.

For full-tree verification in a repository with the original objects, run `python3 release/audit.py . /new/private/path/recovery.zip 0c0f814adec714aef2fe68303f067b6131c500b0` using a fresh destination. The existing recovery tool reads the pinned Git tree and validates each archived file. A successful mechanical check leaves editorial review, missing text recovery, independent corroboration and prospective forecasting performance open.
