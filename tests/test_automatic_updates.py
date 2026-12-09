import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'engine'))
import mass_intelligence as mi
import monitors


class ReviewLaneTest(unittest.TestCase):
    def router(self, cls):
        with mock.patch.object(mi, 'strategic_key_budget', return_value=5.0):
            return cls('k', {}, lambda: None)

    def test_review_router_accepts_only_review_payloads(self):
        r = self.router(mi.ReviewRouter)
        self.assertTrue(r.admissible({'risk': {'id': 'energy'}, 'sources': [{'url': 'https://x'}]}))
        self.assertTrue(r.admissible({'forecast': {'id': 'f'}, 'source': 'text'}))
        self.assertFalse(r.admissible({'group': 'topic:energy', 'documents': [1]}))
        self.assertFalse(r.admissible({'risk': {'id': 'energy'}, 'sources': []}))

    def test_synthesis_lane_leaves_reserve_for_reviews(self):
        with mock.patch.dict(os.environ, {'STRATA_REVIEW_RESERVE_USD': '1'}):
            s = self.router(mi.StrategicRouter)
            v = self.router(mi.ReviewRouter)
            s.budget_remaining = v.budget_remaining = 0.8
            self.assertTrue(s.exhausted())
            self.assertFalse(v.exhausted())
            self.assertTrue(s.admissible({'group': 'topic:energy', 'documents': [1]}))
            self.assertFalse(v.admissible({'group': 'topic:energy', 'documents': [1]}))

    def test_pool_reports_exhaustion(self):
        a = self.router(mi.ReviewRouter)
        pool = mi.Pool(a)
        self.assertIsNone(pool.remaining)
        a.budget_remaining = 0
        self.assertEqual(pool.remaining, 0)

    def test_no_dispatch_without_keys(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {'STRATA_OPENROUTER_KEY': '', 'STRATA_STRATEGIC_KEY': ''}):
            self.assertIsNone(mi.review_pool(Path(d), 0))


class AnalysisSignalsTest(unittest.TestCase):
    def test_signals_use_routed_analyses_and_relevant_finding(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / 'site/data/mass').mkdir(parents=True)
            (root / 'site/data/analyses').mkdir(parents=True)
            doc = 'a' * 64
            syn = 'b' * 64
            (root / 'site/data/analysis-routing.json').write_text(json.dumps({'rows': [
                {'id': doc, 'risks': ['energy']}, {'id': syn, 'risks': ['energy']}]}))
            (root / 'site/data/mass/index.json').write_text(json.dumps({'entries': [
                {'id': doc, 'date': '2026-12-07', 'mass_type': 'document', 'source_url': 'https://example.org/a',
                 'title': 'Foreign title', 'finding_preview': ['Министърът откри изложба в столицата на страната.',
                                                              'Доставките на природен газ през „Турски поток“ са спрени за профилактика.']},
                {'id': syn, 'date': '2026-12-07', 'mass_type': 'synthesis', 'title': 'Сравнителен анализ',
                 'finding_preview': ['Сравнителен анализ на газовите доставки в региона на Югоизточна Европа.']}]}))
            (root / 'site/data/analyses/index.json').write_text(json.dumps({'entries': []}))
            rows = monitors.for_risk(monitors.analysis_signals(root).get('energy', []), ['газ', 'турски поток'])
            self.assertEqual(len(rows), 2)
            self.assertTrue(any(r['analysis_id'] == syn for r in rows))
            self.assertFalse(any('изложба' in r['title'] for r in rows))
            self.assertIn('Турски поток', rows[0]['title'])
            self.assertEqual(rows[0]['url'], 'https://example.org/a')
            merged = monitors.merge_signals(rows, [{'date': '2025-01-01', 'title': 'old', 'url': None}], asof='2026-12-08')
            self.assertEqual([r['date'] for r in merged], ['2026-12-07'] * 2)

    def test_unrelated_findings_are_not_signals(self):
        rows = [{'date': '2026-12-07', 'previews': ['Белгия и Молдова обсъждат двустранния диалог.'], 'url': None, 'origin': 'x', 'analysis_id': 'c'}]
        self.assertEqual(monitors.for_risk(rows, ['газ', 'енерг']), [])


class PartialSourcesTest(unittest.TestCase):
    def test_blocked_source_does_not_discard_bundle(self):
        import time
        import automatic_review as ar
        good = 'Официален текст. ' * 40
        def follow(url, allowed, seen):
            if 'blocked' in url:
                raise OSError('HTTP Error 403: Forbidden')
            return good
        urls = [{'url': 'https://example.org/blocked', 'title': 'b'}, {'url': 'https://example.org/ok', 'title': 'o'}]
        with mock.patch.object(mi, 'follow', side_effect=follow):
            bundle = ar.source_bundle(urls, {'example.org'}, {}, time.monotonic() + 10)
        self.assertEqual(len(bundle), 2)
        self.assertFalse(bundle[0]['available'])
        self.assertFalse(bundle[0]['complete'])
        self.assertTrue(bundle[1]['available'])
        # Retain still requires every source in full.
        self.assertFalse(all(s['complete'] for s in bundle))


if __name__ == '__main__':
    unittest.main()
