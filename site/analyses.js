'use strict';
(() => {
const $=id=>document.getElementById(id);
const make=(tag,text,parent)=>{const e=document.createElement(tag);e.textContent=text;parent.append(e);return e;};
let strategicTopic=null;
const norm=s=>String(s??'').toLocaleLowerCase('bg').normalize('NFC');
const params=new URLSearchParams(location.search);
const fetchJSON=async(path,fresh=false)=>{const r=await fetch(path,fresh?{cache:'no-cache'}:{});if(!r.ok)throw Error(r.status);return r.json();};
let manifest,matches=[],page=0;const SIZE=30;
function render(){
  $('rows').replaceChildren();
  for(const x of matches.slice(page*SIZE,(page+1)*SIZE)){
    const card=make('article','',$('rows'));card.className='doc obs-doc';
    make('small',manifest.entities[x.entity]+' · '+x.date,card);
    make('h3',x.availability==='bibliography_only'?(x.source_titles?.[0]?'Библиографски запис: '+x.source_titles[0]:'Библиографски материал'):x.title,card);make('p',x.availability==='bibliography_only'?'Библиография · свързани източници':'STRATA BULGARICA AI · Аналитична оценка',card);
    if(x.availability==='bibliography_only'&&x.source_titles.length)make('p',x.source_titles.slice(0,3).join(' · '),card);
    make('a',x.availability==='bibliography_only'?'Разгледай източниците →':'Прочети анализа →',card).href='analyses.html?id='+encodeURIComponent(x.id);
  }
  $('page').textContent=matches.length?'Страница '+(page+1)+' от '+Math.ceil(matches.length/SIZE):'';
  $('prev').disabled=page===0;$('next').disabled=(page+1)*SIZE>=matches.length;
}
function search(){
  const q=norm($('q').value).match(/[\p{L}\p{N}]+/gu)||[],e=$('entity').value,availability=$('availability')?.value||'';
  const evidence=params.get('evidence');
  matches=manifest.entries.filter(x=>(!availability||x.availability===availability)&&(!strategicTopic||strategicTopic.terms.some(t=>norm([x.title,...x.source_titles].join(' ')).includes(norm(t))))&&(!evidence||(x.source_ids||[]).includes(evidence))&&(!e||x.entity===e)&&q.every(w=>norm([x.title,x.search_text,manifest.entities[x.entity],...x.source_titles].join(' ')).includes(w)));
  page=0;$('status').textContent='Резултати: '+matches.length+' · Общо анализи: '+manifest.count+' · С публикуван текст: '+(manifest.published_count??manifest.count)+' · Библиография: '+(manifest.archive_count??0);render();
}
async function detail(id){
  const entry=manifest.entries.find(x=>x.id===id);
  if(!entry||! /^[a-f0-9]{16}-[a-f0-9]{64}\.json$/.test(entry.file)){ $('status').textContent='Анализът не е намерен.';return;}
  const x=await fetchJSON('data/analyses/'+entry.file);
  if(x.id!==id)throw Error('wrong analysis');
  $('filters').hidden=true;$('status').textContent=(x.availability==='bibliography_only'?'Материал за проверка':'STRATA BULGARICA AI · Аналитична оценка')+' · '+x.date;
  const card=make('article','',$('rows'));card.className='panel obs-brief';
  make('h2',x.availability==='bibliography_only'?(entry.source_titles?.[0]?'Библиографски запис: '+entry.source_titles[0]:'Библиографски материал'):x.title,card);make('p',manifest.entities[x.entity],card);
  if(x.availability==='bibliography_only'){make('p','Аналитичният текст е запазен. Достъпните библиографски сведения са посочени по-долу; те не установяват сами по себе си съдържанието на документите или достоверността на изводите.',card);make('p','Достъпни препратки: '+x.sources.length+' от '+x.source_count,card);}else for(const p of x.analysis.split(/\n\s*\n/))make('p',p,card);
  make('h3','Доказателствена основа',card);
  const ul=make('ul','',card);
  for(const s of x.sources){const li=make('li','',ul);const a=make('a',s.title,li);try{const u=new URL(s.url);if(u.protocol==='https:'&&!u.username&&!u.password){a.href=u.href;a.target='_blank';a.rel='noopener noreferrer';}}catch{}if(s.source)make('small',' · '+s.source,li);const cls={institutional:'Институционален източник',media:'Медийна публикация',research:'Научна доктрина и експертиза',forum:'Форум',dataset:'Данни'};if(cls[s.source_class])make('small',' · '+cls[s.source_class],li);if(s.in_catalogue){make('span',' · ',li);make('a','Запис в архива →',li).href='catalogue.html?entity='+encodeURIComponent(x.entity)+'&id='+encodeURIComponent(s.id);}}
  make('p','Посочените източници са свързани с анализа. Проверката на препратките не заменя независимата оценка на изводите.',card);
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
  for(const [id,label] of Object.entries(manifest.entities).sort((a,b)=>a[1].localeCompare(b[1],'bg')))make('option',label,$('entity')).value=id;
  if(params.get('evidence'))make('a','Всички анализи →',$('filters')).href='analyses.html';
  $('q').value=params.get('q')||'';const selected=params.get('entity')||'';if(selected&&!Object.hasOwn(manifest.entities,selected)&&/^[A-Z0-9]{2,8}$/.test(selected))make('option',selected+' · няма индекс за субекта',$('entity')).value=selected;$('entity').value=selected;if($('entity').selectedIndex<0)$('entity').value='';
  if(params.get('id')){await detail(params.get('id'));return;}
  $('filters').addEventListener('submit',e=>{e.preventDefault();search();});
  $('prev').addEventListener('click',()=>{if(page>0){page--;render();}});
  $('next').addEventListener('click',()=>{if((page+1)*SIZE<matches.length){page++;render();}});
  search();
 }catch(e){$('status').textContent='Анализите временно не са достъпни.';}
}
init();
})();
