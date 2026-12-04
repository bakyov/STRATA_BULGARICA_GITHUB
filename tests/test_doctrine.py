import sys,unittest,json,tempfile,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'engine'))
import doctrine
class DoctrineTests(unittest.TestCase):
 def test_boundary(self):
  ms=[['2024-01-01','2024-04-09','A','x'],['2024-04-09',None,'B','y']]
  self.assertEqual(doctrine.mandate(ms,'2024-04-08'),'A');self.assertEqual(doctrine.mandate(ms,'2024-04-09'),'B');self.assertIsNone(doctrine.mandate(ms,'2023-12-31'));self.assertIsNone(doctrine.mandate(ms,'2024'))
 def test_built(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);(root/'engine').mkdir();(root/'site/data').mkdir(parents=True)
   for f in ['engine/doctrine_sources.json','site/data/command.json']:shutil.copy(doctrine.ROOT/f,root/f)
   d=doctrine.build(root);self.assertEqual(len(d['profiles']),7);self.assertIn('CHN',d['profiles']);self.assertIn('GEO',d['profiles'])
   bg=d['profiles']['BGR'];draft=next(o for o in bg['observations'] if o['doc']=='bg-draft');self.assertIn('Денков',draft['government']);self.assertEqual(draft['kind'],'draft')
   swe=d['profiles']['SWE']['checks'];self.assertFalse(swe[0]['government_change']);self.assertTrue(swe[1]['government_change']);self.assertEqual(swe[0]['kind'],'shift')
   self.assertTrue(all(c['days']>0 for p in d['profiles'].values() for c in p['checks']))
 def test_missing_and_overlap(self):
  self.assertIsNone(doctrine.mandate([], '2024-01-01'));self.assertIsNone(doctrine.mandate([['2023-01-01',None,'A','x'],['2024-01-01',None,'B','y']],'2024-01-01'))
if __name__=='__main__':unittest.main()
