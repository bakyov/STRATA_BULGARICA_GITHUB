import sqlite3, unittest, tempfile, gzip, json, os
from pathlib import Path
from unittest.mock import patch
import app, bridge, backup, analytics

class Transition(unittest.TestCase):
    def test_quality(self):
        with sqlite3.connect(':memory:') as db:
            db.row_factory=sqlite3.Row
            analytics.init(db,include_private=False)
            self.assertGreaterEqual(bridge.intake(db,bridge.HERE/'intake'),1)
            self.assertEqual(0,bridge.intake(db,bridge.HERE/'intake'))
            self.assertEqual(0,db.execute("SELECT count(*) FROM an_objects WHERE kind='Proposal' AND released=1").fetchone()[0])
            self.assertEqual(0,db.execute("SELECT count(*) FROM an_objects WHERE kind='Risk' AND v>1").fetchone()[0])
    def test_archive(self):
        with tempfile.TemporaryDirectory() as tmp,sqlite3.connect(':memory:') as db:
            db.row_factory=sqlite3.Row
            analytics.init(db,include_private=False)
            p=Path(tmp)/'index.gz'
            p.write_bytes(gzip.compress(b'{"id":"test","title":"Test","origin":"fixture"}\n'))
            p.with_suffix('.json').write_text(json.dumps({'index_sha256':bridge.sha(p.read_bytes())}))
            self.assertEqual(bridge.load_index(db,p),1)
            self.assertEqual(bridge.load_index(db,p),0)
            p.write_bytes(b'changed')
            with self.assertRaises(ValueError): bridge.load_index(db,p)
    def test_full_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            t=Path(tmp)
            with patch.object(app,'DB',t/'var'/'db.sqlite3'),patch.object(app,'ROOT',t):
                (t/'protected').mkdir()
                (t/'protected'/'test.txt').write_text('fixture')
                app.initialise()
                backup.backup(t/'data.zip')
                self.assertEqual(backup.restore(t/'data.zip',t/'staging'),2)
                with self.assertRaises(FileExistsError): backup.restore(t/'data.zip',t/'staging')
                self.assertEqual((t/'staging'/'protected'/'test.txt').read_text(),'fixture')
