import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'engine'))
import public_catalogue as cat

class PublicCatalogueTests(unittest.TestCase):
    def test_all_eligible_records_and_no_internal_fields(self):
        with tempfile.TemporaryDirectory() as d, sqlite3.connect(':memory:') as c:
            c.execute('CREATE TABLE items(id,entity,category,url,title,published,kind)')
            reg = {'entities': {'BGR': {'name':'България'}}, 'categories': {'law':'Право','data':'Данни'},
                   'sources': [{'entity':'BGR','category':'law','url':'https://example.org'}]}
            rows = [(f'{i:024x}', 'BGR','law',f'https://example.org/{i}','Заглавие','2020-01-01','link') for i in range(601)]
            rows.extend([('a'*24,'BGR','data','https://example.org/private','SECRET',None,'link'),
                         ('b'*24,'BGR','law','https://other.example/x','SECRET',None,'link'),
                         ('c'*24,'BGR','law','https://example.org/?token=secret','SECRET',None,'link')])
            c.executemany('INSERT INTO items VALUES(?,?,?,?,?,?,?)',rows)
            stats = cat.build(c,reg,d)
            m = json.loads((Path(d)/'index.json').read_text())
            self.assertEqual({k:stats[k] for k in ('indexed_records','unique_urls','excluded_records')},{'indexed_records':601,'unique_urls':601,'excluded_records':3})
            self.assertEqual([x['count'] for x in m['shards']],[250,250,101])
            all_rows = [x for s in m['shards'] for x in json.loads((Path(d)/s['file']).read_text())]
            self.assertEqual(len({x['id'] for x in all_rows}),601)
            self.assertTrue(all(x['content_status']=='metadata_only' for x in all_rows))
            self.assertNotIn('SECRET',json.dumps(all_rows))
            before = (Path(d)/'index.json').read_bytes()
            cat.build(c,reg,d)
            self.assertEqual(before,(Path(d)/'index.json').read_bytes())
            c.execute('DELETE FROM items WHERE id=?',(rows[0][0],))
            cat.build(c,reg,d)
            self.assertEqual(len(list(Path(d).glob('*.json'))),4)
            self.assertEqual(json.loads((Path(d)/'index.json').read_text())['count'],600)

    def test_registered_media_and_research_metadata_only(self):
        with tempfile.TemporaryDirectory() as d, sqlite3.connect(':memory:') as c:
            c.execute('CREATE TABLE items(id,entity,category,url,title,published,kind)')
            reg={'entities':{'BGR':{'name':'България'}},'categories':{'media':'Медии','doctrine':'Наука','persons':'Лица'},
                 'sources':[{'entity':'BGR','category':'media','url':'https://news.example'},{'entity':'BGR','category':'doctrine','url':'https://research.example'}]}
            c.executemany('INSERT INTO items VALUES(?,?,?,?,?,?,?)',[
                ('a'*24,'BGR','media','https://news.example/article','News',None,'feed'),
                ('b'*24,'BGR','doctrine','https://research.example/paper','Paper',None,'link'),
                ('c'*24,'BGR','media','https://unregistered.example/private','Private',None,'link'),
                ('d'*24,'BGR','persons','https://news.example/person','Person',None,'link')])
            stats=cat.build(c,reg,d)
            m=json.loads((Path(d)/'index.json').read_text())
            rows=[x for s in m['shards'] for x in json.loads((Path(d)/s['file']).read_text())]
            self.assertEqual(stats['indexed_records'],2)
            self.assertEqual({x['source_class'] for x in rows},{'media','research'})
            self.assertTrue(all(x['content_status']=='metadata_only' for x in rows))

    def test_doi_bibliography_and_private_links(self):
        with tempfile.TemporaryDirectory() as d, sqlite3.connect(':memory:') as c:
            c.execute('CREATE TABLE items(id,entity,category,url,title,published,kind)')
            c.execute('CREATE TABLE bibliography(id,entity,title,doi,url,published)')
            reg={'entities':{'BGR':{'name':'България'}},'categories':{},'sources':[]}
            c.executemany('INSERT INTO bibliography VALUES(?,?,?,?,?,?)',[
                ('a'*24,'BGR','Article','10.1234/abc','https://doi.org/10.1234/abc','2020'),
                ('b'*24,'BGR','Unregistered','10.1234/abc','https://other.example/private','2020')])
            stats=cat.build(c,reg,d)
            self.assertEqual(stats['bibliography_indexed_records'],1)
            self.assertEqual(stats['bibliography_excluded_records'],1)
            m=json.loads((Path(d)/'index.json').read_text())
            self.assertEqual(m['count'],1)
            row=json.loads((Path(d)/m['shards'][0]['file']).read_text())[0]
            self.assertEqual(row['kind'],'bibliography_metadata')
            self.assertEqual(row['content_status'],'metadata_only')

    def test_committed_checkpoint_roundtrip(self):
        root = Path(__file__).resolve().parents[1]
        db = root / 'github-state/strata.sqlite'
        if not db.exists():
            self.skipTest('no committed checkpoint')
        reg = json.loads((root/'vps/registry.json').read_text(encoding='utf-8'))
        with tempfile.TemporaryDirectory() as d, sqlite3.connect(db.resolve().as_uri()+'?mode=ro', uri=True) as c:
            stats = cat.build(c,reg,d)
            m = json.loads((Path(d)/'index.json').read_text())
            self.assertGreater(m['count'],0)
            self.assertEqual(stats['item_indexed_records']+stats['item_excluded_records'],c.execute('SELECT count(*) FROM items').fetchone()[0])
            self.assertEqual(sum(s['count'] for s in m['shards']),m['count'])
            ids = set()
            for s in m['shards']:
                data = (Path(d)/s['file']).read_bytes()
                import hashlib
                self.assertIn(hashlib.sha256(data).hexdigest(),s['file'])
                rows = json.loads(data)
                self.assertEqual(len(rows),s['count'])
                self.assertTrue(all(x['entity']==s['entity'] and x['content_status']=='metadata_only' for x in rows))
                self.assertEqual(rows[0]['id'],s['first'])
                self.assertEqual(rows[-1]['id'],s['last'])
                for row in rows:
                    self.assertNotIn(row['id'],ids)
                    ids.add(row['id'])
                    if row['kind']=='bibliography_metadata':
                        self.assertEqual(c.execute('SELECT url,title FROM bibliography WHERE id=?',(row['bibliography_id'],)).fetchone(),(row['url'],row['title']))
                    else:
                        self.assertEqual(c.execute('SELECT url,title FROM items WHERE id=?',(row['id'],)).fetchone(),(row['url'],row['title']))
            self.assertEqual(len(ids),m['count'])
            print('Catalogue checkpoint counts:', stats)
