"""Unified discovery catalog. Metadata and document text are different evidence levels.
Full text archive is local/private by default. No inferred dates or document status.
"""
import datetime as dt, hashlib, json, os, re, socket, ipaddress, time, subprocess, tempfile
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.robotparser import RobotFileParser
from html.parser import HTMLParser
ROOT=Path(__file__).resolve().parents[1]

def sha(s): return hashlib.sha256(s if isinstance(s,bytes) else s.encode()).hexdigest()
def read(p,default): return json.loads(p.read_text()) if p.exists() else default
def write(p,obj):
 p.parent.mkdir(parents=True,exist_ok=True); t=p.with_suffix(p.suffix+'.tmp');t.write_text(json.dumps(obj,ensure_ascii=False,allow_nan=False),encoding='utf-8');os.replace(t,p)
def canonical(u):
 try:
  p=urlsplit(u);return urlunsplit((p.scheme.lower(),p.netloc.lower(),p.path,p.query,'')) if p.scheme in ('https','http') and p.hostname and not p.username and not p.password else ''
 except ValueError:return ''
def date(s):
 try:
  d=dt.date.fromisoformat(s);return s if dt.date(1800,1,1)<=d<=dt.date.today() else None
 except (ValueError,TypeError):return None

def catalog(snap):
 rows=[]
 for x in snap.get('pro',{}).get('documents',[]):
  rows.append(dict(id='card:'+x['id'],title=x['title'],date=date(x.get('date')),url=x.get('url'),issuer=x.get('issuer'),scope=x.get('scope',[]),topics=x.get('topics',[]),status=x.get('status'),summary=x.get('summary'),level='summary',origin='curated_card',source_id=x['id']))
 for x in snap.get('records',[]):
  rows.append(dict(id='record:'+x['id'],title=x.get('title'),date=date(x.get('date')),url=x.get('url'),issuer=x.get('source'),scope=x.get('countries',[]),topics=x.get('topics',[]),status=x.get('status'),summary=x.get('note'),level='metadata',origin='legacy_or_collected_index',source_id=x['id']))
 for x in snap.get('bulk_corpus',{}).get('records',[]):
  rows.append(dict(id='bulk:'+x['symbol'],title=x.get('title'),date=date(x.get('date')),url=x.get('url'),issuer=x.get('scope'),scope=[x.get('scope')],topics=x.get('topics',[]),status=x.get('kind'),summary=None,level=x['level'],origin='official_register' if x['level']=='metadata' else 'unverified_reference',source_id=x['symbol'],registry=x.get('metadata_source') or x.get('source')))
 # Keep all IDs, group exact canonical URL duplicates without conflating legal instruments.
 groups={}
 for r in rows:
  r['url']=canonical(r['url'] or '');r['group']=sha(r['url'] or r['id'])[:24];groups.setdefault(r['group'],[]).append(r['id'])
 return rows,groups

class Extract(HTMLParser):
 def __init__(self):super().__init__(convert_charrefs=True);self.skip=0;self.parts=[]
 def handle_starttag(self,tag,attrs):
  if tag in ('script','style','nav','footer','header','noscript','svg'):self.skip+=1
  if tag in ('p','h1','h2','h3','li','br','article','section'):self.parts.append('\n')
 def handle_endtag(self,tag):
  if tag in ('script','style','nav','footer','header','noscript','svg') and self.skip:self.skip-=1
  if tag in ('p','li','article','section'):self.parts.append('\n')
 def handle_data(self,d):
  if not self.skip:self.parts.append(d)
def extract(raw,ctype):
 if ctype=='application/pdf':
  if not raw.startswith(b'%PDF-'):raise ValueError('invalid PDF signature')
  with tempfile.TemporaryDirectory() as tmp:
   src=Path(tmp)/'source.pdf';out=Path(tmp)/'text.txt';src.write_bytes(raw)
   info=subprocess.run(['pdfinfo',str(src)],capture_output=True,timeout=12,check=True).stdout.decode('utf-8',errors='replace')
   pages=re.search(r'^Pages:\s+(\d+)',info,re.M)
   if not pages or not 1<=int(pages[1])<=200:raise ValueError('PDF page limit')
   subprocess.run(['pdftotext','-layout','-enc','UTF-8',str(src),str(out)],capture_output=True,timeout=20,check=True)
   if out.stat().st_size>2_000_000:raise ValueError('extracted PDF too large')
   text=out.read_text(encoding='utf-8');text='\n'.join(f'[PDF page {i}]\n'+part for i,part in enumerate(text.split('\f'),1) if part.strip())
 elif ctype in ('text/html','text/plain','application/xhtml+xml'):
  text=raw.decode('utf-8',errors='strict')
  if ctype!='text/plain':p=Extract();p.feed(text);text=''.join(p.parts)
 else:raise ValueError('unsupported media type')
 text='\n'.join(' '.join(x.split()) for x in text.splitlines() if x.strip())
 if len(text)<300:raise ValueError('insufficient extracted text')
 return text

def check_url(url,allowed):
 p=urlsplit(url); host=p.hostname or ''
 if p.scheme!='https' or host not in allowed or p.username or p.password or p.port not in (None,443):raise ValueError('URL not permitted')
 for info in socket.getaddrinfo(host,443,type=socket.SOCK_STREAM):
  if not ipaddress.ip_address(info[4][0]).is_global:raise ValueError('nonpublic address')
class Redirect(HTTPRedirectHandler):
 def __init__(self,allowed):self.allowed=allowed
 def redirect_request(self,req,fp,code,msg,headers,newurl):
  check_url(newurl,self.allowed);return super().redirect_request(req,fp,code,msg,headers,newurl)
def fetch(url,allowed):
 check_url(url,allowed); opener=build_opener(Redirect(allowed));agent='STRATAResearchBot/3.0'
 p=urlsplit(url);robots=p.scheme+'://'+p.netloc+'/robots.txt';check_url(robots,allowed)
 with opener.open(Request(robots,headers={'User-Agent':agent}),timeout=10) as r: rules=r.read(250001)
 if len(rules)>250000:raise ValueError('robots too large')
 parser=RobotFileParser();parser.parse(rules.decode('utf-8').splitlines())
 if not parser.can_fetch(agent,url):raise ValueError('robots disallows')
 time.sleep(.65)
 with opener.open(Request(url,headers={'User-Agent':agent}),timeout=15) as r:
  raw=r.read(4_000_001)
  if len(raw)>4_000_000:raise ValueError('response too large')
  return raw,r.headers.get_content_type(),r.geturl()

def archive(root,row,raw,ctype,final):
 text=extract(raw,ctype);digest=sha(raw);th=sha(text);directory=root/'engine/private_archive';directory.mkdir(parents=True,exist_ok=True)
 path=directory/(digest+'.json')
 if not path.exists():
  rawpath=directory/(digest+'.raw');tmp=rawpath.with_suffix('.tmp');tmp.write_bytes(raw);os.replace(tmp,rawpath)
  write(path,{'raw_sha256':digest,'text_sha256':th,'text':text,'url':final,'media_type':ctype})
 return {'raw_sha256':digest,'text_sha256':th,'captured_at':dt.datetime.now(dt.timezone.utc).isoformat(),'final_url':final,'media_type':ctype,'chars':len(text),'state':'extracted_unreviewed'}

def build(root=ROOT,online=False,limit=8,fetch_fn=fetch):
 p=root/'site/data/command.json';snap=read(p,{});rows,groups=catalog(snap);old=read(root/'engine/private_archive/index.json',{}); histories=old.get('histories',{}); errors={}; cursor=old.get('cursor',0)
 candidates=[r for r in rows if r['origin'] in ('curated_card','official_register') and r['url'].startswith('https://')];allowed={urlsplit(r['url']).hostname for r in candidates}|{'docs.un.org','documents.un.org','digitallibrary.un.org','www.un.org'}
 if online and candidates:
  for i in range(min(limit,len(candidates))):
   r=candidates[(cursor+i)%len(candidates)]
   try:
    raw,ctype,final=fetch_fn(r['url'],allowed);v=archive(root,r,raw,ctype,final);h=histories.setdefault(r['id'],[])
    if not h or h[-1]['raw_sha256']!=v['raw_sha256']:h.append(v)
   except Exception as e:errors[r['id']]=type(e).__name__+': '+str(e)[:160]
  cursor=(cursor+min(limit,len(candidates)))%len(candidates)
  write(root/'engine/private_archive/index.json',{'histories':histories,'cursor':cursor})
 # Export provenance only, never raw third-party text. Do not claim extracted page is legal act.
 for r in rows:
  if r['id'] in histories:r['captures']=histories[r['id']]
 result={'version':1,'records':rows,'groups':len(groups),'counts':{k:sum(r['level']==k for r in rows) for k in ('summary','metadata','reference')},'captured':sum(bool(r.get('captures')) for r in rows),'errors':errors,'last_attempt':dt.datetime.now(dt.timezone.utc).isoformat() if online else None}
 snap['memory']=result;write(root/'site/data/memory.json',result);write(p,snap);return result
if __name__=='__main__':
 import argparse
 ap=argparse.ArgumentParser();ap.add_argument('--online',action='store_true');ap.add_argument('--limit',type=int,default=8);a=ap.parse_args();print({k:v for k,v in build(online=a.online,limit=max(0,min(30,a.limit))).items() if k!='records'})
