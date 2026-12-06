"""Official CORDIS bulk metadata: Bulgarian projects and organisational participation.
No AI, no fabricated totals, no project budget attribution to Bulgarian partners.
Run weekly; retain the last successful snapshot on download/parse failure.
"""
import csv, io, json, zipfile, urllib.request, collections, datetime as dt, re, hashlib
from pathlib import Path
import funding_projects as funding
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'site/data/participation'
BASE='https://cordis.europa.eu/data/'
DATASETS={'Horizon Europe':'cordis-HORIZONprojects-csv.zip','Horizon 2020':'cordis-h2020projects-csv.zip'}
def rows(z, name):
    hits=[p for p in z.namelist() if Path(p).name.lower()==name.lower()]
    if len(hits)!=1: raise ValueError('Missing or ambiguous '+name)
    if z.getinfo(hits[0]).file_size>600_000_000: raise ValueError('Unexpected CSV size')
    with z.open(hits[0]) as raw, io.TextIOWrapper(raw,encoding='utf-8-sig',newline='') as f:
        sample=f.read(4096); f.seek(0)
        reader=csv.DictReader(f,delimiter=csv.Sniffer().sniff(sample,delimiters=';,\t').delimiter)
        yield from reader
def field(r,*keys):
    for k in keys:
        v=r.get(k)
        if v is not None and str(v).strip():return str(v).strip()
    return ''
def parse(data,programme):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        bg=collections.defaultdict(dict)
        for o in rows(z,'organization.csv'):
            country=field(o,'country','countryCode').upper()
            if country not in ('BG','BGR','BULGARIA'):continue
            pid=field(o,'projectID','projectId');oid=field(o,'organisationID','organizationID','id')
            name=field(o,'name','organisationName','organizationName')
            if not re.fullmatch(r'\d+',pid) or not name:continue
            role=field(o,'role').lower()
            key=oid or name
            bg[pid][key]={'id':oid,'name':name,'role':role,'type':field(o,'activityType','organisationType')}
        if not bg:raise ValueError('No Bulgarian participants; schema or coverage needs verification')
        partners=collections.defaultdict(set)
        for o in rows(z,'organization.csv'):
            pid=field(o,'projectID','projectId')
            country=field(o,'country','countryCode').upper()
            if pid in bg and re.fullmatch(r'[A-Z]{2}',country) and country!='BG':partners[pid].add(country)
        projects=[]
        for p in rows(z,'project.csv'):
            pid=field(p,'id','projectID','projectId')
            if pid not in bg:continue
            title=field(p,'title')
            if not title:continue
            projects.append({'id':pid,'programme':programme,'title':title,'acronym':field(p,'acronym'),'start':field(p,'startDate'),'end':field(p,'endDate'),'status':field(p,'status'),'url':'https://cordis.europa.eu/project/id/'+pid,'organisations':sorted(bg[pid].values(),key=lambda x:(x['name'],x['id'])),'partner_countries':sorted(partners[pid])})
        if len(projects)!=len({p['id'] for p in projects}) or not projects:raise ValueError('Invalid project join')
        return sorted(projects,key=lambda x:(x['start'],x['id']),reverse=True)
def summary(projects):
    countries=collections.Counter(c for p in projects for c in p['partner_countries'])
    orgs={o['id'] or o['name'] for p in projects for o in p['organisations']}
    return {'projects':len(projects),'participations':sum(len(p['organisations']) for p in projects),'organisations':len(orgs),'coordinated_projects':sum(any(o['role']=='coordinator' for o in p['organisations']) for p in projects),'partner_countries':dict(countries.most_common())}
def write(path,obj):
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':')),encoding='utf-8');tmp.replace(path)
def refresh(out=OUT,force=False):
    out.mkdir(parents=True,exist_ok=True)
    today=dt.datetime.now(dt.timezone.utc).date()
    index=out/'index.json'
    old=json.loads(index.read_text()) if index.exists() else {'schema':'strata.project-index/1','datasets':{}}
    updated=dict(old['datasets'])
    if not force and old.get('last_attempt')==str(today):return
    errors={}
    attempted=False
    for programme,filename in {**DATASETS,**funding.PROGRAMMES}.items():
        previous=updated.get(programme,{})
        if not force and previous.get('retrieved') and (today-dt.date.fromisoformat(previous['retrieved'])).days<7:continue
        attempted=True
        url=BASE+filename if programme in DATASETS else funding.DOCS
        try:
            if programme in funding.PROGRAMMES:
                projects,coverage=funding.collect(programme,filename)
                data=json.dumps(projects,ensure_ascii=False,sort_keys=True).encode()
                name='funding-'+filename+'-'+hashlib.sha256(data).hexdigest()[:16]+'.json'
                write(out/name,projects)
                updated[programme]={'retrieved':str(today),'source':url,'file':name,'sha256':hashlib.sha256(data).hexdigest(),**summary(projects),**coverage}
                continue
            req=urllib.request.Request(url,headers={'User-Agent':'STRATAResearchBot/1.0'})
            with urllib.request.urlopen(req,timeout=45) as response:
                if not response.geturl().startswith(BASE):raise ValueError('Unexpected dataset redirect')
                data=response.read(150_000_001)
            if len(data)>150_000_000:raise ValueError('Dataset exceeds safety limit')
            projects=parse(data,programme)
            name=('horizon-europe' if programme=='Horizon Europe' else 'horizon-2020')+'-'+hashlib.sha256(data).hexdigest()[:16]+'.json'
            write(out/name,projects)
            updated[programme]={'retrieved':str(today),'source':url,'file':name,'sha256':hashlib.sha256(data).hexdigest(),**summary(projects),'coverage':'cordis_bulk_dataset'}
        except Exception as exc:
            errors[programme]=str(exc)[:220]
            print(programme,'retained previous data:',exc)
    if not attempted:return
    write(index,{'schema':'strata.project-index/1','datasets':updated,'last_attempt':str(today),'errors':errors,'note':'Project-level metadata; not analytical findings. Partner countries are counted once per project; only identified Bulgarian organisations are counted.'})
if __name__=='__main__':refresh()
