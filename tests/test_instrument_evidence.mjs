import assert from 'node:assert/strict';
import {buildIndex,instrumentRiskIds,instrumentEvidence} from '../site/analysis-context.mjs';
const a={id:'nat-a',kind:'national',topic_ids:['energy'],forecast:{id:'shared'}};
const b={id:'nat-b',kind:'national',topic_ids:['defense'],forecast:{id:'shared'}};
const c={id:'nat-c',kind:'national',topic_ids:['science'],forecast:{id:'other'}};
const risks=[a,b,c];
const topics=[{id:'energy',terms:['енергийна сигурност']},{id:'defense',terms:['отбранителен капацитет']},{id:'science',terms:['научна инфраструктура']}];
const entry=(n,title)=>({id:String(n).padStart(16,'0'),title,entity:'BGR',availability:'analysis',mass_type:'document',finding_preview:[title],date:'2026-12-08'});
const entries=[entry(1,'България: енергийна сигурност'),entry(2,'България: отбранителен капацитет'),entry(3,'България: научна инфраструктура'),entry(4,'България: енергийна сигурност и отбранителен капацитет')];
const index=buildIndex(entries,topics,risks);
assert.deepEqual(instrumentRiskIds(a,risks,'horizon'),['nat-a','nat-b']);
assert.equal(instrumentEvidence(index,a,risks,'horizon').total,3);
assert.equal(instrumentEvidence(index,b,risks,'horizon').total,3);
assert.equal(instrumentEvidence(index,a,risks,'decide').total,2);
assert.equal(instrumentEvidence(index,c,risks,'horizon').total,1);
assert.equal(new Set(instrumentEvidence(index,a,risks,'horizon').findings.map(x=>x.id)).size,3);
assert.equal(instrumentEvidence(index,a,risks,'keyfindings').total,2);
// A documented cross-border dependency can enter review without being
// mislabelled as independent evidence or a change in the national assessment.
const national={id:'nat-defense',kind:'national',keywords:['българска отбрана'],linked_monitors:['black-sea']};
const related={id:'0000000000000011',title:'Black Sea commercial ship security event',
  entity:'UKR',availability:'analysis',mass_type:'synthesis',date:'2026-12-10'};
const unrelated={id:'0000000000000012',title:'Black Sea cultural exchange',
  entity:'UKR',availability:'analysis',mass_type:'synthesis',date:'2026-12-10'};
const cross=buildIndex([related,unrelated],[],[national]);
assert.deepEqual((cross.byRisk.get('nat-defense')||[]).map(x=>x.id),[related.id]);
assert.equal(cross.byRisk.get('nat-defense')[0].entity,'UKR');
console.log('Instrument evidence tests passed');
