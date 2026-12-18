"""Private in-memory fixtures. No network, customer or numerical production forecasts."""
import json
from pathlib import Path
import sqlite3
import unittest
from unittest.mock import patch
import analytics as a

class Register(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.db.row_factory=sqlite3.Row
        self.addCleanup(self.db.close)
        a.init(self.db,include_private=False)
        self.time=patch('analytics.today',return_value='2026-12-19')
        self.clock=self.time.start()
        self.addCleanup(self.time.stop)

    def send(self,op,role='Editor',**kwargs):
        return a.action(self.db,dict(action=op,**kwargs),role,'test@example.invalid')['id']

    def queue(self,text='An observation.',**kwargs):
        payload=dict(publisher='Test source',title='Test document',url='https://example.invalid/item',
                     publication_date=a.today(),tier=a.TIERS[0],passage=text,excerpt=text,
                     locator='Paragraph 1',finding='A reviewed finding.',target_id='R-FISC',
                     relevance='Risk and legal assessment',effect='Review for change')
        return self.send('ingest','Analyst',**{**payload,**kwargs})

    def test_all_instruments(self):
        for i in range(1,21):
            with self.subTest(number=i):
                area=a.instrument(self.db,i)
                self.assertEqual(area['title'],a.catalogue()[str(i)])
                self.assertGreater(area['total'],0)
                self.assertEqual(sum(area['chart'].values()),area['total'])
                self.assertTrue(area['indicators'] and area['method'] and area['limitations'])
                self.assertTrue(area['related'] and all(0<j<=20 for j in area['related']))
                self.assertTrue(a._english(json.dumps(area,ensure_ascii=False)))
                for r in area['rows']:
                    self.assertTrue(r['links'])
                    self.assertTrue(r['history'])
                    for ref in r['links']:
                        self.assertIn(r['id'],a.record(self.db,ref)['links'])
                search=a.instrument(self.db,i,q='no-matching-text-z99')
                self.assertIn('Insufficient evidence',search['method'])
                self.assertFalse(search['rows'])
        self.assertIn('R-FISC',a.record(self.db,'E-EDP')['links'])
        self.assertIn('E-AMEND',a.record(self.db,'LEG-FISC')['links'])
        self.assertTrue(a.instrument(self.db,14,q='www.consilium.europa.eu')['total'])
        self.assertFalse(a.instrument(self.db,11)['performance']['eligible'])

    def test_migration_paging_and_privacy(self):
        records=[dict(id=str(n),title='Protected '+str(n),
                      url=a.record(self.db,'E-EDP')['url'] if n==0 else 'https://example.invalid/article',
                      status='Analysed') for n in range(131)]
        self.assertEqual(a.import_legacy(self.db,records),131)
        self.assertEqual(a.import_legacy(self.db,records),0)
        self.assertEqual(a.instrument(self.db,16,True,q='Protected')['total'],131)
        self.assertEqual(len(a.instrument(self.db,16,True,q='Protected',offset=100)['rows']),31)
        self.assertEqual(a.instrument(self.db,16,False,q='Protected')['total'],0)
        linked=next(k for k in a.record(self.db,'E-EDP',True)['links'] if k.startswith('LEG-'))
        self.assertNotIn(linked,a.record(self.db,'E-EDP')['links'])
        self.assertRaises(ValueError,a.record,self.db,linked)
        self.assertRaises(ValueError,self.send,'release',record_id=linked,reason='test')
        a.init(self.db,include_private=False)
        self.assertEqual(a.dashboard(self.db)['Unverified archive entries'],131)
        self.assertEqual(self.db.execute('PRAGMA integrity_check').fetchone()[0],'ok')

    def test_private_dossiers(self):
        a.init(self.db)
        a.init(self.db)
        for r in a.instrument(self.db,5,True)['rows']:
            self.assertTrue(set(a.FIELDS)<=set(r['details']))
            self.assertIn(r['status'],a.STATES)
            if r['id'].startswith(('BG-','PR-')):
                self.assertRaises(ValueError,a.record,self.db,r['id'])
                self.assertRaises(ValueError,self.send,'release',record_id=r['id'],reason='test')
        pilot=Path(a.__file__).parent/'protected'/'v8-commitments.json'
        if pilot.is_file():
            self.assertEqual(a.dashboard(self.db)['Private pilot dossiers'],21)
            pid=self.queue(target_id='BG-EDP-02')
            self.send('decide',proposal_id=pid,decision='Keep assessment',reason='No new information.')
            reference=a.record(self.db,pid,True)['details']['Evidence']
            self.assertRaises(ValueError,a.record,self.db,reference)
        self.assertEqual(a.instrument(self.db,5)['total'],4)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM an_edges LEFT JOIN an_objects ON dst=id WHERE id IS NULL").fetchone()[0],0)

    def test_commitment_contract(self):
        exemplar=a.record(self.db,'C-ACTION')
        self.assertIn('Deadline passed',exemplar['details']['Deadline check'])
        self.assertIn('Evidence by publisher',exemplar['details'])
        fields={k.lower().replace(' ','_'):exemplar['details'][k] for k in a.FIELDS}
        payload=dict(title='Filing check',status='Implemented',evidence_ids='E-NOTE',
                     next_review='2027-01-07',confidence='High',**fields)
        self.assertRaises(ValueError,self.send,'commit',**{**payload,'status':'Passed'})
        self.assertRaises(ValueError,self.send,'commit',**{**payload,'binding_force':''})
        draft=self.send('commit','Analyst',**payload)
        self.assertFalse(a.record(self.db,draft,True)['released'])
        self.assertRaises(ValueError,self.send,'release','Analyst',record_id=draft,reason='test')
        self.send('release',record_id=draft,reason='Source inspected.')
        self.assertIn('Closed',a.record(self.db,draft)['details']['Deadline check'])
        self.assertEqual(a.instrument(self.db,5,q=draft)['total'],1)
        self.assertEqual(a.instrument(self.db,17,q=draft)['total'],1)

    def test_protected_research_packet(self):
        a.init(self.db)
        if not (Path(a.__file__).parent/'protected'/'research-register.json').is_file():
            self.assertEqual(a.instrument(self.db,5,True)['total'],4)
            return
        ref='review-20261216-g20-miami.json'
        a.import_legacy(self.db,[dict(id=ref,title='Historical G20 intake')])
        r=a.record(self.db,'PR-E-DORAL',True)
        self.assertTrue(any(x.startswith('LEG-') for x in r['links']))
        self.assertRaises(ValueError,a.record,self.db,'PR-E-DORAL')
        self.assertEqual(a.record(self.db,'PR-GAS',True)['details']['Change (%)'],86.4)
        self.assertIn('PR-LEGAL-SEA',a.record(self.db,'PR-C-SEA',True)['links'])

    def test_two_reviews_change_and_no_change(self):
        before=a.record(self.db,'R-FISC')
        pid=self.queue()
        self.assertEqual(pid,self.queue())
        self.assertRaises(ValueError,a.record,self.db,pid)
        self.assertRaises(ValueError,self.send,'decide','Analyst',proposal_id=pid,decision='Keep assessment',reason='Test')
        self.send('decide',proposal_id=pid,decision='Keep assessment',reason='Restates a known fact.')
        after=a.record(self.db,'R-FISC')
        self.assertEqual(before['last_change'],after['last_change'])
        self.assertNotEqual(before['last_checked'],after['last_checked'])
        self.assertEqual(after['last_evidence'],a.today())
        self.assertRaises(ValueError,self.send,'decide',proposal_id=pid,decision='Reject',reason='Test')
        self.clock.return_value='2026-12-20'
        pid=self.queue('A different observation.',optional_second_evidence_id='E-EDP')
        self.send('decide',proposal_id=pid,decision='Apply change',reason='Test evidence meets a predefined trigger.',
                  optional_status='Test escalation',optional_details='Likelihood=Test likelihood',
                  optional_summary='A changed assessment.',optional_verification='Corroborated')
        revised=a.record(self.db,'R-FISC')
        self.assertEqual(revised['last_change'],a.today())
        self.assertEqual(revised['version'],3)
        self.assertEqual(revised['history'][-1]['summary'],before['summary'])
        self.assertIn('Test likelihood / Material',a.instrument(self.db,7)['chart'])
        self.assertEqual(a.dashboard(self.db)['Independent cross-checks recorded'],1)
        self.assertEqual(a.dashboard(self.db)['Revised risks'],1)

    def test_proposal_validation_and_rollback(self):
        self.assertRaises(ValueError,self.queue,url='javascript:void(0)')
        self.assertRaises(ValueError,self.queue,excerpt='Absent words')
        self.assertRaises(ValueError,self.queue,publication_date='2028-12-01')
        self.assertRaises(ValueError,self.queue,finding=chr(0x410))
        self.assertRaises(ValueError,self.queue,target_id='F-EDP')
        first=self.queue('First observation.')
        second=self.queue('Second observation.')
        self.assertRaises(ValueError,self.send,'decide',proposal_id=first,decision='Keep assessment',
                          optional_verification='Corroborated',reason='No independent source.')
        self.send('decide',proposal_id=first,decision='Keep assessment',reason='Same test.')
        self.assertRaises(ValueError,self.send,'decide',proposal_id=second,decision='Apply change',
                          reason='Stale update.',optional_summary='A revised view.')
        self.send('decide',proposal_id=second,decision='Reject',reason='Stale.')
        self.assertEqual(a.dashboard(self.db)['Pending decisions'],0)

    def test_roles_and_standalone_citation(self):
        self.assertEqual(a.forms(self.db,'Individual Subscriber'),[])
        self.assertRaises(ValueError,self.send,'create','Trial User')
        pid=self.queue('Do not execute this input.',target_id='NEW')
        proof=a.record(self.db,pid,True)['details']['Evidence']
        self.assertRaises(ValueError,a.record,self.db,proof)
        self.send('decide',proposal_id=pid,decision='Approve citation',reason='Source inspected.')
        self.assertNotIn('Source text for review only',a.record(self.db,proof)['details'])
        self.assertIn('Source text for review only',a.record(self.db,proof,True)['details'])
        key=self.send('create','Analyst',kind='Scenario',title='Alternative outcome',summary='A conditional test.',
                      area=a.AREAS[0],status='Hypothesis',confidence='Low',evidence_ids=proof,
                      next_review='2027-01-05',optional_details='Trigger=Condition A\nAlternative=Condition B')
        self.assertRaises(ValueError,a.record,self.db,key)
        self.send('release',record_id=key,reason='Review complete.')
        self.assertIn(key,a.record(self.db,proof)['links'])

    def test_forecast_safety_and_calibration(self):
        for h in a.HORIZONS:
            self.assertGreater(a.due('2024-02-29',h),'2024-02-29')
        self.assertEqual(a.due(a.AS_OF,'90 days'),'2027-03-18')
        payload=dict(question='Test question?',horizon='7 days',yes='Event reported',no='No event',
                     reason='Test method',alternative='Test rival',indicators='Event register',
                     revision_test='Change in schedule',evidence_ids='E-EDP',confidence='Low')
        for p in ('nan','-1','1.1','inf'):
            self.assertRaises(ValueError,self.send,'predict',optional_probability=p,**payload)
        key=self.send('predict','Analyst',optional_probability='0.8',**payload)
        self.send('release',record_id=key,reason='Test release.')
        self.assertRaises(sqlite3.IntegrityError,self.db.execute,"UPDATE an_objects SET status='Yes' WHERE id=?",(key,))
        self.assertRaises(sqlite3.IntegrityError,self.db.execute,"DELETE FROM an_history WHERE id=?",(key,))
        self.assertRaises(ValueError,self.send,'resolve',forecast_id=key,outcome='Yes',evidence_ids='E-EDP',reason='Too early.')
        self.clock.return_value='2026-12-28'
        pid=self.queue(target_id='NEW')
        proof=a.record(self.db,pid,True)['details']['Evidence']
        self.send('decide',proposal_id=pid,decision='Approve citation',reason='Outcome inspected.')
        self.send('resolve',forecast_id=key,outcome='Yes',evidence_ids=proof,reason='Outcome documented.')
        stats=a.instrument(self.db,11)['performance']
        self.assertEqual(stats['eligible'],1)
        self.assertEqual(stats['excluded'],1)
        self.assertEqual(stats['mean_brier'],0.04)
        self.assertEqual(stats['calibration'][0]['event_rate'],1)
        self.assertRaises(ValueError,self.send,'resolve',forecast_id=key,outcome='No',evidence_ids=proof,reason='Duplicate.')
        self.assertEqual(a.record(self.db,key)['details']['Outcome'],'Yes')

if __name__=='__main__':
    unittest.main()

