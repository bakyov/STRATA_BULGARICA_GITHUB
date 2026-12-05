"""Durable metadata work ledger. Evidence linkage is not proof of full-text retrieval."""
import hashlib
import json
import secrets
import time

METHOD='document-evidence-review/1'
MAX_ATTEMPTS=3

def digest(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()

def schema(c):
    c.executescript("""
    CREATE TABLE IF NOT EXISTS analysis_work (
        id TEXT PRIMARY KEY, evidence_id TEXT NOT NULL, evidence_hash TEXT NOT NULL,
        entity TEXT NOT NULL, category TEXT NOT NULL, method TEXT NOT NULL,
        priority INTEGER NOT NULL, is_current INTEGER NOT NULL DEFAULT 1,
        status TEXT NOT NULL DEFAULT 'pending',
        attempts INTEGER NOT NULL DEFAULT 0, available REAL NOT NULL DEFAULT 0,
        lease_token TEXT, lease_until REAL, checkpoint TEXT, result_id TEXT,
        created REAL NOT NULL, updated REAL NOT NULL
    );
    CREATE INDEX IF NOT EXISTS analysis_work_due ON analysis_work(status,available,priority,created);
    CREATE INDEX IF NOT EXISTS analysis_work_evidence ON analysis_work(evidence_id,method);
    CREATE TABLE IF NOT EXISTS analysis_work_history(
        seq INTEGER PRIMARY KEY, work_id TEXT NOT NULL, action TEXT NOT NULL,
        at REAL NOT NULL, detail TEXT
    );
    """)
def history(c,ident,action,at,detail=None):
    c.execute('INSERT INTO analysis_work_history(work_id,action,at,detail) VALUES(?,?,?,?)',(ident,action,at,detail))

def sync(c,registry,now=None):
    """Enqueue every metadata version, not just recent snapshot entries. Idempotent."""
    at=time.time() if now is None else now
    schema(c)
    added=0
    with c:
        for i,e,cat,url,title,published,kind in c.execute('SELECT id,entity,category,url,title,published,kind FROM items ORDER BY id'):
            if e not in registry['entities']: continue
            fingerprint=digest([i,e,cat,url,title,published,kind])
            ident=digest([METHOD,i,fingerprint])[:32]
            tier=registry['entities'][e].get('tier','B')
            priority=0 if e=='BGR' else 1 if tier=='A' else 2
            n=c.execute('INSERT OR IGNORE INTO analysis_work(id,evidence_id,evidence_hash,entity,category,method,priority,created,updated) VALUES(?,?,?,?,?,?,?,?,?)',(ident,i,fingerprint,e,cat,METHOD,priority,at,at)).rowcount
            if n:
                added+=n
                history(c,ident,'queued',at)
            # Keep immutable historical versions; never issue work for obsolete metadata.
            old=c.execute('SELECT id FROM analysis_work WHERE evidence_id=? AND method=? AND id!=? AND is_current=1',(i,METHOD,ident)).fetchall()
            for (other,) in old:
                c.execute("UPDATE analysis_work SET is_current=0,status=CASE WHEN status='pending' THEN 'superseded' ELSE status END,updated=? WHERE id=?",(at,other))
                history(c,other,'superseded',at,ident)
            if c.execute("UPDATE analysis_work SET is_current=1,status=CASE WHEN status='superseded' THEN 'pending' ELSE status END,updated=? WHERE id=? AND is_current=0",(at,ident)).rowcount:
                history(c,ident,'version_returned',at)
    return added

def _expire(c,at):
    for ident,attempts,current in c.execute("SELECT id,attempts,is_current FROM analysis_work WHERE status='leased' AND lease_until<=?",(at,)).fetchall():
        status='superseded' if not current else 'quarantined' if attempts>=MAX_ATTEMPTS else 'pending'
        c.execute('UPDATE analysis_work SET status=?,available=?,lease_token=NULL,lease_until=NULL,updated=? WHERE id=?',(status,at+min(3600,60*2**attempts),at,ident))
        history(c,ident,'lease_expired',at,status)

def claim(c,limit=20,lease_seconds=900,now=None):
    """Atomic bounded batch claim. Stale workers cannot commit with an expired token."""
    if not 1<=limit<=500 or not 1<=lease_seconds<=7200: raise ValueError('invalid lease bounds')
    at=time.time() if now is None else now
    token=secrets.token_hex(16)
    with c:
        c.execute('BEGIN IMMEDIATE')
        _expire(c,at)
        rows=c.execute("SELECT id,evidence_id,evidence_hash,entity,category,method,checkpoint FROM analysis_work WHERE status='pending' AND is_current=1 AND available<=? AND attempts<? ORDER BY priority,created,id LIMIT ?",(at,MAX_ATTEMPTS,limit)).fetchall()
        for row in rows:
            c.execute("UPDATE analysis_work SET status='leased',attempts=attempts+1,lease_token=?,lease_until=?,updated=? WHERE id=?",(token,at+lease_seconds,at,row[0]))
            history(c,row[0],'claimed',at)
    return [{'id':r[0],'evidence_id':r[1],'evidence_hash':r[2],'entity':r[3],'category':r[4],'method':r[5],'checkpoint':r[6],'lease_token':token} for r in rows]

def checkpoint(c,ident,token,value,now=None):
    at=time.time() if now is None else now
    raw=json.dumps(value,ensure_ascii=False,separators=(',',':'))
    if len(raw)>10000:raise ValueError('checkpoint too large')
    with c:
        if c.execute("UPDATE analysis_work SET checkpoint=?,updated=? WHERE id=? AND is_current=1 AND status='leased' AND lease_token=? AND lease_until>?",(raw,at,ident,token,at)).rowcount!=1:
            raise ValueError('stale lease')
        history(c,ident,'checkpoint',at)

def fail(c,ident,token,reason,now=None):
    at=time.time() if now is None else now
    with c:
        c.execute('BEGIN IMMEDIATE')
        row=c.execute("SELECT attempts FROM analysis_work WHERE id=? AND is_current=1 AND status='leased' AND lease_token=? AND lease_until>?",(ident,token,at)).fetchone()
        if not row:raise ValueError('stale lease')
        status='quarantined' if row[0]>=MAX_ATTEMPTS else 'pending'
        c.execute("UPDATE analysis_work SET status=?,available=?,lease_token=NULL,lease_until=NULL,updated=? WHERE id=?",(status,at+min(3600,60*2**row[0]),at,ident))
        history(c,ident,'failed',at,str(reason)[:200])
    return status

def reconcile(c,now=None):
    """Link completed imported syntheses only to unchanged current metadata and anchored notes.
    Do not infer full-text capture or completion from a metadata record alone.
    """
    at=time.time() if now is None else now
    linked=0
    with c:
        c.execute('BEGIN IMMEDIATE')
        _expire(c,at)
        for job,e,raw in c.execute("SELECT id,entity,result FROM jobs WHERE status='completed' ORDER BY completed,id").fetchall():
            try:
                result=json.loads(raw)
                ids=result['evidence_ids']
                if result.get('status')!='imported_unreviewed' or not isinstance(ids,list) or not isinstance(result.get('analysis'),str) or not result['analysis'].strip():continue
            except (TypeError,ValueError,KeyError,AttributeError):continue
            for i in ids:
                if not isinstance(i,str):continue
                meta=c.execute('SELECT id,entity,category,url,title,published,kind FROM items WHERE id=? AND entity=?',(i,e)).fetchone()
                if not meta or not c.execute('SELECT 1 FROM evidence_notes WHERE entity=? AND evidence_id=? AND length(trim(locator))>0',(e,i)).fetchone():continue
                fingerprint=digest(list(meta))
                # Legacy imports do not identify the metadata version. Never attach them
                # to a changed version solely because the original evidence ID matches.
                versions=c.execute('SELECT count(*) FROM analysis_work WHERE evidence_id=? AND method=?',(i,METHOD)).fetchone()[0]
                hashes=result.get('evidence_hashes',{})
                if ('evidence_hashes' in result or versions>1) and (not isinstance(hashes,dict) or hashes.get(i)!=fingerprint):continue
                ident=digest([METHOD,i,fingerprint])[:32]
                n=c.execute("UPDATE analysis_work SET status='linked',result_id=?,updated=? WHERE id=? AND is_current=1 AND status IN ('pending','quarantined')",(job,at,ident)).rowcount
                if n:
                    history(c,ident,'analysis_linked',at,job)
                    linked+=1
    return linked

def complete(c,ident,token,result_id,now=None):
    """Attach an existing validated result to a live work lease.
    The result must explicitly bind to this metadata fingerprint.
    """
    at=time.time() if now is None else now
    with c:
        c.execute('BEGIN IMMEDIATE')
        work=c.execute("SELECT evidence_id,evidence_hash,entity FROM analysis_work WHERE id=? AND is_current=1 AND status='leased' AND lease_token=? AND lease_until>?",(ident,token,at)).fetchone()
        if not work:raise ValueError('stale lease')
        i,h,e=work
        job=c.execute("SELECT result FROM jobs WHERE id=? AND entity=? AND status='completed'",(result_id,e)).fetchone()
        if not job:raise ValueError('no completed analysis')
        result=json.loads(job[0])
        if (result.get('status')!='imported_unreviewed' or not isinstance(result.get('analysis'),str) or not result['analysis'].strip()
            or i not in result.get('evidence_ids',[]) or result.get('evidence_hashes',{}).get(i)!=h
            or not c.execute('SELECT 1 FROM evidence_notes WHERE entity=? AND evidence_id=? AND length(trim(locator))>0',(e,i)).fetchone()):
            raise ValueError('result does not bind to evidence version')
        c.execute("UPDATE analysis_work SET status='linked',result_id=?,lease_token=NULL,lease_until=NULL,updated=? WHERE id=?",(result_id,at,ident))
        history(c,ident,'analysis_linked',at,result_id)

def stats(c):
    return dict(c.execute('SELECT status,count(*) FROM analysis_work GROUP BY status'))
