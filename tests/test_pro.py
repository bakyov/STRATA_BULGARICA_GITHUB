import json, tempfile, unittest, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'engine'))
import pro
class TestPro(unittest.TestCase):
 def setup_root(self, t, records):
  root=Path(t);(root/'engine').mkdir();(root/'site/data').mkdir(parents=True)
  (root/'engine/pro_sources.json').write_text(json.dumps({'reviewed':'2026-12-03','documents':[{'id':'one'}],'briefs':[{'evidence':['one']}]}))
  (root/'site/data/command.json').write_text(json.dumps({'asof':'2026-11-30','countries':[{'iso3':'BGR'}],'topics':{'law':'Law'},'records':records}))
  return root
 def test_dedup_and_period(self):
  with tempfile.TemporaryDirectory() as t:
   rows=[dict(id=str(i),url=u,date=d,countries=['BGR'],topics=['law']) for i,(u,d) in enumerate([('a','2026-11-30'),('a','2026-11-29'),('b','2026-09-01'),('c','2026-12-01'),('d','2026-01-01')])]
   r=pro.build(self.setup_root(t,rows)); s=r['signals'][0];self.assertEqual((s['recent'],s['previous'],s['delta']),(1,1,0));self.assertEqual(len(s['evidence_ids']),2)
 def test_no_data(self):
  with tempfile.TemporaryDirectory() as t:self.assertEqual(pro.build(self.setup_root(t,[]))['signals'],[])
 def test_bad_evidence(self):
  with tempfile.TemporaryDirectory() as t:
   root=self.setup_root(t,[]);p=root/'engine/pro_sources.json';x=json.loads(p.read_text());x['briefs'][0]['evidence']=['missing'];p.write_text(json.dumps(x));self.assertRaises(ValueError,pro.build,root)
 def test_snapshot_preserved(self):
  with tempfile.TemporaryDirectory() as t:
   root=self.setup_root(t,[]);pro.build(root);x=json.loads((root/'site/data/command.json').read_text());self.assertEqual(x['asof'],'2026-11-30');self.assertIn('pro',x)
