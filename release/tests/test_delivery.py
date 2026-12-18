"""Regression checks at the boundaries between investigations and release."""
from contextlib import closing
import json
import sqlite3
import unittest
from pathlib import Path
import tempfile
from unittest.mock import patch

import app, analytics, lab, intelligence, reading


class Boundaries(unittest.TestCase):
    def setUp(self):
        tmp=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(app,'DB',Path(tmp)/'test.db'))
        app.initialise(new_demo=True)
        self.db=self.enterContext(closing(app.connect()))

    def test_strong_new_source_holds_draft_until_independent_review(self):
        db=self.db
        record=analytics.record(db,'E-EDP')
        editor=dict(email='editor@example.invalid',role=app.EDITOR)
        pid=app.publication(db,editor,'draft',dict(title='Historical test',period='2026',
                                product='Sofia Brief',evidence='E-EDP'))['id']
        body=db.execute('SELECT body FROM publications WHERE id=?',(pid,)).fetchone()[0]
        self.assertEqual(intelligence.checks(db,pid,body),[])
        meta=dict(title='Review test',issuer='Test fixture',url=record['url'],date=analytics.today(),
                  scope='Test extract',channel='upload')
        source=lab.ingest(db,b'New record','test.txt',meta,'submitter@example.invalid')
        self.assertTrue(intelligence.checks(db,pid,body))
        impact=db.execute("SELECT n FROM lab_impact WHERE source=? AND target='E-EDP'",(source,)).fetchone()[0]
        lab.disposition(db,dict(impact=impact,decision='Retain',reason='This fixture has no changed operative dates or obligations.'),editor)
        self.assertEqual(intelligence.checks(db,pid,body),[])
        source=lab.ingest(db,b'Changed record','test.txt',meta,'submitter@example.invalid')
        other=db.execute("SELECT n FROM lab_impact WHERE source=? AND target='E-EDP'",(source,)).fetchone()[0]
        lab.disposition(db,dict(impact=other,decision='Refer for revision',reason='The new fixture merits a separate editorial revision.'),editor)
        self.assertTrue(intelligence.checks(db,pid,body))

    def test_public_reading_copy_is_current_and_has_no_unreleased_data(self):
        path=lab.HERE/'public'/'reading.js'
        self.assertEqual(path.read_text(encoding='utf-8'),reading.projection())
        self.assertNotIn('"quote":',reading.projection())
        self.assertNotIn('PR-H-',reading.projection())

    def test_owner_only_packet_search_and_editorial_tools(self):
        from starlette.testclient import TestClient
        import secrets,time
        client=self.enterContext(TestClient(app.app,base_url=app.ORIGIN,headers={'origin':app.ORIGIN}))
        sid=secrets.token_urlsafe(24)
        with self.db as db:
            db.execute('INSERT INTO accounts(email,password,role,institution) VALUES(?,?,?,?)',
                       ('user@example.invalid','unusable',app.ADMIN,''))
            db.execute('INSERT INTO sessions VALUES(?,?,?,?)',(app.digest(sid),'user@example.invalid',time.time()+300,'csrf'))
        client.cookies.set(app.COOKIE,sid)
        self.assertEqual(client.get('/api/packets').status_code,403)
        self.assertFalse(client.get('/api/lab').json()['packets'])
        self.assertEqual(client.get('/api/countercheck?mode=opportunities').status_code,200)
        with self.db as db:
            db.execute("DELETE FROM portal_meta WHERE name='demo'")
        with patch('packet_review.dashboard', return_value={'rows':[]}) as search:
            self.assertEqual(client.get('/api/packets?term=decision').json(),{'rows':[]})
            self.assertEqual(search.call_args.args[1],{'term':'decision'})
            with self.db as db:
                db.execute("UPDATE accounts SET role=?",(app.MEMBER,))
            self.assertEqual(client.get('/api/packets').status_code,403)
            self.assertEqual(client.get('/api/countercheck?term=decision').status_code,403)
            self.assertEqual(search.call_count,1)
