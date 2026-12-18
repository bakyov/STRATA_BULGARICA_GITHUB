"""Generate a private, portable, read-only review of the installed register."""
from contextlib import closing
from html import escape
from pathlib import Path
from collections import Counter
import app,intelligence
import sys

def render(db):
    e=lambda value:escape(str(value),quote=True)
    data=intelligence.queue(db)
    rows=[]
    for f in data['items']:
        x=intelligence.trace(db,f['id'],True)
        evidence=[]
        for r in x['evidence']:
            url=r['url']
            title=e(r['title'])
            if url.startswith('https://'):title=f'<a href="{e(url)}" target="_blank" rel="noopener noreferrer">{title} ↗</a>'
            evidence.append(f"""<li><b>Group {r['group']} · {e(r['relation'])} · {e(r['id'])}</b><br>{title}<br>
            {e(r['origin'])} · {e(r['locator'] or 'Locator missing')} · {e(r['status'])}</li>""")
        warning=' · '.join(x['warnings'])
        last=x['review']
        reason=''.join(f'<p><b>{k}</b> {e(last[v])}</p>' for k,v in [('Alternative','alternative'),('Contrary evidence','contrary'),('Rationale','rationale'),('Reversal test','trigger'),('Due','due')]) if last else '<p>Awaiting an explicit version 3 challenge.</p>'
        rows.append(f"""<details data-gap="{int(not f['supporting'])}" data-kind="{e(x['kind'])}" data-one="{int(bool(f['supporting']) and x['groups']==1)}">
        <summary><span><b>{e(x['kind'])} / {e(x['id'])}</b><br>{e(x['title'])}</span><span>{x['groups']} groups · {len(evidence)} citations</span></summary>
        <div><b>{e(x['decision'])} · {e(x['confidence'])} · Last checked {e(x['checked'] or 'unknown')}</b><p>{e(x['summary'])}</p>
        <p class="warning">{e(warning)}</p>{reason}<h3>Source trace</h3>
        <p>{x['remaining']} citations remain after removing the largest group.</p>
        <ol>{''.join(evidence)}</ol></div></details>""")
    kinds=sorted(Counter(x['kind'] for x in data['items']))
    n=len(rows); gaps=sum(not x['supporting'] for x in data['items'])
    one=sum(x['groups']==1 and bool(x['supporting']) for x in data['items'])
    print(dict(files=n,gaps=gaps,one_group=one,archive=data['archive'],evidence=data['evidence'],pending=data['pending'],counts=data['counts']))
    return '''<!doctype html><html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>STRATA BULGARICA · Internal evidence audit</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f7f5ef;color:#071c26;font:16px/1.53 Arial,sans-serif}
header{background:#071c26;color:#faf7ed;padding:44px 7vw}small,b{font:600 11px/1.5 Arial;letter-spacing:.11em;text-transform:uppercase;color:#835a2a}
header small{color:#e4c290}h1{font:normal clamp(40px,6vw,80px)/1.07 Georgia;letter-spacing:-.045em;margin:28px 0}
header p{max-width:760px;color:#cfdbde}.metrics,form,summary{display:flex;align-items:center;gap:22px;flex-wrap:wrap}
.metrics{border-top:1px solid #53656b;margin-top:30px;padding-top:22px;gap:5vw}
strong{font:normal 37px Georgia;display:block;color:#f5d399}
main{width:86%;margin:36px auto 80px;max-width:1400px}form{gap:10px;margin-bottom:20px}
input,select,button{padding:14px;background:white;border:1px solid #bcc6c6;font:inherit;color:inherit;max-width:100%}input{flex:1;min-width:170px}button{background:#0f3239;color:white;cursor:pointer}
summary{cursor:pointer;justify-content:space-between;font:23px/1.3 Georgia;padding:20px 0;gap:8px}summary span:first-child{max-width:75%}summary span+span{font:14px Arial}
summary:after{content:'+'}details[open] summary:after{content:'−'}details{border-bottom:1px solid #c9c9bc;overflow-wrap:anywhere}
details div{padding:24px;background:white;border-left:3px solid #b48653;margin-bottom:22px}li{margin:14px 0}a{color:#19535a}.warning{color:#924818}
@media(max-width:680px){summary span:first-child{max-width:100%}summary{font-size:20px}input,select{width:100%}}
@media print{form{display:none}header{color:#071c26;background:white}header p,strong,header small{color:#071c26}}
</style></head><body>'''+f"""
<header><small>STRATA BULGARICA &nbsp; / &nbsp; 03 &nbsp; · &nbsp; Internal use only &nbsp; / &nbsp; {e(data['as_of'])}</small>
<h1>Evidence under review</h1><p>Private snapshot of the installed register. The date describes this audit. Individual assessments retain their own dates. Text is preserved as recorded and has not been independently reverified.</p>
<section class="metrics"><span><strong>{n}</strong>Analytical files</span><span><strong>{gaps}</strong>No support</span><span><strong>{one}</strong>One source group</span><span><strong>{data['evidence']}</strong>Evidence records</span><span><strong>{data['archive']:,}</strong>Archive entries</span></section></header>
<main><p>Trace follows up to three directed links. A gap may reflect missing links or a historical record. A counterpoint alone leaves the gap open. A group can contain several versions of one source. Counts do not measure truth or confidence.</p>
<form onsubmit="return false"><input aria-label="Search" placeholder="Search title, source or ID"><select aria-label="Type"><option value="">All file types</option>{''.join('<option>'+e(k)+'</option>' for k in kinds)}</select>
<select aria-label="Coverage"><option value="">All coverage</option><option value="gap">No supporting citation</option><option value="one">One source group</option><option value="more">Multiple groups</option></select><button type="reset">Reset</button><button type="button" id="print">Print selection</button></form>
<p id="count" role="status"></p>{''.join(rows)}</main>"""+'''<script>
const form=document.querySelector('form'),entries=[...document.querySelectorAll('details')];
function filter(){
 const [word,type,mode]=[...form.elements].map(x=>x.value.trim().toLowerCase());
 let n=0;for(const x of entries){
 const fits=!mode||(mode==='more'?x.dataset.gap==='0'&&x.dataset.one==='0':x.dataset[mode]==='1');
 x.hidden=!(fits&&(!type||x.dataset.kind.toLowerCase()===type)&&word.split(/\\s+/).every(w=>x.textContent.toLowerCase().includes(w)));
 if(!x.hidden)n++}
 document.querySelector('#count').textContent=n+' files in this selection';
}
form.oninput=filter;form.onreset=()=>setTimeout(filter,0);filter();
document.querySelector('#print').onclick=()=>{const old=entries.map(x=>x.open);entries.forEach(x=>x.open=!x.hidden);window.print();entries.forEach((x,i)=>x.open=old[i])};
</script></body></html>'''

if __name__=='__main__':
    dest=Path(sys.argv[1]).resolve()
    if not app.DB.is_file() or any(dest.is_relative_to(root) for root in (app.ROOT/'public',app.ROOT.parent/'site')):raise SystemExit('Use an installed database and a private output directory.')
    with closing(app.connect()) as db:
        db.execute('BEGIN')
        result=render(db)
    with dest.open('x',encoding='utf-8') as f:f.write(result)
    dest.chmod(0o600)
