"""Thematic coverage, evidence and separation from calibrated risk models."""
import json, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class ThematicAssessmentTests(unittest.TestCase):
    def test_all_topics_have_analytical_dossiers(self):
        cfg=json.loads((ROOT/'site/strategic-topics.json').read_text(encoding='utf-8'))
        d=json.loads((ROOT/'site/thematic-assessments.json').read_text(encoding='utf-8'))
        cases=d['cases']; topics={t['id']:t for t in cfg['topics']}
        self.assertEqual(len(cases),len(topics))
        self.assertEqual({c['id'] for c in cases},set(topics))
        self.assertEqual({x for c in cases for x in c['directions']},set(cfg['directions']))
        for c in cases:
            self.assertEqual(c['group'],topics[c['id']]['group'])
            self.assertEqual(c['directions'],topics[c['id']]['directions'])
            self.assertEqual(c['linked_monitors'],topics[c['id']]['monitors'])
            for k in ('risk','facts','analysis','implications','horizon','forecast','scenarios','indicators','response','source_ids'):
                self.assertTrue(c[k],(c['id'],k))
            self.assertIsNone(c['probability']);self.assertIsNone(c['impact'])
            self.assertEqual({s['type'] for s in c['scenarios']},{'adverse','continuity','improvement'})
            self.assertTrue(all(s['probability'] is None and s['condition'] for s in c['scenarios']))
            self.assertTrue(all(i['status']=='awaiting_series' for i in c['indicators']))
            self.assertTrue(all(s in d['sources'] for s in c['source_ids']))
            self.assertTrue(all(s in d['sources'] for f in c['facts'] for s in f['source_ids']))
        self.assertTrue(all(s['url'].startswith('https://') for s in d['sources'].values()))
    def test_integrated_views(self):
        js=(ROOT/'site/observatory.js').read_text(encoding='utf-8')
        for k in ('risk','warning','forecast','scenario','analysis'):
            self.assertIn("thematicModule('"+k+"')",js)
        self.assertIn('thematicDetail(thematicCase(t.id))',js)
