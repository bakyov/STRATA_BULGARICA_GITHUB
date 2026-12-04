"""Bounded, resumable public metadata ingestion. No LLM; no automatic policy judgments."""
import sys, argparse, datetime as dt, email.utils, hashlib, json, os, re, time
from pathlib import Path
from urllib.parse import urlencode, urljoin, urlsplit, urlunsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from urllib.robotparser import RobotFileParser
from html.parser import HTMLParser
from xml.etree import ElementTree as ET
ROOT=Path(__file__).resolve().parents[1]; DATA=ROOT/'site/data'; STATE=ROOT/'engine/state.json'
DEADLINE=float('inf')
def check_deadline():
    if time.monotonic()>=DEADLINE:raise TimeoutError('run time budget exhausted; resume next run')
AGENT='ObservaResearchBot/2.0 (public metadata; respectful rate limiting)'; MAX_BYTES=16_000_000

def load(p, default):
    return json.loads(p.read_text(encoding='utf-8')) if p.exists() else default

def save(p, data):
    p.parent.mkdir(parents=True,exist_ok=True); t=p.with_suffix(p.suffix+'.tmp'); t.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False),encoding='utf-8'); t.replace(p)

def now(): return dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
def uid(s): return hashlib.sha256(s.encode()).hexdigest()[:24]
def safe_url(url):
    p=urlsplit(url); return urlunsplit((p.scheme,p.netloc,p.path,p.query,'')) if p.scheme in ('http','https') and p.netloc and not p.username else ''
def host(url): return (urlsplit(url).hostname or '').removeprefix('www.')
def get(url):
    check_deadline()
    if not safe_url(url): raise ValueError('invalid URL')
    time.sleep(.65)
    with urlopen(Request(url,headers={'User-Agent':AGENT,'Accept':'*/*'}),timeout=25) as r:
        raw=r.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES: raise ValueError('response exceeds limit')
        return raw

def api(url,params): return json.loads(get(url+'?'+urlencode(params)))

def merge(shard,rows):
    path=DATA/(shard+'.json'); old={r['id']:r for r in load(path,[])}; n=0
    for r in rows:
        prev=old.get(r['id']);
        # Preserve earliest observed date for the same GDELT URL within a shard.
        if shard.startswith('media-') and prev and date(prev.get('date')) and date(r.get('date')):
            r['date']=min(date(prev['date']),date(r['date']))
        if 'topic' in r and prev:
            r['topic']='; '.join(sorted(set(r['topic'].split('; ')+prev.get('topic','').split('; '))-{''}))
        core={k:v for k,v in r.items() if k not in ('retrieved','first_seen','previous')}
        if prev and all(prev.get(k)==v for k,v in core.items()): continue
        r['first_seen']=prev.get('first_seen',prev.get('retrieved')) if prev else now(); r['retrieved']=now()
        if prev:
            r['previous']=(prev.get('previous',[])+[{k:v for k,v in prev.items() if k!='previous'}])[-3:]
        old[r['id']]=r; n+=1
    if n: save(path,sorted(old.values(),key=lambda x:x['id']))
    return n

def text(s): return ' '.join((s or '').split())
def date(s):
    if not s: return ''
    try: return email.utils.parsedate_to_datetime(s).date().isoformat()
    except (ValueError,TypeError,OverflowError): pass
    try: return dt.date.fromisoformat(s[:10]).isoformat()
    except ValueError: return ''

def parse_feed(raw, source):
    root=ET.fromstring(raw); rows=[]
    for node in root.iter():
        if node.tag.split('}')[-1] not in ('item','entry'): continue
        fields={}; link=''
        for c in node:
            key=c.tag.split('}')[-1]; val=text(''.join(c.itertext())); fields[key]=val
            if key=='link' and c.get('rel','alternate')=='alternate': link=c.get('href') or val
        link=safe_url(urljoin(source['url'],link)) if link else ''; title=fields.get('title','')
        if not title or not link: continue
        d=date(fields.get('pubDate') or fields.get('published') or fields.get('updated'))
        rows.append(dict(id='feed:'+uid(link),title=title,url=link,source=source['name'],country=source['country'],date=d,kind='Институционална публикация',status='Автоматично открита · заглавие',note=''))
    return rows

class Anchors(HTMLParser):
    def __init__(self): super().__init__(convert_charrefs=True); self.links=[]; self.href=None; self.parts=[]
    def handle_starttag(self,tag,attrs):
        if tag=='a': self.href=dict(attrs).get('href'); self.parts=[]
    def handle_data(self,d):
        if self.href: self.parts.append(d)
    def handle_endtag(self,tag):
        if tag=='a' and self.href: self.links.append((self.href,text(' '.join(self.parts)))); self.href=None

def robots_allowed(url):
    u=urlsplit(url); robots=urlunsplit((u.scheme,u.netloc,'/robots.txt','','')); rp=RobotFileParser(); rp.set_url(robots)
    try: rp.parse(get(robots).decode('utf-8','replace').splitlines())
    except HTTPError as e:
        if e.code in (404,410): return True
        raise
    return rp.can_fetch('ObservaResearchBot',url)

def parse_archive(raw,source):
    parser=Anchors(); parser.feed(raw.decode('utf-8','replace')); rows={}
    for href,title in parser.links:
        url=safe_url(urljoin(source['url'],href)); p=urlsplit(url)
        if not url or host(url)!=host(source['url']) or not re.fullmatch(source['pattern'],p.path) or len(title)<20: continue
        url=urlunsplit((p.scheme,p.netloc,p.path,'',''))
        row=dict(id='html:'+uid(url),title=title,url=url,source=source['name'],country=source['country'],date='',kind='Официална публикация – индекс',status='Автоматично открита · дата за проверка',note='')
        if row['id'] not in rows or len(title)>len(rows[row['id']]['title']): rows[row['id']]=row
    return list(rows.values())

def crossref_rows(items,topic):
    rows=[]
    for x in items:
        doi=x.get('DOI','').lower(); title=text((x.get('title') or [''])[0]); parts=(x.get('published',{}).get('date-parts') or [[]])[0]
        if not doi or not title: continue
        year=parts[0] if parts else None
        authors=[' '.join(filter(None,[a.get('given'),a.get('family')])) for a in x.get('author',[])[:20]]
        rows.append(dict(id='doi:'+doi,title=title,url='https://doi.org/'+doi,source='Crossref',country='',year=year,kind='Научна библиография',status='Метаданни · тематичен кандидат',note='; '.join(authors),journal=(x.get('container-title') or [''])[0],topic=topic))
    return rows

def wb_rows(items,code,label,countries):
    rows=[]
    for x in items:
        iso=x.get('countryiso3code'); value=x.get('value'); year=x.get('date','')
        if iso not in countries or value is None or not str(year).isdigit(): continue
        rows.append(dict(id=f'wb:{iso}:{code}:{year}',title=label,url=f'https://data.worldbank.org/indicator/{code}?locations={countries[iso]["iso2"]}',source='Световна банка',country=countries[iso]['name'],iso3=iso,year=int(year),kind='Статистически показател',status='Публикувана стойност',value=value,indicator=code,note=''))
    return rows

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--mode',choices=['all','news','history','build','legal','politics','votes','national','intelligence','positions','trade','global','scheduled','ipu','speeches'],default='all'); ap.add_argument('--un-csv'); ap.add_argument('--speech-archive'); ap.add_argument('--budget-minutes',type=int,default=18); args=ap.parse_args()
    global DEADLINE
    DEADLINE=time.monotonic()+max(1,args.budget_minutes)*60
    sys.modules['collect']=sys.modules[__name__]
    import advanced as adv
    cfg=load(ROOT/'engine/config.json',{}); state=load(STATE,{'tasks':{},'crossref':{},'wb_next':0}); tasks=state['tasks']; year=dt.date.today().year
    countries={c['iso3']:c for c in load(ROOT/'engine/countries.json',[])}; failures=0; successes=0
    import operations
    import speeches
    scheduled=args.mode=='scheduled'
    if scheduled:
        args.mode=operations.next_mode(state); save(STATE,state); print('scheduled mode:',args.mode,flush=True)
    def run(key,fn):
        nonlocal failures,successes
        if time.monotonic()>=DEADLINE: return
        old=tasks.get(key,{})
        if not (args.un_csv or args.speech_archive) and old.get('retry_after','')>now(): return
        try:
            count=fn(); tasks[key]={'status':'ok','last_attempt':now(),'last_success':now(),'changed':count}; successes+=1; print(key,count,flush=True)
        except Exception as e:
            attempts=old.get('consecutive_errors',0)+1; tasks[key]={**old,'status':'error','last_attempt':now(),'error':str(e)[:400],'consecutive_errors':attempts,'retry_after':(dt.datetime.now(dt.timezone.utc)+dt.timedelta(hours=min(48,2**min(attempts,6)))).isoformat(timespec='seconds')}; failures+=1; print(key,'ERROR',str(e),flush=True)
        save(STATE,state)
    if args.speech_archive:
        run('speeches-manual',lambda:speeches.import_archive(args.speech_archive,countries))
    if args.mode in ('all','speeches') and not args.speech_archive:
        run('speeches-corpus',lambda:speeches.collect(state,countries))
    if args.un_csv:
        run('un-votes-manual',lambda:adv.import_votes(args.un_csv,countries))
    import positions as pos
    import strategic as strategic
    import global_engine
    if args.mode in ('all','global'):
        global_engine.collect_sources(state,run)
    if args.mode in ('all','trade'):
        run('trade-comtrade',lambda:strategic.collect_trade(state,countries))
    if args.mode in ('all','positions'):
        pos.collect(state,run,limit=max(3,min(90,int(cfg.get('position_documents_per_run',30)))))
    if args.mode in ('all','legal'):
        for source in cfg.get('legal_sources',[]):run('legal-'+source['id'],lambda source=source:adv.legal_index(source))
        run('cellar',lambda:adv.cellar(state,cfg['cellar_start_year']))
    if args.mode in ('all','politics','ipu'):
        run('ipu',lambda:operations.collect_ipu(state,countries))
    if args.mode in ('all','politics'):
        run('leaders',lambda:adv.leaders(countries));run('elections',adv.elections)
    def run_un():
        if not cfg.get('un_auto') or args.un_csv:return
        # Weekly after a successful check; errors use backoff.
        last=tasks.get('un-votes',{}).get('last_success','')
        if not last or last[:10] <= (dt.date.today()-dt.timedelta(days=7)).isoformat() or args.mode=='votes':run('un-votes',lambda:adv.un_auto(state,countries))
    if args.mode=='votes':run_un()
    if args.mode in ('all','national'):
        registry=load(ROOT/'engine/source_registry.json',[]); unique={s['url']:s for s in registry if safe_url(s.get('url',''))}; sources=list(unique.values())
        if scheduled or os.getenv('STRATA_PRIORITY_ONLY')=='1':
            import focus
            sources=focus.preferred_sources(sources,countries)
        cursor='national_focus_next' if scheduled or os.getenv('STRATA_PRIORITY_ONLY')=='1' else 'national_next'
        for _ in range(min(5,len(sources))):
            if time.monotonic()>=DEADLINE:break
            idx=state.get(cursor,0)%len(sources); src=sources[idx]; key='national-'+uid(src['url'])
            run(key,lambda src=src:adv.registered_documents(src)); state[cursor]=(idx+1)%len(sources); save(STATE,state)
    if args.mode in ('all','news'):
        for slug,query in cfg.get('media_queries',{}).items():run('media-'+slug,lambda slug=slug,query=query:adv.media(query,slug))
        for s in cfg['feeds']:
            def feed(s=s):
                rows=parse_feed(get(s['url']),s)
                if not rows: raise ValueError('no items parsed')
                return merge('feed-'+s['id'],rows)
            run(s['id'],feed)
        for s in cfg['archives']:
            def archive(s=s):
                if not robots_allowed(s['url']): raise ValueError('robots.txt disallows access')
                rows=parse_archive(get(s['url']),s)
                if not rows: raise ValueError('no article links parsed; review adapter')
                n=merge('feed-'+s['id'],rows)
                if s.get('page_param'):
                    p=state.setdefault('archive_pages',{}).get(s['id'],2); url=s['url']+'?'+urlencode({s['page_param']:p})
                    if robots_allowed(url):
                        older=parse_archive(get(url),s)
                        if older: n+=merge('feed-'+s['id'],older); state['archive_pages'][s['id']]=p+1 if p<500 else 2
                        else: state['archive_pages'][s['id']]=2
                return n
            run(s['id'],archive)
    if args.mode in ('all','history'):
        topics=cfg['crossref_topics']; progress=state['crossref'];
        for _ in range(cfg['crossref_pages_per_run']):
            candidates=[(y,i) for y in range(year,cfg['start_year']-1,-1) for i in range(len(topics)) if not progress.get(f'{y}:{i}',{}).get('done')]
            if not candidates: break
            eligible=[(y,i) for y,i in candidates if tasks.get(f'crossref-{y}:{i}',{}).get('retry_after','')<=now()]
            if not eligible or time.monotonic()>=DEADLINE:break
            y,i=eligible[0]; key=f'{y}:{i}'; q=progress.setdefault(key,{}); topic=topics[i]
            def bibliography():
                # Offset checkpoint survives cursor expiry; bounded sample per topic/year, not exhaustive.
                offset=q.get('offset',0); limit=min(cfg['crossref_rows'],cfg['crossref_max_per_topic_year']-offset)
                msg=api('https://api.crossref.org/works',{'query.bibliographic':topic,'filter':f'from-pub-date:{y}-01-01,until-pub-date:{y}-12-31','rows':limit,'offset':offset})['message']; items=msg['items']
                n=merge(f'crossref-{y}',crossref_rows(items,topic)); q['offset']=offset+len(items); q['done']=len(items)<limit or q['offset']>=cfg['crossref_max_per_topic_year']; return n
            before=failures; run('crossref-'+key,bibliography)
            if failures>before: continue
        # Refresh the latest bibliographic metadata once daily, independent of historical progress.
        day=dt.date.today().isoformat()
        if state.get('recent_day')!=day:
            idx=state.get('recent_topic',0)%len(topics); topic=topics[idx]
            def recent():
                msg=api('https://api.crossref.org/works',{'query.bibliographic':topic,'filter':f'from-pub-date:{year}-01-01,until-pub-date:{year}-12-31','sort':'published','order':'desc','rows':100})['message']
                n=merge(f'crossref-{year}',crossref_rows(msg['items'],topic)); state['recent_day']=day; state['recent_topic']=idx+1; return n
            run('crossref-recent',recent)
        indicators=list(cfg['indicators'].items())
        for _ in range(min(cfg['indicators_per_run'],len(indicators))):
            idx=state['wb_next']%len(indicators); code,label=indicators[idx]
            def worldbank():
                total=0; checkpoints=state.setdefault('wb_pages',{}); page=checkpoints.get(code,1)
                for _ in range(6):
                    response=api(f'https://api.worldbank.org/v2/country/all/indicator/{code}',{'format':'json','date':f'1960:{year}','per_page':1000,'page':page})
                    if not isinstance(response,list) or len(response)!=2 or not isinstance(response[0],dict): raise ValueError('unexpected WB response')
                    rows=wb_rows(response[1] or [],code,label,countries); grouped={}
                    for row in rows: grouped.setdefault(row['iso3'],[]).append(row)
                    for iso,items in grouped.items(): total+=merge('wb-'+iso,items)
                    if page>=int(response[0]['pages']):
                        checkpoints[code]=1; save(STATE,state); break
                    page+=1; checkpoints[code]=page; save(STATE,state)
                return total
            run('wb-'+code,worldbank); state['wb_next']=(idx+1)%len(indicators); save(STATE,state)
    if args.mode=='all':run_un()
    adv.coverage(countries)
    import intelligence as intel
    intel.build(DATA,countries,state)
    pos.build(DATA,state)
    strategic.build(DATA,countries)
    import advisor
    advisor.build(DATA,countries)
    import research
    research.build(DATA,countries)
    import decision
    decision.build(DATA,countries)
    operations.build(DATA,countries,state)
    speeches.build(DATA,countries)
    build(state,cfg,countries)
    print(f'success={successes}, failures={failures}',flush=True)
    if (args.un_csv or args.speech_archive) and failures:raise SystemExit(1)

def build(state,cfg,countries):
    shards=[]
    for p in sorted(DATA.glob('*.json')):
        if p.name in ('manifest.json','alignment.json','coverage.json','intelligence.json','leadership-history.json','positions.json','strategic.json'): continue
        rows=load(p,[]);
        if not isinstance(rows,list):continue
        name=p.stem; kind='Стокова търговия' if name.startswith('trade-') else 'Извлечени официални позиции' if name.startswith('position-doc-') else 'Наследен корпус' if name=='legacy' else 'Научна библиография' if name.startswith('crossref-') else 'Показатели' if name.startswith('wb-') else 'Международно право' if name.startswith('legal-') else 'Медийни сигнали' if name.startswith('media-') else 'Политика и избори' if name.startswith('politics-') else 'Гласувания в ООН' if name.startswith('votes-') else 'Национални документи' if name.startswith('national-') else 'Дипломатически речи · проверен индекс' if name=='speech-index' else 'Официални публикации'
        label=countries.get(name[3:],{}).get('name',name) if kind=='Показатели' else name.replace('crossref-','Crossref · ') if kind=='Научна библиография' else next((s['name'] for s in cfg['feeds']+cfg['archives'] if name=='feed-'+s['id']),name)
        if name.startswith('national-') and rows:label=rows[0]['source']
        if name=='legacy': label='Съществуващ корпус OBSERVA'
        shards.append({'file':p.name,'label':label,'kind':kind,'count':len(rows)})
    save(DATA/'manifest.json',{'built':now(),'shards':shards,'tasks':state['tasks'],'coverage':{'countries_in_registry':len(countries),'bibliography_completed_batches':sum(1 for x in state['crossref'].values() if x.get('done')),'bibliography_target_batches':(dt.date.today().year-cfg['start_year']+1)*len(cfg['crossref_topics']),'configured_indicators':len(cfg['indicators']),'configured_sources':len(cfg['feeds'])+len(cfg['archives'])+len(cfg.get('legal_sources',[]))+len(cfg.get('media_queries',{}))+5}})
if __name__=='__main__': main()
