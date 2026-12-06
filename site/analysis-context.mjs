// Read-only contextual links. Neither a thematic match nor a source count changes an assessment.
const array = x => Array.isArray(x) ? x : [];
const norm = x => String(x ?? '').normalize('NFC').toLocaleLowerCase('bg');
const valid = x => x && x.availability === 'analysis' &&
  typeof x.id === 'string' && /^(?:[a-f0-9]{16}|[a-f0-9]{64})$/.test(x.id) &&
  typeof x.title === 'string' && x.title.trim();
const entities = e => new Set([e.entity, ...array(e.entities)].filter(Boolean));
const text = e => norm([e.title,e.search_text].join(' '));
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
export function topicIds(entry, topics) {
  const known = new Set(array(topics).map(t=>t.id));
  if(entry.mass_type) return array(entry.topics).filter(t=>known.has(t));
  const hay = text(entry);
  return array(topics).filter(t=>array(t.terms).some(k=>typeof k==='string' && k.trim() && hay.includes(norm(k)))).map(t=>t.id);
}
export function riskMatches(entry, risk, topics) {
  if(!valid(entry) || !risk || typeof risk.id!=='string') return false;
  const es=entities(entry), hay=text(entry);
  if(risk.kind==='national' || risk.id.startsWith('nat-')) {
    if(!es.has('BGR')) return false;
    return topicIds(entry,topics).some(t=>array(risk.topic_ids).includes(t));
  }
  const rule=eventRules[risk.id];
  // An unknown specialised monitor must receive an explicit rule, never a generic keyword fallback.
  return Boolean(rule && eventEntities[risk.id].some(k=>es.has(k)) && rule.every(p=>p.test(hay)));
}
export function buildIndex(entries, topics, risks) {
  const rows=new Map(), seen=new Set(), byRisk=new Map(array(risks).map(m=>[m.id,[]]));
  let excluded=0, duplicates=0;
  for(const entry of array(entries)){
    if(!valid(entry)){excluded++;continue;}
    if(seen.has(entry.id)){duplicates++;continue;}
    seen.add(entry.id);rows.set(entry.id,{entry,topics:topicIds(entry,topics),risks:[]});
  }
  for(const row of rows.values()) for(const risk of array(risks)){
    if(riskMatches(row.entry,risk,topics)){row.risks.push(risk.id);byRisk.get(risk.id).push(row.entry);}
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
