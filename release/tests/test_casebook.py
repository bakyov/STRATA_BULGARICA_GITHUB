"""Integrity checks for the public Danube dossier. No network required."""
from datetime import date
import hashlib
import json
from pathlib import Path
import unittest
from urllib.parse import urlparse

import passages


ROOT = Path(__file__).resolve().parents[1] / "casebook"
DOSSIER = json.loads((ROOT / "schengen.json").read_text(encoding="utf-8"))
DOCS = {d["file"]: d for d in DOSSIER["documents"]}
ITEMS = {item["id"]: item for item in DOSSIER["items"]}


class DanubeCase(unittest.TestCase):
    def test_source_reference(self):
        dates = []
        records = []
        self.assertEqual(len(DOCS), len(DOSSIER["documents"]))
        for name, doc in DOCS.items():
            self.assertEqual(Path(name).name, name)
            self.assertEqual(urlparse(doc["url"]).scheme, "https")
            self.assertTrue(doc["issuer"] and doc["scope"])
            dates.append(date.fromisoformat(doc["date"]))
            records.append((doc, (ROOT / name).read_text(encoding="utf-8")))
        self.assertEqual(dates, sorted(dates))
        # Reading as text also supports checkouts with CRLF line endings.
        payload = json.dumps(records, sort_keys=True).encode("utf-8")
        self.assertEqual(hashlib.sha256(payload).hexdigest(),
                         "42e9d977ce4ca1f559b81eb21783d708e3a0370fc9d060147ef26f5adb5f0b1e")

    def test_all_passages_and_claims_linked(self):
        extracted = {}
        for name in DOCS:
            raw = (ROOT / name).read_bytes()
            result = passages.extract(raw, name)
            self.assertTrue(passages.verify(raw, name, result))
            extracted[name] = result["passages"]

        used = set()
        self.assertEqual(len(ITEMS), len(DOSSIER["items"]))
        for item in ITEMS.values():
            self.assertTrue(item["test"] and item["citations"])
            for c in item["citations"]:
                name = c["file"]
                self.assertIn(c["stance"], {"supports", "challenges", "context"})
                self.assertTrue(c["reason"] and c["quote"].strip())
                self.assertTrue(set(DOCS[name]["topics"]).intersection(item["topics"]))
                matches = [p for p in extracted[name] if c["quote"] in p["text"]]
                self.assertEqual(len(matches), 1, (name, c["quote"]))
                self.assertEqual(matches[0]["text"].count(c["quote"]), 1)
                used.add((name, matches[0]["id"]))
        self.assertEqual(used, {(n, p["id"]) for n, ps in extracted.items() for p in ps})

    def test_rival_explanations_and_delivery(self):
        for item in ITEMS.values():
            if item["kind"] == "hypothesis":
                rival = ITEMS[item["alternative"]]
                self.assertNotEqual(item["id"], rival["id"])
                self.assertEqual(rival["alternative"], item["id"])
                self.assertIn("challenges", {c["stance"] for c in item["citations"]})
            if item["kind"] == "commitment" and item["status"] == "Implemented":
                self.assertLessEqual(date.fromisoformat(item["observed"]),
                                     date.fromisoformat(item["due"]))
                sources = {DOCS[c["file"]]["issuer"] for c in item["citations"]
                           if c["stance"] == "supports"}
                self.assertGreaterEqual(len(sources), 2)

    def test_retrospective_resolution_is_not_a_scored_forecast(self):
        replay = ITEMS["REPLAY"]
        self.assertIsNone(replay.get("probability"))
        cutoff = date.fromisoformat(replay["cutoff"])
        due = date.fromisoformat(replay["due"])
        inputs, outcomes = [], []
        for c in replay["citations"]:
            stamp = date.fromisoformat(DOCS[c["file"]]["date"])
            self.assertLessEqual(stamp, due)
            (inputs if stamp <= cutoff else outcomes).append(c["file"])
        self.assertEqual(inputs, ["decision.txt"])
        self.assertEqual(outcomes, ["outcome.txt"])

    def test_as_of_and_supersession(self):
        for item in ITEMS.values():
            cutoff = date.fromisoformat(item["as_of"])
            stamps = [date.fromisoformat(DOCS[c["file"]]["date"]) for c in item["citations"]]
            self.assertEqual(max(stamps), cutoff)
            if "supersedes" in item:
                prior = ITEMS[item["supersedes"]]
                self.assertLess(date.fromisoformat(prior["as_of"]), cutoff)
            if item["kind"] == "forecast":
                self.assertIsNone(item.get("probability"))
        initial = ITEMS["QUESTION"]
        self.assertEqual(initial["as_of"], initial["cutoff"])
        self.assertNotIn("resolution", initial)
        self.assertEqual(ITEMS["REPLAY"]["supersedes"], initial["id"])
        self.assertEqual(ITEMS["PLEDGE"]["status"], "Not yet due")
        self.assertEqual(ITEMS["ROAD"]["supersedes"], "PLEDGE")

    def test_new_documents_reach_preexisting_case_assessments(self):
        import sqlite3
        from contextlib import closing
        import analytics
        import lab

        with closing(sqlite3.connect(":memory:")) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            analytics.init(db, include_private=False)
            lab.init(db)
            lab.replay(db)
            impacts = set(db.execute("""
                SELECT s.filename, i.target
                FROM lab_impact i JOIN lab_source s ON s.id=i.source
                WHERE i.target LIKE 'CASE-%'
            """).fetchall())
            referrals = {(file, target) for file, target in impacts}
            for pair in [
                ("decision.txt", "CASE-DATES"),
                ("lanes.txt", "CASE-PLEDGE"),
                ("outcome.txt", "CASE-QUESTION"),
                ("works.txt", "CASE-ACCESS"),
                ("works.txt", "CASE-CAPACITY"),
                ("works.txt", "CASE-PAYMENT"),
            ]:
                self.assertIn(pair, referrals)
            self.assertEqual([], db.execute("PRAGMA foreign_key_check").fetchall())
