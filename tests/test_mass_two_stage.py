import collections, io, json, sys, time, unittest
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'engine'))
import mass_intelligence as m
from source_coverage import coverage

TEXT='The Council of the European Union adopted the decision on sanctions on 4 May. '*20

class Fake:
    """Screening and full analysis in one fake: relevance is read from the document URL (…/rN-…)."""
    run_limit=float('inf')
    def __init__(self,fail_screening=False):
        self.calls=0;self.screening=[];self.full=[];self.fail_screening=fail_screening
    def __call__(self,prompt,payload,max_tokens=3000):
        self.calls+=1
        if prompt==m.TRIAGE_PROMPT:
            self.screening.append([d['id'] for d in payload['documents']])
            if self.fail_screening:raise ValueError('invalid_json')
            return {'documents':[{'id':d['id'],'relevance':int(d['title'][1]),'summary':'Резюме','entities':['BGR'],'topics':[],
                                  'facts':[{'statement':'Решение','anchor':'adopted the decision on sanctions'}]} for d in payload['documents']]},'fake'
        self.full.append(payload['parts'][0]['id'])
        return {'parts':[{'id':p['id'],'summary':'Пълен анализ','facts':[],'entities':[],'topics':[]} for p in payload['parts']]},'fake'

def records(n,relevance=lambda i:i%4,path=''):
    rows=[{'url':f'https://example.org/{path}r{relevance(i)}-{i}','title':f'r{relevance(i)} document {i}'} for i in range(n)]
    return m.sync(rows,{},time.time())

def run(state,fake,**kw):
    stats=collections.Counter()
    m.process_due(list(state.items()),fake,{'BGR':'България'},{},{'example.org','doi.org'},lambda:None,{},time.monotonic()+20,
                  retriever=lambda u:TEXT+u,stats=stats,triage=fake,**kw)
    return stats

class TwoStageTests(unittest.TestCase):
    def test_packed_screening_and_full_analysis_only_when_relevant(self):
        state=records(13);fake=Fake()
        stats=run(state,fake,pack=6)
        self.assertEqual([len(b) for b in fake.screening],[6,6,1])
        self.assertEqual(fake.screening[0],['d1','d2','d3','d4','d5','d6'])
        by=collections.defaultdict(list)
        for r in state.values():by[r['triage']['relevance']].append(r)
        self.assertTrue(all(r['state']=='skipped' and r['skip_reason']=='not_relevant' and not r['chunks'] for r in by[0]))
        self.assertTrue(all(r['state']=='analysed' and r['depth']=='triage' and r['chunks']['0']['facts'] for r in by[1]))
        self.assertTrue(all(r['state']=='analysed' and 'depth' not in r and r['chunks']['0']['summary']=='Пълен анализ' for r in by[2]+by[3]))
        self.assertEqual(len(fake.full),len(by[2])+len(by[3]))
        self.assertEqual(stats['triage_requests'],3)
        pub=m.public_record('k'*64,by[1][0])
        self.assertEqual(pub['depth'],'triage');self.assertIn('Кратък документален преглед',pub['label'])
    def test_screened_documents_are_not_requested_again_when_unchanged(self):
        state=records(4,relevance=lambda i:1);fake=Fake()
        run(state,fake,workers=2)
        for r in state.values():r['due']=0
        again=Fake();run(state,again)
        self.assertEqual(again.calls,0)
        self.assertTrue(all(r['state']=='analysed' for r in state.values()))
    def test_relevant_documents_from_an_earlier_screening_get_full_analysis(self):
        state=records(3,relevance=lambda i:3)
        for r in state.values():r.update(triage={'relevance':3,'model':'x','at':1},state='pending')
        fake=Fake();run(state,fake)
        self.assertEqual(fake.screening,[]);self.assertEqual(len(fake.full),3)
    def test_out_of_scope_sections_are_screened_without_any_request(self):
        state=records(3,path='teach/');fake=Fake()
        stats=run(state,fake)
        self.assertEqual(fake.calls,0);self.assertEqual(stats['out_of_scope'],3)
        self.assertTrue(all(r['skip_reason']=='out_of_scope' for r in state.values()))
    def test_failed_packed_request_does_not_count_against_documents(self):
        state=records(6);fake=Fake(fail_screening=True)
        stats=run(state,fake)
        self.assertEqual(stats['triage_batch_failure'],6)
        self.assertTrue(all(r['state']=='retry' and r.get('attempts',0)==0 and r['due']>time.time() for r in state.values()))
    def test_repeated_screening_failures_fall_back_to_single_analysis(self):
        state=records(2);fake=Fake(fail_screening=True)
        run(state,fake)
        for r in state.values():r['due']=0
        run(state,fake)
        for r in state.values():r['due']=0
        again=Fake(fail_screening=True);run(state,again)
        self.assertEqual(again.screening,[]);self.assertEqual(len(again.full),2)
        self.assertTrue(all(r['state']=='analysed' for r in state.values()))
    def test_retry_limit(self):
        state=records(1,relevance=lambda i:3)
        r=next(iter(state.values()));r.update(triage={'relevance':3},attempts=m.MAX_ATTEMPTS-1)
        def bad(*a,**k):raise ValueError('invalid_json')
        bad.calls=0;bad.run_limit=float('inf')
        m.process_due(list(state.items()),bad,{}, {},{'example.org'},lambda:None,{},time.monotonic()+5,retriever=lambda u:TEXT,triage=bad)
        self.assertEqual((r['state'],r['skip_reason']),('skipped','retry_limit'))
    def test_resolver_documents_analyse_the_opening_only(self):
        rows=[{'url':'https://doi.org/10.1/x','title':'r3 article'}];state=m.sync(rows,{},time.time())
        fake=Fake()
        m.process_due(list(state.items()),fake,{}, {},{'doi.org'},lambda:None,{},time.monotonic()+5,
                      retriever=lambda u:TEXT*20,triage=fake)
        r=next(iter(state.values()))
        self.assertEqual(len(fake.full),1);self.assertEqual(r['state'],'analysed');self.assertGreater(r['expected_parts'],1)
    def test_backlog_ageing(self):
        now=time.time();old=now-10*m.DAY
        recs={'a':{'current':True,'state':'pending','first_seen':old,'chunks':{}},
              'b':{'current':True,'state':'pending','first_seen':now,'chunks':{}},
              'c':{'current':True,'state':'retry','first_seen':old,'chunks':{},'triage':{'relevance':3}},
              'd':{'current':True,'state':'partial','first_seen':old,'chunks':{'0':{}}}}
        self.assertEqual(m.age_backlog(recs,now,7),1)
        self.assertEqual([k for k,r in recs.items() if r['state']=='indexed'],['a'])
        self.assertEqual(m.age_backlog(recs,now+5*m.DAY,7),1)
        self.assertEqual(recs['c']['state'],'indexed')
    def test_coverage_distinguishes_screening_from_navigation(self):
        recs={str(i):{'current':True,'meta':{'url':'https://a.org/'+str(i)},**s} for i,s in enumerate(
            [{'state':'skipped','error':'navigation_page'},{'state':'skipped','skip_reason':'not_relevant'},{'state':'indexed'},{'state':'analysed'}])}
        t=coverage(recs,{'a.org'},lambda u:'a.org')['totals']
        self.assertEqual(t,{'skipped_navigation':1,'screened_out':1,'aged_out':1,'analysed':1})

class Response(io.BytesIO):
    def __init__(self,body,headers=None):super().__init__(json.dumps(body).encode());self.headers=headers or {}
    def __enter__(self):return self
    def __exit__(self,*a):return False

def ok(model='m',content='{"parts":[]}'):
    return {'model':model,'choices':[{'finish_reason':'stop','message':{'content':content}}],'usage':{'prompt_tokens':10,'completion_tokens':5}}

class ProviderTests(unittest.TestCase):
    def groq(self,models=('a/model-70b','b/model-120b')):
        r=m.Router('k',{},lambda:None,None,run_limit=float('inf'),models=list(models),provider='groq');r.spacing=0;return r
    def test_groq_request_has_no_openrouter_fields_and_rests_model(self):
        r=self.groq();sent=[]
        def fake(req,timeout=0):sent.append(json.loads(req.data));return Response(ok(),{'x-ratelimit-limit-tokens':'8000'})
        with mock.patch.object(m,'urlopen',fake):
            r('p',{})
        self.assertTrue(sent[0]['model'] and 'provider' not in sent[0] and 'reasoning' not in sent[0])
        self.assertIn(sent[0]['model'],r.cooldown)
    def test_groq_daily_limit_rests_one_model_and_continues(self):
        r=self.groq();seen=[]
        def fake(req,timeout=0):
            model=json.loads(req.data)['model'];seen.append(model)
            if len(seen)==1:
                raise HTTPError(req.full_url,429,'x',{},io.BytesIO(json.dumps({'error':{'message':'Rate limit reached on tokens per day (TPD): Limit 200000. Please try again in 7m12s'}}).encode()))
            return Response(ok(model),{'x-ratelimit-limit-tokens':'8000'})
        with mock.patch.object(m,'urlopen',fake):
            obj,used=r('p',{})
        self.assertEqual(len(set(seen)),2);self.assertIsNone(r.remaining)
        self.assertEqual(r.errors['model_daily_limit'],1)
    def test_paid_tier_stops_secondary_provider(self):
        r=self.groq()
        with mock.patch.object(m,'urlopen',lambda req,timeout=0:Response(ok(),{'x-ratelimit-limit-tokens':'250000'})):
            with self.assertRaises(m.Quota):r('p',{})
        self.assertEqual(r.remaining,0);self.assertTrue(r.exhausted())
    def test_pool_uses_next_provider(self):
        class R:
            def __init__(self,name,exc=None):self.name=name;self.exc=exc;self.calls=0;self.successes=0
            def exhausted(self):return False
            def __call__(self,*a):
                self.calls+=1
                if self.exc:raise self.exc
                self.successes+=1;return {'ok':1},self.name
        p=m.Pool(R('a',m.Quota()),None,R('b'))
        self.assertEqual(p('x',{})[1],'b');self.assertEqual((p.calls,p.successes),(2,1))
        with self.assertRaises(m.Quota):m.Pool(R('a',m.Quota()))('x',{})
        with self.assertRaises(ValueError):m.Pool(R('a',ValueError('models_temporarily_unavailable')))('x',{})
    def test_groq_model_selection(self):
        data={'data':[{'id':'openai/gpt-oss-120b','context_window':131072},{'id':'whisper-large-v3','context_window':448},
                      {'id':'llama-3.1-8b-instant','context_window':131072},{'id':'qwen/qwen3-32b','context_window':131072},
                      {'id':'meta-llama/llama-prompt-guard-2-86m','context_window':512},{'id':'x/old-70b','context_window':131072,'active':False}]}
        self.assertEqual(m.groq_models('k',fetcher=lambda:data),['openai/gpt-oss-120b','qwen/qwen3-32b'])
        self.assertEqual(m.groq_models('k',fetcher=lambda:(_ for _ in ()).throw(OSError())),[])
    def test_truncated_packed_screening_keeps_complete_documents(self):
        cut='{"documents":[{"id":"d1","relevance":2,"summary":"А","facts":[]},{"id":"d2","relevance":0},{"id":"d3","relevance":1,"summary":"Б","fac'
        self.assertEqual([d['id'] for d in m.salvage_documents(cut)['documents']],['d1','d2'])
        self.assertIsNone(m.salvage_documents('{"summary":"x"'))
        r=m.Router('k',{},lambda:None,None,run_limit=float('inf'),models=['a/model-70b']);r.spacing=0
        answer={'model':'a/model-70b','choices':[{'finish_reason':'length','message':{'content':cut}}],'usage':{}}
        with mock.patch.object(m,'urlopen',lambda req,timeout=0:Response(answer)):
            obj,_=r(m.TRIAGE_PROMPT,{})
        self.assertEqual(len(obj['documents']),2)
    def test_screening_wrappers(self):
        doc={'id':'d1','relevance':0}
        for obj in ([doc],{'results':[doc]},doc,{'d1':{'relevance':0}}):
            self.assertEqual(m.validate_triage(obj,[{'id':'d1','text':'x'}],{},{}),{'d1':{'relevance':0}})
        with self.assertRaises(ValueError):m.validate_triage({'summary':'x'},[{'id':'d1','text':'x'}],{},{})
    def test_model_failing_on_content_rests_for_the_day(self):
        r=m.Router('k',{},lambda:None,None,run_limit=float('inf'),models=['bad/model-70b']);r.spacing=0
        def fake(req,timeout=0):
            model=json.loads(req.data)['model']
            return Response({'model':model,'choices':[{'finish_reason':'length','message':{'content':'{"x":'}}],'usage':{}})
        with mock.patch.object(m,'urlopen',fake):
            for _ in range(3):
                with self.assertRaises(ValueError):r('p',{})
        self.assertTrue(r.unhealthy('bad/model-70b'))
        fresh=m.Router('k',r.ledger,lambda:None,None,run_limit=float('inf'),models=['bad/model-70b','good/model-70b'])
        self.assertEqual(fresh.candidates(),['good/model-70b'])
    def test_relevance_two_gets_opening_part_only(self):
        state=records(2,relevance=lambda i:2+i);fake=Fake()
        m.process_due(list(state.items()),fake,{}, {},{'example.org'},lambda:None,{},time.monotonic()+20,
                      retriever=lambda u:TEXT*20+u,triage=fake)
        parts={r['triage']['relevance']:len(r['chunks']) for r in state.values()}
        self.assertEqual(parts[2],1);self.assertGreater(parts[3],1)
        self.assertTrue(all(r['state']=='analysed' for r in state.values()))
    def test_wait_hint(self):
        self.assertEqual(m.wait_hint('Please try again in 7m12.5s'),432.5)
        self.assertEqual(m.wait_hint('',{'retry-after':'30'}),30.0)
        self.assertIsNone(m.wait_hint('no hint'))

if __name__=='__main__':unittest.main()
