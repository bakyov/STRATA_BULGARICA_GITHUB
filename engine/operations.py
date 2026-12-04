"""Operational checks, documented IPU API index and evidence coverage (no invented scores)."""
import datetime as dt, re, statistics
from collections import Counter, defaultdict
from urllib.parse import urlencode
import collect as c

ROTATION=('news','positions','politics','history','global','legal','votes','national','trade','speeches')
IPU='https://api.data.ipu.org/v1/'

def next_mode(state):
    n=int(state.get('rotation',0)); state['rotation']=n+1
    return ROTATION[n%len(ROTATION)]

def ipu_rows(payload,kind,countries,asof):
    if not isinstance(payload,dict) or not isinstance(payload.get('data'),list): raise ValueError('IPU: expected JSON:API collection')
    by={v['iso2']:k for k,v in countries.items()}; out=[]; seen=set()
    patterns={'countries':r'[A-Z]{2}','parliaments':r'[A-Z]{2}','chambers':r'[A-Z]{2}-[A-Z0-9]+','elections':r'[A-Z]{2}-[A-Z0-9]+-E\d{8}'}
    for r in payload['data']:
        if not isinstance(r,dict):continue
        ident=r.get('id'); attrs=r.get('attributes') or {}
        field={'countries':'country_code','parliaments':'parliament_code','chambers':'chamber_code','elections':'election_code'}[kind]
        code=attrs.get(field,ident)
        if not isinstance(code,str) or not re.fullmatch(patterns[kind],code) or code[:2] not in by or code in seen:continue
        seen.add(code); iso=by[code[:2]]
        # Only the documented identifier is required. Do not infer actual election date from code.
        title={'countries':'Държава','parliaments':'Парламент','chambers':'Камара','elections':'Изборен запис'}[kind]+' · '+countries[iso]['name']+' · '+code
        out.append(dict(id='ipu:'+kind+':'+code,iso3=iso,country=countries[iso]['name'],title=title,url=IPU+kind+'/'+code,source='IPU Parline',kind='Парламентарен индекс · '+kind,status='Индекс от API · резултати/дати не са установени',code=code,entity=kind,observed=asof.isoformat()))
    if payload['data'] and not out:raise ValueError('IPU: nonempty page but no recognized country/entity identifiers')
    return out

def collect_ipu(state,countries):
    st=state.setdefault('ipu',{}); kinds=('countries','parliaments','chambers','elections'); i=st.get('next',0)%len(kinds);kind=kinds[i];pages=st.setdefault('pages',{}); page=pages.get(kind,1)
    st['next']=i+1
    payload=c.api(IPU+kind,{'page[size]':50,'page[number]':page}); rows=ipu_rows(payload,kind,countries,dt.date.today())
    # Persist immutable entity identifiers; observation date belongs to task checkpoint, not each record revision.
    for r in rows:r.pop('observed',None)
    n=c.merge('ipu-'+kind,rows); pages[kind]=page+1 if len(payload['data'])==50 else 1
    return n

def review_items(data,annotations,asof):
    """Accept only dated, attributable reviews bound to unchanged document hashes."""
    docs={}
    for p in sorted(data.glob('position-doc-*.json')):
        for r in c.load(p,[]):
            if r.get('url') and r.get('body_sha256'):docs[r['url']]=r['body_sha256']
    out=[];seen=set()
    for r in annotations:
        if not isinstance(r,dict):continue
        u=c.safe_url(r.get('url',''));h=r.get('sha256');d=c.date(r.get('date'));key=(u,h,r.get('dimension'),r.get('reviewer'),d)
        if not u or not isinstance(h,str) or not re.fullmatch(r'[0-9a-f]{64}',h) or docs.get(u)!=h or not d or d>asof.isoformat() or key in seen:continue
        if r.get('dimension') not in ('legal','semantics') or r.get('verdict') not in ('confirmed','rejected','uncertain'):continue
        if not all(isinstance(r.get(k),str) and r[k].strip() for k in ('reviewer','rationale')):continue
        refs=r.get('evidence',[])
        if not isinstance(refs,list) or not refs or not all(isinstance(x,str) and c.safe_url(x) for x in refs):continue
        seen.add(key);out.append({k:r[k] for k in ('url','sha256','date','dimension','verdict','reviewer','rationale','evidence')})
    return out

def forecast_audit(registry,asof):
    """Compare predeclared binary forecasts with past resolved events in same family only."""
    valid=[];seen=set()
    for r in registry:
        if not isinstance(r,dict):continue
        ident=r.get('id');family=r.get('family');p=r.get('probability');y=r.get('outcome');issued=c.date(r.get('issued'));due=c.date(r.get('due'));resolved=c.date(r.get('resolved'))
        if not isinstance(ident,str) or ident in seen or not isinstance(family,str) or not family.strip() or type(p) not in (int,float) or not 0<=p<=1 or type(y) is not int or y not in (0,1):continue
        if not issued or not due or not resolved or not issued<due<=resolved<=asof.isoformat() or not c.safe_url(r.get('outcome_source','')) or not c.safe_url(r.get('source','')) or not r.get('resolution_rule') or not r.get('question'):continue
        seen.add(ident);valid.append(r)
    pairs=defaultdict(list)
    for r in sorted(valid,key=lambda x:x['issued']):
        past=[x['outcome'] for x in valid if x['family']==r['family'] and x['resolved']<r['issued']]
        if len(past)<10:continue
        base=(sum(past)+1)/(len(past)+2);y=r['outcome'];pairs[r['family']].append(((r['probability']-y)**2,(base-y)**2))
    return [{'family':k,'n':len(v),'brier':round(statistics.mean(x[0] for x in v),4),'baseline':round(statistics.mean(x[1] for x in v),4),'status':'Предварителна проверка; независима регистрация и представителност не са удостоверени'} for k,v in sorted(pairs.items())]

def build(data,countries,state,asof=None):
    asof=asof or dt.date.today(); research=c.load(data/'research/index.json',{});decision=c.load(data/'decision/index.json',{});strategic=c.load(data/'strategic.json',{});registry={r['iso3']:r for r in research.get('registry',[])};vectors={r['iso3']:r for r in strategic.get('vectors',[])};cov={};ipu=defaultdict(set);wb=defaultdict(set);docs=Counter()
    for p in sorted(data.glob('ipu-*.json')):
        for r in c.load(p,[]):ipu[r['iso3']].add(r['entity'])
    for p in sorted(data.glob('wb-*.json')):
        for r in c.load(p,[]):
            if r.get('value') is not None and r.get('year',9999)<=asof.year:wb[r['iso3']].add(r['indicator'])
    for p in sorted(data.glob('position-doc-*.json')):
        for r in c.load(p,[]):
            if r.get('body_sha256') and c.date(r.get('date')) and r['date']<=asof.isoformat():docs[r.get('iso3')]+=1
    for iso,v in countries.items():
        r=registry.get(iso,{});vec=vectors.get(iso,{});trade=vec.get('trade',{});positions=vec.get('positions',{})
        cov[iso]={'iso3':iso,'country':v['name'],'official_addresses':len(r.get('official',[])),'legacy_addresses':len(r.get('legacy',[])),'source_candidates':len(r.get('candidates',[])),'official_documents':docs[iso],'ipu_entities':sorted(ipu[iso]),'indicators':len(wb[iso]),'vote_axis':bool(vec.get('votes')),'trade_axis':bool(trade.get('latest') and trade['latest'].get('share') is not None),'position_axis':bool(positions.get('count')),'lookup':IPU+'countries/'+v['iso2']}
    annotations=review_items(data,c.load(c.ROOT/'engine/reviews.json',[]),asof);scores=forecast_audit(c.load(c.ROOT/'engine/forecast_registry.json',[]),asof)
    # Green requires deployment evidence, real source data and scientific validation, not just code.
    counts={'GLOBAL':sum(bool(x['official_addresses'] and x['official_documents']) for x in cov.values()),'VECTORS':sum(x['vote_axis'] and x['trade_axis'] and x['position_axis'] for x in cov.values()),'SEMANTICS':len(decision.get('semantics',{}).get('comparisons',[])),'LEGAL REASONING':len(research.get('legal',[])),'MEDIA':research.get('media',{}).get('total_query_url_pairs',0),'POLITICAL RADAR':len(decision.get('politics',{}).get('events',[])),'FORESIGHT':sum(x['n'] for x in scores)}
    readiness=[{'module':k,'count':v,'status':'needs_validation' if v else 'no_data','reason':'Налични записи; онлайн изпълнение и независима валидация не са удостоверени.' if v else 'Няма достатъчно реални записи за този критерий.'} for k,v in counts.items()]
    result={'version':'9.0','asof':asof.isoformat(),'countries':list(cov.values()),'readiness':readiness,'reviews':annotations,'forecast_audit':scores,'tasks':state.get('tasks',{}),'next_mode':ROTATION[state.get('rotation',0)%len(ROTATION)],'sources':{'ipu':'https://data.ipu.org/data-tools/api/','governance':'https://www.worldbank.org/en/publication/worldwide-governance-indicators'}}
    c.save(data/'operations/index.json',result);return result
