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
        self.assertEqual(next(iter(m.sync(rows,state,3).values()))['state'],'analysed')
        self.assertIn('Changed',r['meta']['titles'])
    def test_anchor(self):
        parts=[{'id':'0','text':'This is an exact passage from a public document.'}]
        obj={'parts':[{'id':'0','summary':'Резюме','facts':[{'statement':'Твърдение','anchor':'an exact passage'}],
                       'entities':['BGR'],'topics':['legal']}]}
        result=m.validate_parts(obj,parts,{'BGR':'България'},{'legal':'Право'})
        self.assertNotIn('anchor',result['0']['facts'][0])
        obj['parts'][0]['facts'][0]['anchor']='not actually present'
        with self.assertRaises(ValueError):m.validate_parts(obj,parts,{'BGR':'България'},{'legal':'Право'})
    def test_partial_resume(self):
        r={'meta':{'url':'https://example.org/a'},'chunks':{}}
        source='a'*20000
        def fake(prompt,payload):
            return {'parts':[{'id':p['id'],'summary':'Резюме','facts':[],'entities':[],'topics':[]} for p in payload['parts']]},'fake'
        m.analyse(r,fake,{}, {},retriever=lambda u:source)
        self.assertEqual(r['state'],'analysed')
        self.assertEqual(len(r['chunks']),3)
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
    def test_failed_document_does_not_block_independent_document(self):
        rows=[{'url':'https://example.org/'+str(i),'title':'Doc '+str(i)} for i in range(2)]
        state=m.sync(rows,{},1)
        class Fake:
            calls=0
            run_limit=9
            def __call__(self,prompt,payload):
                self.calls+=1
                if self.calls==1:raise ValueError('incomplete_response')
                return {'parts':[{'id':p['id'],'summary':'Резюме','facts':[],'entities':[],'topics':[]} for p in payload['parts']]},'fake'
        m.process_due(list(state.items()),Fake(),{}, {},{'example.org'},lambda:None,{},time.monotonic()+10,
                      retriever=lambda u: 'a'*400+u)
        self.assertEqual(sorted(r['state'] for r in state.values()),['analysed','retry'])
        self.assertEqual(next(r['error'] for r in state.values() if r['state']=='retry'),'incomplete_response')
    def test_archive_classification(self):
        r={'id':'a'*64,'title':'Документ','url':'https://example.org/a','entities':['BGR','FRA'],
           'source_entities':[],'source_ids':['b'*24],'topics':['legal'],'analysed_at':0,'parts':[{'summary':'Резюме'}]}
        entries=m.archive_entries([r],[],{'BGR':'България','FRA':'Франция'},{'legal':'Право'})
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

if __name__=='__main__':unittest.main()
