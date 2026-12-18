"""Offline regression checks for the evidence ledger and its private ASGI boundary."""
import base64
from contextlib import closing
import json
from pathlib import Path
import secrets
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import patch

from starlette.testclient import TestClient

import analytics
import app
import lab


META = dict(title='Source under review', issuer='Example issuer', date='2025-01-03',
            scope='Test extract', url='https://example.invalid/record')


def legacy(passage, **kwargs):
    payload = dict(action='ingest', publisher=META['issuer'], title=META['title'],
                   publication_date=META['date'], tier=analytics.TIERS[0], url=META['url'],
                   passage=passage, excerpt=passage, locator='Paragraph 1',
                   finding='A limited observation for editorial review.', target_id='R-FISC',
                   relevance='Review the new observation against prior evidence.',
                   effect='Review for change')
    return dict(payload, **kwargs)


class Ledger(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(closing(sqlite3.connect(':memory:')))
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA foreign_keys=ON')
        self.enterContext(patch('analytics.today', return_value='2026-12-19'))
        analytics.init(self.db, include_private=False)

    def test_receipt_identity_integrity_and_replay(self):
        raw = b'First.\r\n\r\nSecond.'
        key = lab.ingest(self.db, raw, 'one.txt', META, 'analyst')
        other = lab.ingest(self.db, raw, 'two.txt', dict(META, issuer='Other issuer'), 'analyst')
        self.assertNotEqual(key, other)
        self.assertEqual(key, lab.ingest(self.db, raw, 'one.txt', META, 'analyst'))
        out = lab.verify_source(self.db, key)
        self.assertEqual(out['sha256'], lab.digest(raw))
        self.assertEqual(len(out['passages']), 2)
        self.assertEqual(self.db.execute('SELECT original FROM lab_source WHERE id=?', (key,)).fetchone()[0], raw)
        self.assertEqual(self.db.execute('SELECT count(*) FROM lab_screen').fetchone()[0], 2)
        for sql in ('UPDATE lab_source SET original=NULL', 'DELETE FROM lab_passage',
                    "INSERT OR REPLACE INTO lab_screen(source,register,reason) SELECT source,register,'Edited' FROM lab_screen"):
            with self.subTest(sql=sql), self.assertRaises(sqlite3.IntegrityError):
                self.db.execute(sql)
        # Simulate storage damage on this disposable database, independent of write guards.
        self.db.execute('DROP TRIGGER lab_passage_UPDATE')
        self.db.execute("UPDATE lab_passage SET text='Altered' WHERE source=?", (key,))
        with self.assertRaises(ValueError):
            lab.verify_source(self.db, key)
        self.assertEqual(lab.verify_source(self.db, other)['text'], out['text'])

    def test_screen_records_silence_and_follows_reverse_edges(self):
        for key, links in [('BASE', []), ('CITED', ['BASE']), ('FOLLOW', ['CITED'])]:
            item = analytics._base(key, 'Claim', 'Test', 'A stable claim', 'Reviewed', links)
            analytics._write(self.db, item, 'Editor', 'Testing references.')
        clean = lab.ingest(self.db, b'xyz.', 'x.txt', dict(META, title='ABC'), 'A')
        reason, registry = self.db.execute('SELECT reason,register FROM lab_screen WHERE source=?', (clean,)).fetchone()
        self.assertIn('0 candidates', reason)
        self.assertEqual(json.loads(registry)['versions']['FOLLOW'], 1)
        key = lab.ingest(self.db, b'Not supported.', 'y.txt', dict(META, targets=['BASE']), 'A')
        flagged = dict(self.db.execute('SELECT target,signal FROM lab_impact WHERE source=?', (key,)))
        self.assertEqual(flagged['BASE'], 'Check possible contradiction')
        self.assertEqual(flagged['CITED'], 'Review dependency')
        self.assertEqual(flagged['FOLLOW'], 'Review dependency')
        self.assertEqual(analytics.record(self.db, 'FOLLOW')['version'], 1)

    def test_archive_preserves_packet_links_without_promoting_metadata(self):
        item = analytics._base('PROOF', 'Evidence', 'Packet', 'Initial record', 'Reviewed',
                               details={'Source packets': ['bundle.json']})
        analytics._write(self.db, item, 'Editor', 'Packet provenance.')
        analytics.import_legacy(self.db, [dict(id='bundle.json', title='Packet metadata')])
        self.assertEqual(lab.archive_screen(self.db), 1)
        self.assertEqual(lab.archive_screen(self.db), 0)
        key, targets = self.db.execute('SELECT id,targets FROM lab_archive').fetchone()
        self.assertIn('PROOF', json.loads(targets))
        self.assertFalse(analytics.record(self.db, key, True)['released'])
        self.assertEqual(self.db.execute('SELECT count(*) FROM lab_source').fetchone()[0], 0)

    def test_legacy_reuse_requires_exact_text(self):
        for text in ['One  two', 'One two']:
            result = analytics.action(self.db, legacy(text, url='http://example.invalid/old'), 'Analyst', 'A')
            row = self.db.execute('''SELECT s.original,p.text FROM lab_referral r JOIN lab_source s
                ON s.id=r.source JOIN lab_passage p ON p.source=s.id AND p.id=r.passage
                WHERE r.proposal=?''', (result['id'],)).fetchone()
            self.assertEqual(tuple(row), (text.encode(), text))

    def test_mismatched_selection_rolls_back_whole_proposal(self):
        key = lab.ingest(self.db, b'Original wording.', 'source.txt', META, 'A')
        passage = lab.verify_source(self.db, key)['passages'][0]['id']
        before = self.db.execute('SELECT count(*) FROM an_objects').fetchone()[0]
        with self.assertRaises(ValueError):
            analytics.action(self.db, legacy('Different text.'), 'Analyst', 'A', selected=(key, passage))
        self.assertEqual(self.db.execute('SELECT count(*) FROM an_objects').fetchone()[0], before)
        self.assertEqual(self.db.execute('SELECT count(*) FROM lab_referral').fetchone()[0], 0)

    def test_ambiguous_new_excerpt_is_held_out_of_ledger(self):
        data = legacy('A repeated clause.\n\nA repeated clause.', excerpt='A repeated clause.')
        with self.assertRaises(ValueError):
            analytics.action(self.db, data, app.ANALYST, 'A')
        self.assertEqual(self.db.execute('SELECT count(*) FROM lab_source').fetchone()[0], 0)
        self.assertEqual(self.db.execute("SELECT count(*) FROM an_objects WHERE kind='Proposal'").fetchone()[0], 0)

    def test_identical_citation_cannot_move_to_different_source(self):
        files = {k: lab.ingest(self.db, b'The same quoted words.', k, dict(META, issuer=k), 'A')
                 for k in ['a.txt', 'b.txt']}
        claim = dict(id='TEST', kind='fact', title='A claim', topics=['Test'],
                     statement='A bounded claim.', test='Reopen if the text is corrected.',
                     citations=[dict(file='a.txt', quote='quoted words', stance='supports', reason='Exact phrase.')])
        key = lab.attach(self.db, claim, files)
        self.assertEqual(lab.attach(self.db, claim, files), key)
        with self.assertRaises(ValueError):
            lab.attach(self.db, claim, {'a.txt': files['b.txt']})
        with self.assertRaises(ValueError):
            lab.attach(self.db, dict(claim, statement='A changed claim.'), files)
        with self.assertRaises(ValueError):
            lab.attach(self.db, dict(claim, id='MISSING', citations=[]), files)

    def test_historical_replay_idempotent_and_outside_live_scoring(self):
        before = analytics.instrument(self.db, 11, True)['performance']
        first = lab.replay(self.db)
        expected = lab.dashboard(self.db, {})
        self.assertEqual(lab.replay(self.db), first)
        after = lab.dashboard(self.db, {})
        self.assertEqual(expected['counts'], after['counts'])
        self.assertEqual(before, after['forecast'])
        self.assertEqual(after['counts']['run'], 1)
        self.assertGreater(first['oppositions'], 0)
        self.assertTrue(all(h['challenges'] and h['test'] for h in after['hypotheses']))
        self.assertNotIn('rows', after['benchmark'])
        result = json.loads(self.db.execute('SELECT data FROM lab_run WHERE id=?', (first['run'],)).fetchone()[0])
        self.assertEqual('HICP-' + lab.digest(result), first['run'])
        self.assertEqual(len(result['rows']), 120)
        csv_id = result['inputs']['bulgaria_hicp.csv']['source']
        series = dict(self.db.execute('SELECT id,text FROM lab_passage WHERE source=?', (csv_id,)))
        for row in result['rows']:
            self.assertLess(row['trained_through'], row['month'])
            self.assertTrue(series[row['through_passage']].startswith(row['trained_through'] + ','))
            self.assertTrue(series[row['outcome_passage']].startswith(row['month'] + ','))
        self.assertEqual(self.db.execute('PRAGMA foreign_key_check').fetchall(), [])

    def test_source_pagination_and_unicode_search(self):
        text = '\n\n'.join('Data '+str(i) for i in range(25)) + '\n\nStra\u00dfe'
        key = lab.ingest(self.db, text.encode(), 'source.txt', META, 'A')
        first = lab.dashboard(self.db, {'source':key})
        second = lab.dashboard(self.db, {'source':key, 'start':'20'})
        self.assertTrue(first['more'])
        self.assertFalse(second['more'])
        self.assertEqual(len({p['id'] for p in first['passages'] + second['passages']}), 26)
        found = lab.dashboard(self.db, {'source':key, 'term':'STRASSE'})
        self.assertEqual(len(found['passages']), 1)
        self.assertNotIn('original', found)


class LabAPI(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(app, 'DB', Path(tmp) / 'lab.sqlite3'))
        self.enterContext(patch.object(app, 'ORIGIN', 'http://127.0.0.1:8000'))
        self.enterContext(patch.object(app, 'LOCAL', True))
        self.enterContext(patch.object(app, 'SECURE', False))
        self.enterContext(patch.object(app, 'COOKIE', 'strata'))
        self.enterContext(patch('analytics.today', return_value='2026-12-19'))
        app.initialise(new_demo=True)
        self.c = self.enterContext(TestClient(app.app, base_url=app.ORIGIN, headers={'origin':app.ORIGIN}))
        self.cases = {}
        # Isolate the lab boundary from password hashing. Login is covered by test_portal.
        with closing(app.connect()) as db, db:
            for name, role in [('member',app.MEMBER), ('analyst',app.ANALYST),
                               ('editor',app.EDITOR), ('owner',app.ADMIN)]:
                email = name + '@example.invalid'
                sid, csrf = secrets.token_hex(24), secrets.token_hex(24)
                db.execute('INSERT INTO accounts(email,password,role,institution) VALUES(?,?,?,?)',
                           (email, 'disabled-test-password', role, 'Mission'))
                if role == app.MEMBER:
                    db.execute('INSERT INTO access_terms VALUES(?,?,?,?,?)',
                               ('Institution \u00b7 Mission', app.PLANS[0], '2000-01-01', '2099-12-31', 'Active'))
                db.execute('INSERT INTO sessions VALUES(?,?,?,?)', (app.digest(sid), email, time.time()+3600, csrf))
                self.cases[name] = sid, csrf

    def sign_in(self, name):
        sid, csrf = self.cases[name]
        self.c.cookies.set(app.COOKIE, sid)
        self.c.headers['x-csrf'] = csrf

    def post(self, payload, expected=200, route='lab'):
        response = self.c.post('/api/'+route, json=payload)
        self.assertEqual(response.status_code, expected, response.text[:200])
        return response.json()

    def upload(self, raw, **extra):
        data = dict(META, action='upload', filename='input.txt',
                    content=base64.b64encode(raw).decode('ascii'))
        return dict(data, **extra)

    def test_staff_boundary_origin_csrf_and_session_expiry(self):
        self.assertEqual(self.c.get('/api/lab').status_code, 401)
        self.post({'action':'replay'}, 403)
        self.sign_in('member')
        self.assertEqual(self.c.get('/api/lab').status_code, 403)
        self.assertEqual(self.c.get('/api/rehearsal?case=decision&ext=pdf').status_code, 403)
        self.post({'action':'replay'}, 403)
        self.sign_in('analyst')
        for headers in [{'origin':'https://example.invalid'}, {'x-csrf':'invalid'}]:
            self.assertEqual(self.c.post('/api/lab', json={'action':'replay'}, headers=headers).status_code, 403)
        with closing(app.connect()) as db, db:
            db.execute("UPDATE sessions SET expires=0 WHERE email='analyst@example.invalid'")
        self.post({'action':'replay'}, 403)
        self.sign_in('owner')
        self.assertEqual(self.c.get('/api/lab').json()['counts']['source'], 0)

    def test_bad_input_never_enters_register(self):
        self.sign_in('analyst')
        for extra in [dict(content='!'), dict(filename='../bad.txt'), dict(filename='bad.exe'),
                      dict(url='http://example.invalid/x'), dict(date='2099-12-21'),
                      dict(url='https://someone@example.invalid/doc'), dict(title=chr(0x410)),
                      dict(optional_topics=','.join(['topic']*25))]:
            with self.subTest(extra=extra):
                self.post(self.upload(b'Observation.', **extra), 422)
        self.post({'action':'review', 'padding':'a'*550001}, 400)
        self.assertEqual(self.c.get('/api/lab').json()['counts']['source'], 0)

    def test_large_file_uses_staff_upload_path_only(self):
        self.sign_in('analyst')
        data = self.upload(b'Extracted text. '*28000)
        self.assertGreater(len(data['content']), 550000)
        self.post(data, 413, route='analysis')
        key = self.post(data)['id']
        with closing(app.connect()) as db:
            original = db.execute('SELECT original FROM lab_source WHERE id=?', (key,)).fetchone()[0]
            self.assertEqual(base64.b64encode(original).decode('ascii'), data['content'])
            self.assertEqual(db.execute('PRAGMA recursive_triggers').fetchone()[0], 1)
            self.assertEqual(db.execute('PRAGMA foreign_keys').fetchone()[0], 1)

    def test_selected_duplicate_text_keeps_distinct_passage_ids(self):
        self.sign_in('analyst')
        key = self.post(self.upload(b'Repeated wording.\n\nRepeated wording.'))['id']
        passages = self.c.get('/api/lab?source='+key).json()['passages']
        proposals = {}
        for passage in passages:
            data = dict(action='propose', source=key, passage=passage['id'], excerpt='Repeated wording.',
                        tier=analytics.TIERS[0], finding='This clause repeats the wording.',
                        target_id='NEW', relevance='Identify a specific clause.', effect='Review for change')
            pid = self.post(data)['id']
            self.assertEqual(pid, self.post(data)['id'])
            proposals[pid] = passage['id']
        self.assertEqual(len(proposals), 2)
        receipt = self.c.get('/api/lab?source='+key).json()['proposals']
        self.assertEqual({r['proposal']:r['passage'] for r in receipt}, proposals)

    def test_distinct_reviewer_required_and_disposition_is_final(self):
        self.sign_in('editor')
        url = self.c.get('/api/record?id=E-EDP').json()['url']
        src = self.post(self.upload(b'Material referring to fiscal policy.',
                                   url=url, optional_topics='Fiscal policy,government deficit'))['id']
        details = self.c.get('/api/lab?source='+src).json()
        impact = str(details['impacts'][0]['n'])
        payload = dict(action='review', impact=impact, decision='Retain',
                       reason='The extract supplies no changed amount or date for this test.')
        self.post(payload, 422)
        self.sign_in('analyst')
        self.post(payload, 403)
        self.sign_in('owner')
        self.post(dict(payload, reason='OK'), 422)
        self.post(payload)
        self.post(payload, 409)
        updated = self.c.get('/api/lab?source='+src).json()
        self.assertEqual(updated['impacts'][0]['rationale'], payload['reason'])
        self.assertEqual(updated['impacts'][0]['decision'], 'Retain')

    def test_submitter_and_uploader_cannot_approve_each_other(self):
        self.sign_in('editor')
        src = self.post(self.upload(b'One condition.'))['id']
        passage = self.c.get('/api/lab?source='+src).json()['passages'][0]
        self.sign_in('owner')
        data = dict(action='propose', source=src, passage=passage['id'], excerpt='One condition.',
                    tier=analytics.TIERS[0], finding='The document contains a condition.',
                    target_id='NEW', relevance='An editorial check is required.', effect='Review for change')
        pid = self.post(data)['id']
        decision = dict(action='decide', proposal_id=pid, decision='Approve citation',
                        reason='A sentence states one condition.')
        self.post(decision, 422, route='analysis')
        self.sign_in('editor')
        self.post(decision, 422, route='analysis')
        self.assertEqual(self.c.get('/api/record?id='+pid).json()['status'], 'Pending review')

    def test_historical_drafts_remain_private_and_unsigned(self):
        self.sign_in('analyst')
        self.post({'action':'replay'})
        for which in ['decision', 'forecast']:
            for ext in ['html', 'pdf']:
                route = '/api/rehearsal?case='+which+'&ext='+ext
                response = self.c.get(route)
                self.assertEqual(response.status_code, 200, response.content[:120])
                self.assertEqual(response.headers['cache-control'], 'no-store')
                self.assertIn('attachment', response.headers['content-disposition'])
                if ext == 'pdf':
                    self.assertTrue(response.content.startswith(b'%PDF-'))
                else:
                    self.assertIn('Private draft / Unsigned', response.text)
        with closing(app.connect()) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM publications').fetchone()[0], 0)

    def test_backfill_existing_proposal_only_once(self):
        with closing(app.connect()) as db, db, patch.object(lab, 'refer'):
            key = analytics.action(db, legacy('An old observation.'), app.ANALYST,
                                   'analyst@example.invalid')['id']
        app.initialise()
        app.initialise()
        with closing(app.connect()) as db:
            rows = db.execute('''SELECT s.actor FROM lab_referral r JOIN lab_source s ON s.id=r.source
                                 WHERE r.proposal=?''', (key,)).fetchall()
            self.assertEqual([r[0] for r in rows], ['analyst@example.invalid'])

    def test_ambiguous_legacy_referral_does_not_block_other_records(self):
        with closing(app.connect()) as db, db, patch.object(lab, 'refer'):
            repeated = legacy('Private term.\n\nPrivate term.', excerpt='Private term.')
            bad = analytics.action(db, repeated, app.ANALYST, 'analyst@example.invalid')['id']
            good = analytics.action(db, legacy('A distinct observation.'), app.ANALYST,
                                    'analyst@example.invalid')['id']
        app.initialise()
        app.initialise()
        with closing(app.connect()) as db:
            errors = db.execute('SELECT proposal,reason FROM lab_exception').fetchall()
            self.assertEqual([r[0] for r in errors], [bad])
            self.assertTrue(errors[0][1])
            self.assertNotIn('Private term.', errors[0][1])
            self.assertEqual([r[0] for r in db.execute('SELECT proposal FROM lab_referral')], [good])
            self.assertEqual(analytics.record(db, bad, True)['status'], 'Pending review')
        self.sign_in('editor')
        self.post(dict(action='decide', proposal_id=bad, decision='Keep assessment',
                       reason='Attempted review without identifying the exact passage.'), 422, route='analysis')

    def test_document_to_proposal_to_private_edition_across_sofia_midnight(self):
        self.sign_in('analyst')
        doc = next(d for d in json.loads((lab.HERE/'casebook'/'schengen.json').read_bytes())['documents']
                   if d['file']=='decision.txt')
        raw = (lab.HERE/'casebook'/doc['file']).read_bytes()
        upload = self.upload(raw, **{k: doc[k] for k in META}, filename=doc['file'])
        key = self.post(upload)['id']
        self.assertEqual(key, self.post(upload)['id'])
        passage = self.c.get('/api/lab?source='+key).json()['passages'][0]
        data = dict(action='propose', source=key, passage=passage['id'], excerpt='1 January 2025',
                    tier=analytics.TIERS[0], finding='The act fixed a date for lifting checks on people.',
                    target_id='NEW', relevance='An operative date for the change.', effect='Review for change')
        self.post(dict(data, excerpt='An absent phrase.'), 422)
        proposal = self.post(data)['id']
        receipt = self.c.get('/api/lab?source='+key).json()['proposals']
        self.assertEqual(receipt, [dict(proposal=proposal, passage=passage['id'])])
        evidence = self.c.get('/api/record?id='+proposal).json()['details']['Evidence']
        self.sign_in('member')
        self.assertNotEqual(self.c.get('/api/record?id='+evidence).status_code, 200)
        self.sign_in('editor')
        self.post(dict(action='decide', proposal_id=proposal, decision='Approve citation',
                       reason='The operative date matches the text of Article 1.'), route='analysis')
        pid = str(self.post(dict(product='Sofia Brief', title='Internal test', period='2024',
                                 evidence=evidence), route='draft')['id'])
        with closing(app.connect()) as db, db:
            db.execute("UPDATE publications SET created='2026-12-18 23:05:00' WHERE id=?", (pid,))
        self.post({'id':pid}, route='render')
        edition = self.c.get('/api/edition?id='+pid).json()
        self.assertEqual(edition['stage'], 'Draft')
        self.assertEqual({f['ext'] for f in edition['files']}, {'html','pdf'})
        self.sign_in('member')
        self.assertEqual(self.c.get('/api/file?id='+pid+'&ext=html').status_code, 404)
        self.assertNotIn(raw.decode().strip(), self.c.get('/api/record?id='+evidence).text)
