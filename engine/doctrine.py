"""Curated foreign-policy observations + deterministic time/context comparisons.
No national score, no causal inference from dates or document counts.
"""
import json,datetime as dt,os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
LABELS={'same':'Документална приемственост','shift':'Промяна на заявената ориентация','goal_delivery':'От цел към институционално действие','revision':'Актуализация на рамката','implementation':'Поетапно институционално изпълнение'}
def mandate(mandates,date):
    if not date:return None
    try:dt.date.fromisoformat(date)
    except (ValueError,TypeError):return None
    found=[m for m in mandates if m[0]<=date and (m[1] is None or date<m[1])]
    return found[0][2] if len(found)==1 else None

def build(root=ROOT):
    p=root/'site/data/command.json'; snap=json.loads(p.read_text()); seed=json.loads((root/'engine/doctrine_sources.json').read_text()); docs={d['id']:d for d in snap['pro']['documents']}; countries={c['iso3'] for c in snap['countries']}; out={}
    for k,v in seed['profiles'].items():
        if k not in countries:raise ValueError('unknown country')
        ms=seed['mandates'].get(k,[])
        for i,m in enumerate(ms):
            if m[3] not in docs or (m[1] and m[0]>=m[1]) or (i and (ms[i-1][1] is None or ms[i-1][1]>m[0])):raise ValueError('invalid mandate')
        def info(id):
            d=docs[id]
            if k not in d['scope']:raise ValueError('foreign source')
            return d
        obs=[]
        for x in v['observations']:
            d=info(x['doc']);obs.append({**x,'date':d['date'],'government':x['government'] or mandate(ms,d['date']) or 'Неустановен мандат'})
        def gov(id):
            return next((x['government'] for x in obs if x['doc']==id),None) or mandate(ms,info(id)['date']) or 'Неустановен мандат'
        checks=[]
        for a,b,axis,kind in v['checks']:
            da,db=info(a),info(b)
            if da['date']>=db['date'] or kind not in LABELS:raise ValueError('invalid check')
            ga,gb=gov(a),gov(b)
            checks.append(dict(before=a,after=b,axis=axis,kind=kind,label=LABELS[kind],before_gov=ga,after_gov=gb,government_change=None if 'Неустановен' in ga+gb else ga!=gb,days=(dt.date.fromisoformat(db['date'])-dt.date.fromisoformat(da['date'])).days))
        related=[d['id'] for d in docs.values() if k in d.get('scope',[])]
        out[k]={**v,'observations':sorted(obs,key=lambda x:x['date']),'checks':checks,'mandates':ms,'documents':related}
    # Publication-date context is not authorship; don't assign a specific actor to a mention.
    links={}
    for rec in snap['records']:
        d=rec.get('date');
        if not d or d>seed['reviewed']:continue
        contexts={k:m for k in rec.get('countries',[]) if (m:=mandate(seed['mandates'].get(k,[]),d))}
        if contexts:links[rec['id']]=contexts
    data={'version':'1.0','reviewed':seed['reviewed'],'profiles':out,'record_context':links,'method':'Curated evidence pairs; time attribution deterministic, no causal or statistical national score.'}
    snap['doctrine']=data
    for target,value in [(root/'site/data/doctrine.json',data),(p,snap)]:
        temp=target.with_suffix('.tmp');temp.write_text(json.dumps(value,ensure_ascii=False,allow_nan=False),encoding='utf-8');os.replace(temp,target)
    return data
if __name__=='__main__':
    x=build(); print('Doctrine:',len(x['profiles']),'profiles,',len(x['record_context']),'dated record contexts')
