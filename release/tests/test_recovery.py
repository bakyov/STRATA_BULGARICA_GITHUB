"""Verify the shipped datasets and a separate installation. No owner credentials are used."""
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import analytics
import app
import archive_search
import backup
import intelligence
import lab
import packet_review
import rehearsal

STAGING = app.ROOT / 'protected' / 'staging'
REGISTER = ('an_objects', 'an_edges', 'an_history', 'an_raw', 'an_settings',
            'publications', 'publication_files')
LEDGER = tuple('lab_' + table for table in lab.TABLES)


def digests(db, tables):
    checks = {}
    for table in tables:
        h = sha256()
        for row in db.execute('SELECT * FROM ' + table + ' ORDER BY rowid'):
            h.update(repr(tuple(row)).encode('utf-8'))
        checks[table] = h.hexdigest()
    return checks


class Recovery(unittest.TestCase):
    def exercise(self, private):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(app, 'DB', folder / 'empty' / 'review.db'))
        if not private:
            # Even in a private installation the isolated run must not load a research packet.
            self.enterContext(patch.object(app, 'ROOT', folder))
        app.initialise(new_demo=not private)
        with closing(app.connect()) as db:
            prior = digests(db, REGISTER)
        app.initialise()
        with closing(app.connect()) as db, db:
            self.assertEqual(prior, digests(db, REGISTER))
            self.assertEqual(db.execute('SELECT count(*) FROM accounts').fetchone()[0], 0)
            for staff in (False, True):
                for i in range(1,21):
                    self.assertGreater(analytics.instrument(db, i, staff)['total'], 0)
            if private:
                self.assertEqual(archive_search.verify(STAGING / 'originals.sqlite3')['items'], 21743)
                self.assertEqual(packet_review.verify(STAGING / 'packets.sqlite3')['records'], 1463)
                self.assertEqual(intelligence.queue(db)['archive'], 29159)
            lab.replay(db)
            snapshot = digests(db, LEDGER)
            lab.replay(db)
            self.assertEqual(digests(db, LEDGER), snapshot)
            self.assertEqual(digests(db, REGISTER), prior)
            self.assertEqual(len(rehearsal.prepare(db)), 2)
            if private:
                report = lab.gaps(db)
                self.assertEqual((len(report['items']), report['with_references'], report['with_matches']),
                                 (71,71,2))
        archive, restored = folder / 'temporary.zip', folder / 'restored'
        backup.backup(archive)
        backup.restore(archive, restored)
        with closing(sqlite3.connect(restored / 'strata.sqlite3')) as db:
            self.assertEqual(digests(db, REGISTER + LEDGER), {**prior, **snapshot})
        if private:
            self.assertEqual(archive_search.verify(restored / 'protected/staging/originals.sqlite3')['jobs'],87)

    def test_isolated_register_replay_and_recovery(self):
        self.exercise(False)

    @unittest.skipUnless(STAGING.is_dir(), 'Requires the private owner distribution')
    def test_owner_distribution_at_the_recorded_checkpoint(self):
        self.exercise(True)
