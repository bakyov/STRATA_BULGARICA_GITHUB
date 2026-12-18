'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('public/index.html','utf8'),nodes={},groups={};
function element(textContent){return {textContent,setAttribute(k,v){this[k]=v},querySelectorAll(){return groups[this.id]}}}
for(const [,id] of html.matchAll(/id="([^"]+)"/g))nodes[id]={...element(html.split('id="'+id+'"')[1].split('>')[1].split('<')[0]),id};
for(const id of ['roles','replies'])groups[id]=Array.from(html.split('id="'+id+'"')[1].split('</div>')[0].matchAll(/<button[^>]*>([^<]+)/g),m=>element(m[1]));
let blob,copied,printed=0;
nodes.document.href=html.match(/href="(https[^"]+)/)[1];
const context={document:{getElementById:id=>nodes[id],createElement:()=>({click(){}})},navigator:{clipboard:{writeText:s=>copied=s}},Blob,URL:{createObjectURL:b=>blob=b},setTimeout(){},window:{print(){printed++}}};
vm.runInNewContext(fs.readFileSync('public/note.js','utf8'),context);
(async()=>{
const lines=new Set();
for(const role of groups.roles)for(const reply of groups.replies){
 role.onclick();reply.onclick();await nodes.copy.onclick();nodes.save.onclick();nodes.print.onclick();
 const exportText=await blob.text();
 for(const part of [role.textContent,reply.textContent,nodes.ask.textContent,nodes.next.textContent,copied,nodes.document.href])assert.ok(part&&exportText.includes(part));
 assert.ok(copied.includes(nodes.line.textContent)&&copied.includes('18 December 2026'));
 for(const group of Object.values(groups))assert.equal(group.filter(b=>b['aria-pressed']==='true').length,1);
 lines.add(nodes.line.textContent);
}
assert.equal(lines.size,6);assert.equal(printed,6);console.log('Six distinct drafts, source links, copy, download and print handlers passed');
})();
