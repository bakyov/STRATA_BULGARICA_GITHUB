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
    def test_priority_event_registry_is_prospective_and_unscored(self):
        root=Path(__file__).resolve().parents[1]
        cfg=fl.load(root/'engine/priority_forecasts.json')
        rows=fl.load(root/'engine/forecast_registry.json')
        self.assertEqual(len(cfg['forecasts']),4)
        self.assertEqual(len({x['id'] for x in rows}),len(rows))
        for spec in cfg['forecasts']:
            matching=[r for r in rows if r['id']==spec['id']]
            self.assertEqual(len(matching),1)
            row=matching[0]
            self.assertEqual(row['version'],fl.version(spec))
            self.assertIsNone(row['likelihood'])
            self.assertIsNone(row['probability_band'])
            if row['id']=='event-fiscal':
                self.assertEqual(row['outcome'],1)
                self.assertEqual(row['resolution']['event_date'],row['registered_at'])
                self.assertEqual(row['registered_at'],'2026-12-11')
                self.assertIn('ST-16553-2026-INIT',row['resolution']['act_url'])
                self.assertFalse(row['eligible_for_evaluation'])
                check=dict(spec)
                fl.overlay([check],rows,dt.date(2026,12,16))
                self.assertEqual(check['resolution_status'],'resolved')
                self.assertIsNone(check['brier_interval'])
            else:
                self.assertIsNone(row['outcome'])
                self.assertFalse(row.get('resolution'))
                self.assertTrue(row['eligible_for_evaluation'])
            self.assertLess(row['registered_at'],row['event_end'])
        self.assertEqual(len(cfg['links']),1)
        self.assertEqual(cfg['links'][0]['forecast_id'],'nat-energy')

    def test_explicit_evidence_required(self):
        source="The final report for calendar year 2027 records an actual surplus."
        p={"outcome":1,"reason":"Final official data","anchor":"records an actual surplus","period_anchor":"calendar year 2027"}
        self.assertTrue(fl.valid(p,source))
        self.assertFalse(fl.valid(dict(p,outcome=None),source))
        self.assertFalse(fl.valid(dict(p,anchor="invented result"),source))
        self.assertFalse(fl.valid(dict(p,outcome=True),source))

if __name__=="__main__":unittest.main()
