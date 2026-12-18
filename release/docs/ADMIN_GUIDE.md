# Administrator guide

## First start

From the release directory, after installing the dependencies, run the commands below. Set STRATA_DB to a persistent private SQLite file before the first command if the default var/strata.sqlite3 is unsuitable. Set STRATA_ORIGIN to the exact browser origin, without a path. The default local address is http://127.0.0.1:8000.

```sh
python app.py init
python app.py owner YOUR_EMAIL
python app.py serve
```

Replace YOUR_EMAIL with the verified address of Georgi Bakyov. The password prompt accepts 14 to 256 characters. The first owner is the only account permitted to authorise the byline. Protect operating-system access to the application, the database and all backup locations. The owner command is for first installation only. A trusted local operator can run `python app.py recover` to revoke the owner's sessions and obtain one password-setting code. Treat the console and its scrollback as sensitive.

Open /portal, choose **Sign in**, then **Operations**. Check the last intake time, unprocessed records, overdue reviews and ledger. A successful intake may leave all judgements unchanged. The counters refer to this installation. A local server has no automatic knowledge of external repository activity unless the corresponding input files arrive.

## Demonstration

Use a fresh private directory and database, separate from the operational instance. Run the following in a separate shell with the local origin. The first command prints seven random passwords once, for the seven authenticated roles in ascending order. Keep the output private. The public visitor needs no account.

```sh
export STRATA_DB=var/demo/strata.sqlite3
export STRATA_ORIGIN=http://127.0.0.1:8000
python app.py demo
python app.py serve
```

The demonstration excludes private intake, pilot imports and private sample downloads. It cannot attach the author's byline. Demonstration releases retain their draft markings. No account is created on a static website. Do not mix real account or financial data with test data.

## People, subscriptions and payments

1. **Enquiries** holds local requests and reset enquiries. Review the request and verify identity through an agreed channel. Recording a stage grants no access.
2. In **People**, invite a user. An institutional role requires the exact institution name. This field is the tenant identifier. Check spelling and distinguish legally separate missions with unique names. An institutional administrator can invite ordinary members into that institution and suspend or restore them.
3. Give the one-use code to the verified recipient privately. It expires in 30 minutes. Existing credentials remain valid until a reset is completed. Suspend a compromised account immediately. Role changes discard bookmarks and revoke sessions. A suspended user must sign in again after restoration.
4. In **Subscriptions**, select any member to set the shared term for its institution. For individual and trial access, select the particular user. Start and end are inclusive server dates. Renew by recording the revised term. Suspension or termination takes effect on the next protected request. Retirement hides a plan from future grants. It leaves existing terms in place. All active subscriber plans include the common released collection. A restricted edition is also available to current members and administrators of its designated institution, subject to the shared access term. Never reuse an institution name for a different client.
5. In **Accounts**, enter a unique reference, decimal euro amount and minimum billing details. Test authorisations are isolated by status and cannot be confirmed as bank receipts. Only confirm a transfer after checking the bank statement. Export confirmed entries to prepare invoices in the appropriate accounting system. Subscription changes are separate. No funds are transferred, invoices issued or external messages sent.

## Editorial control

Use **Research desk** to register evidence, prepare drafts and submit or resolve reviews as permitted. Use **Instruments** to locate source, dossier and forecast IDs. A draft can cite records already released to the reading room. Never paste confidential passages into text intended for circulation.

In **Publications**, select the product and check the institution selector. Leaving it blank makes this a common edition. For a commission, choose one existing institution before saving the first draft. Revisions retain their original circulation. Confirm the label on the draft and in the release prompt. Start a new series for a different audience. Enter title, period and one to forty record IDs. Leave the body blank for an initial compilation or enter edited paragraphs with headings beginning with a hash and a space. Save, render, then inspect PDF and HTML independently. The revision screen shows file digests. An editor or system administrator can approve rendered drafts. The owner must explicitly approve the byline and release to the selected audience. Staff retain access for review. Restricting an edition does not restrict its cited analytical records, so keep confidential commissioned material out of shared records. This is an editorial attribution without a digital certificate. Archiving withdraws future access to that edition. Previously downloaded files cannot be recalled.

## Operations

**Process pending intake** reads staged archive indexes and evidence packets. Duplicate checks are applied by the intake service. The button makes no provider request. Changes require editorial review. Budget ceilings control the separate model dispatcher and never authorise payment. Operations shows the most recent 200 audit entries and the number of service errors. Investigate retained error categories locally.

**Create verified snapshot** makes a private SQLite copy under the database directory in backups. Also preserve its sibling editions directory, the original private sources, migration receipts and deployment configuration in secured independent storage. Stop all service processes before restoring with `python app.py restore PATH`. The current database is copied first. Restored users must sign in again. Validate both the analytical register and publication downloads after restoring related files.

Before external use, review the proxy, trusted origin, deployment isolation, key custody, account provisioning, retention and legal terms. Payment and identity integrations require separate decisions. The local service has no hosted mail transport, automated invoice issuance or federated login.

