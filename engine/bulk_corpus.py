"""Independent bulk source index. Never promote references without source metadata.
UN data: Dag Hammarskjold Library, non-commercial use with attribution.
"""
import argparse,csv,datetime as dt,io,json,re,urllib.request,urllib.parse,os
from pathlib import Path
from html.parser import HTMLParser
ROOT=Path(__file__).resolve().parents[1]
UN_DATA='https://digitallibrary.un.org/record/4060945/files/2026_10_15_outcomes_ga.csv'
UN_REG='https://digitallibrary.un.org/record/4060945'

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'STRATA public research corpus/1.0'}),timeout=18) as r:
        data=r.read(15_000_001)
        if len(data)>15_000_000:raise ValueError('source too large')
        return data.decode('utf-8-sig',errors='strict')

def date_iso(s):
    s=s.strip()
    for fmt in ('%Y-%m-%d','%d/%m/%Y','%d %B %Y','%d %b %Y'):
        try:return dt.datetime.strptime(s,fmt).date().isoformat()
        except ValueError:pass
    return None

def valid_date(symbol,date,today=None):
    try:d=dt.date.fromisoformat(date)
    except (TypeError,ValueError):return False
    if not dt.date(1945,1,1)<=d<=(today or dt.date.today()):return False
    m=re.fullmatch(r'A/RES/(\d+)/\d+[A-Z]?',symbol)
    if m:
        y=1945+int(m[1])-1
        return y<=d.year<=y+2
    return True

def ga_csv(text):
    """Use explicit schema aliases; fail closed if source changes."""
    reader=csv.DictReader(io.StringIO(text)); h={re.sub(r'[^a-z0-9]','',k.lower()):k for k in (reader.fieldnames or [])}
    def key(*names):return next((h[n] for n in names if n in h),None)
    symbol=key('resolution','resolutionsymbol','symbol','documentsymbol','document','resolutionnumber','resolutionid')
    title=key('title','resolutiontitle','titleen','englishtitle','subject')
    date=key('actiondate','adoptiondate','date','votedate','resolutiondate','dateadopted')
    if not all((symbol,title,date)):raise ValueError('unrecognized UN CSV headers: '+str(list(h)[:20]))
    out={}
    for row in reader:
        s=(row.get(symbol) or '').strip(); t=(row.get(title) or '').strip(); d=date_iso(row.get(date) or '')
        if not re.fullmatch(r'A/RES/\d+/\d+[A-Z]?',s) or not t or not d or not valid_date(s,d):continue
        out[s]=(t,d)
    if not out:raise ValueError('no recognized UN resolution rows')
    return out

class TableParser(HTMLParser):
    def __init__(self):super().__init__(convert_charrefs=True);self.rows=[];self.row=None;self.cell=None
    def handle_starttag(self,tag,attrs):
        if tag=='tr':self.row=[]
        if tag in ('td','th') and self.row is not None:self.cell=[]
    def handle_data(self,data):
        if self.cell is not None:self.cell.append(data)
    def handle_endtag(self,tag):
        if tag in ('td','th') and self.cell is not None:
            self.row.append(' '.join(''.join(self.cell).split()));self.cell=None
        if tag=='tr' and self.row is not None:self.rows.append(self.row);self.row=None

def table_metadata(text,scope):
    p=TableParser();p.feed(text);out={}
    for row in p.rows:
        if len(row)<3:continue
        s,t,d=row[:3];s=s.strip()
        if scope=='UN':
            if not re.fullmatch(r'\d{2}/\d+[A-Z]?',s):continue
            s='A/RES/'+s; m=re.search(r'adopted on (\d{1,2} [A-Za-z]+ \d{4})',d);d=date_iso(m[1]) if m else None
        elif scope=='COE':
            if not re.fullmatch(r'\d{1,3}',s):continue
            s='CETS '+s.zfill(3);d=date_iso(d)
        else:continue
        if t and d and valid_date(s,d):out[s]=(t,d)
    if not out:raise ValueError('no recognizable registry rows')
    return out

def build(root=ROOT,online=False,fetch=get):
    seed=json.loads((root/'engine/bulk_seed.json').read_text()); dst=root/'site/data/bulk-corpus.json'; old=json.loads(dst.read_text()) if dst.exists() else {}
    records={d['symbol']:d for d in seed['records']};
    for d in old.get('records',[]):
        if d.get('level')=='metadata':records[d['symbol']]=d
    errors={};promoted=0
    def merge(rows,source):
        nonlocal promoted
        for symbol,(title,date) in rows.items():
            if not valid_date(symbol,date):
                errors['invalid:'+symbol]='Date outside allowed range';continue
            if symbol not in records:
                if not re.fullmatch(r'A/RES/\d+/\d+[A-Z]?',symbol):continue
                records[symbol]={'symbol':symbol,'scope':'UN','year':date[:4],'source':source,'url':'https://docs.un.org/en/'+symbol,'kind':'resolution','level':'reference','topics':['law']}
            d=records[symbol]
            if d.get('level')=='metadata' and (d.get('title'),d.get('date'))!=(title,date):
                prior={k:d.get(k) for k in ('title','date','metadata_source')}
                history=d.setdefault('metadata_history',[])
                if prior not in history:history.append(prior)
            if d['level']=='reference':promoted+=1
            d.update(title=title,date=date,level='metadata',metadata_source=source,note='Метаданни от официален регистър; пълният текст не е прочетен.')
    if online:
        try:merge(ga_csv(fetch(UN_DATA)),UN_REG)
        except Exception as e:errors['UN CSV']=str(e)[:250]
        # Fallback to official tables, only if still unresolved.
        for source,scope in sorted({(x['source'],x['scope']) for x in records.values() if x['level']=='reference'}):
            try:merge(table_metadata(fetch(source),scope),source)
            except Exception as e:errors[source]=str(e)[:250]
    result={**seed,'records':list(records.values()),'metadata_count':sum(d['level']=='metadata' for d in records.values()),'reference_count':sum(d['level']=='reference' for d in records.values()),'last_run':dt.datetime.now(dt.timezone.utc).isoformat() if online else old.get('last_run'),'errors':errors if online else old.get('errors',{}),'promoted':promoted if online else old.get('promoted',0),'total':len(records)}
    for target,data in [(dst,result),(root/'site/data/command.json',None)]:
        if data is None:data=json.loads(target.read_text());data['bulk_corpus']=result
        tmp=target.with_suffix('.tmp');tmp.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False));os.replace(tmp,target)
    return result
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--online',action='store_true');a=ap.parse_args();d=build(online=a.online);print('STRATA bulk:',d['metadata_count'],'metadata;',d['reference_count'],'references;',len(d['errors']),'source errors')
