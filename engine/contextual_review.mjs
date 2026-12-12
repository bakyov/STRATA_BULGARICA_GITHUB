import {readFileSync,writeFileSync,renameSync,mkdirSync,existsSync} from 'node:fs';
import {resolve,dirname} from 'node:path';
import {createHash} from 'node:crypto';
import {buildIndex} from '../site/analysis-context.mjs';
import {writePackageContext} from './package_context.mjs';

const root=resolve(process.argv[2]||'.');
const read=p=>{const bytes=readFileSync(resolve(root,p));return {data:JSON.parse(bytes.toString('utf8')),sha256:createHash('sha256').update(bytes).digest('hex')};};
const obs=read('site/data/observatory.json'),cfg=read('site/strategic-topics.json'),
  core=read('site/data/analyses/index.json'),mass=read('site/data/mass/index.json');
if(core.data.schema!=='strata.analyses/1'||mass.data.schema!=='strata.mass/1'||!Array.isArray(cfg.data.topics))throw Error('invalid analytical input');
const a=obs.data.analysis||{},allRisks=Array.isArray(a.risk_register)&&a.risk_register.length?a.risk_register:a.monitors;
// Every risk shown in the register is kept current, not only those of the active topic catalogue.
const risks=allRisks;
if(!Array.isArray(risks)||!Array.isArray(core.data.entries)||!Array.isArray(mass.data.entries))throw Error('missing analytical input');
const index=buildIndex([...core.data.entries,...mass.data.entries],cfg.data.topics,risks);
// Independent, non-evidentiary circulation of already archived analyst packages.
const packageContext=writePackageContext(root,cfg.data.topics,risks);
// Exact content and assessment fingerprints; a shard filename alone is not a revision.
const hash=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex');
const fingerprint=e=>hash([e.id,e.file,e.date,e.analysed_at,e.title,e.search_text,e.finding_preview,e.source_dates,e.source_ids,e.source_url,e.source_titles]);
const basis=m=>hash([m.id,m.updated,m.question,m.judgment,m.likelihood,m.impact,m.trend,m.confidence,m.indicators,m.scenarios,m.forecast?.id,m.forecast?.criteria,m.forecast?.event_end]);
const receiptPath=resolve(root,'engine/assessment-review-receipts.json');
const ledger=existsSync(receiptPath)?read('engine/assessment-review-receipts.json').data:{schema:'strata.assessment-receipts/1',receipts:[]};
if(ledger.schema!=='strata.assessment-receipts/1'||!Array.isArray(ledger.receipts))throw Error('invalid assessment review ledger');
const receiptKey=(risk,base,id,rev)=>[risk,base,id,rev].join(':');
const closed=new Set();
for(const r of ledger.receipts){
  if(typeof r.risk_id!=='string'||!r.risk_id||!(/^[a-f0-9]{64}$/.test(r.assessment_fingerprint))||
    !(/^(?:[a-f0-9]{16}|[a-f0-9]{64})$/.test(r.analysis_id))||!(/^[a-f0-9]{64}$/.test(r.analysis_fingerprint))||
    !['retain','revised'].includes(r.outcome)||typeof r.reason!=='string'||!r.reason.trim()||
    typeof r.reviewed_at!=='string'||!Number.isFinite(Date.parse(r.reviewed_at)))throw Error('invalid assessment review receipt');
  closed.add(receiptKey(r.risk_id,r.assessment_fingerprint,r.analysis_id,r.analysis_fingerprint));
}
const out=resolve(root,'github-state/context-review.json');
const previous=existsSync(out)?read('github-state/context-review.json').data:{reviews:[]};
if(!Array.isArray(previous.reviews))throw Error('invalid previous review queue');
const carry=new Map(previous.reviews.map(r=>[r.risk_id,new Set((r.candidates||[]).map(c=>c.id))]));
const reviews=risks.map(m=>{
  const base=basis(m),entries=index.byRisk.get(m.id)||[],day=m.updated;
  // Backfill every dated contextual analysis; exact receipts prevent repeat reviews of unchanged pairs.
  const eligible=entries.filter(e=>typeof e.date==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(e.date));
  const candidates=eligible.map(e=>({id:e.id,date:e.date,revision:e.file,kind:e.mass_type||'strategic',fingerprint:fingerprint(e)}))
    .filter(e=>!closed.has(receiptKey(m.id,base,e.id,e.fingerprint)));
  return {risk_id:m.id,assessment_date:day||null,assessment_fingerprint:base,linked_analyses:entries.length,newer_analyses:candidates.length,candidates};
}).filter(r=>r.candidates.length).sort((a,b)=>b.candidates.length-a.candidates.length||a.risk_id.localeCompare(b.risk_id));
const result={schema:'strata.context-review/1',source_revisions:{observatory:obs.sha256,topics:cfg.sha256,strategic:core.sha256,mass:mass.sha256},
  analysis_snapshot:mass.data.generated||null,metrics:index.metrics,review_count:reviews.length,receipt_count:closed.size,reviews};
mkdirSync(dirname(out),{recursive:true});writeFileSync(out+'.tmp',JSON.stringify(result,null,2)+'\n');renameSync(out+'.tmp',out);
 // Every eligible analysis receives a routing receipt, including unmatched cases.
 // Contextual links are not changes to measured indicators or forecast probabilities.
 const byRisk=new Map(risks.map(r=>[r.id,r]));
 const pendingByAnalysis=new Map();
 for(const r of reviews)for(const c of r.candidates){
   if(!pendingByAnalysis.has(c.id))pendingByAnalysis.set(c.id,[]);
   pendingByAnalysis.get(c.id).push(r.risk_id);
 }
 const unique=xs=>[...new Set(xs.filter(Boolean))];
 const routing=[...index.rows.values()].map(({entry,topics,risks})=>({
   // These are destinations for evidence review, not confirmed indicators or score changes.
   national_topics:unique(risks.flatMap(id=>byRisk.get(id)?.kind==='national'?(byRisk.get(id).topic_ids||[]):[])),
   directions:unique(risks.flatMap(id=>byRisk.get(id)?.directions||[])),
   forecast_ids:unique(risks.map(id=>byRisk.get(id)?.forecast?.id)),
   scenario_ids:unique(risks.flatMap(id=>(byRisk.get(id)?.scenarios||[]).map(s=>s.id))),
   warning_risk_ids:[...risks],
   id:entry.id,kind:entry.mass_type||'strategic',archive:true,
   entities:[...new Set([entry.entity,...(Array.isArray(entry.entities)?entry.entities:[])].filter(Boolean))],
   topics,risks,review_pending:pendingByAnalysis.get(entry.id)||[]
 }));
 const summary={schema:'strata.analysis-routing/1',source_revisions:result.source_revisions,
   total:routing.length,archived:routing.length,
   entity_linked:routing.filter(r=>r.entities.length).length,
   topic_linked:routing.filter(r=>r.topics.length).length,
   risk_linked:routing.filter(r=>r.risks.length).length,
   forecast_linked:routing.filter(r=>r.forecast_ids.length).length,
   scenario_linked:routing.filter(r=>r.scenario_ids.length).length,
   warning_linked:routing.filter(r=>r.warning_risk_ids.length).length,
   review_pending:routing.filter(r=>r.review_pending.length).length,
   archive_only:routing.filter(r=>!r.entities.length&&!r.topics.length&&!r.risks.length).length,
   rows:routing};
 const routePath=resolve(root,'site/data/analysis-routing.json');
 writeFileSync(routePath+'.tmp',JSON.stringify(summary)+'\n');renameSync(routePath+'.tmp',routePath);

// Internal assimilation audit: distinguish routing from verified analytical use.
const pairs=new Map();
for(const m of risks)for(const e of index.byRisk.get(m.id)||[]){
  const key=receiptKey(m.id,basis(m),e.id,fingerprint(e));
  pairs.set(key,{risk_id:m.id,analysis_id:e.id,dated:typeof e.date==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(e.date),closed:closed.has(key)});
}
const pendingKeys=new Set(reviews.flatMap(r=>r.candidates.map(c=>receiptKey(r.risk_id,r.assessment_fingerprint,c.id,c.fingerprint))));
const retryFiles=['github-state/mass/archive-review-retries.json','github-state/mass/review-retries.json'];
const retries=retryFiles.map(p=>existsSync(resolve(root,p))?read(p).data:{});
// New attempts are keyed by both the assessment and the analysis revision.
 // Read legacy entries only as a migration fallback; never hide an active cooldown.
const retryStatus=(risk,base,id,fp)=>retries.map(x=>x[[risk,base,id,fp].join(':')]||x[[risk,id,fp].join(':')]).filter(Boolean);
const riskMetrics=risks.map(m=>{
  const linked=index.byRisk.get(m.id)||[];
  const items=linked.map(e=>({id:e.id,fp:fingerprint(e),key:receiptKey(m.id,basis(m),e.id,fingerprint(e))}));
  const verified=items.filter(x=>closed.has(x.key)).length;
  const pending=items.filter(x=>pendingKeys.has(x.key));
  return {risk_id:m.id,linked:items.length,verified,pending:pending.length,
    undated:items.length-verified-pending.length,
    deferred:pending.filter(x=>retryStatus(m.id,basis(m),x.id,x.fp).some(v=>Number(v.due)>Date.now()/1000)).length,
    last_review:ledger.receipts.filter(r=>r.risk_id===m.id).map(r=>r.reviewed_at).sort().at(-1)||null};
});
const verified=[...pairs.values()].filter(x=>x.closed).length;
const audit={schema:'strata.assimilation/1',source_revisions:result.source_revisions,
  analysis_snapshot:result.analysis_snapshot,eligible:routing.length,
  routed:routing.filter(r=>r.entities.length||r.topics.length||r.risks.length).length,
  no_context:routing.filter(r=>!r.entities.length&&!r.topics.length&&!r.risks.length).map(r=>r.id),
  no_topic:routing.filter(r=>!r.topics.length).map(r=>r.id),
  risk_pairs:pairs.size,verified_pairs:verified,pending_pairs:pendingKeys.size,
  verified_share:pairs.size?verified/pairs.size:null,
  instruments:Object.fromEntries(['entities','topics','risks','forecast_ids','scenario_ids','warning_risk_ids','directions','national_topics'].map(k=>[k,{records:routing.filter(r=>r[k].length).length,links:routing.reduce((n,r)=>n+new Set(r[k]).size,0)}])),
  risks:riskMetrics,
  note:'Contextual routing is not verification. Verified pairs require a matching receipt for the exact current assessment and analysis revision.'};
if(verified+pendingKeys.size>pairs.size)throw Error('assimilation pair accounting mismatch');
const auditPath=resolve(root,'github-state/assimilation-audit.json');
writeFileSync(auditPath+'.tmp',JSON.stringify(audit,null,2)+'\n');renameSync(auditPath+'.tmp',auditPath);
console.log(JSON.stringify({metrics:index.metrics,review_count:reviews.length,packages:{records:packageContext.records,linked:packageContext.risk_linked},assimilation:{risk_pairs:pairs.size,verified,pending:pendingKeys.size}}));
