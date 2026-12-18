"""Versioned open-source assessment and editorial controls. No remote calls."""
from collections import defaultdict, Counter
from datetime import date
import json, hashlib, re
from urllib.parse import urlsplit, parse_qsl, urlencode
import analytics

EXCLUDED={'Archive','Document','Source','Proposal','Review','Publication'}
DECISIONS=('Retain','Qualify','Withhold')
def init(db):
    for sql in [
        """CREATE TABLE IF NOT EXISTS intel_reviews(
        n INTEGER PRIMARY KEY, target TEXT NOT NULL REFERENCES an_objects(id), basis TEXT NOT NULL,
        verdict TEXT NOT NULL, alternative TEXT NOT NULL, contrary TEXT NOT NULL,
        trigger TEXT NOT NULL, rationale TEXT NOT NULL, due TEXT NOT NULL, author TEXT NOT NULL,
        counter_id TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP)""",
        'CREATE INDEX IF NOT EXISTS intel_latest ON intel_reviews(target,n)',
        """CREATE TABLE IF NOT EXISTS intel_pins(
        edition INTEGER REFERENCES publications(id), target TEXT, basis TEXT, review INTEGER,
        PRIMARY KEY(edition,target))""",
        *[f"""CREATE TRIGGER IF NOT EXISTS immutable_{table}_{op} BEFORE {op} ON {table}
        BEGIN SELECT RAISE(ABORT,'Append a new version'); END""" for table in ('intel_reviews','intel_pins') for op in ('UPDATE','DELETE')]
    ]: db.execute(sql)

def canonical(url):
    try:
        u=urlsplit(url)
        if u.scheme not in ('https','http') or not u.hostname:return ''
        args=sorted((k,v) for k,v in parse_qsl(u.query,keep_blank_values=True) if not k.lower().startswith(('utm_','fbclid','gclid')))
        return u.netloc.lower()+u.path.rstrip('/')+('?'+urlencode(args) if args else '')
    except ValueError:return ''

def families(records):
    # Connected components, including transitive repeats. Absence of a match proves nothing.
    tags={};parent=list(range(len(records)))
    def root(k):
        while parent[k]!=k:k=parent[k]
        return k
    for i,r in enumerate(records):
        for label,value in [('url',canonical(r.get('url',''))),('text',r.get('digest')),('document',r.get('document'))]:
            if value:parent[root(i)]=root(tags.setdefault((label,value),i))
    names={}
    for i,r in enumerate(records):
        r['group']=names.setdefault(root(i),len(names)+1)
    return len(names)

def latest(db,target):
    row=db.execute('SELECT * FROM intel_reviews WHERE target=? ORDER BY n DESC LIMIT 1',(target,)).fetchone()
    return dict(row) if row else None

def trace(db,key,staff=False,counter=None):
    main=analytics._get(db,key,staff)
    last=latest(db,key) if staff else None
    if counter is None:counter=last['counter_id'] if last else ''
    todo=[(key,0,'Direct' if main['kind']=='Evidence' else 'Assessment')]
    seen={};proof=[];paths=[];limits=[];status=[]
    while todo:
        k,depth,relation=todo.pop(0)
        if k in seen:continue
        row=db.execute('SELECT data FROM an_objects WHERE id=? AND (released=1 OR ?)',(k,staff)).fetchone()
        if not row:continue
        r=json.loads(row[0]);seen[k]=r['version']
        if len(seen)>500:raise ValueError('Narrow the assessment. More than 500 dependencies.')
        if r['kind']=='Evidence':
            d=r['details']
            doc=db.execute("""SELECT o.id,o.v FROM an_edges e JOIN an_objects o ON e.dst=o.id
                WHERE e.src=? AND o.kind='Document' AND (o.released=1 OR ?) ORDER BY o.id LIMIT 1""",(k,staff)).fetchone()
            if doc:seen[doc[0]]=doc[1]
            proof.append(dict(id=k,title=r['title'],origin=r['origin'],url=r['url'],tier=d.get('Tier',''),
                locator=d.get('Locator',''),checked=r['last_checked'],status=r['status'],relation=relation,
                digest=d.get('Extract digest',''),document=doc[0] if doc else '',version=r['version']))
            continue
        if r['kind'] in EXCLUDED:continue
        for dest,kind in db.execute("""SELECT o.id,o.kind FROM an_edges e JOIN an_objects o ON o.id=e.dst
            WHERE e.src=? AND (o.released=1 OR ?) ORDER BY o.id""",(k,staff)):
            if kind in EXCLUDED:continue
            if depth>=3:
                if dest not in seen:limits.append(k)
                continue
            paths.append(dict(source=k,target=dest))
            todo.append((dest,depth+1,'Direct' if depth==0 else 'Indirect'))
    if counter:
        evidence=analytics._get(db,counter,True)
        if evidence['kind']!='Evidence' or not evidence['released']:raise ValueError('Use a released evidence ID for the counterpoint.')
        if counter not in seen:
            extra=trace(db,counter,True,'')
            seen.update(extra['versions']);proof.extend(extra['evidence'])
        for record in proof:
            if record['id']==counter:record['relation']='Counterpoint'
    groups=families(proof)
    for r in proof:r.pop('digest',None)
    fingerprint=hashlib.sha256(json.dumps([seen,counter],sort_keys=True).encode()).hexdigest()
    if not any(r['relation']!='Counterpoint' for r in proof):status.append('No traceable evidence')
    if groups<len(proof):status.append('Possible repeated sourcing')
    if limits:status.append('Depth limit reached')
    if any(not x['locator'] or not canonical(x['url']) for x in proof):status.append('Incomplete reference')
    if any(x['status']=='Disputed' for x in proof):status.append('Disputed evidence')
    if main.get('next_review') and main['next_review']<=analytics.today():status.append('Scheduled review due')
    decision='Unreviewed'
    if last:
        decision='Evidence changed' if last['basis']!=fingerprint else 'Review due' if last['due']<=analytics.today() else last['verdict']
    info=dict(id=key,title=main['title'],kind=main['kind'],summary=main['summary'],version=main['version'],
              checked=main['last_checked'],confidence=main['confidence'],groups=groups,evidence=proof,edges=paths,
              remaining=len(proof)-max(Counter(r["group"] for r in proof).values(),default=0),
              warnings=status,versions=seen,basis=fingerprint)
    if staff:info.update(review=last,decision=decision)
    return info

def submit(db,user,data,field,require):
    require(user['role'] in analytics.ROLES[1:])
    key=field(data,'target');prior=latest(db,key)
    require(str(prior['n'] if prior else 0)==field(data,'previous',15),'Review superseded. Reload the record.',409)
    require(trace(db,key,True)['basis']==field(data,'basis',64),'The evidence changed. Reload the record.',409)
    counter=field(data,'optional_counter_id',240,True)
    require(counter!=key,'The reviewed record cannot serve as its own counterpoint.',422)
    result=trace(db,key,True,counter)
    require(result['kind'] not in EXCLUDED,'Select an assessment or evidence record.',422)
    verdict=field(data,'verdict',20)
    require(verdict in DECISIONS,'Choose an editorial decision.',422)
    require(verdict=='Withhold' or any(e['relation']!='Counterpoint' for e in result['evidence']),
            'No supporting citation. Withhold or attach evidence first.',422)
    due=field(data,'due',10)
    require(date.fromisoformat(due).isoformat()==due and due>analytics.today(),'Choose a future review date.',422)
    fields=[field(data,k,2000) for k in ('alternative','contrary','trigger','rationale')]
    db.execute("""INSERT INTO intel_reviews(target,basis,verdict,alternative,contrary,trigger,rationale,due,author,counter_id)
        VALUES(?,?,?,?,?,?,?,?,?,?)""",(key,result['basis'],verdict,*fields,due,user['email'],counter))
    return key

def pin(db,pid,records):
    for r in records:
        x=trace(db,r['id'],True)
        db.execute('INSERT INTO intel_pins VALUES(?,?,?,?)',(pid,r['id'],x['basis'],(x['review'] or {}).get('n',0)))

def checks(db,pid,body):
    pins=db.execute('SELECT target,basis,review FROM intel_pins WHERE edition=? ORDER BY target',(pid,)).fetchall()
    if not pins:return ['Legacy edition. Create a revision to establish a source baseline.']
    problems=[]
    if set(re.findall(r'\[E([0-9]+)\]',body))!={str(i) for i in range(1,len(pins)+1)}:
        problems.append('Cite each selected record as [E1], [E2] and remove unknown references.')
    for key,basis,n in pins:
        r=trace(db,key,True)
        if basis!=r['basis'] or n!=(r['review'] or {}).get('n',0):
            problems.append(key+' · Source or review changed. Create a revision.')
        # Include the citation chain. Only strong source matches block automatically.
        for target,version in r['versions'].items():
            issue=db.execute('''SELECT i.n FROM lab_impact i JOIN lab_source s ON i.source=s.id
                LEFT JOIN lab_review v ON v.impact=i.n
                WHERE i.target=? AND i.version=? AND (
                    v.decision='Refer for revision' OR (v.n IS NULL AND
                    (json_extract(s.meta,'$.channel')='upload' OR
                     (json_extract(s.meta,'$.channel')='legacy' AND json_extract(s.meta,'$.effect')!='No change'))
                    AND (instr(i.reason,'Same resource address') OR instr(i.reason,'Explicit referral')
                         OR i.signal='Check possible contradiction'))) LIMIT 1''',(target,version)).fetchone()
            proposal=db.execute('''SELECT p.id FROM an_objects p WHERE p.kind='Proposal'
                 AND p.status='Pending review' AND json_extract(p.data,'$.details.Target')=?
                 AND json_extract(p.data,'$.details."Proposed disposition"')!='No change' LIMIT 1''',(target,)).fetchone()
            if issue or proposal:
                problems.append(target+' · Resolve the evidence referral before release.')
        if r['kind'] in EXCLUDED or not r['evidence']:problems.append(key+' · No eligible evidence chain.')
        if r['decision'] in ('Withhold','Review due','Evidence changed'):problems.append(key+' · '+r['decision'])
        if r['decision']=='Unreviewed' and (r['kind']!='Evidence' or r['warnings']):
            problems.append(key+' · Complete an editorial challenge and create a revision.')
        if r['decision']=='Qualify' and r['review']['rationale'] not in body:
            problems.append(key+' · Include the exact qualification in the edition.')
    return problems

def queue(db):
    items=[]
    for row in db.execute("""SELECT id FROM an_objects WHERE kind NOT IN
        ('Evidence','Source','Document','Archive','Proposal','Review','Publication') ORDER BY id"""):
        x=trace(db,row[0],True)
        items.append(dict(id=x['id'],kind=x['kind'],title=x['title'],decision=x['decision'],
             supporting=sum(e['relation']!='Counterpoint' for e in x['evidence']),
             citations=len(x['evidence']),groups=x['groups'],warnings=x['warnings'],due=(x['review'] or {}).get('due','')))
    priority={'Evidence changed':0,'Review due':1,'Withhold':2,'Unreviewed':3}
    items.sort(key=lambda i:(priority.get(i['decision'],4),-len(i['warnings']),i['id']))
    return dict(as_of=analytics.today(),items=items,archive=db.execute("SELECT COUNT(*) FROM an_objects WHERE kind='Archive'").fetchone()[0],
        evidence=db.execute("SELECT COUNT(*) FROM an_objects WHERE kind='Evidence'").fetchone()[0],
        pending=db.execute("SELECT COUNT(*) FROM an_objects WHERE kind='Proposal' AND status='Pending review'").fetchone()[0],
        counts=dict(Counter(i['decision'] for i in items)))

def impact(db):
    result=[]
    for pid,title,stage,body in db.execute("""SELECT id,title,stage,body FROM publications
            WHERE stage IN ('Published','Approved','Draft') ORDER BY id DESC"""):
        issues=checks(db,pid,body)
        if issues:result.append(dict(id=pid,title=title,stage=stage,issues=issues))
    return result

def search_index(db):
    """Optional FTS5 with Unicode tokenisation and transactional updates."""
    try:
        db.execute("""CREATE VIRTUAL TABLE IF NOT EXISTS intel_search USING fts5(
            ref UNINDEXED,title,content,tokenize='unicode61 remove_diacritics 2')""")
    except Exception as exc:
        if 'no such module: fts5' in str(exc):return
        raise
    db.execute("""CREATE TRIGGER IF NOT EXISTS intel_add AFTER INSERT ON an_objects BEGIN
        INSERT INTO intel_search(rowid,ref,title,content) VALUES(new.rowid,new.id,json_extract(new.data,'$.title'),new.data); END""")
    db.execute("""CREATE TRIGGER IF NOT EXISTS intel_update AFTER UPDATE ON an_objects BEGIN
        DELETE FROM intel_search WHERE rowid=old.rowid;
        INSERT INTO intel_search(rowid,ref,title,content) VALUES(new.rowid,new.id,json_extract(new.data,'$.title'),new.data); END""")
    if db.execute('SELECT count(*) FROM intel_search').fetchone()[0]!=db.execute('SELECT count(*) FROM an_objects').fetchone()[0]:
        db.execute('DELETE FROM intel_search')
        db.execute("INSERT INTO intel_search(rowid,ref,title,content) SELECT rowid,id,json_extract(data,'$.title'),data FROM an_objects")

def find(db,q,staff,kind,confidence,start):
    terms=re.findall(r'[^\W_]+',q.casefold())[:12]
    if not terms:raise ValueError('Enter words or an identifier.')
    params=[int(staff)]
    sql=' WHERE (o.released=1 OR ?)'
    for name,value in [('o.kind',kind),("json_extract(o.data,'$.confidence')",confidence)]:
        if value:
            sql+=' AND '+name+'=?';params.append(value)
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='intel_search'").fetchone():
        sql='SELECT o.id FROM intel_search JOIN an_objects o ON o.rowid=intel_search.rowid'+sql
        sql+=' AND intel_search MATCH ? ORDER BY (o.id=? COLLATE NOCASE) DESC,bm25(intel_search,0,6,1),o.at DESC,o.id'
        params.append(' AND '.join('"'+x+'"*' for x in terms))
        params.append(q.strip())
    else:
        db.create_function('fold_text',1,lambda s:s.casefold())
        sql='SELECT o.id FROM an_objects o'+sql+' AND instr(fold_text(o.data),?)>0'*len(terms)+' ORDER BY o.at DESC,o.id'
        params.extend(terms)
    return db.execute(sql+' LIMIT 51 OFFSET ?',(*params,start)).fetchall()
