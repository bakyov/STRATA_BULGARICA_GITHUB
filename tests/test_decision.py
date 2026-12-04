import sys,unittest,tempfile,datetime as dt
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'engine'))
import collect as c,decision as d
D=dt.date(2026,11,30); C={'BGR':{'name':'България'},'FRA':{'name':'Франция'}}
class Decision(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name)
 def tearDown(self):self.tmp.cleanup()
 def test_match(self):
  self.assertEqual(d.LOOKUP[d.object_of({'actor':'La France','excerpt':'La France soutient un cessez-le-feu.'})],'ceasefire')
  self.assertEqual(d.LOOKUP[d.object_of({'object':'прекратяване на огъня'})],'ceasefire')
 def test_qualified(self):self.assertNotIn(d.object_of({'object':'ceasefire in Ukraine'}),d.LOOKUP);self.assertEqual(d.object_of({'object':'a ceasefire','truncated':True}),'')
 def doc(self,iso,obj,date,stance='support',suffix='1'):
  return dict(iso3=iso,url='https://example.org/'+iso+suffix,date=date,title='Statement',claims=[dict(object=obj,excerpt='Example statement',stance=stance)])
 def test_comparison(self):
  c.save(self.p/'position-doc-test.json',[self.doc('BGR','прекратяване на огъня','2026-11-01'),self.doc('FRA','un cessez-le-feu','2026-11-15','oppose')]);x=d.semantics(self.p,C,D);self.assertEqual(len(x['comparisons']),1);self.assertIn('Различна',x['comparisons'][0]['relation'])
 def test_dates(self):
  c.save(self.p/'position-doc-test.json',[self.doc('BGR','a ceasefire','2026-01-01'),self.doc('FRA','un cessez-le-feu','2026-11-15'),self.doc('FRA','un cessez-le-feu','2027-01-01',suffix='2')]);x=d.semantics(self.p,C,D);self.assertEqual(len(x['claims']),2);self.assertFalse(x['comparisons'])
 def test_calendar_current(self):
  r=dict(country='Bulgaria',title='Bulgaria · election',url='https://example.org',status='Upcoming',date='2026-12-01');c.save(self.p/'politics-elections.json',[r]);self.assertFalse(d.political(self.p,C,D)['events']);c.save(self.p/'decision/election-current.json',{'observed':'2026-11-20','rows':[r,r]});x=d.political(self.p,C,D)['events'];self.assertEqual(len(x),1);self.assertTrue(x[0]['stale']);self.assertEqual(x[0]['iso3'],'BGR')
 def test_forecast(self):
  r=dict(id='f',question='Test',resolution_rule='Official result by due date',issued='2026-01-01',due='2026-10-01',probability=.8,source='https://example.org',outcome=1,resolved='2026-11-01',outcome_source='https://example.org/result');x=d.evaluate([r,r],D);self.assertEqual(x['scored'],1);self.assertEqual(x['brier'],.04)
 def test_no_outcome_before_due(self):
  r=dict(id='f',question='Test',resolution_rule='Rule',issued='2026-01-01',due='2027-01-01',probability=.5,source='https://example.org',outcome=1,resolved='2026-11-01',outcome_source='https://example.org');self.assertEqual(d.evaluate([r],D)['scored'],0)
 def test_empty(self):self.assertFalse(d.build(self.p,C,D)['semantics']['comparisons'])
