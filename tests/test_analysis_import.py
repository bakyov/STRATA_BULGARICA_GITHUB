import json, sqlite3, sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'vps'))
import knowledge

class AnalysisImportTests(unittest.TestCase):
 def setUp(self):
  self.c=sqlite3.connect(':memory:')
  self.c.executescript('CREATE TABLE items(id TEXT PRIMARY KEY, source TEXT, entity TEXT, category TEXT, url TEXT, title TEXT, published TEXT, seen TEXT, kind TEXT); CREATE TABLE jobs(id TEXT PRIMARY KEY, entity TEXT, question TEXT, created TEXT, status TEXT, result TEXT, completed TEXT);')
  knowledge.schema(self.c)
  self.reg={'entities':{'BGR':{},'EUR':{}},'categories':{'law':'Law'}}
  self.doc={'type':'document','entity':'BGR','category':'law','url':'https://example.org/law','title':'Example'}
  self.ident=knowledge.key('BGR','law',self.doc['url'])
  self.analysis={'type':'analysis','entity':'BGR','question':'Scoped question','analysis':'Evidence-based synthesis','evidence_ids':[self.ident]}
 def ingest(self,*records):
  return knowledge.ingest(self.c,self.reg,{'schema':'strata.knowledge/1','records':list(records)})
 def test_idempotent(self):
  self.ingest(self.doc,self.analysis);self.ingest(self.doc,self.analysis)
  self.assertEqual(self.c.execute('select count(*) from jobs').fetchone()[0],1)
  row=self.c.execute('select status,result from jobs').fetchone()
  self.assertEqual(row[0],'completed')
  self.assertEqual(json.loads(row[1])['status'],'imported_unreviewed')
  self.assertEqual(json.loads(row[1])['sources'][0]['url'],self.doc['url'])
 def test_wrong_entity_and_atomic_rollback(self):
  with self.assertRaises(ValueError):self.ingest(self.doc,dict(self.analysis,entity='EUR'))
  self.assertEqual(self.c.execute('select count(*) from items').fetchone()[0],0)
 def test_immutable_result(self):
  self.ingest(self.doc,self.analysis)
  with self.assertRaises(ValueError):self.ingest(dict(self.analysis,analysis='Changed'))
 def test_pending_question_completion(self):
  self.c.execute("insert into jobs(id,entity,question,created,status) values('abc','BGR','Scoped question','2026-01-01','pending')")
  self.c.commit()
  self.ingest(self.doc,dict(self.analysis,job_id='abc'))
  self.assertEqual(self.c.execute("select status from jobs where id='abc'").fetchone()[0],'completed')
 def test_wrong_question_rejected(self):
  self.c.execute("insert into jobs(id,entity,question,created,status) values('abc','BGR','Different question','2026-01-01','pending')")
  self.c.commit()
  with self.assertRaises(ValueError):self.ingest(self.doc,dict(self.analysis,job_id='abc'))
  self.assertEqual(self.c.execute("select status from jobs where id='abc'").fetchone()[0],'pending')
