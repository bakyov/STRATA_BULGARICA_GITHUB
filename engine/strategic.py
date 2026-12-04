"""Independent evidence axes, legal review queue, headline frames and hindcast diagnostics.
No external AI, no synthetic production data, no combined geopolitical score."""
import datetime as dt, math, re, statistics
from collections import defaultdict, Counter
from urllib.parse import urlsplit
import collect as c
import intelligence as intel

TRADE_API='https://comtradeapi.un.org/public/v1/preview/C/A/HS'

def trade_rows(payload,year,flow,countries,world=False):
    rows=payload.get('data')
    if not isinstance(rows,list) or not rows or len(rows)>=500:raise ValueError('Comtrade response empty, invalid or potentially truncated')
    out={}
    for r in rows:
        if str(r.get('reporterCode'))!='100' or str(r.get('period'))!=str(year) or r.get('flowCode')!=flow or r.get('cmdCode')!='TOTAL':raise ValueError('Unexpected trade selection')
        if str(r.get('partner2Code'))!='0' or r.get('customsCode')!='C00' or str(r.get('motCode'))!='0':raise ValueError('Non-total trade breakdown')
        iso='WLD' if str(r.get('partnerCode'))=='0' else r.get('partnerISO')
        if (world and iso!='WLD') or iso not in countries and iso!='WLD':continue
        value=r.get('primaryValue')
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or value<0:continue
        if iso in out:raise ValueError('Duplicate trade partner in aggregate query')
        out[iso]=value
    if not out or world and 'WLD' not in out:raise ValueError('No usable trade records')
    return out

def collect_trade(state,countries):
    """One annual batch per invocation; missing years never become zeros."""
    current=dt.date.today().year-1; s=state.setdefault('trade',{})
    # Alternate recent years with descending historical years; refresh latest every 7 days.
    todo=[y for y in (current,current-1) if s.get('attempted',{}).get(str(y),'')<(dt.date.today()-dt.timedelta(days=7)).isoformat()]
    year=todo[0] if todo else s.get('next_year',current-2)
    if year<2000:
        missing=[y for y in range(current-2,1999,-1) if str(y) not in s.get('checked',{}) and s.get('attempted',{}).get(str(y),'')<(dt.date.today()-dt.timedelta(days=30)).isoformat()]
        if not missing:return 0
        year=missing[0]
    s.setdefault('attempted',{})[str(year)]=dt.date.today().isoformat()
    if not todo and s.get('next_year',current-2)>=2000:s['next_year']=year-1
    values={}
    for flow in ('X','M'):
        args={'period':year,'reporterCode':100,'flowCode':flow,'cmdCode':'TOTAL','partner2Code':0,'customsCode':'C00','motCode':0,'maxRecords':500,'includeDesc':'true'}
        by=trade_rows(c.api(TRADE_API,args),year,flow,countries)
        world=trade_rows(c.api(TRADE_API,{**args,'partnerCode':0}),year,flow,countries,True)
        by.update(world); values[flow]=by
    rows=[]
    for iso in sorted(set(values['X'])|set(values['M'])):
        url=f'https://comtradeplus.un.org/en/trade-statistics?cl=HS&cmd=TOTAL&flow=X%2CM&freq=A&period={year}&reporter=100'
        rows.append(dict(id=f'trade:BGR:{iso}:{year}',iso3=iso,country=countries.get(iso,{}).get('name','Свят'),year=year,title=f'България · стокова търговия · {year}',url=url,source='UN Comtrade',kind='Двустранна стокова търговия',status='Публикувани стойности · текущи USD',note='Липсваща стойност не означава нулев обмен.',exports=values['X'].get(iso),imports=values['M'].get(iso)))
    c.save(c.DATA/f'trade-{year}.json',rows);s.setdefault('checked',{})[str(year)]=dt.date.today().isoformat()
    return len(rows)

def trade_axis(data,asof):
    yrs={}
    for p in sorted(data.glob('trade-*.json')):
        if p.stem[6:].isdigit() and int(p.stem[6:])<asof.year:yrs[int(p.stem[6:])]={r['iso3']:r for r in c.load(p,[])}
    def total(r):
        if not r:return None
        a,b=r.get('exports'),r.get('imports')
        return a+b if a is not None and b is not None else None
    out={}
    for y,rows in sorted(yrs.items()):
        world=total(rows.get('WLD'))
        for iso,r in rows.items():
            if iso=='WLD':continue
            v=total(r); share=round(100*v/world,4) if v is not None and world and 0<=v<=world else None
            out.setdefault(iso,[]).append({'year':y,'exports':r.get('exports'),'imports':r.get('imports'),'share':share,'url':r['url']})
    return out

def position_axis(data,asof):
    """Exact-object candidates only; same publisher/date/stance does not count twice."""
    by=defaultdict(dict)
    for p in sorted(data.glob('position-doc-*.json')):
        for r in c.load(p,[]):
            if not r.get('date') or r['date']>asof.isoformat():continue
            for x in r.get('claims',[]):
                if x.get('object_key') and x.get('stance') in ('support','oppose') and not x.get('truncated'):
                    key=(x['object_key'],r['date'][:4]); iso=r.get('iso3')
                    by[key].setdefault(iso,{})[(r['url'],x['stance'])]={'url':r['url'],'date':r['date'],'stance':x['stance'],'excerpt':x['excerpt']}
    result=defaultdict(list)
    for (obj,year),g in by.items():
        bg=list(g.get('BGR',{}).values()); bs={x['stance'] for x in bg}
        if len(bs)!=1:continue
        for iso,items in g.items():
            vals=list(items.values()); vs={x['stance'] for x in vals}
            if iso in ('BGR',None) or len(vs)!=1:continue
            result[iso].append({'object':obj,'year':year,'relation':'same' if bs==vs else 'different','bg':bg[:3],'other':vals[:3]})
    return result

def vectors(data,countries,asof):
    a=c.load(data/'alignment.json',{}); vote,periods=intel.compare_votes(a,countries); votes={x['iso3']:x for x in vote}; trade=trade_axis(data,asof); pos=position_axis(data,asof); out=[]
    for iso,r in countries.items():
        if iso=='BGR':continue
        ts=trade.get(iso,[]); latest=ts[-1] if ts else None; previous=ts[-2] if len(ts)>1 else None
        delta=None
        if latest and previous and latest['year']==previous['year']+1 and latest['share'] is not None and previous['share'] is not None:delta=round(latest['share']-previous['share'],4)
        ps=pos.get(iso,[])
        out.append({'iso3':iso,'country':r['name'],'votes':votes.get(iso),'trade':{'latest':latest,'previous':previous,'delta_share_pp':delta,'history':ts},'positions':{'count':len(ps),'same':sum(x['relation']=='same' for x in ps),'different':sum(x['relation']=='different' for x in ps),'evidence':ps[:50]}})
    return out,periods

# Explicit references are leads, not verified legal interpretation.
LEGAL_RULES={
 'use_force':('Забрана на силата / самоотбрана','Устав на ООН, чл. 2, т. 4 и чл. 51','https://www.un.org/en/about-us/un-charter/full-text',('self_defence','territorial_integrity'),'Провери приложимата норма, фактите, основанието и позицията на органа.'),
 'charter':('Устав на ООН · изрична препратка','Устав на ООН','https://www.un.org/en/about-us/un-charter/full-text',('un_charter',),'Установи точния член, контекста и характера на позоваването.'),
 'treaties':('Договорно право','Виенска конвенция за правото на договорите','https://legal.un.org/ilc/texts/instruments/english/conventions/1_1_1969.pdf',('treaty',),'Установи договора, страните, влизането в сила, резервите и релевантния член.'),
 'responsibility':('Международна отговорност','Проект на членове на КМП от 2001 г.','https://legal.un.org/ilc/texts/instruments/english/draft_articles/9_6_2001.pdf',('responsibility',),'Разграничи приложимата първична норма, приписването, нарушението и последиците.'),
 'ihl':('Международно хуманитарно право','Женевски конвенции и приложими протоколи','https://ihl-databases.icrc.org/en/ihl-treaties',('ihl',),'Установи вида конфликт, приложим договорен и обичаен режим, факти и адресат.'),
 'recognition':('Признаване','Изисква самостоятелно установяване на приложимите източници','https://legal.un.org/ilc/',('recognition','sovereignty'),'Разграничи признаване на държава, правителство, териториално положение и политическо изявление.'),
}

def legal_queue(data,asof):
    rows=[]; seen=set(); counts=Counter()
    for p in sorted(data.glob('position-doc-*.json')):
        for r in c.load(p,[]):
            if r['url'] in seen or r.get('date','')>asof.isoformat():continue
            seen.add(r['url']); mentions={m['id']:m for m in r.get('legal_mentions',[])}
            for k,(label,norm,url,terms,question) in LEGAL_RULES.items():
                hits=[mentions[t] for t in terms if t in mentions]
                if not hits:continue
                counts[k]+=1;rows.append({'id':c.uid(r['id']+k),'category':label,'title':r['title'],'source':r['url'],'date':r.get('date',''),'publisher':r.get('source',''),'hash':r.get('body_sha256'),'matches':hits,'explicit_references':r.get('explicit_references',[]),'reference':norm,'reference_url':url,'review_question':question,'status':'Кандидат за правен анализ · без правна квалификация'})
    rows.sort(key=lambda r:r['date'],reverse=True)
    indexes=[]
    for p in sorted(data.glob('legal-*.json')):
        entries=c.load(p,[]);indexes.append({'file':p.name,'count':len(entries),'source':entries[0].get('source','') if entries else ''})
    return {'total':len(rows),'items':rows[:500],'counts':dict(counts),'indexes':indexes,'truncated':max(0,len(rows)-500)}

FRAMES={
 'threat':('Заплаха / риск',r'\b(?:threat\w*|risk\w*|заплах\w*|риск\w*)\b'),
 'cooperation':('Сътрудничество',r'\b(?:cooperat\w*|partnership\w*|сътруднич\w*|партньор\w*)\b'),
 'conflict':('Конфликт / ескалация',r'\b(?:conflict\w*|escalat\w*|конфликт\w*|ескалац\w*)\b'),
 'legality':('Законност / нарушение',r'\b(?:illegal\w*|unlawful\w*|violation\w*|незакон\w*|нарушени\w*)\b'),
 'negotiation':('Преговори / деескалация',r'\b(?:negotiat\w*|ceasefire|de[- ]?escalat\w*|преговор\w*|примирие|деескалац\w*)\b'),
}

def media_frames(data,asof):
    rows={}; start=asof-dt.timedelta(days=59); cut=asof-dt.timedelta(days=29)
    for p in sorted(data.glob('media-*.json')):
        for r in c.load(p,[]):
            d=c.date(r.get('date','')); url=c.safe_url(r.get('url','')); title=r.get('title','')
            if not d or not url or not start.isoformat()<=d<=asof.isoformat() or not title:continue
            # Same URL across queries; latest observation retained, not article publication date.
            if url not in rows or d>rows[url]['date']:rows[url]={**r,'date':d,'url':url}
    groups={}; samples=[]; title_groups=defaultdict(set)
    for url,r in rows.items():
        domain=c.host(url); period='recent' if r['date']>=cut.isoformat() else 'previous'; key=(domain,period); g=groups.setdefault(key,{'domain':domain,'period':period,'n':0,'frames':Counter()});g['n']+=1
        norm=re.sub(r'[^\w]+',' ',r['title'].casefold()).strip();title_groups[norm].add(domain)
        tags=[k for k,(_,pattern) in FRAMES.items() if re.search(pattern,r['title'],re.I)]
        g['frames'].update(tags)
        if tags:samples.append({'title':r['title'],'url':url,'domain':domain,'date':r['date'],'frames':tags,'topics':intel.topics_for(r['title'])})
    comparisons=[]
    for domain in sorted({k[0] for k in groups}):
        old=groups.get((domain,'previous'));new=groups.get((domain,'recent'))
        if not old or not new or min(old['n'],new['n'])<20:continue
        for k,(label,_) in FRAMES.items():
            p=100*old['frames'][k]/old['n'];q=100*new['frames'][k]/new['n']
            if abs(q-p)>=15:comparisons.append({'domain':domain,'frame':label,'previous_n':old['n'],'recent_n':new['n'],'previous_pct':round(p,1),'recent_pct':round(q,1),'delta_pp':round(q-p,1)})
    return {'total':len(rows),'periods':{'previous':[start.isoformat(),(cut-dt.timedelta(days=1)).isoformat()],'recent':[cut.isoformat(),asof.isoformat()]},'frames':{k:v[0] for k,v in FRAMES.items()},'groups':sorted(groups.values(),key=lambda g:(g['domain'],g['period'])),'comparisons':comparisons,'samples':sorted(samples,key=lambda r:r['date'],reverse=True)[:500],'same_headline_cross_domain':sum(len(v)>1 for v in title_groups.values()),'limits':'Термини в заглавия на български и английски; датата е наблюдение в GDELT. Извадка от открити публикации, не представителна медийна картина. Няма оценка на проправителствена ориентация, тон или причинност.'}

def forecast(alignment,countries,asof):
    """Walk-forward one-year estimate of UN vote agreement only; compare to persistence."""
    last=c.date(alignment.get('last_date','')); first=c.date(alignment.get('first_date',''))
    if not last or not first:return []
    end=min(int(last[:4])-1,asof.year-1); start=int(first[:4])+1; groups=defaultdict(dict)
    for r in alignment.get('rows',[]):
        y,n,k=r.get('year'),r.get('n'),r.get('matched');iso=r.get('iso3')
        if iso in countries and iso!='BGR' and isinstance(y,int) and start<=y<=end and isinstance(n,int) and isinstance(k,int) and n>=30 and 0<=k<=n:groups[iso][y]=(k,n)
    out=[]
    for iso,years in groups.items():
        def score(y):k,n=years[y];return 100*k/n
        def estimate(y):return 100*sum(years[t][0] for t in range(y-3,y))/sum(years[t][1] for t in range(y-3,y))
        errors=[];baseline=[]
        for y in sorted(years):
            if all(t in years for t in range(y-3,y)):
                errors.append(abs(score(y)-estimate(y)));baseline.append(abs(score(y)-score(y-1)))
        if len(errors)<8 or not all(y in years for y in range(end-2,end+1)):continue
        mae=statistics.mean(errors);bmae=statistics.mean(baseline);v=estimate(end+1)
        # Suppress estimate when not better than persistence. Error band is not probability.
        valid=mae<bmae and end+1>=asof.year; band=sorted(errors)[math.ceil(.8*len(errors))-1]
        out.append({'iso3':iso,'country':countries[iso]['name'],'target_year':end+1,'asof':asof.isoformat(),'n_backtests':len(errors),'mae_pp':round(mae,2),'baseline_mae_pp':round(bmae,2),'estimate':round(v,1) if valid else None,'historical_error_band':[round(max(0,v-band),1),round(min(100,v+band),1)] if valid else None,'status':'Ретроспективна оценка · не прогноза на политическо решение' if valid else ('Потисната · историческият масив е остарял' if end+1<asof.year else 'Потисната · не превъзхожда базовия модел'),'source':alignment.get('source','')})
    return sorted(out,key=lambda r:r['country'])

def scenarios(vectors,media,legal):
    """Rules are research prompts, not event predictions or causal claims."""
    out=[]
    for r in vectors:
        vote=r['votes']; trade=r['trade']; delta=trade['delta_share_pp']; direction=vote.get('direction') if vote else None
        if direction not in ('increase','decrease'):continue
        opposing=delta is not None and abs(delta)>=0.5 and ((delta>0)!=(direction=='increase'))
        out.append({'title':r['country']+' · '+('разнопосочни измерения' if opposing else 'проверка за устойчивост на гласуванията'),'trigger':f"Промяна в гласуванията: {vote['delta']:+.1f} пр.п."+(f"; изменение на дела в търговията: {delta:+.2f} пр.п." if opposing else ''),'if':'Ако различието се запази при следващи сравними резолюции и се потвърди от официални позиции, разгледай възможна промяна на конкретната политика.','against':'Различен състав на резолюциите; еднократен икономически шок; промяна в цените или общия обмен.','next':'Провери тематично сравними резолюции и двустранни актове; не извеждай обща ориентация от търговията.','sources':[vote.get('source','')]+([trade['latest']['url']] if opposing else [])})
    for r in media['comparisons'][:50]:
        out.append({'title':r['domain']+' · '+r['frame'],'trigger':f"Изменение {r['delta_pp']:+.1f} пр.п. в дела заглавия; {r['previous_n']} / {r['recent_n']} наблюдения.",'if':'Ако промяната се повтори при други независими източници по същата тема, провери дали има промяна в публичния дискурс.','against':'Променен подбор на GDELT, повторени агенционни заглавия или единично събитие.','next':'Съпостави пълните текстове и официалните позиции; не приписвай политическа ориентация.','sources':[]})
    return out[:250]

def build(data,countries,asof=None):
    asof=asof or dt.date.today();v,p=vectors(data,countries,asof);l=legal_queue(data,asof);m=media_frames(data,asof);f=forecast(c.load(data/'alignment.json',{}),countries,asof)
    result={'version':'5.0','built':c.now(),'asof':asof.isoformat(),'vectors':v,'vote_periods':p,'legal':l,'media':m,'forecasts':f,'scenarios':scenarios(v,m,l),'coverage':{'votes':sum(x['votes'] is not None and x['votes']['delta'] is not None for x in v),'trade':sum(x['trade']['latest'] is not None for x in v),'positions':sum(x['positions']['count']>0 for x in v),'forecast':sum(x['estimate'] is not None for x in f)},'method':'Независими оси. Търговският обмен не доказва политическо сближаване. Липсващи данни не са нула. Няма общ рейтинг.'}
    c.save(data/'strategic.json',result);return result
