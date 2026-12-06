// Optional, read-only contributions. A candidate is not an accepted risk assessment.
const array = v => Array.isArray(v) ? v : [];
const nonempty = v => typeof v === 'string' && v.trim().length > 0;
const unique = v => Array.isArray(v) && v.length > 0 && v.every(nonempty) && new Set(v).size === v.length;
const schema = 'strata.analytical-contributions/1';
const modules = new Set(['monitor','risk','riskmatrix','intel','horizon','decide','keyfindings','developments','treaties','entity','topic','briefs']);
const kinds = new Set(['context','legal_context','monitoring_question','calendar_question','scenario_condition','strategic_opportunity']);
const validDate = s => {
  if(typeof s!=='string'||!/^\d{4}-\d{2}-\d{2}$/.test(s)) return false;
  const d=new Date(s+'T00:00:00Z');
  return Number.isFinite(d.getTime())&&d.toISOString().slice(0,10)===s;
};
export function buildContributions(registry,entries,risks){
  if(registry?.schema!==schema||!Array.isArray(registry.records))return [];
  const byId=new Map(), collisions=new Set(), seen=new Set(), result=[];
  for(const entry of array(entries)){
    if(!entry||!nonempty(entry.id))continue;
    if(byId.has(entry.id))collisions.add(entry.id);
    byId.set(entry.id,entry);
  }
  const knownRisks=new Set(array(risks).map(r=>r.id));
  for(const c of registry.records){
    if(!c||!nonempty(c.analysis_id)||!(/^[a-f0-9]{16}$/).test(c.analysis_id)||c.id!=='contribution-'+c.analysis_id||seen.has(c.id))continue;
    seen.add(c.id);
    const e=byId.get(c.analysis_id);
    if(!e||collisions.has(e.id)||e.availability!=='analysis'||e.mass_type||
       c.status!=='candidate'||c.assessment_change!==false||!kinds.has(c.kind)||
       !['title','anchor','question','criterion','limitation'].every(k=>nonempty(c[k])))continue;
    if(!new RegExp('^'+e.id+'-[a-f0-9]{64}\\.json$').test(c.analysis_file)||e.file!==c.analysis_file)continue;
    if(!unique(c.risk_ids)||!c.risk_ids.every(id=>knownRisks.has(id))||
       !unique(c.modules)||!c.modules.every(id=>modules.has(id))||
       !unique(c.source_ids)||!c.source_ids.every(id=>/^[a-f0-9]{24}$/.test(id)&&array(e.source_ids).includes(id)))continue;
    if(c.deadline!==null&&!validDate(c.deadline))continue;
    if(['monitoring_question','calendar_question'].includes(c.kind)&&!c.deadline)continue;
    result.push(c);
  }
  return result;
}
export function selectContributions(records,route,riskIds){
  const wanted=new Set(array(riskIds));
  if(!wanted.size)return [];
  const target=route==='risk'||route==='riskmatrix'?'monitor':route;
  return array(records).filter(c=>c.modules.includes(target)&&c.risk_ids.some(id=>wanted.has(id)))
    .sort((a,b)=>(a.deadline||'9999-12-31').localeCompare(b.deadline||'9999-12-31')||a.id.localeCompare(b.id));
}
export function renderContributions(records,{route,riskIds,container,formatDate,asof}){
  if(!container)return;
  container.querySelector('#analytical-contributions-panel')?.remove();
  const selected=selectContributions(records,route,riskIds);
  if(!selected.length)return;
  const d=container.ownerDocument, panel=d.createElement('details');
  panel.className='panel scope-disclosure';
  panel.id='analytical-contributions-panel';
  panel.open=route==='monitor'||route==='intel';
  const add=(parent,tag,text)=>{const el=d.createElement(tag);el.textContent=text;parent.append(el);return el;};
  add(panel,'summary','Аналитични приноси за наблюдение ('+selected.length.toLocaleString('bg-BG')+')');
  add(panel,'p','Въпроси, критерии и правни изводи от публикувани анализи. Не представляват нови установени събития, приети преоценки или числови прогнози.').className='muted';
  for(const c of selected){
    const row=add(panel,'article','');row.className='scope-evidence-row';row.dataset.contribution=c.id;
    add(row,'h3',c.title);
    add(row,'p',c.question);
    add(row,'p','Критерий за проверка: '+c.criterion);
    if(c.deadline)add(row,'small',(validDate(asof)&&c.deadline<asof?'Срокът за проверка е изтекъл; резултатът не е установен: ':'Срок за проверка: ')+formatDate(c.deadline));
    add(row,'p','Ограничение: '+c.limitation).className='muted';
    const a=add(row,'a','Анализ и източници →');a.className='context-link';a.href='analyses.html?id='+encodeURIComponent(c.analysis_id);
  }
  container.append(panel);
}
