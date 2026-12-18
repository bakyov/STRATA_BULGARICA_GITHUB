"""Synchronise public intake as untrusted data into the local editorial queue."""
import argparse, base64, hashlib, json, os, re, sqlite3, tempfile, time
from pathlib import Path
from urllib.request import build_opener,Request
import app, bridge
from budget import NoRedirect

REMOTE='https://api.github.com/repos/bakyov/STRATA_BULGARICA_GITHUB/'
def read(path):
    with build_opener(NoRedirect).open(Request(REMOTE+path,headers={'Accept':'application/vnd.github+json',
            'User-Agent':'STRATA-BULGARICA-evidence-reader/1.0'}),timeout=30) as r:
        raw=r.read(3_000_001)
        if len(raw)>3_000_000: raise ValueError('Response limit exceeded')
        return json.loads(raw)

def sync(db, fetch=read):
    if app.demo(db): raise ValueError('Intake is disabled in demonstration mode')
    head=fetch('git/ref/heads/main')['object']['sha']
    if not re.fullmatch('[a-f0-9]{40}',head): raise ValueError('Invalid revision')
    files=fetch('contents/release/intake?ref='+head)
    if not isinstance(files,list) or len(files)>=1000: raise ValueError('Review the intake directory and pagination')
    new=0
    failed=[]
    with tempfile.TemporaryDirectory() as name:
        for record in files:
            if record.get('type')!='file' or not re.fullmatch('[a-z0-9-]{1,120}[.]json',record.get('name','')): continue
            oid=record['sha']
            if not re.fullmatch('[a-f0-9]{40}',oid): raise ValueError('Invalid object identifier')
            if db.execute("SELECT 1 FROM an_settings WHERE key=?",('remote:'+oid,)).fetchone(): continue
            p=Path(name)/record['name']
            try:
                if not 0<record['size']<=100000: raise ValueError('File size')
                body=base64.b64decode(fetch('git/blobs/'+oid)['content'])
                if hashlib.sha1(b'blob '+str(len(body)).encode()+b'\0'+body).hexdigest()!=oid:
                    raise ValueError('Digest mismatch')
                payload=json.loads(body)
                if payload['action']!='ingest' or not all(isinstance(s,str) for s in payload.values()):
                    raise ValueError('Unexpected packet')
                p.write_bytes(body)
                with db:
                    db.execute('BEGIN IMMEDIATE')
                    added=bridge.intake(db,p.parent)
                    db.execute('INSERT OR IGNORE INTO an_settings VALUES(?,?)',('remote:'+oid,head))
                new+=added
            except (ValueError,TypeError,KeyError,OSError,sqlite3.Error) as e:
                failed.append([p.name,type(e).__name__])
            finally:
                p.unlink(missing_ok=True)
    result={'revision':head,'new proposals':new,'failures':failed}
    with db:
        app.log(db,'Public collector','Intake errors' if failed else 'Remote intake',json.dumps(result))
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--watch',action='store_true',help='Check every four hours until stopped')
    a=parser.parse_args()
    app.initialise()
    while True:
        try:
            with app.closing(app.connect()) as db:
                result=sync(db)
                print(json.dumps(result),flush=True)
                if result['failures'] and not a.watch: raise SystemExit(1)
        except (OSError,ValueError,KeyError,sqlite3.Error) as e:
            with app.closing(app.connect()) as db,db:
                app.log(db,'Public collector','Intake errors',type(e).__name__)
            print('No confirmed update. '+type(e).__name__,flush=True)
            if not a.watch: raise SystemExit(1)
        if not a.watch: break
        time.sleep(14400)
