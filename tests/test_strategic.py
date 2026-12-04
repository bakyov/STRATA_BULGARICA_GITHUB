import sys,unittest,tempfile,datetime as dt
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'engine'))
import collect as c, strategic as s, advanced as adv, positions as pos
C={'BGR':{'name':'България'},'DEU':{'name':'Германия'},'GBR':{'name':'Обединено кралство'}}
ASOF=dt.date(2026,11,30)
URL='https://example.org/a'
def trade(iso='DEU',val=100,flow='X',year=2025,code=276):
 return dict(reporterCode=100,period=year,flowCode=flow,cmdCode='TOTAL',partner2Code=0,customsCode='C00',motCode=0,partnerISO=iso,partnerCode=code,primaryValue=val)
def doc(iso='BGR',stance='support',url=URL,date='2025-01-01'):
 return dict(id=url,iso3=iso,url=url,title='Statement',date=date,source='Example',body_sha256='test-only',legal_mentions=[{'id':'treaty','matches':['treaty']}],claims=[dict(object_key='a peace proposal',stance=stance,truncated=False,excerpt='example statement')])
class Strategic(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name)
 def tearDown(self):self.tmp.cleanup()
 def test_trade_validation(self):
  self.assertEqual(s.trade_rows({'data':[trade()]},2025,'X',C),{'DEU':100})
  for rows in ([trade(),trade()],[trade(year=2024)],[trade()]*500,[{**trade(),'motCode':1}]):
   with self.assertRaises(ValueError):s.trade_rows({'data':rows},2025,'X',C)
 def test_trade_missing(self):
  for y,v in [(2024,100),(2025,200)]:c.save(self.p/f'trade-{y}.json',[dict(iso3='DEU',exports=v,imports=None if y==2024 else 100,url=URL),dict(iso3='WLD',exports=1000,imports=1000,url=URL)])
  rows,_=s.vectors(self.p,C,ASOF);r=next(x for x in rows if x['iso3']=='DEU');self.assertEqual(r['trade']['latest']['share'],15);self.assertIsNone(r['trade']['delta_share_pp'])
 def test_trade_complete_batch(self):
  st={};year=dt.date.today().year-1
  def fake(url,args):
   return {'data':[trade('WLD',1000,args['flowCode'],year,0)] if args.get('partnerCode')==0 else [trade('DEU',100,args['flowCode'],year)]}
  with patch.object(c,'DATA',self.p),patch.object(c,'api',side_effect=fake):self.assertEqual(s.collect_trade(st,C),2)
  self.assertTrue((self.p/f'trade-{year}.json').exists());self.assertIn(str(year),st['trade']['checked'])
 def test_trade_failed_batch(self):
  st={}
  with patch.object(c,'DATA',self.p),patch.object(c,'api',side_effect=ValueError('network')):
   with self.assertRaises(ValueError):s.collect_trade(st,C)
  self.assertFalse(list(self.p.glob('trade-*')));self.assertNotIn('checked',st['trade']);self.assertTrue(st['trade']['attempted'])
 def test_positions_and_law(self):
  c.save(self.p/'position-doc-test.json',[doc(),doc('GBR','oppose','https://example.org/b'),doc('DEU','support','https://example.org/future','2027-01-01')]);r=s.position_axis(self.p,ASOF);self.assertEqual(r['GBR'][0]['relation'],'different');self.assertNotIn('DEU',r);l=s.legal_queue(self.p,ASOF);self.assertEqual(l['total'],2);self.assertIn('без правна квалификация',l['items'][0]['status'])
 def test_ambiguous_stance(self):
  c.save(self.p/'position-doc-test.json',[doc(),doc('BGR','oppose','https://example.org/c'),doc('GBR','oppose','https://example.org/b')]);self.assertEqual(dict(s.position_axis(self.p,ASOF)),{})
 def test_media_comparison(self):
  rows=[dict(url=f'https://example.org/{i}',title='Threat' if i>=20 else 'Other',date='2026-11-20' if i>=20 else '2026-10-20') for i in range(40)];c.save(self.p/'media-test.json',rows+[rows[0],dict(url='https://example.org/future',title='Threat',date='2027-01-01')]);m=s.media_frames(self.p,ASOF);self.assertEqual(m['total'],40);self.assertEqual(m['comparisons'][0]['delta_pp'],100);self.assertEqual(len(s.scenarios([],m,{})),1)
 def test_forecast_validation(self):
  rows=[dict(iso3='DEU',year=y,n=100,matched=40 if y%2 else 60) for y in range(2001,2026)];a=dict(first_date='2000-01-01',last_date='2026-09-01',rows=rows);f=s.forecast(a,C,ASOF)[0];self.assertEqual(f['target_year'],2026);self.assertLess(f['mae_pp'],f['baseline_mae_pp']);self.assertIsNotNone(f['estimate']);self.assertIsNone(s.forecast(a,C,dt.date(2027,1,1))[0]['estimate']);a['rows']=rows[-5:];self.assertEqual(s.forecast(a,C,ASOF),[])
 def test_forecast_suppressed(self):
  a=dict(first_date='2000-01-01',last_date='2026-09-01',rows=[dict(iso3='DEU',year=y,n=100,matched=y-1980) for y in range(2001,2026)]);self.assertIsNone(s.forecast(a,C,ASOF)[0]['estimate'])
 def test_explicit_citations(self):
  refs=pos.explicit_references('Article 51 of the UN Charter; S/RES/2803 (2025); чл. 26 от Виенската конвенция за правото на договорите. Article 2 of another text.')
  self.assertEqual({x['type'] for x in refs},{'charter_article','vclt_article','un_resolution_symbol'});self.assertEqual(len(refs),3)
 def test_empty_and_rebuild(self):
  r=s.build(self.p,C,ASOF);self.assertEqual(len(r['vectors']),2);self.assertEqual(r['coverage'],dict(votes=0,trade=0,positions=0,forecast=0));self.assertEqual(r['scenarios'],[])
  with patch.object(c,'DATA',self.p):adv.coverage(C)
  self.assertTrue((self.p/'coverage.json').exists())
if __name__=='__main__':unittest.main()
