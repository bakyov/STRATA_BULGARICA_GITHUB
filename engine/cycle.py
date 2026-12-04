"""Bounded multi-lane cycle; each priority lane receives its own budget.
No claim that every registered source is refreshed in a single run.
"""
import argparse,datetime as dt,subprocess,sys
from memory import ROOT,read,write
FAST=('news','national','positions','politics','votes','trade','legal','global')
SLOW=('history','speeches')
def run(root=ROOT,mode='scheduled',runner=subprocess.run):
 state=root/'engine/state.json';path=root/'site/data/cycles.json';history=read(path,{'runs':[]});start=dt.datetime.now(dt.timezone.utc).isoformat();lanes=[]
 modes=(*FAST,SLOW[len(history['runs'])%len(SLOW)]) if mode=='scheduled' else (mode,)
 for lane in modes:
  old=read(state,{}).get('tasks',{});budget=2 if lane in FAST else 3
  try:r=runner([sys.executable,'engine/collect.py','--mode',lane,'--budget-minutes',str(budget)],cwd=root,timeout=budget*60+90);code=r.returncode
  except subprocess.TimeoutExpired:code=124
  new=read(state,{}).get('tasks',{});changed=[v for k,v in new.items() if v!=old.get(k)];lanes.append({'mode':lane,'exit':code,'successes':sum(v.get('status')=='ok' for v in changed),'errors':sum(v.get('status')=='error' for v in changed)})
 result={'started':start,'finished':dt.datetime.now(dt.timezone.utc).isoformat(),'mode':mode,'lanes':lanes,'success':mode=='scheduled' and all(l['exit']==0 and l['errors']==0 for l in lanes) and sum(l['successes'] for l in lanes)>0}
 history['runs']=(history['runs']+[result])[-100:];write(path,history);return result
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('--mode',default='scheduled',choices=['scheduled','all','news','history','legal','politics','votes','national','positions','trade','global','speeches','build','ipu','intelligence']);a=ap.parse_args();print(run(mode=a.mode))
