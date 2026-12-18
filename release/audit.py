"""Read the old checkpoint without mutating it. Only aggregate figures go to stdout."""
from pathlib import Path
import collections, hashlib, json, sqlite3, sys, tempfile, subprocess, zipfile

def examine(root):
    root = Path(root).resolve()
    state = root/'github-state'
    db = sqlite3.connect((state/'strata.sqlite').as_uri()+'?mode=ro&immutable=1', uri=True)
    db.execute('pragma trusted_schema=off')
    assert db.execute('pragma integrity_check').fetchall()==[('ok',)]
    tables = [t for t, in db.execute("select name from sqlite_master where type='table'") if t.isidentifier()]
    report = {'tables': {t:db.execute(f'SELECT count(*) FROM "{t}"').fetchone()[0] for t in tables}}
    report['items'] = db.execute("select count(distinct nullif(url,'')),count(nullif(published,'')) from items").fetchone()
    report['sources'] = dict(db.execute('select status,count(*) from sources group by status'))
    db.close()
    ct = collections.Counter()
    urls = set()
    hashes = set()
    for p in (state/'mass').glob('queue-*.json'):
        ct['shards']+=1
        for key,row in json.loads(p.read_bytes()).items():
            ct['all']+=1
            if not row.get('current'): continue
            ct['current']+=1
            u = row.get('meta',{}).get('url')
            if u: urls.add(u)
            ct['state.'+str(row.get('state'))]+=1
            if row.get('error'): ct['with_error']+=1
            if row.get('body_hash'):
                ct['body_hash']+=1
                hashes.add(row['body_hash'])
            parts = row.get('chunks') or {}
            if row.get('state')=='analysed':
                depth = 'triage' if row.get('depth')=='triage' else 'planned' if len(parts)==row.get('expected_parts') else 'partial'
                ct[depth]+=1
            for part in parts.values():
                for claim in part.get('facts',[]):
                    ct['claims']+=1
                    if not claim.get('anchor'): ct['no_anchor']+=1
    ct['distinct_urls']=len(urls)
    ct['distinct_body_hashes']=len(hashes)
    report['mass']=dict(ct)
    for f in (state/'mass').glob('quota*.json'):
        rows=json.loads(f.read_bytes())
        report[f.name]={'days':len(rows), **{k:sum(r.get(k,0) for r in rows.values()) for k in ('input_tokens','output_tokens','requests','cost_usd')}}
    return report

def backup(root, target, ref='HEAD'):
    """Build and re-read a ZIP, checking every path against the pinned tree."""
    target = Path(target)
    if target.exists(): raise FileExistsError(target)
    def git(*args):
        return subprocess.check_output(['git','-C',str(root),*args])
    sha=git('rev-parse','--verify',ref+'^{commit}').decode().strip()
    expected = {}
    for raw in git('ls-tree','-rz',sha).split(b'\0'):
        if raw:
            meta, name = raw.split(b'\t',1)
            mode, kind, oid = meta.split()
            if kind!=b'blob' or mode not in (b'100644',b'100755'): raise ValueError('Unsupported Git object')
            expected[name.decode()] = oid.decode()
    git('archive','--format=zip','-o',str(target.absolute()),sha)
    hashes={}
    with zipfile.ZipFile(target) as z:
        names={p for p in z.namelist() if not p.endswith('/')}
        assert names==expected.keys(), 'Incomplete archive'
        for name in sorted(names):
            data=z.read(name)
            digest=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
            if digest!=expected[name]: raise ValueError(name)
            hashes[name]=hashlib.sha256(data).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            z.extractall(tmp)
            result=examine(tmp)
    result.update(revision=sha,files=len(hashes),zip_sha256=hashlib.sha256(target.read_bytes()).hexdigest())
    target.with_suffix('.manifest.json').write_text(json.dumps(dict(result,sha256=hashes),indent=2))
    return result

if __name__=='__main__':
    source = sys.argv[1]
    if len(sys.argv)>2:
        print(json.dumps(backup(source,sys.argv[2],*sys.argv[3:]),sort_keys=True))
    else:
        with tempfile.TemporaryDirectory() as tmp:
            print(json.dumps(backup(source, Path(tmp)/'snapshot.zip'), sort_keys=True))
