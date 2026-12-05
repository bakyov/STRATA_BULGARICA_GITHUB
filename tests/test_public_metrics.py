import json
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]
class PublicMetricsTest(unittest.TestCase):
    def test_external_indicators(self):
        d=json.loads((ROOT/'site/external-indicators.json').read_text(encoding='utf-8'))
        self.assertEqual(d['schema'],'strata.external-indicators/1')
        for m in d['metrics']:
            self.assertTrue(m['period'] and m['unit'] and m['values'])
            self.assertTrue(m['source_ids'])
            for k in m['source_ids']:
                self.assertTrue(d['sources'][k]['url'].startswith('https://'))
            if m.get('forecast'):
                self.assertIn('Прогноза',m['period'])
    def test_public_dashboard_no_internal_counters(self):
        s=(ROOT/'site/observatory.js').read_text(encoding='utf-8')
        home=s[s.index('function overview() {'):s.index('function topicsPage()')]
        for forbidden in ('activityChart(', 'riskParts(', 'forecastParts(', 'scenarioParts(', 'archiveCounts(', 'rows.length', 'sum(sp)'):
            self.assertNotIn(forbidden,home)
        self.assertIn("card('trade')",home)
        self.assertIn("card('energy-vote')",home)
        self.assertNotIn("'+pending+' без оценена вероятност",s)
