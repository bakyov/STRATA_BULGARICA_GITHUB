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
        self.assertNotIn('frontEditionDevelopments(today)',home)
        self.assertIn('frontRiskInstrument(portfolio)',home)
        self.assertIn('portfolio=portfolioRows()',home)
        self.assertNotIn("card('trade')",home)
        self.assertNotIn("card('energy-vote')",home)
        self.assertNotIn("'+pending+' без оценена вероятност",s)

    def test_home_international_focus(self):
        s=(ROOT/'site/observatory.js').read_text(encoding='utf-8')
        home=s[s.index('function overview(){'):s.index('function topicsPage()')]
        self.assertNotIn('function legacyOverview()',s)
        self.assertNotIn('layout=legacy',home)
        self.assertNotIn('Предишен изглед',home)
        # Instrument-first layout retains the same assessment models and public links.
        self.assertNotIn('frontEditionDevelopments(today)',home)
        self.assertIn('frontRiskInstrument(portfolio)',home)
        self.assertIn('portfolio=portfolioRows()',home)
        self.assertIn('frontCurrentRisks()',home)
        self.assertIn('frontRisks().filter',s)
        self.assertIn('frontEditionWarning(current)',home)
        warning=s[s.index('function frontEditionWarning('):s.index('function frontEditionForecast(')]
        self.assertIn('warnLevel(lead)',warning)
        self.assertIn('sf-signal-steps',warning)
        self.assertNotIn('sf-warning-scale',warning)
        developments=s[s.index('function frontEditionDevelopments('):s.index('function frontEditionCorpus(')]
        self.assertIn('dayDistance(today,t.date)',developments)
        self.assertIn('used.has(event.monitor)',developments)
        self.assertIn('frontEditionForecast(portfolio)',home)
        self.assertIn('forecastRows(portfolio).length',home)
        self.assertIn('frontEditionWarning(current)',home)
        self.assertLess(home.index('frontArchitecture()'),home.index('sf-map'))
        self.assertIn('frontEditionCorpus()',home)
        self.assertIn('home-analytical-findings',home)
        self.assertIn('PCT_BANDS[m.likelihood]',s)
        corpus=s[s.index('function frontEditionCorpus()'):s.index('function frontRiskInstrument(')]
        # User-requested empirical scale is the sole public corpus counter.
        self.assertIn('D.catalogue_index?.unique_urls',corpus)
        self.assertIn('Number.isInteger(n)&&n>0',corpus)
        self.assertIn('Math.log10(n)',corpus)
        self.assertIn('не исторически растеж',corpus)
        for forbidden in ('analysisEntries()','premiumCorpus()','sf-metrics','documents_indexed','analysed_documents'):
            self.assertNotIn(forbidden,corpus)
        self.assertIn('catalogue.html',corpus)
        self.assertIn('analyses.html',corpus)
        self.assertIn('sf-mobile-nav',home)
        self.assertIn('ci.unique_urls',s)
        for sector in ('demography','education','poverty','digital','gdp','road'):
            self.assertNotIn("card('"+sector+"')",home)
        self.assertIn("P.get('focus')==='priority'?priorityRisks()",s)
        self.assertIn('dayDistance(today,event.date)',s)
        self.assertIn('dayDistance(t.date,today)<=30',s)
