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
        self.assertIn('priorityDevelopments()',home)
        self.assertNotIn("card('trade')",home)
        self.assertNotIn("card('energy-vote')",home)
        self.assertNotIn("'+pending+' без оценена вероятност",s)

    def test_home_international_focus(self):
        s=(ROOT/'site/observatory.js').read_text(encoding='utf-8')
        home=s[s.index('function overview() {'):s.index('function topicsPage()')]
        self.assertIn('selected=priorityDevelopments()',home)
        self.assertIn('directionBoard(rated,4)',home)
        self.assertIn('frontRiskTable(rated)',home)
        self.assertIn('frontForecast(rated',home)
        self.assertIn('empiricalScale()',home)
        self.assertIn('D.catalogue_index?.unique_urls',s)
        for sector in ('demography','education','poverty','digital','gdp','road'):
            self.assertNotIn("card('"+sector+"')",home)
        self.assertIn("P.get('focus')==='priority'?priorityRisks()",s)
        self.assertIn('dayDistance(today,event.date)',s)
        self.assertIn('dayDistance(t.date,today)<=30',s)
