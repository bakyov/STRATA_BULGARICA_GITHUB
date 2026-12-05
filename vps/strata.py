#!/usr/bin/env python3
"""Bounded autonomous public-source collector; no paid AI or external dependencies."""
import argparse, concurrent.futures, datetime as dt, hashlib, html, ipaddress, json, os, re, socket, sqlite3, time
from pathlib import Path
from urllib.parse import urlsplit,urlunsplit,urljoin,quote
from urllib.request import build_opener, ProxyHandler, HTTPRedirectHandler, Request
from urllib.error import HTTPError
from urllib.robotparser import RobotFileParser
from html.parser import HTMLParser
from xml.etree import ElementTree as ET
import knowledge
import update_queue
import analysis_work
import datasets
ROOT=Path(__file__).resolve().parents[1]; DATA=Path(os.environ.get('STRATA_DATA',str(ROOT/'runtime'))); REG=ROOT/'vps/registry.json'; AGENT='STRATAResearchBot/1.0'; MAX=2_000_000

def now():return dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
def sha(s):return hashlib.sha256(s.encode() if isinstance(s,str) else s).hexdigest()
def canon(u):
 p=urlsplit(u);return urlunsplit((p.scheme.lower(),p.netloc.lower(),p.path or '/',p.query,''))
def safe(u):
 p=urlsplit(u)
 if p.scheme!='https' or not p.hostname or p.username or p.password or p.port not in (None,443):raise ValueError('only public HTTPS')
 if any(not ipaddress.ip_address(a[4][0]).is_global for a in socket.getaddrinfo(p.hostname,443,type=socket.SOCK_STREAM)):raise ValueError('nonpublic DNS')
 return u
def ascii_url(u):
 """IDNA host and percent-encoded path and query, so the request line stays ASCII."""
 if u.isascii():return u
 p=urlsplit(u)
 try:netloc=p.netloc.encode('idna').decode('ascii')
 except UnicodeError:netloc=p.netloc
 keep=":/?&=%#+,;@~!$'()*[]"
 return urlunsplit((p.scheme,netloc,quote(p.path,safe=keep),quote(p.query,safe=keep),quote(p.fragment,safe=keep)))
class Redirect(HTTPRedirectHandler):
 def redirect_request(self,req,fp,code,msg,headers,newurl):
  # A Location header with non-ASCII characters would break the request line; percent-encode it.
  newurl=ascii_url(newurl)
  safe(newurl)
  # Redirects to another host must be registered separately; do not bypass its robots rules.
  # The bare and www forms of one host are the same site (esteri.it -> www.esteri.it); any other host is not.
  same=lambda h:(h or '').lower().removeprefix('www.')
  if same(urlsplit(newurl).hostname)!=same(urlsplit(req.full_url).hostname):raise ValueError('cross-host redirect: '+newurl[:300])
  return super().redirect_request(req,fp,code,msg,headers,newurl)
def fetch(u,limit=MAX,headers=None):
 u=ascii_url(u);safe(u);op=build_opener(ProxyHandler({}),Redirect());req=Request(u,headers={'User-Agent':AGENT,**(headers or {})})
 with op.open(req,timeout=12) as r:
  b=r.read(limit+1)
  if len(b)>limit:raise ValueError('response too large')
  return b,r.headers.get_content_type(),r.geturl(),r.headers.get('ETag',''),r.headers.get('Last-Modified','')
def robots(u):
 p=urlsplit(u);r=RobotFileParser();base=f'{p.scheme}://{p.netloc}/robots.txt'
 try:b,*_=fetch(base,250000);r.parse(b.decode('utf-8','replace').splitlines())
 except HTTPError as e:
  if e.code not in (404,410):raise
  r.parse([])
 if not r.can_fetch(AGENT,u):raise ValueError('robots disallows')
 return r
class Links(HTMLParser):
 def __init__(self):super().__init__(convert_charrefs=True);self.links=[];self.feeds=[];self.cur=None;self.title='';self.intitle=False
 def handle_starttag(self,t,attrs):
  a=dict(attrs)
  if t=='a' and a.get('href'):self.cur=[a['href'],'']
  if t=='link' and 'alternate' in (a.get('rel') or '') and ('rss' in (a.get('type') or '') or 'atom' in (a.get('type') or '')) and a.get('href'):self.feeds.append(a['href'])
  if t=='title':self.intitle=True
 def handle_data(self,d):
  if self.cur:self.cur[1]+=' '+d
  if self.intitle:self.title+=d
 def handle_endtag(self,t):
  if t=='a' and self.cur:self.links.append(self.cur);self.cur=None
  if t=='title':self.intitle=False

def clean(s,n=350):return ' '.join(re.sub('<[^>]+>',' ',html.unescape(s or '')).split())[:n]
def parse(b,ctype,base):
 items=[];candidates=[]
 if 'xml' in ctype or 'rss' in ctype or 'atom' in ctype or b.lstrip().startswith((b'<?xml',b'<rss',b'<feed')):
  if b'<!DOCTYPE' in b.upper():raise ValueError('XML DTD forbidden')
  root=ET.fromstring(b)
  for x in root.iter():
   if x.tag.split('}')[-1] in ('item','entry'):
    fields={y.tag.split('}')[-1]:y for y in x}; title=clean(fields['title'].text if 'title' in fields else '')
    link=fields.get('link');u=(link.get('href') or link.text or '') if link is not None else ''
    date=next((fields[k].text for k in ('published','pubDate','updated','date') if k in fields),'')
    if u and title:items.append((urljoin(base,u),title,clean(date,100),'feed'))
   elif x.tag.split('}')[-1]=='loc' and x.text:candidates.append((x.text,'sitemap'))
  return items[:100],candidates[:100]
 if ctype not in ('text/html','application/xhtml+xml'):return [],[]
 p=Links();p.feed(b.decode('utf-8','replace'))
 for u in p.feeds:candidates.append((urljoin(base,u),'feed'))
 for u,title in p.links:
  u=urljoin(base,u);title=clean(title);path=urlsplit(u).path.lower()
  if len(title)>=18 and (re.search(r'news|press|article|statement|speech|document|publication|report|strategy|law|act|/20[12]\d[/_-]|новин|закон|стратег|haber|duyuru|noticia|actualit',path,re.I) or path.endswith('.pdf')):items.append((u,title,'','link'))
  if re.search(r'archive|sitemap|publications|documents|strategies|/news/?$|/press/?$|архив',path,re.I):candidates.append((u,'archive'))
 return items[:80],candidates[:20]

def db():
 DATA.mkdir(parents=True,exist_ok=True);c=sqlite3.connect(DATA/'strata.sqlite',timeout=30);c.row_factory=sqlite3.Row;c.execute('PRAGMA journal_mode=WAL');c.executescript('''
 CREATE TABLE IF NOT EXISTS sources(id TEXT PRIMARY KEY, entity TEXT, category TEXT, name TEXT, url TEXT, tier TEXT, origin TEXT, due REAL DEFAULT 0, checked TEXT, status TEXT DEFAULT 'pending', error TEXT, fails INT DEFAULT 0, digest TEXT, etag TEXT, modified TEXT, depth INT DEFAULT 0, active INT DEFAULT 1);
 CREATE TABLE IF NOT EXISTS items(id TEXT PRIMARY KEY, source TEXT, entity TEXT, category TEXT, url TEXT, title TEXT, published TEXT, seen TEXT, kind TEXT, UNIQUE(entity,category,url));
 CREATE TABLE IF NOT EXISTS changes(id INTEGER PRIMARY KEY, source TEXT, seen TEXT, digest TEXT, previous TEXT);
 CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, entity TEXT, question TEXT, created TEXT, status TEXT, result TEXT, completed TEXT);
 CREATE INDEX IF NOT EXISTS due_idx ON sources(active,due); CREATE INDEX IF NOT EXISTS item_idx ON items(entity,seen);
 ''');knowledge.schema(c);return c

def seed(c):
 reg=json.loads(REG.read_text());
 for s in reg['sources']:
  u=canon(s['url']);k=sha(s['entity']+'|'+s['category']+'|'+u)[:24]
  c.execute('INSERT OR IGNORE INTO sources(id,entity,category,name,url,tier,origin) VALUES(?,?,?,?,?,?,?)',(k,s['entity'],s['category'],s['name'],u,s['tier'],s['origin']))
 # Carry over the original curated document metadata without claiming live retrieval.
 for d in json.loads((ROOT/'engine/pro_sources.json').read_text())['documents']:
  for code in d.get('scope',[]):
   if code not in reg['entities'] or not d.get('url','').startswith('https://'):continue
   u=canon(d['url']);k=sha(code+'|strategy|'+u)[:24]
   c.execute('INSERT OR IGNORE INTO items VALUES(?,?,?,?,?,?,?,?,?)',(k,k,code,'strategy',u,d['title'],d.get('date'),now(),'original_curated_metadata'))
   # Preserve the original editorial summary and its stated limitation, not a new verification.
   if d.get('summary') and d.get('anchor'):
    ident=knowledge.key('original-curated',code,k,d['summary'],d.get('limit',''))
    c.execute('INSERT OR IGNORE INTO evidence_notes VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(ident,code,'assessment',k,d['summary']+' Ограничение: '+d.get('limit','не е посочено'),d.get('date'),d.get('issuer',code),d.get('status','неустановен'),d['anchor'],'Не е добавена нова оценка за България.','original_curated_unreviewed',now()))
 c.commit()
 update_queue.apply_updates(c,reg,(ROOT/'vps/updates').glob('*.json'),knowledge.ingest,now)
 analysis_work.sync(c,reg);analysis_work.reconcile(c)
 return reg

def check(s):
 u=s['url'];r=robots(u);delay=r.crawl_delay(AGENT) or 0
 if delay>60:raise ValueError('crawl-delay above collector limit; manual schedule required')
 time.sleep(max(0.7,delay))
 headers={};
 if s['etag']:headers['If-None-Match']=s['etag']
 if s['modified']:headers['If-Modified-Since']=s['modified']
 try:b,ct,final,etag,modified=fetch(u,headers=headers)
 except HTTPError as e:
  if e.code==304:return {'unchanged':True}
  raise
 items,discovered=parse(b,ct,final)
 if s['depth']==0:discovered.extend((x,'sitemap') for x in r.site_maps() or [])
 return dict(digest=sha(b),etag=etag,modified=modified,items=items,discovered=discovered)

def store(c,s,result):
 interval=3600 if s['tier']=='A' else 21600
 if 'error' in result:
  fails=s['fails']+1
  # Queue www/non-www redirect targets for an independent robots check.
  m=re.search(r'cross-host redirect: (https://[^\s]+)',result['error'])
  if m:
   u=canon(m.group(1));old=urlsplit(s['url']).hostname;new=urlsplit(u).hostname
   if new and old and new.removeprefix('www.')==old.removeprefix('www.'):
    k=sha(s['entity']+'|'+s['category']+'|'+u)[:24];c.execute('INSERT OR IGNORE INTO sources(id,entity,category,name,url,tier,origin,depth) VALUES(?,?,?,?,?,?,?,?)',(k,s['entity'],s['category'],s['name'],u,s['tier'],'redirect_candidate',s['depth']))
  c.execute('UPDATE sources SET checked=?,status=?,error=?,fails=?,due=? WHERE id=?',(now(),'error',result['error'][:500],fails,time.time()+min(86400,interval*2**min(fails,4)),s['id']));return
 c.execute('UPDATE sources SET checked=?,status=?,error=NULL,fails=0,due=? WHERE id=?',(now(),'ok',time.time()+interval,s['id']))
 if result.get('unchanged'):return
 dig=result['digest'];c.execute('UPDATE sources SET digest=?,etag=?,modified=? WHERE id=?',(dig,result['etag'],result['modified'],s['id']))
 if dig!=s['digest']:
  c.execute('INSERT INTO changes(source,seen,digest,previous) VALUES(?,?,?,?)',(s['id'],now(),dig,s['digest']))
 for url,title,date,kind in result['items']:
  try:
   u=canon(url);p=urlsplit(u)
   if p.scheme!='https' or p.hostname!=urlsplit(s['url']).hostname or p.username or p.password:continue
  except ValueError:continue
  k=sha(s['entity']+'|'+s['category']+'|'+u)[:24];c.execute('INSERT OR IGNORE INTO items VALUES(?,?,?,?,?,?,?,?,?)',(k,s['id'],s['entity'],s['category'],u,title,date or None,now(),kind))
 if s['depth']>=2:return
 # Restrict discovery to same host and bound breadth; no crawling arbitrary links.
 count=c.execute('SELECT count(*) FROM sources WHERE entity=? AND origin=?',(s['entity'],'discovered')).fetchone()[0]
 for u,kind in result['discovered'][:12]:
  if count>=45:break
  try:
   u=canon(u);p=urlsplit(u)
   if p.scheme!='https' or p.hostname!=urlsplit(s['url']).hostname or p.username or p.password or len(u)>700:continue
  except ValueError:continue
  k=sha(s['entity']+'|'+s['category']+'|'+u)[:24];cur=c.execute('INSERT OR IGNORE INTO sources(id,entity,category,name,url,tier,origin,depth) VALUES(?,?,?,?,?,?,?,?)',(k,s['entity'],s['category'],kind+' · '+s['name'],u,s['tier'],'discovered',s['depth']+1));count+=cur.rowcount

def export(c,reg):
 rows=lambda sql,args=():[dict(x) for x in c.execute(sql,args)]
 states=rows('SELECT entity,category,status,count(*) n FROM sources WHERE active=1 GROUP BY entity,category,status');counts=rows('SELECT entity,count(*) n FROM items GROUP BY entity');recent={k:rows('SELECT id,entity,category,title,url,published,seen,kind FROM items WHERE entity=? ORDER BY seen DESC LIMIT 100',(k,)) for k in reg['entities']}
 data={'generated':now(),'entities':reg['entities'],'categories':reg['categories'],'coverage':states,'counts':counts,'recent':recent,'sources':rows('SELECT id,entity,category,name,url,origin,status,checked,error FROM sources WHERE active=1'),'changes':rows('SELECT changes.seen,changes.source,sources.entity,sources.name,sources.url FROM changes JOIN sources ON sources.id=changes.source WHERE previous IS NOT NULL ORDER BY changes.id DESC LIMIT 100'),'pending':rows("SELECT id,entity,question,created FROM jobs WHERE status='pending' ORDER BY created DESC LIMIT 200"),'analyses':rows("SELECT id,entity,question,completed,result FROM jobs WHERE status='completed' ORDER BY completed DESC LIMIT 100")}
 data['knowledge']=knowledge.snapshot(c,reg);p=ROOT/'site/data/vps-live.json';tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(data,ensure_ascii=False));tmp.replace(p)

def tick(c,reg,limit):
 due=[dict(s) for s in c.execute('SELECT * FROM sources WHERE active=1 AND due<=? ORDER BY due,id', (time.time(),))];selected=[];hosts=set()
 for s in due:
  host=urlsplit(s['url']).hostname
  if host in hosts:continue
  selected.append(s);hosts.add(host)
  if len(selected)>=limit:break
 def work(s):
  try:return check(s)
  except Exception as e:return {'error':f'{type(e).__name__}: {e}'}
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
  for s,result in zip(selected,pool.map(work,selected)):
   store(c,s,result);c.commit();print(s['entity'],s['url'],result.get('error','ok'),flush=True)
 # One pending automatic analysis per entity; coalesce arrivals until it is processed.
 for entity, in c.execute("SELECT DISTINCT entity FROM items WHERE kind!='original_curated_metadata' AND seen>=?",((dt.datetime.now(dt.timezone.utc)-dt.timedelta(hours=24)).isoformat(timespec='seconds'),)).fetchall():
  if not c.execute("SELECT 1 FROM jobs WHERE entity=? AND (status='pending' OR completed>=?)",(entity,(dt.datetime.now(dt.timezone.utc)-dt.timedelta(days=1)).isoformat(timespec='seconds'))).fetchone():
   k=sha(now()+entity+os.urandom(8).hex())[:16];c.execute('INSERT INTO jobs(id,entity,question,created,status) VALUES(?,?,?,?,?)',(k,entity,'Какви значими изменения се установяват, какви са последиците за България и какво следва да се провери?',now(),'pending'))
 c.commit();datasets.run(c,reg,fetch,robots);analysis_work.sync(c,reg);analysis_work.reconcile(c);export(c,reg)

def main():
 p=argparse.ArgumentParser();sub=p.add_subparsers(dest='cmd',required=True);sub.add_parser('init');t=sub.add_parser('tick');t.add_argument('--limit',type=int,default=24);sub.add_parser('status');j=sub.add_parser('task');j.add_argument('entity');j.add_argument('question');x=sub.add_parser('packet');x.add_argument('job');x.add_argument('--limit',type=int,default=100);i=sub.add_parser('import-analysis');i.add_argument('file');k=sub.add_parser('import-knowledge');k.add_argument('file');v=sub.add_parser('review-claim');v.add_argument('id');f=sub.add_parser('forecast');f.add_argument('file');r=sub.add_parser('resolve-forecast');r.add_argument('id');r.add_argument('outcome',type=int);r.add_argument('source');a=p.parse_args();c=db();reg=seed(c)
 if a.cmd=='init':export(c,reg)
 elif a.cmd=='import-knowledge':print(knowledge.ingest(c,reg,json.loads(Path(a.file).read_text())));export(c,reg)
 elif a.cmd=='review-claim':knowledge.review(c,a.id);export(c,reg)
 elif a.cmd=='forecast':print(knowledge.add_forecast(c,reg,json.loads(Path(a.file).read_text())));export(c,reg)
 elif a.cmd=='resolve-forecast':knowledge.resolve(c,a.id,a.outcome,a.source);export(c,reg)
 elif a.cmd=='tick':tick(c,reg,max(1,min(100,a.limit)))
 elif a.cmd=='status':print(json.dumps({'sources':[dict(r) for r in c.execute('SELECT status,count(*) n FROM sources GROUP BY status')],'items':c.execute('SELECT count(*) FROM items').fetchone()[0],'jobs':[dict(r) for r in c.execute('SELECT id,entity,question,status FROM jobs')]},ensure_ascii=False,indent=2))
 elif a.cmd=='task':
  if a.entity not in reg['entities']:p.error('unknown entity')
  k=sha(now()+a.entity+a.question+os.urandom(8).hex())[:16];c.execute('INSERT INTO jobs(id,entity,question,created,status) VALUES(?,?,?,?,?)',(k,a.entity,a.question,now(),'pending'));c.commit();export(c,reg);print(k)
 elif a.cmd=='packet':
  j=c.execute('SELECT * FROM jobs WHERE id=?',(a.job,)).fetchone()
  if not j:p.error('unknown job')
  items=[dict(r) for r in c.execute('SELECT id,url,title,published,seen,category,kind FROM items WHERE entity=? ORDER BY seen DESC LIMIT ?', (j['entity'],max(1,min(a.limit,500))))];print(json.dumps({'job_id':j['id'],'entity':j['entity'],'question':j['question'],'evidence':items,'existing_claims':knowledge.snapshot(c,reg)['entities'][j['entity']]['claims'],'bibliography_candidates':knowledge.snapshot(c,reg)['entities'][j['entity']]['bibliography'],'instruction':'Metadata only. Verify original sources; distinguish facts, assessment, uncertainty and Bulgarian implications. Return JSON with job_id, analysis (text), evidence_ids (list of IDs). Never claim a link title proves a fact.'},ensure_ascii=False,indent=2))
 elif a.cmd=='import-analysis':
  d=json.loads(Path(a.file).read_text());j=c.execute('SELECT entity,question FROM jobs WHERE id=?',(d.get('job_id'),)).fetchone()
  if not j:p.error('unknown analysis job')
  # Route manual imports through the same immutable and evidence-linked gate.
  record={'type':'analysis','entity':j['entity'],'question':j['question'],'job_id':d.get('job_id'),'analysis':d.get('analysis'),'evidence_ids':d.get('evidence_ids')}
  try:knowledge.ingest(c,reg,{'schema':'strata.knowledge/1','records':[record]})
  except (ValueError,TypeError,KeyError) as exc:p.error(str(exc))
  export(c,reg)
if __name__=='__main__':main()
