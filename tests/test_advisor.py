import sys,unittest,tempfile,datetime as dt
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'engine'))
import collect as c,advisor as a
C={'BGR':{'name':'България'},'DEU':{'name':'Германия'}};D=dt.date(2026,11,30)
def row(title='Germany trade',url='https://example.org/a',**kw):return dict({'title':title,'url':url,'date':'2026-11-20','country':'','source':'Example'},**kw)
class Advisor(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name)
 def tearDown(self):self.tmp.cleanup()
 def build(self):return a.build(self.p,C,D)
 def get(self,iso):return c.load(self.p/'advisor'/f'{iso}.json',{})
 def test_empty(self):self.assertEqual(self.build()['records_total'],0);self.assertTrue(self.get('DEU')['gaps'])
 def test_attribution(self):
  c.save(self.p/'feed-test.json',[row(country='България')]);self.build();r=self.get('DEU')['records'][0];self.assertEqual(r['metadata'],['BGR']);self.assertEqual(r['mentions'],['DEU'])
 def test_invalid_future(self):
  c.save(self.p/'media-test.json',[row(url='javascript:alert(1)'),row(url='https://example.org/future',date='2026-12-01'),row(title='Germanyology')]);self.assertEqual(self.build()['records_total'],1);self.assertEqual(self.get('DEU')['records'],[])
 def test_duplicates(self):
  c.save(self.p/'feed-a.json',[row()]);c.save(self.p/'feed-b.json',[row(date='2026-11-21')]);c.save(self.p/'media-x.json',[row()]);self.assertEqual(self.build()['records_total'],2);self.assertEqual(next(r for r in self.get('DEU')['records'] if r['channel']=='official')['date'],'2026-11-21')
 def test_limit(self):
  c.save(self.p/'legacy.json',[row('Germany A'),row('Germany B')]);c.save(self.p/'crossref-2026.json',[row('Germany law',url=f'https://doi.org/10.1/{i}') for i in range(260)]);self.build();r=self.get('DEU');self.assertEqual(len(r['records']),240);self.assertEqual(r['truncated'],22);self.assertEqual(sum(q['channel']=='legacy' for q in r['records']),2)
 def test_legal(self):
  c.save(self.p/'position-doc-test.json',[row(iso3='DEU',claims=[{'excerpt':'candidate'},{'excerpt':'truncated','truncated':True}])]);c.save(self.p/'strategic.json',{'legal':{'items':[{'source':'https://example.org/a'}]}});self.build();r=self.get('DEU');self.assertEqual(len(r['legal']),1);self.assertEqual(r['records'][0]['claims'],['candidate'])
 def test_rebuild(self):
  c.save(self.p/'feed-test.json',[row()]);self.build();r=self.get('DEU');self.build();self.assertEqual(r,self.get('DEU'))
