# STRATA BULGARICA
## Bulgaria in International Affairs

**3.0 · Evidence and institutional edition · 19 December 2026**

Read [the verified results](docs/VERIFICATION.md), [project state](PROJECT_STATE.md), [reconciliation](docs/INVENTORY.md) and [engineering decisions](docs/DECISIONS.md). After launching a demo, sign in with a staff account and open **Evidence lab → Run historical replay**. Select **What each new observation changed** to compare the same forecast target with and without the newest eligible data. The owner edition also searches the retained [originals](docs/ARCHIVE_SEARCH.md) and [research packets](docs/PACKET_REVIEW.md).
The [Version 3 guide](docs/STRATA_3.md) explains the assessment desk, source grouping, challenge record, edition controls and reproducible offline audit.

Open http://127.0.0.1:8000/ after startup. Select Sign in for the institutional workspace. See [the operating guide](docs/INSTITUTIONAL_WORKSPACE.md).

An independent research initiative led by Georgi Bakyov, PhD. The reading room traces Bulgarian decisions, their implementation and their consequences for international partners. Its primary audience is the diplomatic community in Sofia.

From this directory, use Python 3.12 and run `python setup.py demo` to create an isolated demonstration. On Windows, double-click **Start-Windows.cmd**. Copy a temporary account and password from the terminal to **Sign In** at http://127.0.0.1:8000/portal. Each new demo starts separately. It has no access to the private research collection.

For a real local workspace use `python setup.py owner` once with your own email address. Choose a password at the hidden prompt. Subsequent starts use `python setup.py start`. See [Local setup](docs/LOCAL_SETUP.md), [Administration](docs/ADMIN_GUIDE.md), [Reader guide](docs/CLIENT_GUIDE.md) and [Research workflow](docs/ANALYST_GUIDE.md). The publicly available code includes only demonstrable cases. The owner's separate distribution includes additional protected material.

### Release boundaries

- **public/** is the complete standalone site. It can prepare an access request on the device. Running the application adds server-side submission and a protected portal.
- **protected/** is an optional local data directory. It must stay out of public repositories, static hosting, container builds and email attachments intended for prospective readers.
- **var/** stores the accounts, institutional terms, evidence history, log and rendered editions. Preserve it across upgrades.
- The previous collection engine, source-language archive, existing single scheduler and historical registers remain separate. Use the one-way [bridge](docs/AUTOMATION_GUIDE.md) for read-only indexing. No historical probability is converted into a new score.

Consult [Release notes](docs/RELEASE_NOTES.md), [Project state](PROJECT_STATE.md), [deployment](docs/DEPLOYMENT.md) and [recovery](docs/BACKUP_AND_RESTORE.md) before operating the service. No new subscription, charge, real payment or author signature is implied.
