'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('public/index.html','utf8');
for(const id of ['expertise','method','access'])assert.ok(html.includes('id="'+id+'"')&&html.includes('href="#'+id+'"'));
assert.ok(!html.includes('The Sofia Note'));
async function test(connected){
 const calls=[],button={},out={},links={};let handler,download=false;
 const form={querySelector:s=>s==='button'?button:out,addEventListener:(name,f)=>handler=f,reportValidity:()=>true,reset(){}};
 const context={document:{querySelector:s=>s==='#request'?form:links[s]={hidden:true},createElement:()=>({click(){download=true}})},
  Blob,URL,AbortSignal,setTimeout:f=>f(),location:{protocol:'https:',hostname:connected?'service.invalid':'private.chatgpt.site'},
  FormData:class{constructor(){return [['institution','A'],['email','a@example.invalid'],['note','Request'],['plan','Custom Research']]}},
  fetch:async(path,config)=>{calls.push(path);return {ok:true,json:async()=>({ok:true,status:'ok',service:'strata'})}}};
 vm.runInNewContext(fs.readFileSync('public/note.js','utf8'),context);
 await new Promise(resolve=>setImmediate(resolve));
 assert.equal(button.disabled,false);
 await handler({preventDefault(){}});
 assert.equal(download,!connected);
 assert.deepEqual(calls,connected?['/health','/api/access']:[]);
 assert.match(out.textContent,connected?/Request received/:/Nothing has been sent/);
}
(async()=>{await test(false);await test(true);console.log('Institutional navigation, local draft and connected enquiry passed.')})();
