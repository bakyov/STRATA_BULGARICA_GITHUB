'use strict';
const form=document.querySelector('#request'),button=form.querySelector('button'),out=form.querySelector('output');
let connected=false;
async function initialise(){
  try{
    if(!/^https?:$/.test(location.protocol)||location.hostname.endsWith('.chatgpt.site'))return;
    const r=await fetch('/health',{redirect:'error',cache:'no-store',signal:AbortSignal.timeout(4500)});
    if(!r.ok||(await r.json()).service!=='strata')return;
    connected=true;
    document.querySelector('#signin').hidden=document.querySelector('#members').hidden=false;
    document.querySelector('#mode').textContent='Use unclassified information only. The administrator will receive your enquiry for review. No account or payment is created.';
    button.textContent='Send enquiry ↗';
  }catch{}finally{button.disabled=false}
}
form.addEventListener('submit',async e=>{
  e.preventDefault();
  if(button.disabled||!form.reportValidity())return;
  const data=Object.fromEntries(new FormData(form));
  if(!data.note.trim()){out.textContent='Please describe the decision.';return}
  if(!connected){
    const text=['STRATA BULGARICA','Institutional enquiry',data.institution,data.email,data.plan,data.note,'Draft only. No submission has been made.'].join('\n\n');
    const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([text],{type:'text/plain;charset=utf-8'}));
    a.download='STRATA-enquiry.txt';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000);
    out.textContent='Draft prepared on this device. Nothing has been sent.';return;
  }
  button.disabled=true;out.textContent='Submitting…';
  try{
    const r=await fetch('/api/access',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data),redirect:'error',signal:AbortSignal.timeout(12000)});
    const result=await r.json();
    if(r.ok&&result.ok){out.textContent='Request received for review.';form.reset()}
    else out.textContent=result.error||'Please check the fields and try again.';
  }catch{out.textContent='Receipt could not be confirmed. Please check with your administrator before submitting again.'}
  finally{button.disabled=false}
});
initialise();
