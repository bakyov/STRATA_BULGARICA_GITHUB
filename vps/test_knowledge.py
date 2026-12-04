import unittest,tempfile,sys,json,datetime as dt
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).parent));import strata as s,knowledge as k,datasets
class Test(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.p=patch.object(s,'DATA',Path(self.tmp.name));self.p.start();self.c=s.db();self.r=s.seed(self.c);self.i=self.c.execute("SELECT id FROM items WHERE entity='BGR' LIMIT 1").fetchone()[0]
 def tearDown(self):self.c.close();self.p.stop();self.tmp.cleanup()
 def claim(self):return {'type':'claim','entity':'BGR','kind':'strategy','evidence_id':self.i,'proposition':'Fixture only','locator':'page 1'}
 def test_claim_and_review(self):
  x=self.claim();k.ingest(self.c,self.r,{'schema':'strata.knowledge/1','records':[x,x]});r=self.c.execute("SELECT * FROM evidence_notes WHERE proposition='Fixture only'").fetchall();self.assertEqual(len(r),1);self.assertEqual(r[0]['review'],'unreviewed');k.review(self.c,r[0]['id']);self.assertEqual(self.c.execute("SELECT review FROM evidence_notes WHERE proposition='Fixture only'").fetchone()[0],'human_reviewed')
 def test_atomic(self):
  with self.assertRaises(ValueError):k.ingest(self.c,self.r,{'schema':'strata.knowledge/1','records':[self.claim(),dict(self.claim(),evidence_id='wrong')]})
  self.assertEqual(self.c.execute("SELECT count(*) FROM evidence_notes WHERE proposition='Fixture only'").fetchone()[0],0)
 def test_alignment(self):
  v=lambda e,r,x:{'type':'vote','entity':e,'resolution':r,'day':'2025-01-01','vote':x,'source':'https://example.org/votes'}
  k.ingest(self.c,self.r,{'schema':'strata.knowledge/1','records':[v('BGR','1','yes'),v('TUR','1','no'),v('BGR','2','abstain'),v('TUR','2','abstain'),v('BGR','3','yes'),v('TUR','3','absent')]});self.assertEqual(k.alignment(self.c,'TUR')[0]['agreement'],.5);self.assertEqual(k.alignment(self.c,'TUR')[0]['n'],2)
 def test_forecast(self):
  f={'entity':'BGR','question':'Fixture only','deadline':(dt.date.today()+dt.timedelta(days=30)).isoformat(),'criteria':'binary fixture','probability':.8,'evidence_ids':[self.i]};i=k.add_forecast(self.c,self.r,f);k.resolve(self.c,i,1,'https://example.org/result');self.assertAlmostEqual(k.snapshot(self.c,self.r)['entities']['BGR']['brier']['mean'],.04)
  with self.assertRaises(ValueError):k.resolve(self.c,i,0,'https://example.org/result')
 def test_adapter(self):
  payload={'message':{'items':[{'title':['Fixture only'],'DOI':'10.1234/fixture','URL':'https://doi.org/10.1234/fixture','published':{'date-parts':[[2024,1]]}}]}};datasets.run(self.c,self.r,lambda *a:(json.dumps(payload).encode(),),lambda u:None);self.assertEqual(self.c.execute('SELECT count(*) FROM bibliography').fetchone()[0],1)
 def test_document_and_claim(self):
  u='https://example.org/a';d={'type':'document','entity':'BGR','category':'law','url':u,'title':'Fixture document','published':'2025-01-01'};x=self.claim();x.pop('evidence_id');x.update(evidence_url=u,evidence_category='law');k.ingest(self.c,self.r,{'schema':'strata.knowledge/1','records':[d,x]});self.assertEqual(self.c.execute('SELECT kind FROM items WHERE url=?',(u,)).fetchone()[0],'analyst_imported_metadata');self.assertEqual(self.c.execute("SELECT count(*) FROM evidence_notes WHERE proposition='Fixture only'").fetchone()[0],1)
 def test_no_invented_scores(self):self.assertIsNone(k.snapshot(self.c,self.r)['entities']['BGR']['brier']['mean'])
if __name__=='__main__':unittest.main()
