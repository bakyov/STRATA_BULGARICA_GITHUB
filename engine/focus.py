"""Explicit project priorities. No inference of state status, power or risk from priority."""
import json, os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def config(root=ROOT):return json.loads((root/'engine/focus_config.json').read_text())
def codes(root=ROOT):return {k for g in config(root)['groups'] for k in g['countries']}
def preferred_sources(sources,countries,root=ROOT):
    names={v['name'] for k,v in countries.items() if k in codes(root)}|{'ООН','КМП на ООН','Международен наказателен съд','Европейски съюз','ОИСР','БРИКС','Съвет на Европа','НАТО','Обединено кралство'}
    return [s for s in sources if s.get('country') in names]
def build(root=ROOT):
    p=root/'site/data/command.json'; snap=json.loads(p.read_text()); f=config(root); known={c['iso3'] for c in snap['countries']}; assert codes(root)<=known
    ids={d['id'] for d in snap['pro']['documents']}; assert all(set(i.get('docs',[]))<=ids for i in f['institutions']+f['regional_extra']+f['groups']);snap['focus']=f
    for target,data in [(root/'site/data/focus.json',f),(p,snap)]:
        tmp=target.with_suffix('.tmp');tmp.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False),encoding='utf-8');os.replace(tmp,target)
    return f
if __name__=='__main__':
    f=build();print('STRATA priority scope:',len(codes()),'state profiles,',len(f['institutions']),'institutional tracks')
