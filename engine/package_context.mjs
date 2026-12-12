// Contextual routing of analyst update packages. Not a substitute for primary evidence.
import {createHash} from 'node:crypto';
import {readdirSync,readFileSync,writeFileSync,renameSync,existsSync} from 'node:fs';
import {resolve} from 'node:path';
import {buildIndex} from '../site/analysis-context.mjs';

const hash=data=>createHash('sha256').update(data).digest('hex');
const isDate=s=>typeof s==='string' && /^\d{4}-\d{2}-\d{2}$/.test(s);
const safeName=s=>/^[A-Za-z0-9][A-Za-z0-9_.-]*\.json$/.test(s);

export function buildPackageContext(root,topics,risks){
  const dir=resolve(root,'vps/updates');
  const names=existsSync(dir)?readdirSync(dir).filter(safeName).sort():[];
  const entries=[],sources=[],counts={document:0,claim:0,analysis:0},skipped=[];
  for(const name of names){
    const raw=readFileSync(resolve(dir,name),'utf8');
    const data=JSON.parse(raw);
    if(data.schema!=='strata.knowledge/1' || !Array.isArray(data.records)){
      skipped.push(name);continue;
    }
    sources.push({file:name,sha256:hash(raw),records:data.records.length});
    for(let i=0;i<data.records.length;i++){
      const record=data.records[i],kind=record?.type;
      if(!(kind in counts)){continue;}
      counts[kind]++;
      // A document title alone is metadata, not an analytical conclusion.
      if(kind==='document')continue;
      const title=kind==='claim'?record.proposition:record.question;
      if(typeof title!=='string'||!title.trim()||typeof record.entity!=='string')continue;
      const context=kind==='claim'?title:record.analysis;
      if(typeof context!=='string'||!context.trim())continue;
      const source_url=kind==='claim'&&typeof record.evidence_url==='string'&&record.evidence_url.startsWith('https://')
        ?record.evidence_url:null;
      const evidence_ids=Array.isArray(record.evidence_ids)?record.evidence_ids.filter(x=>typeof x==='string'):[];
      const id=hash(JSON.stringify([kind,record.entity,title,context,source_url,evidence_ids]));
      entries.push({
        id,availability:'analysis',entity:record.entity,
        title:title.slice(0,350),search_text:context,
        finding_preview:[context.slice(0,450)],
        mass_type:kind==='claim'?'document':'strategic',
        date:isDate(record.event_date)?record.event_date:isDate(data.asof)?data.asof:'',
        source_dates:isDate(record.event_date)?[record.event_date]:[],
        source_url,source_ids:evidence_ids,
        package_file:name,package_record:i,record_type:kind
      });
    }
  }
  const index=buildIndex(entries,topics,risks);
  const rows=[...index.rows.values()].map(({entry,risks:riskIds,topics:topicIds})=>({
    id:entry.id,package:entry.package_file,record_index:entry.package_record,
    record_type:entry.record_type,entity:entry.entity,date:entry.date||null,
    source_url:entry.source_url,evidence_ids:entry.source_ids,
    title:entry.title,excerpt:entry.finding_preview[0],
    risk_ids:riskIds,topic_ids:topicIds,
    status:'unverified_context_only'
  })).sort((a,b)=>a.package.localeCompare(b.package)||a.record_index-b.record_index);
  return {schema:'strata.package-context/1',source:'vps/updates',
    source_revisions:sources,packages:sources.length,
    records:Object.values(counts).reduce((a,b)=>a+b,0),
    record_types:counts,candidates:rows.length,
    risk_linked:rows.filter(r=>r.risk_ids.length).length,
    topic_linked:rows.filter(r=>r.topic_ids.length).length,
    skipped_packages:skipped,rows,
    note:'Analyst package statements are unverified contextual candidates, never observed risk indicators, primary-source evidence, forecast outcomes or rating inputs.'};
}
export function writePackageContext(root,topics,risks){
  const data=buildPackageContext(root,topics,risks);
  const file=resolve(root,'site/data/package-context.json');
  const next=JSON.stringify(data,null,2)+'\n';
  if(!existsSync(file)||readFileSync(file,'utf8')!==next){
    writeFileSync(file+'.tmp',next);
    renameSync(file+'.tmp',file);
  }
  return data;
}
