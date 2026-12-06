import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"engine"))
import automatic_review as ar

class AutomaticReviewTests(unittest.TestCase):
    def setUp(self):
        self.risk={"id":"example","updated":"2026-12-03","scenarios":[{"name":"A"}]}
        self.source="On 5 December 2026 the council adopted a decision. A separate proposal remains pending."
        self.p={"decision":"revise","reason":"Ново решение.","anchor":"the council adopted a decision","event_date":"2026-12-05","date_anchor":"5 December 2026","fact":"Съветът приема решение.","judgment_note":"Ново решение, но изпълнението остава неустановено.","implications_note":"Последиците за България зависят от изпълнението.","forecast_note":"","scenario_index":None,"scenario_note":""}
        self.today=dt.date(2026,12,6)
    def test_source_and_date_validation(self):
        self.assertTrue(ar.check(self.p,self.source,self.risk,self.today,True))
        self.assertFalse(ar.check(self.p,self.source,self.risk,self.today,False))
        self.assertFalse(ar.check(dict(self.p,anchor="invented quotation"),self.source,self.risk,self.today,True))
        self.assertFalse(ar.check(dict(self.p,event_date="2026-12-02"),self.source,self.risk,self.today,True))
        self.assertFalse(ar.check(dict(self.p,event_date="2026-12-07"),self.source,self.risk,self.today,True))
        self.assertFalse(ar.check(dict(self.p,scenario_index=9,scenario_note="Условие."),self.source,self.risk,self.today,True))
    def test_retain_and_defer(self):
        self.assertTrue(ar.check(dict(self.p,decision="retain"),self.source,self.risk,self.today,False))
        self.assertFalse(ar.check(dict(self.p,decision="defer"),self.source,self.risk,self.today,True))
        self.assertFalse(ar.check({},self.source,self.risk,self.today,True))
    def test_national_revision_preserves_rating_and_question(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);(root/"site").mkdir();(root/"engine").mkdir()
            dossier={"asof":"2026-12-03","sources":{},"cases":[{"id":"x","asof":"2026-12-03","facts":[],"source_ids":[],"analysis":"Стара оценка.","implications":"Последици.","forecast":"Условна прогноза.","scenarios":[{"condition":"Условие."}]}]}
            model={"asof":"2026-12-03","risks":{"x":{"question":"Същият въпрос?","likelihood":5,"impact":4,"rationale":"Стара основа."}}}
            (root/"site/thematic-assessments.json").write_text(json.dumps(dossier),encoding="utf-8")
            (root/"engine/national_risk_model.json").write_text(json.dumps(model),encoding="utf-8")
            source={"url":"https://example.org/decision","title":"Decision"}
            risk=dict(self.risk,id="nat-x")
            self.assertTrue(ar.revise(root,risk,self.p,source,"abc",self.today))
            self.assertFalse(ar.revise(root,risk,self.p,source,"abc",self.today))
            new=ar.read(root/"site/thematic-assessments.json")["cases"][0]
            self.assertEqual(new["rating_asof"],"2026-12-03")
            self.assertEqual(new["asof"],"2026-12-06")
            self.assertEqual(new["facts"][0]["date"],"2026-12-05")
            self.assertFalse(new["evidence_reviews"][0]["human_review"])
            self.assertEqual(ar.read(root/"engine/national_risk_model.json"),model)

if __name__=="__main__":unittest.main()
