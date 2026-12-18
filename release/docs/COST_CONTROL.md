# Model usage and cost control

The historical engine retains its original OpenRouter integrations, free model selection, strategic provider and optional secondary provider. Its quota ledgers report request counts, token usage, model health and recorded dollar amounts. Read them using audit.py. They are separate from the new local euro ledger. The local ceiling cannot limit another process or replace supplier account controls. No API key, card, live model call or paid trial is required by this release.

| Local mode | Monthly ceiling in EUR | Daily ceiling in EUR, rounded down for display |
| --- | ---: | ---: |
| Economy | 50 | 1.61 |
| Standard | 100 | 3.22 |
| Professional | 200 | 6.45 |
| Extended | 250 | 8.06 |

The default is Economy and network dispatch is disabled. Change the ceiling in Operations. The ledger uses integer micro-euros. Each attempt reserves a conservative input bound, the maximum permitted output and a fixed allowance before networking. The daily share is one thirty-first of the mode and never rolls over. The monthly limit includes reservations. A failed or uncertain call retains its reservation. Inspect outstanding items against provider statements before making any manual reconciliation.

For a future approved provider, pass budget.dispatch an idle SQLite connection, a task name, public text and a routes mapping. The standard lane accepts extract, classify and review. The advanced lane accepts analysis, legal, edit and contradiction. Each lane is an ordered list of up to three attempts with a model, HTTPS url, key_env naming a secret environment variable and input, output and fixed integer tariffs. Round rates upwards, allow for exchange rates and overhead, and confirm the provider enforces the requested output limit. A repeated route permits one more attempt. Duplicate jobs in batch are removed, and completed results are reused by fingerprint. Rate limiting defaults to six attempts per minute. Model output remains an untrusted, unsigned draft. It receives no tools.

An operator would have to provide a provider configuration, a private key through the environment, explicit approval of the source as public and STRATA_MODEL_ACCESS=enabled outside the default disabled container configuration. No live dispatch is exposed through the public HTTP service. Use source hashes and deterministic indexing before requesting analysis. If a provider charges undisclosed fees, changes its tariff or ignores output limits, local estimates can diverge from invoices. Apply a provider-side hard cap before any live use. Reconcile all sources independently.
