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
            self.assertEqual(stats,{'indexed_records':601,'unique_urls':601,'excluded_records':3})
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
