import sys,unittest,tempfile,datetime as dt
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'engine'))
import intelligence as i,collect as c
C={'BGR':{'name':'България'},'DEU':{'name':'Германия'},'FRA':{'name':'Франция'}}
class Intelligence(unittest.TestCase):
 def data(self):
  return {'first_date':'2019-01-01','last_date':'2026-09-17','source':'https://example.org','rows':[{'iso3':'DEU','year':y,'matched':10 if y<2023 else 18,'n':20} for y in range(2020,2027)]+[{'iso3':'FRA','year':2025,'matched':1,'n':1}]}
 def test_periods(self):
  r,p=i.compare_votes(self.data(),C);self.assertEqual(p,[[2020,2022],[2023,2025]]);self.assertEqual(r[0]['delta'],40);self.assertEqual(r[0]['direction'],'increase');self.assertEqual(r[0]['recent']['n'],60);self.assertIsNone(r[1]['delta'])
 def test_short_span(self):
  d=self.data();d['first_date']='2020-06-01';self.assertEqual(i.compare_votes(d,C)[0],[])
 def test_small_sample(self):
  d=self.data();d['rows']=[{**r,'matched':1,'n':2} for r in d['rows']];self.assertTrue(all(r['delta'] is None for r in i.compare_votes(d,C)[0]))
 def test_wilson(self):
  self.assertIsNone(i.wilson(0,0));self.assertEqual(i.wilson(20,20)[1],100);self.assertEqual(i.wilson(0,20)[0],0)
 def test_topics(self):
  self.assertIn('security',i.topics_for('България и НАТО'));self.assertEqual(i.topics_for('Miscellaneous'),[])
 def test_scan(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);row=dict(id='1',title='Bulgaria and NATO',url='https://example.org/a',date='2026-11-20',source='Example',country='България');c.save(p/'feed-one.json',[row,{**row,'id':'2'},{**row,'id':'3','url':'https://example.org/b','date':'2026-12-01'}]);c.save(p/'media-one.json',[{**row,'id':'4','country':'France'}]);r=i.scan(p,dt.date(2026,11,30));self.assertEqual(r['total'],2);self.assertEqual(r['counts']['security']['media'],1);self.assertEqual(r['counts']['security']['official_index'],1)
 def test_snapshots(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);r=dict(iso3='DEU',note='office',url='https://example.org/a',title='A');i.snapshot_leaders([r],p);i.snapshot_leaders([r],p);self.assertEqual(len(c.load(p/'leadership-history.json',[])),1);i.snapshot_leaders([{**r,'url':'https://example.org/b','title':'B'}],p);self.assertEqual(len(i.political_changes(p)),1);i.snapshot_leaders([{**r,'iso3':'FRA'}],p);self.assertEqual(len(i.political_changes(p)),1)
 def test_empty_build(self):
  with tempfile.TemporaryDirectory() as d:
   r=i.build(Path(d),C,{'tasks':{}},dt.date(2026,11,30));self.assertEqual(r['alerts'],[]);self.assertEqual(r['signals']['total'],0);self.assertIsNone(r['vote_last'])
if __name__=='__main__':unittest.main()
