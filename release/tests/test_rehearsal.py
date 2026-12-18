"""Public historical rehearsal. No live register revisions or external service calls."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import editions
import lab
import rehearsal


class DraftRehearsal(unittest.TestCase):
    def setUp(self):
        self.db = rehearsal._fresh()
        self.addCleanup(self.db.close)

    def test_requires_an_actual_run(self):
        with self.assertRaisesRegex(ValueError, "Missing or altered"):
            rehearsal.prepare(self.db)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM lab_run").fetchone()[0], 0)

    def test_read_only_and_excludes_unrelated_material(self):
        lab.replay(self.db)
        expected = rehearsal.prepare(self.db)
        lab.ingest(self.db, b"Private body", "private.txt",
                   dict(title="Private working papers", issuer="Unrelated publisher", date="2025-01-01",
                        url="https://example.invalid/internal", scope="Personal notes"), "editor@example.invalid")
        self.db.execute("INSERT INTO lab_run(id,data) VALUES(?,?)", ("unrelated", '{"private":"sensitive"}'))
        self.db.execute("PRAGMA query_only=ON")
        actual = rehearsal.prepare(self.db)
        self.assertEqual(actual, expected)
        for document in actual:
            markup = editions.html(document)
            self.assertIn("Private draft / Unsigned", markup)
            self.assertNotIn("Subscriber edition", markup)
            self.assertNotIn("example.invalid", markup)
            self.assertNotIn("Private working papers", markup)
            for record in document["sources"]:
                self.assertIn('href="#src-' + record["id"] + '"', markup)
                self.assertLessEqual(record["date"], document["cutoff"])
        self.assertIn("Retrospective question excluded", editions.html(actual[0]))
        self.assertIn("0.184014", editions.html(actual[1]))

    def test_extra_link_on_a_claim_blocks_rendering(self):
        lab.replay(self.db)
        self.db.execute("""INSERT INTO lab_link SELECT node,source,passage,stance,'extra',reason
                           FROM lab_link WHERE node='CASE-LAW' LIMIT 1""")
        with self.assertRaisesRegex(ValueError, "Missing or altered"):
            rehearsal.prepare(self.db)

    def test_rendered_files_receipt_and_offline_boundary(self):
        def offline(*args, **kwargs):
            raise AssertionError("Unexpected network call")

        with tempfile.TemporaryDirectory() as parent, patch("socket.socket.connect", offline):
            output = rehearsal.generate(Path(parent) / "draft")
            receipt = json.loads((output / "receipt.json").read_text(encoding="utf-8"))
            self.assertFalse(receipt["published"])
            self.assertEqual(receipt["paid_calls"], 0)
            self.assertEqual(len(receipt["files"]), 4)
            self.assertEqual(receipt["counts"]["source"], receipt["verified_projections"])
            self.assertEqual(set(receipt["reference_codes"].values()), set(receipt["source_manifest"]))
            self.assertEqual(receipt["counts"]["link"], sum(map(len, receipt["case_links"].values())))
            self.assertEqual(receipt["counts"]["impact"], sum(receipt["review_candidates"].values()))
            self.assertEqual(receipt["prospective_questions_scored"], 0)
            self.assertEqual(len(receipt["excluded_questions"]), 1)
            changes = {row["prior"]: row for row in receipt["historical_changes"]}
            self.assertEqual(changes["QUESTION"]["successor"], "REPLAY")
            self.assertEqual(changes["PLEDGE"]["successor"], "ROAD")
            for entry in changes.values():
                self.assertTrue(entry["automated_screen"])
                for screening in entry["automated_screen"]:
                    self.assertIn(screening["source"], entry["new_sources"])
                    self.assertTrue(screening["reason"])
            history = receipt["historical_evaluation"]
            self.assertEqual("HICP-" + lab.digest(history), receipt["historical_run"])
            self.assertEqual(history["model"]["eligible"], 120)
            self.assertEqual(history["model"]["events"], 39)
            self.assertEqual(sum(history["reassessments"].values()),120)
            series=history['inputs']['bulgaria_hicp.csv']['rows']
            for row in history["rows"]:
                shift=row['revision']
                self.assertEqual(shift['after'],row['recent'])
                self.assertLess(shift['dropped'],shift['previous_cutoff'])
                self.assertLess(shift['previous_cutoff'],shift['admitted'])
                self.assertEqual(shift['admitted_passage'],row['through_passage'])
                self.assertEqual(series[shift['dropped']],shift['dropped_passage'])
                self.assertTrue(shift['reason'])
                self.assertLess(row["trained_through"], row["month"])
                self.assertNotEqual(row["through_passage"], row["outcome_passage"])
            for name, metadata in receipt["files"].items():
                raw = (output / name).read_bytes()
                self.assertEqual(lab.digest(raw), metadata["sha256"])
                self.assertEqual(len(raw), metadata["bytes"])
                if name.endswith(".pdf"):
                    self.assertTrue(raw.startswith(b"%PDF-") and raw.rstrip().endswith(b"%%EOF"))
                    self.assertIn(b"Private draft | Unsigned", raw)
                else:
                    self.assertIn("Editorial approval pending", raw.decode())
            with self.assertRaises(FileExistsError):
                rehearsal.generate(output)

    def test_rejects_both_static_site_directories(self):
        for public in (lab.HERE / "public", lab.HERE.parent / "site"):
            with self.assertRaisesRegex(ValueError, "private destination"):
                rehearsal.generate(public / "unpublished")
