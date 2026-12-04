"""Deterministic, evidence-first analytical layer. No network, LLM or invented scores."""
import datetime as dt
import math
import re
from collections import defaultdict, Counter
from urllib.parse import urlsplit
import collect as c

TOPICS={
 'security':('Сигурност и отбрана',r'\b(nato|defen[cs]e|military|security|armed forces|нато|отбрана|сигурност|воен\w*)\b'),
 'eu':('Европейска интеграция',r'\b(european union|eu accession|enlargement|schengen|европейски\w* съюз|разширяване|шенген|евроинтеграция)\b'),
 'trade':('Икономика и търговия',r'\b(trade|investment|tariff\w*|economic|economy|търгов\w*|инвестици\w*|иконом\w*|мит\w*)\b'),
 'energy':('Енергетика',r'\b(energy|gas supply|nuclear power|electricity|енерг\w*|газов\w*|електроенерг\w*)\b'),
 'law':('Международно право',r'\b(international law|treaty|ratification|international court|sanction\w*|международно право|договор\w*|ратификац\w*|санкци\w*)\b'),
 'rights':('Права на човека',r'\b(human rights|refugee\w*|asylum|правата? на човека|бежан\w*|убежище)\b'),
 'diplomacy':('Дипломация',r'\b(diplomac\w*|bilateral|foreign minister|ambassador|диплома\w*|двустран\w*|посланик\w*|външн\w* минист\w*)\b'),
}
BG=re.compile(r'\b(bulgaria|bulgarian\w*|българия|българск\w*)\b',re.I)
DERIVED={'manifest.json','coverage.json','alignment.json','intelligence.json','leadership-history.json'}

def wilson(k,n):
    if n<=0:return None
    z=1.96;p=k/n; den=1+z*z/n; mid=(p+z*z/(2*n))/den
    half=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return [round(100*max(0,mid-half),1),round(100*min(1,mid+half),1)]

def compare_votes(alignment,countries,min_n=30,threshold=15):
    """Use three full calendar years on each side; never compare a partial year to a full one."""
    last=c.date(alignment.get('last_date','')); first=c.date(alignment.get('first_date',''))
    if not first or not last:return [],None
    # A year is complete only if the published dataset has reached the next calendar year.
    end=int(last[:4])-1; start=end-5; split=end-2
    periods=[[start,split-1],[split,end]]
    if first>f'{start}-01-01':return [],periods
    groups=defaultdict(dict)
    for r in alignment.get('rows',[]):
        iso=r.get('iso3');y=r.get('year');n=r.get('n');k=r.get('matched')
        if iso in countries and iso!='BGR' and isinstance(y,int) and isinstance(n,int) and isinstance(k,int) and 0<=k<=n and n>0:
            groups[iso][y]=(k,n)
    out=[]
    for iso,yr in groups.items():
        cells=[]
        for a,b in periods:
            observed=[y for y in range(a,b+1) if y in yr]
            k=sum(yr[y][0] for y in observed);n=sum(yr[y][1] for y in observed)
            cells.append(dict(start=a,end=b,years=observed,matched=k,n=n,score=round(100*k/n,1) if n else None,interval=wilson(k,n)))
        p,q=cells; eligible=all(x['n']>=min_n and len(x['years'])==3 for x in cells)
        delta=round(q['score']-p['score'],1) if eligible else None
        direction='insufficient' if delta is None else 'increase' if delta>=threshold else 'decrease' if delta<=-threshold else 'stable'
        out.append(dict(iso3=iso,country=countries[iso]['name'],baseline=p,recent=q,delta=delta,direction=direction,source=alignment.get('source',''),evidence=[f'votes-{y}.json' for y in range(start,end+1)]))
    return sorted(out,key=lambda r:(r['delta'] is None,-abs(r['delta'] or 0),r['country'])),periods

def topics_for(title):return [k for k,(_,pattern) in TOPICS.items() if re.search(pattern,title,re.I)]

def scan(data,asof):
    """Metadata triage only. Separate official discovery from secondary media and legacy indexes."""
    recent=asof-dt.timedelta(days=30); items={}; undated=0
    for p in sorted(data.glob('*.json')):
        if not p.name.startswith(('feed-','media-','legal-','national-')):continue
        for r in c.load(p,[]):
            title=r.get('title','');url=c.safe_url(r.get('url','')); tags=topics_for(title)
            if not title or not url or not tags:continue
            date=c.date(r.get('date','')); direct=bool(BG.search(title)) or r.get('country')=='България' and not p.name.startswith('media-')
            if not date:undated+=int(direct);continue
            if not recent.isoformat()<=date<=asof.isoformat():continue
            channel='media' if p.name.startswith('media-') else 'official_index'
            candidate=dict(id=r['id'],title=title,url=url,source=r.get('source',''),date=date,topics=tags,channel=channel,bg_related=direct,date_basis='Наблюдение от GDELT' if channel=='media' else 'Дата от източника',status='Тематичен кандидат · заглавие, не установена позиция')
            key=(url,channel)
            if key not in items or date>items[key]['date']:items[key]=candidate
    rows=sorted(items.values(),key=lambda x:(x['date'],x['id']),reverse=True)
    counts={k:{'label':label,'official_index':0,'media':0,'bg_related':0} for k,(label,_) in TOPICS.items()}
    for r in rows:
        for tag in r['topics']:
            counts[tag][r['channel']]+=1;counts[tag]['bg_related']+=int(r['bg_related'])
    return {'window_start':recent.isoformat(),'window_end':asof.isoformat(),'counts':counts,'total':len(rows),'undated_bg_candidates':undated,'items':rows[:500],'truncated':max(0,len(rows)-500)}

def political_changes(data):
    """Compare observed snapshots, not claimed appointment dates."""
    snapshots=c.load(data/'leadership-history.json',[]); out=[]
    for a,b in zip(snapshots,snapshots[1:]):
        def groups(s):
            g=defaultdict(dict)
            for r in s['rows']:g[(r['iso3'],r['note'])][r['url']]=r['title']
            return g
        x,y=groups(a),groups(b)
        # Do not infer a change from a missing response/office.
        for iso,office in sorted(x.keys()&y.keys()):
            old,new=x[(iso,office)],y[(iso,office)]
            if old.keys()!=new.keys():out.append(dict(iso3=iso,office=office,previous=old,current=new,observed_from=a['observed'],observed_to=b['observed'],status='Промяна в данните на Wikidata · непотвърдена от официален източник'))
    return out[-300:][::-1]

def snapshot_leaders(rows,data):
    path=data/'leadership-history.json'; hist=c.load(path,[])
    clean=sorted([{k:r[k] for k in ('iso3','note','url','title')} for r in rows],key=lambda x:(x['iso3'],x['note'],x['url']))
    if not clean:return
    if hist and hist[-1]['rows']==clean:return
    hist.append({'observed':c.now(),'rows':clean});c.save(path,hist[-40:])

def build(data,countries,state,asof=None):
    asof=asof or dt.datetime.now(dt.timezone.utc).date();a=c.load(data/'alignment.json',{'rows':[]})
    votes,periods=compare_votes(a,countries);signals=scan(data,asof);changes=political_changes(data)
    alerts=[]
    for r in votes:
        if r['direction'] in ('increase','decrease'):
            alerts.append({'kind':'votes','title':r['country'],'detail':f"Промяна на дела съвпадащи гласове: {r['delta']:+.1f} пр.п.",'status':'Наблюдение · не доказва обща политическа преориентация','iso3':r['iso3']})
    for r in changes[:30]:alerts.append({'kind':'politics','title':countries.get(r['iso3'],{}).get('name',r['iso3']),'detail':r['office'],'status':r['status'],'iso3':r['iso3']})
    errors=[{'task':k,'error':v.get('error',''),'last_attempt':v.get('last_attempt',''),'retry_after':v.get('retry_after','')} for k,v in state.get('tasks',{}).items() if v.get('status')=='error']
    scenarios=[{'id':'vote','title':'Проверка за устойчиво сближаване или отдалечаване','trigger':'Промяна ≥15 пр.п. в дела съвпадащи гласове, при ≥30 общи гласа във всеки тригодишен период и данни за всички шест години.','check':'Съпостави едни и същи теми; провери обяснения на гласуването, официални позиции и двустранни действия.','counter':'Различен тематичен състав на резолюциите, ограничена извадка или еднократно събитие.','state':'Има кандидати за проверка' if any(r['direction'] in ('increase','decrease') for r in votes) else 'Няма установен сигнал или липсват данни'}, {'id':'leadership','title':'Потенциална промяна на политическия контекст','trigger':'Разлика между две наблюдавани непразни версии на ръководството за една и съща длъжност.','check':'Потвърди назначение/избор с официален акт; провери коалиционно споразумение и програма.','counter':'Редакция или закъснение в Wikidata, временно изпълнение на длъжност.','state':'Има кандидати за проверка' if changes else 'Няма установен сигнал или липсват данни'}]
    result={'version':'3.0','built':c.now(),'asof':asof.isoformat(),'vote_source':a.get('source'),'vote_first':a.get('first_date'),'vote_last':a.get('last_date'),'periods':periods,'vote_vectors':votes,'signals':signals,'leadership_changes':changes,'alerts':alerts,'scenarios':scenarios,'source_errors':errors,'method':{'vote_min_n':30,'vote_delta_threshold_pp':15,'interval':'Wilson 95% – описателен ориентир; гласуванията не са независима случайна извадка.','limits':'Тематична класификация по заглавие, само български и английски. Няма правна квалификация, оценка на медийна ориентация или вероятности за бъдещи събития.'}}
    c.save(data/'intelligence.json',result);return result
