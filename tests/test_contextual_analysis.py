import unittest
import json
import tempfile
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

@unittest.skipUnless(shutil.which('node'), 'Node.js required for JavaScript tests')
class ContextualAnalysisTests(unittest.TestCase):
    def test_readonly_context(self):
        script = r"""
import assert from 'node:assert/strict';
import {buildIndex, selectEntries, selectScope, findingPreview, riskEvidence, recentEvidence, reviewQueue} from './site/analysis-context.mjs';
const a={id:'a'.repeat(16),availability:'analysis',entity:'BGR',date:'2026-12-05',title:'Присъединяване на Северна Македония',search_text:'Конституционни изменения'};
const b={id:'b'.repeat(64),availability:'analysis',entity:'MKD',entities:['MKD'],mass_type:'document',topics:['regional'],title:'Разширяване на ЕС и Северна Македония',date:'2026-12-06'};
const c={id:'c'.repeat(64),availability:'analysis',entity:'GRC',entities:['GRC'],mass_type:'document',topics:['regional'],title:'Регионални търговски отношения',date:'2026-12-06'};
const d={...a,id:'d'.repeat(16),availability:'bibliography_only'};
const e={id:'e'.repeat(64),availability:'analysis',entity:'BGR',entities:['BGR'],mass_type:'document',topics:['regional','energy'],title:'Енергийни инвестиции в България',date:'2026-12-06'};
const topics=[{id:'regional',terms:['македония','инвестиции']},{id:'energy',terms:['енерг','инвестиции']}];
const risks=[{id:'nat-regional',kind:'national',topic_ids:['regional'],score:12},{id:'nat-energy',kind:'national',topic_ids:['energy'],score:9},{id:'north-macedonia',kind:'event',score:12},{id:'unknown',kind:'event'}];
const entries=[a,b,c,d,e,a,{...a,id:'bad'}];
const before=JSON.stringify([entries,topics,risks]);
const index=buildIndex(entries,topics,risks);
assert.deepEqual(index.byRisk.get('north-macedonia').map(x=>x.id),[b.id,a.id]);
assert.deepEqual(index.byRisk.get('nat-regional').map(x=>x.id),[e.id,a.id]);
assert.deepEqual(index.byRisk.get('nat-energy').map(x=>x.id),[e.id]);
assert.equal(index.byRisk.get('unknown').length,0);
assert.deepEqual(index.metrics,{eligible:4,excluded:2,duplicates:1,linked:3,links:5});
assert.equal(selectEntries(index,['nat-regional','nat-energy','north-macedonia']).length,3);
assert.deepEqual(selectScope(index,{entityIds:['BGR','MKD','BGR']}).map(x=>x.id),[b.id,e.id,a.id]);
assert.deepEqual(selectScope(index,{entityIds:['BGR'],topicIds:['energy']}).map(x=>x.id),[e.id]);
assert.deepEqual(selectScope(index,{topicIds:['regional']}).map(x=>x.id),[b.id,e.id,a.id]);
assert.deepEqual(selectScope(index,{entityIds:['USA']}),[]);
assert.deepEqual(selectScope(index,{}),[]);
const newDoc={...b,finding_preview:['Извлечена находка'],source_dates:['2026-11-25','invalid'],finding_count:4,analysed_at:'2026-12-06T09:00:00Z'};
const risk={...risks[2],updated:'2026-12-05',warning:{level:3},indicators:[{status:'unknown'}]};
const original=JSON.stringify(risk);
const live=buildIndex([a,newDoc,d,newDoc],topics,[risk]);
assert.equal(findingPreview(d),null);
assert.equal(findingPreview(newDoc).excerpt,'Извлечена находка');
assert.deepEqual(findingPreview(newDoc).sourceDates,['2026-11-25']);
assert.equal(riskEvidence(live,risk).newerCount,1);
assert.equal(riskEvidence(live,risk).total,2);
assert.equal(recentEvidence(live,[risk.id,risk.id]).length,1);
assert.equal(reviewQueue(live,[risk])[0].candidates[0].id,b.id);
assert.equal(reviewQueue(live,[{...risk,updated:'2026-12-06'}]).length,0);
assert.equal(JSON.stringify(risk),original);
assert.equal(JSON.stringify([entries,topics,risks]),before);
assert.equal(buildIndex([],topics,risks).metrics.links,0);
assert.equal(buildIndex([d],topics,risks).metrics.links,0);
const noisy={...e,id:'f'.repeat(64),title:'Observatory programmes',search_text:'General policy',topics:['energy','regional']};
assert.equal(buildIndex([noisy],topics,risks).metrics.links,0);
const missing={id:'nat-demography',kind:'national',topic_ids:['demography'],keywords:['демограф','раждаем']};
const hybrid={id:'nat-hybrid-attacks',kind:'national',topic_ids:['hybrid-attacks'],keywords:['хибридн','hybrid attack']};
const demographic={...e,id:'1'.repeat(64),title:'Демографски процеси в България',topics:[]};
const bgHybrid={...e,id:'2'.repeat(64),title:'Хибридни атаки срещу България',topics:[]};
const foreign={...bgHybrid,id:'3'.repeat(64),entity:'FRA',entities:['FRA'],title:'Hybrid attacks in France'};
const repaired=buildIndex([demographic,bgHybrid,foreign],topics,[missing,hybrid]);
assert.deepEqual(repaired.byRisk.get(missing.id).map(x=>x.id),[demographic.id]);
assert.deepEqual(repaired.byRisk.get(hybrid.id).map(x=>x.id),[bgHybrid.id]);
assert.deepEqual(selectScope(repaired,{entityIds:['BGR'],topicIds:['hybrid-attacks']}).map(x=>x.id),[bgHybrid.id]);
assert.equal(repaired.byRisk.get(hybrid.id).some(x=>x.id===foreign.id),false);
const newTopic={id:'horizon',terms:['horizon europe'],discovery_only:true};
const historical={...e,title:'Horizon Europe — участие на България',topics:['science']};
assert.deepEqual(selectScope(buildIndex([historical],[newTopic],[]),{topicIds:['horizon']}).map(x=>x.id),[e.id]);
"""
        run=subprocess.run(['node','--input-type=module','-e',script],cwd=ROOT,text=True,capture_output=True)
        self.assertEqual(run.returncode,0,run.stdout+run.stderr)

    def test_persisted_review_queue(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            risk={'id':'north-macedonia','kind':'event','updated':'2026-12-05','score':12}
            entry={'id':'a'*64,'availability':'analysis','entity':'MKD','title':'Присъединяване на Северна Македония','date':'2026-12-06','file':'documents-aa.json','mass_type':'document','topics':[]}
            files={'site/data/observatory.json':{'analysis':{'risk_register':[risk]}},
                   'site/strategic-topics.json':{'topics':[]},
                   'site/data/analyses/index.json':{'schema':'strata.analyses/1','entries':[]},
                   'site/data/mass/index.json':{'schema':'strata.mass/1','entries':[entry,entry],'generated':'2026-12-06'}}
            for name,value in files.items():
                p=root/name
                p.parent.mkdir(parents=True,exist_ok=True)
                p.write_text(json.dumps(value),encoding='utf-8')
            before=(root/'site/data/observatory.json').read_bytes()
            run=subprocess.run(['node',str(ROOT/'engine/contextual_review.mjs'),str(root)],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            q=json.loads((root/'github-state/context-review.json').read_text())
            self.assertEqual(q['review_count'],1)
            self.assertEqual(q['reviews'][0]['candidates'][0]['id'],entry['id'])
            self.assertEqual(q['reviews'][0]['newer_analyses'],1)
            self.assertEqual(q['metrics']['duplicates'],1)
            routing=json.loads((root/'site/data/analysis-routing.json').read_text())
            self.assertEqual(routing['rows'][0]['warning_risk_ids'],['north-macedonia'])
            self.assertEqual(routing['rows'][0]['review_pending'],['north-macedonia'])
            self.assertEqual((root/'site/data/observatory.json').read_bytes(),before)

            # A completed review retains the actual assessment date and closes only this exact pair.
            row=q['reviews'][0]
            candidate=row['candidates'][0]
            receipt={'risk_id':row['risk_id'],'assessment_fingerprint':row['assessment_fingerprint'],
                     'analysis_id':candidate['id'],'analysis_fingerprint':candidate['fingerprint'],
                     'outcome':'retain','reason':'No new evidence for the event criterion.',
                     'reviewed_at':'2026-12-06T09:30:00Z'}
            ledger=root/'engine/assessment-review-receipts.json'
            ledger.parent.mkdir(parents=True,exist_ok=True)
            ledger.write_text(json.dumps({'schema':'strata.assessment-receipts/1','receipts':[receipt]}))
            def rebuild():
                run=subprocess.run(['node',str(ROOT/'engine/contextual_review.mjs'),str(root)],capture_output=True,text=True)
                self.assertEqual(run.returncode,0,run.stdout+run.stderr)
                return json.loads((root/'github-state/context-review.json').read_text())
            self.assertEqual(rebuild()['review_count'],0)
            self.assertEqual((root/'site/data/observatory.json').read_bytes(),before)
            # Same shard and ID but revised content must re-enter the queue.
            mass=files['site/data/mass/index.json']
            mass['entries']=[dict(entry,search_text='Revised evidence')]
            (root/'site/data/mass/index.json').write_text(json.dumps(mass))
            self.assertEqual(rebuild()['review_count'],1)
            # A same-day analysis cannot silently disappear.
            files['site/data/observatory.json']['analysis']['risk_register'][0]['updated']='2026-12-06'
            (root/'site/data/observatory.json').write_text(json.dumps(files['site/data/observatory.json']))
            self.assertEqual(rebuild()['review_count'],1)
            # Receipt for a different assessment version is insufficient.
            self.assertNotEqual(rebuild()['reviews'][0]['assessment_fingerprint'],row['assessment_fingerprint'])
            # Still-open evidence survives an assessment date advancing past its date.
            files['site/data/observatory.json']['analysis']['risk_register'][0]['updated']='2026-12-07'
            (root/'site/data/observatory.json').write_text(json.dumps(files['site/data/observatory.json']))
            self.assertEqual(rebuild()['review_count'],1)


