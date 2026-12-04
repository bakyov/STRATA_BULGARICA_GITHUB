"""Separate structurally valid research snapshots from operational release readiness."""
from memory import ROOT,read,write

def build(root=ROOT):
 p=root/'site/data/command.json';s=read(p,{});m=s.get('memory',{});b=s.get('bulk_corpus',{});state=read(root/'engine/state.json',{});tasks=state.get('tasks',{});cycles=read(root/'site/data/cycles.json',{'runs':[]});runs=cycles.get('runs',[])
 # Minimum provisional gates; not a certification. Require a separate human sign-off before Pages.
 gates=[('network','Два последователни успешни цикла',len(runs)>=2 and all(r.get('success') for r in runs[-2:])),('metadata','1000 проверени метаданни от регистри',b.get('metadata_count',0)>=1000),('text','Поне 100 документа с извлечен текст за проверка',m.get('captured',0)>=100),('analysis','Наличен машинно проверен кандидат',bool(s.get('verification',{}).get('claims'))),('votes','Данни за гласувания в основния аналитичен модел (не само пилот)',bool(s.get('modules',{}).get('research',{}).get('votes'))),('trade','Налични търговски наблюдения',any(bool(v.get('trade',{}).get('latest')) for v in s.get('modules',{}).get('strategic',{}).get('vectors',[]) if isinstance(v,dict))),('forecast','Поне една регистрирана прогноза',bool(s.get('modules',{}).get('decision',{}).get('forecasts',{}).get('items')))]
 out={'status':'research_preview','gates':[{'id':i,'label':l,'passed':bool(v)} for i,l,v in gates],'successful_tasks':sum(t.get('status')=='ok' for t in tasks.values()),'operational_approved':False,'note':'Праговете са минимални проектни критерии; не доказват достоверност. Необходим независим човешки преглед.'}
 s['release']=out;write(root/'site/data/release.json',out);write(p,s);return out
if __name__=='__main__':print(build())
