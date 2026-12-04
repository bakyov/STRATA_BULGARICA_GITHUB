"""Deterministic evidence dossier builder, no AI or inferred policy positions."""
import datetime as dt,re
from collections import defaultdict,Counter
import collect as c
import intelligence as intel
LIMIT=240
ALIASES={'USA':['United States','САЩ'],'GBR':['United Kingdom','Великобритания','Обединено кралство'],'BGR':['Bulgaria'],'DEU':['Germany'],'FRA':['France'],'RUS':['Russia'],'CHN':['China'],'TUR':['Türkiye','Turkey'],'UKR':['Ukraine'],'IND':['India'],'SRB':['Serbia'],'ROU':['Romania'],'GRC':['Greece'],'MKD':['North Macedonia']}
PREFIX={'speech-index':'official','feed-':'official','national-':'official','position-doc-':'position','legal-':'legal','media-':'media','politics-':'politics','crossref-':'bibliography'}
def txt(x):return x.strip() if isinstance(x,str) else ''
def choose(rows):
 groups=defaultdict(list)
 for r in rows:groups[r['channel']].append(r)
 for g in groups.values():g.sort(key=lambda r:(r['date'] or str(r['year'] or ''),r['id']))
 out=[]
 while len(out)<LIMIT and any(groups.values()):
  for k in sorted(groups):
   if groups[k] and len(out)<LIMIT:out.append(groups[k].pop())
 return out

def build(data,countries,asof=None):
 asof=asof or dt.date.today();cut=asof.isoformat(); names=defaultdict(set)
 for iso,v in countries.items():
  for name in [v['name'],*ALIASES.get(iso,[])]:names[name.casefold()].add(iso)
 pat=re.compile(r'(?<!\w)(?:'+'|'.join(re.escape(x) for x in sorted(names,key=lambda x:(-len(x),x)))+r')(?!\w)',re.I) if names else None
 unique={}; by=defaultdict(list)
 for p in sorted(data.glob('*.json')):
  ch='legacy' if p.stem=='legacy' else next((v for k,v in PREFIX.items() if p.stem.startswith(k)),None)
  if not ch:continue
  for r in c.load(p,[]):
   title=txt(r.get('title'));date=c.date(txt(r.get('date')));year=r.get('year')
   try:url=c.safe_url(txt(r.get('url')))
   except ValueError:continue
   if not title or not url or date>cut or isinstance(year,int) and year>asof.year:continue
   meta=set(names.get(txt(r.get('country')).casefold(),set()))
   if r.get('iso3') in countries:meta.add(r['iso3'])
   mentions={iso for m in pat.finditer(title) for iso in names[m.group().casefold()]} if pat else set()
   key=ch+'|'+url+'|'+(title if ch=='legacy' else '')
   if key in unique and unique[key]['date']>date:continue
   topics=intel.topics_for(title+' '+txt(r.get('kind'))+' '+txt(r.get('topic')))
   if ch=='legal' and 'law' not in topics:topics.append('law')
   unique[key]=dict(id=c.uid(key),title=title,url=url,date=date,year=year if isinstance(year,int) else None,channel=ch,source=txt(r.get('source')),status=txt(r.get('status')),note=txt(r.get('note'))[:1400] if ch=='legacy' else '',topics=topics,metadata=sorted(meta),mentions=sorted(mentions),claims=[txt(x.get('excerpt'))[:500] for x in r.get('claims',[])[:5] if not x.get('truncated')] if ch=='position' else [])
 for r in unique.values():
  for iso in set(r['metadata'])|set(r['mentions']):by[iso].append(r)
 st=c.load(data/'strategic.json',{});cv=c.load(data/'coverage.json',{});it=c.load(data/'intelligence.json',{})
 v={r['iso3']:r for r in st.get('vectors',[])};f={r['iso3']:r for r in st.get('forecasts',[])};profiles={r['iso3']:r for r in cv.get('profiles',[])};legal=st.get('legal',{}).get('items',[]);summary=[];directory=data/'advisor'
 for iso,country in [*[(k,x['name']) for k,x in countries.items()],('GLOBAL','Глобален обзор')]:
  allrows=list(unique.values()) if iso=='GLOBAL' else by[iso];rows=choose(allrows);urls={r['url'] for r in rows};vector=v.get(iso,{});forecast=f.get(iso);profile=profiles.get(iso,{});lr=legal[:100] if iso=='GLOBAL' else [r for r in legal if r.get('source') in urls];gaps=[]
  if iso not in ('GLOBAL','BGR'):
   if (vector.get('votes') or {}).get('delta') is None:gaps.append('Няма съпоставими данни за гласуванията с България.')
   if (vector.get('trade',{}).get('latest') or {}).get('share') is None:gaps.append('Няма изчислим дял на стоковия обмен.')
   if not vector.get('positions',{}).get('count'):gaps.append('Няма съпоставени официални позиции по еднакъв предмет.')
   if (forecast or {}).get('estimate') is None:gaps.append('Няма публикувана числена моделна оценка.')
  if iso!='GLOBAL':
   if not profile.get('sources'):gaps.append('Няма национален източник в наследения регистър.')
   if not any(r['channel']=='position' and iso in r['metadata'] for r in allrows):gaps.append('Няма извлечени официални документи, приписани на държавата.')
   if not any(r['channel']=='media' for r in allrows):gaps.append('Няма свързани медийни заглавия.')
  if not lr:gaps.append('Няма свързани кандидати за правен преглед в извадката.')
  if not allrows:gaps.append('Няма индексни записи. Това не означава липса на публична информация.')
  scenarios=st.get('scenarios',[])[:40] if iso=='GLOBAL' else [r for r in st.get('scenarios',[]) if r.get('title','').startswith(country+' · ')]
  result=dict(iso3=iso,country=country,asof=cut,records_total=len(allrows),records=rows,truncated=max(0,len(allrows)-len(rows)),counts=dict(Counter(r['channel'] for r in allrows)),vector=vector,forecast=forecast,legal=lr,scenarios=scenarios,gaps=gaps,sources=profile.get('sources',[]),leadership=[r for r in it.get('leadership_changes',[]) if iso=='GLOBAL' or r.get('iso3')==iso][:30],media=st.get('media',{}).get('comparisons',[])[:40] if iso=='GLOBAL' else [])
  c.save(directory/(iso+'.json'),result)
  if iso!='GLOBAL':summary.append(dict(iso3=iso,country=country,records=len(allrows),gaps=len(gaps),sources=len(profile.get('sources',[]))))
 result=dict(version='6.0',asof=cut,built=c.now(),countries=summary,records_total=len(unique),channels=dict(Counter(r['channel'] for r in unique.values())),topics={k:v[0] for k,v in intel.TOPICS.items()},source_errors=it.get('source_errors',[]),method='До 240 записа на досие, с разпределение по канали. Метаданни и буквално споменаване в заглавие, не доказателство за двустранна връзка. Наследен корпус без повторна проверка. Няма генеративен ИИ или автоматична правна квалификация.')
 c.save(directory/'index.json',result);return result
