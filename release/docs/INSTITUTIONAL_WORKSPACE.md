# STRATA BULGARICA | Institutional workspace 3.0

The public journal presents the case, forecast evaluation, method, publications and access options. The portable journal prepares an unsent enquiry. Staff use the [Evidence lab](STRATA_3.md) in the running application. The full installation serves the portal and accepts enquiries. Earlier reading materials retain their original dates and status.

## Start and upgrade

For an isolated Windows demonstration, extract the package and run Start-Windows.cmd with Python 3.12 installed. Use the role-specific temporary credentials from the terminal at http://127.0.0.1:8000/portal. Use separate browser profiles for editorial and institutional roles. The demo database is new on each run.

For a new working installation run python setup.py owner once, then python setup.py start. For upgrades first stop the previous application, keep a separate backup of var, protected and the deployment environment, and verify restoration. Use a fresh code directory with a copy of the prior data directories and the existing configuration. Use the same database path, private files and edition folders. Run python setup.py start. Startup creates the additional tables automatically. Verify prior editions, user roles and restricted downloads before switching clients over. Never replace a live database with demo data.

## Institutional workflow

1. An administrator reviews external enquiries under Administration. Access and subscription terms require separate approval.
2. An active institutional subscriber or manager submits an unclassified question and requested UTC date in Requests. All members of the same institution and editorial staff can read the thread. The submitted date is a request, without a service guarantee.
3. The editorial team accepts or declines. Analysts can accept and move work to review. Notes entered at each stage are visible to the institution. Keep internal deliberations out of those fields.
4. Prepare a restricted edition from the request. The institution is preselected. Use Search, Saved and the evidence register for record IDs. Confirm scope and audience before saving. Render the draft and inspect the files. An editor or administrator approves. Only the owner can release.
5. Under Requests move to review and select Deliver edition. Only a published edition restricted to the same institution is eligible. A withdrawal or replacement reopens the request for editorial review. Delivery provides access in the portal. No email is sent.
6. On the dashboard use Refresh for the latest queue. Watchlist updates compare the last acknowledged revision with the current accessible version. Open the history to inspect changes outside the five summary fields. Mark as read establishes a personal baseline. Due reviews are deadlines, not confirmed changes.

The production service still requires hosting, TLS configuration, operational backups, and verification of institutional access and any commercial arrangements. The preview has no live client database, billing, connected mail or automatic release.
