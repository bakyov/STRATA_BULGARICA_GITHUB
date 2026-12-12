import datetime as dt
import json
import sys
import tempfile
import unittest
from unittest.mock import patch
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


    def test_explicit_probability_only(self):
        src="The official forecast estimates a 67% probability of the event."
        p={"rating_evidence":{"anchor":"a 67% probability of the event","percent":67,"rationale":"Съпоставим въпрос и хоризонт."}}
        self.assertEqual(ar.rating_level(p,src),5)
        self.assertIsNone(ar.rating_level(dict(p,rating_evidence=dict(p["rating_evidence"],percent=95)),src))
        for anchor in ["between 55–80% probability","at least 67% probability","a 67% probability not in the source"]:
            self.assertIsNone(ar.rating_level({"rating_evidence":{"anchor":anchor,"percent":67,"rationale":"Основание."}},src+" "+anchor if "source" not in anchor else src))
        self.assertIsNone(ar.rating_level({},src))

    def test_provisional_expert_band_revision(self):
        risk=dict(self.risk,likelihood=4)
        own={"level":5,"anchor":"the council adopted a decision","rationale":"Ново съществено основание.","counterargument":"Изпълнението не е сигурно.","uncertainty":"Ограничени данни."}
        p=dict(self.p,assessment_revision=own)
        self.assertEqual(ar.proposed_level(p,self.source,risk),5)
        self.assertTrue(ar.check(p,self.source,risk,self.today,True))
        self.assertFalse(ar.check(dict(p,assessment_revision=dict(own,level=7)),self.source,risk,self.today,True))
        self.assertFalse(ar.check(dict(p,assessment_revision=dict(own,anchor="invented quotation")),self.source,risk,self.today,True))
        self.assertFalse(ar.check(p,self.source,dict(risk,likelihood=None),self.today,True))
        self.assertFalse(ar.check(p,self.source,risk,self.today,False))

    def test_rating_revision_shared_forecast(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);(root/"site").mkdir();(root/"engine").mkdir()
            dossier={"asof":"2026-12-03","sources":{},"cases":[{"id":"x","asof":"2026-12-03","facts":[],"source_ids":[],"analysis":"Стара оценка.","implications":"Последици.","forecast":"Условна прогноза.","scenarios":[{"condition":"Условие."}]}]}
            model={"asof":"2026-12-03","risks":{k:{"forecast_id":"shared","question":"Същият въпрос?","likelihood":5,"impact":4,"rationale":"Стара основа."} for k in ("x","y")}}
            (root/"site/thematic-assessments.json").write_text(json.dumps(dossier),encoding="utf-8")
            (root/"engine/national_risk_model.json").write_text(json.dumps(model),encoding="utf-8")
            p=dict(self.p,rating_evidence={"anchor":"an 87% probability","percent":87,"rationale":"Същият прогнозен въпрос."})
            risk=dict(self.risk,id="nat-x",likelihood=5)
            self.assertTrue(ar.revise(root,risk,p,{"url":"https://example.org/decision","title":"Decision"},"abc",self.today,6))
            updated=ar.read(root/"engine/national_risk_model.json")
            self.assertEqual([x["likelihood"] for x in updated["risks"].values()],[6,6])
            self.assertEqual(updated["risks"]["x"]["impact"],4)
            self.assertEqual(updated["risks"]["x"]["rating_asof"],"2026-12-06")

    def test_high_warning_precedes_large_backlog_and_rotates(self):
        rows=[{"risk_id":"energy","assessment_date":"2026-12-03","candidates":[{}]*44},
              {"risk_id":"black-sea","assessment_date":"2026-12-03","candidates":[{}]*11},
              {"risk_id":"other","assessment_date":"2026-12-03","candidates":[{}]}]
        risks={"energy":{"warning":{"level":3},"score":12},
               "black-sea":{"warning":{"level":4},"score":16},
               "other":{"warning":{"level":3},"score":12}}
        receipts=[{"risk_id":"energy","reviewed_at":"2026-12-08T08:00:00Z"}]
        self.assertEqual([x["risk_id"] for x in ar.prioritized_reviews(rows,risks,receipts)],
                         ["black-sea","other","energy"])

    def test_portfolio_priority_without_overriding_high_warning(self):
        rows=[{'risk_id':rid,'assessment_date':'2026-12-03','candidates':[{}]} for rid in ('other','nat-defense','black-sea')]
        risks={'other':{'warning':{'level':4}},'nat-defense':{'warning':{'level':3}},'black-sea':{'warning':{'level':4}}}
        ids=[r['risk_id'] for r in ar.prioritized_reviews(rows,risks,[])]
        self.assertEqual(ids,['black-sea','other','nat-defense'])
        self.assertEqual(len(ar.PRIORITY_IDS),11)
        self.assertIn('nat-hybrid-attacks',ar.PRIORITY_IDS)

    def test_retry_backoff_is_assessment_scoped_and_never_week_long(self):
        candidate={"id":"a"*64,"fingerprint":"b"*64}
        current={"risk_id":"black-sea","assessment_fingerprint":"c"*64}
        changed=dict(current,assessment_fingerprint="d"*64)
        self.assertNotEqual(ar.review_retry_key(current,candidate),
                            ar.review_retry_key(changed,candidate))
        self.assertEqual(ar.retry_delay(1),300)
        self.assertEqual(ar.retry_delay(4),2400)
        self.assertEqual(ar.retry_delay(20),86400)
        self.assertEqual(ar.retry_delay(100),86400)

    def test_source_date_prioritizes_new_evidence(self):
        rows=[{"id":"old","kind":"document","date":"2026-12-08"},
              {"id":"fresh","kind":"strategic","date":"2026-12-07"},
              {"id":"unknown","kind":"document","date":"2026-12-08"}]
        entries={"old":{"source_dates":["2026-10-06"]},
                 "fresh":{"source_dates":["2026-12-04"]}}
        self.assertEqual([c["id"] for c in ar.ordered_candidates(rows,entries,"2026-12-03")],
                         ["fresh","unknown","old"])

    def test_source_selection_recovers_only_unique_exact_evidence(self):
        bundle=[{"available":True,"text":"Unrelated document."},{"available":True,"text":self.source}]
        self.assertEqual(ar.select_source(self.p,bundle),1)
        self.assertEqual(ar.select_source(dict(self.p,source_index="1"),bundle),1)
        self.assertEqual(ar.select_source(dict(self.p,source_index=2),bundle),1)
        self.assertEqual(ar.select_source(dict(self.p,source_index=0),bundle),1)
        self.assertIsNone(ar.select_source(dict(self.p,date_anchor="an invented date"),bundle))
        self.assertIsNone(ar.select_source(self.p,[dict(bundle[1]),dict(bundle[1])]))
        self.assertIsNone(ar.select_source(self.p,[dict(bundle[1],available=False)]))

    def test_invalid_optional_rating_does_not_discard_verified_core(self):
        bundle=[{"available":True,"text":self.source}]
        proposal=dict(self.p,assessment_revision={"anchor":"a fabricated probability anchor"})
        self.assertIsNone(ar.select_source(proposal,bundle))
        core,selected=ar.select_supported_proposal(proposal,bundle)
        self.assertEqual(selected,0)
        self.assertNotIn("assessment_revision",core)
        self.assertTrue(ar.check(core,self.source,self.risk,self.today,True))
        _,selected=ar.select_supported_proposal(dict(proposal,date_anchor="an invented event date"),bundle)
        self.assertIsNone(selected)
        _,selected=ar.select_supported_proposal(proposal,bundle+bundle)
        self.assertIsNone(selected)

    def test_multi_source_and_partial_coverage(self):
        import time
        urls=[{"url":"https://example.org/a","title":"A"},{"url":"https://example.org/b","title":"B"}]
        with patch.object(ar.mi,"follow",side_effect=["A "*200,"B "*10000]):
            result=ar.source_bundle(urls,{"example.org"},{},time.monotonic()+10)
        self.assertEqual(len(result),2)
        self.assertTrue(result[0]["complete"])
        self.assertFalse(result[1]["complete"])
        self.assertEqual(result[1]["url"],urls[1]["url"])
        self.assertEqual(ar.source_bundle(urls,set(),{},time.monotonic()+10),[])

    def test_archive_lane_never_refetches_and_never_claims_full_coverage(self):
        import time
        src={"url":"https://example.org/a","title":"A","verified_anchors":["On 5 December 2026 the council adopted a decision."]}
        with patch.object(ar.mi,"follow",side_effect=AssertionError("unexpected network fetch")):
            result=ar.source_bundle([src],{"example.org"},{},time.monotonic()+10,archive_only=True)
            self.assertTrue(result[0]["available"])
            self.assertTrue(result[0]["archived_anchors"])
            self.assertFalse(result[0]["complete"])
            self.assertEqual(result[0]["text"],src["verified_anchors"][0])
            self.assertEqual(ar.source_bundle([src],set(),{},time.monotonic()+10,archive_only=True),[])
            self.assertEqual(ar.source_bundle([{"url":src["url"]}],{"example.org"},{},time.monotonic()+10,archive_only=True),[])

if __name__=="__main__":unittest.main()
