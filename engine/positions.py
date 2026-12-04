"""Conservative official-statement discovery and evidence triage. No LLM, no inferred state intent."""
import datetime as dt, hashlib, json, re, time
from collections import Counter, defaultdict
from html.parser import HTMLParser
from urllib.parse import urlsplit, urljoin, urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
import collect as c
import intelligence as intel

SOURCES={
 'bg-mfa':{'host':'mfa.bg','country':'България','actor':'МВнР на България','iso3':'BGR','name':'МВнР','pattern':r'/bg/news/\d+/?','lang':'bg'},
 'eu-council':{'host':'consilium.europa.eu','country':'Европейски съюз','actor':'ЕС','iso3':'EU','name':'Съвет на ЕС','pattern':r'/en/press/press-releases/\d{4}/\d{2}/\d{2}/[^/]+/?','lang':'en'},
 'uk-fcdo':{'host':'gov.uk','country':'Обединено кралство','actor':'Обединено кралство','iso3':'GBR','name':'FCDO · GOV.UK','pattern':r'/government/(?:news|speeches)/[^/]+/?','lang':'en'},
}
MONTHS=dict(zip('януари февруари март април май юни юли август септември октомври ноември декември'.split(),range(1,13)))
# Deliberately narrow speaker attribution: first-person plural and reported speech are not assigned to a state.
ACTORS={
 'bg-mfa':r'(?:Министерството на външните работи на Република България|Министерството на външните работи|МВнР|Република България|България)',
 'eu-council':r'(?:The European Union|The EU|European Union|EU)',
 'uk-fcdo':r'(?:The United Kingdom|The UK|United Kingdom|UK|The British Government)',
}
VERBS={
 'bg':{'support':r'подкрепя','oppose':r'се противопоставя на|не подкрепя','condemn':r'осъжда','call':r'призовава за|призовава','welcome':r'приветства'},
 'en':{'support':r'supports','oppose':r'opposes|does not support','condemn':r'condemns','call':r'calls for|calls on','welcome':r'welcomes'},
}
LABELS={'support':'Подкрепа','oppose':'Противопоставяне','condemn':'Осъждане','call':'Призив','welcome':'Приветствие'}
LEGAL={
 'un_charter':('Устав на ООН',r'\b(?:UN Charter|Charter of the United Nations|Устав\w* на ООН)\b'),
 'international_law':('Международно право',r'\b(?:international law|международно\w* право)\b'),
 'ihl':('Международно хуманитарно право',r'\b(?:international humanitarian law|международно хуманитарно право)\b'),
 'sovereignty':('Суверенитет',r'\b(?:sovereignty|суверенитет\w*)\b'),
 'territorial_integrity':('Териториална цялост',r'\b(?:territorial integrity|териториалн\w* цялост)\b'),
 'self_defence':('Самоотбрана',r'\b(?:self[- ]defen[cs]e|самоотбрана)\b'),
 'numbered_resolution':('Номерирана резолюция · органът не е установен',r'(?:resolution|резолюция)\s+(?:S/RES/)?\d{3,4}(?:\s*\(\d{4}\))?'),
 'treaty':('Договор или конвенция',r'\b(?:treaty|convention|договор\w*|конвенци\w*)\b'),
 'recognition':('Признаване',r'\b(?:recognition|признаване)\b'),
 'responsibility':('Отговорност · термин',r'\b(?:state responsibility|international responsibility|международна отговорност|отговорност на държав\w*)\b'),
}

def allowed(url,src,article=True):
 try:
  u=urlsplit(url)
  return u.scheme=='https' and u.hostname in (src['host'],'www.'+src['host']) and not u.username and not u.password and u.port in (None,443) and (not article or bool(re.fullmatch(src['pattern'],u.path)))
 except (ValueError,TypeError):return False

class StrictRedirect(HTTPRedirectHandler):
 def __init__(self,src):self.src=src
 def redirect_request(self,req,fp,code,msg,headers,newurl):
  if not allowed(newurl,self.src,False):raise ValueError('redirect outside configured publisher')
  return super().redirect_request(req,fp,code,msg,headers,newurl)

def fetch(url,src):
 c.check_deadline()
 if not allowed(url,src,False):raise ValueError('URL outside configured publisher')
 time.sleep(.65)
 with build_opener(StrictRedirect(src)).open(Request(url,headers={'User-Agent':c.AGENT,'Accept':'text/html,application/json,text/plain'}),timeout=15) as response:
  raw=response.read(4_000_001)
  if len(raw)>4_000_000:raise ValueError('document too large')
  return raw

def permitted(url,src,cache):
 from urllib.robotparser import RobotFileParser
 u=urlsplit(url);base=f'{u.scheme}://{u.netloc}'; key=base+'/robots.txt'
 if key not in cache:
  rp=RobotFileParser()
  try:rp.parse(fetch(key,src).decode('utf-8','replace').splitlines())
  except HTTPError as e:
   if e.code not in (404,410):raise
   rp.parse([])
  cache[key]=rp
 return cache[key].can_fetch('ObservaResearchBot',url)

class Article(HTMLParser):
 """Paragraphs after first matching H1, stop at footer; exclude navigation, scripts, asides."""
 def __init__(self,title):
  super().__init__(convert_charrefs=True); self.expected=c.text(title).casefold();self.active=False;self.finished=False;self.stack=[];self.capture=None;self.parts=[];self.paragraphs=[];self.titles=[];self.dates=[];self.near=[];self.meta={}
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='meta':
   key=(a.get('property') or a.get('name') or a.get('itemprop') or '').lower()
   if key in ('article:published_time','datepublished','date','publication_date','og:title'):self.meta[key]=a.get('content','')
  if tag not in ('area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'):self.stack.append(tag)
  if tag=='footer' and self.active:self.finished=True
  if self.finished or any(x in self.stack for x in ('nav','aside','script','style','footer','noscript')):return
  if tag=='h1' and not self.active:self.capture='h1';self.parts=[]
  elif self.active and tag in ('p','time') and self.capture is None:
   self.capture=tag;self.parts=[]
   if tag=='time' and a.get('datetime'):self.dates.append(a['datetime'])
 def handle_data(self,d):
  if any(x in self.stack for x in ('nav','aside','script','style','footer','noscript')):return
  if self.capture:self.parts.append(d)
  elif self.active and not self.finished and not self.paragraphs and len(self.near)<50:self.near.append(d)
 def handle_endtag(self,tag):
  if self.capture==tag:
   t=c.text(' '.join(self.parts));self.capture=None;self.parts=[]
   if tag=='h1':
    self.titles.append(t)
    if t and (t.casefold()==self.expected or self.expected in t.casefold() or t.casefold() in self.expected):self.active=True
   elif tag=='p' and t:self.paragraphs.append(t)
   elif tag=='time' and t:self.dates.append(t)
  if tag in ('main','article') and self.active and self.paragraphs:self.finished=True
  if tag in self.stack:
   self.stack=self.stack[:len(self.stack)-1-self.stack[::-1].index(tag)]

def publication_date(p,metadata,src):
 for value in [p.meta.get('article:published_time',''),p.meta.get('datepublished',''),p.meta.get('publication_date','')]:
  d=c.date(value)
  if d:return d,'Метаданни за публикуване'
 for value in p.dates:
  d=c.date(value)
  if d:return d,'Поле time на страницата · за проверка'
 for value in [' '.join(p.near)]+[v for v in p.paragraphs[:2] if len(v.split())<=6]:
  m=re.search(r'\b(\d{1,2})\s+('+'|'.join(MONTHS)+r')\s+(\d{4})\b',value,re.I)
  if m:
   try:return dt.date(int(m[3]),MONTHS[m[2].lower()],int(m[1])).isoformat(),'Дата до заглавието · за проверка'
   except ValueError:pass
 if src['iso3']=='EU':
  m=re.search(r'/press-releases/(\d{4})/(\d{2})/(\d{2})/',metadata['url'])
  if m:return c.date('-'.join(m.groups())),'Дата в адреса на публикацията'
 d=c.date(metadata.get('date',''))
 return (d,'Дата от индекса · може да е актуализация') if d else ('','Не е установена')

def sentences(paragraph):
 return re.split(r'(?<=[.!?])\s+(?=[А-ЯA-Z„“])',paragraph)

def claims(paragraphs,key,title):
 src=SOURCES[key]; out=[]; seen=set(); budget=24
 # Official statement titles only, not interviews, articles reporting another speaker, or speeches.
 if not re.search(r'\b(?:позиция|декларация|statement|declaration)\b',title,re.I) or re.search(r'\b(?:интервю|interview|speech|remarks|съвместн\w*|joint)\b',title,re.I):return []
 for pnum,p in enumerate(paragraphs,1):
  for s in sentences(p):
   s=s.strip()
   if not s or s[0] in '„“"‘\'' or re.search(r'\b(?:ако|if|unless|whether|според|according to)\b',s,re.I):continue
   for stance,verbs in VERBS[src['lang']].items():
    adverbs=r'(?:категорично |остро |силно |решително |strongly |firmly |unequivocally )?'
    m=re.match(r'^('+ACTORS[key]+r')\s+'+adverbs+r'('+verbs+r')\s+(.+)$',s,re.I)
    if not m:continue
    obj=m[3].rstrip('.!? ').strip()
    # Reject compound or quoted/qualified object for exact-object comparison. Still retain candidate.
    comparable=3<=len(obj.split())<=14 and not re.search(r'[,;:„“"()]|\b(?:но|обаче|и|but|however|and|or|not|не|ако|if)\b',obj,re.I)
    norm=c.text(obj).casefold() if comparable else ''
    words=s.split();excerpt=' '.join(words[:budget]);truncated=len(words)>budget
    if not excerpt:continue
    ident=c.uid(stance+'\0'+s)
    if ident in seen:continue
    seen.add(ident);budget-=len(excerpt.split())
    out.append({'id':ident,'actor':m[1],'speaker_literal':m[1],'stance':stance,'label':LABELS[stance],'object':obj if not truncated else '', 'object_key':norm if not truncated else '', 'excerpt':excerpt,'truncated':truncated,'paragraph':pnum,'status':'Кандидат за изрична позиция · необходим контекст'})
    if budget<=0:return out
 return out

# Narrow citation syntax, not inference of applicability. Match only expressly named instrument.
CITATION_PATTERNS={
 'charter_article':r'\b(?:Article|Art\.?|чл\.?)\s*\d{1,3}(?:\s*\(\d+\))?\s+(?:of the\s+)?(?:UN Charter|Charter of the United Nations|от Устава на ООН)',
 'vclt_article':r'\b(?:Article|Art\.?|чл\.?)\s*\d{1,3}(?:\s*\(\d+\))?\s+(?:of the\s+)?(?:Vienna Convention on the Law of Treaties|от Виенската конвенция за правото на договорите)',
 'un_resolution_symbol':r'\b(?:S/RES/\d{3,4}(?:\s*\(\d{4}\))?|A/RES/\d{1,3}/\d{1,4})\b',
}
def explicit_references(text):
 return [{'type':k,'literal':m} for k,p in CITATION_PATTERNS.items() for m in list(dict.fromkeys(x.group(0) for x in re.finditer(p,text,re.I)))[:10]]

def parse_document(raw,row,key):
 src=SOURCES[key];p=Article(row['title']);p.feed(raw.decode('utf-8','replace'))
 if not p.active or not p.paragraphs or sum(len(x) for x in p.paragraphs)<80:raise ValueError('article body not identified; review parser')
 d,basis=publication_date(p,row,src); text='\n'.join(p.paragraphs)
 tags=intel.topics_for(text); legal=[]
 for k,(label,pattern) in LEGAL.items():
  hits=list(dict.fromkeys(m.group(0) for m in re.finditer(pattern,text,re.I)))
  if hits:legal.append({'id':k,'label':label,'matches':hits[:5]})
 return {'id':'position:'+c.uid(row['url']),'url':row['url'],'title':row['title'],'source':src['name'],'country':src['country'],'iso3':src['iso3'],'date':d,'date_basis':basis,'kind':'Официален документ · текстов анализ','status':'Автоматично извлечен · позициите са кандидати','note':'Дата не е установена' if not d else '', 'publisher':key,'topics':tags,'legal_mentions':legal,'explicit_references':explicit_references(text),'claims':claims(p.paragraphs,key,row['title']),'paragraph_count':len(p.paragraphs),'body_sha256':hashlib.sha256(text.encode()).hexdigest()}

def uk_discovery(state,cache):
 src=SOURCES['uk-fcdo'];base='https://www.gov.uk/api/search.json';params={'filter_organisations':'foreign-commonwealth-development-office','fields':'title,link,public_timestamp','count':50,'order':'-public_timestamp'}
 if not permitted(base,src,cache):raise ValueError('robots.txt disallows search')
 out=[]; start=state.get('uk_start',0)
 for offset in sorted({0,start}):
  raw=json.loads(fetch(base+'?'+urlencode({**params,'start':offset}),src));rows=raw['results']
  for r in rows:
   url=urljoin(base,r.get('link',''))
   if allowed(url,src) and r.get('title'):out.append({'id':'uk:'+c.uid(url),'title':r['title'],'url':url,'source':src['name'],'country':src['country'],'date':c.date(r.get('public_timestamp','')),'kind':'Официална публикация – индекс','status':'Автоматично открита · дата от индекса','note':''})
  if offset==start:state['uk_start']=offset+50 if len(rows)==50 and offset+50<min(raw.get('total',1000),1000) else 0
 return c.merge('feed-uk-fcdo',out)

def discover(state,cache):
 src=SOURCES['bg-mfa'];page=state.get('bg_page',1);base='https://www.mfa.bg/bg/news/view/'
 n=0
 for i in sorted({1,page}):
  url=base+'?'+urlencode({'p':i})
  if not permitted(url,src,cache):raise ValueError('robots.txt disallows archive')
  rows=c.parse_archive(fetch(url,src),{'url':url,'pattern':src['pattern'],'name':src['name'],'country':src['country']})
  if not rows:raise ValueError('MFA archive page not parsed')
  n+=c.merge('feed-bg-mfa',rows)
 state['bg_page']=page+1 if page<500 else 1
 return n

def eu_discovery(cache):
 src=SOURCES['eu-council'];url='https://www.consilium.europa.eu/en/rss/pressreleases.ashx'
 if not permitted(url,src,cache):raise ValueError('robots.txt disallows feed')
 rows=c.parse_feed(fetch(url,src),{'url':url,'name':src['name'],'country':src['country']})
 if not rows:raise ValueError('no EU feed items parsed')
 return c.merge('feed-eu-council',rows)

def collect(state,run,limit=30):
 """Bounded, fair per publisher, retry per article; state is persisted by parent."""
 st=state.setdefault('positions',{});cache={};run('positions-bg-discovery',lambda:discover(st,cache));run('positions-uk-discovery',lambda:uk_discovery(st,cache));run('positions-eu-discovery',lambda:eu_discovery(cache))
 for key,src in SOURCES.items():
  def batch(key=key,src=src):
   rows=c.load(c.DATA/f'feed-{key}.json',[]); old={r['url']:r for r in c.load(c.DATA/f'position-doc-{key}.json',[])};errors=st.setdefault('article_errors',{});today=dt.datetime.now(dt.timezone.utc).date();total=0;attempts=0
   def priority(r):return (not bool(re.search(r'\b(?:позиция|декларация|statement|declaration)\b',r.get('title',''),re.I)), r['url'] in old, r['url'])
   eligible=[r for r in rows if allowed(r.get('url',''),src) and r.get('title') and errors.get(r['url'],{}).get('retry_after','')<=c.now() and (r['url'] not in old or st.get('checked',{}).get(r['url'],old[r['url']].get('retrieved',''))[:10]<(today-dt.timedelta(days=30)).isoformat())]
   # Prefer new records across all title types; rotate lexicographic position candidates on errors.
   eligible.sort(key=lambda r:(r['url'] in old,*priority(r)))
   for r in eligible[:max(1,limit//len(SOURCES))]:
    c.check_deadline();attempts+=1
    try:
     if not permitted(r['url'],src,cache):raise ValueError('robots.txt disallows article')
     total+=c.merge('position-doc-'+key,[parse_document(fetch(r['url'],src),r,key)]);errors.pop(r['url'],None);st.setdefault('checked',{})[r['url']]=c.now()
    except Exception as e:
     n=errors.get(r['url'],{}).get('attempts',0)+1;errors[r['url']]={'attempts':n,'error':str(e)[:250],'retry_after':(dt.datetime.now(dt.timezone.utc)+dt.timedelta(hours=min(168,2**min(n,8)))).isoformat(timespec='seconds')}
    c.save(c.STATE,state)
   if attempts and all(r['url'] in errors for r in eligible[:max(1,limit//len(SOURCES))]):raise ValueError('all attempted articles failed; see positions report')
   return total
  run('positions-'+key,batch)

def build(data,state,asof=None):
 asof=asof or dt.datetime.now(dt.timezone.utc).date(); docs=[]; unique=set()
 for p in sorted(data.glob('position-doc-*.json')):
  for r in c.load(p,[]):
   if r['url'] in unique:continue
   unique.add(r['url']);docs.append(r)
 docs.sort(key=lambda r:(r.get('date',''),r['url']),reverse=True)
 stats={k:{'name':v['name'],'documents':0,'dated':0,'candidates':0,'legal_documents':0} for k,v in SOURCES.items()}; groups=defaultdict(list); mentions=Counter()
 for r in docs:
  s=stats[r['publisher']];s['documents']+=1;s['dated']+=int(bool(r['date']));s['candidates']+=len(r['claims']);s['legal_documents']+=int(bool(r['legal_mentions']))
  for x in r['legal_mentions']:mentions[x['id']]+=1
  for x in r['claims']:
   if x['object_key'] and r['date'] and r['date']<=asof.isoformat() and x['stance'] in ('support','oppose'):groups[(r['publisher'],x['speaker_literal'].casefold(),x['object_key'])].append({'url':r['url'],'date':r['date'],'title':r['title'],**x})
 contrasts=[]
 for (publisher,speaker,obj),entries in groups.items():
  entries.sort(key=lambda x:x['date'])
  for a,b in zip(entries,entries[1:]):
   if a['stance']!=b['stance'] and a['date']<b['date'] and a['url']!=b['url']:contrasts.append({'publisher':publisher,'object':obj,'before':a,'after':b,'status':'Текстово различие при еднакъв обект · не установена промяна на политика'})
 result={'version':'4.0','built':c.now(),'asof':asof.isoformat(),'publishers':stats,'documents_total':len(docs),'documents':docs[:500],'truncated':max(0,len(docs)-500),'legal_counts':dict(mentions),'contrasts':sorted(contrasts,key=lambda x:x['after']['date'],reverse=True)[:100],'errors':[{'url':k,**v} for k,v in sorted(state.get('positions',{}).get('article_errors',{}).items())][:200], 'limits':'Само три издателя; български и английски. Кратки откъси, изричен подлог и глагол в заглавно означени позиции. Правните препратки са терминологични съвпадения, не правна квалификация. Няма автоматично установена държавна практика, opinio juris или политическа преориентация.'}
 c.save(data/'positions.json',result);return result
