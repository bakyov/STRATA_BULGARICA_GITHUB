import sys,unittest,tempfile,shutil,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'engine'))
import preflight as p
class Preflight(unittest.TestCase):
 def test_valid(self):
  self.assertEqual(p.inspect(p.ROOT)['errors'],[])
 def test_empty_required(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d)
   for name in p.REQUIRED:
    f=root/'site/data'/name;f.parent.mkdir(parents=True,exist_ok=True);f.write_text('{}')
   self.assertTrue(p.inspect(root)['errors'])
 def test_missing_and_invalid(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);f=root/'site/data/bad.json';f.parent.mkdir(parents=True,exist_ok=True);f.write_text('{"bad":NaN}')
   self.assertTrue(len(p.inspect(root)['errors'])>=len(p.REQUIRED)+1)
 def test_mismatch(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);shutil.copytree(p.ROOT/'site/data',root/'site/data');f=root/'site/data/command.json';v=json.loads(f.read_text());v['bulk_corpus']['metadata_count']+=1;f.write_text(json.dumps(v));self.assertIn('snapshot mismatch bulk_corpus',p.inspect(root)['errors'])
