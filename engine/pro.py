"""STRATA Pro: deterministic evidence coverage and explicitly curated strategic baselines."""
import datetime as dt
import json, os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def build(root=ROOT):
    p=root/'site/data/command.json'; snap=json.loads(p.read_text()); seed=json.loads((root/'engine/pro_sources.json').read_text()); ids={x['id'] for x in seed['documents']}
    if len(ids)!=len(seed['documents']): raise ValueError('duplicate document IDs')
    for brief in seed['briefs']:
        if not set(brief['evidence'])<=ids: raise ValueError('missing evidence')
    end=dt.date.fromisoformat(snap['asof']); signals=[]
    for c in snap['countries']:
        rs=[r for r in snap['records'] if c['iso3'] in r.get('countries',[]) and r.get('date') and r.get('url')]
        for topic,name in snap['topics'].items():
            windows=[{},{}]
            for r in rs:
                if topic not in r.get('topics',[]):continue
                try: age=(end-dt.date.fromisoformat(r['date'])).days
                except ValueError:continue
                if 0<=age<180:
                    windows[age//90].setdefault(r['url'],r['id'])
            a,b=map(len,windows)
            if a+b:
                signals.append({'iso3':c['iso3'],'topic':topic,'label':name,'recent':a,'previous':b,'delta':a-b,'evidence_ids':list(windows[0].values())+list(windows[1].values())})
    signals.sort(key=lambda x:(-abs(x['delta']),-x['recent'],x['iso3'],x['topic']))
    seed.update({'version':'1.0','snapshot_asof':snap['asof'],'signals':signals,'signal_window_days':90,'origin':'curated_baseline_and_deterministic_counts'})
    snap['pro']=seed
    for target,data in [(root/'site/data/pro.json',seed),(p,snap)]:
        tmp=target.with_suffix('.tmp');tmp.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False),encoding='utf-8');os.replace(tmp,target)
    return seed
if __name__=='__main__':
    x=build();print('STRATA Pro:',len(x['documents']),'documents,',len(x['briefs']),'briefs,',len(x['signals']),'coverage signals')
