'use strict';
(() => {
const $ = id => document.getElementById(id);
let strategicTopic=null;
const norm = v => String(v ?? '').toLocaleLowerCase('bg').normalize('NFC');
const words = v => norm(v).match(/[\p{L}\p{N}]+/gu) || [];
const aliases = [['българия','bulgaria','bgr'],['турция','turkey','türkiye','tur'],['китай','china','chn'],['русия','russia','rus'],['газ','gas'],['черноморска','черно','black sea'],['сигурност','security']];
const stop = new Set(['и','на','между','в','за','от','the','of','and','in','between']);
const terms = q => words(q).filter(w => !stop.has(w)).map(w => aliases.find(a => a.includes(w)) || [w]);
let manifest, matches = [], page = 0, generation = 0;
const SIZE = 30, params = new URLSearchParams(location.search);
const fetchJSON = async (path, fresh=false) => {
  const r = await fetch(path, fresh ? {cache:'no-cache'} : {});
  if (!r.ok) throw Error('HTTP '+r.status);
  return r.json();
};
const make = (tag, text, parent) => {const e=document.createElement(tag);e.textContent=text;parent.append(e);return e;};
const dateKey = v => {const n=Date.parse(v);return Number.isFinite(n)?n:0;};
function render() {
  $('rows').replaceChildren();
  for (const {row:r} of matches.slice(page*SIZE,(page+1)*SIZE)) {
    const card=make('article','',$('rows')); card.className='doc obs-doc';
    make('small',[manifest.entities[r.entity],manifest.categories[r.category],r.date||'без дата',r.source].join(' · '),card);
    make('h3',r.title,card);
    make('p','Библиографски сведения. Пълният текст, ако е достъпен, се намира при първоизточника.',card);
    const a=make('a','Оригинален източник ↗',card);
    try {const u=new URL(r.url);if(u.protocol==='https:'&&!u.username&&!u.password){a.href=u.href;a.target='_blank';a.rel='noopener noreferrer';}}catch{}
    make('span',' · ',card);
    const direct=make('a','Постоянна препратка',card);
    direct.href='catalogue.html?entity='+encodeURIComponent(r.entity)+'&id='+encodeURIComponent(r.id);
    if(r.kind!=='bibliography_metadata'){make('span',' · ',card);make('a','Свързани анализи →',card).href='analyses.html?evidence='+encodeURIComponent(r.id);}
  }
  $('page').textContent=matches.length?'Страница '+(page+1)+' от '+Math.ceil(matches.length/SIZE):'';
  $('prev').disabled=page===0; $('next').disabled=(page+1)*SIZE>=matches.length;
}
async function search(id='') {
  const g=++generation, entity=$('entity').value, category=$('category').value, year=$('year').value, source=norm($('source').value.trim()), q=terms($('q').value);
  $('analysisSearch').href='analyses.html?'+new URLSearchParams({q:$('q').value,entity,...(strategicTopic?{topic:strategicTopic.id}:{})}).toString();
  const shards=manifest.shards.filter(s=>(!entity||s.entity===entity)&&(!id||(s.first<=id&&id<=s.last)));
  let cursor=0; const result=[];
  $('status').textContent='Търсене…'; $('rows').replaceChildren();$('prev').disabled=$('next').disabled=true;
  try {
    async function worker() {
      while(cursor<shards.length&&g===generation) {
        const s=shards[cursor++];
        if(!/^[A-Z0-9]+-[a-f0-9]{64}\.json$/.test(s.file))throw Error('invalid shard');
        const rows=await fetchJSON('data/catalogue/'+s.file);
        if(!Array.isArray(rows)||rows.length!==s.count)throw Error('incomplete shard');
        for(const row of rows) {
          if((id&&row.id!==id)||(category&&row.category!==category)||(year&&String(new Date(row.date).getUTCFullYear())!==year)||(source&&!norm(row.source).includes(source)))continue;
          const title=norm(row.title), hay=norm([row.title,row.source,row.entity,manifest.entities[row.entity],manifest.categories[row.category]].join(' '));
          if(!q.every(a=>a.some(w=>hay.includes(w))))continue;
          if(strategicTopic&&!strategicTopic.terms.some(t=>hay.includes(norm(t))))continue;
          const score=q.reduce((n,a)=>n+(a.some(w=>title.includes(w))?2:1),0);
          result.push({row,score});
        }
      }
    }
    await Promise.all(Array.from({length:Math.min(4,shards.length)},worker));
    if(g!==generation)return;
    const dateSort=$('sort').value==='date';
    result.sort((a,b)=>(dateSort?0:b.score-a.score)||dateKey(b.row.date)-dateKey(a.row.date)||a.row.id.localeCompare(b.row.id));
    matches=result;page=0;$('status').textContent='Резултати: '+matches.length+' · Общо записи в каталога: '+manifest.count;render();
  } catch(e) {if(g===generation){matches=[];page=0;render();$('status').textContent='Каталогът не е зареден изцяло. Опитайте отново.';}}
}
async function init(){
 try{
  manifest=await fetchJSON('data/catalogue/index.json',true);
  if(params.get('topic')){
    const cfg=await fetchJSON('strategic-topics.json',true);
    strategicTopic=cfg.topics.find(t=>t.id===params.get('topic'));
    if(!strategicTopic)throw Error('unknown topic');
    const heading=document.createElement('p');heading.textContent='Тема: '+strategicTopic.title+' · Подборът е по ключови думи; относимостта подлежи на проверка.';
    $('filters').before(heading);const clear=document.createElement('a');clear.href='catalogue.html';clear.textContent='Всички записи →';heading.append(' · ',clear);
  }
  if(manifest.schema!=='strata.catalogue/1')throw Error('schema');
  for(const [id,label] of Object.entries(manifest.entities).sort((a,b)=>a[1].localeCompare(b[1],'bg')))make('option',label,$('entity')).value=id;
  for(const [id,label] of Object.entries(manifest.categories))make('option',label,$('category')).value=id;
  $('q').value=params.get('q')||'';const selected=params.get('entity')||'';if(selected&&!Object.hasOwn(manifest.entities,selected)&&/^[A-Z0-9]{2,8}$/.test(selected))make('option',selected+' · няма индекс за субекта',$('entity')).value=selected;$('entity').value=selected;if($('entity').selectedIndex<0)$('entity').value='';
  $('filters').addEventListener('submit',e=>{e.preventDefault();search();});
  $('prev').addEventListener('click',()=>{if(page>0){page--;render();}});
  $('next').addEventListener('click',()=>{if((page+1)*SIZE<matches.length){page++;render();}});
  await search(params.get('id')||'');
 }catch(e){$('status').textContent='Каталогът още не е публикуван или временно не е достъпен.';}
}
init();
})();
