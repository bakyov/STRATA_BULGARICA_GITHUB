# Version 3.0.0 · 19 December 2026

See [the version 3 operating guide](STRATA_3.md) for current scope, controls, live-service limitations and the evidence audit. The notes below record prior releases.

# STRATA BULGARICA 1.0.0 · Release Candidate

**Bulgaria in International Affairs** is an independent research service led by Georgi Bakyov, PhD. Begin with the public decision, implementation and outlook sections. The local portal adds record-level evidence, saved work, institutional access, alert preferences, edition history and an editorial desk.

The private package adds a catalogue projection, historical cross-references, previous pilot dossiers and eight demonstration publications. Installing the public source alone cannot reproduce those protected files. For installation, use LOCAL_SETUP.md. For migration, verify the baseline and use BACKUP_AND_RESTORE.md and AUTOMATION_GUIDE.md.

### Compatibility

Python 3.12 is the reference runtime. The application database uses a separate schema and persistent paths. Do not point STRATA_DB at github-state/strata.sqlite. A demo database cannot become the live database. The legacy dashboard and collector are left available as historical infrastructure. Live payments and email delivery are disabled. The model adapter is opt-in. No human signature or compliance certification accompanies this release.
