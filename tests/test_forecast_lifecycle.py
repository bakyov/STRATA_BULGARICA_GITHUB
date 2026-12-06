import datetime as dt
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"engine"))
import forecast_lifecycle as fl

class ForecastLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.f={"id":"example","question":"Will event occur?","event_end":"2027-01-01","resolve_by":"2027-03-01","criteria":"Official final result","resolution_source":"https://example.org/result","likelihood":5,"probability_band":"55–80%","rationale":"Existing assessment"}
        self.today=dt.date(2026,12,6)
    def test_prospective_immutable_versions(self):
        rows=[]
        fl.sync(rows,[self.f],self.today)
        fl.sync(rows,[dict(self.f,rationale="Updated context")],dt.date(2026,12,7))
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["registered_at"],"2026-12-06")
        self.assertEqual(rows[0]["rationale"],"Existing assessment")
        fl.sync(rows,[dict(self.f,likelihood=6)],dt.date(2026,12,7))
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0]["likelihood"],5)
    def test_outcome_and_interval_not_point(self):
        rows=fl.sync([],[self.f],self.today)
        self.assertIsNone(fl.interval_score(None,1))
        self.assertEqual(fl.interval_score(5,1),[.04,.2025])
        self.assertEqual(fl.interval_score(5,0),[.3025,.64])
        fl.overlay([self.f],rows,dt.date(2027,1,2))
        self.assertEqual(self.f["resolution_status"],"awaiting_evidence")
        self.assertIsNone(self.f["outcome"])
        fl.overlay([self.f],rows,dt.date(2027,3,2))
        self.assertEqual(self.f["resolution_status"],"overdue")
        rows[0].update(outcome=1,resolution={"reason":"Official result"})
        fl.overlay([self.f],rows,dt.date(2027,3,2))
        self.assertEqual(self.f["resolution_status"],"resolved")
        self.assertEqual(self.f["brier_interval"],[.04,.2025])
    def test_no_retroactive_scoring(self):
        rows=fl.sync([],[self.f],dt.date(2027,1,1))
        rows[0]["outcome"]=0
        fl.overlay([self.f],rows,dt.date(2027,1,2))
        self.assertIsNone(self.f["brier_interval"])
    def test_explicit_evidence_required(self):
        source="The final report for calendar year 2027 records an actual surplus."
        p={"outcome":1,"reason":"Final official data","anchor":"records an actual surplus","period_anchor":"calendar year 2027"}
        self.assertTrue(fl.valid(p,source))
        self.assertFalse(fl.valid(dict(p,outcome=None),source))
        self.assertFalse(fl.valid(dict(p,anchor="invented result"),source))
        self.assertFalse(fl.valid(dict(p,outcome=True),source))

if __name__=="__main__":unittest.main()
