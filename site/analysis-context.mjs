// Read-only contextual links. Neither a thematic match nor a source count changes an assessment.
const array = x => Array.isArray(x) ? x : [];
const norm = x => String(x ?? '').normalize('NFC').toLocaleLowerCase('bg');
const valid = x => x && x.availability === 'analysis' &&
  typeof x.id === 'string' && /^(?:[a-f0-9]{16}|[a-f0-9]{64})$/.test(x.id) &&
  typeof x.title === 'string' && x.title.trim();
const entities = e => new Set([e.entity, ...array(e.entities)].filter(Boolean));
const text = e => norm([e.title,e.search_text,...array(e.finding_preview)].join(' '));
const eventRules = {
  'ukraine-talks': [/украйн|ukrain/, /преговор|примир|ceasefire|negotiat|peace talk|мирн.*(процес|споразум)/],
  'black-sea': [/черно море|черномор|black sea/, /кораб|ship|naval|дрон|drone|морск|maritime|сигурност|security/],
  'energy': [/газ|natural gas|turkstream|lng|турски поток/, /руси|russia|транзит|transit|доставк|suppl|2026\/261/],
  'north-macedonia': [/македони|macedonia|скопие|skopje/, /присъедин|accession|разшир|enlargement|конституц|constitution/],
  'fiscal': [/българ|bulgaria/, /бюджет|budget|дефицит|deficit|фискал|fiscal|дълг|debt/],
  'bg-orientation': [/българ|bulgaria/, /санкци|sanction|външнополит|foreign policy|обща външна политика|съвет за мира|board of peace/],
  'migration': [/миграц|migration|frontex|убежищ|asylum/, /границ|border|солидарност|solidarity|натиск|pressure/],
  'eu-us-trade': [/съединените американски|съединени американски|сша|united states|\bu\.s\.|\busa\b/, /европейски съюз|европейския съюз|\bес\b|european union|\beu\b/, /мит[ао]|tariff|търгов|trade/]
};
const eventEntities = {
  'ukraine-talks':['UKR','RUS'], 'black-sea':['BGR','UKR','RUS','ROU','TUR'],
  'energy':['BGR','EUR','RUS','TUR','SRB','HUN','SVK'],
  'north-macedonia':['BGR','MKD'], 'fiscal':['BGR'], 'bg-orientation':['BGR'],
  'migration':['BGR','EUR','TUR','GRC'], 'eu-us-trade':['USA','EUR','BGR']
};
// Explicit contextual classifications of the published strategic analyses examined
// on 6 December 2026. Bind the classification to the indexed content revision.
// On a changed revision fall back to conservative title-based matching.
const coreContexts = new Map([
 ['324402f67eb6ea28',['obligations','multilateral','governance','rule-of-law']],
 ['3e8d096570dbc84d',['regional','eu']],
 ['7a5fc80d62cc8483',['rule-of-law','obligations','eu']],
 ['f7a07860099e4308',['investment','science','governance','eu']],
 ['67b9d1588b35ba00',['public-safety','eu','obligations']],
 ['875a6a094742bd96',['digital','infrastructure','investment','eu']],
 ['b0a310f517c7942c',['infrastructure','regional']],
 ['b935966a0a6af14c',['digital','public-safety','rights','eu']],
 ['3a6596861fc7fab3',['eu']],
 ['52e2bd154a8c39ea',['energy','infrastructure','eu']],
 ['fd64d85b6a042300',['energy','obligations','eu']]
]);
const coreRevisions=new Map([["324402f67eb6ea28","324402f67eb6ea28-4d844039ec9448084d374baed346ffa95c263b33b4f0b3723b914d9009c19597.json"],["3e8d096570dbc84d","3e8d096570dbc84d-9dcaa52239b844a7467c10368c7e4f94385265ea23c462bac1561e215b921d33.json"],["7a5fc80d62cc8483","7a5fc80d62cc8483-f67c8488dccde29a814c059aff4e7634e8c745af50ebc76e8474e363deaaaeda.json"],["f7a07860099e4308","f7a07860099e4308-70257f5e294fcd75ec144eab3202c287c86bd3ec91bd705581e797d25536bc73.json"],["67b9d1588b35ba00","67b9d1588b35ba00-47c8c5d3e72681753b2ec21d911004afc1dc8756bc627e06c6c905e2ca830ce0.json"],["875a6a094742bd96","875a6a094742bd96-d09d5be5fa12555029b4425fdb741131dfa06fd52a19f4568dd19e6e7c16ccff.json"],["b0a310f517c7942c","b0a310f517c7942c-7df89775589f98eb621b9c4a53d4287af5687f12ae15790a537f82e9e19b177c.json"],["b935966a0a6af14c","b935966a0a6af14c-3108c73521bab5606e66eca5f4512afe2d1dd1c7ac01a56c6689812f95964bbb.json"],["3a6596861fc7fab3","3a6596861fc7fab3-474601df2337fe113d53956e2eda34a7527aaeb45720825e01c4f28e6321323b.json"],["52e2bd154a8c39ea","52e2bd154a8c39ea-864ea890873c736b2cebeb78a6a3e5c089717806f1b15a2a9e5b05e0b64c76e3.json"],["fd64d85b6a042300","fd64d85b6a042300-0810ba0fadd30a1acf148832ddf5069be7bcb959bab4e710f62c7adb63120437.json"]]);
const genericTerms=new Set(['мрежи','управление','устойчивост','технолог','science','migration','migration policy','научн','криза','кризи','children','детск','съдебн','trade','търгов','investment','инвестици','accession','конвенция','convention']);
const directBG=/българ|bulgar|bulgarien|bulgarie|bulgaristan|българија|бугар|bălgari/;
// Only taxonomy terms are cached. Never retain full document text here.
const termCache = new Map();
function normalTerm(term){
  if (termCache.has(term)) return termCache.get(term);
  const out=norm(term);
  if (termCache.size>=4096) termCache.clear();
  termCache.set(term,out);
  return out;
}
function termHit(hay,k){
  if(typeof k!=='string'||k.trim().length<4)return false;
  const term=normalTerm(k);
  return !genericTerms.has(term)&&hay.includes(term);
}
export function topicIds(entry, topics) {
  const known = new Set(array(topics).map(t=>t.id));
  const title=norm(entry.title), hay=text(entry);
  // New taxonomy discovery is explicitly separated from legacy verified classifications.
  const discovered=array(topics).filter(t=>t.discovery_only&&array(t.terms).some(k=>termHit(title,k))).map(t=>t.id);
  if(!entry.mass_type&&coreContexts.has(entry.id)&&coreRevisions.get(entry.id)===entry.file)
    return [...new Set([...coreContexts.get(entry.id).filter(t=>known.has(t)),...discovered])];
  // A synthesis explicitly commissioned for a topic has an authoritative scope.
  // Additional contextual tags remain candidates subject to textual corroboration.
  const explicit=entry.mass_type==='synthesis'&&String(entry.group||'').startsWith('topic:')
    ? String(entry.group).split(':').slice(1).filter(id=>known.has(id)) : [];
  // Independently discover well-supported subjects even if the extraction missed a tag.
  // This is contextual classification, never a new factual finding.
  const corroborated=array(topics).filter(t=> {
    const terms=[...new Set(array(t.terms).map(normalTerm))];
    return terms.some(k=>termHit(title,k)) || terms.some(k=>termHit(hay,k));
  }).map(t=>t.id);
  if(entry.mass_type) return [...new Set([...explicit,...discovered,...corroborated,...array(entry.topics).filter(id=>{
    const t=array(topics).find(x=>x.id===id);
    if(!t)return false;
    const terms=array(t.terms);
    return terms.some(k=>termHit(title,k)) || terms.some(k=>termHit(hay,k));
  })])];
  return array(topics).filter(t=>array(t.terms).some(k=>termHit(hay,k))).map(t=>t.id);
}
export function riskMatches(entry, risk, topics, classified=topicIds(entry,topics),prepared=null) {
  if(!valid(entry) || !risk || typeof risk.id!=='string') return false;
  const es=prepared?.entities??entities(entry), hay=prepared?.text??text(entry);
  if(risk.kind==='national' || risk.id.startsWith('nat-')) {
    // Direct Bulgarian risk matches require a concrete country and risk term.
    // Indirect cross-border candidates are permitted only through explicit,
    // already-defined linked event monitors with all event rule clauses met.
    // Neither route establishes an independent premise or changes a rating.
    const direct=es.has('BGR') && (!entry.mass_type||directBG.test(hay));
    const keys=array(risk.keywords);
    if(direct && (keys.length?keys.some(k=>termHit(hay,k))
                  :classified.some(t=>array(risk.topic_ids).includes(t)))) return true;
    return array(risk.linked_monitors).some(id=>
      Boolean(eventRules[id]&&eventEntities[id]?.some(k=>es.has(k))&&eventRules[id].every(p=>p.test(hay))));
  }
  const rule=eventRules[risk.id];
  // An unknown specialised monitor must receive an explicit rule, never a generic keyword fallback.
  return Boolean(rule && eventEntities[risk.id].some(k=>es.has(k)) && rule.every(p=>p.test(hay)));
}
export function buildIndex(entries, topics, risks) {
  const rows=new Map(), seen=new Set(), byRisk=new Map(array(risks).map(m=>[m.id,[]]));
  // Include missing national subjects for thematic discovery without replacing public topics.
  const effective=[...array(topics)];
  const known=new Set(effective.map(t=>t.id));
  for(const risk of array(risks)){
    if(risk.kind!=='national'&&!String(risk.id).startsWith('nat-'))continue;
    for(const id of array(risk.topic_ids))if(!known.has(id)&&array(risk.keywords).length){
      effective.push({id,terms:risk.keywords,discovery_only:true});known.add(id);
    }
  }
  let excluded=0, duplicates=0;
  for(const entry of array(entries)){
    if(!valid(entry)){excluded++;continue;}
    if(seen.has(entry.id)){duplicates++;continue;}
    seen.add(entry.id);rows.set(entry.id,{entry,topics:[...new Set(topicIds(entry,effective))],risks:[]});
  }
  for(const row of rows.values()){
    const prepared={entities:entities(row.entry),text:text(row.entry)};
    for(const risk of array(risks)){
      if(riskMatches(row.entry,risk,effective,row.topics,prepared)){row.risks.push(risk.id);byRisk.get(risk.id).push(row.entry);}
    }
  }
  const sort=(a,b)=>String(b.date||'').localeCompare(String(a.date||'')) ||
    Number(Boolean(a.mass_type))-Number(Boolean(b.mass_type)) || a.id.localeCompare(b.id);
  for(const list of byRisk.values()) list.sort(sort);
  return {rows,byRisk,metrics:{eligible:rows.size,excluded,duplicates,
    linked:[...rows.values()].filter(r=>r.risks.length).length,
    links:[...byRisk.values()].reduce((s,v)=>s+v.length,0)}};
}
export function selectEntries(index,riskIds){
  const found=new Map();
  for(const id of array(riskIds)) for(const entry of index.byRisk.get(id)||[]) found.set(entry.id,entry);
  return [...found.values()].sort((a,b)=>String(b.date||'').localeCompare(String(a.date||'')) ||
    Number(Boolean(a.mass_type))-Number(Boolean(b.mass_type)) || a.id.localeCompare(b.id));
}

 // Scope selection uses explicit entity IDs and the same conservative topic classification as risks.
export function selectScope(index,{entityIds=[],topicIds=[]}={}){
  const es=new Set(array(entityIds)),ts=new Set(array(topicIds));
  if(!es.size&&!ts.size)return [];
  return [...index.rows.values()].filter(r=>
    (!es.size||[...entities(r.entry)].some(id=>es.has(id)))&&
    (!ts.size||r.topics.some(id=>ts.has(id))))
    .map(r=>r.entry).sort((a,b)=>String(b.date||'').localeCompare(String(a.date||''))||
      Number(Boolean(a.mass_type))-Number(Boolean(b.mass_type))||a.id.localeCompare(b.id));
}

 // Findings are evidence candidates, never observed triggers or revised probabilities.
export function findingPreview(entry){
  if(!valid(entry))return null;
  const previews=array(entry.finding_preview).filter(v=>typeof v==='string'&&v.trim());
  // A strategic text may have a labelled conclusion; use an excerpt, not a new inference.
  const strategic=typeof entry.search_text==='string'&&!entry.mass_type
    ? entry.search_text.split(/\n\s*\n/).find(p=>/^(?:Ключов извод|Основен извод|Изводи?|Заключение|Установено|Основни заключения)[.:\s]/i.test(p.trim())) : '';
  const fallback=entry.mass_type==='synthesis'?entry.search_text:strategic;
  const excerpt=previews[0]||fallback;
  if(typeof excerpt!=='string'||!excerpt.trim())return null;
  const date=typeof entry.date==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(entry.date)?entry.date:'';
  const timestamp=typeof entry.analysed_at==='string'&&Number.isFinite(Date.parse(entry.analysed_at))?entry.analysed_at:date;
  return {id:entry.id,title:entry.title,excerpt:excerpt.slice(0,900),date,timestamp,
    sourceDates:array(entry.source_dates).filter(v=>typeof v==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(v)),
    count:Number.isInteger(entry.finding_count)?entry.finding_count:previews.length,
    kind:entry.mass_type==='synthesis'?'synthesis':entry.mass_type==='document'?'document':'strategic'};
}
export function riskEvidence(index,risk){
  const entries=index.byRisk.get(risk.id)||[];
  const assessmentDate=typeof risk.updated==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(risk.updated)?risk.updated:'';
  const newer=assessmentDate?entries.filter(e=>typeof e.date==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(e.date)&&e.date>assessmentDate):[];
  return {total:entries.length,newerCount:newer.length,assessmentDate,findings:entries.map(findingPreview).filter(Boolean)
    .sort((a,b)=>String(b.timestamp).localeCompare(String(a.timestamp))||a.id.localeCompare(b.id))};
}
export function recentEvidence(index,riskIds){
  return selectEntries(index,riskIds).map(findingPreview).filter(Boolean)
    .sort((a,b)=>String(b.timestamp).localeCompare(String(a.timestamp))||a.id.localeCompare(b.id));
}

export function reviewQueue(index,risks){
  return array(risks).map(risk=>{
    const v=riskEvidence(index,risk);
    const candidates=v.assessmentDate?(index.byRisk.get(risk.id)||[]).filter(e=>typeof e.date==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(e.date)&&e.date>v.assessmentDate):[];
    return {risk_id:risk.id,assessment_date:v.assessmentDate||null,
      linked_analyses:v.total,newer_analyses:v.newerCount,
      candidates:candidates.map(e=>({id:e.id,date:e.date,revision:e.file,
        kind:e.mass_type||'strategic'}))};
  }).filter(r=>r.newer_analyses>0).sort((a,b)=>b.newer_analyses-a.newer_analyses||a.risk_id.localeCompare(b.risk_id));
}

// A forecast may be registered once for several risks. Its evidence is the union
// of their contexts, whereas scenarios and conclusions retain their own scope.
export function instrumentRiskIds(risk, risks, instrument){
  if(!risk || typeof risk.id!=='string') return [];
  const ids=new Set([risk.id]);
  if(instrument==='horizon' && risk.forecast?.id){
    for(const id of array(risk.forecast.risk_ids)) if(array(risks).some(r=>r.id===id)) ids.add(id);
    for(const r of array(risks)) if(r.forecast?.id===risk.forecast.id) ids.add(r.id);
  }
  return [...ids];
}
// All indexed findings remain available; the display may show a short preview.
export function instrumentEvidence(index,risk,risks,instrument){
  const ids=instrumentRiskIds(risk,risks,instrument);
  const entries=selectEntries(index,ids);
  return {ids,total:entries.length,findings:entries.map(findingPreview).filter(Boolean)};
}
