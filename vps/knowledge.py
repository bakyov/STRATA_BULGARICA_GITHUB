"""STRATA evidence, bilateral comparisons, and forecast ledger. No external AI required."""
import datetime as dt, json, hashlib, math, sqlite3
from contextlib import nullcontext
import analysis_work
from urllib.parse import urlsplit, urlunsplit
KINDS={'official_action','official_statement','legal_act','strategy','scholarship','media_report','forum','assessment'}
VOTES={'yes','no','abstain','absent','not_member'}
def utc(): return dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
def date(s): return dt.date.fromisoformat(s).isoformat()
def key(*args): return hashlib.sha256('|'.join(map(str,args)).encode()).hexdigest()[:24]
def schema(c):
 c.executescript('''
 CREATE TABLE IF NOT EXISTS evidence_notes(id TEXT PRIMARY KEY, entity TEXT NOT NULL, kind TEXT NOT NULL, evidence_id TEXT NOT NULL, proposition TEXT NOT NULL, event_date TEXT, actor TEXT, legal_status TEXT, locator TEXT NOT NULL, bg_relevance TEXT, review TEXT NOT NULL, created TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS votes(resolution TEXT, entity TEXT, day TEXT NOT NULL, vote TEXT NOT NULL, source TEXT NOT NULL, PRIMARY KEY(resolution,entity));
 CREATE TABLE IF NOT EXISTS forecasts(id TEXT PRIMARY KEY, entity TEXT, question TEXT, created TEXT, deadline TEXT, probability REAL, criteria TEXT, evidence_ids TEXT, outcome INT, resolved TEXT, resolution_source TEXT);
 CREATE TABLE IF NOT EXISTS bibliography(id TEXT PRIMARY KEY, entity TEXT, title TEXT, doi TEXT, url TEXT, published TEXT, source TEXT, scope TEXT, created TEXT);
 CREATE TABLE IF NOT EXISTS adapter_runs(id INTEGER PRIMARY KEY, adapter TEXT, entity TEXT, checked TEXT, status TEXT, detail TEXT);
 CREATE TABLE IF NOT EXISTS adapter_cursor(adapter TEXT, entity TEXT, cursor TEXT, PRIMARY KEY(adapter,entity));
 ''')
def canon(u):
 p=urlsplit(u);return urlunsplit((p.scheme.lower(),p.netloc.lower(),p.path or '/',p.query,''))
def url(s):
 p=urlsplit(s or '')
 if p.scheme!='https' or not p.hostname or p.username or p.password: raise ValueError('HTTPS source required')
 return s
def string(v,n=2000):
 if not isinstance(v,str) or not v.strip() or len(v)>n: raise ValueError('invalid text')
 return v.strip()
def evidence(c,reg,entity,ids):
 if entity not in reg['entities'] or not isinstance(ids,list) or not ids or len(ids)>100: raise ValueError('invalid entity/evidence list')
 for i in ids:
  if not isinstance(i,str) or not c.execute('SELECT 1 FROM items WHERE id=? AND entity=?',(i,entity)).fetchone(): raise ValueError('unknown evidence ID for entity')
 return list(dict.fromkeys(ids))
def ingest(c,reg,data,*,commit=True):
 """Atomic import; sources must exist and claims must carry a locator. Human review is separate."""
 if data.get('schema')!='strata.knowledge/1': raise ValueError('unsupported schema')
 records=data.get('records')
 if not isinstance(records,list) or not 1<=len(records)<=5000: raise ValueError('invalid records')
 count=0
 with (c if commit else nullcontext()):
  for x in records:
   t=x['type']; e=x['entity'];
   if e not in reg['entities']: raise ValueError('unknown entity')
   if t=='document':
    cat=x['category']; u=url(x['url']); title=string(x['title'],1000); day=x.get('published') or None
    if cat not in reg['categories']: raise ValueError('unknown category')
    if day: day=date(day)
    # Metadata from an analyst is distinct from successful automated retrieval.
    u=canon(u); ident=key(e,cat,u)
    c.execute('INSERT OR IGNORE INTO items VALUES(?,?,?,?,?,?,?,?,?)',(ident,ident,e,cat,u,title,day,utc(),'analyst_imported_metadata'))
   elif t=='claim':
    k=x['kind']; i=x.get('evidence_id');
    if not i and x.get('evidence_url'):
      i=key(e,x['evidence_category'],canon(url(x['evidence_url'])))
    evidence(c,reg,e,[i]);
    if k not in KINDS: raise ValueError('unknown claim kind')
    p=string(x['proposition'],5000); loc=string(x['locator'],500); day=date(x['event_date']) if x.get('event_date') else None
    a=string(x.get('actor') or e,500); ls=string(x.get('legal_status') or 'неустановен',500); bg=string(x.get('bg_relevance') or 'неоценено',3000)
    ident=key(e,k,i,p,loc,day,a,ls,bg)
    c.execute('INSERT OR IGNORE INTO evidence_notes VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(ident,e,k,i,p,day,a,ls,loc,bg,'unreviewed',utc()))
   elif t=='analysis':
    # Standalone scoped synthesis or completion of an existing pending question.
    ids=evidence(c,reg,e,x['evidence_ids'])
    q=string(x['question'],2000); body=string(x['analysis'],100000)
    ident=x.get('job_id') or key('analysis',e,q,*sorted(ids))[:16]
    old=c.execute('SELECT entity,question,status,result FROM jobs WHERE id=?',(ident,)).fetchone()
    sources=[]
    for i in ids:
     row=c.execute('SELECT id,title,url FROM items WHERE id=?',(i,)).fetchone()
     sources.append(dict(zip(('id','title','url'),row)))
    payload={'analysis':body,'evidence_ids':ids,'sources':sources,'status':'imported_unreviewed'}
    if 'evidence_hashes' in x:
     hashes=x['evidence_hashes']
     if not isinstance(hashes,dict) or set(hashes)!=set(ids): raise ValueError('evidence hashes must cover exactly the evidence IDs')
     for i in ids:
      meta=c.execute('SELECT id,entity,category,url,title,published,kind FROM items WHERE id=? AND entity=?',(i,e)).fetchone()
      if hashes[i]!=analysis_work.digest(list(meta)): raise ValueError('evidence version mismatch')
     payload['evidence_hashes']=hashes
    result=json.dumps(payload,ensure_ascii=False)
    if old:
     if old[0]!=e or old[1]!=q: raise ValueError('analysis job identity mismatch')
     if old[2]=='completed':
      if json.loads(old[3])!=json.loads(result): raise ValueError('completed analysis cannot be overwritten')
     elif old[2]=='pending':
      c.execute("UPDATE jobs SET status='completed',result=?,completed=? WHERE id=?",(result,utc(),ident))
     else: raise ValueError('invalid analysis job state')
    elif x.get('job_id'): raise ValueError('unknown analysis job')
    else:
     c.execute('INSERT INTO jobs(id,entity,question,created,status,result,completed) VALUES(?,?,?,?,?,?,?)',(ident,e,q,utc(),'completed',result,utc()))
   elif t=='vote':
    res=string(x['resolution'],200); v=x['vote']; day=date(x['day']); src=url(x['source'])
    if v not in VOTES: raise ValueError('invalid vote')
    old=c.execute('SELECT day,vote,source FROM votes WHERE resolution=? AND entity=?',(res,e)).fetchone()
    if old and tuple(old)!=(day,v,src): raise ValueError('conflicting vote; resolve explicitly')
    c.execute('INSERT OR IGNORE INTO votes VALUES(?,?,?,?,?)',(res,e,day,v,src))
   elif t=='bibliography':
    title=string(x['title'],1000); u=url(x['url']); doi=x.get('doi',''); day=x.get('published',''); src=string(x['source'],500); scope=string(x['scope'],500)
    c.execute('INSERT OR IGNORE INTO bibliography VALUES(?,?,?,?,?,?,?,?,?)',(key(e,doi or u),e,title,doi,u,day,src,scope,utc()))
   else: raise ValueError('unknown record type')
   count+=1
 return count
def review(c,ident):
 with c:
  if c.execute("UPDATE evidence_notes SET review='human_reviewed' WHERE id=? AND review IN ('unreviewed','original_curated_unreviewed')",(ident,)).rowcount!=1: raise ValueError('unknown or already reviewed claim')
def add_forecast(c,reg,x):
 e=x['entity']; ids=evidence(c,reg,e,x['evidence_ids']); q=string(x['question']); criteria=string(x['criteria']); deadline=date(x['deadline']); p=x['probability']
 if isinstance(p,bool) or not isinstance(p,(int,float)) or not math.isfinite(p) or not 0<=p<=1 or deadline<=dt.datetime.now(dt.timezone.utc).date().isoformat(): raise ValueError('invalid probability/deadline')
 i=key(e,q,deadline,utc(),p)
 with c:c.execute('INSERT INTO forecasts VALUES(?,?,?,?,?,?,?,?,?,?,?)',(i,e,q,utc(),deadline,p,criteria,json.dumps(ids),None,None,None))
 return i
def resolve(c,ident,outcome,source):
 if outcome not in (0,1): raise ValueError('binary outcome required')
 source=url(source)
 with c:
  if c.execute('UPDATE forecasts SET outcome=?,resolved=?,resolution_source=? WHERE id=? AND outcome IS NULL',(outcome,utc(),source,ident)).rowcount!=1: raise ValueError('unknown or already resolved forecast')
def alignment(c,entity):
 # Exact agreement over common substantive roll calls; abstention is a distinct position.
 # No absent/not_member votes, no imputation, no inferred opinio juris.
 return [dict(r) for r in c.execute('''SELECT substr(a.day,1,4) year,count(*) n,sum(a.vote=b.vote) same,round(1.0*sum(a.vote=b.vote)/count(*),4) agreement FROM votes a JOIN votes b ON a.resolution=b.resolution AND a.day=b.day WHERE a.entity='BGR' AND b.entity=? AND a.vote IN ('yes','no','abstain') AND b.vote IN ('yes','no','abstain') GROUP BY year ORDER BY year''',(entity,))]
def snapshot(c,reg):
 rows=lambda sql,args=():[dict(x) for x in c.execute(sql,args)]
 result={}
 for e in reg['entities']:
  f=rows('SELECT id,question,created,deadline,probability,criteria,outcome,resolved,resolution_source FROM forecasts WHERE entity=? ORDER BY created DESC LIMIT 50',(e,)); score=c.execute('SELECT count(*),avg((probability-outcome)*(probability-outcome)) FROM forecasts WHERE entity=? AND outcome IS NOT NULL',(e,)).fetchone()
  result[e]={'coverage':rows('SELECT category,count(*) n,sum(status="ok") reachable FROM sources WHERE entity=? AND active=1 GROUP BY category',(e,)),'document_counts':rows('SELECT category,kind,count(*) n FROM items WHERE entity=? GROUP BY category,kind',(e,)),'claims':rows('SELECT n.*,i.url,i.title FROM evidence_notes n JOIN items i ON i.id=n.evidence_id WHERE n.entity=? ORDER BY n.created DESC LIMIT 100',(e,)),'bibliography':rows('SELECT title,doi,url,published,source,scope FROM bibliography WHERE entity=? ORDER BY published DESC LIMIT 50',(e,)),'alignment':alignment(c,e),'forecasts':f,'brier':{'n':score[0],'mean':score[1]},'adapters':rows('SELECT adapter,checked,status,detail FROM adapter_runs WHERE entity=? ORDER BY id DESC LIMIT 5',(e,))}
 return {'schema':'strata.knowledge.snapshot/1','generated':utc(),'entities':result,'method':'Observed metadata, imported claims and raw vote agreement are distinct; no inferred risk score or legal conclusion.'}
