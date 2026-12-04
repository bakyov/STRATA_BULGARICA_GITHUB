import json, os, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'engine'))
import ai_analysis as m
class AITest(unittest.TestCase):
 def setUp(self):
  self.rows=[{'id':'r','title':'Example','date':'2026-01-01','url':'https://example.org','countries':['BGR']}]
  self.snap={'asof':'2026-02-01','records':self.rows}
  self.result={'assessments':[dict(title='t',finding='f',impact='i',uncertainty='u',watch='w',options=['a'],evidence_ids=['r'])]}
 def test_valid(self):self.assertEqual(m.validate(self.result,m.evidence(self.snap)),self.result)
 def test_unknown_reference(self):
  self.result['assessments'][0]['evidence_ids']=['unknown']
  with self.assertRaises(ValueError):m.validate(self.result,m.evidence(self.snap))
 def test_no_secret_and_cache(self):
  with tempfile.TemporaryDirectory() as t,patch.dict(os.environ,{'OPENAI_API_KEY':''}):
   p=Path(t)/'site/data';p.mkdir(parents=True);(p/'command.json').write_text(json.dumps(self.snap));self.assertEqual(m.build(Path(t))['status'],'not_configured')
 def test_request_and_cache(self):
  with tempfile.TemporaryDirectory() as t,patch.dict(os.environ,{'OPENAI_API_KEY':'fake','OBSERVA_AI_MODEL':'test'}):
   p=Path(t)/'site/data';p.mkdir(parents=True);(p/'command.json').write_text(json.dumps(self.snap));self.assertEqual(m.build(Path(t),lambda *a:self.result)['status'],'ready');self.assertEqual(m.build(Path(t),lambda *a: self.fail('unexpected API call'))['origin'],'api')
 def test_error_no_invented_analysis(self):
  with tempfile.TemporaryDirectory() as t,patch.dict(os.environ,{'OPENAI_API_KEY':'fake'}):
   p=Path(t)/'site/data';p.mkdir(parents=True);(p/'command.json').write_text(json.dumps(self.snap));self.assertEqual(m.build(Path(t),lambda *a:{})['status'],'error');self.assertEqual(json.loads((p/'command.json').read_text())['ai']['assessments'],[])
