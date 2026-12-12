"""National risk register: coverage, forecasts, unknown state and shared consumers."""
import sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'engine'))
import monitors,intel,tools,national_risks
class NativeNationalRiskTests(unittest.TestCase):
    def test_context_is_not_independent_instrument_evidence(self):
        candidate={'analysis_id':'abc','url':'https://example.org/a','date':'2026-12-10','title':'Related topic'}
        m={'signals':[candidate],
           'sources':[{'id':'source-a','url':'https://example.org/a'}],
           'facts':[{'text':'Проверен конкретен факт.','date':'2026-12-09','source':'source-a'}],
           'evidence_reviews':[]}
        self.assertEqual(national_risks.verified_signal_rows(m),[])
        m['evidence_reviews']=[{'analysis_id':'abc','source_url':'https://example.org/a',
                                'event_date':'2026-12-09','anchor_sha256':'proof',
                                'method':'two_pass_ai_source_review'}]
        confirmed=national_risks.verified_signal_rows(m)
        self.assertEqual(len(confirmed),1)
        self.assertEqual(confirmed[0]['title'],'Проверен конкретен факт.')
        self.assertEqual(confirmed[0]['evidence_status'],'verified_primary')
        self.assertEqual(confirmed[0]['analysis_id'],'abc')
        m['evidence_reviews'][0]['source_url']='https://example.org/other'
        self.assertEqual(national_risks.verified_signal_rows(m),[])

    def test_native_register(self):
        a=monitors.build_section(ROOT)
        i=intel.build_section(ROOT,a['monitors'])
        t=tools.build_section(ROOT,a['monitors'],{})
        national_risks.integrate(ROOT,a,i,t)
        r=a['risk_register'];n=[m for m in r if m['kind']=='national']
        self.assertEqual(len(n),26)
        self.assertEqual(len(a['risk_model']['priority_ids']),11)
        self.assertEqual({m['id'] for m in r if m['national_priority']},set(a['risk_model']['priority_ids']))
        selected=set(a['risk_model']['priority_ids'])
        self.assertEqual({x['risk_id'] for x in i['warnings'] if x['national_priority']}, selected)
        self.assertEqual({x['risk_id'] for x in a['scenario_register'] if x['national_priority']},selected)
        self.assertTrue(all(x['national_priority'] == (x['risk_id'] in selected) for x in a['scenario_register']))
        self.assertEqual({x['id'] for x in a['forecast_register'] if x['national_priority']},
                         {x['id'] for x in a['forecast_register'] if selected.intersection(x['risk_ids'])})
        self.assertTrue(all(x['likelihood'] is None for x in a['scenario_register'] if x['risk_id'].startswith('nat-')))
        self.assertEqual(len(r),len(a['monitors'])+26)
        self.assertEqual(len({m['id'] for m in r}),len(r))
        self.assertEqual(len(a['forecast_register']),29)
        self.assertTrue(all('context_candidates' in f for f in a['forecast_register']))
        self.assertTrue(all(x['analysis_id'] in
                            {y.get('analysis_id') for y in next(m for m in r if m['id'] in f['risk_ids']).get('evidence_reviews',[])}
                            for f in a['forecast_register'] for x in f['evidence']
                            if len(f['risk_ids'])==1))
        by_id={m['id']:m for m in r}
        hybrid=by_id['nat-hybrid-attacks']
        self.assertIn(hybrid['id'],selected)
        self.assertIsNone(hybrid['likelihood'])
        self.assertIsNone(hybrid['warning'])
        self.assertEqual(len(hybrid['scenarios']),3)
        self.assertEqual(hybrid['forecast']['id'],'nat-hybrid-attacks')
        priority=a['risk_model']['priority_ids']
        self.assertTrue(all(by_id[rid].get('forecast') for rid in priority))
        self.assertTrue(all(by_id[rid]['forecast']['id'] in
                            {f['id'] for f in a['forecast_register']} for rid in priority))
        self.assertEqual({by_id[rid]['forecast']['id'] for rid in
                          ('black-sea','ukraine-talks','fiscal','north-macedonia')},
                         {'event-black-sea','event-ukraine-talks','event-fiscal','event-north-macedonia'})
        self.assertEqual(by_id['energy']['forecast']['id'],'nat-energy')
        for rid in ('black-sea','ukraine-talks','fiscal','north-macedonia'):
            forecast=by_id[rid]['forecast']
            self.assertIsNone(forecast['likelihood'])
            self.assertIsNone(forecast['probability_band'])
            self.assertTrue(forecast['criteria'] and forecast['resolution_source'].startswith('https://'))
        self.assertTrue(all(f['id']!='event-energy' for f in a['forecast_register']))
        self.assertEqual(sum(m['score'] is not None for m in n),6)
        self.assertEqual({m['id'] for m in r},set(i['risk_ids']))
        self.assertEqual(set(i['risk_ids']),set(t['risk_ids']))
        self.assertEqual(len(a['scenario_register']),sum(len(m['scenarios']) for m in r))
        self.assertTrue(all('linked_analysis_ids' in f for f in a['forecast_register']))
        self.assertTrue(all('linked_analysis_ids' in x for x in i['warnings']))
        self.assertTrue(all('linked_analysis_ids' in s for s in a['scenario_register']))
        self.assertTrue(all(m['forecast']['criteria'] and m['impact_basis'] for m in n))
        self.assertTrue(all(m['warning'] is None and m['score'] is None for m in n if m['likelihood'] is None))
        self.assertTrue(all(m['warning']['basis']=='baseline_only' for m in n if m['likelihood'] is not None))
        self.assertTrue(all(s['likelihood'] is None for m in n for s in m['scenarios']))
        f=next(x for x in a['forecast_register'] if x['id']=='nat-infrastructure')
        self.assertEqual(set(f['risk_ids']),{'nat-infrastructure','nat-public-safety'})
