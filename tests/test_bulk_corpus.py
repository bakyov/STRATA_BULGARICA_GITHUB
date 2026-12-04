import json,sys,unittest,tempfile,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'engine'))
import bulk_corpus as b
class BulkCorpusTests(unittest.TestCase):
 def test_seed(self):
  x=json.loads((b.ROOT/'engine/bulk_seed.json').read_text());rows=x['records'];self.assertEqual(len(rows),1000);self.assertEqual(len({d['symbol'] for d in rows}),1000)
  for d in rows:
   if d['level']=='metadata':self.assertTrue(d['title'] and b.date_iso(d['date']))
   else:self.assertIsNone(d['title']);self.assertIsNone(d['date'])
 def test_csv(self):
  self.assertEqual(b.ga_csv('resolution_symbol,title,adoption_date\nA/RES/80/1,Example,2025-09-10\n'),{'A/RES/80/1':('Example','2025-09-10')})
  with self.assertRaises(ValueError):b.ga_csv('not,valid\na,b')
 def test_tables(self):
  self.assertEqual(b.table_metadata('<table><tr><td>79/3</td><td>Example</td><td>adopted on 10 October 2024</td></tr></table>','UN'),{'A/RES/79/3':('Example','2024-10-10')})
  with self.assertRaises(ValueError):b.table_metadata('<html>error</html>','COE')
 def test_merge_and_failure(self):
  with tempfile.TemporaryDirectory() as t:
   r=Path(t);(r/'engine').mkdir();(r/'site/data').mkdir(parents=True);shutil.copy(b.ROOT/'engine/bulk_seed.json',r/'engine/bulk_seed.json');(r/'site/data/command.json').write_text('{}');x=b.build(r);q=next(d['symbol'] for d in x['records'] if d['level']=='reference' and d['symbol'].startswith('A/RES/80/'))
   def fetch(u):
    if u==b.UN_DATA:return f'resolution_symbol,title,adoption_date\n{q},Example,2025-09-10\n'
    raise OSError('offline')
   y=b.build(r,True,fetch);self.assertEqual(y['metadata_count'],x['metadata_count']+1);self.assertTrue(y['errors']);z=b.build(r);self.assertEqual(y['metadata_count'],z['metadata_count'])
