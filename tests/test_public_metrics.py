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
        home=s[s.index('function overview(){'):s.index('function topicsPage()')]
        for forbidden in ('activityChart(', 'riskParts(', 'forecastParts(', 'scenarioParts(', 'archiveCounts(', 'rows.length', 'sum(sp)'):
            self.assertNotIn(forbidden,home)
        self.assertIn('priorityDevelopments()',home)
        self.assertNotIn("card('trade')",home)
        self.assertNotIn("card('energy-vote')",home)
        self.assertNotIn("'+pending+' без оценена вероятност",s)

    def test_home_international_focus(self):
        s=(ROOT/'site/observatory.js').read_text(encoding='utf-8')
        home=s[s.index('function overview(){'):s.index('function topicsPage()')]
        # The former instrument grid remains available as an explicit legacy view.
        legacy=s[s.index('function legacyOverview(){'):s.index('function frontEditionMap()')]
        self.assertIn('selected=priorityDevelopments()',legacy)
        self.assertIn('directionBoard(rated,5)',legacy)
        self.assertIn('frontRiskTable(rated)',legacy)
        self.assertIn('frontForecast(current',legacy)
        self.assertIn('premiumCorpus()',legacy)
        # The compact public frontpage uses the same evidence and assessment models.
        self.assertIn("P.get('layout')==='legacy'",home)
        self.assertIn('priorityDevelopments()',home)
        self.assertIn('frontRisks()',home)
        self.assertIn('frontEditionWarning(current)',home)
        self.assertIn('frontEditionForecast(current)',home)
        self.assertIn('frontEditionCorpus()',home)
        self.assertIn('home-analytical-findings',home)
        self.assertIn('PCT_BANDS[forecast.likelihood]',s)
        self.assertIn('premiumCorpus()',s[s.index('function frontEditionCorpus()'):s.index('function overview(){')])
        self.assertIn('ci.unique_urls',s)
        for sector in ('demography','education','poverty','digital','gdp','road'):
            self.assertNotIn("card('"+sector+"')",home)
        self.assertIn("P.get('focus')==='priority'?priorityRisks()",s)
        self.assertIn('dayDistance(today,event.date)',s)
        self.assertIn('dayDistance(t.date,today)<=30',s)
