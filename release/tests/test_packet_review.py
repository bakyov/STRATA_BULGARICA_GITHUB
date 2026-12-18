"""Private staging invariants. Fixtures contain no operator records."""
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import packet_review as p


class PacketStaging(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        current = self.root / 'vps/updates/demo.json'
        current.parent.mkdir(parents=True)
        self.index = self.root / 'staging/packets.sqlite3'
        self.archive = self.root / p.inventory.DATABASE
        self.archive.parent.mkdir(parents=True)
        url = 'https://example.org/doc'
        uid = p.inventory.document_key('BGR', 'EU', url)
        with closing(sqlite3.connect(self.archive)) as db:
            db.execute('CREATE TABLE items(entity,id,title,url)')
        doc = dict(type='document', entity='BGR', title='Original record', category='EU', url=url)
        claim = dict(type='claim', entity='BGR', actor='One', proposition='An observation',
                     evidence_url=url, evidence_category='EU', locator='p. 7')
        analysis = dict(type='analysis', entity='BGR', question='What changed?',
                        analysis='Keep the complete assessment.', evidence_ids=[uid, 'missing'])
        first = p.encode(dict(schema='strata.knowledge/1', records=[doc, claim])).encode()
        current.write_bytes(first)
        self.other = p.encode(dict(schema='strata.knowledge/1', records=[
            dict(claim, actor='Two', proposition=' AN  observation '),
            dict(claim, proposition='A different reading'), analysis])).encode()
        self.oid = p.blob(self.other)
        self.branch = self.root / (self.oid + '.json')
        self.branch.write_bytes(self.other)
        self.path = 'vps/updates/addition.json'
        self.packets = [
            ('current', 'release/3.0.0', 'a'*40, 'vps/updates/demo.json', first),
            ('branch', 'review', 'b'*40, self.path, self.other)]
        receipt = self.root / 'receipt.json'
        receipt.write_text(p.encode(dict(branches=[[r[1], r[2]] for r in self.packets],
            other_packets=[['review', self.path, self.oid, 'absent path'],
                           ['review', 'ignored', 'ignored', 'other revision']])))
        digest = sha256(p.encode(sorted([s, b, q, path, sha256(raw).hexdigest()]
                                        for s, b, q, path, raw in self.packets)).encode()).hexdigest()
        with closing(sqlite3.connect(':memory:')) as demo:
            counts = p.populate(demo, self.packets, {})
            sealed = ['packets/1', digest, p.rows_hash(demo), p.encode(counts)]
        self.enterContext(patch.object(p.inventory, 'RECEIPT', receipt))
        self.enterContext(patch.object(p, 'CHECKPOINT', sha256(self.archive.read_bytes()).hexdigest()))
        self.enterContext(patch.object(p, 'PACKETS', digest))
        self.enterContext(patch.object(p, 'RECEIPT_HASH', sha256(p.encode(sealed).encode()).hexdigest()))

    def build(self):
        return p.build(self.root, self.index, self.root)

    def test_complete_branch_text_and_attribution(self):
        counts = self.build()
        self.assertEqual((counts['packets'], counts['records'], counts['branch_analyses']), (2, 5, 1))
        self.assertEqual((counts['duplicates'], counts['contexts'], counts['unresolved']), (2, 3, 1))
        result = p.dashboard(self.index, dict(scope='branch', kind='analysis', term='assessment'))
        self.assertEqual(len(result['rows']), 1)
        record = p.dashboard(self.index, dict(record=result['rows'][0]['id']))['record']
        self.assertEqual(record['state'], 'Unreviewed')
        self.assertEqual(record['raw']['analysis'], 'Keep the complete assessment.')
        self.assertEqual(record['blob_sha'], self.oid)
        self.assertEqual(record['commit_sha'], 'b'*40)
        self.assertEqual([x['status'] for x in record['references']], ['Packet only', 'Unresolved'])
        self.assertEqual(record['references'][0]['records'], [1])
        self.assertTrue(p.dashboard(self.index, dict(record=2))['record']['related'])
        self.assertEqual(len(p.dashboard(self.index, dict(flag='attribution'))['rows']), 3)
        self.assertEqual(len(p.dashboard(self.index, dict(term="%' OR 1 = 1"))['rows']), 0)
        for query in [dict(flag='true'), dict(record=999), dict(offset=-1), dict(scope='draft')]:
            with self.assertRaises(ValueError):
                p.dashboard(self.index, query)

    def test_read_only_and_tamper_checks(self):
        source_hash = sha256(self.archive.read_bytes()).hexdigest()
        self.build()
        self.assertEqual(source_hash, sha256(self.archive.read_bytes()).hexdigest())
        with self.assertRaises(FileExistsError):
            self.build()
        with closing(sqlite3.connect(self.index)) as db:
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("UPDATE record SET state='Approved'")
            db.execute("UPDATE record SET text='replaced'")
            db.commit()
        with self.assertRaises(ValueError):
            p.dashboard(self.index, {})
        with self.assertRaises(ValueError):
            p.verify(self.index)

    def test_reject_changed_bytes_and_wrong_branch(self):
        self.branch.write_bytes(self.other + b' ')
        with self.assertRaises(ValueError):
            self.build()
        self.assertFalse(self.index.exists())
        with self.assertRaises(ValueError):
            p.check_set(self.packets[:1])
        with self.assertRaises(ValueError):
            p.read_origin(self.root, None, 'branch', self.path, self.oid)

    @unittest.skipUnless(shutil.which('git'), 'Git is only needed to test local repository reads')
    def test_git_is_pinned_to_commit(self):
        def git(*args):
            return subprocess.check_output(['git', '-C', str(self.root), *args],
                                           stderr=subprocess.DEVNULL).decode().strip()
        git('init', '-q')
        (self.root / self.path).write_bytes(self.other)
        git('add', self.path)
        git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
            '-c', 'commit.gpgsign=false', 'commit', '-qm', 'Fixture')
        head = git('rev-parse', 'HEAD')
        (self.root / self.path).write_bytes(b'different working copy')
        self.assertEqual(p.read_origin(self.root, None, head, self.path, self.oid), self.other)



class PinnedSet(unittest.TestCase):
    def test_inventory_selection(self):
        manifest = p.inventory.read(p.inventory.RECEIPT)
        candidates = [r for r in manifest['other_packets'] if r[3] == 'absent path']
        self.assertEqual(len(candidates), 19)
        self.assertEqual(sum(r[6] for r in candidates), 20)
        self.assertEqual(manifest['audit']['packets']['files'], 44)
        path = p.inventory.HERE / 'protected/staging/packets.sqlite3'
        if path.is_file():
            counts = p.verify(path)
            self.assertEqual((counts['records'], counts['branch_analyses']), (1463, 20))
