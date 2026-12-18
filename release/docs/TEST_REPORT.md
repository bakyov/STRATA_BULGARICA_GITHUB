# Historical test report · 18 December 2026

Use the [dated verification register](VERIFICATION.md) for version 3.0.

Tests use separate disposable databases and synthetic identities. No real messages, payment transactions or live model requests were used.

| Check | Observed result |
| --- | --- |
| Source and recovery | Initial Git object identity, ZIP member verification, detached restoration and read-only SQLite integrity passed. The baseline bundle was six commits behind and was completed before migration |
| Local release suite | 36 tests passed with the protected data present. The suite includes nine analytical tests, four migration and historical tests, five budget tests, six publication tests, seven portal tests, four site checks and one synchronisation test |
| API and authentication | Demonstration, login, reset and reuse rejection, term changes, cross-institution access rejection, owner-only publication, staff/private samples, restricted editions, billing, rate limits and backups exercised |
| Analytics | All twenty instruments returned records. Visibility, reciprocal links, admission rules, idempotent imports, change, no-change, rollback, horizon handling and Brier calculations were exercised. Quantitative scoring fixtures remain in tests |
| Publications | All seven product templates rendered. Eight private issues imported into a clean database. The second import added none. Staff downloads matched all sixteen PDF and HTML files. Anonymous access was rejected |
| Interaction and layout | Node handler tests used a real local ASGI service. Chromium exercised the public form, navigation, sign-in, all instruments, history, exports and management pages. Viewports were 1440 × 1000, 1280 × 800, 768 × 1024 and 390 × 844 |
| Language and links | Source checks scan for Cyrillic, a limited set of inconsistent spellings, exposed secret patterns, missing site assets, broken internal links and missing fragments. Private URLs can contain original-language paths. This check is not independent linguistic certification |
| Installation | Native CPython 3.12 installation from packaged Linux wheels passed pip check and database initialisation. Container build, configuration syntax and HTTP health were exercised in GitHub Actions |
| Limitations | Browser coverage is representative. No Windows host, external production infrastructure, live provider tariffs, throughput guarantee or comprehensive third-party link availability test is claimed |

Reproduce from the release directory with `python -m unittest discover -s tests -v`, `node tests/test_portal_ui.js`, `python verify.py` and `python tests/portal_browser.py`. Use a QA virtual environment with httpx 0.28.1 and Chromium for the optional browser checks. The public pipeline skips private-data-only tests. A compatibility warning from Starlette's httpx test client is present. The application does not depend on the test client at runtime.

An early duplicate schedule failed the existing single-scheduler test. The additional timer was removed. A first container probe encountered a connection reset during start-up. Retries are bounded and the second check passed. A simulated DOM lacked an accessibility attribute function used by the matrix. The fixture now implements it. Detailed run identifiers and the final revision belong in the private handover receipt.
