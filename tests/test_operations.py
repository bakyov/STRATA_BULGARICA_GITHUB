import sys,unittest,tempfile,datetime as dt
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'engine'))
import operations as o, collect as c, decision
class Operations(unittest.TestCase):
 def setUp(self):self.countries={'BGR':{'iso2':'BG','name':'България'},'DEU':{'iso2':'DE','name':'Германия'}};self.day=dt.date(2026,11,30)
 def test_rotation(self):
  state={};self.assertEqual([o.next_mode(state) for _ in o.ROTATION],list(o.ROTATION));self.assertEqual(o.next_mode(state),o.ROTATION[0])
 def test_ipu(self):
  rows=o.ipu_rows({'data':[{'id':'BG-LC01-E20241027'},{'id':'BG-LC01-E20241027'},{'id':'XX-LC01-E20241027'}]},'elections',self.countries,self.day)
  self.assertEqual(len(rows),1);self.assertEqual(rows[0]['iso3'],'BGR');self.assertNotIn('date',rows[0]);self.assertNotIn('outcome',rows[0])
 def test_bad_ipu(self):
  with self.assertRaises(ValueError):o.ipu_rows({'data':[{'id':'garbage'}]},'elections',self.countries,self.day)
 def test_empty_ipu(self):self.assertEqual(o.ipu_rows({'data':[]},'countries',self.countries,self.day),[])
 def test_review(self):
  with tempfile.TemporaryDirectory() as t:
   data=Path(t);u='https://example.org/doc';h='a'*64;c.save(data/'position-doc-test.json',[{'url':u,'body_sha256':h}]);r={'url':u,'sha256':h,'date':'2026-01-01','dimension':'legal','verdict':'confirmed','reviewer':'Test','rationale':'test','evidence':[u]};self.assertEqual(len(o.review_items(data,[r,r,{**r,'sha256':'b'*64}],self.day)),1)
 def test_future_review(self):
  with tempfile.TemporaryDirectory() as t:self.assertEqual(o.review_items(Path(t),[{'date':'2027-01-01'}],self.day),[])
 def test_forecast(self):
  rows=[dict(id=str(i),family='test',probability=.8,outcome=1,issued=f'200{i}-01-01',due=f'200{i}-02-01',resolved=f'200{i}-03-01',source='https://example.org/a',outcome_source='https://example.org/b',question='q',resolution_rule='r') for i in range(10)]
  rows.append({**rows[0],'id':'later','issued':'2010-01-01','due':'2010-02-01','resolved':'2010-03-01'});self.assertEqual(o.forecast_audit(rows,self.day)[0]['n'],1);self.assertEqual(o.forecast_audit(rows[:-1],self.day),[])
 def test_no_data(self):
  with tempfile.TemporaryDirectory() as t:
   result=o.build(Path(t),self.countries,{},self.day);self.assertEqual(len(result['countries']),2);self.assertTrue(all(x['status']=='no_data' for x in result['readiness']))
 def test_concepts(self):
  self.assertEqual(decision.LOOKUP[decision.norm('die Menschenrechte')],'human_rights');self.assertNotIn(decision.norm('human rights in state X'),decision.LOOKUP)
 def test_media_date_stability(self):
  from unittest.mock import patch
  with tempfile.TemporaryDirectory() as t,patch.object(c,'DATA',Path(t)):
   c.merge('media-test',[{'id':'one','date':'2026-11-01','topic':'A'}]);c.merge('media-test',[{'id':'one','date':'2026-11-29','topic':'B'}]);r=c.load(Path(t)/'media-test.json',[])[0];self.assertEqual(r['date'],'2026-11-01');self.assertEqual(r['topic'],'A; B')
