"""One-way migration. Preserve each identity and its version hash under the private archive."""
import argparse, collections, gzip, hashlib, json, os, re, sqlite3, tempfile
from pathlib import Path
from urllib.parse import urlsplit
import analytics
from audit import examine

HERE=Path(__file__).resolve().parent
def sha(x):
    return hashlib.sha256(x).hexdigest()

def compact(obj):
    return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()

def label(url):
    try:
        return (urlsplit(url).hostname or 'Unknown publisher').encode('idna').decode('ascii')
    except (ValueError,TypeError,UnicodeError):
        return 'Unknown publisher'

def row(ref,title,summary,origin,date='',url='',status='Pending review',version=''):
    return dict(id=ref,title=title,summary=summary,origin=origin,date=date,url=url,status=status,version=version)

def records(root):
    root=Path(root).resolve()
    old=root/'github-state'
    db=sqlite3.connect((old/'strata.sqlite').as_uri()+'?mode=ro&immutable=1',uri=True)
    db.execute('pragma trusted_schema=off')
    db.row_factory=sqlite3.Row
    seen=collections.defaultdict(list)
    for r in db.execute('SELECT * FROM evidence_notes ORDER BY id'):
        seen[r['evidence_id']].append((r['id'],sha(compact(dict(r)))))
    byurl=collections.defaultdict(list)
    for r in db.execute('SELECT * FROM items ORDER BY id'):
        byurl[r['url']].append(r['id'])
    index={}
    for path in sorted((old/'mass').glob('queue-*.json')):
        for k,r in json.loads(path.read_bytes()).items():
            if not r.get('current'): continue
            url=r.get('meta',{}).get('url','')
            n=len(r.get('chunks',{}))
            desc=('Screened only' if r.get('depth')=='triage' else 'All planned sections processed'
                    if n and n==r.get('expected_parts') else 'Partial extraction' if n else 'No extracted sections')
            if r.get('state') in ('retry','skipped','pending','indexed'):
                desc+=' ('+r['state']+')'
            info=f'{desc}. Queue reference {k}.'
            index[url]=(info,k,sha(compact([r.get('body_hash'),r.get('chunks'),r.get('state')])))
            if url not in byurl:
                yield row(k,'Research queue · '+label(url),info,'Mass processing archive',url=url,version=index[url][2])
    for r in db.execute('SELECT * FROM items ORDER BY id'):
        uid,entity,url=r['id'],r['entity'],r['url'] or ''
        info,_,qrev=index.get(url,('No current queue match.','',''))
        title=f"{entity} · {label(url)} · {uid[:8]}"
        detail=f"{info} {len(seen[uid])} notes require review. {len(byurl[url])} catalogue entries share the address. The original title, notes and text remain in the protected checkpoint."
        yield row(uid,title,detail,'Source catalogue',r['published'] or '',url,'Registered',
                  sha(compact([dict(r),seen[uid],qrev])))
    for r in db.execute('SELECT * FROM bibliography ORDER BY id'):
        yield row(r['id'],'Bibliography · '+label(r['url'] or ''),'Check the original citation and publication date before use.',
                  'Bibliography',r['published'],r['url'] or '','Registered',sha(compact(dict(r))))
    db.close()
    for k,s in sorted(json.loads((old/'mass/syntheses.json').read_bytes()).items()):
        status='Machine synthesis awaits review.' if s.get('status')=='analysed' else 'Insufficient evidence for synthesis.'
        yield row(k,'Synthesis · '+k,status+' '+str(len(s.get('evidence_ids') or []))+' source references.',
                  'Synthesis archive',version=sha(compact(s)))
    for path in sorted((root/'vps/updates').glob('*.json')):
        p=json.loads(path.read_bytes())
        stats=collections.Counter(o.get('type') for o in p.get('records',[]))
        yield row(path.name,'Evidence packet · '+path.stem.replace('-',' '),
                  f"{stats['document']} document entries and {stats['claim']} claim entries. Publication and source dates may differ.",
                  'Evidence packets',p.get('asof',''),version=sha(compact(p)))
    translations=json.loads((HERE/'register.json').read_bytes())
    for name in ['monitors','forecast_registry']:
        file=root/'engine'/(name+'.json')
        book=json.loads(file.read_bytes())
        for record in (book['monitors'] if name=='monitors' else book):
            k=record['id']
            t=translations.get(k,{})
            version=sha(compact(record))
            if t.get('version')==version:
                yield row(k,t['title'],t['summary'],t['origin'],t['date'],t['url'],version=version)
            else:
                yield row(k,'New revision · '+k,'Review the original. The earlier translation is withheld because the source has changed.',name,version=version)

def save_index(source,target):
    target=Path(target)
    target.parent.mkdir(exist_ok=True,parents=True)
    report=examine(source)
    with tempfile.NamedTemporaryFile(dir=target.parent,delete=False) as tmp:
        with gzip.GzipFile(fileobj=tmp,mode='wb',mtime=0) as f:
            n=0
            for record in records(source):
                f.write(compact(record)+b'\n')
                n+=1
    os.replace(tmp.name,target)
    report.update(entries=n,index_sha256=sha(target.read_bytes()))
    target.with_suffix('.json').write_text(json.dumps(report,indent=2))
    return report

def load_index(db,path):
    path=Path(path)
    report=json.loads(path.with_suffix('.json').read_bytes())
    revision=sha(path.read_bytes())
    if revision!=report['index_sha256']:
        raise ValueError('The archive index does not match the migration receipt')
    if db.execute('SELECT 1 FROM an_settings WHERE key=?',('import:'+revision,)).fetchone():
        return 0
    with gzip.open(path,'rb') as f:
        n=analytics.import_legacy(db,(json.loads(line) for line in f))
    db.execute('INSERT INTO an_settings VALUES(?,?)',('import:'+revision,str(n)))
    return n

def intake(db,folder):
    """Eligible evidence packages only become unapproved proposals."""
    count=0
    for p in sorted(Path(folder).glob('*.json')):
        if p.is_symlink() or p.stat().st_size>100000:
            raise ValueError('Unsupported intake file')
        data=json.loads(p.read_bytes())
        stamp='intake:'+sha(compact(data))
        if db.execute('SELECT 1 FROM an_settings WHERE key=?',(stamp,)).fetchone(): continue
        if data.get('action')!='ingest':
            raise ValueError('Only evidence submissions are accepted')
        result=analytics.action(db,data,'Analyst','Evidence intake')
        db.execute('INSERT INTO an_settings VALUES(?,?)',(stamp,result['id']))
        count+=1
    return count

def run(db,folder):
    n=0
    for name in ('catalogue','library','anchors'):
        p=Path(folder)/(name+'.jsonl.gz')
        if p.exists(): n+=load_index(db,p)
    history=Path(folder).parent/'historical.json'
    if history.exists() and not history.is_symlink() and (Path(folder)/'library.jsonl.gz').is_file():
        tag='historical:'+sha(history.read_bytes())
        if not db.execute("SELECT 1 FROM an_settings WHERE key=?",(tag,)).fetchone():
            for record in json.loads(history.read_bytes()):
                if record['released'] or not record['id'].startswith('PR-H-') or record['kind'] not in ('Forecast','Risk','Review','Document'):
                    raise ValueError('Invalid historical scope')
                analytics._validate(record)
                analytics._write(db,record,'Migration','Historical record. No new judgement.')
            if db.execute('SELECT dst FROM an_edges LEFT JOIN an_objects ON dst=id WHERE id IS NULL').fetchone():
                raise ValueError('Incomplete historical index. Restore the matching protected package.')
            db.execute('INSERT INTO an_settings VALUES(?,?)',(tag,'1'))
    import lab
    lab.archive_screen(db)
    proposals=intake(db,HERE/'intake')
    return {'indexed':n,'proposals':proposals}

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--source',type=Path)
    parser.add_argument('--db',type=Path,default=HERE/'var/strata.sqlite3')
    parser.add_argument('--folder',type=Path,default=HERE/'protected/index')
    args=parser.parse_args()
    if args.source:
        if args.db.resolve()==(args.source/'github-state/strata.sqlite').resolve():
            raise SystemExit('Choose a separate target')
        print(json.dumps(save_index(args.source,args.folder/'catalogue.jsonl.gz')))
    args.db.parent.mkdir(exist_ok=True,parents=True)
    db=sqlite3.connect(args.db,timeout=60)
    db.row_factory=sqlite3.Row
    with db:
        db.execute('BEGIN IMMEDIATE')
        analytics.init(db)
        print(json.dumps(run(db,args.folder)))
    db.close()
