"""Integration tests exercise the real ASGI stack against isolated, disposable data."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from starlette.testclient import TestClient
import app

class PortalTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.enterContext(patch.object(app,'DB',self.root/'a.sqlite3'))
        self.enterContext(patch.object(app,'ORIGIN','http://127.0.0.1:8000'))
        self.enterContext(patch.object(app,'SECURE',False))
        self.enterContext(patch.object(app,'LOCAL',True))
        self.enterContext(patch.object(app,'COOKIE','strata'))
        self.c=self.enterContext(TestClient(app.app,base_url=app.ORIGIN,headers={'origin':app.ORIGIN}))
        self.key=app.secrets.token_urlsafe(22)
        hashed=app.password(self.key)
        with app.closing(app.connect()) as db,db:
            db.execute("INSERT INTO portal_meta VALUES('owner','owner@example.invalid')")
            for name,role,org in [('owner',app.ADMIN,''),('editor',app.EDITOR,''),('analyst',app.ANALYST,''),
                                  ('member',app.MEMBER,'A'),('manager',app.MANAGER,'A'),('other',app.MEMBER,'B'),
                                  ('trial',app.ROLES[0],''),('single',app.ROLES[1],'')]:
                email=name+'@example.invalid'
                db.execute("INSERT INTO accounts(email,password,role,institution) VALUES(?,?,?,?)",(email,hashed,role,org))
                if role not in app.STAFF:
                    db.execute("INSERT OR REPLACE INTO access_terms VALUES(?,?,?,?,?)",(
                        app.principal(app.account(db,email)),app.PLANS[0],'2020-01-01','2099-12-31','Active'))

    def login(self,name):
        response=self.post('login',email=name+'@example.invalid',password=self.key)
        self.assertIn('HttpOnly',response.headers['set-cookie'])
        state=self.get('me').json()
        self.c.headers['x-csrf']=state['csrf']
        return state

    def post(self,path,status=200,**body):
        response=self.c.post('/api/'+path,json=body)
        self.assertEqual(response.status_code,status,response.text[:300])
        return response

    def get(self,path,status=200):
        response=self.c.get('/api/'+path)
        self.assertEqual(response.status_code,status,response.content[:160])
        return response

    def test_institution_request_flow(self):
        self.login('member')
        info=dict(question='Editorial question',deadline='2099-12-01')
        self.post('commission',422,**dict(info,deadline='2001-01-01'))
        key=str(self.post('commission',**info,institution='B').json()['id'])
        self.post('commission',409,**info)
        move=lambda step,stage,status=200,edition='': self.post('commission-stage',status,id=key,revision=str(step),stage=stage,note='Update',edition=edition)
        move(1,'Accepted',403)
        self.assertEqual(self.login('manager')['commissions'][0]['institution'],'A')
        self.assertFalse(self.login('other')['commissions'])
        self.login('single')
        self.post('commission',403,**info)
        self.login('analyst')
        move(1,'Delivered',422)
        move(1,'Accepted')
        move(1,'In review',409)
        move(2,'In review')
        move(3,'Delivered',403)
        self.login('owner')
        for org in ('B','','A'):
            edition=str(self.post('draft',product='Sofia Brief',title='Internal test',period='2026',evidence='E-EDP',audience=org).json()['id'])
            move(3,'Delivered',422,edition)
            self.post('render',id=edition)
            self.post('approve',id=edition)
            self.post('publish',id=edition,consent='Release to subscribers',audience=org)
            move(3,'Delivered',200 if org=='A' else 422,edition)
        result=self.login('member')['commissions'][0]
        self.assertEqual(result['edition'],int(edition))
        self.assertEqual(len(result['history']),4)
        self.get('file?id='+edition+'&ext=pdf')
        self.login('owner')
        self.post('archive',id=edition)
        result=self.login('manager')['commissions'][0]
        self.assertEqual(result['stage'],'In review')
        self.assertIsNone(result['edition'])

    def test_watch_read_boundary(self):
        import json
        self.login('member')
        self.post('bookmark',item='E-EDP',category='Watchlist')
        self.assertFalse(self.get('me').json()['changes'])
        with app.closing(app.connect()) as db,db:
            old=json.loads(db.execute("SELECT data FROM an_objects WHERE id='E-EDP'").fetchone()[0])
            updated=dict(old,summary='A revised assessment.')
            app.analytics._write(db,updated,'editor','Review',previous=old)
        change=self.get('me').json()['changes'][0]
        self.assertEqual(change['delta'][0]['before'],old['summary'])
        self.post('acknowledge',409,item='E-EDP',version='0')
        self.post('acknowledge',item='E-EDP',version=str(change['version']))
        self.assertFalse(self.get('me').json()['changes'])
        self.login('other')
        self.post('acknowledge',404,item='E-EDP',version=str(change['version']))

    def test_trace_and_stale_review(self):
        import json
        self.login('member')
        self.get('intelligence',403)
        self.get('trace?id=PRIVATE-UNKNOWN',404)
        view=self.get('trace?id=R-FISC').json()
        self.assertNotIn('review',view)
        self.assertNotIn('trail',view)
        self.assertTrue(view['evidence'])
        self.assertEqual(self.get('search?q=E-EDP').json()['rows'][0]['id'],'E-EDP')
        self.login('analyst')
        data=dict(target='R-FISC',verdict='Retain',alternative='Timing could reflect implementation.',
                  contrary='An alternative source was checked.',trigger='A subsequent instrument changes the basis.',
                  rationale='The operative act is the relevant record.',due='2099-12-01',previous='0')
        data['basis']=self.get('trace?id=R-FISC').json()['basis']
        self.post('challenge',403,**data)
        self.login('owner')
        self.post('challenge',422,**dict(data,due='2000-01-01'))
        self.post('challenge',**data)
        self.post('challenge',409,**data)
        pub=dict(product='Sofia Brief',title='Internal test',period='2026',evidence='R-FISC')
        pid=str(self.post('draft',**pub).json()['id'])
        self.assertEqual(self.get('preflight?id='+pid).json()['issues'],[])
        self.post('render',id=pid)
        self.post('approve',id=pid)
        with app.closing(app.connect()) as db,db:
            old=json.loads(db.execute("SELECT data FROM an_objects WHERE id='E-EDP'").fetchone()[0])
            updated=dict(old,summary='A changed source.')
            app.analytics._write(db,updated,'editor','Review',previous=old)
        self.post('publish',409,id=pid,consent='Release to subscribers')
        self.assertTrue(self.get('intelligence').json()['impact'])
        self.assertEqual(self.get('trace?id=R-FISC').json()['decision'],'Evidence changed')
        self.login('member')
        self.assertNotIn('review',self.get('trace?id=R-FISC').json())
        self.get('preflight?id='+pid,403)

    def test_qualifications_and_repeats(self):
        self.login('owner')
        basis=self.get('trace?id=R-FISC').json()['basis']
        data=dict(target='R-FISC',basis=basis,verdict='Qualify',alternative='Alternative explanation.',
                  contrary='Scope limitation.',trigger='A corrected decision.',optional_counter_id='E-AMEND',
                  rationale='Scope remains uncertain.',due='2099-12-01',previous='0')
        self.post('challenge',**data)
        trace=self.get('trace?id=R-FISC').json()
        self.assertTrue(any(x['relation']=='Counterpoint' for x in trace['evidence']))
        for body,ok in [('Uncited.',False),('Source [E1].',False),('Scope remains uncertain. [E1]',True)]:
            pid=str(self.post('draft',product='Sofia Brief',title='Test',period='2026',body=body,evidence='R-FISC').json()['id'])
            self.assertEqual(not self.get('preflight?id='+pid).json()['issues'],ok)
        rows=[{'url':'https://example.invalid/a?utm_source=x'}, {'url':'https://example.invalid/a','digest':'same'},
              {'digest':'same','url':'https://other.invalid/doc'}, {'url':'https://different.invalid/doc'}]
        self.assertEqual(app.intelligence.families(rows),2)
        self.assertEqual(rows[0]['group'],rows[2]['group'])

    def test_public_and_guards(self):
        self.assertEqual(self.c.get('/health').json(),dict(status='ok',service='strata'))
        for path in ('/portal','/portal.js','/portal.css'):
            r=self.c.get(path)
            self.assertEqual(r.status_code,200)
            self.assertIn("frame-ancestors 'none'",r.headers['content-security-policy'])
        self.get('me',401)
        self.get('file?id=1&ext=pdf',401)
        self.post('login',401,email='none@example.invalid',password=self.key)
        self.assertEqual(self.c.get('/health',headers={'host':'another.invalid'}).status_code,400)
        self.post('access',422,email='bad',institution='X')
        self.post('access',email='reader@example.invalid',institution='X',note='<text only>')
        self.assertEqual(self.login('owner')['leads'][0]['note'],'<text only>')
        self.assertEqual(self.c.post('/api/backup',json={},headers={'origin':'https://else.invalid'}).status_code,403)
        self.assertEqual(self.c.post('/api/backup',json={},headers={'x-csrf':'bad'}).status_code,403)
        self.assertEqual(self.c.post('/api/backup',content=b'x'*551000).status_code,413)
        self.get('sample?name=v8-commitments.json',404)
        self.post('logout')
        self.get('me',401)

    def test_role_boundaries(self):
        result=self.login('manager')
        self.assertEqual(result['institution']['enabled_accounts'],2)
        self.assertEqual({u['institution'] for u in result['users']},{'A'})
        self.post('toggle',403,email='other@example.invalid')
        self.post('role',403,email='member@example.invalid',role=app.ADMIN)
        self.post('code',403,email='member@example.invalid')
        self.post('backup',403)
        self.post('invite',email='new@example.invalid',role=app.ADMIN,institution='B')
        invited=next(u for u in self.get('me').json()['users'] if u['email'].startswith('new'))
        self.assertEqual((invited['role'],invited['institution']),(app.MEMBER,'A'))
        self.post('toggle',email='member@example.invalid')
        self.post('login',401,email='member@example.invalid',password=self.key)
        self.post('toggle',email='member@example.invalid')
        for person in ('trial','single','member'):
            state=self.login(person)
            self.assertFalse(state['staff'])
            self.assertNotIn('users',state)
            self.post('analysis',403,action='create')
            self.post('budget',403,plan='Extended')
            self.get('sample?name=a.pdf',403)
            self.post('draft',403,title='Test')
        self.assertIn('forms',self.login('analyst'))
        self.post('budget',403,plan='Standard')
        self.post('analysis',422,action='release',record_id='E-EDP',reason='Test')
        self.login('editor')
        self.post('subscription',403,email='trial@example.invalid')

    def test_instruments(self):
        state=self.login('trial')
        self.assertEqual(len(state['catalogue']),20)
        for n in range(1,21):
            data=self.get('tool?n='+str(n)).json()
            self.assertEqual(data['title'],state['catalogue'][str(n)])
            self.assertIn('chart',data)
            self.assertIn('limitations',data)
        self.assertGreater(self.get('tool?n=14&q=E-EDP').json()['total'],0)
        self.assertTrue(self.get('search?q=E-EDP&kind=Evidence').json()['rows'])
        self.assertFalse(self.get('search?q=Archive&kind=Archive').json()['rows'])
        self.get('record?id=E-EDP')
        self.post('bookmark',category='Saved',item='E-EDP')
        self.post('bookmark',category='Watchlist',item='E-EDP')
        self.assertEqual(len(self.get('me').json()['bookmarks']),2)
        self.assertFalse(self.login('single')['bookmarks'])

    def test_reset_and_rate_limit(self):
        self.post('forgot',email='trial@example.invalid')
        self.login('owner')
        token=self.post('code',email='trial@example.invalid').json()['token']
        self.post('logout')
        self.post('reset',422,token=token,password='small')
        key=app.secrets.token_urlsafe(21)
        self.post('reset',token=token,password=key)
        self.post('reset',400,token=token,password=key)
        self.post('login',email='trial@example.invalid',password=key)
        self.c.headers['x-csrf']=self.get('me').json()['csrf']
        self.post('password',current=key,password=self.key)
        self.get('me',401)
        for _ in range(11):
            self.post('forgot',email='none@example.invalid')
        self.post('forgot',429,email='none@example.invalid')

    def test_billing_access_and_backup(self):
        self.login('owner')
        self.post('plan',name='Pilot',state='Enabled')
        self.post('sync')
        self.post('budget',plan='Professional')
        self.assertEqual(self.get('me').json()['budget']['monthly_eur'],200)
        fields=dict(email='member@example.invalid',plan='Pilot',starts='2026-01-01',ends='2099-01-01')
        self.post('subscription',**fields,state='Suspended')
        self.assertFalse(self.login('manager')['active'])
        self.get('tool?n=1',403)
        self.login('owner')
        self.post('subscription',**fields,state='Active')
        payment=dict(email='member@example.invalid',euros='123.45',billing='Test fixture')
        self.post('payment',**payment,reference='T',channel='Test provider')
        self.post('confirm',422,reference='T')
        self.post('payment',**payment,reference='B',channel='Bank transfer')
        self.post('confirm',reference='B')
        self.post('confirm',422,reference='B')
        self.assertEqual({x['cents'] for x in self.get('me').json()['payments']},{12345})
        self.post('backup')
        snapshot=next((self.root/'backups').glob('*.sqlite3'))
        self.post('subscription',**fields,state='Terminated')
        app.restore(snapshot)
        self.get('me',401)
        self.assertTrue(self.login('manager')['active'])
        app.initialise()
        with app.closing(app.connect()) as db:
            self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0],'ok')
            self.assertFalse(db.execute('PRAGMA foreign_key_check').fetchall())

    def test_restricted_edition(self):
        self.assertEqual(self.login('owner')['institutions'],['A','B'])
        data=dict(product='Sofia Brief',title='Mission A only',period='December 2026',evidence='E-EDP')
        self.post('draft',422,**data,audience='Unknown')
        key=str(self.post('draft',**data,audience='A').json()['id'])
        self.post('draft',422,**data,id=key,audience='')
        self.post('render',id=key)
        self.post('approve',id=key)
        self.post('publish',422,id=key,consent='Release to subscribers')
        self.post('publish',id=key,consent='Release to subscribers',audience='A')
        for person in ('member','manager'):
            self.assertEqual(self.login(person)['publications'][0]['audience'],'A')
            self.assertEqual(self.get('record?id=E-EDP').json()['editions'][0]['title'],data['title'])
            self.get('file?id='+key+'&ext=pdf')
            self.post('bookmark',category='My briefings',item=key)
        for person in ('other','trial','single'):
            self.assertFalse(self.login(person)['publications'])
            self.assertFalse(self.get('record?id=E-EDP').json()['editions'])
            self.assertNotIn(data['title'],self.get('search?q=Mission').text)
            self.get('file?id='+key+'&ext=html',404)
            self.get('file?id='+key+'&ext=pdf',404)
            self.get('edition?id='+key,404)
            self.post('bookmark',404,category='My briefings',item=key)
        self.login('owner')
        self.post('archive',id=key)
        self.assertFalse(self.login('member')['bookmarks'])

    def test_workflow(self):
        self.login('analyst')
        data=dict(product='Sofia Brief',title='Review copy',period='December 2026',evidence='E-EDP E-LIMIT',body='')
        key=str(self.post('draft',**data).json()['id'])
        self.assertTrue(self.get('edition?id='+key).json()['body'])
        self.post('render',id=key)
        self.post('approve',403,id=key)
        self.login('editor')
        self.post('approve',id=key)
        self.post('publish',403,id=key,consent='Release to subscribers')
        self.assertFalse(self.login('member')['publications'])
        self.get('file?id='+key+'&ext=pdf',404)
        self.login('owner')
        self.post('publish',422,id=key)
        self.post('publish',id=key,consent='Release to subscribers')
        self.assertEqual(self.login('member')['publications'][0]['stage'],'Published')
        self.get('edition?id='+key,403)
        self.assertTrue(self.get('file?id='+key+'&ext=pdf').content.startswith(b'%PDF'))
        self.assertIn('Georgi Bakyov, PhD',self.get('file?id='+key+'&ext=html').text)
        self.assertEqual(self.get('record?id=E-EDP').json()['editions'][0]['title'],data['title'])
        path=next((self.root/'editions').glob('*/approved/*.pdf'))
        path.write_bytes(b'changed test fixture')
        self.get('file?id='+key+'&ext=pdf',409)
        self.login('owner')
        self.post('archive',id=key)
        self.login('member')
        self.get('file?id='+key+'&ext=html',404)

if __name__=='__main__':
    unittest.main()
