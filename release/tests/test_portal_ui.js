/* Integration test for action handlers with an isolated ASGI instance and a minimal DOM.
   Browser layout and native form constraints are tested separately in portal_browser.py. */
'use strict';
const fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const {spawn,execFileSync}=require('node:child_process'),vm=require('node:vm');
const assert=require('node:assert/strict');
const nativeFetch=globalThis.fetch;
const sleep=t=>new Promise(r=>setTimeout(r,t));
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'strata-test-'));
const cwd=path.join(__dirname,'..'),origin='http://127.0.0.1:39147';
const env={...process.env,STRATA_ORIGIN:origin,STRATA_DB:path.join(tmp,'demo.sqlite3')};
const python=process.env.PYTHON||'python';
const settings={cwd,env};
class Node {
 setAttribute(name,val){this[name]=val}
 getAttribute(k){return this[k]}
 focus(){this.focused=true}
 querySelector(key){return [...this.walk()].find(n=>key==='button'?n.tag==='button':n.type==='search')}
 insertBefore(node,ref){this.children.splice(this.children.indexOf(ref),0,node)}
 constructor(tag){this.tag=tag;this.children=[];this.value=''}
 append(...xs){this.children.push(...xs);if(this.tag==='select'&&this.children.length)this.value=this.children[0].value}
 replaceChildren(...xs){this.children=xs}
 get textContent(){return this.children.map(x=>x.textContent??x).join('')}
 set textContent(text){this.children=[text]}
 get elements(){return Object.fromEntries([...this.walk()].filter(x=>x.name).map(x=>[x.name,x]))}
 *walk(){yield this;for(const child of this.children)if(child instanceof Node)yield*child.walk()}
 close(){this.open=false}
 showModal(){this.open=true}
 click(){if(this.tag==='a')assert.ok(this.href.startsWith('blob:'));return this.onclick?.()}
}
const roots=Object.fromEntries(['main','nav','#notice','#identity','dialog','#workspace-menu'].map(x=>[x,new Node(x)]));
let cookie='';
const context=vm.createContext({
 document:{addEventListener(key,fn){this[key]=fn},createElement:t=>new Node(t),querySelector:t=>roots[t]},window:{scrollTo(){}},
 Option:class extends Node{constructor(t,v){super('option');this.textContent=t;this.value=v}},
 FormData:class{constructor(f){return Object.entries(f.elements).map(([k,x])=>[k,x.value])}},
 fetch:async(url,params={})=>{
   const r=await nativeFetch(origin+url,{...params,headers:{...params.headers,origin,cookie}});
   if(r.headers.has('set-cookie'))cookie=r.headers.get('set-cookie').split(';')[0];
   return r;
 },URLSearchParams,URL,Blob,clearTimeout,setTimeout:(fn,delay)=>setTimeout(fn,delay).unref(),confirm:()=>true
});
const js=s=>vm.runInContext(s,context);
const buttons=()=>Object.values(roots).flatMap(r=>[...r.walk()].filter(n=>n.tag==='button'));
async function click(title){
 const b=buttons().find(x=>x.textContent===title&&x.onclick);
 assert.ok(b,'Missing '+title);
 await b.click();
 assert.notEqual(roots['#notice'].className,'error',roots['#notice'].textContent);
}
async function submit(label,values){
 const f=[...roots.main.walk()].find(n=>n.tag==='form'&&n.children.some(b=>b.tag==='button'&&b.textContent===label));
 assert.ok(f,'Missing form '+label);
 for(const [key,value] of Object.entries(values))f.elements[key].value=value;
 await f.onsubmit({preventDefault(){}});
 assert.notEqual(roots['#notice'].className,'error',roots['#notice'].textContent);
}
(async()=>{
 let service;
 try{
  const log=execFileSync(python,['app.py','demo'],settings).toString();
  const credentials=log.trim().split('\n').at(-1).split(' ');
  service=spawn(python,['app.py','serve'],{...settings,stdio:'ignore'});
  for(let n=0;n<100;n++){
   if(service.exitCode!==null)throw new Error('Test server stopped');
   try{if((await nativeFetch(origin+'/health')).ok)break}catch{}
   await sleep(50);
  }
  assert.equal(service.exitCode,null);
  await js(fs.readFileSync(path.join(cwd,'portal.js'),'utf8'));
  await submit('Sign in',{email:credentials.at(-2),password:credentials.at(-1)});
  assert.match(roots.main.textContent,/Latest assessments/);
  const menu=roots['#workspace-menu'];
  assert.equal(menu['aria-expanded'],'false');
  menu.onclick(); assert.equal(menu['aria-expanded'],'true');
  await context.document.keydown({key:'Escape'});
  assert.equal(menu['aria-expanded'],'false');assert.ok(menu.focused);
  menu.onclick();await click('Instruments');
  assert.equal(menu['aria-expanded'],'false');
  assert.ok(buttons().find(b=>b['aria-current']==='page'&&b.textContent==='Instruments'));
  await context.document.keydown({code:'Slash',altKey:true,target:{closest:()=>false},preventDefault(){}});
  await sleep(20);
  assert.ok(roots.main.querySelector('input[type=search]').focused);
  console.log('Mobile disclosure, Escape, Alt + /, route auto-collapse, current and focus passed');
  await click('Evidence lab');
  await click('Run historical replay');
  assert.match(roots.main.textContent,/207 passages/);
  assert.match(roots.main.textContent,/120 months/);
  await click('Inspect source');assert.match(roots.dialog.textContent,/Impact review/);await click('Close');
  await click('Assessment desk');await click('Inspect basis');
  assert.match(roots.dialog.textContent,/Editorial challenge/);await click('Close');
  await click('Search');await submit('Search all records',{search:'E-EDP'});
  assert.match(roots.main.textContent,/E-EDP/);
  const names=js('Object.values(state.catalogue)');
  assert.equal(names.length,20);
  for(const name of names){
   await click('Instruments');await click(name);await click('Export displayed records');
   assert.ok(roots.main.textContent.includes(name));
  }
  await click('Instruments');await click(names[13]);
  await submit('Search register',{optional_search:'E-EDP'});
  await submit('Apply page filters',{kind:'Evidence'});
  await click('Open evidence and history');
  assert.equal(roots.dialog.open,true);
  await click('Close');
  await click('Watch');await click('Watchlist');await click('Open record');await click('Close');
  await click('Research desk');assert.ok(roots.main.textContent.includes('Register evidence'));
  for(const page of ['People','Subscriptions','Accounts','Enquiries','Settings','Saved','My briefings','Operations'])await click(page);
  await submit('Save ceiling',{plan:'Extended'});
  assert.ok(roots.main.textContent.includes('Extended'));
  await click('Create verified snapshot');
  await click('Publications');
  await submit('Save a new draft',{product:'Sofia Brief',title:'Local test',period:'December',evidence:'E-EDP'});
  await click('Render files');await click('Approve checked files');await click('Release to demo users');
  await click('Add to my briefings');await click('My briefings');
  assert.match(roots.main.textContent,/Local test/);
  await click('Sign out');
  assert.match(roots.main.textContent,/Sign in/);
  const institution=log.trim().split('\n')[3].split(' ');
  await submit('Sign in',{email:institution.at(-2),password:institution.at(-1)});
  await click('Requests');
  await submit('Submit request',{question:'Portal service check',deadline:'2099-12-01'});
  assert.match(roots.main.textContent,/Portal service check/);
  await click('Institution');
  assert.match(roots.main.textContent,/Shared reading room/);
  await click('Open dossier');await click('Close');
  await click('People');assert.match(roots.main.textContent,/Demonstration only/);
  await click('Sign out');
  console.log('Portal handlers and ASGI service passed. Rendering was not assessed by this test.');
 }finally{
  if(service&&service.exitCode===null){service.kill();await new Promise(r=>service.once('exit',r))}
  fs.rmSync(tmp,{recursive:true,force:true});
 }
})().catch(err=>{console.error(err);process.exitCode=1});
