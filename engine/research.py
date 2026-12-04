"""Evidence expansion: separate votes, legal review, media strata, held-out diagnostics."""
import datetime as dt,re,statistics,math
from collections import defaultdict,Counter
import collect as c
import global_engine as g
import strategic as s
from urllib.parse import quote

# Distinct agreement and direct opposition, not geopolitical distances.
def vote_detail(data,countries,asof):
 stats=defaultdict(Counter);examples=defaultdict(list)
 for p in sorted(data.glob('votes-*.json')):
  for r in c.load(p,[]):
   date=c.date(r.get('date'));vs=r.get('votes',{}); bg=vs.get('BGR')
   if not date or date>asof.isoformat() or bg not in ('Y','N','A'):continue
   for iso,v in vs.items():
    if iso=='BGR' or iso not in countries or v not in ('Y','N','A'):continue
    y=int(date[:4]);k=(iso,y);label='same' if v==bg else 'opposite' if {v,bg}=={'Y','N'} else 'abstention_difference';stats[k][label]+=1
    if label=='opposite':examples[iso].append({'date':date,'title':r.get('title',''),'url':r.get('url',''),'bg':bg,'other':v})
 out=defaultdict(list)
 for (iso,y),x in sorted(stats.items()):out[iso].append({'year':y,'n':sum(x.values()),**{k:x[k] for k in ('same','opposite','abstention_difference')},'partial_year':y==asof.year})
 return {iso:{'annual':years,'direct_opposition_examples':sorted(examples[iso],key=lambda x:x['date'],reverse=True)[:30]} for iso,years in out.items()}

CHARTER='https://www.un.org/en/about-us/un-charter/full-text'; VCLT='https://legal.un.org/ilc/texts/instruments/english/conventions/1_1_1969.pdf'
RULES={('charter_article',2):('Устав на ООН, чл. 2','Установи точната точка и адресата; принципите не са взаимозаменяеми.',CHARTER),('charter_article',25):('Устав на ООН, чл. 25','Установи дали органът е Съветът за сигурност и дали конкретният текст съдържа решение.',CHARTER),('charter_article',51):('Устав на ООН, чл. 51','Провери твърдяното въоръжено нападение, необходимостта, пропорционалността и уведомяването.',CHARTER),('charter_article',103):('Устав на ООН, чл. 103','Установи конкретните несъвместими международни договорни задължения.',CHARTER),('vclt_article',26):('ВКПД, чл. 26','Провери влизането в сила, страните и изпълнението добросъвестно.',VCLT),('vclt_article',27):('ВКПД, чл. 27','Разграничи оправдаването на неизпълнение с вътрешно право от основанията за недействителност.',VCLT),('vclt_article',31):('ВКПД, чл. 31','Провери текста, контекста, предмета и целта, както и релевантните последващи елементи.',VCLT),('vclt_article',34):('ВКПД, чл. 34','Установи дали третата държава е дала съгласие за права или задължения.',VCLT),('vclt_article',53):('ВКПД, чл. 53','Установи императивния характер на нормата и конфликта към сключването.',VCLT),('vclt_article',60):('ВКПД, чл. 60','Провери същественото нарушение, вида договор, процедурните условия и изключенията.',VCLT)}
def law(data,asof):
 out=[];seen=set()
 for p in sorted(data.glob('position-doc-*.json')):
  for r in c.load(p,[]):
   date=c.date(r.get('date'));url=c.safe_url(r.get('url',''))
   if not url or date>asof.isoformat():continue
   for ref in r.get('explicit_references',[]):
    typ=ref.get('type');literal=ref.get('literal','');m=re.search(r'\d+',literal);rule=RULES.get((typ,int(m[0]))) if m else None
    if typ=='un_resolution_symbol' and re.fullmatch(r'(?:S/RES/\d{3,4}(?:\s*\(\d{4}\))?|A/RES/\d{1,3}/\d{1,4})',literal):rule=(literal,'Провери органа, оперативния текст, правното основание и конкретния правен ефект.','https://docs.un.org/en/'+quote(literal.split(' ')[0],safe='/'))
    if not rule or (url,literal) in seen:continue
    seen.add((url,literal));out.append({'iso3':r.get('iso3'),'title':r.get('title'),'date':date,'url':url,'literal':literal,'norm':rule[0],'question':rule[1],'norm_url':rule[2],'hash':r.get('body_sha256'),'status':'Изрична препратка · приложимост и правен извод непроверени'})
 return sorted(out,key=lambda r:r['date'],reverse=True)[:1000]

EXTRA={'threat':r'\b(?:menace\w*|risque\w*|bedrohung\w*|gefahr\w*|amenaza\w*|riesgo\w*|угроз\w*|риск\w*)\b','cooperation':r'\b(?:coopération\w*|partenariat\w*|zusammenarbeit|partnerschaft\w*|cooperación|asociación|сотрудничеств\w*)\b','conflict':r'\b(?:conflit\w*|escalade\w*|konflikt\w*|eskalation\w*|conflicto\w*|escalada\w*|конфликт\w*|эскалаци\w*)\b','legality':r'\b(?:illégal\w*|violation\w*|rechtswidrig\w*|verstoß\w*|ilegal\w*|violación\w*|нарушени\w*)\b','negotiation':r'\b(?:négociation\w*|cessez-le-feu|verhandlung\w*|waffenruhe|negociación\w*|alto el fuego|переговор\w*|перемири\w*)\b'}
def media(data,asof):
 rows={}; cut=asof-dt.timedelta(days=29);start=asof-dt.timedelta(days=59)
 for p in sorted(data.glob('media-*.json')):
  for r in c.load(p,[]):
   d=c.date(r.get('date'));url=c.safe_url(r.get('url',''));title=r.get('title','');query=r.get('topic','')
   if not d or not url or not title or not query or not start.isoformat()<=d<=asof.isoformat():continue
   for q in query.split('; '):
    key=(q,url)
    if key not in rows or d<rows[key]['date']:rows[key]={**r,'date':d,'url':url}
 groups=defaultdict(Counter);samples=defaultdict(list)
 for (q,url),r in rows.items():
  # Stable query, domain and declared language stratum, unknown kept separate.
  k=(q,c.host(url),r.get('language') or 'неустановен','recent' if r['date']>=cut.isoformat() else 'previous');groups[k]['n']+=1
  for frame,(_,pattern) in s.FRAMES.items():
   if re.search(pattern+'|'+EXTRA[frame],r['title'],re.I):
    groups[k][frame]+=1
    if len(samples[(k,frame)])<3:samples[(k,frame)].append({'title':r['title'],'url':url,'date':r['date']})
 out=[]
 for q,domain,lang in sorted({k[:3] for k in groups}):
  a=groups[(q,domain,lang,'previous')];b=groups[(q,domain,lang,'recent')]
  if min(a['n'],b['n'])<20:continue
  for frame,(label,_) in s.FRAMES.items():
   delta=100*(b[frame]/b['n']-a[frame]/a['n'])
   if abs(delta)>=15:out.append({'query':q,'domain':domain,'language':lang,'frame':label,'delta_pp':round(delta,1),'previous_n':a['n'],'recent_n':b['n'],'examples':samples[((q,domain,lang,'recent'),frame)],'status':'Терминологичен сигнал · не оценка на ориентация'})
 return {'total_query_url_pairs':len(rows),'signals':sorted(out,key=lambda x:abs(x['delta_pp']),reverse=True)[:200]}

def forecasts(data,countries,asof):
 a=c.load(data/'alignment.json',{});first=c.date(a.get('first_date'));last=c.date(a.get('last_date'));out=[]
 if not first or not last:return out
 end=min(int(last[:4])-1,asof.year-1);start=int(first[:4])+1;by=defaultdict(dict)
 for r in a.get('rows',[]):
  y,n,k=r.get('year'),r.get('n'),r.get('matched');iso=r.get('iso3')
  if iso in countries and iso!='BGR' and isinstance(y,int) and start<=y<=end and isinstance(n,int) and isinstance(k,int) and n>=30 and 0<=k<=n:by[iso][y]=(k,n)
 for iso,ys in by.items():
  def rate(y):k,n=ys[y];return 100*k/n
  def model(y):return 100*sum(ys[t][0] for t in range(y-3,y))/sum(ys[t][1] for t in range(y-3,y))
  ev=[(y,abs(rate(y)-model(y)),abs(rate(y)-rate(y-1))) for y in sorted(ys) if all(t in ys for t in range(y-3,y))]
  if len(ev)<13 or not all(y in ys for y in range(end-2,end+1)):continue
  train=ev[:-5];test=ev[-5:];mae=statistics.mean(x[1] for x in test);base=statistics.mean(x[2] for x in test);train_win=statistics.mean(x[1] for x in train)<statistics.mean(x[2] for x in train);err=sorted(x[1] for x in train);band=err[math.ceil(.8*len(err))-1];coverage=sum(x[1]<=band for x in test);v=model(end+1);valid=train_win and mae<base and end+1>=asof.year and coverage>=4
  out.append({'iso3':iso,'target_year':end+1,'training_years':[x[0] for x in train],'holdout_years':[x[0] for x in test],'holdout_mae':round(mae,2),'baseline_mae':round(base,2),'holdout_covered':coverage,'holdout_n':5,'estimate':round(v,1) if valid else None,'range':[round(max(0,v-band),1),round(min(100,v+band),1)] if valid else None,'status':'Ретроспективна оценка · не политическа прогноза' if valid else 'Потисната · критерии за качество/актуалност','source':a.get('source','')})
 return out

def build(data,countries,asof=None):
 asof=asof or dt.date.today();reg=g.registry(data,countries);votes=vote_detail(data,countries,asof);legal=law(data,asof);m=media(data,asof);f=forecasts(data,countries,asof);claims=[]
 for p in sorted(data.glob('position-doc-*.json')):
  for r in c.load(p,[]):
   if c.date(r.get('date'))>asof.isoformat():continue
   for x in r.get('claims',[]):
    if x.get('language') in ('fr','de','es'):claims.append({'iso3':r.get('iso3'),'title':r.get('title'),'url':r.get('url'),'date':r.get('date'),**x})
 result={'version':'7.0','asof':asof.isoformat(),'registry':reg,'votes':votes,'legal':legal,'media':m,'forecasts':f,'multilingual':claims[:1000]};c.save(data/'research'/'index.json',result);return result
