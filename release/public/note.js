'use strict';
const byId=id=>document.getElementById(id);
const group=id=>Array.from(byId(id).querySelectorAll('button'));
const roles=group('roles'), replies=group('replies');
const questions=[
 [byId('ask').textContent,byId('reason').textContent,'Request the Treasury entry showing the value date and amount.'],
 ['“Which beneficiary received the payment, on what date, and under which project reference?”','A national receipt can coexist with a project still awaiting payment. The project reference connects the two records.','Seek a dated payment record matching the project reference, amount and beneficiary.']
];
const first=byId('line').textContent;
let role=0,reply=0;
function render(){
 const project=role===1;
 const [ask,reason,request]=questions[role];
 const lines=[
 [project?'Supported only at national level':'Supported · Authorisation',project?'The Commission authorised €1,761,953,650 for Bulgaria. The decision gives us no basis to assign a share to this project or to report that the beneficiary has received funds.':first,request],
 ['Oral account · Receipt unverified',project?'The project authority reports receipt of funds. We have yet to match the payment to a named beneficiary and project reference. We cannot attribute the transfer to the fifth recovery payment on the evidence available.':'The Ministry of Finance reports that funds arrived. The Commission decision confirms authorisation. We await the Treasury record before assigning an amount or value date to the reported receipt.',request],
 ['Permanent loss unproven',project?'The payment deadline for €60,796,105 was suspended at national level. The decision does not establish a loss for this project. A project-specific conclusion requires a separate funding record.':'The deadline for paying €60,796,105 was suspended. The record reviewed does not establish a final reduction. We would keep the balance open pending a further Commission decision.',project?'Ask for the project funding amendment and the decision on which it relies.':'Ask for the subsequent Commission act stating the final amount and its basis.']
 ];
 const [status,line,next]=lines[reply];
 for (const [id,value] of Object.entries({role:roles[role].textContent,ask,reason,status,line,next,result:''})) byId(id).textContent=value;
 for(const [list,index] of [[roles,role],[replies,reply]]) list.forEach((b,i)=>b.setAttribute('aria-pressed',String(i===index)));
}
roles.forEach((b,i)=>b.onclick=()=>{role=i;render()});
replies.forEach((b,i)=>b.onclick=()=>{reply=i;render()});
const draft=()=>['Illustrative draft | Record closed 18 December 2026',byId('line').textContent].join('\n');
byId('copy').onclick=async()=>{try{await navigator.clipboard.writeText(draft());byId('result').textContent='Draft copied.'}catch{byId('result').textContent='Copy unavailable. Use Save note or select the text.'}};
byId('save').onclick=()=>{
 const body=['STRATA BULGARICA   /   THE SOFIA NOTE   01','Bulgaria | Fifth recovery payment',roles[role].textContent,byId('ask').textContent,'Illustrative reply — '+replies[reply].textContent,byId('status').textContent,draft(),'Follow-up — '+byId('next').textContent,byId('document').textContent,byId('document').href].join('\n\n');
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([body],{type:'text/plain;charset=utf-8'}));a.download='Sofia-Note-01-'+(role+1)+'-'+(reply+1)+'.txt';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000);
};
byId('print').onclick=()=>window.print();
render();
