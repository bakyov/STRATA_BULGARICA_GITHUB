"""Tests for the narrowed public snapshot and the new engine modules (STRATA observatory)."""
import json, shutil, sys, tempfile, unittest
from pathlib import Path
REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'engine'))
import actors, actor_issues, observatory, idealpoints, validate_positions, treaties_online, preflight, monitors, tools, intel

FILES = ['engine/actors.json', 'engine/api_sources.json', 'engine/intel.json', 'engine/tools.json', 'engine/monitors.json', 'engine/observatory_scope.json', 'engine/treaty_seed.json', 'engine/briefs.json', 'engine/treaty_watchlist.json',
         'site/data/practice.json', 'site/data/pro.json', 'site/data/doctrine.json']


def make_root(t):
    root = Path(t)
    for f in FILES:
        (root / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / f, root / f)
    return root


class TestSnapshot(unittest.TestCase):
    def build(self, mutate=None):
        with tempfile.TemporaryDirectory() as t:
            root = make_root(t)
            if mutate:
                mutate(root)
            return observatory.build(root)

    def test_review_activity_preserves_assessment_date(self):
        def ledger(root):
            (root / 'engine/assessment-review-receipts.json').write_text(json.dumps({
                'schema':'strata.assessment-receipts/1','receipts':[
                    {'risk_id':'black-sea','reviewed_at':'2026-12-08T05:45:00Z','outcome':'retain'},
                    {'risk_id':'black-sea','reviewed_at':'2026-12-07T05:45:00Z','outcome':'revised'},
                    {'risk_id':'black-sea','reviewed_at':'2026-12-09','outcome':'retain'}
                ]}))
        base=next(m for m in self.build()['analysis']['monitors'] if m['id']=='black-sea')
        updated=next(m for m in self.build(ledger)['analysis']['monitors'] if m['id']=='black-sea')
        self.assertEqual(updated['updated'],base['updated'])
        self.assertEqual(updated['score'],base['score'])
        self.assertEqual(updated['last_evidence_review'],{'date':'2026-12-08','outcome':'retain'})

    def test_scope_and_counts(self):
        o = self.build()
        self.assertEqual(len(o['scope']['entities']), 12)
        pc = o['party_counts']
        self.assertEqual((pc['BGR']['party'], pc['BGR']['of']), (10, 10))
        self.assertEqual((pc['USA']['party'], pc['USA']['signed_only']), (5, 4))
        self.assertEqual((pc['CHN']['party'], pc['RUS']['party'], pc['FRA']['party'], pc['GBR']['party'], pc['TUR']['party']), (8, 9, 9, 10, 7))
        self.assertEqual((pc['EUR']['party'], pc['EUR']['of']), (1, 1))

    def test_signature_only_has_no_consent_date(self):
        o = self.build()
        for x in o['treaties']['observations']:
            if x['action'] == 'signature_only':
                self.assertIsNone(x['date'], x['id'])
                self.assertTrue(x['signature'], x['id'])
            else:
                self.assertTrue(x['date'], x['id'])

    def test_russia_rome_notification_present(self):
        o = self.build()
        kinds = {(a['iso3'], a['instrument'], a['kind']) for a in o['treaties']['actions']}
        self.assertIn(('RUS', 'rome', 'notification_no_intention'), kinds)
        self.assertIn(('USA', 'rome', 'notification_no_intention'), kinds)

    def test_eu_only_where_open(self):
        o = self.build()
        eu = [x for x in o['treaties']['observations'] if x['iso3'] == 'EUR']
        self.assertEqual([x['instrument'] for x in eu], ['unclos'])

    def test_briefs_are_drafts_until_signed(self):
        def half_review(root):
            b = json.loads((root / 'engine/briefs.json').read_text())
            b['briefs'][0]['status'] = 'reviewed'  # no reviewer or date
            b['briefs'][1].update(status='reviewed', reviewed_by='Г. Бакьов', reviewed_on='2026-12-04')
            (root / 'engine/briefs.json').write_text(json.dumps(b, ensure_ascii=False))
        o = self.build(half_review)
        self.assertEqual([b['reviewed'] for b in o['briefs']][:2], [False, True])
        self.assertFalse(o['release']['public_ready'])

    def test_brief_template_complete(self):
        o = self.build()
        for b in o['briefs']:
            for k in preflight.TEMPLATE:
                self.assertTrue(b.get(k), (b['id'], k))
            self.assertTrue(b['qualification'].get('provisions'), b['id'])
        self.assertEqual(preflight.inspect_observatory(o), [])

    def test_documents_cleaned_and_scoped(self):
        o = self.build()
        text = json.dumps(o['documents'], ensure_ascii=False)
        self.assertNotIn('Виж „', text)
        self.assertNotIn(' — ', text)
        self.assertNotIn('Устав на ООН', text)
        ents = set(o['scope']['entities'])
        self.assertTrue(all(set(d['scope']) & ents for d in o['documents']))

    def test_no_model_dossiers_or_vectors_in_public_snapshot(self):
        o = self.build()
        text = json.dumps(o, ensure_ascii=False)
        self.assertNotIn('ChatGPT', json.dumps([o['briefs'], o['documents']], ensure_ascii=False))
        self.assertNotIn('Risk Monitor', text)
        self.assertEqual(len(o['analysis']['monitors']), 8)

    def test_preflight_rejects_model_text_and_incomplete_brief(self):
        o = self.build()
        o['briefs'][0]['fact'] = None
        o['documents'][0]['summary'] = 'ChatGPT — предварителен анализ'
        errs = preflight.inspect_observatory(o)
        self.assertTrue(any('lacks fact' in e for e in errs))
        self.assertTrue(any('model-generated' in e for e in errs))

    def test_gates_contact_and_user_tests(self):
        def ready(root):
            s = json.loads((root / 'engine/observatory_scope.json').read_text())
            s['author']['contact'] = 'strata@example.org'
            (root / 'engine/observatory_scope.json').write_text(json.dumps(s, ensure_ascii=False))
            (root / 'engine/user_tests.json').write_text(json.dumps({'sessions': [{'would_return': i < 3} for i in range(5)]}))
        g = {x['id']: x['passed'] for x in self.build(ready)['release']['gates']}
        self.assertTrue(g['contact']); self.assertTrue(g['users']); self.assertFalse(g['briefs'])

    def test_online_records_kept_apart(self):
        def online(root):
            (root / 'engine/treaty_online.json').write_text(json.dumps({'instruments': [{'id': 'cedaw', 'ref': 'IV-8', 'title': 'CEDAW', 'url': 'https://treaties.un.org/x'}],
                'observations': [{'id': 'cedaw:BGR', 'instrument': 'cedaw', 'iso3': 'BGR', 'signature': None, 'date': '1982-02-08', 'action': 'ratification', 'method': 'mtdsg_xml_auto'},
                                 {'id': 'vclt:BGR', 'instrument': 'vclt', 'iso3': 'BGR', 'signature': None, 'date': '1999-01-01', 'action': 'ratification'}], 'errors': []}))
        o = self.build(online)
        inst = {i['id']: i for i in o['treaties']['instruments']}
        self.assertTrue(inst['cedaw']['auto'])
        self.assertEqual(o['party_counts']['BGR']['of'], 10)  # auto instruments do not change verified counts
        vclt = [x for x in o['treaties']['observations'] if x['id'] == 'vclt:BGR'][0]
        self.assertEqual(vclt['date'], '1987-04-21')  # verified data wins


class TestIdealPoints(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.root = make_root(self.t.name); (self.root / 'site/data').mkdir(exist_ok=True)

    def tearDown(self):
        self.t.cleanup()

    def csv(self, header, rows):
        p = self.root / 'ip.csv'
        p.write_text(header + '\n' + '\n'.join(rows), encoding='utf-8')
        return p

    def test_import_and_alias(self):
        rows = [f'BGR,{s},{s / 100:.3f}' for s in range(40, 80)] + ['YUG,50,-0.5', 'XXX,50,1.0']
        o = idealpoints.run(self.csv('iso3c,session,IdealPointAll', rows), self.root)
        self.assertEqual(len(o['series']['BGR']), 40)
        self.assertEqual(o['series']['BGR'][0]['year'], 1985)
        self.assertIn('SRB', o['series']); self.assertNotIn('XXX', o['series'])

    def test_fail_closed(self):
        with self.assertRaises(idealpoints.SchemaError):
            idealpoints.run(self.csv('country,session,score', ['BGR,50,1']), self.root)
        with self.assertRaises(idealpoints.SchemaError):
            idealpoints.run(self.csv('iso3c,session,IdealPointAll', [f'BGR,{s},0.1' for s in range(1, 10)]), self.root)
        self.assertFalse((self.root / 'site/data/idealpoints.json').exists())

    def test_snapshot_uses_series(self):
        idealpoints.run(self.csv('iso3c,year,IdealPointAll', [f'BGR,{y},0.1' for y in range(1960, 2000)]), self.root)
        o = observatory.build(self.root)
        self.assertEqual(len(o['votes']['idealpoints']['series']['BGR']), 40)
        self.assertTrue({x['id']: x['passed'] for x in o['release']['gates']}['votes'])


class TestPositionValidation(unittest.TestCase):
    def test_metrics_and_status(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t); (root / 'engine/annotations').mkdir(parents=True); (root / 'site/data').mkdir(parents=True)
            self.assertEqual(validate_positions.run(root)['status'], 'not_started')
            (root / 'site/data/position-doc-1.json').write_text(json.dumps({'documents': [
                {'url': 'u1', 'body_sha256': 'a', 'claims': [{'stance': 'support', 'object_key': 'x'}, {'stance': 'oppose', 'object_key': 'y'}]},
                {'url': 'u2', 'body_sha256': 'b', 'claims': []}]}))
            gold = [{'url': 'u1', 'body_sha256': 'a', 'claims': [{'stance': 'support', 'object_key': 'X '}]},
                    {'url': 'u2', 'body_sha256': 'changed', 'claims': [{'stance': 'call', 'object_key': 'z'}]}]
            (root / 'engine/annotations/positions_gold.jsonl').write_text('\n'.join(json.dumps(g) for g in gold))
            r = validate_positions.run(root)
            self.assertEqual((r['tp'], r['fp'], r['fn'], r['documents'], r['stale_annotations']), (1, 1, 0, 1, 1))
            self.assertEqual(r['precision'], 0.5); self.assertEqual(r['status'], 'insufficient')


XML = """<Treaty><Participants>{}</Participants></Treaty>"""
ROW = '<Row><Entry>{}</Entry><Entry>{}</Entry><Entry>{}</Entry></Row>'


class TestTreatyAdapter(unittest.TestCase):
    def xml(self, bg_date='3 Jun 1991'):
        rows = [('Bulgaria', '31 May 1990', bg_date), ('Greece', '26 Jan 1990', '11 May 1993'), ('Romania', '', '18 Dec 1990 a'), ('Türkiye', '14 Sep 1990', '4 Apr 1995'),
                ('Serbia4', '', '12 Mar 2001 d'), ('North Macedonia', '', '2 Dec 1993 d'), ('United States of America', '16 Feb 1995', ''), ('Russian Federation', '26 Jan 1990', '16 Aug 1990'),
                ('China', '29 Aug 1990', '2 Mar 1992'), ('France', '26 Jan 1990', '7 Aug 1990'), ('European Union', '', '1 Apr 1998 c'), ('Narnia', '1 Jan 1990', '')]
        return XML.format(''.join(ROW.format(*r) for r in rows)).encode()

    def test_parse(self):
        r = treaties_online.parse_xml(self.xml())
        self.assertEqual(r['BGR'], {'signature': '1990-05-31', 'date': '1991-06-03', 'action': 'ratification'})
        self.assertEqual(r['ROU']['action'], 'accession'); self.assertEqual(r['SRB']['action'], 'succession')
        self.assertEqual(r['USA'], {'signature': '1995-02-16', 'date': None, 'action': 'signature_only'})
        self.assertEqual(r['EUR']['action'], 'formal_confirmation'); self.assertEqual(len(r), 11)

    def test_run_accepts_and_rejects(self):
        with tempfile.TemporaryDirectory() as t:
            root = make_root(t)
            w = {'treaties': [{'id': 'crc', 'ref': 'IV-11', 'title': 'CRC', 'url': 'https://treaties.un.org/a.pdf', 'xml': 'https://treaties.un.org/a.xml'}]}
            (root / 'engine/treaty_watchlist.json').write_text(json.dumps(w))
            ok = treaties_online.run(root, online=True, fetcher=lambda u: self.xml())
            self.assertEqual(ok['errors'], []); self.assertEqual(len(ok['observations']), 11)
            bad = treaties_online.run(root, online=True, fetcher=lambda u: self.xml('4 Jun 1991'))
            self.assertEqual(bad['observations'], []); self.assertIn('не съвпада', bad['errors'][0])
            off = treaties_online.run(root, online=False, fetcher=lambda u: self.fail('fetched offline'))
            self.assertEqual(off['observations'], [])

    def test_fetch_refuses_foreign_host(self):
        with self.assertRaises(treaties_online.AdapterError):
            treaties_online.fetch('https://example.org/x.xml')


class TestTerminology(unittest.TestCase):
    def test_public_texts(self):
        texts = ''.join((REPO / f).read_text(encoding='utf-8') for f in ['site/observatory.js', 'engine/briefs.json', 'engine/observatory_scope.json', 'engine/monitors.json', 'engine/tools.json', 'engine/intel.json'])
        # Deliberate user-approved bilingual panel label; other English usage remains forbidden.
        texts = texts.replace('Risk Monitor · Ключови рискове', '')
        for bad in ['ИИ', 'Risk Monitor', 'Правна рамка', 'правна рамка', 'правен въпрос', 'правни въпроси', 'меко право', 'правата на хората', ' — ', 'при БАН', 'Устав на ООН']:
            self.assertNotIn(bad, texts, bad)


class TestMonitors(unittest.TestCase):
    def src(self):
        return json.loads((REPO / 'engine/monitors.json').read_text(encoding='utf-8'))

    def build(self, mutate=None, asof=None):
        with tempfile.TemporaryDirectory() as t:
            root = make_root(t)
            if mutate:
                d = self.src(); mutate(d); (root / 'engine/monitors.json').write_text(json.dumps(d, ensure_ascii=False))
            (root / 'site/data/command.json').write_text(json.dumps({'records': [{'title': 'Атака с дронове срещу кораб в Черно море', 'date': '2026-11-20', 'url': 'https://example.org/a'}, {'title': 'Стар кораб в Черно море', 'date': '2020-01-01', 'url': 'https://example.org/b'}]}, ensure_ascii=False))
            return monitors.build_section(root, asof)

    def test_matrix_and_order(self):
        s = self.build()
        scores = [m['score'] for m in s['monitors']]
        self.assertEqual(scores, sorted(scores, reverse=True))
        bs = {m['id']: m for m in s['monitors']}['black-sea']
        self.assertEqual((bs['band'], bs['impact'], bs['likelihood_term']), (4, 4, 'вероятно'))
        self.assertTrue(all(1 <= m['band'] <= 5 for m in s['monitors']))

    def test_recommendations_cover_every_scenario(self):
        for m in self.src()['monitors']:
            self.assertEqual({r['scenario'] for r in m['law']['recommendations']}, {x['name'] for x in m['scenarios']}, m['id'])
        def drop(d):
            d['monitors'][0]['law']['recommendations'].pop()
        with self.assertRaises(monitors.MonitorError):
            self.build(drop)

    def test_recommendation_severity_and_steps(self):
        def bad(d):
            d['monitors'][0]['law']['recommendations'][0]['severity'] = 9
        with self.assertRaises(monitors.MonitorError):
            self.build(bad)
        def empty(d):
            d['monitors'][0]['law']['recommendations'][0]['prepare'] = []
        with self.assertRaises(monitors.MonitorError):
            self.build(empty)

    def test_signals_window_and_keywords(self):
        bs = {m['id']: m for m in self.build()['monitors']}['black-sea']
        titles = [g['title'] for g in bs['signals']]
        self.assertIn('Атака с дронове срещу кораб в Черно море', titles)
        self.assertNotIn('Стар кораб в Черно море', titles)

    def test_staleness(self):
        s = self.build(asof='2027-02-01')
        self.assertEqual(len(s['stale']), 8)
        self.assertEqual(self.build()['stale'], [])

    def test_calendar_only_future(self):
        s = self.build(asof='2027-06-01')
        self.assertTrue(all(c['date'] >= '2027-06-01' for c in s['calendar']))

    def test_rejects_fact_without_source(self):
        def bad(d): d['monitors'][0]['facts'][0]['source'] = 'missing'
        with self.assertRaises(monitors.MonitorError):
            self.build(bad)

    def test_rejects_invalid_scale(self):
        def bad(d): d['monitors'][1]['likelihood'] = 9
        with self.assertRaises(monitors.MonitorError):
            self.build(bad)

    def test_every_monitor_has_law_and_three_parts(self):
        for m in self.src()['monitors']:
            self.assertTrue(m['law']['provisions'], m['id'])
            self.assertGreaterEqual(len(m['indicators']), 2, m['id'])
            self.assertGreaterEqual(len(m['scenarios']), 2, m['id'])
            self.assertTrue(all(s['url'].startswith('https://') for s in m['sources']), m['id'])


class TestTools(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.root = make_root(self.t.name)
        self.o = observatory.build(self.root)

    def tearDown(self):
        self.t.cleanup()

    def test_section_present(self):
        tl = self.o['tools']
        self.assertCountEqual([d['id'] for d in tl['decisions']], ['sanctions','black-sea-response','north-macedonia','budget-correction'])
        budget = next(d for d in tl['decisions'] if d['id']=='budget-correction')
        self.assertEqual(budget['monitors'], ['fiscal'])
        self.assertEqual(len(budget['options']), 3)
        self.assertEqual(len(tl['whatif']), 7); self.assertEqual(len(tl['navigator']), 6)

    def test_ranking_and_sensitivity(self):
        d = {'options': [{'id': 'a', 'scores': {'x': 5, 'y': 1}}, {'id': 'b', 'scores': {'x': 1, 'y': 5}}]}
        self.assertEqual(tools.ranking(d, {'x': 3, 'y': 1})[0][1], 'a')
        lead, sens = tools.sensitivity(d, {'x': 3, 'y': 1})
        self.assertEqual(lead, 'a')
        self.assertEqual([f['weight'] for f in sens['y']], [4, 5])
        self.assertEqual([f['weight'] for f in sens['x']], [0])

    def test_default_leaders_are_consistent(self):
        w = {c['id']: c['weight'] for c in self.o['tools']['criteria']}
        for d in self.o['tools']['decisions']:
            self.assertEqual(d['default_leader'], tools.ranking(d, w)[0][1])

    def test_whatif_clamps_and_sets(self):
        mons = self.o['analysis']['monitors']
        st = tools.apply_whatif(mons, self.o['tools']['whatif'], {'strike-bg', 'veto', 'nm-amend'})
        self.assertEqual(st['black-sea'][:2], (7, 5))
        self.assertEqual(st['bg-orientation'][0], 7)
        self.assertEqual(st['north-macedonia'][0], 1)
        base = tools.apply_whatif(mons, self.o['tools']['whatif'], set())
        self.assertEqual(base['black-sea'][:2], (5, 4))

    def test_navigator_uses_treaty_data(self):
        nav = {n['id']: n for n in self.o['tools']['navigator']}
        ship = [x['text'] for x in nav['ship-attack']['bg_status']]
        self.assertIn('Ратификация', ship)
        self.assertTrue(any('чл. 287' in t for t in ship))
        self.assertEqual([x['date'] for x in nav['icc-request']['bg_status']], ['2002-04-11'])

    def test_validation_rejects_bad_scores(self):
        d = json.loads((self.root / 'engine/tools.json').read_text())
        d['decisions'][0]['options'][0]['scores']['law'] = 7
        (self.root / 'engine/tools.json').write_text(json.dumps(d, ensure_ascii=False))
        with self.assertRaises(tools.ToolError):
            observatory.build(self.root)


class TestIntel(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.root = make_root(self.t.name)
        self.o = observatory.build(self.root)

    def tearDown(self):
        self.t.cleanup()

    def test_source_grades(self):
        cl = json.loads((self.root / 'engine/intel.json').read_text())['source_classes']
        self.assertEqual(intel.source_grade('https://data.consilium.europa.eu/doc/x', cl)[0], 'A')
        self.assertEqual(intel.source_grade('https://www.bta.bg/en/news/1', cl)[0], 'B')
        self.assertEqual(intel.source_grade('https://example.org/a', cl)[0], 'C')
        srcs = {'a': {'url': 'https://www.bta.bg/1'}, 'b': {'url': 'https://www.reuters.com/2'}}
        self.assertEqual(intel.fact_grade({'sources': ['a', 'b']}, srcs, cl), 'B1')
        self.assertEqual(intel.fact_grade({'source': 'a'}, srcs, cl), 'B2')
        ag = {'AP': 'Асошиейтед прес'}
        self.assertEqual(intel.source_grade('https://www.example-paper.com/x', cl, 'AP', ag)[0], 'B')
        two = {'x': {'url': 'https://a.example.org/1', 'via': 'AP'}, 'y': {'url': 'https://b.example.org/2', 'via': 'AP'}}
        self.assertEqual(intel.fact_grade({'sources': ['x', 'y']}, two, cl, ag), 'B2')

    def test_every_fact_graded_and_warning_levels(self):
        for m in self.o['analysis']['monitors']:
            self.assertTrue(all(len(f['grade']) == 2 for f in m['facts']))
            self.assertIn(m['warning']['level'], (1, 2, 3, 4))
        self.assertEqual(self.o['intel']['national']['driver'], 'black-sea')

    def test_warning_rule(self):
        m = {'band': 2, 'impact': 3, 'indicators': [{'direction': 'up', 'status': 'observed'}, {'direction': 'up', 'status': 'not_observed'}, {'direction': 'down', 'status': 'partial'}]}
        self.assertEqual(intel.warning(m)[0], 3)
        m['indicators'][2]['status'] = 'observed'
        self.assertEqual(intel.warning(m)[0], 2)

    def test_ach_scores_ignore_non_diagnostic(self):
        case = {'hypotheses': [{'id': 'a'}, {'id': 'b'}], 'evidence': [
            {'ratings': {'a': 'I', 'b': 'I'}, 'grade': 'A1', 'diagnostic': False},
            {'ratings': {'a': 'C', 'b': 'II'}, 'grade': 'C3', 'diagnostic': True}]}
        self.assertEqual(intel.ach_scores(case), {'a': 0.0, 'b': 1.6})
        ach = self.o['intel']['ach'][0]
        self.assertEqual(min(ach['scores'], key=ach['scores'].get), 'h1')
        self.assertGreater(ach['scores']['h3'], ach['scores']['h1'])

    def test_missing_direction_rejected(self):
        d = json.loads((self.root / 'engine/monitors.json').read_text())
        del d['monitors'][0]['indicators'][0]['direction']
        (self.root / 'engine/monitors.json').write_text(json.dumps(d, ensure_ascii=False))
        with self.assertRaises(intel.IntelError):
            observatory.build(self.root)


if __name__ == '__main__':
    unittest.main()


class TestActorRegistry(unittest.TestCase):
    def setUp(self):
        self.reg = actors.load(REPO)
        self.iso = {c['iso3'] for c in json.loads((REPO / 'engine/countries.json').read_text(encoding='utf-8'))}

    def test_registry_is_valid(self):
        self.assertEqual(actors.validate(self.reg, self.iso), [])

    def test_requested_actors_present(self):
        ids = {a['id'] for a in self.reg['actors']}
        for k in ('SAU', 'ARE', 'QAT', 'KWT', 'OMN', 'BHR', 'IRN', 'IRQ', 'DEU', 'ITA', 'TUR', 'UN', 'COE', 'OECD', 'BRICS', 'EUR', 'OSCE', 'ASEAN', 'NATO'):
            self.assertIn(k, ids)

    def test_validation_catches_defects(self):
        bad = json.loads(json.dumps(self.reg))
        bad['actors'][1]['sources'][0]['url'] = 'http://x.example'
        bad['actors'][2]['sources'][0]['status'] = 'done'
        bad['actors'].append(dict(bad['actors'][1]))
        e = ' '.join(actors.validate(bad, self.iso))
        self.assertIn('не е https', e)
        self.assertIn('непознато състояние', e)
        self.assertIn('повтарящ се идентификатор', e)

    def test_snapshot_carries_coverage(self):
        o = actors.build_section(REPO)
        self.assertEqual(o['totals']['actors'], len(self.reg['actors']))
        self.assertTrue(all('coverage' in a for a in o['actors']))


RSS = '''<?xml version="1.0"?><rss version="2.0"><channel><title>t</title>
<item><title>Заседание на Съвета по енергетика и газ</title><link>/news/1</link><pubDate>Wed, 02 Dec 2026 10:00:00 GMT</pubDate><description>&lt;p&gt;Обсъдени са доставките на LNG.&lt;/p&gt;</description></item>
<item><title>Друго съобщение</title><link>/news/2</link><pubDate>Tue, 01 Dec 2026 10:00:00 GMT</pubDate></item></channel></rss>'''.encode('utf-8')
ATOM = '<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Atom запис</title><link rel="alternate" href="https://x.example/a"/><updated>2026-12-01T10:00:00Z</updated><summary>Кратко</summary></entry></feed>'.encode('utf-8')
HOME = b'<html><head><link rel="alternate" type="application/rss+xml" href="/feed.xml"></head><body>x</body></html>'


class TestActorWatch(unittest.TestCase):
    def setUp(self):
        import actor_watch
        self.w = actor_watch
        self.saved = (actor_watch.fetch_ex_fn, actor_watch.allowed, actor_watch.certs)
        actor_watch.certs = lambda host: 200

    def tearDown(self):
        self.w.fetch_ex_fn, self.w.allowed, self.w.certs = self.saved

    def src(self):
        return {'pillar': 'statements', 'name': 'x', 'url': 'https://x.example/', 'kind': 'site'}

    def test_feed_parsing_and_excerpt(self):
        rows = self.w.parse_feed(RSS, 'https://x.example/')
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]['url'], 'https://x.example/news/1')
        self.assertNotIn('<', rows[0]['excerpt'])
        self.assertLessEqual(len(self.w.clean('а' * 500, 240)), 240)
        self.assertEqual(self.w.parse_feed(ATOM, 'https://x.example/')[0]['title'], 'Atom запис')

    def test_feed_discovery(self):
        self.assertEqual(self.w.discover_feed(HOME.decode(), 'https://x.example/'), 'https://x.example/feed.xml')
        self.assertEqual(self.w.discover_feed('<html></html>', 'https://x.example/'), '')

    def test_health_states_and_failure_counter(self):
        src = self.src()
        self.w.allowed = lambda u: True
        self.w.fetch_ex_fn = lambda u: (HOME, u)
        ok = self.w.check(src)
        self.assertEqual((ok['state'], ok['fails'], ok['feed']), ('ok', 0, 'https://x.example/feed.xml'))
        from urllib.error import HTTPError
        def deny(u):
            raise HTTPError(u, 403, 'Forbidden', {}, None)
        self.w.fetch_ex_fn = deny
        b1 = self.w.check(src, ok)
        b2 = self.w.check(src, b1)
        self.assertEqual((b1['state'], b2['fails']), ('blocked', 2))
        self.assertEqual(b2['feed'], 'https://x.example/feed.xml')
        self.w.allowed = lambda u: False
        self.assertEqual(self.w.check(src)['state'], 'robots')
        def slow(u):
            raise TimeoutError('timed out')
        self.w.allowed = lambda u: True
        self.w.fetch_ex_fn = slow
        self.assertEqual(self.w.check(src)['state'], 'unreachable')

    def test_budget_exhaustion_is_not_a_source_failure(self):
        self.w.allowed = lambda u: True
        def budget(u):
            raise TimeoutError('run time budget exhausted; resume next run')
        self.w.fetch_ex_fn = budget
        with self.assertRaises(TimeoutError):
            self.w.check(self.src())

    def test_redirect_to_other_host_is_flagged(self):
        self.w.allowed = lambda u: True
        self.w.fetch_ex_fn = lambda u: (HOME, 'https://new-domain.example/')
        r = self.w.check(self.src())
        self.assertIn('moved', r['warn'])
        self.assertEqual(r['final'], 'new-domain.example')

    def test_certificate_warnings(self):
        self.w.allowed = lambda u: True
        self.w.fetch_ex_fn = lambda u: (HOME, u)
        self.w.certs = lambda h: 5
        self.assertIn('cert_expiring', self.w.check(self.src())['warn'])
        self.w.certs = lambda h: -1
        self.assertIn('cert_invalid', self.w.check(self.src())['warn'])
        self.w.certs = lambda h: None
        self.assertEqual(self.w.check(self.src())['warn'], [])

    def test_certificate_checked_once_per_host(self):
        calls = []
        self.w.certs = lambda h: calls.append(h) or 200
        self.w.allowed = lambda u: True
        self.w.fetch_ex_fn = lambda u: (HOME, u)
        hosts = {}
        self.w.check(self.src(), None, hosts)
        self.w.check(self.src(), None, hosts)
        self.assertEqual(calls, ['x.example'])

    def test_page_change_detection_ignores_scripts(self):
        self.w.allowed = lambda u: True
        pages = [b'<html><body>A<script>var t=1</script></body></html>', b'<html><body>A<script>var t=2</script></body></html>', b'<html><body>B</body></html>']
        recs, prev = [], None
        for p in pages:
            self.w.fetch_ex_fn = lambda u, p=p: (p, u)
            prev = self.w.check(self.src(), prev)
            recs.append(prev)
        self.assertEqual(recs[1]['changed'], '')
        self.assertNotEqual(recs[2]['changed'], '')

    def test_harvest_flags_stale_empty_and_future_feeds(self):
        a = {'id': 'DEU', 'tier': 'A'}
        today = dt.datetime(2026, 12, 4, tzinfo=dt.timezone.utc)
        rec = {'feed': 'https://x.example/feed.xml', 'state': 'ok'}
        self.w.allowed = lambda u: True
        def feed(date):
            return ('<rss><channel><item><title>Т</title><link>/a</link><pubDate>%s</pubDate></item></channel></rss>' % date).encode()
        self.w.fetch_ex_fn = lambda u: (feed('Mon, 01 Jan 2024 10:00:00 GMT'), u)
        rows, st, warn = self.w.harvest(self.src(), a, rec, {}, today)
        self.assertIn('stale_feed', warn)
        self.w.fetch_ex_fn = lambda u: (feed('Mon, 01 Mar 2027 10:00:00 GMT'), u)
        rows, st, warn = self.w.harvest(self.src(), a, rec, {}, today)
        self.assertEqual(rows, [])
        self.assertIn('future_dates', warn)
        self.w.fetch_ex_fn = lambda u: (b'<rss><channel></channel></rss>', u)
        self.assertEqual(self.w.harvest(self.src(), a, rec, {}, today)[2], ['empty_feed'])

    def test_topic_tagging(self):
        topics = json.loads((REPO / 'engine/actor_topics.json').read_text(encoding='utf-8'))['monitors']
        mons = {m['id'] for m in json.loads((REPO / 'engine/monitors.json').read_text(encoding='utf-8'))['monitors']}
        self.assertTrue(set(topics) <= mons)
        self.assertIn('energy', self.w.tag(topics, 'Доставки на LNG и газопровод'))
        self.assertEqual(self.w.tag(topics, 'Спортни новини'), [])

    def test_workflow_runs_hourly_with_issue_reporting(self):
        wf = (REPO / 'docs/legacy-workflows/actors.yml').read_text(encoding='utf-8')
        for s in ('engine/actor_watch.py', "cron: '7 * * * *'", 'issues: write', 'strata-engine', 'engine/preflight.py', 'warnings'):
            self.assertIn(s, wf)

    def test_schedule_is_staggered_and_every_source_gets_a_slot(self):
        a = {'tier': 'A'}
        b = {'tier': 'B'}
        keys = ['K%d' % i for i in range(60)]
        ok = {'fails': 0, 'checked': '2026-12-04T00:00:00+00:00'}
        for actor, period in ((a, 6), (b, 24)):
            for k in keys:
                hits = [h for h in range(24) if self.w.check_due(actor, k, ok, h)]
                self.assertEqual(len(hits), 24 // period)
            per_hour = [sum(self.w.check_due(actor, k, ok, h) for k in keys) for h in range(24)]
            self.assertLess(max(per_hour), len(keys))
        self.assertTrue(self.w.check_due(a, 'K1', None, 5))
        self.assertTrue(self.w.check_due(a, 'K1', {'fails': 2}, 5))
        self.assertTrue(self.w.check_due(a, 'K1', dict(ok, checked='x'), 7, age_hours=13))
        self.assertTrue(self.w.harvest_due(a, 17))
        self.assertFalse(self.w.harvest_due(b, 17))
        self.assertTrue(self.w.harvest_due(b, self.w.B_HOUR_UTC))
        self.assertFalse(self.w.harvest_due({'tier': 'C'}, 3))

    def test_merge_dedupes_and_caps(self):
        n = lambda i, d: {'id': f'i{i}', 'actor': 'DEU', 'date': d, 'seen': d, 'title': 't', 'url': 'u'}
        old = [n(i, '2026-11-%02d' % (i % 28 + 1)) for i in range(70)]
        merged = self.w.merge(old, [n(27, '2026-11-28'), n(999, '2026-12-03')])
        self.assertEqual(len([i for i in merged if i['id'] == 'i27']), 1)
        self.assertLessEqual(len(merged), self.w.KEEP_PER_ACTOR)
        self.assertEqual(merged[0]['id'], 'i999')

    def test_alerts_separate_failures_from_warnings(self):
        reg = {'actors': [{'id': 'DEU', 'short': 'Германия'}]}
        h = {'DEU|law|https://a.example': {'state': 'unreachable', 'fails': 3, 'since': 'x'},
             'DEU|exec|https://b.example': {'state': 'ok', 'fails': 0, 'warn': ['slow'], 'harvest_warn': ['stale_feed']},
             'DEU|media|https://c.example': {'state': 'ok', 'fails': 0}}
        rows, warns = self.w.alerts(h, reg)
        self.assertEqual([r['url'] for r in rows], ['https://a.example'])
        self.assertEqual(warns[0]['warn'], ['slow', 'stale_feed'])
        self.assertEqual(len(warns), 1)

    def test_end_to_end_run_with_offline_fixtures(self):
        with tempfile.TemporaryDirectory() as t:
            root = make_root(t)
            (root / 'engine/actor_topics.json').write_text((REPO / 'engine/actor_topics.json').read_text(encoding='utf-8'), encoding='utf-8')
            self.w.allowed = lambda u: True
            self.w.fetch_ex_fn = lambda u: (RSS if u.endswith('feed.xml') else HOME, u)
            stats = self.w.run(root, lane='scheduled', budget=5, only={'DEU'})
            self.assertGreater(stats['checked'], 0)
            self.assertGreater(stats['new'], 0)
            items = json.loads((root / 'site/data/actor_items.json').read_text(encoding='utf-8'))
            self.assertTrue(all(i['actor'] == 'DEU' for i in items))
            snap = actors.build_section(root)
            deu = [a for a in snap['actors'] if a['id'] == 'DEU'][0]
            self.assertTrue(deu['latest'])
            self.assertGreater(snap['live']['ok'], 0)
            self.assertEqual(snap['alerts'], [])
            self.assertTrue(any(s['health'] and 'warn' in s['health'] for s in deu['sources']))

    def test_scheduled_run_checks_only_due_sources(self):
        with tempfile.TemporaryDirectory() as t:
            root = make_root(t)
            (root / 'engine/actor_topics.json').write_text((REPO / 'engine/actor_topics.json').read_text(encoding='utf-8'), encoding='utf-8')
            self.w.allowed = lambda u: True
            self.w.fetch_ex_fn = lambda u: (HOME, u)
            first = self.w.run(root, lane='health', budget=5)
            second = self.w.run(root, lane='scheduled', budget=5, today=dt.datetime.now(dt.timezone.utc))
            self.assertGreater(first['checked'], 100)
            self.assertLess(second['checked'], first['checked'] // 2)
            self.assertGreater(second['skipped'], 0)

    def test_preflight_rejects_bad_actor_data(self):
        good = preflight.inspect_actor_data({'actor_items.json': [{'id': 'a', 'actor': 'DEU', 'url': 'https://x.example/a', 'date': '2026-12-01', 'excerpt': 'к'}]})
        self.assertEqual(good, [])
        bad = preflight.inspect_actor_data({'actor_items.json': [{'id': 'a', 'actor': 'ZZZ', 'url': 'x', 'date': '2999-01-01', 'excerpt': 'к' * 300}], 'actor_health.json': {'DEU|law|u': {'state': 'weird'}}})
        self.assertGreaterEqual(len(bad), 4)


import datetime as dt


class TestActorIssues(unittest.TestCase):
    def setUp(self):
        import actor_issues
        self.i = actor_issues

    def test_plan_opens_updates_and_closes(self):
        rows = [{'name': 'Германия', 'pillar': 'law', 'url': 'https://a.example', 'state': 'unreachable', 'fails': 3, 'error': ''}]
        self.assertEqual(self.i.plan('T', rows, 'b', {})[0], 'create')
        self.assertEqual(self.i.plan('T', rows, 'b', {'T': 7})[:2], ('edit', 7))
        self.assertEqual(self.i.plan('T', [], 'b', {'T': 7})[0], 'close')
        self.assertEqual(self.i.plan('T', [], 'b', {})[0], None)

    def test_bodies_are_in_bulgarian_and_complete(self):
        self.assertIn('https://a.example', self.i.body_fail([{'name': 'Германия', 'pillar': 'law', 'url': 'https://a.example', 'state': 'unreachable', 'fails': 3}]))
        self.assertIn('емисията е остаряла', self.i.body_warn([{'name': 'Германия', 'pillar': 'law', 'url': 'https://a.example', 'warn': ['stale_feed']}]))

    def test_heartbeat_age(self):
        now = dt.datetime(2026, 12, 4, 12, tzinfo=dt.timezone.utc)
        self.assertAlmostEqual(self.i.hours_since('2026-12-04T09:00:00+00:00', now), 3.0)
        self.assertGreater(self.i.hours_since('2026-12-03T09:00:00+00:00', now), 5)

    def test_watchdog_workflow(self):
        wf = (REPO / 'docs/legacy-workflows/watchdog.yml').read_text(encoding='utf-8')
        self.assertIn('actor_issues.py --heartbeat', wf)


class TestApiRegistry(unittest.TestCase):
    def setUp(self):
        import actor_watch
        self.w = actor_watch
        self.reg = actors.load_apis(REPO)
        self.ids = {a['id'] for a in actors.load(REPO)['actors']}
        self.saved = actor_watch.fetch_ex_fn

    def tearDown(self):
        self.w.fetch_ex_fn = self.saved

    def api(self, i):
        return [a for a in self.reg['apis'] if a['id'] == i][0]

    def test_registry_valid_and_key_hygiene(self):
        self.assertEqual(actors.validate_apis(self.reg, self.ids), [])
        for a in self.reg['apis']:
            self.assertNotIn('api_key=', a['probe'])
            if a['auth'] != 'none':
                self.assertTrue(a['secret'].isupper())

    def test_confirmed_apis_carry_a_source(self):
        confirmed = [a for a in self.reg['apis'] if a['verified']]
        self.assertGreaterEqual(len(confirmed), 15)
        self.assertTrue(all(a['verified_via'].startswith('https://') for a in confirmed))
        for i in ('cellar', 'eurostat', 'ep-open-data', 'sejm', 'federal-register', 'legislation-uk', 'congress-gov', 'bundestag-dip', 'gdelt-doc', 'comtrade', 'reliefweb', 'opensanctions', 'ipu-parline'):
            self.assertTrue(self.api(i)['verified'], i)

    def test_validation_catches_defects(self):
        bad = json.loads(json.dumps(self.reg))
        bad['apis'][0]['base'] = 'http://x.example'
        bad['apis'][1]['auth'] = 'oauth'
        bad['apis'][2]['actors'] = ['ZZZ']
        k = [a for a in bad['apis'] if a['auth'] == 'key'][0]
        k['secret'] = ''
        e = ' '.join(actors.validate_apis(bad, self.ids))
        for s in ('не е https', 'непознат вид на достъп', 'непознати субекти', 'липсва име на тайна'):
            self.assertIn(s, e)

    def test_probe_without_key_is_skipped_not_failed(self):
        r = self.w.probe_api(self.api('congress-gov'), None, env={})
        self.assertEqual((r['state'], r['fails']), ('needs_key', 0))
        self.assertEqual(self.w.probe_api(self.api('comtrade'), None, env={})['state'], 'no_probe')

    def test_probe_sends_key_but_never_stores_it(self):
        seen = []
        self.w.fetch_ex_fn = lambda u: (seen.append(u) or b'{"bills": []}', u)
        r = self.w.probe_api(self.api('congress-gov'), None, env={'CONGRESS_API_KEY': 'SECRET123'})
        self.assertTrue(seen[0].endswith('api_key=SECRET123'))
        self.assertNotIn('SECRET123', json.dumps(r))
        def boom(u):
            raise OSError('failed for ' + u)
        self.w.fetch_ex_fn = boom
        r = self.w.probe_api(self.api('congress-gov'), None, env={'CONGRESS_API_KEY': 'SECRET123'})
        self.assertNotIn('SECRET123', json.dumps(r))
        self.assertEqual(r['state'], 'unreachable')

    def test_probe_detects_wrong_content_and_counts_failures(self):
        self.w.fetch_ex_fn = lambda u: (b'<html>maintenance</html>', u)
        a = self.api('federal-register')
        r1 = self.w.probe_api(a)
        r2 = self.w.probe_api(a, r1)
        self.assertEqual((r1['state'], r2['fails']), ('unexpected', 2))
        self.w.fetch_ex_fn = lambda u: (b'{"results": []}', u)
        r3 = self.w.probe_api(a, r2)
        self.assertEqual((r3['state'], r3['fails']), ('ok', 0))

    def test_api_failures_reach_the_alert_list(self):
        h = {'federal-register': {'state': 'unreachable', 'fails': 3, 'since': 'x', 'error': ''}, 'cellar': {'state': 'ok', 'fails': 0}}
        rows, _ = self.w.alerts({}, {'actors': []}, h, self.reg['apis'])
        self.assertEqual([r['pillar'] for r in rows], ['API'])

    def test_snapshot_exposes_apis_with_health(self):
        s = actors.build_section(REPO)
        self.assertEqual(len(s['apis']), len(self.reg['apis']))
        self.assertIn('health', s['apis'][0])

    def test_workflow_passes_secrets(self):
        wf = (REPO / 'docs/legacy-workflows/actors.yml').read_text(encoding='utf-8')
        for a in self.reg['apis']:
            if a['secret']:
                self.assertIn('secrets.' + a['secret'], wf)
