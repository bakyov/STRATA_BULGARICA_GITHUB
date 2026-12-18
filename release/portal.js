'use strict';
const $ = s=>document.querySelector(s), main=$('main'), nav=$('nav'), modal=$('dialog');
let state={}, page='Dashboard', section=0, query='', offset=0, cycle=0;
const el=(tag,...children)=>{
  const e=document.createElement(tag);
  e.append(...children.flat().filter(c=>c!==undefined&&c!==null&&c!==false));
  return e;
};
const cls=(tag,name,...items)=>Object.assign(el(tag,...items),{className:name});
const box=(...items)=>cls('div','panel',...items);
const flex=(...items)=>cls('div','flex',...items);
const grid=(...items)=>cls('div','grid',...items);
const p=(...items)=>el('p',...items);
const small=(...items)=>el('small',...items);
const label=s=>s.replaceAll('_',' ').replace(/^./,x=>x.toUpperCase());
const kicker=s=>cls('div','kicker',s);
const h=(s,n=2)=>el('h'+n,s);
const link=(s,href)=>Object.assign(el('a',s),{href});
const fold=(s,...items)=>el('details',el('summary',s),...items);
const obj=(data)=>el('dl',...Object.entries(data).flatMap(([k,v])=>[
  el('dt',label(k)),el('dd',v==null||v===''?'—':typeof v==='object'?obj(v):String(v))]));
function notice(text,error=false){
  const n=$('#notice');
  n.className=error?'error':'';
  n.textContent=text;
  clearTimeout(notice.timer);
  notice.timer=setTimeout(()=>{n.textContent=''},8500);
}
function warn(e){notice(e.message||'An error occurred.',true)}
function button(text,action,style='light'){
  const b=cls('button',style,text);
  b.type='button';
  b.onclick=async()=>{
    b.disabled=true;
    try{await action()}catch(e){warn(e)}finally{b.disabled=false}
  };
  return b;
}
function dialogue(title,...content){
  const heading=h(title);
  heading.id='dialog-heading';
  modal.replaceChildren(button('Close',()=>modal.close()),heading,...content);
  if(!modal.open)modal.showModal();
  modal.scrollTop=0;
}
async function request(path,data){
  const response=await fetch('/api/'+path,data?{
    method:'POST',headers:{'Content-Type':'application/json','X-CSRF':state.csrf||''},
    body:JSON.stringify(data)
  }:{});
  const result=await response.json();
  if(!response.ok){
    if(response.status===401&&path!=='login')login();
    throw new Error(result.error||'Unable to complete the request.');
  }
  return result;
}
async function update(path,data={}){
  const result=await request(path,data);
  if(modal.open)modal.close();
  if(path==='logout'||path==='password'||path==='reset'||path==='forgot')login();
  else{
    state=await request('me');
    if(path==='login')page='Dashboard';
    await draw();
  }
  if(result.token)dialogue('One-use code',p(result.message),el('code',result.token));
  else if(result.message)notice(result.message);
}
function form(title,fields,submit,handler,values={},hint=''){
  const f=el('form');
  if(title)f.append(h(title,title==='Sign in'?1:2));
  if(hint)f.append(p(hint));
  for(const [key,type] of Object.entries(fields)){
    const optional=key.startsWith('optional_');
    const name=label(key.replace(/^optional_/,''))+(optional?' (optional)':'');
    const select=Array.isArray(type);
    const input=el(select?'select':type==='textarea'?'textarea':'input');
    input.name=key;
    if(select)type.forEach(x=>input.append(new Option(x||'—',x)));
    else if(type!=='textarea'){
      input.type=type;
      if(type==='password')input.autocomplete=key==='current'||title==='Sign in'?'current-password':'new-password';
    }
    input.required=!optional;
    if(values[key]!=null)input.value=values[key];
    f.append(el('label',name,input));
  }
  const b=el('button',submit);
  f.append(b);
  f.onsubmit=async ev=>{
    ev.preventDefault();b.disabled=true;
    try{
      const data=Object.fromEntries(new FormData(f));
      if(typeof handler==='string')await update(handler,data);
      else await handler(data);
    }catch(e){warn(e)}finally{b.disabled=false}
  };
  return f;
}
function login(){
  ++cycle;state={};nav.replaceChildren();$('#identity').replaceChildren();modal.close();
  main.replaceChildren(kicker('Private workspace'),
    form('Sign in',{email:'email',password:'password'},'Sign in','login',{},
      'Use the account issued by your administrator.'),
    fold('Forgotten password',form('',{email:'email'},'Request a reset','forgot',{},
      'An administrator will verify your identity before providing a code.')),
    fold('Set a password with a code',form('',{token:'text',password:'password'},'Set password','reset',{},
      'Use your one-use code and a password of 14–256 characters.')),
    link('Return to the public site','/'));
}
function table(rows){
  if(!rows.length)return p('No entries recorded.');
  const keys=Object.keys(rows[0]);
  const t=el('table',el('thead',el('tr',...keys.map(k=>el('th',label(k))))),
    el('tbody',...rows.map(r=>el('tr',...keys.map(k=>el('td',String(r[k]??'—')))))));
  return Object.assign(cls('div','table',t),{tabIndex:0});
}
function exportData(rows,name){
  const url=URL.createObjectURL(new Blob([JSON.stringify(rows,null,2)],{type:'application/json'}));
  const a=link('Download',url);
  a.download=name+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);
}
const saved=(category,id)=>state.bookmarks.some(x=>x.category===category&&x.item===String(id));
function mark(category,id){
  const chosen=saved(category,id);
  const text=category==='Watchlist'?(chosen?'Stop watching':'Watch'):
    category==='Saved'?(chosen?'Remove from saved':'Save'):(chosen?'Remove from my briefings':'Add to my briefings');
  return button(text,()=>update('bookmark',{category,item:String(id)}));
}
const read=id=>request('record?id='+encodeURIComponent(id));
async function show(id){
  const r=await read(id);
  const url=/^https:\/\//i.test(r.url)?link('Open original source',r.url):null;
  if(url){url.target='_blank';url.rel='noopener noreferrer'}
  dialogue(r.title,kicker(r.kind+' · '+r.id+' · v'+r.version),p(r.summary),
    flex(mark('Saved',r.id),mark('Watchlist',r.id),url,button('Export record',()=>exportData(r,'record'))),
    obj({status:r.status,confidence:r.confidence,origin:r.origin,created:r.created,
      last_checked:r.last_checked,last_evidence_received:r.last_evidence,last_assessment_change:r.last_change,
      next_scheduled_review:r.next_review}),obj(r.details),
    h('Linked records',3),r.links.length?flex(...r.links.map(x=>button(x,()=>show(x)))):p('No accessible links.'),
    h('Review history',3),table(r.history),h('Cited in',3),table(r.editions));
}
function item(r){
  return el('article',kicker(r.kind+'  /  '+r.status+'  /  '+r.id),h(r.title,3),p(r.summary),
    small('Confidence · '+r.confidence+'   /   Last checked · '+(r.last_checked||'Unverified')),
    flex(button('Open evidence and history',()=>show(r.id),''),mark('Saved',r.id),mark('Watchlist',r.id)));
}
function openTool(n,q='',start=0){
  section=Number(n);query=q;offset=start;
  return go('Instruments');
}
const jump=n=>button(state.catalogue[n],()=>openTool(n));
function riskMatrix(rows){
  const area=box(kicker('Likelihood and impact · current selection'));
  const cohorts=new Map();
  for(const row of rows){
    const group=row.status.startsWith('Historical')?'Historical scale · likelihood out of 7 and impact out of 5':'Current qualitative judgements';
    if(!cohorts.has(group))cohorts.set(group,[]);
    cohorts.get(group).push(row);
  }
  for(const [name,items] of cohorts){
    area.append(h(name,3));
    const axis=k=>[...new Set(items.map(r=>r.details[k]||'Unassessed'))].sort((a,b)=>a.localeCompare(b,'en-GB',{numeric:true}));
    const impacts=axis('Impact'),likelihoods=axis('Likelihood');
    const chart=cls('table','matrix');
    const top=el('tr',el('th','Likelihood ↓ / Impact →'),...impacts.map(x=>el('th',x)));
    chart.append(el('thead',top));
    const body=el('tbody');
    for(const level of likelihoods){
      const row=el('tr',el('th',level));
      for(const effect of impacts){
        const group=items.filter(o=>(o.details.Likelihood||'Unassessed')===level&&(o.details.Impact||'Unassessed')===effect);
        const cell=el('td');
        if(!group.length)cell.append('—');
        else{
          const trigger=button(String(group.length),()=>dialogue(level+' · '+effect,...group.map(item)));
          trigger.setAttribute('aria-label',level+' likelihood, '+effect+' impact, '+group.length+' records');
          cell.append(trigger);
        }
        row.append(cell);
      }
      body.append(row);
    }
    chart.append(body);
    area.append(cls('div','matrix-scroll',chart));
  }
  area.append(small('Select a count to inspect the records. Axes show observed categories. Unassessed means evidence is insufficient. The historical categories are separate from current judgements.'));
  return area;
}
async function instrument(ticket){
  const n=section;
  if(!n){main.append(grid(...Object.keys(state.catalogue).map(jump)));return}
  const t=await request('tool?'+new URLSearchParams({n,q:query,offset}));
  if(ticket!==cycle)return;
  main.replaceChildren(button('All instruments',()=>openTool(0)),h(t.title,1),p(t.method),
    fold('Method and limitations',obj({indicators:t.indicators,limitations:t.limitations}),
      h('Related instruments',3),flex(...t.related.map(jump))));
  const search=form('',{optional_search:'search'},'Search register',d=>openTool(n,d.optional_search),
                    {optional_search:query},'Search across the register, including source names, dates and identifiers.');
  main.append(search);
  const bars=box(kicker('Record distribution'));
  const max=Math.max(1,...Object.values(t.chart));
  for(const [key,value] of Object.entries(t.chart)){
    bars.append(el('label',key+' · '+value,Object.assign(el('meter'),{max,value})));
  }
  if(Object.keys(t.chart).length){
    bars.append(small([7,8,10,13].includes(n)?'Counts on this page.':'Counts across matching records.'));
    main.append(bars);
  }
  const out=el('section');
  const filter=form('',Object.fromEntries(['kind','status','confidence'].map(k=>[k,['All',...new Set(t.rows.map(r=>r[k]))]])),
                    'Apply page filters',refresh);
  function refresh(values){
    const records=t.rows.filter(r=>Object.entries(values).every(([k,v])=>v==='All'||r[k]===v));
    out.replaceChildren(flex(small(records.length+' displayed · '+t.total+' matching the search'),
      button('Export displayed records',()=>exportData({...t,rows:records},'instrument-'+n))),
      ...(n===7&&records.length?[riskMatrix(records)]:[]),...records.map(item));
  }
  if(t.rows.length)main.append(fold('Filter this page by type, status or confidence',filter));
  refresh({});
  main.append(out,flex(offset>0&&button('Previous',()=>openTool(n,query,offset-100)),
                       offset+100<t.total&&button('Next',()=>openTool(n,query,offset+100))));
}
function publication(row){
  const {id,stage,folder}=row;
  const circulation=row.audience?'Restricted to '+row.audience:'Common reading room';
  const actions=flex();
  if(folder)['pdf','html'].forEach(ext=>actions.append(link('Download '+ext.toUpperCase(),'/api/file?id='+id+'&ext='+ext)));
  actions.append(mark('My briefings',id));
  if(state.staff){
    actions.append(button('Open or revise',async()=>{
      const data=await request('edition?id='+id);
      data.evidence=JSON.parse(data.evidence).map(r=>r.id).join(' ');
      main.replaceChildren(button('Return to library',()=>go('Publications')),draft(data),fold('File integrity',table(data.files)));
      window.scrollTo(0,0);
    }));
    const apply=(text,path)=>button(text,()=>{
      if(confirm(text+' — '+row.title+' · '+circulation+'?'))return update(path,{id:String(id),audience:row.audience,consent:'Release to subscribers'});
    });
    if(!folder&&stage==='Draft')actions.append(apply('Render files','render'));
    if(state.user.role!=='Analyst'){
      if(folder&&stage==='Draft')actions.append(apply('Approve checked files','approve'));
      if(stage==='Approved'&&state.owner)actions.append(apply(state.demo?'Release to demo users':'Sign as Georgi Bakyov, PhD and release to subscribers','publish'));
      if(stage!=='Archived')actions.append(apply('Archive','archive'));
    }
  }
  return el('article',kicker(row.product+' / '+stage+' / v'+row.version),h(row.title,3),p(row.period),small(circulation),actions);
}
function draft(data={}){
  const f=form(data.id?'New revision':'Create an edition',
    {product:state.products,optional_institution:data.id?[data.audience]:['',...state.institutions],title:'text',period:'text',evidence:'text',optional_body:'textarea'},
    'Save a new draft',d=>update('draft',{id:String(data.id||''),product:d.product,title:d.title,
      period:d.period,evidence:d.evidence,body:d.optional_body,audience:d.optional_institution}),{...data,optional_institution:data.audience||'',optional_body:data.body},
    'Leave institution blank for the common reading room or select one existing institution for restricted circulation. Revisions retain their original audience. Separate evidence IDs with spaces. Leave the body blank to generate a draft. Use # at the start of a heading and [E1], [E2] for references. Each save creates a new version.');
  f.elements.optional_body.rows=12;
  return f;
}
function library(){
  const output=el('section');
  function select(text=''){
    const selected=state.publications.filter(r=>(page!=='My briefings'||saved('My briefings',r.id))&&
      (r.title+' '+r.period+' '+r.stage+' '+r.product).toLowerCase().includes(text.toLowerCase()));
    output.replaceChildren(...selected.map(publication));
    if(!selected.length)output.append(p('There are no matching editions available.'));
  }
  select();
  main.append(form('',{optional_search:'search'},'Search editions',d=>select(d.optional_search)),output);
  if(page==='Publications')main.append(h('Public extracts'),
    flex(link('Sofia Brief','/sofia-brief.html'),link('Commitment Monitor','/commitment-note.html')));
  if(state.staff&&page!=='My briefings'){
    main.append(fold('Create a publication',draft()));
    if(state.samples.length)main.append(h('Private review copies'),p('Unsigned files for internal review only.'),
      ...state.samples.map(name=>p(link(name,'/api/sample?name='+encodeURIComponent(name)))));
  }
}
function administration(){
  const options=state.users?.map(u=>u.email)||[];
  const enabled=state.plans?.filter(x=>x.enabled).map(x=>x.name)||[];
  switch(page){
    case 'People':
      main.append(table(state.users));
      const fields=state.roles?{role:state.roles,optional_institution:'text'}:{};
      const make=path=>d=>update(path,{...d,institution:d.optional_institution||''});
      main.append(form('Invite a user',{email:'email',...fields},'Generate code',make('invite'),{},
        state.roles?'Institutional roles require the exact institution name. This name controls shared access.':'Add a subscriber to your institution.'),
        fold('Suspend or restore a user',form('',{email:options},'Toggle access',d=>{
          if(confirm('Change access for '+d.email+'?'))return update('toggle',d);
        })));
      if(state.roles)main.append(
        fold('Change role or institution',form('',{email:options,...fields},'Save role',make('role'))),
        fold('Issue a password reset',form('',{email:options},'Generate code','code',{},'Verify the individual before issuing a code.')));
      break;
    case 'Subscriptions':
      main.append(table(state.terms),form('Grant, renew or restrict access',{email:options,plan:enabled,starts:'date',
        ends:'date',state:['Active','Suspended','Terminated']},'Save access','subscription',{},
        'An institutional change applies to the whole institution. Both dates are inclusive.'),
        fold('Access plans',table(state.plans),form('',{name:'text',state:['Enabled','Retired']},'Save plan','plan')));
      break;
    case 'Accounts':
      main.append(p('Manual ledger only. No charges or invoices are issued. Values in the ledger are euro cents.'),
        table(state.payments),button('Export for invoicing',()=>exportData(state.payments.filter(x=>x.state==='Manually confirmed'),'bank-confirmations')),
        form('Record an entry',{email:options,channel:['Test provider','Bank transfer'],reference:'text',euros:'text',billing:'textarea'},'Record','payment'),
        fold('Confirm a bank transfer',form('',{reference:'text'},'Confirm receipt',d=>{
          if(confirm('Have you verified receipt against the bank statement?'))return update('confirm',d);
        })));break;
    case 'Enquiries':
      main.append(table(state.leads),form('Update an enquiry',{id:'number',stage:['In review','Contacted','Approved','Closed']},'Record stage','stage'));break;
    case 'Operations':
      main.append(grid(...Object.entries(state.operations).map(([k,v])=>box(small(label(k)),el('b',String(v))))));
      if(state.audit)main.append(!state.demo?button('Process pending intake',()=>update('sync')):small('Private intake is disabled for demonstrations.'),h('Model usage'),obj(state.budget),
        fold('Change the spending ceiling',form('',{plan:['Economy','Standard','Professional','Extended']},'Save ceiling','budget')),
        h('Database snapshots'),p('Files remain on the host. Include edition files in separate backups.'),
        button('Create verified snapshot',()=>update('backup')),...state.backups.map(x=>p(x)),
        h('Recent activity'),table(state.audit));
      break;
    case 'Research desk':
      main.append(p('Open a form below. Use the register to find the identifiers of related records.'),
        ...state.forms.map(x=>fold(x.label,form('',x.fields,x.label,d=>update('analysis',{...d,action:x.action}),x.defaults,x.hint))));
      break;
  }
}
async function draw(){
  const ticket=++cycle;
  const u=state.user;
  if(!u)return login();
  if(!state.active)page='Settings';
  document.title=page+' | STRATA BULGARICA';
  $('#identity').replaceChildren(state.demo?'DEMONSTRATION · '+u.role:u.role,button('Sign out',()=>update('logout')));
  nav.replaceChildren();
  const group=(name,...pages)=>{
    nav.append(kicker(name),...pages.map(s=>button(s,()=>{section=0;return go(s)},page===s?'current':'')));
  };
  if(state.active){
    group('Reading room','Dashboard',...(state.institution?['Institution']:[]),'Search','Instruments','Publications','My briefings','Saved','Watchlist');
    if(state.staff)group('Editorial','Research desk','Operations');
    if(state.users)group('Administration','People',...(state.roles?['Subscriptions','Accounts','Enquiries']:[]));
  }
  group('My account','Settings');
  main.replaceChildren(kicker(u.institution||'STRATA BULGARICA'),h(page,1));
  window.scrollTo(0,0);
  if(page==='Settings'){
    main.append(obj(u),h('Subscription'),Object.keys(state.term).length?obj(state.term):
      p(state.staff?'Staff access':'No active subscription. Contact your administrator.'),
      state.active&&form('Notifications',{alerts:['Dashboard only','Watchlist on dashboard','Off']},'Save preferences','preference',{alerts:u.alerts}),
      form('Change password',{current:'password',password:'password'},'Change and sign out','password',{},
       'Enter your current password followed by a new password of 14–256 characters.'));
    return;
  }
  if(page==='Dashboard'){
    main.append(p('Follow Bulgarian decisions, examine the evidence and track the commitments that matter to your institution.'),
      grid(...[5,7,8,10,14,17].map(jump)));
    if(u.alerts==='Watchlist on dashboard'){
      main.append(h('Your watchlist'),...state.bookmarks.filter(r=>r.category==='Watchlist').map(r=>button(r.title,()=>show(r.item))));
    }
    if(u.alerts!=='Off'){
      const alerts=state.publications.filter(x=>x.product==='Strategic Alert'&&x.stage==='Published');
      if(alerts.length)main.append(h('Strategic alerts'),...alerts.slice(0,3).map(publication));
    }
    const result=await request('tool?n=1');
    if(ticket===cycle)main.append(h('Latest assessments'),...result.rows.slice(0,4).map(item),
      h('Download centre'),button('Browse publications',()=>go('Publications')));
  }else if(page==='Institution'){
    main.append(obj(state.institution),h('Shared reading room'),
      p('Your institution shares access to released publications. Watchlists and saved assessments remain individual.'),
      button('Browse publications',()=>go('Publications')),h('Commitments to review'));
    const result=await request('tool?n=5');
    if(ticket===cycle)main.append(...result.rows.filter(r=>r.next_review).sort((a,b)=>a.next_review.localeCompare(b.next_review)).slice(0,5).map(r=>box(kicker(r.next_review),h(r.title,3),button('Open dossier',()=>show(r.id)))));
  }else if(page==='Search')search();
  else if(page==='Instruments')await instrument(ticket);
  else if(['Publications','My briefings'].includes(page))library();
  else if(['Saved','Watchlist'].includes(page)){
    const records=state.bookmarks.filter(x=>x.category===page);
    if(!records.length)main.append(p('Save or watch a record from any instrument to add it here.'));
    for(const entry of records)main.append(box(h(entry.title,3),flex(button('Open record',()=>show(entry.item)),mark(page,entry.item))));
  }else administration();
}
function search(){
  const output=el('section');
  async function find(fields,start=0){
    const params=new URLSearchParams({q:fields.search,offset:start,kind:fields.optional_kind,confidence:fields.optional_confidence});
    const result=await request('search?'+params);
    const words=fields.search.toLowerCase().trim().split(/\s+/);
    const books=state.publications.filter(r=>words.every(w=>(r.title+' '+r.period+' '+r.product).toLowerCase().includes(w)));
    output.replaceChildren(h('Records'),result.rows.length?small('From result '+(start+1)):p('No matching records.'),
      ...result.rows.map(item),flex(start>0&&button('Previous',()=>find(fields,start-50)),result.more&&button('Next',()=>find(fields,start+50))));
    if(!start&&books.length)output.append(h('Publications matching the text'),...books.map(publication));
  }
  main.append(form('',{search:'search',optional_kind:['',...state.kinds],optional_confidence:['','High','Moderate','Low','Insufficient evidence']},
    'Search all records',d=>find(d),{},'Search across instruments and publication titles. Type and confidence filters apply to records.'),output);
}
function go(name){page=name;return draw()}
request('me').then(data=>{state=data;return draw()}).catch(e=>{login();if(e.message!=='Please sign in.')warn(e)});

