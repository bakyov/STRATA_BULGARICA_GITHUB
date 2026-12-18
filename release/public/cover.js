'use strict';
(()=>{
 const by=id=>document.getElementById(id);
 const node=(name,txt,cls='')=>{
   const n=document.createElement(name);n.textContent=txt;n.className=cls;return n;
 };
 const act=(txt,fn,cls='under')=>{
   const b=node('button',txt,cls);b.type='button';b.onclick=fn;return b;
 };
 const anchor=(txt,href)=>{
   const a=node('a',txt);a.href=href;a.rel='noopener noreferrer';a.target='_blank';return a;
 };
 const {case:book,performance:score}=readingCopy;
 const items=Object.fromEntries(book.items.map(i=>[i.id,i]));
 const docs=Object.fromEntries(book.documents.map(d=>[d.file,d]));
 const date=s=>new Date(s+'T12:00Z').toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'});
 const dialog=by('reader'), entry=by('entry');
 const show=(label,title,...content)=>{
   const heading=node('h2',title);heading.id='readerTitle';heading.tabIndex=-1;
   entry.replaceChildren(node('div',label,'eyebrow'),heading,...content);
   if(!dialog.open)dialog.showModal();
   heading.focus({preventScroll:true});dialog.scrollTop=0;
 };
 by('close').onclick=()=>dialog.close();
 dialog.addEventListener('click',e=>{if(e.target===dialog&&e.clientX<dialog.getBoundingClientRect().left)dialog.close()});
 const source=(d,c)=>{
   const block=node('div','','source');
   if(c)block.append(node('div',c.stance,'eyebrow'),node('p',c.reason));
   block.append(anchor(d.title+' ↗',d.url),node('p',d.scope),node('small',d.issuer+' · '+date(d.date)));
   return block;
 };
 const citeAll=()=>show('Historical case · 11 records','Sources and scope',
   node('p','Selected passages in English, Bulgarian and Romanian. Dates refer to the documents. Open the issuing institution or publisher to inspect the text.'),
   ...book.documents.map(d=>source(d)),act('Explore all findings',()=>search()));
 by('sources').onclick=citeAll;
 function read(id){
   const item=items[id],later=book.items.find(i=>i.supersedes===id);
   const more=[];
   for(const [key,value] of Object.entries(item)){
     if(['status','due','observed','resolution','limit','measure','horizon'].includes(key))
       more.push(node('p',key[0].toUpperCase()+key.slice(1)+' · '+value,'fine'));
   }
   if(item.alternative)more.push(act('Test the alternative ↗',()=>read(item.alternative)));
   if(item.supersedes)more.push(act('Earlier assessment ←',()=>read(item.supersedes)));
   if(later)more.push(act('Subsequent assessment →',()=>read(later.id)));
   show(item.kind+' · Historical reconstruction · '+date(item.as_of),item.title,
     node('p',item.statement),...more,node('h3','What would change the finding?'),node('p',item.test),
     node('h3','Evidence and limits'),...item.citations.map(c=>source(docs[c.file],c)),
     act('All findings',()=>search()),act('All sources',citeAll),act('Print',()=>window.print()));
 }
 function row(id,dated=true){
   const i=items[id],button=act('',()=>read(id),'case-row');
   if(dated){const t=node('time',date(i.as_of));t.dateTime=i.as_of;button.append(t)}
   button.append(node('span',i.title));return button;
 }
 function search(){
   const input=node('input','');input.type='search';input.placeholder='Try “toll”, “law” or “Ruse”';
   input.setAttribute('aria-label','Find a case, topic, institution or publication');
   const holder=node('div',''),total=node('p','','fine');total.setAttribute('role','status');
   input.oninput=()=>{
     const words=input.value.toLowerCase().trim().split(/\s+/);
     const matches=t=>words.every(w=>t.toLowerCase().includes(w));
     const found=book.items.filter(i=>matches(JSON.stringify(i)+' '+i.citations.map(c=>docs[c.file].issuer).join(' ')));
     const links=[['Forecast evaluation · Consumer prices, HICP and inflation',performanceView],
       ['Sofia Brief · Black Sea shipping','sofia-brief.html'],['Commitment Monitor · Recovery payment','commitment-note.html'],
       ['Earlier research · Economy, defence and Black Sea','research.html']].filter(([title])=>matches(title));
     holder.replaceChildren(...links.map(([title,url])=>typeof url==='string'?anchor(title+' ↗',url):act(title,url)),...found.map(i=>row(i.id,false)));
     total.textContent=(found.length+links.length)+' results in the public reading copy.';
   };
   show('Research index','Find an assessment',input,total,holder);input.oninput();input.focus();
 }
 by('find').onclick=by('allCases').onclick=search;
 const menu=by('menu'),nav=by('mainnav');
 function toggle(x){menu.setAttribute('aria-expanded',String(x));nav.classList.toggle('open',x)}
 menu.onclick=()=>toggle(!nav.classList.contains('open'));nav.onclick=()=>toggle(false);
 document.addEventListener('keydown',e=>{
   if(e.key==='Escape'){toggle(false);if(dialog.open){e.preventDefault();dialog.close()}return}
   if(!dialog.open&&e.key==='/'&&!e.ctrlKey&&!e.metaKey&&!e.altKey&&!e.target.closest('input,textarea,select')){
     e.preventDefault();search();
   }
 });
 const slides=[
   ['What changed',' at the ','Danube',' crossing?',by('lead').textContent,'LAW'],
   ['Why a stop',' can mean ','less',' than it seems.','At Giurgiu, a local account recorded a journey without a document check. The same driver had paid a toll on the Bulgarian bank.','MOVE'],
   ['Where did',' the ','delay',' begin?','A queue alone reveals little about border policy. The timing of road works offers a stronger explanation for the January congestion.','WORKS']
 ];
 function slide(n){
   const [first,second,italic,last,lead,id]=slides[n];
   by('headline').replaceChildren(first,document.createElement('br'),second,node('em',italic),document.createElement('br'),last);
   by('part').textContent=by('fig').textContent='0'+(n+1);by('lead').textContent=lead;by('read').onclick=()=>read(id);
   document.querySelectorAll('[data-slide]').forEach(b=>b.setAttribute('aria-pressed',String(+b.dataset.slide===n)));
   by('relief').dispatchEvent(new CustomEvent('layer',{detail:n}));
 }
 by('headline').setAttribute('aria-live','polite');
 document.querySelectorAll('[data-slide]').forEach(b=>b.onclick=()=>{
   slide(+b.dataset.slide);if(innerWidth<=720)by('feature').scrollIntoView();
 });
 slide(0);
 const sets={sequence:['DATES','ACT','REPLAY','MOVE','LAW'],rivals:['CAPACITY','PAYMENT','WORKS','CHECKS'],delivery:['PLEDGE','ROAD','LAND','PILOT']};
 function choose(key){
   document.querySelectorAll('[data-filter]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.filter===key)));
   by('caseList').replaceChildren(...sets[key].map(id=>row(id)));
 }
 document.querySelectorAll('[data-filter]').forEach(b=>b.onclick=()=>choose(b.dataset.filter));choose('sequence');
 function performanceView(){
   show('Forecast evaluation · Retrospective','A test against two alternatives',
     node('p',score.question),node('p',score.method+' The rates use one added success and one added failure. The target month and the preceding month are excluded from training.'),
     node('h3','How to read the score'),node('p','Brier loss averages the squared difference between each probability and its binary outcome. Zero is perfect. The scores come from a historical reconstruction using revised levels. No estimate here was issued in advance.'),
     node('h3','Cross-check'),node('p',score.cross_check.matched+' of '+score.cross_check.compared+' changes matched the Bulgarian statistical release. In September 2025 the annual change calculated from the displayed index levels was 4.0%. The national figure was 4.1%. The exercise scores monthly changes only.'),
     node('h3','Five observations to inspect'),node('p',score.review_months.join(' · ')+'. Each was unusual relative to the preceding 36 monthly changes. These are retrospective flags, without measured advance warning.'),
     anchor('Eurostat series via FRED ↗',score.source),anchor('National Statistical Institute · figure 2 ↗',score.cross_check.source));
 }
 by('evidence').onclick=performanceView;
 for(const r of score.annual)by('years').add(new Option(String(r.year),String(r.year)));
 function chart(){
   const current=score.annual.find(r=>String(r.year)===by('years').value);
   const model=[['Same calendar month','model'],['All prior months','baseline'],['Last twelve months','recent']];
   const values=model.map(([,key])=>current?current[key]:score[key].mean_brier);
   by('viewScores').replaceChildren(...model.map(([name],i)=>{
     const v=values[i],line=node('div','','score'),label=node('span',name),meter=node('meter','',v===Math.min(...values)?'best':'');
     label.append(node('b',v.toFixed(6)));meter.min=0;meter.max=1;meter.value=v;meter.setAttribute('aria-label',name+' Brier score');
     line.append(label,meter);return line;
   }));
   by('observations').textContent=(current?current.events+' of 12':score.model.events+' of '+score.model.eligible)+' months met the threshold. Scores use revised data. No live forecasts are included.';
 }
 by('years').onchange=chart;chart();
})();
