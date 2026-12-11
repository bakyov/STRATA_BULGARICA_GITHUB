'use strict';
(() => {
const $=id=>document.getElementById(id);
const make=(tag,text,parent)=>{const e=document.createElement(tag);e.textContent=text;parent.append(e);return e;};
let strategicTopic=null, contextualIds=null;
const norm=s=>String(s??'').toLocaleLowerCase('bg').normalize('NFC');
const params=new URLSearchParams(location.search);
const fetchJSON=async(path,fresh=false)=>{const r=await fetch(path,fresh?{cache:'no-cache'}:{});if(!r.ok)throw Error(r.status);return r.json();};
let manifest,massIndex,massUnavailable=false,matches=[],page=0;const SIZE=30;
function render(){
  $('rows').replaceChildren();
  for(const x of matches.slice(page*SIZE,(page+1)*SIZE)){
    const card=make('article','',$('rows'));card.className='doc obs-doc';
    make('small',(x.mass_type?(x.entities||[]).map(k=>manifest.entities[k]||k).join(' · ')||'Международен обхват':manifest.entities[x.entity])+' · '+x.date,card);
    make('h3',x.availability==='bibliography_only'?(x.source_titles?.[0]?'Библиографски запис: '+x.source_titles[0]:'Библиографски материал'):x.title,card);make('p',x.availability==='bibliography_only'?'Библиография · свързани източници':(x.mass_type==='document'?'STRATA BULGARICA.AI · Документален анализ':x.mass_type==='synthesis'?'STRATA BULGARICA AI · Сравнителен анализ':'STRATA BULGARICA AI · Аналитична оценка'),card);
    if(x.availability==='bibliography_only'&&x.source_titles.length)make('p',x.source_titles.slice(0,3).join(' · '),card);
    make('a',x.availability==='bibliography_only'?'Разгледай източниците →':'Прочети анализа →',card).href='analyses.html?id='+encodeURIComponent(x.id);
  }
  $('page').textContent=matches.length?'Страница '+(page+1)+' от '+Math.ceil(matches.length/SIZE):'';
  $('prev').disabled=page===0;$('next').disabled=(page+1)*SIZE>=matches.length;
}
function search(){
  const q=norm($('q').value).match(/[\p{L}\p{N}]+/gu)||[],e=$('entity').value,availability=$('availability')?.value||'';
  const evidence=params.get('evidence');
  matches=manifest.entries.filter(x=>(!contextualIds||contextualIds.has(x.id))&&(!availability||x.availability===availability||x.mass_type===availability||(availability==='strategic'&&!x.mass_type&&x.availability==='analysis'))&&(!evidence||(x.source_ids||[]).includes(evidence))&&(!e||x.entity===e||(x.entities||[]).includes(e))&&q.every(w=>norm([x.title,x.search_text,manifest.entities[x.entity],...(x.entities||[]).map(k=>manifest.entities[k]),...x.source_titles].join(' ')).includes(w)));
  page=0;$('status').textContent='Резултати: '+matches.length+(massUnavailable?' · Част от документалната база временно не е достъпна.':'');render();
}
function sourceLink(parent,title,url){
  const a=make('a',title,parent);
  try{const u=new URL(url);if(u.protocol==='https:'&&!u.username&&!u.password){a.href=u.href;a.target='_blank';a.rel='noopener noreferrer';}}catch{}
}
// Public editorial presentation: preserve substantive caveats and original archive.
function editorialText(value,legacyAliases=false){
  const text=String(value??'')
    .replace(/\brelation_evidence\b/gi,'данните за двустранните отношения')
    .replace(/\b(?:entity|pair|multi):[A-Z]{3}(?::[A-Z]{3})*\b/g,m=>m.split(':').slice(1).map(k=>manifest.entities[k]||k).join(' – '));
  if(!legacyAliases)return text;
  return text.replace(/\(\s*[dDдД]\d{1,3}(?:\s*(?:[,;\/–-]|\bи\b)\s*[dDдД]\d{1,3})*\s*\)/gu,'')
    .replace(/\[\s*[dDдД]\d{1,3}(?:\s*(?:[,;\/–-]|\bи\b)\s*[dDдД]\d{1,3})*\s*\]/gu,'')
    .replace(/(?<![\p{L}\p{N}-])[dDдД]\d{1,3}(?:\s*(?:[,;\/–-]|и|and)\s*[dDдД]\d{1,3})+(?![\p{L}\p{N}-])/gu,'няколко документа')
    .replace(/(?<![\p{L}\p{N}-])[dDдД]\d{1,3}\s*\(([^()\n]+)\)/gu,'$1')
    .replace(/(?<![\p{L}\p{N}-])[dDдД]\d{1,3}(?![\p{L}\p{N}-])/gu,'един от документите')
    .replace(/[ \t]+([,.;:])/g,'$1')
    .replace(/[ \t]{2,}/g,' ');
}
function analysisBody(card,value,legacyAliases=false){
  let started=false;
  for(const raw of String(value??'').split(/\n\s*\n/)){
    const p=editorialText(raw,legacyAliases).trim();if(!p)continue;
    const h=p.match(/^(?:\d+[.)]\s*)?(Общи позиции|Различаващи се позиции|Промени във времето|Противоречия|Хронология и противоречия|Значение за България|Заключение|Ключови изводи|Неизвестни и наблюдавани индикатори|Официални решения срещу доктрина\/интерпретации)(?:\s*\([^\n:]*\))?\s*:\s*/i);
    if(h){const label=h[1].toLocaleLowerCase('bg');make('h3',label[0].toLocaleUpperCase('bg')+label.slice(1),card);const body=p.slice(h[0].length);if(body)make('p',body,card);}
    else {if(!started)make('h3','Анализ',card);make('p',p,card);}
    started=true;
  }
}
function relatedAnalyses(card,entry){
  const entities=new Set([entry.entity,...(entry.entities||[])].filter(Boolean));
  const sources=new Set(entry.source_ids||[]);
  const ranked=manifest.entries.filter(e=>e.id!==entry.id&&e.availability!=='bibliography_only').map(e=>({e,shared:(e.source_ids||[]).filter(s=>sources.has(s)).length,geo:[...new Set([e.entity,...(e.entities||[])])].filter(k=>entities.has(k)).length})).filter(x=>x.shared||x.geo).sort((a,b)=>b.shared-a.shared||b.geo-a.geo||String(b.e.date).localeCompare(String(a.e.date))).slice(0,5);
  if(!ranked.length)return;
  make('h3','Свързани анализи',card);const ul=make('ul','',card);
  for(const {e,shared} of ranked){const li=make('li','',ul);make('a',e.title,li).href='analyses.html?id='+encodeURIComponent(e.id);make('small',shared?' · Общи източници':' · Общ географски обхват',li);}
}
async function massDetail(entry){
  if(!/^[a-f0-9]{64}$/.test(entry.id))throw Error('invalid mass id');
  const doc=entry.mass_type==='document';
  if(doc&&!/^documents-[a-f0-9]{2}\.json$/.test(entry.file))throw Error('invalid shard');
  if(!doc&&entry.file!=='syntheses.json')throw Error('invalid synthesis');
  const rows=await fetchJSON('data/mass/'+entry.file,true);
  const x=rows.find(r=>doc?r.id===entry.id:r.group===entry.group);
  if(!x)throw Error('missing record');
  $('filters').hidden=true;$('status').textContent=(doc?'Документален анализ':'Сравнителен анализ')+' · '+entry.date;
  const card=make('article','',$('rows'));card.className='panel obs-brief';
  make('h2',entry.title,card);
  make('p','STRATA BULGARICA AI · '+(doc?'Документален анализ':'Синтез на свързани източници'),card);
  if(doc){
    for(const [i,p] of x.parts.entries()){
      if(i===0)make('h3','Анализ',card);
      make('p',p.summary,card);
      if(p.facts.length){make('h3','Ключови сведения',card);const ul=make('ul','',card);for(const f of p.facts)make('li',f.statement,ul);}
    }
    make('h3','Първоизточник',card);sourceLink(card,x.title,x.url);

  }else{
    analysisBody(card,x.analysis,true);
    make('h3','Източници',card);
    const ul=make('ul','',card);for(const s of entry.sources||[])sourceLink(make('li','',ul),s.title,s.url);
  }
  relatedAnalyses(card,entry);
  make('a','Всички анализи →',card).href='analyses.html';
  document.title='STRATA BULGARICA · '+entry.title;
}
async function detail(id){
  const entry=manifest.entries.find(x=>x.id===id);
  if(entry?.mass_type){await massDetail(entry);return;}
  if(!entry||! /^[a-f0-9]{16}-[a-f0-9]{64}\.json$/.test(entry.file)){ $('status').textContent='Анализът не е намерен.';return;}
  const x=await fetchJSON('data/analyses/'+entry.file,true);
  if(x.id!==id)throw Error('wrong analysis');
  $('filters').hidden=true;$('status').textContent=(x.availability==='bibliography_only'?'Библиографски материал':'STRATA BULGARICA AI · Аналитична оценка')+' · '+x.date;
  const card=make('article','',$('rows'));card.className='panel obs-brief';
  make('h2',x.availability==='bibliography_only'?(entry.source_titles?.[0]?'Библиографски запис: '+entry.source_titles[0]:'Библиографски материал'):x.title,card);make('p',manifest.entities[x.entity],card);
  if(x.availability==='bibliography_only'){make('p','Библиографски сведения и препратки към първоизточниците.',card);}else analysisBody(card,x.analysis);
  make('h3','Източници',card);
  const ul=make('ul','',card);
  for(const s of x.sources){const li=make('li','',ul);const a=make('a',s.title,li);try{const u=new URL(s.url);if(u.protocol==='https:'&&!u.username&&!u.password){a.href=u.href;a.target='_blank';a.rel='noopener noreferrer';}}catch{}if(s.source)make('small',' · '+s.source,li);const cls={institutional:'Институционален източник',media:'Медийна публикация',research:'Научна доктрина и експертиза',forum:'Форум',dataset:'Данни'};if(cls[s.source_class])make('small',' · '+cls[s.source_class],li);if(s.in_catalogue){make('span',' · ',li);make('a','Запис в архива →',li).href='catalogue.html?entity='+encodeURIComponent(x.entity)+'&id='+encodeURIComponent(s.id);}}
  if(x.availability!=='bibliography_only')relatedAnalyses(card,entry);
  make('a','Още анализи за тази държава или организация →',card).href='analyses.html?entity='+encodeURIComponent(x.entity);
  document.title='STRATA BULGARICA · '+x.title;
}
async function init(){
 try{
  manifest=await fetchJSON('data/analyses/index.json',true);
  if(params.get('topic')){
    const cfg=await fetchJSON('strategic-topics.json',true);
    strategicTopic=cfg.topics.find(t=>t.id===params.get('topic'));
    if(!strategicTopic)throw Error('unknown topic');
    const heading=document.createElement('p');heading.textContent='Тема: '+strategicTopic.title+' · Подборът е по ключови думи; относимостта подлежи на проверка.';
    $('filters').before(heading);const clear=document.createElement('a');clear.href='analyses.html';clear.textContent='Всички записи →';heading.append(' · ',clear);
  }
  if(manifest.schema!=='strata.analyses/1')throw Error('schema');
  try{massIndex=await fetchJSON('data/mass/index.json',true);if(massIndex.schema==='strata.mass/1'){manifest.entities={...manifest.entities,...massIndex.entities};manifest.entries=[...manifest.entries,...(massIndex.entries||[]).filter(e=>e.mass_type!=='synthesis'||e.editorial_public===true)].sort((a,b)=>String(b.date).localeCompare(String(a.date)));}else{massUnavailable=true;}}catch{massUnavailable=true;}
  for(const [id,label] of Object.entries(manifest.entities).sort((a,b)=>a[1].localeCompare(b[1],'bg')))make('option',label,$('entity')).value=id;
  if(params.get('evidence'))make('a','Всички анализи →',$('filters')).href='analyses.html';
  $('q').value=params.get('q')||'';const selected=params.get('entity')||'';if(selected&&!Object.hasOwn(manifest.entities,selected)&&/^[A-Z0-9]{2,8}$/.test(selected))make('option',selected+' · няма индекс за субекта',$('entity')).value=selected;$('entity').value=selected;if($('entity').selectedIndex<0)$('entity').value='';
  const type=params.get('type')||'';if([...$('availability').options].some(o=>o.value===type))$('availability').value=type;
  if(params.get('id')){await detail(params.get('id'));return;}
  if(strategicTopic){const context=await import('./analysis-context.mjs');contextualIds=new Set(manifest.entries.filter(e=>context.topicIds(e,[strategicTopic]).includes(strategicTopic.id)).map(e=>e.id));}
  if(params.has('risks')){
    const ids=[...new Set((params.get('risks')||'').split(',').filter(Boolean))];
    if(!ids.length||ids.length>100||ids.some(id=>!(/^[a-z0-9-]{1,64}$/).test(id)))throw Error('invalid risk context');
    const [context,cfg,obs]=await Promise.all([import('./analysis-context.mjs'),fetchJSON('strategic-topics.json',true),fetchJSON('data/observatory.json',true)]);
    const risks=obs.analysis?.risk_register||obs.analysis?.monitors||[];
    const chosen=risks.filter(m=>ids.includes(m.id));
    if(chosen.length!==ids.length)throw Error('unknown risk context');
    const index=context.buildIndex(manifest.entries,cfg.topics,chosen);
    contextualIds=new Set(context.selectEntries(index,ids).map(e=>e.id));
    const heading=document.createElement('p');
    heading.textContent=(chosen.length===1?'Свързани анализи: '+chosen[0].title:'Свързани анализи по '+chosen.length+' наблюдавани риска')+' · Тематичен подбор, не промяна на оценките.';
    $('filters').before(heading);const clear=document.createElement('a');clear.href='analyses.html';clear.textContent='Всички записи →';heading.append(' · ',clear);
  }
  if(params.has('contextEntities')||params.has('contextTopics')){
    const parse=(key,pattern,max)=>{if(!params.has(key))return [];const ids=[...new Set((params.get(key)||'').split(',').filter(Boolean))];if(!ids.length||ids.length>max||ids.some(id=>!pattern.test(id)))throw Error('invalid scope context');return ids;};
    const entityIds=parse('contextEntities',/^[A-Z0-9]{2,8}$/,250),topicIds=parse('contextTopics',/^[a-z0-9-]{1,64}$/,100);
    const [context,cfg]=await Promise.all([import('./analysis-context.mjs'),fetchJSON('strategic-topics.json',true)]);
    if(topicIds.some(id=>!cfg.topics.some(t=>t.id===id)))throw Error('unknown topic context');
    const index=context.buildIndex(manifest.entries,cfg.topics,[]);
    const entries=context.selectScope(index,{entityIds,topicIds});
    contextualIds=new Set(entries.filter(e=>!contextualIds||contextualIds.has(e.id)).map(e=>e.id));
    manifest.entries=entries.filter(e=>contextualIds.has(e.id));
    const heading=document.createElement('p');heading.textContent='Свързани анализи по избрания обхват · '+manifest.entries.length.toLocaleString('bg-BG');
    $('filters').before(heading);const clear=document.createElement('a');clear.href='analyses.html';clear.textContent='Всички записи →';heading.append(' · ',clear);
  }
  $('filters').addEventListener('submit',e=>{e.preventDefault();search();});
  $('prev').addEventListener('click',()=>{if(page>0){page--;render();}});
  $('next').addEventListener('click',()=>{if((page+1)*SIZE<matches.length){page++;render();}});
  search();
 }catch(e){$('status').textContent='Анализите временно не са достъпни.';}
}
init();
})();
