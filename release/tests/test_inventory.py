import io
import json
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

import inventory


class OfflineAudit(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.path = self.root / 'archive.sqlite'
        self.packet = self.root / 'finding.json'
        self.uid = inventory.document_key('BGR', 'EU', 'https://Host/path#section')
        self.assertEqual(self.uid, inventory.key('BGR', 'EU', 'https://host/path'))
        note = inventory.key('BGR', 'legal_act', self.uid, 'Claim', 'Art. 1',
                             None, 'BGR', 'binding', 'relevance')
        job = inventory.key('analysis', 'BGR', 'Question', self.uid)[:16]
        self.records = [
            dict(type='document', entity='BGR', category='EU', url='https://Host/path#section'),
            dict(type='claim', entity='BGR', kind='legal_act', evidence_category='EU',
                 evidence_url='https://host/path', proposition='Claim', locator='Art. 1',
                 legal_status='binding', bg_relevance='relevance'),
            dict(type='analysis', entity='BGR', question='Question', analysis='Body',
                 evidence_ids=[self.uid])]
        self.save()
        db = sqlite3.connect(self.path)
        self.addCleanup(db.close)
        db.executescript('''
            CREATE TABLE items(id,entity,category);
            CREATE TABLE jobs(id,entity,question,status,result);
            CREATE TABLE evidence_notes(id,entity,evidence_id,proposition,locator);
            CREATE TABLE applied_knowledge_updates(name);
            CREATE TABLE knowledge_update_checkpoints(name,digest,status);
        ''')
        db.execute("INSERT INTO items VALUES (?,'BGR','EU')", (self.uid,))
        db.execute("INSERT INTO evidence_notes VALUES (?,'BGR',?,'Claim','Art. 1')", (note, self.uid))
        db.execute("INSERT INTO jobs VALUES (?,'BGR','Question','completed',?)",
                   (job, json.dumps(self.records[-1])))
        db.execute('INSERT INTO applied_knowledge_updates VALUES(?)', (self.packet.name,))
        db.execute("INSERT INTO knowledge_update_checkpoints VALUES(?,?,'applied')",
                   (self.packet.name, sha256(self.packet.read_bytes()).hexdigest()))
        db.commit()
        db.close()

    def save(self):
        self.packet.write_text(json.dumps({'schema': 'strata.knowledge/1', 'records': self.records}),
                               encoding='utf-8')

    def test_closed_snapshot(self):
        before = self.path.read_bytes()
        with inventory.archive(self.path) as db:
            report = inventory.packets(db, [self.packet])
            self.assertEqual(report['errors'], {})
            self.assertEqual(report['records']['undated_documents'], 1)
            self.assertEqual(report['current_receipts'], {'applied': 1})
            with self.assertRaises(sqlite3.OperationalError):
                db.execute('DELETE FROM items')
        self.assertEqual(self.path.read_bytes(), before)

    def test_mismatch_and_unresolved_link(self):
        self.records[1]['locator'] = ''
        self.records[2]['analysis'] = 'Changed'
        self.records[2]['evidence_ids'].append('other')
        self.save()
        with inventory.archive(self.path) as db:
            errors = inventory.packets(db, [self.packet])['errors']
        self.assertEqual(errors, dict(unreconciled_packets=1, empty_claim_or_locator=1,
                                     missing_or_changed_claims=1, missing_or_changed_analyses=1,
                                     unresolved_analysis_references=1))

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            inventory.document_key('BGR', 'EU', 'https://user@example.com')
        with self.assertRaises(ValueError):
            inventory.fingerprint(self.root)
        with inventory.archive(self.path) as db:
            with self.assertRaises(ValueError):
                inventory.packets(db, [])
            self.packet.write_text('{}')
            with self.assertRaises(ValueError):
                inventory.packets(db, [self.packet])
        Path(str(self.path) + '-wal').touch()
        with self.assertRaises(ValueError), inventory.archive(self.path):
            self.fail('An incomplete snapshot must not be opened')

    def test_pinned_receipt(self):
        receipt = inventory.read(inventory.RECEIPT)
        self.assertEqual(len(receipt['branches']), len({x[0] for x in receipt['branches']}))
        self.assertEqual(len({x[1] for x in receipt['branches']}), 115)
        self.assertEqual(len(receipt['pulls']), 29)
        self.assertEqual(len(receipt['other_packets']), 20)
        self.assertEqual(dict((r[0], r[1]) for r in receipt['branches'])['release/3.0.0'],
                         receipt['base'])
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            with patch.object(inventory, 'inspect', return_value=receipt['audit']):
                self.assertEqual(inventory.main(['--check']), 0)
            with patch.object(inventory, 'inspect', return_value={'packets': {'errors': {}}}):
                self.assertEqual(inventory.main(['--check']), 1)
            self.assertEqual(inventory.main([str(self.root)]), 2)
