# Backup and restoration

## Historical checkpoint

The fixed Git reference is 1a2227db8fcaae9a414d36348777f3462bbf7b3a. Its original 1,236 tracked blobs have a combined size of 190,627,882 bytes. The recovery branch is recovery/strata-before-1-0-1a2227db. In an independent clone containing the revision, run

```sh
python release/audit.py . /safe/initial.zip 1a2227db8fcaae9a414d36348777f3462bbf7b3a
git worktree add --detach /safe/recovered 1a2227db8fcaae9a414d36348777f3462bbf7b3a
```

The audit creates the ZIP and a manifest, re-reads every member against the Git blob identifier, restores to temporary storage and checks SQLite integrity. The compressed ZIP digest can vary with platform metadata. Compare the individual file digests for a portable test. Use a detached recovery tree for inspection. Never reset a live branch over later automatic updates.

## Operational installation

Stop writers and take daily and pre-upgrade backups from the application directory. In the active environment run `python backup.py create /safe/new.zip` and `python backup.py restore /safe/new.zip /safe/staging-new`. The source contains the current SQLite database, protected input and local editions. Restore only trusted archives. The staging directory must be new. The program verifies all members, checksums, SQLite integrity and foreign keys. A newly generated archive is restored once for immediate verification. Store the resulting ZIP privately on encrypted storage with a separate off-machine copy. The ZIP itself is not encrypted.

A full recovery requires the matching application code. With the service stopped and the original installation preserved, place the recovered protected/ directory beside app.py and the recovered editions/ directory beside STRATA_DB. Use `python app.py restore /safe/staging-new/strata.sqlite3` on an existing installation to restore the database and clear sessions. For an empty installation initialise a fresh database first. Check health, log in, inspect a dossier and download a verified edition. Do not import a historical collection database as an operational portal database.

The dashboard button backs up the operational SQLite file only. It cannot replace the complete backup or the protected source checkpoint. Restrict backup access like administrator access. Rehearse a full recovery after each schema change and at least monthly during use.
