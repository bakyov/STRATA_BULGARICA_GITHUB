"""Deterministic diagnostic tools; never invent country scores from metadata."""
from memory import ROOT,read,write

def build(root=ROOT):
 p=root/'site/data/command.json';s=read(p,{});mem=s.get('memory',{}).get('records',[]);d=s.get('doctrine',{}).get('profiles',{});units={}
 for group in s.get('focus',{}).get('groups',[]):
  for k in group['countries']:units[k]=next((c['country'] for c in s['countries'] if c['iso3']==k),k)
 for i in s.get('focus',{}).get('institutions',[])+s.get('focus',{}).get('regional_extra',[]):units[i['id']]=i['name']
 profiles=[]
 for k,name in units.items():
  rows=[r for r in mem if k in r.get('scope',[]) or (k.upper() in r.get('scope',[]) and r['origin']=='official_register')];known=[r for r in rows if r['level']!='reference'];doc=[r for r in known if r['level']=='summary'];captures=[r for r in rows if r.get('captures')];obs=d.get(k,{}).get('observations',[]);axis={}
  for o in obs:axis.setdefault((o['axis'],o['kind']),[]).append(o)
  pairs=[]
  for (a,kind),items in axis.items():
   items=sorted(items,key=lambda o:o['date'])
   for first,last in zip(items,items[1:]):
    pairs.append({'axis':a,'kind':kind,'before':first,'after':last,'text_changed':first['position']!=last['position'],'mandate_changed':first['government']!=last['government'],'limit':'Разлика в кодираната позиция, не доказана причинност или геополитическа преориентация.'})
  profiles.append({'id':k,'name':name,'indexed':len(known),'cards':len(doc),'dated':sum(bool(r['date']) for r in known),'captures':len(captures),'observations':len(obs),'pairs':pairs,'gaps':[t for cond,t in [(not doc,'Няма аналитична документална карта'),(not captures,'Няма извлечен текст'),(not obs,'Няма кодирани доктринални наблюдения'),(not pairs,'Няма съпоставима двойка наблюдения')] if cond]})
 vectors=s.get('modules',{}).get('strategic',{}).get('vectors',[])
 out={'profiles':profiles,'dependency_edges':[{'iso3':v['iso3'],'country':v['country'],'trade':v['trade']['latest']} for v in vectors if v.get('trade',{}).get('latest')],'vote_edges':[{'iso3':v['iso3'],'country':v['country'],'votes':v['votes']} for v in vectors if v.get('votes')],'forecast_audit':s.get('modules',{}).get('operations',{}).get('forecast_audit',[]),'method':'Document coverage and comparable coded observations; not scores or prediction.'}
 s['tools_v2']=out;write(root/'site/data/tools-v2.json',out);write(p,s);return out
if __name__=='__main__':print(len(build()['profiles']),'priority profiles')
