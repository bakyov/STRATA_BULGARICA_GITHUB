"""Private archive fixtures cover scope, version identity, search and integrity."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import archive_search as a


class OriginalSearch(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.path = self.root / 'index.sqlite3'
        self.src = self.root / a.inventory.DATABASE
        self.src.parent.mkdir()
        self.mapping = {str(i): ('LEG-' + str(i), 'd' * 64) for i in range(25)}
        self.result = json.dumps(dict(status='imported_unreviewed', analysis='Full analysis text.',
                                      evidence_ids=['4', '2']))
        with closing(sqlite3.connect(self.src)) as db, db:
            db.executescript('''
                CREATE TABLE items(id,source,entity,category,url,title,published,seen,kind);
                CREATE TABLE sources(id,name,url,tier,origin,status,checked,error);
                CREATE TABLE evidence_notes(id,entity,kind,evidence_id,proposition,event_date,
                                            actor,legal_status,locator,bg_relevance,review,created);
                CREATE TABLE jobs(id,entity,question,created,status,result,completed);
                CREATE TABLE lease(id,private_token);
                INSERT INTO sources VALUES('publisher','Agency','https://example.test','A',
                                           'registry','error','2020-03-01','Omitted detail');
                INSERT INTO evidence_notes VALUES('n','BGR','assessment','4','Exact text retained.',
                         NULL,'Research office','pending','p. 7','relevance','unreviewed','2020-03-01');
                INSERT INTO jobs VALUES('p','BGR','Unresolved','2019-01-01','pending',NULL,NULL);
            ''')
            db.execute("INSERT INTO jobs VALUES('j','BGR','Question','2020-01-01','completed',?,'2020-01-02')",
                       (self.result,))
            db.executemany('INSERT INTO items VALUES(?,?,?,?,?,?,?,?,?)',
                           ((str(i), 'publisher' if i == 4 else 'unknown', 'BGR', 'EU',
                             'https://example.test/' + str(i), 'Original café ' + str(i), None,
                             '2020-01-01', 'feed') for i in range(25)))
        self.enterContext(patch.dict(a.ORIGIN, sha256=sha256(self.src.read_bytes()).hexdigest()))
        with a.inventory.archive(self.src) as source, closing(sqlite3.connect(':memory:')) as demo:
            a._populate(source, demo, self.mapping)
            self.enterContext(patch.object(a, 'PROJECTION', a._seal(demo)))
        receipt = self.root / 'ledger.json'
        receipt.write_text(json.dumps({'base': a.ORIGIN['commit'], 'audit': {'inputs': {'test': 1}}}))
        self.enterContext(patch.object(a.inventory, 'RECEIPT', receipt))
        self.enterContext(patch.object(a.inventory, 'fingerprint', return_value={'test': 1}))
        self.enterContext(patch.object(a, '_mapping', return_value=self.mapping))
        self.counts = a.build(self.root, self.path)

    def test_exact_lookup_and_joins(self):
        self.assertEqual(self.counts, dict(items=25, notes=1, jobs=2, completed=1, pending=1, linked_items=1))
        item = a.dashboard(self.path, {'item': '4'})['record']
        self.assertEqual(item, a.dashboard(self.path, {'record': 'LEG-4'})['record'])
        self.assertEqual(item['source_status'], 'error')
        self.assertIsNone(item['published'])
        self.assertEqual(item['legacy_version'], 'd' * 64)
        self.assertNotIn('error', item['publisher'])
        self.assertEqual(item['notes'][0]['locator'], 'p. 7')
        self.assertEqual(item['notes'][0]['review'], 'unreviewed')
        self.assertEqual(item['jobs'][0]['id'], 'j')
        note = a.dashboard(self.path, {'record': 'n'})['record']
        self.assertEqual(note['evidence_id'], '4')
        self.assertEqual(note['note_kind'], 'assessment')
        self.assertEqual(note['version'], item['notes'][0]['version'])
        self.assertEqual(note['proposition'], 'Exact text retained.')
        job = a.dashboard(self.path, {'record': 'j'})['record']
        self.assertEqual([r['id'] for r in job['references']], ['4', '2'])
        self.assertEqual(job['analysis'], 'Full analysis text.')
        self.assertEqual(job['review'], 'imported_unreviewed')
        pending = a.dashboard(self.path, {'record': 'p'})['record']
        self.assertEqual((pending['analysis'], pending['references']), ('', []))
        self.assertEqual(a.dashboard(self.path, {'record': '2'})['record']['source_status'], 'No registry match')

    def test_literal_search_and_pages(self):
        start = a.dashboard(self.path, dict(term='CAFÉ'))
        end = a.dashboard(self.path, dict(term='Cafe\u0301', offset='20'))
        self.assertEqual((len(start['rows']), len(end['rows'])), (20, 5))
        self.assertTrue(start['more'])
        self.assertFalse(end['more'])
        self.assertEqual(len({r['id'] for r in start['rows'] + end['rows']}), 25)
        self.assertEqual(start['rows'][0]['date_basis'], 'Seen')
        self.assertEqual(a.dashboard(self.path, dict(term='p. 7'))['rows'][0]['id'], '4')
        self.assertEqual(a.dashboard(self.path, dict(kind='note', term='p. 7'))['rows'][0]['id'], 'n')
        self.assertEqual(a.dashboard(self.path, dict(kind='job', term='full analysis'))['rows'][0]['id'], 'j')
        self.assertEqual(a.dashboard(self.path, dict(term="' OR 1=1"))['rows'], [])
        for query in [dict(kind='lease'), dict(offset='-1'), dict(record='absent'), dict(term='x'*201)]:
            with self.assertRaises(ValueError):
                a.dashboard(self.path, query)

    def test_no_overwrite_omits_private_tables_and_detects_changes(self):
        with self.assertRaises(FileExistsError):
            a.build(self.root, self.path)
        with self.assertRaises(ValueError):
            a.build(self.root, self.root / 'public/demo.sqlite3')
        self.assertEqual(sha256(self.src.read_bytes()).hexdigest(), a.ORIGIN['sha256'])
        a.dashboard(self.path, {})
        with closing(sqlite3.connect(self.path)) as db, db:
            self.assertIsNone(db.execute("SELECT 1 FROM sqlite_master WHERE name='lease'").fetchone())
            db.execute("UPDATE note SET locator='p. 1'")
        with self.assertRaises(ValueError):
            a.dashboard(self.path, {})
        with self.assertRaises(ValueError):
            a.verify(self.path)

    def test_never_reads_unfinished_snapshot(self):
        Path(str(self.path) + '-wal').touch()
        with self.assertRaises(ValueError):
            a.dashboard(self.path, {})
