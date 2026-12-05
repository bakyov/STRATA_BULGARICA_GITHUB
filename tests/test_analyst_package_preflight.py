import hashlib
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'engine'))
import validate_analyst_packages as v

class AnalystPackagePreflightTests(unittest.TestCase):
    def package(self, root, name, *records):
        p=root/name
        p.write_text(json.dumps({'schema':'strata.knowledge/1','records':records}),encoding='utf-8')
        return p

    def test_isolation_replay_and_original_checkpoint(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            db=root/'checkpoint.sqlite'
            with sqlite3.connect(db) as c:
                c.executescript('CREATE TABLE items(id TEXT PRIMARY KEY, source TEXT, entity TEXT, category TEXT, url TEXT, title TEXT, published TEXT, seen TEXT, kind TEXT); CREATE TABLE jobs(id TEXT PRIMARY KEY, entity TEXT, question TEXT, created TEXT, status TEXT, result TEXT, completed TEXT);')
                v.knowledge.schema(c)
            reg={'entities':{'BGR':{'name':'Bulgaria'}},'categories':{'law':'Law'},'sources':[{'entity':'BGR','category':'law','url':'https://example.org'}]}
            doc={'type':'document','entity':'BGR','category':'law','url':'https://example.org/act','title':'Act'}
            ident=v.knowledge.key('BGR','law',doc['url'])
            analysis={'type':'analysis','entity':'BGR','question':'Preflight test','analysis':'Temporary test analysis','evidence_ids':[ident]}
            good=self.package(root,'a-good.json',doc,analysis)
            bad=self.package(root,'b-invalid.json',dict(doc,url='https://example.org/other'),dict(analysis,evidence_ids=['x'*24]))
            before=hashlib.sha256(db.read_bytes()).hexdigest()
            result=v.validate(db,reg,[good,bad])
            self.assertEqual(result['status'],'fail')
            self.assertEqual(result['candidates'][good.name]['status'],'applied')
            self.assertEqual(result['candidates'][good.name]['replay'],'applied')
            self.assertEqual(result['candidates'][bad.name]['status'],'failed')
            self.assertEqual(result['net_new']['items'],1)
            self.assertEqual(result['net_new']['completed'],1)
            self.assertEqual(result['analyses']['archived_analyses'],1)
            self.assertEqual(before,hashlib.sha256(db.read_bytes()).hexdigest())
            self.assertEqual(v.validate(db,reg,[good])['status'],'pass')

    def test_actual_checkpoint_readonly(self):
        db=ROOT/'github-state/strata.sqlite'
        if not db.is_file():
            self.skipTest('no committed checkpoint')
        reg=json.loads((ROOT/'vps/registry.json').read_text(encoding='utf-8'))
        with sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True) as c:
            ident,entity=c.execute("SELECT id,entity FROM items WHERE entity='BGR' ORDER BY id LIMIT 1").fetchone()
        before=hashlib.sha256(db.read_bytes()).hexdigest()
        with tempfile.TemporaryDirectory() as d:
            p=self.package(Path(d),'ci-temporary-analysis.json',{'type':'analysis','entity':entity,'question':'Temporary CI-only checkpoint test','analysis':'Synthetic test, never committed or published','evidence_ids':[ident]})
            result=v.validate(db,reg,[p])
            self.assertEqual(result['status'],'pass')
            self.assertEqual(result['net_new']['completed'],1)
        self.assertEqual(before,hashlib.sha256(db.read_bytes()).hexdigest())
