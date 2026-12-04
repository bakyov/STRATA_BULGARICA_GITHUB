"""Additional bounded adapters. All results are metadata or explicitly derived evidence."""
import datetime as dt, re, json, csv, io, os, tempfile, hashlib
from urllib.parse import urljoin,urlsplit,urlencode,parse_qs
from pathlib import Path
import collect as c
UN_RECORD='https://digitallibrary.un.org/record/4060887'

def legal_rows(raw,source):
    p=c.Anchors(); p.feed(raw.decode('utf-8','replace')); out={}
    for href,title in p.links:
        url=c.safe_url(urljoin(source['url'],href)); u=urlsplit(url)
        if not url or c.host(url)!=c.host(source['url']) or not re.search(source['pattern'],u.path,re.I): continue
        if len(title)<5 or title.lower() in ('read more','view case','learn more','details','more information'): continue
        if source.get('query_required') and not re.search(source['query_required'],u.query,re.I): continue
        row=dict(id='legal:'+c.uid(url),title=title,url=url,source=source['name'],country='',date='',kind=source['kind'],status='Официален индекс · правният ефект не е оценен',note='')
        if row['id'] not in out or len(title)>len(out[row['id']]['title']):out[row['id']]=row
    return list(out.values())

def legal_index(source):
    if not c.robots_allowed(source['url']):raise ValueError('robots.txt disallows access')
    rows=legal_rows(c.get(source['url']),source)
    if not rows:raise ValueError('No matching links; review source/adapter')
    return c.merge('legal-'+source['id'],rows)

def gdelt_rows(payload,query):
    if not isinstance(payload.get('articles'),list):raise ValueError('Unexpected GDELT response')
    out=[]
    for x in payload['articles']:
        url=c.safe_url(x.get('url','')); title=c.text(x.get('title','')); seen=x.get('seendate','')
        if not url or not title:continue
        date=''
        try:date=dt.datetime.strptime(seen,'%Y%m%dT%H%M%SZ').date().isoformat()
        except ValueError:pass
        out.append(dict(id='media:'+c.uid(url),title=title,url=url,source=x.get('domain') or c.host(url),country=x.get('sourcecountry',''),date=date,kind='Медиен сигнал',status='GDELT · откриване, не потвърден факт',note='Датата е на наблюдението от GDELT; държавата е на медията, не на събитието.',topic=query,language=x.get('language','')))
    return out

def media(query,slug):
    payload=c.api('https://api.gdeltproject.org/api/v2/doc/doc',{'query':query,'mode':'artlist','format':'json','maxrecords':250,'timespan':'3d','sort':'DateDesc'})
    rows=gdelt_rows(payload,query); groups={}
    for r in rows:groups.setdefault((r['date'] or 'unknown')[:7],[]).append(r)
    return sum(c.merge('media-'+month,rs) for month,rs in groups.items())

def sparql(endpoint,query):
    # No user or model-generated arbitrary query; templates are fixed in the source.
    return c.api(endpoint,{'query':query,'format':'json'})['results']['bindings']
def val(row,key):return row.get(key,{}).get('value','')

def cellar_query(year,offset):
    return '''PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
SELECT DISTINCT ?celex ?date WHERE {
 ?work cdm:resource_legal_id_celex ?celex ; cdm:work_date_document ?date .
 FILTER(STRSTARTS(STR(?celex), "2"))
 FILTER(?date >= "%d-01-01"^^xsd:date && ?date < "%d-01-01"^^xsd:date)
} ORDER BY ?celex ?date LIMIT 250 OFFSET %d'''%(year,year+1,offset)

def cellar_rows(bindings):
    rows=[]
    for r in bindings:
        celex=val(r,'celex'); date=c.date(val(r,'date'))
        if not re.fullmatch(r'2[0-9]{4}[A-Z0-9()_-]+',celex):continue
        rows.append(dict(id='celex:'+celex,title='CELEX '+celex,url='https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:'+celex,source='EUR-Lex / CELLAR',country='Европейски съюз',date=date,kind='Международни споразумения на ЕС · сектор 2',status='Правни метаданни · проверка на съдържанието',note='Идентификатор на документ; не удостоверява влизане в сила.'))
    return rows

def cellar(state,start):
    y=dt.date.today().year; p=state.setdefault('cellar',{}); current=p.get('year',y); offset=p.get('offset',0)
    rows=sparql('https://publications.europa.eu/webapi/rdf/sparql',cellar_query(current,offset)); n=c.merge('legal-cellar-'+str(current),cellar_rows(rows))
    if len(rows)<250:p.update(year=current-1 if current>start else y,offset=0)
    else:p.update(year=current,offset=offset+250)
    return n

def leaders(countries):
    codes=' '.join('"'+iso+'"' for iso in countries)
    query='''SELECT DISTINCT ?iso ?country ?person ?personLabel ?office WHERE {
 VALUES ?iso { %s }
 ?country wdt:P298 ?iso .
 { ?country wdt:P6 ?person . BIND("Ръководител на правителството" AS ?office) }
 UNION { ?country wdt:P35 ?person . BIND("Държавен глава" AS ?office) }
 SERVICE wikibase:label { bd:serviceParam wikibase:language "bg,en". }
}'''%codes
    bindings=sparql('https://query.wikidata.org/sparql',query); out=[]
    for r in bindings:
        iso=val(r,'iso'); url=val(r,'person'); office=val(r,'office'); name=val(r,'personLabel')
        if iso not in countries or not re.fullmatch(r'https?://www.wikidata.org/entity/Q\d+',url) or not name:continue
        out.append(dict(id='leader:'+iso+':'+c.uid(office+url),title=name,url=url,source='Wikidata',country=countries[iso]['name'],iso3=iso,date='',kind='Държавно ръководство',status='Вторичен източник · изисква официално потвърждение',note=office))
    if not out:raise ValueError('No leadership data')
    old=c.load(c.DATA/'politics-leaders.json',[]); prev={x['id']:x for x in old}; stamp=c.now()
    for r in out:r['first_seen']=prev.get(r['id'],{}).get('first_seen',stamp);r['retrieved']=stamp
    # Replace current snapshot, not append obsolete leaders to current list.
    unique=sorted({r['id']:r for r in out}.values(),key=lambda x:x['id'])
    from intelligence import snapshot_leaders
    snapshot_leaders(unique,c.DATA)
    c.save(c.DATA/'politics-leaders.json',unique);return len(unique)

VOTE_MAP={'Y':'Y','YES':'Y','N':'N','NO':'N','A':'A','ABSTAIN':'A','ABSTENTION':'A'}
def read_votes(f,countries):
    reader=csv.DictReader(f); required={'undl_id','ms_code','ms_vote','date','resolution'}
    if not required.issubset(reader.fieldnames or []):raise ValueError('UN CSV columns unsupported: '+str(reader.fieldnames))
    iso2={v['iso2']:k for k,v in countries.items()}; groups={}; rejected=0; conflicts=0; total=0
    for row in reader:
        total+=1; iso=(row['ms_code'] or '').strip().upper(); iso=iso2.get(iso,iso); v=VOTE_MAP.get((row['ms_vote'] or '').strip().upper()); d=c.date(row['date']); rid=(row['undl_id'] or '').strip(); symbol=(row['resolution'] or '').strip()
        if not rid.isdigit() or not d or not v or not iso:rejected+=1;continue
        rec=groups.setdefault(rid,{'date':d,'symbol':symbol,'votes':{},'conflicts':set()})
        if rec['date']!=d or rec['symbol']!=symbol:raise ValueError('Inconsistent vote event '+rid)
        if iso in rec['conflicts']:continue
        if iso in rec['votes'] and rec['votes'][iso]!=v:rec['votes'].pop(iso);rec['conflicts'].add(iso);conflicts+=1;continue
        rec['votes'][iso]=v
    if not groups or not any('BGR' in r['votes'] for r in groups.values()):raise ValueError('No valid Bulgarian votes; verify codes and dates')
    return groups,{'input_rows':total,'excluded_rows':rejected,'conflicts':conflicts,'events':len(groups)}

def vote_outputs(groups,countries):
    byyear={}; stats={}
    for rid,r in groups.items():
        y=int(r['date'][:4]); votes=r['votes']; bg=votes.get('BGR'); url='https://digitallibrary.un.org/record/'+rid
        byyear.setdefault(y,[]).append(dict(id='unvote:'+rid,title=r['symbol'] or ('UN vote '+rid),url=url,source='UN Digital Library',country='ООН',date=r['date'],kind='Поименно гласуване в ОС на ООН',status='Официални данни · поименно гласуване',note='България: '+(bg or 'няма валиден глас'),votes=votes))
        if not bg:continue
        for iso,v in votes.items():
            if iso=='BGR' or iso not in countries:continue
            cell=stats.setdefault((iso,y),[0,0]);cell[0]+=int(bg==v);cell[1]+=1
    vectors=[]
    for (iso,y),(same,n) in sorted(stats.items()):
        vectors.append(dict(iso3=iso,country=countries[iso]['name'],year=y,matched=same,n=n,score=round(100*same/n,2),source=UN_RECORD))
    return byyear,vectors

def import_votes(path,countries):
    with open(path,encoding='utf-8-sig',newline='') as f:groups,audit=read_votes(f,countries)
    byyear,vectors=vote_outputs(groups,countries)
    for y,rows in byyear.items():c.save(c.DATA/f'votes-{y}.json',sorted(rows,key=lambda x:(x['date'],x['id'])))
    # Delete stale years only after complete successful parse and output.
    for p in c.DATA.glob('votes-*.json'):
        if p.stem[6:].isdigit() and int(p.stem[6:]) not in byyear:p.unlink()
    c.save(c.DATA/'alignment.json',{'method':'exact agreement Y/N/A, joint valid votes only; no policy inference','source':UN_RECORD,'first_date':min(r['date'] for r in groups.values()),'last_date':max(r['date'] for r in groups.values()),'audit':audit,'rows':vectors})
    return len(groups)

def discover_un_csv():
    if not c.robots_allowed(UN_RECORD):raise ValueError('UN record blocks automated access; use manual CSV import')
    p=c.Anchors();p.feed(c.get(UN_RECORD).decode('utf-8','replace')); urls=[]
    for href,_ in p.links:
        url=urljoin(UN_RECORD,href)
        if c.host(url)=='digitallibrary.un.org' and re.search(r'votes_ga\.csv$',urlsplit(url).path,re.I):urls.append(url)
    if not urls:raise ValueError('CSV link not found; download from UN record and import manually')
    return sorted(set(urls))[-1]

def un_auto(state,countries):
    url=discover_un_csv()
    if not c.robots_allowed(url):raise ValueError('CSV access disallowed; manual import required')
    from urllib.request import urlopen,Request
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'votes.csv'; total=0
        with urlopen(Request(url,headers={'User-Agent':c.AGENT}),timeout=60) as r,path.open('wb') as f:
            while True:
                c.check_deadline(); chunk=r.read(1024*1024)
                if not chunk:break
                total+=len(chunk)
                if total>750_000_000:raise ValueError('UN CSV exceeds 750 MB limit')
                f.write(chunk)
        with path.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
        if state.get('un_csv_sha256')==digest and (c.DATA/'alignment.json').exists():return 0
        n=import_votes(path,countries)
    state['un_csv_url']=url;state['un_csv_sha256']=digest;return n

class TableRows(c.HTMLParser):
    def __init__(self):super().__init__(convert_charrefs=True);self.rows=[];self.row=None;self.cell=None
    def handle_starttag(self,tag,attrs):
        if tag=='tr':self.row=[]
        elif tag in ('td','th') and self.row is not None:self.cell=[]
    def handle_data(self,d):
        if self.cell is not None:self.cell.append(d)
    def handle_endtag(self,tag):
        if tag in ('td','th') and self.cell is not None and self.row is not None:self.row.append(c.text(' '.join(self.cell)));self.cell=None
        elif tag=='tr' and self.row is not None:self.rows.append(self.row);self.row=None;self.cell=None

def election_rows(raw,url):
    p=TableRows();p.feed(raw.decode('utf-8','replace'));out=[]
    for r in p.rows:
        if len(r)!=6:continue
        country,region,typ,note,d,status=r
        if not c.date(d) or status.lower() not in ('past','upcoming'):continue
        out.append(dict(id='election:'+c.uid(country+'|'+typ+'|'+d+'|'+note),title=country+' · '+typ,url=url,source='International IDEA',country=country,date=d,kind='Изборен календар',status='Вторичен календар · '+status,note=note+' | Датата може да е ориентировъчна; сверете с националната избирателна комисия.'))
    return out

def elections():
    url='https://www.idea.int/democracytracker/elections-list'
    if not c.robots_allowed(url):raise ValueError('robots.txt disallows access')
    rows=election_rows(c.get(url),url)
    if not rows:raise ValueError('No election rows parsed')
    n=c.merge('politics-elections',rows)
    c.save(c.DATA/'decision'/'election-current.json',{'observed':c.now(),'rows':rows})
    return n

def registered_documents(source):
    """Only same-host public PDF links. Generic navigation is never evidence."""
    url=source['url']
    if not c.robots_allowed(url):raise ValueError('robots.txt disallows access')
    p=c.Anchors();p.feed(c.get(url).decode('utf-8','replace'));out={}
    for href,title in p.links:
        u=c.safe_url(urljoin(url,href)); path=urlsplit(u).path
        if not u or c.host(u)!=c.host(url) or not path.lower().endswith('.pdf'):continue
        title=title if len(title)>=8 else path.rsplit('/',1)[-1]
        out[u]=dict(id='doc:'+c.uid(u),title=title,url=u,source=source['name'],country=source.get('country',''),date='',kind='Официален документ · кандидат',status='Намерена връзка · съдържанието не е проверено',note='Страница източник: '+url)
    if not out:raise ValueError('No same-host PDF links found; specific adapter needed')
    return c.merge('national-'+c.uid(url),list(out.values()))

def coverage(countries):
    profiles={iso:dict(iso3=iso,country=v['name'],legacy=0,documents=0,indicators={},leaders=[],votes_years=0,sources=[]) for iso,v in countries.items()}
    byname={v['name']:k for k,v in countries.items()}
    for alias,iso in [('САЩ','USA'),('Великобритания','GBR'),('Чехия','CZE'),('Южна Корея','KOR'),('Русия','RUS')]:
        if iso in countries:byname[alias]=iso
    for p in c.DATA.glob('*.json'):
        if p.name in ('manifest.json','alignment.json','coverage.json','intelligence.json','leadership-history.json','positions.json','strategic.json') or p.name.startswith('votes-'):continue
        for r in c.load(p,[]):
            iso=r.get('iso3') or byname.get(r.get('country','')); profile=profiles.get(iso)
            if not profile:continue
            if p.name=='legacy.json':profile['legacy']+=1
            elif p.name.startswith('wb-'):
                code=r['indicator'];prev=profile['indicators'].get(code)
                if prev is None or r['year']>prev['year']:profile['indicators'][code]={k:r[k] for k in ('title','year','value','url')}
            elif p.name=='politics-leaders.json':profile['leaders'].append({k:r[k] for k in ('title','url','note','retrieved')})
            elif p.name.startswith(('feed-','national-','legal-')):profile['documents']+=1
    alignment=c.load(c.DATA/'alignment.json',{'rows':[]})
    for r in alignment['rows']:
        if r['iso3'] in profiles:profiles[r['iso3']]['votes_years']+=1
    for src in c.load(c.ROOT/'engine/source_registry.json',[]):
        iso=byname.get(src.get('country',''))
        if iso and c.safe_url(src.get('url','')):profiles[iso]['sources'].append({'title':src['name'],'url':src['url']})
    c.save(c.DATA/'coverage.json',{'built':c.now(),'profiles':list(profiles.values())})
