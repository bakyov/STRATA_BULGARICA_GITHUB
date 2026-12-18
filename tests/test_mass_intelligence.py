import json, tempfile, unittest, sys, time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'engine'))
import mass_intelligence as m

class MassTests(unittest.TestCase):
    def test_dedup_and_version(self):
        rows=[{'url':'https://example.org/a#x','title':'A','entity':'BGR'},
              {'url':'https://example.org/a','title':'A','entity':'FRA'}]
        state=m.sync(rows,{},1)
        self.assertEqual(len(state),1)
        r=next(iter(state.values()))
        self.assertEqual(r['meta']['entities'],['BGR','FRA'])
        r['state']='analysed'
        self.assertEqual(next(iter(m.sync(rows,state,2).values()))['state'],'analysed')
        rows[0]['title']='Changed'
        # Enriched metadata does not discard a completed analysis; the body hash decides on the next due date.
        self.assertEqual(next(iter(m.sync(rows,state,3).values()))['state'],'analysed')
        self.assertIn('Changed',r['meta']['titles'])
    def test_paid_fallback_synthesis_scope(self):
        route=object.__new__(m.FallbackSynthesisRouter)
        for group in ('entity:BGR','pair:BGR:USA','topic:legal','multi:BGR:ROU:GRC'):
            self.assertTrue(route.admissible({'group':group,'documents':[{}]}))
        self.assertFalse(route.admissible({'parts':[{'text':'Raw document'}]}))
        self.assertFalse(route.admissible({'group':'invalid','documents':[{}]}))
        self.assertFalse(route.admissible({'tasks':[{'group':'topic:legal'},{'group':'invalid'}],'documents':[{}]}))

    def test_anchor(self):
        parts=[{'id':'0','text':'This is an exact passage from a public document.'}]
        obj={'parts':[{'id':'0','summary':'Резюме','facts':[{'statement':'Твърдение','anchor':'an exact passage'}],
                       'entities':['BGR'],'topics':['legal']}]}
        result=m.validate_parts(obj,parts,{'BGR':'България'},{'legal':'Право'})
        self.assertEqual(result['0']['facts'][0]['anchor'], 'an exact passage')
        self.assertEqual(result['0']['facts'][0]['anchor_hash'], m.digest('an exact passage'))
        obj['parts'][0]['facts'][0]['anchor']='not actually present'
        # An unanchored fact is never published; the anchored summary survives.
        result=m.validate_parts(obj,parts,{'BGR':'България'},{'legal':'Право'})
        self.assertEqual(result['0']['facts'],[])
        self.assertEqual(result['0']['dropped_facts'],1)
        obj['parts'][0]['summary']=''
        with self.assertRaises(ValueError):m.validate_parts(obj,parts,{'BGR':'България'},{'legal':'Право'})
    def test_whitespace_and_unknown_codes(self):
        parts=[{'id':'0','text':'The Council\nadopted   the decision on 4 May.'}]
        obj={'parts':[{'id':'0','summary':'Резюме','facts':[{'statement':'Твърдение','anchor':'The Council adopted the decision'}],
                       'entities':['BGR','XXX'],'topics':['legal','nope']}]}
        r=m.validate_parts(obj,parts,{'BGR':'България'},{'legal':'Право'})['0']
        self.assertEqual(len(r['facts']),1)
        self.assertEqual((r['entities'],r['topics']),(['BGR'],['legal']))
    def test_json_answer_tolerates_fences(self):
        self.assertEqual(m.json_answer('```json\n{"a":1}\n```'),{'a':1})
        self.assertEqual(m.json_answer('Ето: {"a":2} край'),{'a':2})
        for bad in ('',None,'no json'):
            with self.assertRaises(ValueError):m.json_answer(bad)
    def test_free_models_prefer_non_reasoning_and_zero_price(self):
        data={'data':[
            {'id':'a/think:free','pricing':{'prompt':'0','completion':'0'},'context_length':128000,'supported_parameters':['reasoning','response_format']},
            {'id':'b/plain:free','pricing':{'prompt':'0','completion':'0'},'context_length':64000,'supported_parameters':['response_format']},
            {'id':'c/paid','pricing':{'prompt':'0.1','completion':'0.2'},'context_length':128000},
            {'id':'d/costly:free','pricing':{'prompt':'0','completion':'0','request':'0.01'},'context_length':128000},
            {'id':'e/small:free','pricing':{'prompt':'0','completion':'0'},'context_length':4000}]}
        self.assertEqual(m.free_text_models('k',fetcher=lambda:data),['b/plain:free','a/think:free'])
        data['data']+= [{'id':'x/toolcall:free','pricing':{'prompt':'0','completion':'0'},'context_length':128000,'supported_parameters':['response_format']},
                        {'id':'google/gemma-4-31b-it:free','pricing':{'prompt':'0','completion':'0'},'context_length':128000,'supported_parameters':['response_format']}]
        ranked=m.free_text_models('k',fetcher=lambda:data)
        self.assertEqual(ranked[0],'google/gemma-4-31b-it:free')
        self.assertNotIn('openrouter/free',ranked)
        self.assertEqual(m.free_text_models('k',fetcher=lambda:{'data':[]}),['openrouter/free'])
        self.assertNotIn('x/toolcall:free',ranked)
    def test_small_models_are_not_used(self):
        for small in ('liquid/lfm-3-1.7b:free','mistralai/mistral-7b-instruct:free','google/gemma-3-12b-it:free'):
            self.assertTrue(m.too_small(small),small)
        for large in ('google/gemma-4-26b-a4b-it:free','meta-llama/llama-3.3-70b-instruct:free','openai/gpt-oss-20b:free','qwen/qwen3-235b-a22b:free','baidu/ernie-5.5-flash-preview:free'):
            self.assertFalse(m.too_small(large),large)
    def test_routing_mismatch_is_brief_and_parameters_not_required(self):
        import io
        from urllib.error import HTTPError
        sent=[]
        def refuse(req,timeout=0):
            sent.append(json.loads(req.data))
            raise HTTPError(req.full_url,404,'nf',{},io.BytesIO(b'{"error":{"message":"No endpoints found that can handle the requested parameters."}}'))
        original=m.urlopen;m.urlopen=refuse
        try:
            r=m.Router('k',{},lambda:None,1000,run_limit=5,models=['a:free'])
            with self.assertRaises(m.ModelFailure):r.attempt('a:free','p',{},100)
        finally:m.urlopen=original
        self.assertFalse(sent[0]['provider']['require_parameters'])
        self.assertEqual(sent[0]['provider']['max_price'],{'prompt':0,'completion':0})
        self.assertLess(r.cooldown['a:free']-time.monotonic(),400)
        self.assertEqual(r.failures['a:free'],0)
        def throttled(model,prompt,payload,max_tokens):raise m.ModelFailure('provider_http_429',True)
        r2=m.Router('k',{},lambda:None,1000,run_limit=5,models=['a:free','b:free'])
        r2.attempt=throttled
        with self.assertRaises(ValueError):r2('p',{})
        self.assertEqual(sum(r2.failures.values()),0)
    def test_router_falls_back_to_next_model(self):
        r=m.Router('k',{},lambda:None,1000,run_limit=10,models=['bad:free','good:free'])
        seen=[]
        def attempt(model,prompt,payload,max_tokens):
            seen.append(model)
            if model=='bad:free':raise m.ModelFailure('incomplete_response length')
            return {'ok':1},model
        r.attempt=attempt
        self.assertEqual(r('p',{}),({'ok':1},'good:free'))
        self.assertEqual(seen,['bad:free','good:free'])
        self.assertEqual(m.free_text_models('k',fetcher=lambda:(_ for _ in ()).throw(OSError())),['openrouter/free'])
    def test_free_quota(self):
        q=m.free_quota('k',fetcher=lambda:{'data':{'free_model_daily_requests':{'limit':1000,'remaining':990,'used':10}}})
        self.assertEqual(q,{'limit':1000,'remaining':990,'used':10})
        self.assertIsNone(m.free_quota('k',fetcher=lambda:{'data':{}}))
    def test_provider_only_dispatch_ignores_local_attempt_count(self):
        import io
        from urllib.error import HTTPError
        from unittest.mock import patch
        day=m.dt.datetime.now(m.dt.timezone.utc).date().isoformat()
        ledger={day:{'requests':10000,'input_tokens':0,'output_tokens':0,'cost_usd':0}}
        sent=[]
        def refuse(req,timeout=0):
            sent.append(json.loads(req.data))
            raise HTTPError(req.full_url,429,'quota',{},io.BytesIO(b'{"error":{"message":"Free daily limit reached"}}'))
        r=m.Router('k',ledger,lambda:None,None,run_limit=float('inf'),models=['a:free'])
        r.spacing=0
        with patch.object(m,'urlopen',side_effect=refuse):
            with self.assertRaises(m.Quota):r.attempt('a:free','p',{},100)
            with self.assertRaises(m.Quota):r.attempt('a:free','p',{},100)
        self.assertEqual(len(sent),1)
        self.assertEqual(ledger[day]['requests'],10001)
        self.assertEqual(r.remaining,0)
        self.assertEqual(sent[0]['provider']['max_price'],{'prompt':0,'completion':0})
        self.assertEqual(r.errors['quota_http_429'],1)

    def test_provider_only_stops_if_provider_reports_zero_or_cost_detected(self):
        from unittest.mock import patch
        day=m.dt.datetime.now(m.dt.timezone.utc).date().isoformat()
        for remaining,cost in ((0,0),(None,0.01)):
            ledger={day:{'requests':0,'input_tokens':0,'output_tokens':0,'cost_usd':cost}}
            r=m.Router('k',ledger,lambda:None,None,run_limit=float('inf'),models=['a:free'],remaining=remaining)
            with patch.object(m,'urlopen') as dispatch:
                with self.assertRaises(m.Quota):r.attempt('a:free','p',{},100)
                dispatch.assert_not_called()

    def test_error_text_is_redacted(self):
        self.assertNotIn('sk-or-v1-secret',m.safe_error(ValueError('bad sk-or-v1-secret here')))
    def test_navigation_and_failure_isolation(self):
        rows=[{'url':'https://example.org/collection/eu-law.html','title':'Index'},
              {'url':'https://example.org/doc-ok','title':'Ok'},{'url':'https://example.org/doc-bad','title':'Bad'}]
        state=m.sync(rows,{},1)
        class Fake:
            calls=0;run_limit=20
            def __call__(self,prompt,payload):
                self.calls+=1
                if 'BAD' in payload['parts'][0]['text']:raise ValueError('invalid_json')
                return {'parts':[{'id':p['id'],'summary':'Резюме','facts':[],'entities':[],'topics':[]} for p in payload['parts']]},'fake'
        stats=__import__('collections').Counter()
        m.process_due(list(state.items()),Fake(),{}, {},{'example.org'},lambda:None,{},time.monotonic()+10,
                      retriever=lambda u:('BAD ' if 'bad' in u else 'good ')*200,stats=stats)
        by={r['meta']['url'].rsplit('/',1)[1]:r for r in state.values()}
        self.assertEqual(by['eu-law.html']['state'],'skipped')
        self.assertEqual(by['doc-ok']['state'],'analysed')
        self.assertEqual(by['doc-bad']['state'],'retry')
        self.assertIn('invalid_json',by['doc-bad']['error'])
        self.assertEqual(stats['navigation_page'],1)
    def test_long_document_partial_coverage_label(self):
        r={'meta':{'url':'https://example.org/a','titles':['A'],'dates':[],'entities':[]},'chunks':{}}
        fake=lambda prompt,payload:({'parts':[{'id':p['id'],'summary':'Резюме','facts':[],'entities':[],'topics':[]} for p in payload['parts']]},'fake')
        m.analyse(r,fake,{}, {},retriever=lambda u:'b'*(m.CHUNK*7))
        pub=m.public_record('k'*64,r)
        self.assertEqual((pub['part_count'],pub['expected_parts']),(m.MAX_PARTS,7))
        self.assertIn('първите 3 от 7',pub['label'])
    def test_partial_resume(self):
        r={'meta':{'url':'https://example.org/a'},'chunks':{}}
        source='a'*20000
        def fake(prompt,payload):
            return {'parts':[{'id':p['id'],'summary':'Резюме','facts':[],'entities':[],'topics':[]} for p in payload['parts']]},'fake'
        m.analyse(r,fake,{}, {},retriever=lambda u:source)
        self.assertEqual(r['state'],'analysed')
        self.assertEqual(len(r['chunks']),min(m.MAX_PARTS,-(-20000//m.CHUNK)))
        m.analyse(r,lambda *a: self.fail('unexpected request'),{}, {},retriever=lambda u:source)
    def test_synthesis_groups(self):
        r={'entities':['BGR','FRA','DEU'],'topics':['education']}
        g=m.groups([r])
        self.assertIn('pair:BGR:FRA',g)
        self.assertIn('multi:BGR:DEU:FRA',g)
        self.assertIn('topic:education',g)
    def test_batch_across_documents(self):
        rows=[{'url':'https://example.org/'+str(i),'title':'Doc '+str(i)} for i in range(3)]
        state=m.sync(rows,{},1)
        class Fake:
            calls=0
            run_limit=9
            def __call__(self,prompt,payload):
                self.calls+=1
                return {'parts':[{'id':p['id'],'summary':'Резюме','facts':[],'entities':[],'topics':[]} for p in payload['parts']]},'fake'
        router=Fake()
        m.process_due(list(state.items()),router,{}, {},{'example.org'},lambda:None,{},time.monotonic()+10,
                      retriever=lambda u: 'a'*400+u)
        self.assertEqual(router.calls,(len(rows)+m.BATCH-1)//m.BATCH)
        self.assertTrue(all(r['state']=='analysed' for r in state.values()))
    def test_parallel_workers_process_every_document_once(self):
        import threading
        rows=[{'url':'https://example.org/'+str(i),'title':'Doc '+str(i)} for i in range(24)]
        state=m.sync(rows,{},1)
        class Fake:
            run_limit=100
            def __init__(self):self.calls=0;self.live=0;self.peak=0;self.lock=threading.Lock();self.seen=[]
            def __call__(self,prompt,payload):
                with self.lock:self.calls+=1;self.live+=1;self.peak=max(self.peak,self.live);self.seen.append(payload['parts'][0]['id'])
                time.sleep(0.02)
                with self.lock:self.live-=1
                return {'parts':[{'id':p['id'],'summary':'Резюме','facts':[],'entities':[],'topics':[]} for p in payload['parts']]},'fake'
        router=Fake()
        m.process_due(list(state.items()),router,{}, {},{'example.org'},lambda:None,{},time.monotonic()+10,
                      retriever=lambda u:'a'*400+u,workers=6)
        self.assertTrue(all(r['state']=='analysed' for r in state.values()))
        self.assertEqual(len(router.seen),len(set(router.seen)))
        self.assertEqual(router.calls,24)
        self.assertGreater(router.peak,1)
    def test_quota_stops_all_workers(self):
        rows=[{'url':'https://example.org/'+str(i),'title':'Doc '+str(i)} for i in range(10)]
        state=m.sync(rows,{},1)
        class Fake:
            calls=0;run_limit=100
            def __call__(self,prompt,payload):
                self.calls+=1;raise m.Quota()
        m.process_due(list(state.items()),Fake(),{}, {},{'example.org'},lambda:None,{},time.monotonic()+10,
                      retriever=lambda u:'a'*400+u,workers=4)
        self.assertTrue(all(r['state']=='pending' and not r.get('error') for r in state.values()))
    def test_router_dispatch_is_serialised_but_requests_overlap(self):
        r=m.Router('k',{},lambda:None,1000,run_limit=10,models=['a:free'])
        self.assertTrue(hasattr(r,'lock'))
        r.attempt=lambda model,prompt,payload,max_tokens:({'ok':1},model)
        self.assertEqual(r('p',{}),({'ok':1},'a:free'))
    def test_error_code_and_permanent_failures(self):
        self.assertEqual(m.error_code('ValueError: robots disallows'),'robots')
        self.assertEqual(m.error_code('ValueError: insufficient_extracted_text'),'insufficient_extracted_text')
        self.assertEqual(m.error_code("UnicodeEncodeError: 'ascii' codec"),'UnicodeEncodeError')
        self.assertIn('robots',m.PERMANENT)
    def test_synthesis_queue_interleaves_types(self):
        docs=[{'id':str(i),'body_hash':str(i),'analysed_at':i,'entities':['BGR','EUR','UN'],'topics':['energy','rights']} for i in range(2)]
        queued=list(m.synthesis_queue(docs,{}))
        self.assertEqual([x[1].split(':')[0] for x in queued[:4]],['topic','pair','multi','entity'])
        old={x[1]:{'hash':x[3],'editorial_version':1} for x in queued}
        self.assertEqual(len(m.synthesis_queue(docs,old)),0)

    def test_synthesis_ignores_reordering_but_detects_extraction_changes(self):
        docs=[{'id':c*64,'title':'T','url':'https://example.org/'+c,'entities':['BGR'],'topics':[],
               'analysed_at':i,'body_hash':c,'parts':[{'summary':'Р','facts':[]}]} for i,c in enumerate('ab')]
        old={x[1]:{'hash':x[3],'editorial_version':1} for x in m.synthesis_queue(docs,{})}
        docs[0]['analysed_at']=10
        self.assertFalse(m.synthesis_queue(docs,old))
        docs[0]['parts'][0]['summary']='Променено резюме'
        self.assertEqual(len(m.synthesis_queue(docs,old)),1)

    def test_paid_usage_audit_separates_reported_and_estimated_cost(self):
        stat={}
        m.record_strategic_usage(stat,['topic:energy','pair:BGR:FRA'],0.03,True)
        m.record_strategic_usage(stat,['topic:energy'],0.01,False)
        audit=stat['routing_audit']
        self.assertEqual(audit['tasks'],{'topic':2,'pair':1})
        self.assertEqual(audit['batches']['pair+topic']['requests'],1)
        self.assertAlmostEqual(audit['reported_cost_usd'],0.03)
        self.assertAlmostEqual(audit['estimated_cost_usd'],0.01)
        self.assertAlmostEqual(audit['batches']['topic']['estimated_cost_usd'],0.01)

    def test_strategic_lane_is_separate_and_routine_work_is_free(self):
        docs=[{'id':c*64,'title':'T','url':'https://example.org/'+c,'entities':['BGR','FRA','DEU'],
               'topics':['energy','erasmus'],'analysed_at':1,'body_hash':c,
               'parts':[{'summary':'Р','facts':[]}]} for c in 'ab']
        class Fake:
            def __init__(self,closed=False):
                self.closed=closed;self.seen=[]
            def exhausted(self):return self.closed
            def __call__(self,prompt,payload,max_tokens):
                tasks=payload.get('tasks') or [payload]
                results=[]
                for task in tasks:
                    group=task['group'];self.seen.append(group)
                    ids=task.get('allowed_evidence_ids') or [d['id'] for d in payload['documents']]
                    results.append({'group':group,'analysis':'Съпоставка','evidence_ids':ids[:2]})
                return ({'results':results} if 'tasks' in payload else results[0]),'fake'
        free,paid=Fake(),Fake();old={}
        m.synthesise(docs,old,free,lambda:None,pack=3,strategic_router=paid)
        expected_paid={t[1] for t in m.synthesis_queue(docs,{}) if m.strategic_task(t)}
        self.assertIn('topic:energy',expected_paid)
        self.assertIn('pair:BGR:FRA',expected_paid)
        self.assertEqual(set(paid.seen),expected_paid)
        self.assertEqual(set(free.seen),set(m.groups(docs))-expected_paid)
        self.assertEqual(set(old),set(m.groups(docs)))
        free,paid=Fake(),Fake(closed=True)
        m.synthesise(docs,{},free,lambda:None,pack=3,strategic_router=paid)
        self.assertFalse(paid.seen)
        self.assertEqual(set(free.seen),set(m.groups(docs)))
        free,paid=Fake(),Fake()
        m.synthesise(docs,{},free,lambda:None,pack=3,strategic_router=paid,free_available=False)
        self.assertFalse(free.seen)
        self.assertEqual(set(paid.seen),expected_paid)

    def test_synthesis_resolves_short_references(self):
        docs=[{'id':c*64,'title':'T','url':'https://example.org/'+c,'entities':['BGR'],'topics':[],
               'analysed_at':1,'body_hash':c,'parts':[{'summary':'Р','facts':[]}]} for c in 'ab']
        old={}
        def fake(prompt,payload,max_tokens):
            self.assertEqual([d['id'] for d in payload['documents']],['d1','d2'])
            return {'analysis':'Съпоставка','evidence_ids':['d1','d2']},'fake'
        m.synthesise(docs,old,fake,lambda:None)
        self.assertEqual(set(old['entity:BGR']['evidence_ids']),{d['id'] for d in docs})
        self.assertEqual(set(old['entity:BGR']['versions']),{d['id'] for d in docs})

    def test_packed_syntheses_share_evidence_and_retry_only_missing(self):
        docs=[{'id':c*64,'title':'T','url':'https://example.org/'+c,'entities':['BGR','FRA'],'topics':['legal'],
               'analysed_at':1,'body_hash':c,'parts':[{'summary':'Р','facts':[]}]} for c in 'ab']
        old={};calls=[];missing=[]
        def fake(prompt,payload,max_tokens):
            calls.append(payload)
            if 'tasks' in payload:
                self.assertEqual(len(payload['documents']),2)
                self.assertEqual(len(payload['tasks']),3)
                tasks=payload['tasks']
                missing.append(tasks[1]['group'])
                return {'results':[{'group':t['group'],'analysis':'Съпоставка','evidence_ids':['d1','d2']}
                                   for i,t in enumerate(tasks) if i!=1]},'fake'
            return {'analysis':'Съпоставка','evidence_ids':['d1','d2']},'fake'
        m.synthesise(docs,old,fake,lambda:None,pack=3)
        self.assertEqual(set(old),set(m.groups(docs)))
        self.assertEqual(len(calls),3)
        self.assertIn(missing[0],[p.get('group') for p in calls])
        self.assertTrue(all(set(v['evidence_ids'])=={d['id'] for d in docs} for v in old.values()))

    def test_synthesis_batches_never_mix_different_evidence_sets(self):
        q=[(0,'topic:a',[{'id':'a'},{'id':'b'}],'1'),
           (0,'topic:b',[{'id':'a'},{'id':'c'}],'2'),
           (0,'entity:BGR',[{'id':'b'},{'id':'a'}],'3')]
        self.assertEqual([[t[1] for t in batch] for batch in m.synthesis_batches(q,3)],
                         [['topic:a','entity:BGR'],['topic:b']])

    def test_synthesis_respects_deadline(self):
        docs=[{'id':c*64,'title':'T','url':'https://example.org/'+c,'entities':['BGR'],'topics':[],'analysed_at':1,
               'body_hash':c,'parts':[{'summary':'Р','facts':[]}]} for c in 'ab']
        m.synthesise(docs,{},lambda *a:self.fail('no request after the deadline'),lambda:None,deadline=time.monotonic()-1)
    def test_parallel_syntheses_cover_every_group_once(self):
        import threading
        codes=['BGR','DEU','FRA','ITA','POL','ROU']
        docs=[{'id':format(i,'064x'),'title':'T','url':'https://example.org/'+str(i),'entities':[codes[i%6],codes[(i+1)%6]],'topics':['legal'],
               'analysed_at':i,'body_hash':str(i),'parts':[{'summary':'Р','facts':[]}]} for i in range(12)]
        seen=[];lock=threading.Lock()
        def router(prompt,payload,max_tokens):
            with lock:seen.append(payload['group'])
            time.sleep(0.01)
            ids=[d['id'] for d in payload['documents']][:2]
            return {'analysis':'Сравнителен анализ.','evidence_ids':ids},'fake'
        old={}
        m.synthesise(docs,old,router,lambda:None,deadline=time.monotonic()+10,workers=4)
        groups=[g for g,rows in m.groups(docs).items() if len(rows)>=2]
        self.assertEqual(sorted(seen),sorted(groups))
        self.assertEqual(set(old),set(groups))
        self.assertTrue(all(v['status']=='analysed' for v in old.values()))
    def test_archive_classification(self):
        r={'id':'a'*64,'title':'Документ','url':'https://example.org/a','entities':['BGR','FRA'],
           'source_entities':[],'source_ids':['b'*24],'topics':['legal'],'analysed_at':0,'parts':[{'summary':'Резюме'}]}
        r['dates']=['2026-11-25']
        r['parts'][0]['facts']=[{'statement':'Проверима находка','anchor_hash':'a'*64},{'statement':'Неподкрепено твърдение'}]
        entries=m.archive_entries([r],[],{'BGR':'България','FRA':'Франция'},{'legal':'Право'})
        self.assertEqual(entries[0]['finding_preview'],['Проверима находка'])
        self.assertEqual(entries[0]['finding_count'],1)
        self.assertEqual(entries[0]['source_dates'],['2026-11-25'])
        self.assertEqual(entries[0]['analysed_at'],'1970-01-01T00:00:00+00:00')
        self.assertEqual(entries[0]['entities'],['BGR','FRA'])
        self.assertEqual(entries[0]['topics'],['legal'])
        self.assertEqual(entries[0]['file'],'documents-aa.json')
        self.assertEqual(entries[0]['source_ids'],['b'*24])
    def test_no_keys_means_no_analysis(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            status=m.main(root)
            self.assertEqual(status['analysed_documents'],0)
            self.assertFalse(status['paid_routes_enabled'])

    def test_approved_hosts_file_is_official_and_excludes_resolvers(self):
        data=json.loads((Path(__file__).resolve().parents[1]/'engine/mass_approved_hosts.json').read_text(encoding='utf-8'))
        self.assertNotIn('doi.org',data['hosts'])
        self.assertIn('eur-lex.europa.eu',data['hosts'])
        self.assertEqual(data['hosts'],sorted(set(data['hosts'])))

    def test_cooldown_skips_throttled_model(self):
        r=m.Router('k',{},lambda:None,1000,models=['a:free','b:free'])
        r.cooldown['a:free']=time.monotonic()+100
        self.assertEqual(r.candidates(),['b:free'])

    def test_router_reserves_distinct_models_and_never_uses_cooling_model(self):
        r=m.Router('k',{},lambda:None,1000,models=['a:free','b:free'])
        a=r.reserve_model([])
        b=r.reserve_model([])
        self.assertEqual((a,b),('a:free','b:free'))
        self.assertEqual(r.inflight[a],1)
        self.assertEqual(r.inflight[b],1)
        r.cooldown[a]=time.monotonic()+120
        r.cooldown[b]=time.monotonic()+120
        self.assertEqual(r.candidates(),[])
        with self.assertRaisesRegex(ValueError,'models_temporarily_unavailable'):
            r('p',{})

    def test_router_releases_reservation_and_does_not_repeat_failed_model(self):
        r=m.Router('k',{},lambda:None,1000,models=['a:free'])
        calls=[]
        def attempt(model,prompt,payload,max_tokens):
            calls.append(model)
            raise m.ModelFailure('provider_http_429',True)
        r.attempt=attempt
        with self.assertRaisesRegex(ValueError,'provider_http_429'):
            r('p',{})
        self.assertEqual(calls,['a:free'])
        self.assertEqual(r.inflight['a:free'],0)
        self.assertEqual(r.model_attempts['a:free'],1)

    def test_router_respects_phase_deadline(self):
        r=m.Router('k',{},lambda:None,1000,models=['a:free'])
        r.deadline=time.monotonic()-1
        with self.assertRaises(m.Quota):
            r('p',{})
        self.assertEqual(r.calls,0)

    def test_synthesis_failure_is_isolated(self):
        docs=[{'id':c*64,'title':'T','url':'https://example.org/'+c,
               'entities':['BGR'],'topics':['legal'],'analysed_at':1,
               'body_hash':c,'parts':[{'summary':'Р','facts':[]}]} for c in 'ab']
        seen=[]
        def router(prompt,payload,max_tokens):
            seen.append(payload['group'])
            if len(seen)==1:raise ValueError('provider_http_429')
            return {'analysis':'Съпоставка','evidence_ids':[x['id'] for x in docs]},'a:free'
        old={}
        m.synthesise(docs,old,router,lambda:None)
        self.assertEqual(len(seen),2)
        self.assertEqual(len(old),1)

    def test_salvage_truncated_response(self):
        cut='{"parts":[{"id":"0","summary":"Решение на Съвета.","facts":[{"statement":"Съветът приема решение.","anchor":"The Council adopted"},{"statement":"Незавършен'
        r=m.salvage(cut)
        self.assertEqual(r['summary'],'Решение на Съвета.')
        self.assertEqual(len(r['facts']),1)
        parts=[{'id':'0','text':'The Council adopted the decision.'}]
        self.assertEqual(len(m.validate_parts(r,parts,{},{})['0']['facts']),1)
        self.assertIsNone(m.salvage('{"parts":[{"id":"0","summ'))
    def test_iri_encodes_non_ascii(self):
        self.assertEqual(m.iri('https://example.bg/новини?a=1'),'https://example.bg/%D0%BD%D0%BE%D0%B2%D0%B8%D0%BD%D0%B8?a=1')
        self.assertEqual(m.iri('https://example.org/a%20b'),'https://example.org/a%20b')

    def test_follow_redirect_only_to_approved_hosts(self):
        def fetcher(u):
            if 'doi.org' in u:raise ValueError('cross-host redirect: https://publisher.example/article')
            return 'text of '+u
        pending=set()
        with self.assertRaises(ValueError):m.follow('https://doi.org/10.1/x',{'doi.org'},pending,fetcher)
        self.assertEqual(pending,{'publisher.example'})
        self.assertEqual(m.follow('https://doi.org/10.1/x',{'doi.org','publisher.example'},set(),fetcher),'text of https://publisher.example/article')

if __name__=='__main__':unittest.main()
