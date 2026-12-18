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
const menu=$('#workspace-menu');
function toggleMenu(open){
  if(menu)menu.setAttribute('aria-expanded',String(open));
}
if(menu){
  menu.onclick=()=>toggleMenu(menu.getAttribute('aria-expanded')!=='true');
  document.addEventListener('keydown',e=>{
    if(modal.open||!state.active||e.defaultPrevented)return;
    if(e.key==='Escape'&&menu.getAttribute('aria-expanded')==='true'){
      toggleMenu(false);
      menu.focus();
    }else if(e.code==='Slash'&&e.altKey&&!e.ctrlKey&&!e.metaKey&&!e.shiftKey&&
        !e.target.closest('input,textarea,select,form,[contenteditable]')){
      e.preventDefault();
      const input=main.querySelector('input[type=search]');
      if(input)input.focus();
      else go('Search').then(()=>main.querySelector('input[type=search]')?.focus()).catch(warn);
    }
  });
}
function navigationButton(name){
  const control=button(name,()=>{section=0;return go(name)},page===name?'current':'');
  if(page===name)control.setAttribute('aria-current','page');
  if(name==='Search'){
    control.setAttribute('aria-label',name);
    control.setAttribute('aria-keyshortcuts','Alt+/');
    control.title='Search (Alt+/)';
  }
  const icon=$('#nav-'+name.toLowerCase().replaceAll(' ','-'));
  if(icon)control.prepend(icon.content.cloneNode(true));
  return control;
}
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
  modal.replaceChildren(button('Close',()=>modal.close()),heading,...content.filter(Boolean));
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
    if(path==='draft')page='Publications';
    if(path==='challenge')page='Assessment desk';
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
      if(type==='email')input.autocomplete=title==='Sign in'?'username':'email';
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
  document.title='Sign in | STRATA BULGARICA';
  toggleMenu(false);
  main.replaceChildren(kicker('Institutional access'),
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
async function openTrace(id){
  const t=await request('trace?id='+encodeURIComponent(id));
  const top=cls('section','introtile',kicker(t.kind+'  /  '+t.id+'  /  v'+t.version),p(t.summary),
    small('Confidence · '+t.confidence+'   /   Last checked · '+(t.checked||'Unknown')));
  const body=el('section',top,flex(button('Open record',()=>show(id)),button('Export trace',()=>exportData(t,'source-trace'))));
  if(t.warnings.length)body.append(cls('p','caution',t.warnings.join('  ·  ')));
  if(t.evidence.length){
    body.append(h('Source dependence'),p(t.evidence.length+' citations in '+t.groups+' source groups. Removing the largest group leaves '+t.remaining+' citations.'),
      small('Shared documents, matching extracts and normalised links are grouped. A separate group does not prove independence. A link does not imply agreement.'));
    for(const x of t.evidence){
      const a=/^https:\/\//.test(x.url)?link('Original ↗',x.url):null;
      if(a){a.target='_blank';a.rel='noopener noreferrer'}
      body.append(cls('section','sourceentry',kicker('Group '+x.group+'  /  '+x.relation+'  /  '+x.status),h(x.title,3),
        small([x.origin,x.tier,x.locator||'Locator missing'].filter(Boolean).join(' · ')),
        flex(button(x.id+' · v'+x.version,()=>show(x.id)),a)));
    }
  }
  if(t.edges.length)body.append(fold('Directed references · up to three links',table(t.edges)));
  if(state.staff){
    if(t.impacts?.length)body.append(fold('New evidence and decisions · latest 100',table(t.impacts)));
    const r=t.review;
    body.append(h('Editorial challenge'),kicker(t.decision));
    if(r)body.append(obj({alternative:r.alternative,contrary_evidence:r.contrary,decision:r.verdict,rationale:r.rationale,
      reversal_test:r.trigger,review_due:r.due}),fold('Review history',table(t.trail)));
    if(state.user.role!=='Analyst'&&!['Archive','Document','Source','Proposal','Review','Publication'].includes(t.kind)){
      const message=el('output');
      const f=form('Record a reasoned decision',{alternative:'textarea',contrary:'textarea',optional_counter_id:'text',trigger:'textarea',rationale:'textarea',
        verdict:['','Retain','Qualify','Withhold'],due:'date'},'Save editorial decision',async data=>{
        try{await update('challenge',{...data,target:id,basis:t.basis,previous:String(r?.n||0)})}
        catch(e){message.textContent=e.message}
      },{optional_counter_id:r?.counter_id||''},
      'State the strongest alternative and the evidence against your own view. If none was found, record the scope and limits of the search. For Qualify, write the exact qualification in Rationale. This review remains internal.');
      const names=['Strongest alternative','Contrary evidence and search limits','Counterpoint evidence ID (optional)','What observation would reverse the judgement?','Rationale or required qualification','Decision','Next review'];
      if(f.querySelectorAll)f.querySelectorAll('label').forEach((l,i)=>l.firstChild.textContent=names[i]);
      f.append(message);body.append(fold('New editorial decision',f));
    }
  }
  dialogue(t.title,body);
}
async function assessmentDesk(ticket){
  main.append(p('Checking the evidence register…'));
  const d=await request('intelligence');
  if(ticket!==cycle)return;
  const summary=cls('div','overview',kicker('Internal review  /  '+d.as_of+'  /  Sofia'),
    cls('div','counters',...[[d.items.length,'Analytical files'],[d.evidence,'Evidence entries'],[d.archive,'Archive records'],[d.pending,'Pending proposals']].map(([n,s])=>el('div',el('b',n.toLocaleString('en-GB')),el('span',s)))));
  main.replaceChildren(kicker('Editorial team'),h('Assessment desk',1),summary);
  if(d.impact.length)main.append(h('Editions requiring attention'),...d.impact.map(x=>fold(x.stage+' · '+x.title,...x.issues.map(p0=>p(p0)),button('Review edition',()=>go('Publications')))));
  const area=el('section');
  function filter(status='All',q=''){
    const rows=d.items.filter(x=>(status==='All'||x.decision===status||status==='Source gaps'&&(!x.supporting||x.warnings.length))&&
      (x.kind+' '+x.id+' '+x.title).toLowerCase().includes(q.trim().toLowerCase()));
    area.replaceChildren(kicker(rows.length+' files · changed and overdue reviews first'));
    for(const x of rows)area.append(cls('section','intelrow',
      el('div',kicker(x.kind+'  /  '+x.id),h(x.title,3),small(x.citations+' citations · '+x.groups+' groups'+(x.due?' · Due '+x.due:'')),
       x.warnings.length?cls('p','caution',x.warnings.join(' · ')):null),
      el('div',kicker(x.decision),button('Inspect basis',()=>openTrace(x.id),''))));
  }
  const filters=form('',{status:['All','Source gaps',...Object.keys(d.counts)],optional_search:'search'},'Filter files',x=>filter(x.status,x.optional_search));
  filters.className='intelsearch';
  main.append(flex(button('Export review queue',()=>exportData(d,'internal-review')),button('Register or assess material',()=>go('Research desk'))),filters,area);
  filter();
}

async function show(id){
  const r=await read(id);
  const url=/^https:\/\//i.test(r.url)?link('Open original source',r.url):null;
  if(url){url.target='_blank';url.rel='noopener noreferrer'}
  dialogue(r.title,kicker(r.kind+' · '+r.id+' · v'+r.version),p(r.summary),
    flex(button('Trace evidence',()=>openTrace(r.id),''),mark('Saved',r.id),mark('Watchlist',r.id),url,button('Export record',()=>exportData(r,'record'))),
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
function jump(n){
  const control=button(state.catalogue[n],()=>openTool(n));
  control.setAttribute('aria-label',state.catalogue[n]);
  return control;
}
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
  if(!n){
    const sections=[
      ['Position and influence',[1,2,3,12,18]],
      ['Commitments and delivery',[5,6,17,20]],
      ['Dependencies and risks',[4,7,8,19]],
      ['Evidence and comparison',[13,14,15,16]],
      ['Scenarios and accountability',[9,10,11]]
    ];
    for(const [title,ids] of sections)main.append(h(title),grid(...ids.map(jump)));
    return;
  }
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
    actions.append(button('Check sources',async()=>{
      const result=await request('preflight?id='+id);
      dialogue('Release checks',h(row.title,3),result.issues.length?result.issues.map(x=>cls('p','caution',x)):
        p('No automated block detected. Verify the argument and both files before release.'),
        ...result.pins.map(x=>button(x.target,()=>openTrace(x.target))),fold('Recorded source versions',table(result.pins)));
    }));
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
  if(page==='Publications'&&state.staff)main.append(fold('Earlier public edition',link('Research archive','/research.html')));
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
function deadline(r){
  return r.deadline+(r.stage==='Delivered'||r.stage==='Declined'?'':r.deadline<state.today?' · Overdue':r.deadline===state.today?' · Due today':'');
}
function commissionCard(r){
  const card=el('article',kicker('Request '+r.id+'  /  '+r.stage+'  /  '+deadline(r)),h(r.question,3),p(r.institution));
  card.append(fold('History · UTC',...r.history.map(e=>p(small(e.created+' · '+e.stage),el('br'),e.note))));
  const issue=state.publications.find(x=>x.id===r.edition);
  if(issue)card.append(h(issue.title,3),flex(...['pdf','html'].map(ext=>link('Download '+ext.toUpperCase(),'/api/file?id='+issue.id+'&ext='+ext))));
  if(state.staff){
    const actions=flex();
    if(['Accepted','In review'].includes(r.stage)){
      actions.append(button('Prepare restricted edition',()=>{
        const f=draft({audience:r.institution,product:'Sofia Brief',period:state.today});
        f.elements.optional_institution.replaceChildren(new Option(r.institution,r.institution));
        main.replaceChildren(button('Back to requests',()=>go('Requests')),h('Request '+r.id,1),p(r.question),p('Restricted to '+r.institution),f);
        window.scrollTo(0,0);
      }));
    }
    for(const stage of r.moves)actions.append(button(({Accepted:'Accept',Declined:'Decline','In review':'Move to review',Delivered:'Deliver edition'})[stage],()=>{
      const fields={note:'textarea'};
      if(stage==='Delivered'){
        const editions=state.publications.filter(x=>x.audience===r.institution&&x.stage==='Published'&&x.folder);
        if(!editions.length)return dialogue('Awaiting publication',p('Release a restricted edition for '+r.institution+' first.'));
        fields.edition=['',...editions.map(e=>e.id+' · '+e.title+' · v'+e.version)];
      }
      dialogue('Request '+r.id+' · '+stage,p(r.question),form('',fields,'Confirm',d=>update('commission-stage',{
        id:String(r.id),revision:String(r.revision),stage,note:d.note,edition:(d.edition||'').split(' · ')[0]
      }),{},'Visible to everyone in '+r.institution+'. Use a short service update, up to 600 characters.'));
    }));
    card.append(actions);
  }
  return card;
}
function serviceDesk(){
  const output=el('section');
  if(!state.staff){
    const f=form('New request',{question:'textarea',deadline:'date'},'Submit request','commission',{},
      'Use unclassified information only. Your institution and the editorial team can read this request. The requested date is in UTC and requires editorial acceptance.');
    f.elements.deadline.min=state.today;f.elements.question.maxLength=1200;
    main.append(f);
  }
  const select=(status='Open',words='')=>{
    const rows=state.commissions.filter(r=>(status==='All'||(status==='Open'?!['Delivered','Declined'].includes(r.stage):r.stage===status))&&
      (r.id+' '+r.question+' '+r.institution).toLowerCase().includes(words.toLowerCase()));
    output.replaceChildren(h(status+' · '+rows.length),...rows.map(commissionCard));
    if(!rows.length)output.append(p('No requests in this view.'));
  };
  main.append(form('',{status:['All','Open','Received','Accepted','In review','Delivered','Declined'],optional_search:'search'},'Filter requests',d=>select(d.status,d.optional_search)),output);
  select('All');
}
function revisionCards(){
  if(!state.changes.length)return;
  main.append(h('Watchlist updates · '+state.changes.length));
  for(const r of state.changes.slice(0,page==='Dashboard'?3:state.changes.length)){
    main.append(box(kicker(r.id+' · v'+r.version),h(r.title,3),
      r.delta.length?table(r.delta):p(r.baseline?'A new revision is available. Open the history to inspect the full record.':'Review this version to establish a starting point.'),
      flex(button('Compare history',()=>show(r.id)),button('Mark as read',()=>update('acknowledge',{item:r.id,version:String(r.version)})))));
  }
  if(page==='Dashboard'&&state.changes.length>3)main.append(button('View all changes',()=>go('Watchlist')));
}
function overview(){
  const queue=(state.commissions||[]).filter(r=>!['Delivered','Declined'].includes(r.stage));
  const live=state.publications.filter(r=>r.stage==='Published');
  const due=queue.filter(r=>r.deadline<=state.today);
  const metrics=cls('section','overview',kicker((state.staff?'Editorial overview':'Reading room')+' · '+state.today+' UTC'));
  function stat(n,title,to){
    const b=button('',()=>go(to),'stat');
    b.replaceChildren(el('b',n.toLocaleString('en-GB')),el('span',title));
    return b;
  }
  metrics.append(flex(state.commissions&&stat(queue.length,'Open requests','Requests'),
    state.staff?stat(state.publications.filter(x=>x.stage==='Approved').length,'Awaiting release','Publications'):stat(live.length,'Released editions','Publications'),
    stat(state.bookmarks.filter(x=>x.category==='Watchlist').length,'Watched records','Watchlist'),
    button('Refresh',async()=>{state=await request('me');await draw()})));
  main.append(metrics);
  if(state.user.alerts!=='Off')revisionCards();
  if(queue.length)main.append(h(due.length?'Due or overdue · '+due.length:'Next deadline'),
    ...queue.slice(0,3).map(r=>box(kicker(deadline(r)+' · '+r.stage),h(r.question,3),small(r.institution),flex(button('View requests',()=>go('Requests'))))));
  if(state.staff){
    main.append(flex(button('Review evidence and exposure',()=>go('Assessment desk'),''),button('Research desk',()=>go('Research desk'))));
    const pending=state.publications.filter(x=>['Approved','Draft'].includes(x.stage)).sort((a,b)=>a.stage.localeCompare(b.stage));
    if(pending.length)main.append(h('Editorial queue'),...pending.slice(0,3).map(publication));
    if(state.leads){
      const n=state.leads.filter(x=>x.stage==='New').length;
      if(n)main.append(button(n+' new access enquiries',()=>go('Enquiries')));
    }
  }else if(live.length){
    const featured=live.find(x=>x.audience)||live[0];
    main.append(h(featured.audience?'For your institution':'Latest edition'),publication(featured));
  }
  if(state.attention.length&&(state.staff||state.user.alerts!=='Off'))main.append(h(state.staff?'Reviews due':'Watchlist reviews due'),
    p('Review dates indicate work due. They do not confirm a change in the assessment.'),
    ...state.attention.map(r=>cls('div','reviewline',small(r.due+' · '+r.kind),button(r.title||r.id,()=>show(r.id)))));
}

async function draw(){
  const ticket=++cycle;
  const u=state.user;
  if(!u)return login();
  if(!state.active)page='Settings';
  document.title=page+' | STRATA BULGARICA';
  $('#identity').replaceChildren(state.demo?'DEMONSTRATION · '+u.role:u.role,button('Sign out',()=>update('logout')));
  nav.replaceChildren();
  toggleMenu(false);
  const route=navigationButton;
  const group=(name,...pages)=>{
    const shelf=fold(name,...pages.map(route));
    shelf.open=pages.includes(page);
    nav.append(shelf);
  };
  if(state.active){
    nav.append(route('Dashboard'),route('Search'));
    if(state.commissions)nav.append(route('Requests'));
    nav.append(route('Publications'),route('Watchlist'),route('Instruments'));
    group('My workspace','My briefings','Saved',...(state.institution?['Institution']:[]),'Settings');
    if(state.staff){nav.append(route('Evidence lab'),route('Assessment desk'));group('Editorial team','Research desk','Operations')}
    if(state.users)group('Administration','People',...(state.roles?['Subscriptions','Accounts','Enquiries']:[]));
  }else nav.append(route('Settings'));
  nav.className=state.active?'active':'';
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
  if(page==='Evidence lab'&&state.staff){await evidenceLab(ticket);return}
  if(page==='Assessment desk'&&state.staff){await assessmentDesk(ticket);return}
  if(page==='Requests'&&state.commissions){serviceDesk();return}
  if(page==='Dashboard'){
    overview();
    main.append(flex(button('Find an assessment',()=>go('Search')),button('Browse instruments',()=>openTool(0))));
    if(u.alerts==='Watchlist on dashboard'&&state.bookmarks.some(r=>r.category==='Watchlist')){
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
    if(page==='Watchlist')revisionCards();
    const records=state.bookmarks.filter(x=>x.category===page);
    if(state.staff&&page==='Saved'&&records.length)main.append(button('Prepare edition from saved records',()=>{
      main.replaceChildren(button('Back to saved records',()=>go('Saved')),h('Evidence selection',1),
        p('Check the record IDs below. Only released evidence can be cited.'),draft({evidence:records.slice(0,40).map(x=>x.item).join(' '),period:state.today}));
      if(records.length>40)notice('Only the first 40 saved records were selected.');
    }));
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
async function evidenceLab(ticket,offset=0){
  const desk=await request('lab?offset='+offset);
  if(ticket!==cycle)return;
  const count=desk.counts;
  const load=()=>go('Evidence lab');
  const more=el('section');
  const upload=form('Import a document',{title:'text',issuer:'text',url:'url',date:'date',scope:'textarea',optional_topics:'text'},
    'Extract and check passages',async data=>{
      const file=choose.files[0];
      if(!file||file.size>16777216)throw Error('Choose a file up to 16 MiB.');
      const bytes=new Uint8Array(await file.arrayBuffer());let raw='';
      for(let i=0;i<bytes.length;i+=16384)raw+=String.fromCharCode(...bytes.subarray(i,i+16384));
      const result=await request('lab',{...data,action:'upload',filename:file.name,content:btoa(raw)});
      await load();await source(result.id);notice(result.message);
    },{},'Use an HTTPS reference and English metadata. Describe the available scope and any omissions. Separate topics with commas. The original stays in the private database.');
  const choose=el('input');choose.type='file';choose.required=true;choose.accept='.txt,.md,.csv,.json,.html,.htm,.docx,.pdf';
  upload.insertBefore(el('label','Original document · up to 16 MiB',choose),upload.querySelector('button'));
  const rehearsal=button('Run historical replay',()=>update('lab',{action:'replay'}),'');
  main.append(box(kicker('Private source ledger'),h(count.source+' sources · '+count.passage+' passages'),
    p((count.impact-count.review)+' possible impacts await decisions. '+count.review+' decisions recorded.'),
    p('Replay the Danube case and price series from stored sources. This leaves live forecasts and publications untouched.'),
    flex(rehearsal,button('Review proposals',()=>go('Research desk')))),
    fold('Add a document',upload));
  if(desk.migration_gaps.length)main.append(fold('Legacy submissions requiring attention',obj(desk.migration_gaps)));
  const missing=el('section');
  main.append(fold('Evidence gaps',button('Trace unresolved files',async()=>{
    const result=await request('gaps');
    missing.replaceChildren(h(result.items.length+' files without an eligible evidence chain',3),
      p(result.with_references+' have reference addresses. '+result.with_matches+' match a retained source address. Review each match before relying on it.'),
      flex(button('Save the gap register',()=>exportData(result,'evidence-gaps')),small(Object.entries(result.counts).map(([k,v])=>v+' '+k).join(' · '))),
      ...result.items.map(i=>fold(i.kind+' · '+i.title,p(i.reason),button('Inspect '+i.id,()=>show(i.id)),
        ...i.possible_sources.map(s=>button('Compare · '+s.title,()=>source(s.source))),
        ...i.references.map(r=>p(Object.assign(link(r.title+' ↗',r.url),{target:'_blank',rel:'noopener noreferrer'}))))));
  }),missing));
  if(desk.originals){
    const hits=el('section');
    async function openOriginal(id){
      const {record}=await request('originals?record='+encodeURIComponent(id));
      const related=[...(record.references||[]),...(record.jobs||[])];
      if(record.evidence_id)related.push({id:record.evidence_id,title:'Source record'});
      dialogue('Original archive · '+record.id,kicker(record.kind+' · '+(record.entity||'Source record')),
        p('Original-language material. Check the original source before use.'),
        /^https:\/\//.test(record.url||'')?Object.assign(link('Open reference ↗',record.url),{target:'_blank',rel:'noopener noreferrer'}):null,
        obj(Object.fromEntries(Object.entries(record).filter(([k])=>!['notes','jobs','references'].includes(k)))),
        record.legacy_id&&button('View catalogue history',()=>show(record.legacy_id)),
        ...related.map(x=>button(x.title||x.question||x.id,()=>openOriginal(x.id))),
        ...(record.notes||[]).map(r=>fold(r.locator||'No recorded locator',p(r.proposition),obj(r))));
    }
    async function archive(query,start=0){
      const data=await request('originals?'+new URLSearchParams({term:query.optional_term,kind:query.kind,offset:start}));
      hits.replaceChildren(fold('Collection and origin',obj(data.counts),obj(data.origin)),
        ...data.rows.map(r=>box(kicker(r.entity+' · '+r.kind+' · '+(r.status||'Unreviewed')),h(r.title||r.id,3),
          p(r.excerpt),button('Open original entry',()=>openOriginal(r.id)))),
        data.rows.length===0&&p('No matching entries.'),
        flex(start>0&&button('Earlier entries',()=>archive(query,start-20)),data.more&&button('More entries',()=>archive(query,start+20))));
    }
    main.append(fold('Search the original catalogue',p('Search in the source language. An item can be a catalogue record without the full document.'),
      form('',{optional_term:'search',kind:['item','note','job']},'Search originals',data=>archive(data)),hits));
  }
  if(desk.packets){
    const results=el('section');
    async function recordPacket(id){
      const {record:r}=await request('packets?record='+id);
      dialogue('Original packet · '+r.id,kicker(r.kind+' · '+r.scope+' · '+r.state),
        p(r.title),p(r.text),small(r.locator),fold('Provenance',obj({branch:r.branch,path:r.path,revision:r.commit_sha,blob:r.blob_sha,sha256:r.sha256})),
        fold('Evidence links',obj(r.references)),fold('Original entry',obj(r.raw)),
        ...r.related.map(x=>button(x.reason+' · '+x.id,()=>recordPacket(x.id))));
    }
    async function packets(fields,start=0){
      const query=new URLSearchParams({term:fields.optional_term,scope:fields.optional_scope,kind:fields.optional_kind,flag:fields.optional_flag,offset:start});
      const data=await request('packets?'+query);
      results.replaceChildren(fold('Index totals',obj(data.counts)),
        ...data.rows.map(r=>box(kicker(r.scope+' · '+r.kind+' · '+r.state),h(r.title||r.entity,3),p(r.excerpt),
          small(r.flags.join(' · ')),button('Inspect packet '+r.id,()=>recordPacket(r.id)))),
        data.rows.length===0&&p('No matching entries.'),
        flex(start>0&&button('Earlier entries',()=>packets(fields,start-20)),data.more&&button('More entries',()=>packets(fields,start+20))));
    }
    main.append(fold('Search original research packets',p('Read-only documents, claims and analyses in the original language. Branch material remains unreviewed.'),
      form('',{optional_term:'search',optional_scope:['','current','branch'],optional_kind:['','analysis','claim','document'],
       optional_flag:['','duplicate','context','attribution','unresolved']},'Search packets',data=>packets(data)),results));
  }
  const contrary=el('section'),gaps=el('section'),selected=[null,null],comparison=el('section');
  function selectPassage(r,index){
    selected[index]=r;
    comparison.replaceChildren(...selected.map((hit,i)=>box(kicker('Passage '+(i+1)),
        hit?p(hit.title+' · '+hit.locator):p('Select an extract below.'),hit&&el('blockquote',hit.text))));
    if(!selected.every(Boolean))return;
    const fields={topic:'text'};
    for(const k of ['a','b']){
      fields['title_'+k]='text';fields['statement_'+k]='textarea';fields['test_'+k]='textarea';
      for(const i of [1,2]){
        fields['stance_'+k+i]=['','supports','challenges'];
        fields['reason_'+k+i]='textarea';
      }
    }
    comparison.append(form('Compare two explanations',fields,'Register the competing hypotheses',
      async data=>{
        const result=await request('countercheck',{...data,source1:selected[0].source,source2:selected[1].source,
          passage1:selected[0].passage,passage2:selected[1].passage});
        await load();notice(result.message);
      },{},'For each explanation state a test that could disprove it. Assess the two passages separately and identify contrary evidence for each explanation.'));
  }
  async function countersearch(fields){
    const data=await request('countercheck?'+new URLSearchParams({term:fields.search}));
    contrary.replaceChildren(p(data.notice),small(data.matched+' matches · '+data.scanned+' searched'),
       ...data.hits.map(r=>box(kicker(r.kind+' · '+r.date),h(r.title,3),small(r.locator),p(r.text),p(r.reason),
         r.passage?flex(button('Use as passage 1',()=>selectPassage(r,0)),button('Use as passage 2',()=>selectPassage(r,1)),
           button('Inspect source',()=>source(r.source))):button('Read approved record',()=>show(r.source)))));
  }
  main.append(fold('Search for contrary evidence',p('Search the retained text for an alternative account. Select one passage, then repeat the search to choose a second.'),
    form('',{search:'search'},'Search for counterpoints',countersearch),comparison,contrary),
    fold('Strategic opportunities',button('Check implementation gaps',async()=>{
      const data=await request('countercheck?mode=opportunities');
      gaps.replaceChildren(...data.rows.map(r=>box(kicker(r.status),h(r.title,3),p(r.reason),p(r.test),
        button('Inspect the commitment',()=>show(r.target)),...r.evidence.map(id=>button(id,()=>show(id))))));
      if(!data.rows.length)gaps.append(p('No qualifying evidence-linked gaps in this selection.'));
    }),gaps));
  if(desk.counts.run){
    const b=desk.benchmark;
    const downloads=['decision','forecast'].map(k=>box(kicker('Unsigned · '+k+' review'),
      flex(...['pdf','html'].map(ext=>link('Save '+ext.toUpperCase(),'/api/rehearsal?case='+k+'&ext='+ext)))));
    main.append(h('Historical evidence'),grid(...downloads),
      fold('Forecast replay · '+b.model.eligible+' months',p(b.question),p(b.limitations),
        obj({seasonal:b.model.mean_brier,trailing:b.recent.mean_brier,expanding:b.baseline.mean_brier,
             review_months:b.review_months,discrepancies:b.cross_check.differences,calibration:b.model.calibration,annual:b.annual})),
      b.revisions&&fold('What each new observation changed',p('One target at a time, compare the trailing estimate before and after the next eligible observation. These are historical simulations.'),
        obj(b.reassessments),button('Save the calculation trail',()=>exportData(b.revisions,'historical-revisions')),
        ...b.revisions.slice().reverse().map(r=>fold(r.target+'  ·  '+(100*r.before).toFixed(1)+'% → '+(100*r.after).toFixed(1)+'%',
          p(r.reason),p('Month entering the calculation · '+r.admitted+'   /   Month leaving · '+r.dropped),
          flex(button('Inspect incoming value',()=>source(b.series,0,r.admitted)),button('Inspect outgoing value',()=>source(b.series,0,r.dropped)))))),
      fold('Competing hypotheses · evidence by stance',...desk.hypotheses.map(x=>box(h(x.title,3),p(x.test),
        ...x.evidence.map(e=>fold(label(e.stance)+' · '+e.issuer,p(e.reason),button('Inspect source',()=>source(e.source))))))),
      fold('Opposing uses of the same evidence · '+desk.oppositions.length,
        p('These pairs expose competing readings. Neither side is automatically rejected.'),
        ...desk.oppositions.map(e=>box(h(e.support+' / '+e.challenge,3),p(e.supporting_reason),p(e.contrary_reason),
          button('Inspect source',()=>source(e.source))))),
      fold('Case file · '+count.node+' dated entries',...desk.items.map(i=>fold((i.as_of||'Staff draft')+' · '+label(i.kind)+' · '+i.title,p(i.statement),
        obj(Object.fromEntries(Object.entries(i).filter(([key])=>!['statement','title','citations'].includes(key)))),
        ...i.citations.map(c=>box(kicker(c.stance+' · '+c.file),el('blockquote',c.quote),p(c.reason)))))));
  }
  if(!desk.counts.run&&desk.items.length)main.append(fold('Research hypotheses',...desk.items.map(i=>fold(i.title,p(i.statement),obj(i.citations)))));
  main.append(fold('Live forecast performance',p('Revisions and unresolved probabilities are excluded from the score.'),obj(desk.forecast)),
    h('Source register'),small(count.archive+' archive entries screened by address and reference · '+desk.archive_matches+' with matches. Metadata alone cannot support a conclusion.'),more);
  function list(data,start){
    more.replaceChildren(...data.sources.map(s=>box(kicker(s.date+' · '+s.issuer),h(s.title,3),
       p(s.passages+' passages · '+s.pending+' open impacts'),button('Inspect source',()=>source(s.id)))),
       flex(start>0&&button('Previous sources',()=>move(start-30)),data.more&&button('Next sources',()=>move(start+30))));
  }
  async function move(start){list(await request('lab?offset='+start),start);more.scrollIntoView()}
  list(desk,offset);
  async function source(id,start=0,term=''){
    const d=await request('lab?'+new URLSearchParams({source:id,start,term}));
    if(page!=='Evidence lab'||!state.staff)return;
    const impacts=fold('Impact review · '+d.impacts.length,p(d.screen),...d.impacts.map(i=>{
      const file=desk.items.find(x=>'CASE-'+x.id===i.target);
      const record=file?fold(file.title,p(file.statement),p(file.test)):button('Read target',()=>show(i.target));
      return box(kicker(i.kind+' · '+i.target+' · version '+i.version),h(i.signal,3),p(i.reason),record,
         i.decision?obj({decision:i.decision,rationale:i.rationale,date:i.decided}):
         state.user.role==='Analyst'?small('Awaiting independent editorial review.'):
         fold('Record a disposition',form('',{decision:['','Retain','Refer for revision','Unrelated'],reason:'textarea'},
           'Record review',async data=>{
              const r=await request('lab',{action:'review',impact:String(i.n),...data});
              await load();await source(id,start,term);notice(r.message);
           },{},'A different editor must assess the evidence. Explain any unchanged judgement. Revisions require a separate proposal.')));
    }));
    dialogue(d.meta.title,small(d.meta.issuer+' · '+d.meta.date),p(d.meta.scope),link('Open original reference ↗',d.meta.url),
      fold('Provenance',obj({source:id,sha256:d.sha,filename:d.filename,extractor:d.version,ingested_utc:d.created})),
      impacts,d.citations.length?fold('Claims and challenges',obj(d.citations)):null,
      d.proposals.length?fold('Editorial proposals',...d.proposals.map(r=>button(r.proposal,()=>show(r.proposal)))):null,
      form('',{optional_find:'search'},'Find passages',f=>source(id,0,f.optional_find),{optional_find:term}),
      ...d.passages.map(r=>box(kicker(r.locator+' · '+r.start+'–'+r.end),el('blockquote',r.text),
        fold('Propose this passage',form('',{excerpt:'textarea',tier:['','Official primary sources','Academic research','Strategic and specialist analysis','Professional media and commentary'],
          finding:'textarea',target_id:'text',relevance:'textarea',effect:['Review for change','No change','Contradiction']},
          'Submit for review',async data=>{
            const result=await request('lab',{action:'propose',source:id,passage:r.id,...data});
            await load();await source(id,start,term);notice(result.message);
          },{excerpt:r.text,target_id:'NEW'},'Use a verbatim extract and an English finding. Enter a register ID or NEW.')))),
      !d.passages.length?p('No matching passage.'):null,
      flex(start>0&&button('Previous passages',()=>source(id,start-20,term)),d.more&&button('Next passages',()=>source(id,start+20,term))));
  }
}

async function go(name){
  page=name;
  await draw();
  if(page===name&&!modal.open)main.focus?.({preventScroll:true});
}
request('me').then(data=>{state=data;return draw()}).catch(e=>{login();if(e.message!=='Please sign in.')warn(e)});

