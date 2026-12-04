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
        self.assertEqual({p.name for p in (ROOT/'.github/workflows').glob('*.yml')},{'cloud.yml','tests.yml','browser-preview.yml'})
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
