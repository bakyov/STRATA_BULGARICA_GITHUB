"""Read-only integrity check for consumers of the committed STRATA snapshot.

Run python tests/test_snapshot_contract.py --manifest to emit a portable JSON
receipt. This verifies consistency, never the truth of an analytical judgement.
"""
import hashlib
import json
import sqlite3
import sys
import unittest
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = {
    "observatory": "site/data/observatory.json",
    "topics": "site/strategic-topics.json",
    "strategic": "site/data/analyses/index.json",
    "mass": "site/data/mass/index.json",
}


def reconcile(rows, reviews, receipts):
    pairs = {(r["id"], risk) for r in rows for risk in r["risks"]}
    pending = {(r["id"], risk) for r in rows for risk in r["review_pending"]}
    waiting = {(c["id"], r["risk_id"]) for r in reviews for c in r["candidates"]}
    evidence = {(r["analysis_id"], r["risk_id"]) for r in receipts}
    if not pending <= pairs or pending != waiting:
        raise ValueError("Inconsistent review queue")
    if (pairs - pending) - evidence:
        raise ValueError("Missing review receipt")
    return dict(pairs=len(pairs), pending=len(pending), reviewed=len(pairs - pending))


def manifest(root=ROOT):
    def load(name):
        return json.loads((root / name).read_bytes())

    audit = load("github-state/assimilation-audit.json")
    versions = {k: hashlib.sha256((root / path).read_bytes()).hexdigest()
                for k, path in SOURCES.items()}
    if any(audit["source_revisions"][k] != v for k, v in versions.items()):
        raise ValueError("Snapshot combines different input revisions")
    counts = reconcile(load("site/data/analysis-routing.json")["rows"],
                       load("github-state/context-review.json")["reviews"],
                       load("engine/assessment-review-receipts.json")["receipts"])
    if counts["reviewed"] != audit["verified_pairs"]:
        raise ValueError("Inconsistent number of reviewed pairs")
    db = root / "github-state/strata.sqlite"
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro&immutable=1", uri=True)) as conn:
        if conn.execute("pragma quick_check").fetchall() != [("ok",)] or conn.execute(
                "pragma foreign_key_check").fetchone():
            raise ValueError("Invalid SQLite checkpoint")
        counts["items"] = conn.execute("select count(*) from items").fetchone()[0]
    with db.open("rb") as stream:
        versions["sqlite"] = hashlib.file_digest(stream, "sha256").hexdigest()
    return dict(schema="strata.snapshot/1", sha256=versions, counts=counts)


class SnapshotContract(unittest.TestCase):
    def test_committed_checkpoint(self):
        self.assertGreater(manifest()["counts"]["items"], 0)

    def test_receipt_must_be_present(self):
        with self.assertRaises(ValueError):
            reconcile([dict(id="a", risks=["r"], review_pending=[])], [], [])

    def test_old_receipt_does_not_close_reopened_pair(self):
        result = reconcile([dict(id="a", risks=["r"], review_pending=["r"])],
                           [dict(risk_id="r", candidates=[dict(id="a")])],
                           [dict(analysis_id="a", risk_id="r")])
        self.assertEqual(result, dict(pairs=1, pending=1, reviewed=0))


if __name__ == "__main__":
    if sys.argv[1:] == ["--manifest"]:
        print(json.dumps(manifest(), sort_keys=True))
    else:
        unittest.main()
