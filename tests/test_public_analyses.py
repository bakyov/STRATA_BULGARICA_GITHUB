import json,sqlite3,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'engine'))
import public_analyses as a

class PublicAnalysesTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(':memory:')
        self.addCleanup(self.c.close)
        self.c.executescript('CREATE TABLE jobs(id,entity,question,completed,result,status); CREATE TABLE items(id,entity,title,url,category,kind); CREATE TABLE evidence_notes(entity,evidence_id,locator);')
        self.reg={'entities':{'BGR':{'name':'България'}},'sources':[{'entity':'BGR','category':'law','url':'https://example.org'}]}
        self.evidence='a'*24
        self.c.execute('INSERT INTO items VALUES(?,?,?,?,?,?)',(self.evidence,'BGR','Act','https://example.org/law','law','link'))
        self.c.execute('INSERT INTO evidence_notes VALUES(?,?,?)',('BGR',self.evidence,'Article 1'))
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
    def insert(self,q,ident=None,status='completed',body='Evidence-linked analysis',ids=None):
        ids=[self.evidence] if ids is None else ids
        ident=ident or a.standalone_id('BGR',q,ids)
        self.c.execute('INSERT INTO jobs VALUES(?,?,?,?,?,?)',(ident,'BGR',q,'2026-12-05T00:00:00+00:00',json.dumps({'analysis':body,'evidence_ids':ids,'status':'imported_unreviewed','internal':'secret'}),status))
        return ident
    def test_uncapped_and_publication_gate(self):
        for i in range(125): self.insert('Analysis '+str(i))
        self.insert('Internal task','f'*16)
        self.insert('Pending',status='pending')
        self.insert('Broken evidence',ids=['b'*24])
        s=a.build(self.c,self.reg,self.tmp.name)
        self.assertEqual(s['published_analyses'],125)
        self.assertEqual(s['excluded_completed_analyses'],2)
        self.assertEqual(s['archived_analyses'],1)
        root=Path(self.tmp.name)
        m=json.loads((root/'index.json').read_text())
        self.assertEqual(m['count'],126)
        self.assertEqual(m['published_count'],125)
        self.assertEqual(m['archive_count'],1)
        for e in m['entries']:
            row=json.loads((root/e['file']).read_text())
            self.assertEqual(row['review'],'unreviewed')
            if row['availability']=='analysis':
                self.assertEqual(row['sources'][0]['url'],'https://example.org/law')
            else:
                self.assertNotIn('analysis',row)
                self.assertNotIn('Broken evidence',json.dumps(row))
            self.assertNotIn('internal',row)
        self.assertNotIn('Internal task',json.dumps(m))
    def test_registered_research_and_media_with_anchors(self):
        for i,category in enumerate(('doctrine','media','data','forum')):
            ident=str(i+1)*24
            self.reg['sources'].append({'entity':'BGR','category':category,'url':'https://registered.example'})
            self.c.execute('INSERT INTO items VALUES(?,?,?,?,?,?)',(ident,'BGR','Material','https://registered.example/'+category,category,'link'))
            self.c.execute('INSERT INTO evidence_notes VALUES(?,?,?)',('BGR',ident,'Section 1'))
            self.insert('Analysis '+category,ids=[ident])
        self.assertEqual(a.build(self.c,self.reg,self.tmp.name)['published_analyses'],4)
        self.c.execute("DELETE FROM evidence_notes WHERE evidence_id=?",('1'*24,))
        self.assertEqual(a.build(self.c,self.reg,self.tmp.name)['published_analyses'],3)

    def test_no_locator_no_publication(self):
        self.insert('Scoped')
        self.c.execute('DELETE FROM evidence_notes')
        self.assertEqual(a.build(self.c,self.reg,self.tmp.name)['published_analyses'],0)
    def test_archive_preserves_identity_and_omits_unsupported_body(self):
        ident=self.insert('Sensitive unsupported premise',body='DO NOT EXPORT')
        self.c.execute('DELETE FROM evidence_notes')
        before=self.c.execute('SELECT result FROM jobs WHERE id=?',(ident,)).fetchone()[0]
        stats=a.build(self.c,self.reg,self.tmp.name)
        root=Path(self.tmp.name)
        m=json.loads((root/'index.json').read_text())
        self.assertEqual(stats['archived_analyses'],1)
        self.assertEqual(m['entries'][0]['id'],ident)
        self.assertEqual(m['entries'][0]['availability'],'bibliography_only')
        self.assertNotIn('Sensitive unsupported premise',json.dumps(m))
        self.assertNotIn('DO NOT EXPORT',(root/m['entries'][0]['file']).read_text())
        self.assertEqual(before,self.c.execute('SELECT result FROM jobs WHERE id=?',(ident,)).fetchone()[0])
        original=(root/'index.json').read_bytes()
        a.build(self.c,self.reg,self.tmp.name)
        self.assertEqual(original,(root/'index.json').read_bytes())
        self.c.execute('INSERT INTO evidence_notes VALUES(?,?,?)',('BGR',self.evidence,'Article 1'))
        a.build(self.c,self.reg,self.tmp.name)
        m=json.loads((root/'index.json').read_text())
        self.assertEqual(m['entries'][0]['id'],ident)
        self.assertEqual(m['entries'][0]['availability'],'analysis')

    def test_committed_checkpoint(self):
        root=Path(__file__).resolve().parents[1]
        db=root/'github-state/strata.sqlite'
        if not db.exists(): self.skipTest('no committed checkpoint')
        reg=json.loads((root/'vps/registry.json').read_text())
        with sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True) as c:
            s=a.build(c,reg,self.tmp.name)
            self.assertEqual(s['published_analyses']+s['excluded_completed_analyses'],c.execute("SELECT count(*) FROM jobs WHERE status='completed'").fetchone()[0])
            self.assertGreaterEqual(s['published_analyses'],1)
