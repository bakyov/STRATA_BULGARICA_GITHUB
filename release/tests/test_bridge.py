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

class HistoricalPack(unittest.TestCase):
    def test_graph(self):
        path=bridge.HERE/'protected'/'historical.json'
        if not path.exists():
            self.skipTest('Historical collection is private')
        with sqlite3.connect(':memory:') as db:
            db.row_factory=sqlite3.Row
            analytics.init(db)
            bridge.run(db,path.parent/'index')
            self.assertEqual(0,bridge.run(db,path.parent/'index')['indexed'])
            self.assertEqual(36,analytics.instrument(db,7,True)['total'])
            self.assertEqual(2,analytics.instrument(db,7,False)['total'])
            self.assertEqual(30,analytics.instrument(db,11,True)['total'])
            self.assertIsNone(analytics.instrument(db,11,True)['performance']['mean_brier'])
            self.assertEqual('Yes',analytics.record(db,'PR-H-F-event-fiscal',True)['details']['Outcome'])
            self.assertIsNone(db.execute('SELECT dst FROM an_edges LEFT JOIN an_objects ON dst=id WHERE id IS NULL').fetchone())
            self.assertEqual(107,db.execute("SELECT COUNT(*) FROM an_objects WHERE id LIKE 'PR-H-NOTE-%'").fetchone()[0])
            self.assertEqual(0,db.execute("SELECT COUNT(*) FROM an_objects WHERE id LIKE 'PR-H-%' AND released=1").fetchone()[0])
