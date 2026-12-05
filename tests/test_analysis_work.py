import json,sqlite3,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'vps'))
import analysis_work as q

class DurableWorkTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(':memory:')
        self.addCleanup(self.c.close)
        self.c.executescript('CREATE TABLE items(id,entity,category,url,title,published,kind); CREATE TABLE jobs(id,entity,result,status,completed); CREATE TABLE evidence_notes(entity,evidence_id,locator);')
        self.reg={'entities':{'BGR':{'tier':'A'},'USA':{'tier':'B'}}}
        self.c.executemany('INSERT INTO items VALUES(?,?,?,?,?,?,?)',[(str(i),'BGR' if i==0 else 'USA','law','https://example.org/'+str(i),'Document '+str(i),'2020-01-01','link') for i in range(120)])
        self.c.commit()
    def test_backlog_idempotence_and_priority(self):
        self.assertEqual(q.sync(self.c,self.reg,0),120)
        self.assertEqual(q.sync(self.c,self.reg,1),0)
        a=q.claim(self.c,20,10,2);b=q.claim(self.c,20,10,3)
        self.assertEqual(len(a),20);self.assertEqual(a[0]['entity'],'BGR')
        self.assertFalse({x['id'] for x in a}&{x['id'] for x in b})
        self.assertEqual(q.stats(self.c),{'leased':40,'pending':80})
    def test_checkpoint_and_retry_quarantine(self):
        q.sync(self.c,self.reg,0)
        a=q.claim(self.c,1,10,1)[0];i=a['id'];t=a['lease_token']
        q.checkpoint(self.c,i,t,{'stage':1},2)
        with self.assertRaises(ValueError):q.checkpoint(self.c,i,'wrong',{},2)
        self.assertEqual(q.fail(self.c,i,t,'network',3),'pending')
        # Other work is still available; isolate target for retry tests.
        self.c.execute("UPDATE analysis_work SET available=99999 WHERE id!=?",(i,));self.c.commit()
        a=q.claim(self.c,1,10,200)[0]
        self.assertEqual(json.loads(a['checkpoint']),{'stage':1})
        self.assertEqual(q.fail(self.c,i,a['lease_token'],'network',201),'pending')
        a=q.claim(self.c,1,10,500)[0]
        self.assertEqual(q.fail(self.c,i,a['lease_token'],'network',501),'quarantined')
        self.assertEqual(q.claim(self.c,1,10,600),[])
    def test_expired_token_cannot_write(self):
        q.sync(self.c,self.reg,0)
        a=q.claim(self.c,1,10,1)[0]
        with self.assertRaises(ValueError):q.checkpoint(self.c,a['id'],a['lease_token'],{},12)
        q.claim(self.c,1,10,12)
        self.assertEqual(self.c.execute('SELECT status FROM analysis_work WHERE id=?',(a['id'],)).fetchone()[0],'pending')
    def test_reconcile_requires_anchored_note_and_completed_result(self):
        q.sync(self.c,self.reg,0)
        self.c.execute("INSERT INTO jobs VALUES('analysis','BGR',?,'completed','2026-12-05')",(json.dumps({'analysis':'Text','evidence_ids':['0'],'status':'imported_unreviewed'}),));self.c.commit()
        self.assertEqual(q.reconcile(self.c,1),0)
        self.c.execute("INSERT INTO evidence_notes VALUES('BGR','0','Article 1')");self.c.commit()
        self.assertEqual(q.reconcile(self.c,2),1)
        self.assertEqual(q.reconcile(self.c,3),0)
        self.assertEqual(q.stats(self.c),{'linked':1,'pending':119})
    def test_new_metadata_keeps_prior_version(self):
        q.sync(self.c,self.reg,0)
        self.c.execute("UPDATE items SET title='Revised' WHERE id='0'");self.c.commit()
        self.assertEqual(q.sync(self.c,self.reg,1),1)
        self.assertEqual(q.stats(self.c),{'pending':120,'superseded':1})

    def test_old_analysis_not_attached_to_changed_metadata(self):
        q.sync(self.c,self.reg,0)
        self.c.execute("INSERT INTO jobs VALUES('analysis','BGR',?,'completed','2026-12-05')",(json.dumps({'analysis':'Text','evidence_ids':['0'],'status':'imported_unreviewed'}),))
        self.c.execute("INSERT INTO evidence_notes VALUES('BGR','0','Article 1')");self.c.commit()
        self.assertEqual(q.reconcile(self.c,1),1)
        self.c.execute("UPDATE items SET title='Revised' WHERE id='0'");self.c.commit()
        self.assertEqual(q.sync(self.c,self.reg,2),1)
        self.assertEqual(q.reconcile(self.c,3),0)
        self.assertEqual(self.c.execute("SELECT status FROM analysis_work WHERE evidence_id='0' AND is_current=1").fetchone()[0],'pending')
        self.assertEqual(self.c.execute("SELECT status FROM analysis_work WHERE evidence_id='0' AND is_current=0").fetchone()[0],'linked')
    def test_obsolete_lease_cannot_be_checkpointed_or_claimed(self):
        q.sync(self.c,self.reg,0)
        a=q.claim(self.c,1,10,1)[0]
        self.c.execute("UPDATE items SET title='Revised' WHERE id='0'");self.c.commit()
        q.sync(self.c,self.reg,2)
        with self.assertRaises(ValueError):q.checkpoint(self.c,a['id'],a['lease_token'],{},3)
        new=q.claim(self.c,1,10,12)[0]
        self.assertEqual(new['entity'],'BGR')
        self.assertNotEqual(new['id'],a['id'])
        self.assertEqual(self.c.execute('SELECT status FROM analysis_work WHERE id=?',(a['id'],)).fetchone()[0],'superseded')
    def test_completion_requires_explicit_hash(self):
        q.sync(self.c,self.reg,0)
        a=q.claim(self.c,1,10,1)[0]
        result={'analysis':'Text','evidence_ids':['0'],'status':'imported_unreviewed'}
        self.c.execute("INSERT INTO jobs VALUES('analysis','BGR',?,'completed','2026-12-05')",(json.dumps(result),))
        self.c.execute("INSERT INTO evidence_notes VALUES('BGR','0','Article 1')");self.c.commit()
        with self.assertRaises(ValueError):q.complete(self.c,a['id'],a['lease_token'],'analysis',2)
        result['evidence_hashes']={'0':a['evidence_hash']}
        self.c.execute("UPDATE jobs SET result=? WHERE id='analysis'",(json.dumps(result),));self.c.commit()
        q.complete(self.c,a['id'],a['lease_token'],'analysis',3)
        self.assertEqual(q.stats(self.c),{'linked':1,'pending':119})
