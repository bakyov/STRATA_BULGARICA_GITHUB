import json, os, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'engine'))
import pro_ai
class TestProAI(unittest.TestCase):
 def sample(self):
  return {'briefs':[{'topic':'law','title':'Title','question':'Q','judgment':'J','gap':'G','alternatives':['A'],'watch':['W'],'options':['O'],'evidence':['source']} ]}
 def root(self,t):
  r=Path(t);(r/'site/data').mkdir(parents=True);(r/'site/data/command.json').write_text(json.dumps({'asof':'2026-11-30','pro':{'documents':[{'id':'source','url':'https://example.org'}]},'records':[]}));return r
 def test_unknown_evidence(self):
  x=self.sample();x['briefs'][0]['evidence']=['missing'];self.assertRaises(ValueError,pro_ai.validate,x,[{'id':'source'}])
 def test_no_key(self):
  with tempfile.TemporaryDirectory() as t,patch.dict(os.environ,{'OPENAI_API_KEY':''}):
   x=pro_ai.build(self.root(t));self.assertEqual(x['status'],'not_configured');self.assertEqual(x['briefs'],[])
 def test_mock_and_cache(self):
  with tempfile.TemporaryDirectory() as t,patch.dict(os.environ,{'OPENAI_API_KEY':'fake-key'}):
   r=self.root(t);x=pro_ai.build(r,lambda *a:self.sample());self.assertEqual(x['status'],'ready');self.assertEqual(len(x['briefs']),1)
   def never(*args):raise AssertionError('must use cache')
   self.assertEqual(pro_ai.build(r,never)['status'],'ready')
 def test_fail_closed(self):
  with tempfile.TemporaryDirectory() as t,patch.dict(os.environ,{'OPENAI_API_KEY':'fake-key'}):
   x=pro_ai.build(self.root(t),lambda *a:{'briefs':[{}]});self.assertEqual(x['status'],'error');self.assertFalse(x['briefs'])
