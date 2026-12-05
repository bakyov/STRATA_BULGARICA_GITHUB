import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'vps'))
import knowledge
import update_queue

class UpdateQueueTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.c=sqlite3.connect(':memory:')
        self.addCleanup(self.c.close)
        self.c.executescript("CREATE TABLE items(id TEXT PRIMARY KEY, source TEXT, entity TEXT, category TEXT, url TEXT, title TEXT, published TEXT, seen TEXT, kind TEXT); CREATE TABLE jobs(id TEXT PRIMARY KEY, entity TEXT, question TEXT, created TEXT, status TEXT, result TEXT, completed TEXT);")
        knowledge.schema(self.c)
        self.reg={'entities':{'BGR':{}},'categories':{'law':'Law'}}
    def write(self,name,*records):
        p=self.root/name
        p.write_text(json.dumps({'schema':'strata.knowledge/1','records':records}),encoding='utf-8')
        return p
    def doc(self,slug):
        return {'type':'document','entity':'BGR','category':'law','url':'https://example.org/'+slug,'title':slug}
    def apply(self,*paths):
        return update_queue.apply_updates(self.c,self.reg,paths,knowledge.ingest,lambda:'2026-12-05T00:00:00Z')
    def count(self):
        return self.c.execute('SELECT count(*) FROM items').fetchone()[0]
    def test_isolation_and_atomic_rollback(self):
        bad=self.write('a.json',self.doc('partial'),{'type':'invalid','entity':'BGR'})
        good=self.write('b.json',self.doc('good'))
        self.assertEqual(self.apply(bad,good),{'a.json':'failed','b.json':'applied'})
        self.assertEqual(self.count(),1)
        self.assertEqual(self.c.execute('SELECT title FROM items').fetchone()[0],'good')
    def test_retry_limit_and_corrected_content(self):
        bad=self.root/'a.json';bad.write_text('{')
        for expected in ('failed','failed','quarantined','quarantined'):
            self.assertEqual(self.apply(bad)['a.json'],expected)
        self.assertEqual(self.c.execute('SELECT attempts FROM knowledge_update_checkpoints').fetchone()[0],3)
        self.write('a.json',self.doc('corrected'))
        self.assertEqual(self.apply(bad)['a.json'],'applied')
        self.assertEqual(self.count(),1)
    def test_hash_replay_and_renamed_duplicate(self):
        a=self.write('a.json',self.doc('one'))
        self.assertEqual(self.apply(a)['a.json'],'applied')
        b=self.root/'b.json';b.write_bytes(a.read_bytes())
        self.assertEqual(self.apply(a,b),{'a.json':'applied','b.json':'duplicate'})
        self.assertEqual(self.count(),1)
        self.assertEqual(self.c.execute("SELECT attempts FROM knowledge_update_checkpoints WHERE name='a.json'").fetchone()[0],1)
    def test_applied_filename_changes_are_not_silently_replayed(self):
        a=self.write('a.json',self.doc('one'))
        self.apply(a)
        self.write('a.json',self.doc('two'))
        self.assertEqual(self.apply(a)['a.json'],'conflict')
        self.assertEqual(self.count(),1)
    def test_legacy_checkpoint_preserved(self):
        a=self.write('legacy.json',self.doc('unknown'))
        update_queue.schema(self.c)
        self.c.execute("INSERT INTO applied_knowledge_updates VALUES('legacy.json','old')")
        self.c.commit()
        self.assertEqual(self.apply(a)['legacy.json'],'legacy_observed')
        self.assertEqual(self.count(),0)
        self.write('legacy.json',self.doc('changed'))
        self.assertEqual(self.apply(a)['legacy.json'],'conflict')
        self.assertEqual(self.c.execute('SELECT applied FROM applied_knowledge_updates').fetchone()[0],'old')
    def test_checkpoint_failure_rolls_back_import(self):
        a=self.write('a.json',self.doc('one'))
        update_queue.schema(self.c)
        self.c.execute("CREATE TRIGGER reject_checkpoint BEFORE INSERT ON knowledge_update_checkpoints BEGIN SELECT RAISE(ABORT,'checkpoint error'); END")
        self.c.commit()
        with self.assertRaises(sqlite3.IntegrityError):
            self.apply(a)
        self.assertEqual(self.count(),0)
        self.assertEqual(self.c.execute('SELECT count(*) FROM applied_knowledge_updates').fetchone()[0],0)

    def test_analysis_and_checkpoint_commit_atomically(self):
        doc=self.doc('law')
        ident=knowledge.key('BGR','law',doc['url'])
        analysis={'type':'analysis','entity':'BGR','question':'Scoped analysis',
                  'analysis':'Evidence-linked synthesis','evidence_ids':[ident]}
        a=self.write('a.json',doc,analysis)
        update_queue.schema(self.c)
        self.c.execute("CREATE TRIGGER reject_analysis_checkpoint BEFORE INSERT ON knowledge_update_checkpoints BEGIN SELECT RAISE(ABORT,'checkpoint error'); END")
        self.c.commit()
        with self.assertRaises(sqlite3.IntegrityError):
            self.apply(a)
        self.assertEqual(self.count(),0)
        self.assertEqual(self.c.execute('SELECT count(*) FROM jobs').fetchone()[0],0)
        self.c.execute('DROP TRIGGER reject_analysis_checkpoint')
        self.c.commit()
        self.assertEqual(self.apply(a)['a.json'],'applied')
        self.assertEqual(self.c.execute("SELECT count(*) FROM jobs WHERE status='completed'").fetchone()[0],1)
        self.assertEqual(self.apply(a)['a.json'],'applied')
        self.assertEqual(self.c.execute('SELECT count(*) FROM jobs').fetchone()[0],1)

    def test_conflicting_analysis_preserves_old_result_and_later_files(self):
        doc=self.doc('law')
        ident=knowledge.key('BGR','law',doc['url'])
        analysis={'type':'analysis','entity':'BGR','question':'Scoped analysis',
                  'analysis':'Original synthesis','evidence_ids':[ident]}
        a=self.write('a.json',doc,analysis)
        self.assertEqual(self.apply(a)['a.json'],'applied')
        b=self.write('b.json',dict(analysis,analysis='Changed result'))
        good=self.write('c.json',self.doc('later'))
        self.assertEqual(self.apply(b,good),{'b.json':'failed','c.json':'applied'})
        self.assertEqual(json.loads(self.c.execute('SELECT result FROM jobs').fetchone()[0])['analysis'],'Original synthesis')
        self.assertEqual(self.count(),2)
