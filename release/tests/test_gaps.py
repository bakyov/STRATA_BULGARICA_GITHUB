"""Private, read-only gap register. All added records live in a disposable demo."""
from contextlib import closing
from datetime import date, timedelta
import review_export
import json
import unittest

import analytics
import app
import intelligence
import lab
if __package__:
    from . import test_lab as fixtures
else:
    import test_lab as fixtures


def add(db, key, kind='Claim', links=(), url=''):
    item = analytics._base(key, kind, 'Staff file ' + key, 'Restricted description',
                           'Pending review', links, url=url, released=False)
    analytics._write(db, item, 'Editor', 'Isolated gap fixture.')


class EvidenceGaps(unittest.TestCase):
    setUp = fixtures.LabAPI.setUp
    sign_in = fixtures.LabAPI.sign_in

    def test_staff_access_only_and_private_staging_disabled_in_demo(self):
        self.assertEqual(self.c.get('/api/gaps').status_code, 401)
        with closing(app.connect()) as db, db:
            add(db, 'GAP-PRIVATE')
        self.sign_in('member')
        for path in ('gaps', 'originals', 'packets', 'countercheck?mode=opportunities'):
            response = self.c.get('/api/' + path)
            self.assertEqual(response.status_code, 403)
            self.assertNotIn('GAP-PRIVATE', response.text)
        for role in ('analyst', 'editor', 'owner'):
            self.sign_in(role)
            response = self.c.get('/api/gaps')
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers['cache-control'], 'no-store')
            self.assertEqual(response.json()['items'][0]['id'], 'GAP-PRIVATE')
            for path in ('originals', 'packets'):
                self.assertEqual(self.c.get('/api/' + path).status_code, 403)
            self.assertNotIn(self.c.post('/api/gaps', json={}).status_code, (200, 201))
        with closing(app.connect()) as db, db:
            db.execute("UPDATE accounts SET enabled=0 WHERE role=?", (app.ADMIN,))
        self.assertEqual(self.c.get('/api/gaps').status_code, 403)

    def test_document_match_is_a_lead_and_keeps_original_trace_unchanged(self):
        case = json.loads((lab.HERE/'casebook'/'schengen.json').read_bytes())
        meta = next(d for d in case['documents'] if d['file']=='decision.txt')
        raw = (lab.HERE/'casebook'/meta['file']).read_bytes()
        with closing(app.connect()) as db, db:
            self.assertEqual(lab.gaps(db)['items'], [])
            # Two locators point at one official instrument. An unrelated file has no URL.
            add(db, 'GAP-D1', 'Document', ['E-EDP'], meta['url'] + '/pdf#page=1')
            add(db, 'GAP-D2', 'Document', url=meta['url'] + '?utm_source=fixture')
            add(db, 'GAP-MATCH', links=['GAP-D1', 'GAP-D2'])
            add(db, 'GAP-LOCATOR', url='https://example.invalid/another')
            add(db, 'GAP-NONE')
            add(db, 'GAP-SUPPORTED', links=['E-EDP'])
            before = intelligence.trace(db, 'GAP-MATCH', True)
            self.assertFalse(before['evidence'])
            self.assertEqual(lab.gaps(db)['with_matches'], 0)
            source = lab.ingest(db, raw, meta['file'], meta, 'Analyst')
            writes = db.total_changes
            result = lab.gaps(db)
            self.assertEqual(db.total_changes, writes)
            self.assertEqual(intelligence.trace(db, 'GAP-MATCH', True), before)
            self.assertEqual(result['counts'], {'Claim': 3})
            self.assertEqual((result['with_references'], result['with_matches']), (2, 1))
            first = result['items'][0]
            self.assertEqual(first['id'], 'GAP-MATCH')
            self.assertEqual({d['record'] for d in first['references']}, {'GAP-D1', 'GAP-D2'})
            self.assertEqual(first['possible_sources'], [{'source':source, 'title':meta['title']}])
            self.assertEqual({r['id'] for r in result['items']}, {'GAP-MATCH','GAP-LOCATOR','GAP-NONE'})
            self.assertTrue(all(r['reason'] for r in result['items']))
        self.sign_in('analyst')
        response = self.c.get('/api/gaps')
        self.assertEqual(response.json(), result)
        self.assertNotIn('Restricted description', response.text)
        self.assertNotIn(raw.decode().strip(), response.text)

    def test_no_reverse_citation_and_depth_limit_on_cycles(self):
        with closing(app.connect()) as db, db:
            add(db, 'GAP-A', links=['GAP-B'])
            add(db, 'GAP-B', links=['GAP-C'])
            add(db, 'GAP-C', links=['GAP-A', 'GAP-D'])
            add(db, 'GAP-D', links=['GAP-DOC'])
            add(db, 'GAP-DOC', 'Document', url='https://example.invalid/at-depth-four')
            add(db, 'GAP-INCOMING', links=['GAP-A', 'E-EDP'], url='https://example.invalid/incoming')
            rows = {r['id']:r for r in lab.gaps(db)['items']}
            self.assertFalse(rows['GAP-A']['references'])
            self.assertEqual([r['record'] for r in rows['GAP-B']['references']], ['GAP-DOC'])
            self.assertNotIn('GAP-INCOMING', rows)

    def test_counterpoint_alone_cannot_close_a_gap(self):
        with closing(app.connect()) as db, db:
            key = 'GAP-WITHHELD'
            add(db, key)
            basis = intelligence.trace(db, key, True)['basis']
            review = dict(target=key, previous='0', basis=basis, optional_counter_id='E-EDP',
                          verdict='Withhold', due=(date.fromisoformat(analytics.today())+timedelta(days=30)).isoformat(), alternative='Another explanation.',
                          contrary='The linked record challenges this claim.', trigger='Find a primary source.',
                          rationale='No positive evidence has yet been identified.')
            intelligence.submit(db, {'role':app.EDITOR,'email':'editor@example.invalid'},
                                review, app.field, app.require)
            self.assertEqual([r['id'] for r in lab.gaps(db)['items']], [key])
            html=review_export.render(db)
            self.assertIn('data-gap="1" data-kind="Claim" data-one="0"',html)
            self.assertIn('<strong>1</strong>No support',html)
