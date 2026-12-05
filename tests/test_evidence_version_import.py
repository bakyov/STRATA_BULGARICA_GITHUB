import json, sqlite3, sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'vps'))
import knowledge, analysis_work

class EvidenceVersionImportTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(':memory:')
        self.addCleanup(self.c.close)
        self.c.executescript('CREATE TABLE items(id PRIMARY KEY,source,entity,category,url,title,published,seen,kind); CREATE TABLE jobs(id PRIMARY KEY,entity,question,created,status,result,completed);')
        knowledge.schema(self.c)
        self.reg={'entities':{'BGR':{}},'categories':{'law':'Law'}}
        self.c.execute("INSERT INTO items VALUES('a','s','BGR','law','https://example.org/a','Title',NULL,'today','link')")
        self.c.execute("INSERT INTO evidence_notes VALUES('n','BGR','assessment','a','fact',NULL,'BGR','status','Article 1','relevance','unreviewed','today')")
        self.c.commit()
        analysis_work.sync(self.c,self.reg,0)
        self.hash=self.c.execute('SELECT evidence_hash FROM analysis_work').fetchone()[0]
    def ingest(self,**kwargs):
        record={'type':'analysis','entity':'BGR','question':'Q','analysis':'Text','evidence_ids':['a']}
        record.update(kwargs)
        return knowledge.ingest(self.c,self.reg,{'schema':'strata.knowledge/1','records':[record]})
    def test_explicit_hash_roundtrip_and_idempotence(self):
        self.ingest(evidence_hashes={'a':self.hash})
        self.ingest(evidence_hashes={'a':self.hash})
        result=json.loads(self.c.execute('SELECT result FROM jobs').fetchone()[0])
        self.assertEqual(result['evidence_hashes'],{'a':self.hash})
        self.assertEqual(analysis_work.reconcile(self.c,1),1)
    def test_invalid_hashes_rejected(self):
        for hashes in ({},{'a':'wrong'},{'a':self.hash,'b':self.hash},None,[]):
            with self.assertRaises(ValueError): self.ingest(evidence_hashes=hashes)
        self.assertEqual(self.c.execute('SELECT count(*) FROM jobs').fetchone()[0],0)
    def test_legacy_replay_unchanged(self):
        self.ingest()
        self.ingest()
        self.assertNotIn('evidence_hashes',json.loads(self.c.execute('SELECT result FROM jobs').fetchone()[0]))
    def test_stale_explicit_hash_cannot_link_first_version(self):
        self.ingest(evidence_hashes={'a':self.hash})
        result=json.loads(self.c.execute('SELECT result FROM jobs').fetchone()[0])
        result['evidence_hashes']['a']='wrong'
        self.c.execute('UPDATE jobs SET result=?',(json.dumps(result),))
        self.c.commit()
        self.assertEqual(analysis_work.reconcile(self.c,1),0)
    def test_explicit_import_can_complete_lease(self):
        work=analysis_work.claim(self.c,1,100,1)[0]
        self.ingest(evidence_hashes={'a':self.hash})
        ident=self.c.execute('SELECT id FROM jobs').fetchone()[0]
        analysis_work.complete(self.c,work['id'],work['lease_token'],ident,2)
        self.assertEqual(analysis_work.stats(self.c),{'linked':1})
