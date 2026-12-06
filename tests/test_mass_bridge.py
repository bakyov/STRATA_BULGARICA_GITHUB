import sqlite3,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'engine'))
import mass_bridge as m

class MassBridgeTests(unittest.TestCase):
    def test_existing_source_anchored_and_idempotent(self):
        c=sqlite3.connect(':memory:');self.addCleanup(c.close)
        c.execute('CREATE TABLE items(id,entity,url)')
        m.knowledge.schema(c)
        a='a'*24;b='b'*24
        c.execute('INSERT INTO items VALUES(?,?,?)',(a,'BGR','https://example.org/doc'))
        c.execute('INSERT INTO items VALUES(?,?,?)',(b,'BGR','https://example.org/other'))
        registry={'entities':{'BGR':{},'EUR':{}}}
        fact={'statement':'Extracted statement','anchor_hash':'f'*64,'offset':10,'length':20}
        doc={'url':'https://example.org/doc','body_hash':'e'*64,'source_ids':[a,b],
            'parts':[{'entities':['BGR','EUR'],'facts':[fact,{**fact,'anchor_hash':'invalid'}]}]}
        result=m.import_documents(c,registry,[doc])
        self.assertEqual(result['new_claims'],1)
        self.assertEqual(m.import_documents(c,registry,[doc])['new_claims'],0)
        row=c.execute('SELECT entity,evidence_id,kind,review,event_date,locator FROM evidence_notes').fetchone()
        self.assertEqual(row[:5],('BGR',a,'assessment','unreviewed',None))
        self.assertIn('offset=10',row[5])
        self.assertEqual(m.import_documents(c,registry,[{**doc,'url':'https://example.org/else'}])['new_claims'],0)
