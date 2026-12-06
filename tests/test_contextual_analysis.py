import unittest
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
"""
        run=subprocess.run(['node','--input-type=module','-e',script],cwd=ROOT,text=True,capture_output=True)
        self.assertEqual(run.returncode,0,run.stdout+run.stderr)
