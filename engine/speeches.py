"""Research corpus import; counts of English lexical mentions, not positions.
Dataset citation: UN General Debate Corpus 1946–2025, doi:10.7910/DVN/0TJX8Y.
No transcript redistribution. Archive paths are never extracted to disk.
"""
import collections, datetime as dt, hashlib, json, math, re, tarfile, tempfile
from pathlib import Path
from urllib.request import Request, urlopen
import collect as c
DOI='doi:10.7910/DVN/0TJX8Y'
SOURCE='https://doi.org/10.7910/DVN/0TJX8Y'
API='https://dataverse.harvard.edu/api/datasets/:persistentId/'
FILE='UNGDC_1946-2025.tar.gz'
MAX_ARCHIVE=100_000_000; MAX_MEMBER=1_000_000; MAX_TOTAL=500_000_000; MAX_MEMBERS=30000
TOPICS={
 'sovereignty':('Суверенитет',r'\bsovereignty\b|\bterritorial integrity\b'),
 'law':('Международно право',r'\binternational law\b|\bcharter of the united nations\b|\bun charter\b'),
 'security':('Мир и сигурност',r'\binternational peace and security\b|\bcollective security\b|\bceasefire\b'),
 'rights':('Права на човека',r'\bhuman rights\b|\bfundamental freedoms\b'),
 'economy':('Икономическо развитие',r'\beconomic development\b|\binternational trade\b|\bsustainable development\b'),
 'climate':('Климат',r'\bclimate change\b|\bglobal warming\b'),
 'disarmament':('Разоръжаване',r'\bdisarmament\b|\bnon[- ]proliferation\b'),
 'multilateral':('Многостранно сътрудничество',r'\bmultilateralism\b|\bmultilateral cooperation\b')}
PATTERNS={k:re.compile(v[1],re.I) for k,v in TOPICS.items()}
NAME=re.compile(r'([A-Z]{3})[_-](\d{1,2})[_-](\d{4})\.txt$',re.I)

def parse_name(name):
 m=NAME.fullmatch(Path(name).name)
 if not m:return None
 iso,session,year=m.group(1).upper(),int(m.group(2)),int(m.group(3))
 if not 1946<=year<=2025 or not 1<=session<=80:return None
 return iso,session,year

def measure(text):
 n=len(re.findall(r"\b[A-Za-z]+(?:['’-][A-Za-z]+)*\b",text))
 if n<100:return None
 return n,{k:len(p.findall(text)) for k,p in PATTERNS.items()}

def digest(path,algorithm='sha256'):
 h=hashlib.new(algorithm)
 with open(path,'rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()

def parse_archive(path,countries):
 if Path(path).stat().st_size>MAX_ARCHIVE:raise ValueError('archive exceeds limit')
 rows={}; unknown=collections.Counter(); skipped=0; total=0
 with tarfile.open(path,'r|gz') as tar:
  for i,m in enumerate(tar,1):
   c.check_deadline()
   if i>MAX_MEMBERS:raise ValueError('too many archive members')
   if not m.isfile():continue
   total+=m.size
   if total>MAX_TOTAL:raise ValueError('expanded archive exceeds limit')
   info=parse_name(m.name)
   if not info:continue
   if m.size>MAX_MEMBER:raise ValueError('speech exceeds limit')
   iso,session,year=info
   if iso not in countries:unknown[iso]+=1;continue
   raw=tar.extractfile(m).read(MAX_MEMBER+1)
   try:text=raw.decode('utf-8-sig')
   except UnicodeDecodeError:skipped+=1;continue
   result=measure(text)
   if not result:skipped+=1;continue
   n,counts=result; key=f'{iso}:{session}:{year}'; h=hashlib.sha256(raw).hexdigest()
   row={'id':'speech:'+key,'iso3':iso,'country':countries[iso]['name'],'session':session,'year':year,'words':n,'mentions':counts,'sha256':h,'member':Path(m.name).name,'source':SOURCE}
   if key in rows and rows[key]['sha256']!=h:raise ValueError('conflicting duplicate speech: '+key)
   rows[key]=row
 if not rows:raise ValueError('No matching usable transcripts; inspect archive naming/encoding')
 return list(sorted(rows.values(),key=lambda x:(x['year'],x['iso3'],x['session']))),dict(unknown),skipped

def import_archive(path,countries,require_full=False):
 rows,unknown,skipped=parse_archive(path,countries)
 if require_full and (len(rows)<5000 or len({r['iso3'] for r in rows})<150):raise ValueError('unexpectedly low corpus coverage')
 result={'dataset':SOURCE,'archive_sha256':digest(path),'imported':c.now(),'records':rows,'unmapped_codes':unknown,'skipped':skipped,'method':'English lexical mentions, not statements of support or opposition. Historical country codes are not mapped to successors.'}
 c.save(c.DATA/'speeches'/'corpus.json',result)
 return len(rows)

def file_info(payload):
 files=payload['data']['latestVersion']['files']; found=[f['dataFile'] for f in files if f.get('label',f['dataFile'].get('filename'))==FILE and not f.get('restricted')]
 if len(found)!=1:raise ValueError('expected one unrestricted named dataset archive')
 f=found[0]; ident=f['id'];size=f['filesize'];checksum=f.get('checksum') or {}
 if type(ident)is not int or type(size)is not int or not 0<size<=MAX_ARCHIVE:raise ValueError('bad file metadata')
 alg={'MD5':'md5','SHA-1':'sha1','SHA-256':'sha256','SHA-512':'sha512'}.get(checksum.get('type'))
 if not alg or not re.fullmatch(r'[0-9a-fA-F]+',str(checksum.get('value',''))):raise ValueError('missing archive checksum')
 return ident,size,alg,checksum['value'].lower()

def collect(state,countries):
 st=state.setdefault('speeches',{}); ident,size,alg,expected=file_info(c.api(API,{'persistentId':DOI}))
 if st.get('checksum')==expected and (c.DATA/'speeches/corpus.json').exists():return 0
 url=f'https://dataverse.harvard.edu/api/access/datafile/{ident}'
 with tempfile.TemporaryDirectory() as tmp:
  path=Path(tmp)/FILE; written=0
  with urlopen(Request(url,headers={'User-Agent':c.AGENT}),timeout=30) as resp,open(path,'wb') as out:
   while True:
    c.check_deadline(); block=resp.read(1024*1024)
    if not block:break
    written+=len(block)
    if written>size or written>MAX_ARCHIVE:raise ValueError('download exceeds metadata size')
    out.write(block)
  if written!=size or digest(path,alg)!=expected:raise ValueError('dataset size/checksum mismatch')
  n=import_archive(path,countries,require_full=True)
 st['checksum']=expected;st['file_id']=ident;return n

def build(data,countries,asof=None):
 asof=asof or dt.date.today(); corpus=c.load(data/'speeches/corpus.json',{}); groups=collections.defaultdict(list)
 for r in corpus.get('records',[]):
  if r['iso3'] in countries and r['year']<=asof.year:groups[r['iso3']].append(r)
 # No fabricated zero for missing year; no comparison between different periods.
 bg={r['year']:r for r in groups['BGR']}; summaries=[]
 for iso, country in countries.items():
  rows=groups[iso]; byyear=collections.defaultdict(list)
  for r in rows:byyear[r['year']].append(r)
  annual=[]
  for y,rs in sorted(byyear.items()):
   words=sum(r['words'] for r in rs); cnt={k:sum(r['mentions'].get(k,0) for r in rs) for k in TOPICS}
   rates={k:round(v*1000/words,3) for k,v in cnt.items()}
   annual.append({'year':y,'words':words,'rates':rates,'members':[r['member'] for r in rs]})
  summaries.append({'iso3':iso,'country':country['name'],'speech_count':len(rows),'years':len(annual),'annual':annual})
 result={'asof':asof.isoformat(),'source':SOURCE,'topics':{k:v[0] for k,v in TOPICS.items()},'countries':summaries,'total':sum(x['speech_count'] for x in summaries),'covered':sum(bool(x['speech_count']) for x in summaries),'archive_sha256':corpus.get('archive_sha256'),'unmapped_codes':corpus.get('unmapped_codes',{}),'skipped':corpus.get('skipped',0)}
 c.save(data/'speeches/index.json',result);return result
