"""Public Funding & Tenders project metadata. Scope: records returned by the
non-H2020 index, not all grants or all nationally managed Erasmus projects.
Never infer Bulgarian involvement from a project's description.
"""
import json, re, time, urllib.parse, urllib.request, collections
API='https://api.tech.ec.europa.eu/search-api/prod/rest/search'
DOCS='https://ec.europa.eu/info/funding-tenders/opportunities/portal/screen/support/apis'
PROGRAMMES={'CERV':'43251589','Erasmus+ (Funding & Tenders)':'43353764','Digital Europe':'43152860'}
BG='20000841'
PAGE=1000
def first(meta,key):
    v=meta.get(key)
    return v[0] if isinstance(v,list) and v else v
def string(meta,key):
    v=first(meta,key)
    return str(v) if isinstance(v,(str,int,float)) else ''
def participant_list(meta):
    v=meta.get('participants')
    if isinstance(v,list) and len(v)==1 and isinstance(v[0],str):v=json.loads(v[0])
    if not isinstance(v,list) or not v or any(not isinstance(x,dict) for x in v):
        raise ValueError('Missing structured participants')
    return v
def country_code(o):
    address=o.get('postalAddress')
    address=address if isinstance(address,dict) else {}
    for value in (o.get('countryCode'),address.get('countryCode'),address.get('country'),address.get('countryAbbreviation')):
        if isinstance(value,dict):
            value=value.get('abbreviation') or value.get('code') or value.get('isoCode')
        if isinstance(value,str):
            code=value.strip().upper()
            if code in ('BG','BGR','BULGARIA','20000841'):return 'BG'
            if re.fullmatch(r'[A-Z]{2}',code):return code
    return ''
def parse_result(row,programme,pid):
    m=row.get('metadata')
    if not isinstance(m,dict):raise ValueError('Missing metadata')
    if string(m,'programId')!=pid:raise ValueError('Programme filter not confirmed')
    ident=string(m,'projectId')
    title=string(m,'title')
    if not re.fullmatch(r'\d{5,20}',ident) or not title:raise ValueError('Missing project identity')
    countries=set(); orgs={}
    for o in participant_list(m):
        code=country_code(o)
        if not code:continue
        if code!='BG':
            countries.add('GR' if code=='EL' else code);continue
        name=o.get('legalName')
        if not isinstance(name,str) or not name.strip():raise ValueError('Bulgarian organisation has no legal name')
        oid=str(o.get('pic') or '')
        role=str(o.get('role') or '').lower()
        key=oid or name.strip()
        org={'id':oid,'name':name.strip(),'role':role,'type':str(o.get('organizationType') or '')[:100] if isinstance(o.get('organizationType'),str) else ''}
        if key not in orgs or role=='coordinator':orgs[key]=org
    if not orgs:raise ValueError('Country filter not confirmed by participant metadata')
    url=row.get('url','')
    u=urllib.parse.urlsplit(url)
    if u.scheme!='https' or u.netloc!='ec.europa.eu' or '/projects-details/' not in u.path or ident not in u.path.split('/'):
        raise ValueError('Invalid official project link')
    return {'id':ident,'programme':programme,'title':title,'acronym':string(m,'acronym'),
            'start':string(m,'startDate')[:10],'end':string(m,'endDate')[:10],'status':string(m,'status'),
            'url':url,'organisations':sorted(orgs.values(),key=lambda x:(x['name'],x['id'])),
            'partner_countries':sorted(countries)}
def request_page(pid,page):
    query={'bool':{'must':[{'terms':{'programId':[pid]}},{'terms':{'countries':[BG]}}]}}
    boundary='strata-project-query-v1'
    chunks=[]
    for name,ctype,value in [('query','application/json',json.dumps(query)),('languages','application/json','["en"]'),('displayLanguage','text/plain','en')]:
        chunks.append('--'+boundary+'\r\nContent-Disposition: form-data; name="'+name+'"\r\nContent-Type: '+ctype+'\r\n\r\n'+value+'\r\n')
    body=(''.join(chunks)+'--'+boundary+'--\r\n').encode()
    url=API+'?'+urllib.parse.urlencode({'apiKey':'SEDIA_NONH2020_PROD','text':'*','pageSize':PAGE,'pageNumber':page,'sortBy':'projectId','orderBy':'ASC'})
    req=urllib.request.Request(url,data=body,headers={'User-Agent':'STRATAResearchBot/1.0','Accept':'application/json','Content-Type':'multipart/form-data; boundary='+boundary,'Origin':'https://ec.europa.eu','Referer':DOCS})
    with urllib.request.urlopen(req,timeout=30) as resp:
        if urllib.parse.urlsplit(resp.geturl()).netloc!='api.tech.ec.europa.eu':raise ValueError('Unexpected API redirect')
        raw=resp.read(100_000_001)
    if len(raw)>100_000_000:raise ValueError('Response too large')
    return json.loads(raw)
def collect(programme,pid,fetch=request_page,pause=time.sleep):
    projects={}; rejected=collections.Counter();page=1;seen=0;total=None;refs=set()
    while True:
        response=fetch(pid,page)
        rows=response.get('results')
        count=response.get('totalResults')
        if not isinstance(rows,list) or type(count) is not int or count<0:raise ValueError('Unrecognised API response')
        if total is None:total=count
        elif total!=count:raise ValueError('Result count changed during pagination')
        if count==0:raise ValueError('Empty result; check filters before publishing zero')
        if not rows or len(rows)>PAGE:raise ValueError('Incomplete pagination')
        for row in rows:
            if not isinstance(row,dict):raise ValueError('Invalid result')
            ident=row.get('reference') or row.get('url')
            if not ident or ident in refs:raise ValueError('Duplicate API result; unstable pagination')
            refs.add(ident);seen+=1
            try:p=parse_result(row,programme,pid)
            except (ValueError,TypeError,KeyError) as exc:rejected[str(exc)[:120]]+=1;continue
            if p['id'] in projects:raise ValueError('Duplicate project ID')
            projects[p['id']]=p
        if seen>=total:break
        page+=1
        if page>1000:raise ValueError('Pagination safety guard reached')
        pause(.2)
    if seen!=total or not projects:raise ValueError('No verified project records or incomplete result count: '+str(dict(rejected))[:170])
    return sorted(projects.values(),key=lambda p:(p['start'],p['id']),reverse=True),{'api_results':total,'verified_results':len(projects),'rejected':dict(rejected),'coverage':'funding_tenders_index_only'}
