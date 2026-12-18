from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

import editions

class PublicationTest(unittest.TestCase):
    def setUp(self):
        self.row = {'id':'F1','title':'Example & context','kind':'evidence','summary':'Test fixture only.',
                    'url':'https://example.org','last_checked':'2026-01-01'}

    def test_products(self):
        with tempfile.TemporaryDirectory() as path:
            for series in editions.PRODUCTS:
                with self.subTest(series=series):
                    d=editions.prepare(series,'Draft','2026',1,'',[self.row],cutoff='2026-01-02')
                    pdf,web=editions.render(d,path)
                    self.assertTrue(pdf.read_bytes().startswith(b'%PDF-'))
                    self.assertIn('Example &amp; context',web.read_text(encoding='utf-8'))
                    self.assertIn('Test fixture only.',web.read_text(encoding='utf-8'))
                    with self.assertRaises(FileExistsError):
                        editions.render(d,path)

    def test_markup_and_links(self):
        row=dict(self.row,url='javascript:alert(1)')
        d=editions.prepare('Sofia Brief','<script>','May',1,'# Policy\n<img src=x>',[row],cutoff='2026-05-01')
        page=editions.html(d)
        self.assertIn('&lt;img',page)
        self.assertNotIn('<script>',page)
        self.assertNotIn('javascript:',page)
        d['sources'][0]['url']='https://a.example@b.example'
        with self.assertRaises(ValueError):
            editions.check(d)

    def test_audit_guards(self):
        info=editions.prepare('Strategic Review','A review','December',1,'Impact',[self.row],cutoff='2025-12-01')
        with self.assertRaises(ValueError):
            editions.check(info)
        info['cutoff']='2026-12-01'
        with self.assertRaises(ValueError):
            editions.render(info,Path('.'),'../file')
        info['sections'][0]['references']=['MISSING']
        with self.assertRaises(ValueError):
            editions.check(info)
        self.assertEqual(len(editions.PRODUCTS['Strategic Review']),16)
        with self.assertRaises(ValueError):
            editions.prepare('Sofia Brief','A review','December',1,'Claim [E11]',[self.row])

    def test_approval(self):
        with tempfile.TemporaryDirectory() as path:
            args=('Sofia Brief','Identity check','December',1,'Test',[dict(self.row,last_checked='')],path)
            _,before=editions.draft(*args)
            _,after=editions.draft(*args,signed=True)
            self.assertNotEqual(before,after)
            self.assertNotIn('Georgi Bakyov, PhD',before.read_text())
            self.assertIn('Georgi Bakyov, PhD',after.read_text())

    def test_table_chart_note(self):
        d=editions.prepare('Strategic Alert','A change','December',1,'> Watch this',[self.row],cutoff='2026-12-01')
        d['sections'][0]['paragraphs'] += [
            {'table':[['Year','Status'],['2026','Sample']]},
            {'caption':'Observations','bars':[['Sample',2],['Other',0]]}]
        self.assertIn('100.000%',editions.html(d))
        self.assertIn(b'%%EOF',editions.pdf(d))

    def test_import_private(self):
        import analytics
        with tempfile.TemporaryDirectory() as path, closing(sqlite3.connect(':memory:')) as db:
            db.row_factory=sqlite3.Row
            analytics.init(db,include_private=False)
            source=Path(path)/'sources'
            self.assertEqual(editions.import_private(db,source),0)
            source.mkdir()
            d=editions.prepare('Sofia Brief','Title','December',1,'Draft',[self.row],cutoff='2026-12-01')
            (source/'sample.json').write_text(json.dumps(d),encoding='utf-8')
            self.assertEqual(editions.import_private(db,source),0)
            editions.render(d,path,'sample')
            self.assertEqual(editions.import_private(db,source),1)
            self.assertEqual(editions.import_private(db,source),0)
            key=db.execute("SELECT id FROM an_objects WHERE id LIKE 'PR-PUB-%'").fetchone()[0]
            with self.assertRaises(ValueError):
                analytics._get(db,key)
            record=analytics._get(db,key,staff=True)
            self.assertEqual(len(record['details']['PDF SHA-256']),64)
            self.assertEqual(len(record['links']),1)
            linked=analytics._get(db,record['links'][0],staff=True)
            self.assertFalse(linked['released'])
            self.assertFalse(linked['last_checked'])
            self.assertEqual(linked['status'],'Pending review')

if __name__ == '__main__':
    unittest.main()

