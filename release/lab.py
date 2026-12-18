"""Transactional passage ledger and screening for the institutional register."""
import base64
from collections import Counter, defaultdict
from datetime import date
import hashlib
import json
from pathlib import Path
import re
import analytics
import calibration
import intelligence
import passages

HERE = Path(__file__).resolve().parent
KINDS = {'fact','interpretation','hypothesis','forecast','legal','commitment','risk','opportunity'}
STOP = set(('bulgaria bulgarian international european council decision state under about '
            'should would could review before after shall these their which those '
            'through there where without legal official further also were from with '
            'during against between that this have required including document '
            'reported cases available source system first other commission government regulation '
            'cooperation deadline both effect records confirmed commitment european implementation '
            'ministry assessment framework operation established authorities december january').split())
# No commits in this module. Caller owns the transaction and the author identity.
TABLES = {
    'source': '''id TEXT PRIMARY KEY, sha TEXT, filename TEXT, meta TEXT, original BLOB,
        version TEXT, actor TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP''',
    'passage': '''source TEXT REFERENCES lab_source(id), id TEXT, locator TEXT, text TEXT,
        start INTEGER, end INTEGER, PRIMARY KEY(source,id)''',
    'node': 'id TEXT PRIMARY KEY, kind TEXT, data TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP',
    'link': '''node TEXT REFERENCES lab_node(id), source TEXT, passage TEXT, stance TEXT, quote TEXT,
        reason TEXT, FOREIGN KEY(source,passage) REFERENCES lab_passage(source,id),
        PRIMARY KEY(node,source,passage,quote,stance)''',
    'screen': '''source TEXT PRIMARY KEY REFERENCES lab_source(id), register TEXT, reason TEXT,
        created TEXT DEFAULT CURRENT_TIMESTAMP''',
    'impact': '''n INTEGER PRIMARY KEY, source TEXT REFERENCES lab_source(id),
        target TEXT, version INTEGER, kind TEXT, signal TEXT, reason TEXT, UNIQUE(source,target,version)''',
    'review': '''n INTEGER PRIMARY KEY, impact INTEGER UNIQUE REFERENCES lab_impact(n),
        decision TEXT, reason TEXT, author TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP''',
    'referral': '''proposal TEXT PRIMARY KEY REFERENCES an_objects(id), source TEXT NOT NULL, passage TEXT NOT NULL,
        FOREIGN KEY(source,passage) REFERENCES lab_passage(source,id)''',
    'exception': 'proposal TEXT PRIMARY KEY, reason TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP',
    'run': '''id TEXT PRIMARY KEY, data TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP''',
    'archive': '''id TEXT PRIMARY KEY, version INTEGER, reason TEXT, targets TEXT,
        created TEXT DEFAULT CURRENT_TIMESTAMP''',
}


def init(db):
    db.execute("PRAGMA recursive_triggers=ON")
    for table, fields in TABLES.items():
        db.execute(f'CREATE TABLE IF NOT EXISTS lab_{table}({fields})')
        for action in ['UPDATE', 'DELETE']:
            db.execute(f'''CREATE TRIGGER IF NOT EXISTS lab_{table}_{action} BEFORE {action}
                ON lab_{table} BEGIN SELECT RAISE(ABORT,'Append a new receipt'); END''')
    db.execute('CREATE INDEX IF NOT EXISTS lab_pending ON lab_impact(target,source)')
    db.execute('CREATE INDEX IF NOT EXISTS lab_by_source ON lab_link(source,passage)')


def digest(value):
    return hashlib.sha256(value if isinstance(value, bytes) else dump(value).encode()).hexdigest()


def dump(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(',',':'))


def tokens(value):
    return set(re.findall(r'[^\W\d_]{4,}', value.casefold())) - STOP


def candidates(db):
    for key, kind, v, data in db.execute("""SELECT id,kind,v,data FROM an_objects WHERE
            kind NOT IN ('Proposal','Archive','Source','Document','Review','Publication') ORDER BY id"""):
        item = json.loads(data)
        yield key, kind, v, item['title']+' '+item['summary'], item['url'], item['links']
    for key, kind, data in db.execute('SELECT id,kind,data FROM lab_node ORDER BY id'):
        item = json.loads(data)
        yield key, kind, 1, ' '.join([item['title'],item['statement'],*item['topics']]), '', []


def screen(db, source, meta, text):
    """Use direct identifiers, source identity, wording and reverse dependencies."""
    rows = list(candidates(db))
    incoming = tokens(' '.join([meta['title'], *meta.get('topics', []), text]))
    direct = set(meta.get('targets', []))
    dest = intelligence.canonical(meta['url'])
    matches = {}
    opposite = re.compile(r'\b(not|never|no longer|rejected|cancelled|suspended|failed|delayed|denied)\b', re.I)
    reverse = defaultdict(list)
    for k, kind, v, content, url, links in rows:
        for linked in links:
            reverse[linked].append(k)
        shared = sorted(tokens(content) & incoming)
        basis = []
        if k in direct:
            basis.append('Explicit referral')
        if dest and intelligence.canonical(url) == dest:
            basis.append('Same resource address')
        if len(shared) >= 2 or any(len(w) >= 9 or w in {'schengen','giurgiu','ruse','hicp'} for w in shared):
            basis.append('Shared terms · '+', '.join(shared[:8]))
        if basis:
            possible = bool(opposite.search(text)) != bool(opposite.search(content))
            signal = 'Check possible contradiction' if possible else 'Review relevance'
            matches[k] = (signal, '. '.join(basis)+'. Wording alone cannot establish a change.')
    frontier = list(matches)
    for key in frontier:
        for target in reverse[key]:
            if target not in matches:
                matches[target] = ('Review dependency', 'Cites '+key+' in the register. Recheck the underlying claim.')
                frontier.append(target)
    db.executemany('INSERT INTO lab_impact(source,target,version,kind,signal,reason) VALUES(?,?,?,?,?,?)',
        [(source,k,v,kind,*matches[k]) for k,kind,v,*_ in rows if k in matches])
    counts = Counter(k for _,k,*_ in rows)
    reason = (f'{len(matches)} candidates out of {len(rows)}. Remaining records have no direct referral, '
              'matching address, dependency or sufficient shared wording. This screen can miss translations '
              'and paraphrases. No judgement is changed automatically.')
    db.execute('INSERT INTO lab_screen(source,register,reason) VALUES(?,?,?)',
               (source,dump(dict(counts=counts,versions={k:v for k,_,v,*_ in rows})),reason))


def ingest(db, raw, filename, meta, actor, *, legacy=False):
    """Keep distinct source identities for identical extracts carried by different issuers."""
    if not (analytics._url(meta['url']) and (legacy or meta['url'].startswith('https://')) and
            all(isinstance(meta[k],str) and 0 < len(meta[k].strip()) <= 500 for k in ('title','issuer','scope'))
            and date.fromisoformat(meta['date']).isoformat() == meta['date'] <= analytics.today()):
        raise ValueError('Provide an HTTPS source, issuer, title, scope and a valid publication date.')
    if not re.fullmatch(r'[^/\\\x00-\x1f]{1,180}',filename):
        raise ValueError('Use a filename without directory components.')
    result = passages.extract(raw, filename)
    key = 'S-'+digest([result['sha256'],result['format'],meta,passages.VERSION])
    if db.execute('SELECT 1 FROM lab_source WHERE id=?',(key,)).fetchone():
        return key
    if not passages.verify(raw, filename, result):
        raise ValueError('Extraction was not reproducible.')
    db.execute('INSERT INTO lab_source(id,sha,filename,meta,original,version,actor) VALUES(?,?,?,?,?,?,?)',
               (key,result['sha256'],filename,dump(meta),raw,passages.VERSION,actor))
    db.executemany('INSERT INTO lab_passage VALUES(?,?,?,?,?,?)',
        [(key,p['id'],p['locator'],p['text'],p['start'],p['end']) for p in result['passages']])
    screen(db,key,meta,result['text'])
    return key


def verify_source(db, key):
    row = db.execute('SELECT original,filename,sha,meta,version FROM lab_source WHERE id=?',(key,)).fetchone()
    if not row:
        raise ValueError('Unknown source.')
    raw, name, sha, meta, version = row
    replay = passages.extract(raw,name)
    actual = [dict(p) for p in db.execute('SELECT id,locator,text,start,end FROM lab_passage WHERE source=? ORDER BY start',(key,))]
    if (replay['sha256'] != sha or version != passages.VERSION or actual != replay['passages'] or
            key != 'S-'+digest([sha,replay['format'],json.loads(meta),version])):
        raise ValueError('Source, reference or projection changed. Check the original.')
    return replay


def refer(db, proposal, actor, selected=None):
    """Bring submissions from the original desk and local intake into the same ledger."""
    if db.execute('SELECT 1 FROM lab_referral WHERE proposal=?',(proposal,)).fetchone():
        return
    d = analytics._get(db,proposal,True)['details']
    proof = analytics._get(db,d['Evidence'],True)
    key = proof['links'][0]
    excerpt = db.execute('SELECT body FROM an_raw WHERE id=?',(proof['id'],)).fetchone()[0]
    if selected:
        source, passage = selected
    else:
        original = db.execute('SELECT body FROM an_raw WHERE id=?',(key,)).fetchone()[0]
        meta = dict(channel='legacy',effect=d['Proposed disposition'],title=proof['title'][:500],issuer=proof['origin'][:500],
                    url=proof['url'],date=proof['details']['Publication date'],
                    scope='Submitted passage only',targets=[d['Target']],topics=[proof['summary']])
        # Legacy intake permits HTTP addresses. Retain the supplied scheme without fetching.
        source = ingest(db,original.encode(),'submission.txt',meta,actor,legacy=True)
        hits=[p for p,t in db.execute('SELECT id,text FROM lab_passage WHERE source=? ORDER BY start',
                        (source,)) if excerpt in t]
        if len(hits)!=1:
            raise ValueError('Choose an extract that identifies exactly one passage or use Evidence lab to select it.')
        passage=hits[0]
    row=db.execute('SELECT text FROM lab_passage WHERE source=? AND id=?',(source,passage)).fetchone()
    if not row or excerpt not in row[0]:
        raise ValueError('The selected passage does not support this extract.')
    db.execute('INSERT INTO lab_referral VALUES(?,?,?)',(proposal,source,passage))


def archive_screen(db):
    """Archive rows are metadata. Look for prior references without upgrading their status."""
    targets = defaultdict(set)
    for key, _, _, _, url, links in candidates(db):
        if url:
            targets[intelligence.canonical(url)].add(key)
        for link in links:
            targets[link].add(key)
    incoming = db.execute("""SELECT o.id,o.v,json_extract(o.data,'$.url') FROM an_objects o
        LEFT JOIN lab_archive a ON o.id=a.id WHERE o.kind='Archive' AND a.id IS NULL""").fetchall()
    current={key for key,*_ in candidates(db)}
    for key,version,url in incoming:
        found = targets.get(key,set()) | targets.get(intelligence.canonical(url),set())
        found.update(k for k, in db.execute('SELECT dst FROM an_edges WHERE src=?',(key,)) if k in current)
        reason = ('Review prior references. ' if found else 'No matching reference or address. ') + 'Metadata only. Assess the original before changing any judgement.'
        db.execute('INSERT INTO lab_archive(id,version,reason,targets) VALUES(?,?,?,?)',
                   (key,version,reason,dump(sorted(found))))
    return len(incoming)


def attach(db, item, files):
    if (item['kind'] not in KINDS or not item['citations'] or not item.get('test') or
            not all(item.get(k) for k in ('title','statement','topics'))):
        raise ValueError('Every judgement requires a type, statement, source and reversal test.')
    key = 'CASE-'+item['id']
    data = dump(item)
    prior = db.execute('SELECT data FROM lab_node WHERE id=?',(key,)).fetchone()
    links = []
    for edge in item['citations']:
        source = files[edge['file']]
        quote = edge['quote']
        hits = [p for p,t in db.execute('SELECT id,text FROM lab_passage WHERE source=?',(source,)) if quote in t and (not edge.get('passage') or edge['passage']==p)]
        if len(hits)!=1 or not quote.strip() or not edge['reason'].strip() or edge['stance'] not in {'supports','challenges','context'}:
            raise ValueError('Each citation needs one identifiable passage, an explicit stance and a reason.')
        links.append((key,source,hits[0],edge['stance'],quote,edge['reason']))
    if prior:
        current=[tuple(r) for r in db.execute('SELECT * FROM lab_link WHERE node=?',(key,))]
        if prior[0] != data or sorted(current)!=sorted(links):
            raise ValueError('Use a new identifier for a revised judgement.')
        return key
    db.execute('INSERT INTO lab_node(id,kind,data) VALUES(?,?,?)',(key,item['kind'],data))
    db.executemany('INSERT INTO lab_link VALUES(?,?,?,?,?,?)',links)
    return key


def matrix(db):
    """Compare hypotheses passage by passage. Never convert counts into probabilities."""
    out = []
    for k, raw in db.execute("SELECT id,data FROM lab_node WHERE kind='hypothesis'"):
        item=json.loads(raw)
        edges = [dict(r) for r in db.execute("""SELECT l.source,l.passage,l.stance,l.reason,
            json_extract(s.meta,'$.issuer') AS issuer FROM lab_link l JOIN lab_source s
            ON s.id=l.source WHERE node=?""",(k,))]
        out.append(dict(id=k,title=item['title'],test=item['test'],evidence=edges,
                        challenges=sum(r['stance']=='challenges' for r in edges)))
    return out


def opposition(db):
    return [dict(row) for row in db.execute("""SELECT DISTINCT a.node AS support, b.node AS challenge,
        a.source,a.passage,a.reason AS supporting_reason,b.reason AS contrary_reason
        FROM lab_link a JOIN lab_link b ON a.source=b.source AND a.passage=b.passage
        WHERE a.stance='supports' AND b.stance='challenges' AND a.node!=b.node""")]


def evaluate(db):
    result=calibration.benchmark(detail=True)
    inputs={}
    for file,title,issuer,url in [
        ('bulgaria_hicp.csv','Bulgaria · harmonised index of consumer prices','Eurostat via FRED',calibration.SOURCE),
        ('nsi_hicp_2025.csv','Harmonised price changes in 2025','National Statistical Institute',calibration.CHECK)]:
        raw=(calibration.DATA/file).read_bytes().replace(b'\r\n',b'\n')
        meta=dict(title=title,issuer=issuer,url=url,date=result['vintage'] if file.startswith('bulgaria') else '2026-01-15',
                  topics=['inflation','consumer prices','HICP'],scope='Historical table extract. Observation month in column one.')
        key=ingest(db,raw,file,meta,'Historical replay')
        rows=verify_source(db,key)['passages']
        if digest(raw)!=result['sha256'][file]:
            raise ValueError('The evaluated observations differ from the ledger.')
        inputs[file]=dict(source=key,rows={p['text'].split(',')[0]:p['id'] for p in rows[1:]})
    series=inputs['bulgaria_hicp.csv']
    for target in result['rows']:
        revision=target['revision']
        for field in ('previous_cutoff','dropped','admitted'):
            revision[field+'_passage']=series['rows'][revision[field]]
        target['through_passage']=series['rows'][target['trained_through']]
        target['outcome_passage']=series['rows'][target['month']]
    result['reassessments']=dict(Counter(
        'raised' if r['recent']>r['revision']['before'] else 'lowered' if r['recent']<r['revision']['before']
        else 'retained' for r in result['rows']))
    result['inputs']=inputs
    run='HICP-'+digest(result)
    db.execute('INSERT OR IGNORE INTO lab_run(id,data) VALUES(?,?)',(run,dump(result)))
    return run,result


def replay(db):
    """Import the fixed case, retaining every counterpoint. Never write a live probability."""
    casebook=HERE/'casebook'
    book=json.loads((casebook/'schengen.json').read_bytes())
    files={}
    for doc in sorted(book['documents'],key=lambda x:x['date']):
        name=doc['file']
        if Path(name).name!=name:
            raise ValueError('Invalid case file.')
        raw=(casebook/name).read_bytes()
        files[name]=ingest(db,raw,name,doc,'Historical replay')
        verify_source(db,files[name])
        for item in book['items']:
            if all(c['file'] in files for c in item['citations']):
                attach(db,item,files)
    if any(c['file'] not in files for item in book['items'] for c in item['citations']):
        raise ValueError('Missing source file in casebook.')
    key,result=evaluate(db)
    return dict(case=book['title'],documents=len(files),claims=len(book['items']),run=key,
                eligible=result['model']['eligible'],oppositions=len(opposition(db)))


def disposition(db,data,user):
    if user['role'] not in analytics.ROLES[1:]:
        raise PermissionError()
    row=db.execute("""SELECT s.actor, i.target,i.version FROM lab_impact i JOIN lab_source s ON s.id=i.source
                   WHERE i.n=?""",(int(data['impact']),)).fetchone()
    if not row or user['email']==row[0]:
        raise ValueError('Use a different editor from the submitting account.')
    choice=data['decision']
    reason=data['reason'].strip()
    if choice not in ('Retain','Refer for revision','Unrelated') or not 20<=len(reason)<=3000 or not analytics._english(reason):
        raise ValueError('Choose a disposition and explain the evidence in English (20–3000 characters).')
    db.execute('INSERT INTO lab_review(impact,decision,reason,author) VALUES(?,?,?,?)',
               (int(data['impact']),choice,reason,user['email']))
    return {'message':'Decision recorded against version '+str(row[2])+'. No prior version was rewritten.'}


def _rows(db,sql,*params):
    return [dict(r) for r in db.execute(sql,params)]


def dashboard(db, query):
    """Private staff projection. Original bytes are never included in the response."""
    if query.get('source'):
        key=query['source']
        row=db.execute('SELECT meta,sha,filename,version,created FROM lab_source WHERE id=?',(key,)).fetchone()
        if not row:
            raise ValueError('Unknown source.')
        start=max(0,int(query.get('start','0')))
        term=query.get('term','').casefold()[:180]
        db.create_function('fold_text',1,lambda text:text.casefold())
        excerpts=_rows(db,"""SELECT id,locator,text,start,end FROM lab_passage WHERE source=?
            AND instr(fold_text(text),?) ORDER BY start LIMIT 21 OFFSET ?""",key,term,start)
        info=db.execute('SELECT reason FROM lab_screen WHERE source=?',(key,)).fetchone()[0]
        impacts=_rows(db,"""SELECT i.*,r.decision,r.reason AS rationale,r.created AS decided
            FROM lab_impact i LEFT JOIN lab_review r ON r.impact=i.n WHERE i.source=? ORDER BY i.n""",key)
        citations=_rows(db,'SELECT * FROM lab_link WHERE source=?',key)
        return dict(id=key,meta=json.loads(row[0]),sha=row[1],filename=row[2],version=row[3],
                    created=row[4],passages=excerpts[:20],more=bool(excerpts[20:]),screen=info,
                    impacts=impacts,citations=citations,proposals=_rows(db,
                    'SELECT proposal,passage FROM lab_referral WHERE source=?',key))
    offset=max(0,int(query.get('offset','0')))
    sources=_rows(db,"""SELECT s.id,s.sha,s.created,json_extract(meta,'$.title') AS title,
        json_extract(meta,'$.issuer') AS issuer,json_extract(meta,'$.date') AS date,
        (SELECT COUNT(*) FROM lab_passage p WHERE p.source=s.id) AS passages,
        (SELECT COUNT(*) FROM lab_impact i LEFT JOIN lab_review r ON r.impact=i.n
         WHERE i.source=s.id AND r.n IS NULL) AS pending FROM lab_source s ORDER BY s.rowid DESC LIMIT 31 OFFSET ?""",offset)
    counts={table:db.execute(f'SELECT count(*) FROM lab_{table}').fetchone()[0] for table in TABLES}
    items=[json.loads(r[0]) for r in db.execute('SELECT data FROM lab_node ORDER BY rowid')]
    run=db.execute('SELECT id,data FROM lab_run ORDER BY rowid DESC LIMIT 1').fetchone()
    benchmark=json.loads(run[1]) if run else {}
    if benchmark.get('reassessments'):
        benchmark['revisions']=[dict(target=r['month'],**r['revision']) for r in benchmark['rows']]
        benchmark['series']=benchmark['inputs']['bulgaria_hicp.csv']['source']
    for key in ('inputs','rows'):
        benchmark.pop(key,None)
    return dict(migration_gaps=_rows(db,'SELECT * FROM lab_exception'),counts=counts,sources=sources[:30],more=len(sources)>30,items=items,
                hypotheses=matrix(db),oppositions=opposition(db),benchmark=benchmark,
                forecast=analytics.instrument(db,11,True)['performance'],
                archive_matches=db.execute("SELECT COUNT(*) FROM lab_archive WHERE targets!='[]'").fetchone()[0])


def command(db,user,data):
    op=data['action']
    if op=='replay':
        result=replay(db)
        return dict(result,message='Historical replay complete. No forecasts entered the live register.')
    if op=='review':
        return disposition(db,data,user)
    if op=='upload':
        meta={k:data[k].strip() for k in ('title','issuer','url','scope','date')}
        meta['channel']='upload'
        meta['topics']=[x.strip() for x in data.get('optional_topics','').split(',') if x.strip()]
        if len(meta['topics'])>24 or any(len(x)>120 for x in meta['topics']) or not analytics._english(
                ' '.join([meta['title'],meta['issuer'],meta['scope'],*meta['topics']])):
            raise ValueError('Use English metadata and up to 24 short topics. Preserve the source file.')
        raw=base64.b64decode(data['content'],validate=True)
        if len(raw)>passages.MAX_BYTES:
            raise ValueError('The file exceeds 16 MiB.')
        key=ingest(db,raw,data['filename'],meta,user['email'])
        return dict(id=key,message='File retained and screened. Authenticity and findings require review.')
    if op=='propose':
        source,passage=data['source'],data['passage']
        meta=db.execute('SELECT meta FROM lab_source WHERE id=?',(source,)).fetchone()
        row=db.execute('SELECT text,locator FROM lab_passage WHERE source=? AND id=?',(source,passage)).fetchone()
        if not row or not meta or not data['excerpt'].strip() or data['excerpt'].strip() not in row[0]:
            raise ValueError('Select an exact extract from the original passage.')
        doc=json.loads(meta[0])
        payload={k:data[k] for k in ('tier','finding','target_id','relevance','effect','excerpt')}
        payload.update(action='ingest',publisher=doc['issuer'],title=doc['title'],url=doc['url'],
                    publication_date=doc['date'],passage=row[0],locator=doc['scope']+' · '+row[1]+' · '+passage)
        return analytics.action(db,payload,user['role'],user['email'],selected=(source,passage))
    raise ValueError('Unknown evidence operation.')


def gaps(db):
    """Show weak paths explicitly, including held sources without evidential promotion."""
    def address(url):
        key=intelligence.canonical(url)
        # Match PDF and HTML representations of the same official ELI instrument.
        if key.startswith('eur-lex.europa.eu/eli/'):
            return key.removesuffix('/pdf')
        return key
    source_map=defaultdict(list)
    for source,meta in db.execute('SELECT id,meta FROM lab_source'):
        m=json.loads(meta)
        if address(m['url']):
            source_map[address(m['url'])].append(dict(source=source,title=m['title']))
    out=[]
    for row in intelligence.queue(db)['items']:
        if row['supporting']:
            continue
        key=row['id']
        # Follow stored outgoing references only. Stop at archive and document identities.
        todo=[(key,0)]
        seen=set()
        found={}
        docs=[]
        for k,depth in todo:
            if k in seen:
                continue
            seen.add(k)
            item=analytics._get(db,k,True)
            url=item.get('url')
            if url:
                if analytics._url(url):
                    docs.append(dict(record=k,title=item['title'],url=url))
                for source in source_map[address(url)]:
                    found[source['source']]=source
            if depth<3 and item['kind'] not in {'Document','Archive','Source','Evidence'}:
                todo.extend((x,depth+1) for x in item['links'])
        reason=('Compare the retained text with the original instrument and submit the operative passage.' if found
                else 'Inspect the original reference. Its address alone cannot establish the finding.' if docs
                else 'Recover a dated source and locator before relying on this file.')
        out.append(dict(id=key,kind=row['kind'],title=row['title'],references=docs,
                        possible_sources=list(found.values()),reason=reason))
    out.sort(key=lambda r:(not r['possible_sources'],r['kind'],r['id']))
    return dict(items=out,counts=dict(Counter(r['kind'] for r in out)),
                with_references=sum(bool(r['references']) for r in out),
                with_matches=sum(bool(r['possible_sources']) for r in out))
