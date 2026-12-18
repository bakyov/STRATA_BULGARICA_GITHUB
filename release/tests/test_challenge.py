"""Private challenge desk tests using the bounded Danube extracts and release fixtures."""
import json
import sqlite3
import unittest
from unittest.mock import patch

import analytics
import challenge
import lab


class ChallengeTests(unittest.TestCase):
    def setUp(self):
        db = self.db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        analytics.init(db, include_private=False)
        lab.init(db)
        lab.replay(db)
        self.user = {"role": "Analyst", "email": "analyst@example.test"}
        self.data = dict(topic="Ruse bridge", title_a="Reduced capacity",
                         statement_a="Road works were the main constraint on traffic.",
                         test_a="Compare traffic against available lanes at the time.",
                         title_b="Police activity",
                         statement_b="Systematic checks explain the observed congestion.",
                         test_b="Check the frequency of inspections in operational logs.",
                         stance_a1="supports", reason_a1="Repairs coincide with the reported delay.",
                         stance_a2="challenges", reason_a2="A separate mechanism involved police activity.",
                         stance_b1="challenges", reason_b1="The cabinet identified an alternative cause.",
                         stance_b2="supports", reason_b2="Police operations continued in the wider area.")
        for i, filename in enumerate(("works.txt", "police.txt"), 1):
            source, passage = db.execute("""SELECT s.id,p.id FROM lab_source s
                JOIN lab_passage p ON s.id=p.source WHERE s.filename=?""", (filename,)).fetchone()
            self.data["source"+str(i)] = source
            self.data["passage"+str(i)] = passage
        db.commit()

    def test_pair_and_reassessment(self):
        db = self.db
        before = db.execute("SELECT COUNT(*) FROM an_objects").fetchone()[0]
        ids = challenge.create(db, self.user, self.data)["ids"]
        self.assertEqual(ids, challenge.create(db, self.user, self.data)["ids"])
        self.assertEqual(db.execute("SELECT COUNT(*) FROM an_objects").fetchone()[0], before)
        for key in ids:
            row = json.loads(db.execute("SELECT data FROM lab_node WHERE id=?", (key,)).fetchone()[0])
            self.assertIn("CASE-"+row["alternative"], ids)
            self.assertNotEqual("CASE-"+row["alternative"], key)
            self.assertEqual(row["status"], "Staff draft")
            self.assertTrue(row["contrary_search"]["matched"])
            self.assertTrue(all(hit["source"] not in (self.data["source1"],self.data["source2"])
                                for hit in row["contrary_search"]["leads"]))
            self.assertEqual({r[0] for r in db.execute(
                "SELECT stance FROM lab_link WHERE node=?", (key,))}, {"supports", "challenges"})
        # Simulated intake solely in an isolated test database.
        meta = dict(title="Ruse bridge test", date="2025-01-11", issuer="Test fixture",
                    scope="Unit test", topics=["Traffic"], url="https://example.test/traffic")
        k = lab.ingest(db, b"Test traffic on Ruse bridge.", "fixture.txt", meta, "test")
        targets = {key for key, in db.execute("SELECT target FROM lab_impact WHERE source=?", (k,))}
        self.assertTrue(set(ids) <= targets)
        db.rollback()
        self.assertIsNone(db.execute("SELECT id FROM lab_node WHERE id=?", (ids[0],)).fetchone())

    def test_staff_drafts_separate_from_unsigned_rehearsal(self):
        import rehearsal
        baseline = rehearsal.prepare(self.db)
        challenge.create(self.db, self.user, self.data)
        self.assertEqual(baseline, rehearsal.prepare(self.db))

    def test_invalid_assignments(self):
        for changes in [dict(stance_a2="supports"), dict(stance_b1="neutral"),
                        dict(stance_b1="supports", stance_b2="challenges"),
                        dict(passage1=self.data["passage2"]), dict(reason_a1=""),
                        dict(test_a="No"), dict(statement_a=self.data["statement_b"]),
                        dict(title_b="\u041f\u0440\u043e\u0432\u0435\u0440\u043a\u0430"), dict(source1=self.data["source2"],
                                                     passage1=self.data["passage2"])]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                challenge.create(self.db, self.user, dict(self.data, **changes))
        with self.assertRaises(PermissionError):
            challenge.create(self.db, dict(self.user, role="Reader"), self.data)
        self.assertEqual(0, self.db.execute("SELECT COUNT(*) FROM lab_node WHERE id LIKE 'CASE-ACH-%'").fetchone()[0])

    def test_atomic_on_second_error(self):
        original = lab.attach
        def second(db, item, files):
            if item["id"].endswith("-B"):
                raise ValueError("Simulated second insert failure.")
            return original(db, item, files)
        with patch.object(lab, "attach", second), self.assertRaises(ValueError):
            challenge.create(self.db, self.user, self.data)
        for table, field in (("lab_node", "id"), ("lab_link", "node")):
            self.assertEqual(0, self.db.execute(
                f"SELECT COUNT(*) FROM {table} WHERE {field} LIKE 'CASE-ACH-%'").fetchone()[0])

    def test_local_search_boundaries(self):
        search = lambda q: challenge.search(self.db, {"term": q})
        self.assertTrue(any(r["kind"] == "Passage" and "Prior challenge" in r["reason"]
                            for r in search("Ruse")["hits"]))
        self.assertTrue(any("\u0440\u0435\u043c\u043e\u043d\u0442" in r["text"] for r in search("\u0440\u0435\u043c\u043e\u043d\u0442")["hits"]))
        self.assertTrue(any(r["kind"] == "Approved evidence" and "Register summary" in r["locator"]
                            for r in search("expenditure")["hits"]))
        self.assertFalse(search("nonexistentterm")["hits"])
        with self.assertRaises(ValueError):
            search(" ")
        result = search("Bulgaria")
        self.assertLessEqual(len(result["hits"]), result["limit"])
        self.assertLessEqual(result["matched"], result["scanned"])

    def test_only_documented_gaps(self):
        result = challenge.opportunities(self.db)
        self.assertEqual({r["target"] for r in result}, {"C-ACTION", "C-RRF"})
        self.assertTrue(all(r["test"] and r["reason"] and r["evidence"] for r in result))
        self.db.execute("UPDATE an_objects SET released=0 WHERE kind='Evidence'")
        self.assertEqual(challenge.opportunities(self.db), [])
        self.assertFalse(any(r["kind"] == "Approved evidence"
                             for r in challenge.search(self.db, {"term": "expenditure"})["hits"]))
