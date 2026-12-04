"""Publish a compact, evidence-only snapshot of the existing analytical outputs."""
import json, os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def build(root=ROOT):
 p=root/'site/data'; a=p/'advisor'; idx=json.loads((a/'index.json').read_text()); records={}; countries=[]
 for row in idx['countries']:
  d=json.loads((a/(row['iso3']+'.json')).read_text())
  countries.append({**row,'vector':d.get('vector',{}),'forecast':d.get('forecast'),'legal':d.get('legal',[]),'scenarios':d.get('scenarios',[]),'truncated':d.get('truncated',0)})
  for r in d.get('records',[]):
   key=r.get('id');
   if not key: continue
   if key not in records: records[key]={**r,'countries':[]}
   if row['iso3'] not in records[key]['countries']: records[key]['countries'].append(row['iso3'])
 out={'asof':idx['asof'],'built':idx['built'],'countries':countries,'records':list(records.values()),'topics':idx['topics'],'index_total':idx['records_total'],'intelligence':json.loads((p/'intelligence.json').read_text()),'politics':json.loads((p/'decision/index.json').read_text()).get('politics',{}),'readiness':json.loads((p/'operations/index.json').read_text()).get('readiness',[])}
 # Attach independent analytical outputs; keep original evidence and AI schema intact.
 out['modules']={k:json.loads((p/f).read_text()) for k,f in {'strategic':'strategic.json','decision':'decision/index.json','research':'research/index.json','speeches':'speeches/index.json','operations':'operations/index.json','positions':'positions.json','coverage':'coverage.json'}.items()}
 target=p/'command.json'; tmp=target.with_suffix('.tmp'); tmp.write_text(json.dumps(out,ensure_ascii=False,allow_nan=False),encoding='utf-8'); os.replace(tmp,target);return out
if __name__=='__main__':
 d=build();print(f"Command snapshot: {len(d['countries'])} countries, {len(d['records'])} unique records")
