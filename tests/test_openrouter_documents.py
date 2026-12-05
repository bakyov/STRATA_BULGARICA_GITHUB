import json
import sqlite3
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "vps"))
import openrouter_documents as documents
import openrouter_queue as queue

class DocumentTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        queue.initialize(self.db)
        self.registry = {"entities":{"BGR":{}}, "categories":{"official":{}}}
        self.quote = "This is an illustrative test statement, not an actual event."
        self.doc = {"approved_for_ai":True, "entity":"BGR", "category":"official",
                    "url":"https://example.org/test", "title":"Test fixture",
                    "text":self.quote * 5}
        self.calls = 0

    def tearDown(self):
        self.db.close()

    def inference(self, *args):
        self.calls += 1
        return json.dumps({"claims":[{"kind":"official_statement",
            "paragraph":1,"quote":self.quote,"proposition":"Тестово твърдение."}]})

    def test_success_and_dedup(self):
        a = documents.process(self.db,self.doc,self.registry,"test:free",self.inference)
        b = documents.process(self.db,self.doc,self.registry,"test:free",self.inference)
        self.assertEqual(a,b)
        self.assertEqual(self.calls,1)
        self.assertEqual(a["schema"],"strata.knowledge/1")
        self.assertEqual(len(a["records"]),2)
        self.assertNotIn(self.quote,json.dumps(a))
        self.assertEqual(self.db.execute("SELECT SUM(used) FROM ai_budget").fetchone()[0],1)

    def test_reject_invented_quote(self):
        with self.assertRaises(ValueError):
            documents.process(self.db,self.doc,self.registry,"test:free",
                lambda *args: json.dumps({"claims":[{"kind":"assessment","paragraph":1,
                    "quote":"This never appears in the source.","proposition":"Test"}]}))
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM ai_processed").fetchone()[0],0)
        self.assertEqual(self.db.execute("SELECT SUM(used) FROM ai_budget").fetchone()[0],1)

    def test_permission_required(self):
        self.doc["approved_for_ai"] = False
        with self.assertRaises(ValueError):
            documents.process(self.db,self.doc,self.registry,"test:free",self.inference)
        self.assertEqual(self.calls,0)

    def test_budget(self):
        for _ in range(650):
            self.assertTrue(queue.reserve(self.db,"document"))
        with self.assertRaises(RuntimeError):
            documents.process(self.db,self.doc,self.registry,"test:free",self.inference)
        self.assertEqual(self.calls,0)

if __name__ == "__main__":
    unittest.main()
