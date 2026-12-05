import sys, tempfile, sqlite3, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'engine'))
import github_cloud as cloud
class CloudTests(unittest.TestCase):
    def test_roundtrip_checkpoint(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); state=root/'checkpoint.sqlite'; source=cloud.restore(state,root/'one')
            with sqlite3.connect(source) as c:
                c.execute('create table t(x)');c.execute('insert into t values(42)')
            cloud.checkpoint(source,state)
            restored=cloud.restore(state,root/'two')
            with sqlite3.connect(restored) as c:self.assertEqual(c.execute('select x from t').fetchone()[0],42)
    def test_explicit_public_opt_in_and_single_scheduler(self):
        w=(ROOT/'.github/workflows/cloud.yml').read_text()
        for marker in ('STRATA_PUBLIC_OK', '!github.event.repository.private', 'cancel-in-progress: false', 'contents: write', 'actions/deploy-pages@v4'):
            self.assertIn(marker,w)
        workflows=list((ROOT/'.github/workflows').glob('*.yml'))
        self.assertEqual([p.name for p in workflows if 'schedule:' in p.read_text()],['cloud.yml'])
        for p in workflows:
            if p.name.startswith('openrouter-'):
                self.assertIn('contents: read',p.read_text())
                self.assertNotIn('contents: write',p.read_text())
        preview=(ROOT/'.github/workflows/browser-preview.yml').read_text()
        for forbidden in ('schedule:', 'contents: write', 'pages: write', 'id-token: write', 'actions/deploy-pages', 'git push'):
            self.assertNotIn(forbidden,preview)
        self.assertIn("branches: ['redesign/editorial-preview']",preview)
        self.assertIn('contents: read',preview)
    def test_collection_schedule_and_batch_bound(self):
        w=(ROOT/'.github/workflows/cloud.yml').read_text()
        for cron in ('2,17,32,47 0-2,4-23 * * *', '2,32,47 3 * * *', '17 3 * * *'):
            self.assertIn("- cron: '"+cron+"'",w)
        self.assertEqual(cloud.MAX_BATCH,96)
        self.assertEqual(cloud.MAX_DB,40*1024*1024)
    def test_input_path_rejects_traversal(self):
        with self.assertRaises(ValueError): cloud.input_path('../secret.json')

    def test_progress_uses_database_totals_not_snapshot_caps(self):
        with sqlite3.connect(':memory:') as c:
            c.executescript('CREATE TABLE jobs(status TEXT); CREATE TABLE evidence_notes(id TEXT); CREATE TABLE sources(id TEXT); CREATE TABLE changes(source TEXT, previous TEXT);')
            c.executemany('INSERT INTO jobs VALUES(?)',[('completed',)]*125+[('pending',)]*205)
            c.executemany('INSERT INTO evidence_notes VALUES(?)',[(str(i),) for i in range(150)])
            c.execute("INSERT INTO sources VALUES('s')")
            c.executemany('INSERT INTO changes VALUES(?,?)',[('s','old')]*110+[('s',None),('missing','old')])
            live={'analyses':[{}]*100,'pending':[{}]*200,'changes':[{}]*100,'knowledge':{'entities':{'BGR':{'claims':[{}]*100}}}}
            totals,visible=cloud.analytical_progress(c,live)
            self.assertEqual(totals,{'analyses':125,'pending_questions':205,'claims':150,'changes':110})
            self.assertEqual(visible,{'analyses':100,'pending_questions':200,'claims':100,'changes':100})
